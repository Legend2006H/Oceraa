import io
import uuid
import pytest
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from tests.conftest import create_token_headers_for_user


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
# Course Creation & Management Tests
# ============================================================================


def test_course_creation_teacher_success(client, teacher_token_headers, teacher_user, test_institution):
    payload = {
        "code": "CS201",
        "name": "Data Structures",
        "description": "Fundamental algorithms and structures",
    }
    response = client.post("/api/v1/courses", json=payload, headers=teacher_token_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "CS201"
    assert data["name"] == "Data Structures"
    assert data["description"] == "Fundamental algorithms and structures"
    assert data["instructor_id"] == str(teacher_user.id)
    assert data["institution_id"] == str(test_institution.id)
    assert "id" in data
    assert "created_at" in data


def test_course_creation_admin_success(client, admin_token_headers, teacher_user, test_institution):
    payload = {
        "code": "CS301",
        "name": "Operating Systems",
        "instructor_id": str(teacher_user.id),
    }
    response = client.post("/api/v1/courses", json=payload, headers=admin_token_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "CS301"
    assert data["instructor_id"] == str(teacher_user.id)
    assert data["institution_id"] == str(test_institution.id)


def test_course_creation_duplicate_code_in_tenant(client, teacher_token_headers, test_course):
    payload = {
        "code": test_course.code,
        "name": "Duplicate Code Course",
    }
    response = client.post("/api/v1/courses", json=payload, headers=teacher_token_headers)
    assert response.status_code == 409
    assert response.json()["detail"] == "Course with this code already exists in institution"


def test_course_creation_same_code_different_tenant(client, other_institution_token_headers, test_course):
    payload = {
        "code": test_course.code,
        "name": "Same Code In Other Institution",
    }
    response = client.post("/api/v1/courses", json=payload, headers=other_institution_token_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == test_course.code


def test_course_creation_student_forbidden(client, student_token_headers):
    payload = {
        "code": "CS999",
        "name": "Unauthorized Course",
    }
    response = client.post("/api/v1/courses", json=payload, headers=student_token_headers)
    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient permissions"


def test_list_courses_scoped_to_tenant(client, teacher_token_headers, other_institution_token_headers, test_course, other_course):
    res_apex = client.get("/api/v1/courses", headers=teacher_token_headers)
    assert res_apex.status_code == 200
    apex_courses = res_apex.json()
    assert len(apex_courses) >= 1
    assert any(c["id"] == str(test_course.id) for c in apex_courses)
    assert not any(c["id"] == str(other_course.id) for c in apex_courses)

    res_horizon = client.get("/api/v1/courses", headers=other_institution_token_headers)
    assert res_horizon.status_code == 200
    horizon_courses = res_horizon.json()
    assert any(c["id"] == str(other_course.id) for c in horizon_courses)
    assert not any(c["id"] == str(test_course.id) for c in horizon_courses)


def test_get_course_by_id(client, teacher_token_headers, other_institution_token_headers, test_course):
    res = client.get(f"/api/v1/courses/{test_course.id}", headers=teacher_token_headers)
    assert res.status_code == 200
    assert res.json()["id"] == str(test_course.id)

    # Cross-tenant access forbidden
    res_cross = client.get(f"/api/v1/courses/{test_course.id}", headers=other_institution_token_headers)
    assert res_cross.status_code == 403
    assert res_cross.json()["detail"] == "Cross-tenant access forbidden"

    # Non-existent
    random_id = uuid.uuid4()
    res_none = client.get(f"/api/v1/courses/{random_id}", headers=teacher_token_headers)
    assert res_none.status_code == 404
    assert res_none.json()["detail"] == "Course not found"


# ============================================================================
# CSV Roster Import Tests
# ============================================================================


def test_roster_import_60_valid_students(client, teacher_token_headers, test_course, db_session):
    lines = ["Roll_Number,Full_Name,Email"]
    for i in range(1, 61):
        lines.append(f"CS26-{i:03d},Student {i},student{i}@apex.edu")
    csv_content = "\n".join(lines)

    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["imported_count"] == 60
    assert data["enrolled_count"] == 60
    assert data["status"] == "success"

    # Verify database state
    enrollments = db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).all()
    assert len(enrollments) == 60

    users = db_session.query(User).filter(User.institution_id == test_course.institution_id, User.role == UserRole.STUDENT.value).all()
    assert len(users) == 60
    for u in users:
        assert u.is_active is True
        assert u.hashed_password is None


def test_roster_import_link_existing_student(client, teacher_token_headers, test_course, test_institution, db_session):
    # Pre-create student in apex institution but not enrolled in course
    existing_student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="preexisting@apex.edu",
        full_name="Pre Existing",
        role=UserRole.STUDENT.value,
        roll_number="PRE-001",
        is_active=True,
    )
    db_session.add(existing_student)
    db_session.commit()

    csv_content = "Roll_Number,Full_Name,Email\nPRE-001,Pre Existing,preexisting@apex.edu\nNEW-002,New Student,newstudent@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert response.status_code == 201
    assert response.json()["imported_count"] == 2
    assert response.json()["enrolled_count"] == 2

    # Check that existing student wasn't duplicated
    students = db_session.query(User).filter(User.institution_id == test_institution.id, User.roll_number == "PRE-001").all()
    assert len(students) == 1
    assert students[0].id == existing_student.id

    # Check enrollment
    enrollment = db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id, Enrollment.student_id == existing_student.id).first()
    assert enrollment is not None


