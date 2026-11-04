import uuid
import pytest
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from app.schemas.course import ERPStudentPayload, ERPSyncRequest
from app.services.erp_service import (
    MockERPClient,
    normalize_collpoll,
    normalize_contineo,
    normalize_generic,
    normalize_mastersoft,
    parse_erp_csv,
)
from tests.conftest import create_token_headers_for_user


@pytest.fixture
def test_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS101",
        name="Intro to Computer Science",
        description="Foundational CS Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def second_teacher_user(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="second_teacher@apex.edu",
        full_name="Prof. Claude Shannon",
        role=UserRole.TEACHER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def second_teacher_token_headers(second_teacher_user) -> dict:
    return create_token_headers_for_user(second_teacher_user)


@pytest.fixture
def other_course(db_session, other_institution, other_institution_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        instructor_id=other_institution_user.id,
        code="CS101",
        name="Intro to Computer Science",
        description="Horizon CS Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


# ============================================================================
# Unit Tests: ERP Normalizers & Mock Client
# ============================================================================


def test_collpoll_normalizer():
    raw = {
        "registration_no": "CP-2026-001",
        "student_name": "CollPoll Student",
        "email_id": "cp_student@apex.edu",
    }
    normalized = normalize_collpoll(raw)
    assert normalized["roll_number"] == "CP-2026-001"
    assert normalized["full_name"] == "CollPoll Student"
    assert normalized["email"] == "cp_student@apex.edu"


def test_mastersoft_normalizer():
    raw = {
        "prn": "MS-2026-002",
        "name": "MasterSoft Student",
        "email": "ms_student@apex.edu",
    }
    normalized = normalize_mastersoft(raw)
    assert normalized["roll_number"] == "MS-2026-002"
    assert normalized["full_name"] == "MasterSoft Student"
    assert normalized["email"] == "ms_student@apex.edu"


def test_contineo_normalizer():
    raw = {
        "usn": "1MS21CS045",
        "name": "Contineo Student",
        "email": "contineo_student@apex.edu",
    }
    normalized = normalize_contineo(raw)
    assert normalized["roll_number"] == "1MS21CS045"
    assert normalized["full_name"] == "Contineo Student"
    assert normalized["email"] == "contineo_student@apex.edu"


def test_generic_normalizer_and_model():
    model = ERPStudentPayload(
        roll_number="GEN-001",
        full_name="Generic Student",
        email="generic@apex.edu",
    )
    normalized = normalize_generic(model)
    assert normalized["roll_number"] == "GEN-001"
    assert normalized["full_name"] == "Generic Student"
    assert normalized["email"] == "generic@apex.edu"


def test_mock_erp_client_deterministic():
    client = MockERPClient(default_count=60)
    roster = client.fetch_roster(course_code="CS101")
    assert len(roster) == 60
    assert roster[0]["roll_number"] == "CS101-001"
    assert roster[0]["full_name"] == "Mock Student 1"
    assert roster[0]["email"] == "student1@cs101.campus.edu"
    assert roster[59]["roll_number"] == "CS101-060"

    # Repeated calls return identical deterministic outputs
    roster_again = client.fetch_roster(course_code="CS101")
    assert roster == roster_again


def test_parse_erp_csv_providers():
    # CollPoll headers
    cp_csv = "Registration_No,Student_Name,Email_Id\nCP001,Student A,a@apex.edu\nCP002,Student B,b@apex.edu\n"
    records = parse_erp_csv(cp_csv, provider="collpoll")
    assert len(records) == 2
    assert records[0]["roll_number"] == "CP001"
    assert records[0]["full_name"] == "Student A"
    assert records[0]["email"] == "a@apex.edu"

    # Generic headers
    gen_csv = "Roll_Number,Full_Name,Email\nG001,Student G,g@apex.edu\n"
    records_gen = parse_erp_csv(gen_csv, provider="generic")
    assert len(records_gen) == 1
    assert records_gen[0]["roll_number"] == "G001"


# ============================================================================
# Integration Tests: POST /api/v1/courses/{id}/sync-erp
# ============================================================================


def test_erp_sync_json_generic_success(client, teacher_token_headers, test_course, db_session):
    payload = {
        "provider": "generic",
        "students": [
            {"roll_number": "CS26-001", "full_name": "Student One", "email": "s1@apex.edu"},
            {"roll_number": "CS26-002", "full_name": "Student Two", "email": "s2@apex.edu"},
            {"roll_number": "CS26-003", "full_name": "Student Three", "email": "s3@apex.edu"},
        ],
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["synced_count"] == 3
    assert data["enrolled_count"] == 3
    assert data["updated_count"] == 0

    # Verify DB state
    enrollments = db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).all()
    assert len(enrollments) == 3

    users = db_session.query(User).filter(User.institution_id == test_course.institution_id, User.role == UserRole.STUDENT.value).all()
    assert len(users) == 3
    for u in users:
        assert u.is_active is True
        assert u.hashed_password is None


def test_erp_sync_json_collpoll_success(client, teacher_token_headers, test_course, db_session):
    payload = {
        "provider": "collpoll",
        "students": [
            {"registration_no": "CP-101", "student_name": "CollPoll Alice", "email_id": "alice@apex.edu"},
            {"registration_no": "CP-102", "student_name": "CollPoll Bob", "email_id": "bob@apex.edu"},
        ],
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["synced_count"] == 2
    assert data["enrolled_count"] == 2

    # Verify students created with canonical attributes
    alice = db_session.query(User).filter(User.roll_number == "CP-101").first()
    assert alice is not None
    assert alice.full_name == "CollPoll Alice"
    assert alice.email == "alice@apex.edu"


def test_erp_sync_json_mastersoft_success(client, teacher_token_headers, test_course, db_session):
    payload = {
        "provider": "mastersoft",
        "students": [
            {"prn": "MS-201", "name": "MasterSoft Charlie", "email": "charlie@apex.edu"},
        ],
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["synced_count"] == 1
    assert data["enrolled_count"] == 1


def test_erp_sync_json_contineo_success(client, teacher_token_headers, test_course, db_session):
    payload = {
        "provider": "contineo",
        "students": [
            {"usn": "1MS21CS099", "name": "Contineo David", "email": "david@apex.edu"},
        ],
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["synced_count"] == 1
    assert data["enrolled_count"] == 1


def test_erp_sync_mock_client(client, teacher_token_headers, test_course, db_session):
    payload = {
        "provider": "mock",
        "source_type": "mock",
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["synced_count"] == 60
    assert data["enrolled_count"] == 60

    enrollments = db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).all()
    assert len(enrollments) == 60


def test_erp_sync_csv_text_webhook(client, teacher_token_headers, test_course, db_session):
    csv_data = "Roll_Number,Full_Name,Email\nCSV-100,Webhook Student 1,webhook1@apex.edu\nCSV-101,Webhook Student 2,webhook2@apex.edu\n"
    payload = {
        "source_type": "csv",
        "csv_data": csv_data,
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["synced_count"] == 2
    assert data["enrolled_count"] == 2


def test_erp_sync_link_existing_student_deduplication(client, teacher_token_headers, test_course, test_institution, db_session):
    # Pre-create student in institution without course enrollment
    pre_student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="preexisting@apex.edu",
        full_name="Pre Existing",
        role=UserRole.STUDENT.value,
        roll_number="PRE-001",
        is_active=True,
    )
    db_session.add(pre_student)
    db_session.commit()

    payload = {
        "students": [
            {"roll_number": "PRE-001", "full_name": "Pre Existing Updated", "email": "preexisting@apex.edu"},
            {"roll_number": "BRANDNEW-002", "full_name": "Brand New", "email": "brandnew@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["synced_count"] == 2
    assert data["enrolled_count"] == 2
    assert data["updated_count"] == 1

    # Verify no duplicate user created
    users_with_pre = db_session.query(User).filter(User.institution_id == test_institution.id, User.roll_number == "PRE-001").all()
    assert len(users_with_pre) == 1
    assert users_with_pre[0].id == pre_student.id
    assert users_with_pre[0].full_name == "Pre Existing Updated"

    # Verify enrollment created
    enr = db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id, Enrollment.student_id == pre_student.id).first()
    assert enr is not None


def test_erp_sync_idempotent_resync(client, teacher_token_headers, test_course, db_session):
    payload = {
        "students": [
            {"roll_number": "IDEM-001", "full_name": "Idempotent Student 1", "email": "idem1@apex.edu"},
            {"roll_number": "IDEM-002", "full_name": "Idempotent Student 2", "email": "idem2@apex.edu"},
        ]
    }
    # First sync
    res1 = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert res1.status_code == 200
    assert res1.json()["synced_count"] == 2
    assert res1.json()["enrolled_count"] == 2
    assert res1.json()["updated_count"] == 0

    # Second identical sync (Idempotent re-sync)
    res2 = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert res2.status_code == 200
    assert res2.json()["synced_count"] == 2
    assert res2.json()["enrolled_count"] == 0
    assert res2.json()["updated_count"] == 2

    # Verify zero duplicate enrollments or users
    enrollments = db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).all()
    assert len(enrollments) == 2


def test_erp_sync_admin_access_allowed(client, admin_token_headers, test_course):
    payload = {
        "students": [
            {"roll_number": "ADM-001", "full_name": "Admin Sync Student", "email": "adm_student@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=admin_token_headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["synced_count"] == 1


# ============================================================================
# Edge Cases & Error Handling Tests
# ============================================================================


def test_erp_sync_unassigned_teacher_forbidden(client, second_teacher_token_headers, test_course):
    payload = {
        "students": [
            {"roll_number": "UNAUTH-001", "full_name": "Unauthorized", "email": "unauth@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=second_teacher_token_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Only assigned course instructor or institution admin can sync ERP roster"


def test_erp_sync_student_forbidden(client, student_token_headers, test_course):
    payload = {
        "students": [
            {"roll_number": "STU-001", "full_name": "Student Call", "email": "stucall@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=student_token_headers,
    )
    assert response.status_code == 403
    assert "Insufficient permissions" in response.json()["detail"]


def test_erp_sync_cross_tenant_forbidden(client, other_institution_token_headers, test_course):
    payload = {
        "students": [
            {"roll_number": "CROSS-001", "full_name": "Cross Tenant", "email": "cross@horizon.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=other_institution_token_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"


def test_erp_sync_nonexistent_course_404(client, teacher_token_headers):
    fake_id = uuid.uuid4()
    payload = {
        "students": [
            {"roll_number": "NONE-001", "full_name": "Non Existent", "email": "none@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{fake_id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Course not found"


def test_erp_sync_empty_roster_payload_422(client, teacher_token_headers, test_course):
    # Empty students list
    res_empty_list = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json={"students": []},
        headers=teacher_token_headers,
    )
    assert res_empty_list.status_code == 422
    assert "No student records provided" in res_empty_list.text

    # Empty csv_data
    res_empty_csv = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json={"source_type": "csv", "csv_data": "   "},
        headers=teacher_token_headers,
    )
    assert res_empty_csv.status_code == 422
    assert "No student records provided" in res_empty_csv.text

    # Empty body
    res_empty_body = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json={},
        headers=teacher_token_headers,
    )
    assert res_empty_body.status_code == 422
    assert "No student records provided" in res_empty_body.text


def test_erp_sync_intra_batch_duplicate_roll_and_atomicity(client, teacher_token_headers, test_course, db_session):
    payload = {
        "students": [
            {"roll_number": "DUP-ROLL", "full_name": "Student A", "email": "studenta@apex.edu"},
            {"roll_number": "VALID-01", "full_name": "Student B", "email": "studentb@apex.edu"},
            {"roll_number": "DUP-ROLL", "full_name": "Student Dup", "email": "studentdup@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "duplicate roll number" in response.text.lower()

    # Atomicity: verify no users or enrollments created in db
    assert db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).count() == 0
    assert db_session.query(User).filter(User.email == "studenta@apex.edu").first() is None
    assert db_session.query(User).filter(User.email == "studentb@apex.edu").first() is None


def test_erp_sync_intra_batch_duplicate_email_and_atomicity(client, teacher_token_headers, test_course, db_session):
    payload = {
        "students": [
            {"roll_number": "ROLL-01", "full_name": "First Student", "email": "same_email@apex.edu"},
            {"roll_number": "ROLL-02", "full_name": "Second Student", "email": "same_email@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "duplicate email" in response.text.lower()

    # Atomicity: verify clean rollback
    assert db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).count() == 0
    assert db_session.query(User).filter(User.email == "same_email@apex.edu").first() is None


def test_erp_sync_invalid_email_format(client, teacher_token_headers, test_course, db_session):
    payload = {
        "students": [
            {"roll_number": "BAD-EMAIL", "full_name": "Bad Email Student", "email": "not-an-email"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "Invalid email format" in response.text
    assert db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).count() == 0


def test_erp_sync_non_student_role_collision(client, teacher_token_headers, teacher_user, test_course, db_session):
    # Try syncing a student with teacher's email
    payload = {
        "students": [
            {"roll_number": "NEW-ROLL-99", "full_name": "Teacher Impersonator", "email": teacher_user.email},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "non-student role" in response.text.lower()

    # Verify no enrollments or records created
    assert db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).count() == 0


def test_erp_sync_identity_conflict_different_users(client, teacher_token_headers, test_course, test_institution, db_session):
    u1 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="user1@apex.edu",
        full_name="User One",
        role=UserRole.STUDENT.value,
        roll_number="ROLL-U1",
        is_active=True,
    )
    u2 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="user2@apex.edu",
        full_name="User Two",
        role=UserRole.STUDENT.value,
        roll_number="ROLL-U2",
        is_active=True,
    )
    db_session.add_all([u1, u2])
    db_session.commit()

    # Cross roll and email
    payload = {
        "students": [
            {"roll_number": "ROLL-U1", "full_name": "Conflicting", "email": "user2@apex.edu"},
        ]
    }
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "belong to different existing users" in response.text


def test_erp_sync_mock_with_space_in_course_code(client, teacher_token_headers, test_institution, teacher_user, db_session):
    spaced_course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS 101",
        name="Computer Science 101",
    )
    db_session.add(spaced_course)
    db_session.commit()

    payload = {"provider": "mock", "source_type": "mock", "count": 5}
    response = client.post(
        f"/api/v1/courses/{spaced_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["synced_count"] == 5
    assert data["enrolled_count"] == 5


def test_erp_sync_csv_with_utf8_bom(client, teacher_token_headers, test_course, db_session):
    bom_csv = "\ufeffRoll_Number,Full_Name,Email\nBOM01,BOM Student,bom@test.edu"
    payload = {"source_type": "csv", "csv_data": bom_csv}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["synced_count"] == 1
    assert data["enrolled_count"] == 1


def test_erp_sync_malformed_csv_returns_422(client, teacher_token_headers, test_course, monkeypatch):
    import csv

    def mock_dict_reader(*args, **kwargs):
        raise csv.Error("Corrupted CSV stream")

    monkeypatch.setattr(csv, "DictReader", mock_dict_reader)

    payload = {"source_type": "csv", "csv_data": "dummy,csv\n1,2"}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/sync-erp",
        json=payload,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "Malformed CSV content" in response.text
