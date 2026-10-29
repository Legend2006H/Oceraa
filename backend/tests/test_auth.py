from datetime import timedelta
import uuid
import jwt
import pytest
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User, UserRole
from tests.conftest import TEST_PASSWORD, get_cached_test_password_hash


# ============================================================================
# Unit Tests: Security Primitives (Hashing & JWT)
# ============================================================================


def test_password_hashing_and_verification():
    raw_password = "SecurePassword@2026"
    hashed = get_password_hash(raw_password)

    assert hashed != raw_password
    assert hashed.startswith("$2b$") or hashed.startswith("$2a$")
    # Verify rounds is at least 12
    # bcrypt format: $2b$[cost]$[salt+hash]
    parts = hashed.split("$")
    cost = int(parts[2])
    assert cost >= 12

    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password(raw_password, "") is False


def test_jwt_create_and_decode():
    data = {
        "sub": str(uuid.uuid4()),
        "institution_id": str(uuid.uuid4()),
        "role": UserRole.TEACHER.value,
    }
    token = create_access_token(data, expires_delta=timedelta(minutes=15))
    payload = decode_access_token(token)

    assert payload["sub"] == data["sub"]
    assert payload["institution_id"] == data["institution_id"]
    assert payload["role"] == data["role"]
    assert "exp" in payload
    assert "iat" in payload


def test_jwt_expired_token():
    data = {"sub": str(uuid.uuid4())}
    # Expire 1 minute in the past
    token = create_access_token(data, expires_delta=timedelta(minutes=-1))

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_jwt_invalid_signature():
    data = {"sub": str(uuid.uuid4())}
    token = jwt.encode(
        data,
        "different-wrong-secret-key-at-least-32-bytes-long",
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token)


# ============================================================================
# Integration Tests: Login Endpoint (POST /api/v1/auth/login)
# ============================================================================