def test_roster_import_duplicate_roll_in_csv(client, teacher_token_headers, test_course, db_session):
    csv_content = """Roll_Number,Full_Name,Email
CS001,Student One,student1@apex.edu
CS002,Student Two,student2@apex.edu
CS001,Student Duplicate,student_dup@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "duplicate roll number" in response.text.lower()

    # Atomicity: verify no enrollments or users created
    assert db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).count() == 0
    assert db_session.query(User).filter(User.email == "student1@apex.edu").first() is None


def test_roster_import_already_enrolled_roll(client, teacher_token_headers, test_course, test_institution, db_session):
    # Create student and enroll in test_course
    student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="enrolled@apex.edu",
        full_name="Already Enrolled",
        role=UserRole.STUDENT.value,
        roll_number="ENROLLED-001",
        is_active=True,
    )
    db_session.add(student)
    db_session.flush()

    enrollment = Enrollment(course_id=test_course.id, student_id=student.id)
    db_session.add(enrollment)
    db_session.commit()

    csv_content = """Roll_Number,Full_Name,Email
ENROLLED-001,Already Enrolled,enrolled@apex.edu
CS-NEW-02,Second Student,new2@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "Roll number already enrolled in this course" in response.text

    # Second student must not be enrolled (atomicity)
    assert db_session.query(User).filter(User.email == "new2@apex.edu").first() is None


def test_roster_import_invalid_email_format(client, teacher_token_headers, test_course, db_session):
    csv_content = """Roll_Number,Full_Name,Email
CS001,Valid Name,bad-email
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    response = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert response.status_code == 422
    assert "Invalid email format" in response.text

    assert db_session.query(Enrollment).filter(Enrollment.course_id == test_course.id).count() == 0


def test_roster_import_missing_required_headers(client, teacher_token_headers, test_course):
    # Missing Roll_Number
    csv_missing_roll = "Full_Name,Email\nAlice,alice@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_missing_roll.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert res.json()["detail"] == "Missing required CSV header: Roll_Number"

    # Missing Full_Name
    csv_missing_name = "Roll_Number,Email\nCS001,alice@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_missing_name.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert res.json()["detail"] == "Missing required CSV header: Full_Name"

    # Missing Email
    csv_missing_email = "Roll_Number,Full_Name\nCS001,Alice Smith\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_missing_email.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert res.json()["detail"] == "Missing required CSV header: Email"


def test_roster_import_case_insensitive_headers(client, teacher_token_headers, test_course, db_session):
    csv_content = "roll_number,FULL_NAME,Email\nCSCASE-01,Bob Case,bobcase@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 201
    assert res.json()["imported_count"] == 1


def test_roster_import_cross_tenant_forbidden(client, other_institution_token_headers, test_course):
    csv_content = "Roll_Number,Full_Name,Email\nCS001,Alice Smith,alice@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=other_institution_token_headers,
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Cross-tenant access forbidden"


def test_roster_import_unassigned_teacher_forbidden(client, second_teacher_token_headers, test_course):
    csv_content = "Roll_Number,Full_Name,Email\nCS001,Alice Smith,alice@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=second_teacher_token_headers,
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Only assigned course instructor or institution admin can import rosters"


def test_roster_import_admin_allowed_for_any_course_in_tenant(client, admin_token_headers, test_course):
    csv_content = "Roll_Number,Full_Name,Email\nCSADMIN-01,Admin Added Student,admin_student@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=admin_token_headers,
    )
    assert res.status_code == 201
    assert res.json()["imported_count"] == 1


def test_roster_import_student_forbidden(client, student_token_headers, test_course):
    csv_content = "Roll_Number,Full_Name,Email\nCS001,Alice Smith,alice@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=student_token_headers,
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"


def test_roster_import_nonexistent_course(client, teacher_token_headers):
    random_id = uuid.uuid4()
    csv_content = "Roll_Number,Full_Name,Email\nCS001,Alice Smith,alice@apex.edu\n"
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{random_id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 404
    assert res.json()["detail"] == "Course not found"


def test_course_creation_invalid_or_cross_tenant_instructor(
    client, admin_token_headers, other_institution_user, student_user, inactive_user
):
    # Cross-tenant instructor
    res_cross = client.post(
        "/api/v1/courses",
        json={"code": "CS-INV-1", "name": "Invalid Course", "instructor_id": str(other_institution_user.id)},
        headers=admin_token_headers,
    )
    assert res_cross.status_code == 400
    assert "Instructor not found in institution" in res_cross.json()["detail"]

    # Student cannot be instructor
    res_student = client.post(
        "/api/v1/courses",
        json={"code": "CS-INV-2", "name": "Invalid Course", "instructor_id": str(student_user.id)},
        headers=admin_token_headers,
    )
    assert res_student.status_code == 400
    assert "Instructor must be an active teacher or institution admin" in res_student.json()["detail"]

    # Inactive teacher/user cannot be instructor
    res_inactive = client.post(
        "/api/v1/courses",
        json={"code": "CS-INV-3", "name": "Invalid Course", "instructor_id": str(inactive_user.id)},
        headers=admin_token_headers,
    )
    assert res_inactive.status_code == 400
    assert "Instructor must be an active teacher or institution admin" in res_inactive.json()["detail"]


def test_course_creation_whitespace_rejection(client, teacher_token_headers):
    # Whitespace-only code
    res_code = client.post(
        "/api/v1/courses",
        json={"code": "   ", "name": "Valid Name"},
        headers=teacher_token_headers,
    )
    assert res_code.status_code == 422

    # Whitespace-only name
    res_name = client.post(
        "/api/v1/courses",
        json={"code": "CS-VALID", "name": "   "},
        headers=teacher_token_headers,
    )
    assert res_name.status_code == 422


def test_roster_import_0_byte_file_returns_csv_file_is_empty(client, teacher_token_headers, test_course):
    files = {"file": ("empty.csv", io.BytesIO(b""), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert res.json()["detail"] == "CSV file is empty"


def test_roster_import_duplicate_emails_in_csv(client, teacher_token_headers, test_course):
    csv_content = """Roll_Number,Full_Name,Email
