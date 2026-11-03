from datetime import datetime, timedelta, timezone
import uuid
import pytest
from app.core.security import create_access_token, decode_access_token
from app.models.otp import StudentOTP
from app.models.user import User, UserRole
from app.services.email_service import clear_outbox, email_outbox, get_outbox, send_student_otp_email


@pytest.fixture(autouse=True)
def reset_outbox():
    clear_outbox()
    yield
    clear_outbox()


def test_request_otp_success(client, student_user, db_session):
    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "OTP sent successfully to registered email"
    assert data["email"] == student_user.email

    # Verify outbox has recorded message
    outbox = get_outbox()
    assert len(outbox) == 1
    assert outbox[0]["to"] == student_user.email
    assert len(outbox[0]["otp_code"]) == 6
    assert outbox[0]["otp_code"].isdigit()

    # Verify DB record
    otp_record = (
        db_session.query(StudentOTP)
        .filter(StudentOTP.student_id == student_user.id)
        .first()
    )
    assert otp_record is not None
    assert otp_record.otp_code == outbox[0]["otp_code"]
    assert otp_record.attempts == 0
    assert not otp_record.is_used
    assert otp_record.locked_until is None

    expires_at = otp_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    # Check expiry ~ 10 minutes in future
    assert expires_at > now + timedelta(minutes=9)
    assert expires_at <= now + timedelta(minutes=10, seconds=10)


def test_request_otp_case_insensitive_and_whitespace(client, student_user):
    padded_email = f"  {student_user.email.upper()}  "
    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": padded_email},
    )
    assert response.status_code == 200
    assert response.json()["email"] == student_user.email
    assert len(get_outbox()) == 1


def test_request_otp_unregistered(client):
    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": "nonexistent@apex.edu"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student account not found"
    assert len(get_outbox()) == 0


def test_request_otp_non_student_role(client, teacher_user, admin_user):
    # Teacher should get 404
    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": teacher_user.email},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student account not found"

    # Admin should get 404
    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": admin_user.email},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student account not found"
    assert len(get_outbox()) == 0


def test_request_otp_inactive_student(client, inactive_user):
    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": inactive_user.email},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Inactive user"
    assert len(get_outbox()) == 0


def test_request_otp_while_locked_out(client, student_user, db_session):
    now = datetime.now(timezone.utc)
    lockout_otp = StudentOTP(
        student_id=student_user.id,
        email=student_user.email,
        otp_code="111111",
        attempts=3,
        is_used=False,
        expires_at=now + timedelta(minutes=5),
        locked_until=now + timedelta(minutes=14),
        created_at=now,
    )
    db_session.add(lockout_otp)
    db_session.flush()

    response = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    assert response.status_code == 429
    assert response.json()["detail"] == "Account temporarily locked due to excessive failed attempts. Please try again later."
    assert len(get_outbox()) == 0


def test_verify_otp_success(client, student_user, db_session):
    # Request OTP
    req_res = client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    assert req_res.status_code == 200
    otp_code = get_outbox()[0]["otp_code"]

    # Verify OTP
    verify_res = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": otp_code},
    )
    assert verify_res.status_code == 200
    body = verify_res.json()

    assert "access_token" in body
    assert body["token_type"] == "bearer"
    assert body["role"] == "STUDENT"
    assert body["scope"] == "student:results:read"
    assert body["user"]["id"] == str(student_user.id)
    assert body["user"]["email"] == student_user.email

    # Check decoded JWT payload
    payload = decode_access_token(body["access_token"])
    assert payload["sub"] == str(student_user.id)
    assert payload["institution_id"] == str(student_user.institution_id)
    assert payload["role"] == "STUDENT"
    assert payload["scope"] == "student:results:read"
    assert payload["token_type"] == "student_access"

    # Verify DB state
    otp_record = (
        db_session.query(StudentOTP)
        .filter(StudentOTP.student_id == student_user.id)
        .first()
    )
    assert otp_record.is_used is True
    assert otp_record.locked_until is None


def test_verify_otp_invalid_code_attempts_countdown(client, student_user, db_session):
    # Request OTP
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    correct_otp = get_outbox()[0]["otp_code"]
    wrong_otp = "000000" if correct_otp != "000000" else "111111"

    # Attempt 1
    res1 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": wrong_otp},
    )
    assert res1.status_code == 400
    assert res1.json()["detail"] == "Invalid OTP code. 2 attempts remaining."

    # Attempt 2
    res2 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": wrong_otp},
    )
    assert res2.status_code == 400
    assert res2.json()["detail"] == "Invalid OTP code. 1 attempt remaining."

    # Attempt 3: Lockout triggered
    res3 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": wrong_otp},
    )
    assert res3.status_code == 429
    assert res3.json()["detail"] == "Maximum verification attempts exceeded. Account locked for 15 minutes."

    # Attempt 4: Active lockout rejection
    res4 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": correct_otp},
    )
    assert res4.status_code == 429
    assert res4.json()["detail"] == "Account temporarily locked due to excessive failed attempts. Please try again later."