def test_login_successful_basic(client, teacher_user):
    payload = {
        "email": teacher_user.email,
        "password": TEST_PASSWORD,
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["id"] == str(teacher_user.id)
    assert data["user"]["email"] == teacher_user.email
    assert data["user"]["role"] == teacher_user.role
    assert data["user"]["institution_id"] == str(teacher_user.institution_id)

    # Decode and verify the returned token
    token_claims = decode_access_token(data["access_token"])
    assert token_claims["sub"] == str(teacher_user.id)
    assert token_claims["institution_id"] == str(teacher_user.institution_id)
    assert token_claims["role"] == teacher_user.role


def test_login_successful_with_institution_id(client, admin_user):
    payload = {
        "email": admin_user.email,
        "password": TEST_PASSWORD,
        "institution_id": str(admin_user.institution_id),
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["email"] == admin_user.email


def test_login_successful_with_institution_code(client, student_user, test_institution):
    payload = {
        "email": student_user.email,
        "password": TEST_PASSWORD,
        "institution_code": test_institution.code,
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["email"] == student_user.email
    assert data["user"]["roll_number"] == "CS-2026-001"


def test_login_invalid_password(client, teacher_user):
    payload = {
        "email": teacher_user.email,
        "password": "wrong-password-here",
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_nonexistent_user(client):
    payload = {
        "email": "ghost@doesnotexist.edu",
        "password": TEST_PASSWORD,
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_invalid_institution_code(client, teacher_user):
    payload = {
        "email": teacher_user.email,
        "password": TEST_PASSWORD,
        "institution_code": "NON-EXISTENT-CODE",
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_inactive_user(client, inactive_user):
    payload = {
        "email": inactive_user.email,
        "password": TEST_PASSWORD,
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Inactive user"


def test_login_duplicate_email_across_institutions(
    client, db_session, test_institution, other_institution
):
    shared_email = "duplicate@shared-domain.edu"
    hashed_pwd = get_cached_test_password_hash()

    user_a = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email=shared_email,
        full_name="User at Inst A",
        role=UserRole.TEACHER.value,
        hashed_password=hashed_pwd,
        is_active=True,
    )
    user_b = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email=shared_email,
        full_name="User at Inst B",
        role=UserRole.TEACHER.value,
        hashed_password=hashed_pwd,
        is_active=True,
    )
    db_session.add(user_a)
    db_session.add(user_b)
    db_session.flush()

    # Ambiguous login omitting tenant returns 401
    ambiguous_payload = {
        "email": f"  {shared_email.upper()}  ",
        "password": TEST_PASSWORD,
    }
    resp_ambiguous = client.post("/api/v1/auth/login", json=ambiguous_payload)
    assert resp_ambiguous.status_code == 401
    assert resp_ambiguous.json()["detail"] == "Incorrect email or password"

    # Disambiguated login specifying institution_code returns 200
    resp_inst_a = client.post(
        "/api/v1/auth/login",
        json={
            "email": shared_email,
            "password": TEST_PASSWORD,
            "institution_code": test_institution.code,
        },
    )
    assert resp_inst_a.status_code == 200
    assert resp_inst_a.json()["user"]["institution_id"] == str(test_institution.id)

    resp_inst_b = client.post(
        "/api/v1/auth/login",
        json={
            "email": shared_email,
            "password": TEST_PASSWORD,
            "institution_code": other_institution.code,
        },
    )
    assert resp_inst_b.status_code == 200
    assert resp_inst_b.json()["user"]["institution_id"] == str(other_institution.id)


# ============================================================================
# Integration Tests: Current User Endpoint (GET /api/v1/auth/me)
# ============================================================================


def test_get_me_success_teacher(client, teacher_user, teacher_token_headers):
    response = client.get("/api/v1/auth/me", headers=teacher_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(teacher_user.id)
    assert data["email"] == teacher_user.email
    assert data["full_name"] == teacher_user.full_name
    assert data["role"] == UserRole.TEACHER.value
    assert data["institution_id"] == str(teacher_user.institution_id)
    assert data["is_active"] is True


def test_get_me_success_student(client, student_user, student_token_headers):
    response = client.get("/api/v1/auth/me", headers=student_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(student_user.id)
    assert data["email"] == student_user.email
    assert data["role"] == UserRole.STUDENT.value
    assert data["roll_number"] == student_user.roll_number


def test_get_me_without_token(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials"


def test_get_me_with_invalid_token(client):
    headers = {"Authorization": "Bearer not-a-valid-jwt-token"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials"


def test_get_me_with_expired_token(client, teacher_user):
    expired_token = create_access_token(
        data={
            "sub": str(teacher_user.id),
            "institution_id": str(teacher_user.institution_id),
            "role": teacher_user.role,
        },
        expires_delta=timedelta(minutes=-5),
    )
    headers = {"Authorization": f"Bearer {expired_token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials"


def test_get_me_inactive_user(client, inactive_token_headers):
    response = client.get("/api/v1/auth/me", headers=inactive_token_headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "Inactive user"


def test_get_me_nonexistent_user_token(client):
    nonexistent_id = uuid.uuid4()
    token = create_access_token(
        data={
            "sub": str(nonexistent_id),
            "institution_id": str(uuid.uuid4()),
            "role": UserRole.TEACHER.value,
        }
    )
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials"


# ============================================================================
# Integration Tests: RBAC Enforcement
# ============================================================================


def test_rbac_authorized_access(client, teacher_token_headers):
    response = client.get("/api/v1/auth/teacher-only", headers=teacher_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Teacher access granted"
    assert data["role"] == UserRole.TEACHER.value


def test_rbac_forbidden_access(client, student_token_headers):
    response = client.get("/api/v1/auth/teacher-only", headers=student_token_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient permissions"


# ============================================================================
# Integration Tests: Tenant Isolation
# ============================================================================


def test_tenant_access_authorized(client, teacher_user, teacher_token_headers, test_institution):
    route = f"/api/v1/auth/institutions/{test_institution.id}/data"
    response = client.get(route, headers=teacher_token_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Tenant access granted"
    assert data["institution_id"] == str(test_institution.id)


def test_cross_tenant_access_forbidden(client, other_institution_token_headers, test_institution):
    # User belongs to Horizon Institute, attempting to access Apex University data
    route = f"/api/v1/auth/institutions/{test_institution.id}/data"
    response = client.get(route, headers=other_institution_token_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"