CS001,Student One,duplicate@apex.edu
CS002,Student Two,duplicate@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert "Duplicate email in CSV" in res.text


def test_roster_import_existing_non_student_user_rejected(client, teacher_token_headers, test_course, teacher_user):
    csv_content = f"""Roll_Number,Full_Name,Email
TEACH01,Prof Alan,teacher@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert "non-student role" in res.text


def test_roster_import_existing_user_cross_conflicts(client, teacher_token_headers, test_course, test_institution, db_session):
    u1 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student_a@apex.edu",
        full_name="Student A",
        role=UserRole.STUDENT.value,
        roll_number="ROLL-A",
        is_active=True,
    )
    u2 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student_b@apex.edu",
        full_name="Student B",
        role=UserRole.STUDENT.value,
        roll_number="ROLL-B",
        is_active=True,
    )
    db_session.add_all([u1, u2])
    db_session.commit()

    # CSV has ROLL-A with student_b's email
    csv_content = """Roll_Number,Full_Name,Email
ROLL-A,Conflict Student,student_b@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert "belong to different existing users" in res.text


def test_roster_import_already_enrolled_by_student_id(
    client, teacher_token_headers, test_course, test_institution, db_session
):
    student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="enrolled_no_roll@apex.edu",
        full_name="Enrolled Student",
        role=UserRole.STUDENT.value,
        roll_number=None,
        is_active=True,
    )
    db_session.add(student)
    db_session.commit()

    # Pre-enroll student in test_course
    enrollment = Enrollment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        student_id=student.id,
    )
    db_session.add(enrollment)
    db_session.commit()

    csv_content = """Roll_Number,Full_Name,Email
NEW-ROLL-99,Enrolled Student,enrolled_no_roll@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert "Student is already enrolled in this course" in res.text


def test_roster_import_empty_fields_in_row(client, teacher_token_headers, test_course):
    csv_content = """Roll_Number,Full_Name,Email
,Valid Name,valid1@apex.edu
ROLL-02,,valid2@apex.edu
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    data = res.json()["detail"]
    assert any("Roll number is required" in d["message"] for d in data)
    assert any("Full name is required" in d["message"] for d in data)


def test_roster_import_header_only_csv(client, teacher_token_headers, test_course):
    csv_content = """Roll_Number,Full_Name,Email
"""
    files = {"file": ("roster.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post(
        f"/api/v1/courses/{test_course.id}/students/import-csv",
        files=files,
        headers=teacher_token_headers,
    )
    assert res.status_code == 422
    assert "CSV contains no student records" in res.text


def test_create_course_whitespace_description(client, teacher_token_headers):
    payload = {
        "code": "CS-SPACE",
        "name": "Whitespace Description Course",
        "description": "   ",
    }
    res = client.post("/api/v1/courses", json=payload, headers=teacher_token_headers)
    assert res.status_code == 201
    assert res.json()["description"] is None