def test_verify_otp_expired(client, student_user, db_session):
    now = datetime.now(timezone.utc)
    expired_otp = StudentOTP(
        student_id=student_user.id,
        email=student_user.email,
        otp_code="987654",
        attempts=0,
        is_used=False,
        expires_at=now - timedelta(minutes=2),
        locked_until=None,
        created_at=now - timedelta(minutes=12),
    )
    db_session.add(expired_otp)
    db_session.flush()

    response = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": "987654"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "OTP has expired. Please request a new OTP."


def test_verify_otp_already_used(client, student_user, db_session):
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    otp_code = get_outbox()[0]["otp_code"]

    # First verification succeeds
    res1 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": otp_code},
    )
    assert res1.status_code == 200

    # Second verification fails
    res2 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": otp_code},
    )
    assert res2.status_code == 400
    assert res2.json()["detail"] == "OTP has already been used. Please request a new OTP."


def test_verify_otp_unregistered_email(client):
    response = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": "nobody@apex.edu", "otp_code": "123456"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student account not found"


def test_verify_otp_non_student(client, teacher_user):
    response = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": teacher_user.email, "otp_code": "123456"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Student account not found"


def test_verify_otp_resend_invalidates_previous_active_otp(client, student_user):
    # Request first OTP
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    first_code = get_outbox()[0]["otp_code"]

    # Request second OTP
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    second_code = get_outbox()[1]["otp_code"]

    # Verifying first code fails against active OTP and increments attempts
    res1 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": first_code},
    )
    assert res1.status_code == 400
    assert res1.json()["detail"] == "Invalid OTP code. 2 attempts remaining."

    # Verifying second code succeeds
    res2 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": second_code},
    )
    assert res2.status_code == 200


def test_submitting_past_code_locks_out_active_otp_after_three_attempts(client, student_user):
    # Request first OTP
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    first_code = get_outbox()[0]["otp_code"]

    # Request second OTP (active)
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    second_code = get_outbox()[1]["otp_code"]

    # Attempt 1 with past code
    r1 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": first_code},
    )
    assert r1.status_code == 400
    assert r1.json()["detail"] == "Invalid OTP code. 2 attempts remaining."

    # Attempt 2 with past code
    r2 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": first_code},
    )
    assert r2.status_code == 400
    assert r2.json()["detail"] == "Invalid OTP code. 1 attempt remaining."

    # Attempt 3 with past code -> triggers lockout on active OTP
    r3 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": first_code},
    )
    assert r3.status_code == 429
    assert r3.json()["detail"] == "Maximum verification attempts exceeded. Account locked for 15 minutes."

    # Even correct active code is now locked out
    r4 = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": second_code},
    )
    assert r4.status_code == 429
    assert r4.json()["detail"] == "Account temporarily locked due to excessive failed attempts. Please try again later."


def test_get_current_student_scope_as_list(client, student_user):
    # Create token with scope as list
    token_list_scope = create_access_token(
        data={
            "sub": str(student_user.id),
            "institution_id": str(student_user.institution_id),
            "role": UserRole.STUDENT.value,
            "scope": ["student:results:read"],
        }
    )
    res = client.get(
        "/api/v1/auth/student/me",
        headers={"Authorization": f"Bearer {token_list_scope}"},
    )
    assert res.status_code == 200
    assert res.json()["id"] == str(student_user.id)


def test_get_current_student_dependency_authorized(client, student_user):
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    otp_code = get_outbox()[0]["otp_code"]

    verify_res = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": otp_code},
    )
    token = verify_res.json()["access_token"]

    me_res = client.get(
        "/api/v1/auth/student/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["id"] == str(student_user.id)
    assert me_res.json()["email"] == student_user.email


def test_get_current_student_teacher_token_forbidden(client, teacher_token_headers):
    res = client.get(
        "/api/v1/auth/student/me",
        headers=teacher_token_headers,
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"


def test_get_current_student_missing_scope_forbidden(client, student_user):
    # Create token without student:results:read scope
    token_without_scope = create_access_token(
        data={
            "sub": str(student_user.id),
            "institution_id": str(student_user.institution_id),
            "role": UserRole.STUDENT.value,
        }
    )
    res = client.get(
        "/api/v1/auth/student/me",
        headers={"Authorization": f"Bearer {token_without_scope}"},
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"


def test_student_token_cannot_access_teacher_endpoints(client, student_user):
    client.post(
        "/api/v1/auth/student/request-otp",
        json={"email": student_user.email},
    )
    otp_code = get_outbox()[0]["otp_code"]

    verify_res = client.post(
        "/api/v1/auth/student/verify-otp",
        json={"email": student_user.email, "otp_code": otp_code},
    )
    student_token = verify_res.json()["access_token"]

    teacher_res = client.get(
        "/api/v1/auth/teacher-only",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert teacher_res.status_code == 403
    assert teacher_res.json()["detail"] == "Insufficient permissions"


def test_email_service_stub():
    clear_outbox()
    assert len(get_outbox()) == 0

    success = send_student_otp_email(
        email="test@apex.edu",
        otp_code="123456",
        student_name="Test Student",
    )
    assert success is True
    outbox = get_outbox()
    assert len(outbox) == 1
    assert outbox[0]["to"] == "test@apex.edu"
    assert outbox[0]["otp_code"] == "123456"
    assert "123456" in outbox[0]["body"]
    assert "Test Student" in outbox[0]["body"]

    clear_outbox()
    assert len(get_outbox()) == 0
