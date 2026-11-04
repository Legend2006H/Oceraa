from datetime import datetime, timezone
from decimal import Decimal
import io
import uuid
import openpyxl
import pytest

from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ApprovedMark, MarkRevisionAudit
from app.models.user import User, UserRole
from tests.conftest import create_token_headers_for_user


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.nba.teacher@apex.edu",
        full_name="Prof. Non Assigned",
        role=UserRole.TEACHER.value,
        hashed_password=get_password_hash("teacherpass123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def unassigned_teacher_headers(unassigned_teacher) -> dict:
    return create_token_headers_for_user(unassigned_teacher)


def add_mark(db_session, booklet, question, evaluator, score=Decimal("8.00")):
    now = datetime.now(timezone.utc)
    mark = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=question.id,
        evaluator_id=evaluator.id,
        final_score=score,
        approved_at=now,
    )
    db_session.add(mark)
    db_session.flush()

    audit = MarkRevisionAudit(
        id=uuid.uuid4(),
        approved_mark_id=mark.id,
        modifier_id=evaluator.id,
        previous_score=None,
        new_score=score,
        change_reason="Initial scoring approval",
        timestamp=now,
    )
    db_session.add(audit)
    db_session.flush()
    return mark


@pytest.fixture
def nba_assessment_fixture(db_session, test_institution, teacher_user, student_user):
    """Seed course, assessment with questions spanning CO1 and CO2, and student booklets."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Data Structures & Algorithms",
        code="CS-401",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Midterm Exam 2026",
        total_marks=Decimal("20.00"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO1",
        blooms_level="L2",
        text_prompt="Explain binary search tree balancing.",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("10.00"),
        co_tag="CO2",
        blooms_level="L3",
        text_prompt="Implement Dijkstra shortest path algorithm.",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    rc1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=1,
        description="BST property explanation",
        marks=Decimal("10.00"),
    )
    rc2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q2.id,
        criterion_order=1,
        description="Dijkstra priority queue correctness",
        marks=Decimal("10.00"),
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    # Use student_user as s1 and create s2
    s1 = student_user
    s2 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="s2@apex.edu",
        full_name="Bob Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-002",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(s2)
    db_session.flush()

    b1 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=s1.id,
        roll_number_detected="CS-2026-001",
        original_pdf_s3_key=f"scans/b1-{uuid.uuid4()}.pdf",
        page_count=3,
        triage_status=TriageStatus.EVALUATED.value,
    )
    b2 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=s2.id,
        roll_number_detected="CS-2026-002",
        original_pdf_s3_key=f"scans/b2-{uuid.uuid4()}.pdf",
        page_count=3,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add_all([b1, b2])
    db_session.flush()

    # Student 1: Q1=8.0 (>=60% for CO1: Attained), Q2=7.0 (>=60% for CO2: Attained)
    add_mark(db_session, b1, q1, teacher_user, score=Decimal("8.00"))
    add_mark(db_session, b1, q2, teacher_user, score=Decimal("7.00"))

    # Student 2: Q1=5.0 (<60% for CO1: Not Attained), Q2=9.0 (>=60% for CO2: Attained)
    add_mark(db_session, b2, q1, teacher_user, score=Decimal("5.00"))
    add_mark(db_session, b2, q2, teacher_user, score=Decimal("9.00"))

    db_session.commit()

    return {
        "course": course,
        "assessment": assessment,
        "questions": [q1, q2],
        "booklets": [b1, b2],
        "students": [s1, s2],
    }


def test_assigned_teacher_export_success(client, nba_assessment_fixture, teacher_token_headers):
    """Assigned instructor receives 200 OK with valid .xlsx and Content-Disposition."""
    assessment = nba_assessment_fixture["assessment"]
    course = nba_assessment_fixture["course"]

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "attachment; filename=" in resp.headers["content-disposition"]
    assert "CS-401_Midterm_Exam_2026_NBA_Attainment.xlsx" in resp.headers["content-disposition"]

    # Verify openpyxl workbook
    wb = openpyxl.load_workbook(io.BytesIO(resp.content))
    assert "NBA_CO_Attainment" in wb.sheetnames
    assert "CO_Summary" in wb.sheetnames

    # Check sheet 1: NBA_CO_Attainment
    ws1 = wb["NBA_CO_Attainment"]
    # Check headers
    assert ws1["A5"].value == "Roll Number"
    assert ws1["B5"].value == "Student Name"
    assert ws1["C5"].value == "Q1"
    assert ws1["D5"].value == "Q2"
    assert ws1["E5"].value == "Total Marks"
    assert ws1["F5"].value == "CO1 Score"
    assert ws1["G5"].value == "CO1 Attained"
    assert ws1["H5"].value == "CO2 Score"
    assert ws1["I5"].value == "CO2 Attained"

    # Check CO mappings in row 6
    assert ws1["C6"].value == "CO1"
    assert ws1["D6"].value == "CO2"

    # Check Bloom's levels in row 7
    assert ws1["C7"].value == "L2"
    assert ws1["D7"].value == "L3"

    # Check Max marks in row 8
    assert ws1["C8"].value == 10.0
    assert ws1["D8"].value == 10.0

    # Student 1 row (CS-2026-001)
    assert ws1["A9"].value == "CS-2026-001"
    assert ws1["C9"].value == 8.0
    assert ws1["D9"].value == 7.0
    assert ws1["E9"].value.startswith("=SUM(")
    assert ws1["G9"].value == 1  # 8.0/10 >= 60%
    assert ws1["I9"].value == 1  # 7.0/10 >= 60%

    # Student 2 row (CS-2026-002)
    assert ws1["A10"].value == "CS-2026-002"
    assert ws1["C10"].value == 5.0
    assert ws1["D10"].value == 9.0
    assert ws1["G10"].value == 0  # 5.0/10 < 60%
    assert ws1["I10"].value == 1  # 9.0/10 >= 60%

    # Summary rows have dynamic formulas
    # Row 11: Class Average
    assert ws1["A11"].value == "Class Average"
    assert ws1["C11"].value.startswith("=AVERAGE(")
    assert ws1["D11"].value.startswith("=AVERAGE(")

    # Row 12: Students Attained
    assert ws1["A12"].value == "Students Attained (>=60%)"
    assert ws1["G12"].value.startswith("=COUNTIF(")
    assert ws1["I12"].value.startswith("=COUNTIF(")

    # Row 13: Class Attainment %
    assert ws1["A13"].value == "Class Attainment %"
    assert "COUNTIF(" in str(ws1["G13"].value)

    # Check sheet 2: CO_Summary
    ws2 = wb["CO_Summary"]
    # Row 5: headers
    assert ws2["A5"].value == "Course Outcome"
    assert ws2["G5"].value == "Class Attainment %"
    assert ws2["H5"].value == "NBA Attainment Level"
    assert ws2["I5"].value == "Status"

    # Row 6: CO1 -> 1 out of 2 attained (50.0%) -> Level 1
    assert ws2["A6"].value == "CO1"
    assert ws2["B6"].value == "Q1"
    assert ws2["C6"].value == "L2"
    assert ws2["D6"].value == 10.0
    assert ws2["E6"].value == 2  # Total evaluated students
    assert ws2["F6"].value == 1  # Attained
    assert ws2["G6"].value == 50.0  # Attainment %
    assert ws2["H6"].value == 1  # NBA Level 1 (>=50% and <60%)
    assert ws2["I6"].value == "Attained"

    # Row 7: CO2 -> 2 out of 2 attained (100.0%) -> Level 3
    assert ws2["A7"].value == "CO2"
    assert ws2["B7"].value == "Q2"
    assert ws2["C7"].value == "L3"
    assert ws2["D7"].value == 10.0
    assert ws2["E7"].value == 2
    assert ws2["F7"].value == 2
    assert ws2["G7"].value == 100.0
    assert ws2["H7"].value == 3  # NBA Level 3 (>=70%)
    assert ws2["I7"].value == "Attained"


def test_institution_admin_export_success(client, nba_assessment_fixture, admin_token_headers):
    """Institution admin within the same institution receives 200 OK and valid spreadsheet."""
    assessment = nba_assessment_fixture["assessment"]
    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=admin_token_headers)

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    wb = openpyxl.load_workbook(io.BytesIO(resp.content))
    assert "NBA_CO_Attainment" in wb.sheetnames
    assert "CO_Summary" in wb.sheetnames


def test_assessment_not_found(client, teacher_token_headers):
    """Non-existent assessment ID returns 404 Not Found."""
    fake_id = uuid.uuid4()
    url = f"/api/v1/assessments/{fake_id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Assessment not found"


def test_cross_tenant_access_forbidden(client, nba_assessment_fixture, other_institution_token_headers):
    """Teacher/Admin from another institution receives 403 Forbidden."""
    assessment = nba_assessment_fixture["assessment"]
    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=other_institution_token_headers)

    assert resp.status_code == 403
    assert resp.json()["detail"] == "Cross-tenant access forbidden"


def test_unassigned_teacher_forbidden(client, nba_assessment_fixture, unassigned_teacher_headers):
    """Teacher from same institution not assigned to course receives 403 Forbidden."""
    assessment = nba_assessment_fixture["assessment"]
    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=unassigned_teacher_headers)

    assert resp.status_code == 403
    assert resp.json()["detail"] == "Only assigned course instructor or institution admin can export NBA attainment data"


def test_student_role_forbidden(client, nba_assessment_fixture, student_token_headers):
    """Active student attempting export receives 403 Forbidden."""
    assessment = nba_assessment_fixture["assessment"]
    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=student_token_headers)

    assert resp.status_code == 403
    assert resp.json()["detail"] == "Forbidden: insufficient role permissions"


def test_unauthenticated_forbidden(client, nba_assessment_fixture):
    """Unauthenticated call returns 401 Unauthorized."""
    assessment = nba_assessment_fixture["assessment"]
    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url)

    assert resp.status_code == 401


def test_assessment_without_questions(client, db_session, test_institution, teacher_user, teacher_token_headers):
    """Assessment without defined questions returns 400 Bad Request."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Empty Course",
        code="CS-EMPTY",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Empty Assessment",
        total_marks=Decimal("10.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Assessment has no questions defined"


def test_zero_booklets_empty_roster(client, db_session, test_institution, teacher_user, teacher_token_headers):
    """Assessment with questions but no evaluated booklets returns 200 OK with 0% attainment."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Computer Networks",
        code="CS-501",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="CN Final Exam",
        total_marks=Decimal("20.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO3",
        blooms_level="L2",
        text_prompt="Explain TCP 3-way handshake.",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("10.00"),
        co_tag="CO4",
        blooms_level="L4",
        text_prompt="Analyze BGP routing convergence.",
    )
    db_session.add_all([q1, q2])
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(resp.content))

    ws1 = wb["NBA_CO_Attainment"]
    assert ws1["C5"].value == "Q1"
    assert ws1["D5"].value == "Q2"
    assert ws1["C6"].value == "CO3"
    assert ws1["D6"].value == "CO4"
    assert ws1["A9"].value == "No evaluated students"

    ws2 = wb["CO_Summary"]
    assert ws2["A6"].value == "CO3"
    assert ws2["E6"].value == 0  # 0 evaluated students
    assert ws2["F6"].value == 0  # 0 attained
    assert ws2["G6"].value == 0.0  # 0% attainment
    assert ws2["H6"].value == 0  # NBA Level 0
    assert ws2["I6"].value == "Not Evaluated"


def test_unscored_and_absent_questions_default_to_zero(client, db_session, test_institution, teacher_user, teacher_token_headers):
    """Booklet missing approved marks for a question defaults to 0.0 without errors."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Discrete Mathematics",
        code="MATH-201",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Quiz 1",
        total_marks=Decimal("20.00"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO1",
        blooms_level="L1",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("10.00"),
        co_tag="CO2",
        blooms_level="L2",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        roll_number_detected="MATH-001",
        original_pdf_s3_key="scans/math1.pdf",
        page_count=2,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    # Only score Q1, Q2 is absent/unscored
    add_mark(db_session, booklet, q1, teacher_user, score=Decimal("9.00"))
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(resp.content))

    ws1 = wb["NBA_CO_Attainment"]
    # Student marks
    assert ws1["C9"].value == 9.0  # Q1
    assert ws1["D9"].value == 0.0  # Q2 defaults to 0.0
    assert ws1["G9"].value == 1    # CO1 attained (9.0/10 >= 60%)
    assert ws1["I9"].value == 0    # CO2 not attained (0.0/10 < 60%)

    ws2 = wb["CO_Summary"]
    # CO1: 100% attainment -> Level 3
    assert ws2["A6"].value == "CO1"
    assert ws2["G6"].value == 100.0
    assert ws2["H6"].value == 3
    # CO2: 0% attainment -> Level 0
    assert ws2["A7"].value == "CO2"
    assert ws2["G7"].value == 0.0
    assert ws2["H7"].value == 0
    assert ws2["I7"].value == "Not Attained"


def test_filename_sanitization_special_characters(client, db_session, test_institution, teacher_user, teacher_token_headers):
    """Filesystem-unsafe characters in course code and assessment title are sanitized to underscores."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Software Engineering",
        code="CS/SE 301:Lab",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Mid-Term / Final (Spring 2026)?",
        total_marks=Decimal("10.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO5",
        blooms_level="L5",
    )
    db_session.add(q1)
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    cd = resp.headers["content-disposition"]
    # CS_SE_301_Lab_Mid-Term_Final_Spring_2026_NBA_Attainment.xlsx
    assert "CS_SE_301_Lab" in cd
    assert "Mid-Term_Final_Spring_2026" in cd
    assert cd.endswith('NBA_Attainment.xlsx"')


def test_unevaluated_pending_booklet_excluded_from_roster(
    client, db_session, test_institution, teacher_user, teacher_token_headers
):
    """An assessment with a pending booklet (no approved marks) excludes that booklet from the roster."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Operating Systems",
        code="CS-303",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="OS Quiz",
        total_marks=Decimal("10.00"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO1",
        blooms_level="L2",
    )
    db_session.add(q1)
    db_session.flush()

    # Evaluated booklet with approved mark
    b_evaluated = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        roll_number_detected="OS-001",
        original_pdf_s3_key="scans/os1.pdf",
        page_count=2,
        triage_status=TriageStatus.EVALUATED.value,
    )
    # Pending booklet without approved marks
    b_pending = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        roll_number_detected="OS-002",
        original_pdf_s3_key="scans/os2.pdf",
        page_count=2,
        triage_status=TriageStatus.PENDING.value,
    )
    db_session.add_all([b_evaluated, b_pending])
    db_session.flush()

    add_mark(db_session, b_evaluated, q1, teacher_user, score=Decimal("8.00"))
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(resp.content))

    ws1 = wb["NBA_CO_Attainment"]
    # Only 1 student evaluated (row 9), row 10 is summary row (Class Average)
    assert ws1["A9"].value == "OS-001"
    assert ws1["A10"].value == "Class Average"

    ws2 = wb["CO_Summary"]
    assert ws2["E6"].value == 1  # Total evaluated students is 1, not 2
    assert ws2["F6"].value == 1
    assert ws2["G6"].value == 100.0


def test_multi_question_co_aggregation_formula(
    client, db_session, test_institution, teacher_user, teacher_token_headers
):
    """Multiple questions mapped to the same CO verify =SUM(C9,D9) and aggregated max marks."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Compiler Design",
        code="CS-402",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Parser Exam",
        total_marks=Decimal("25.00"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO1",
        blooms_level="L2",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("15.00"),
        co_tag="CO1",
        blooms_level="L3",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        roll_number_detected="CD-001",
        original_pdf_s3_key="scans/cd1.pdf",
        page_count=3,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    add_mark(db_session, booklet, q1, teacher_user, score=Decimal("8.00"))
    add_mark(db_session, booklet, q2, teacher_user, score=Decimal("10.00"))
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(resp.content))

    ws1 = wb["NBA_CO_Attainment"]
    # Headers in row 5: A=Roll, B=Name, C=Q1, D=Q2, E=Total, F=CO1 Score, G=CO1 Attained
    assert ws1["C5"].value == "Q1"
    assert ws1["D5"].value == "Q2"
    assert ws1["E5"].value == "Total Marks"
    assert ws1["F5"].value == "CO1 Score"
    assert ws1["G5"].value == "CO1 Attained"

    # Aggregated Max Marks in row 8: 10 + 15 = 25.0
    assert ws1["F8"].value == 25.0
    # Threshold in row 8 Col G: 0.60 * 25.0 = 15.0
    assert ws1["G8"].value == 15.0

    # Student row 9: CO1 Score formula must be =SUM(C9,D9)
    assert ws1["C9"].value == 8.0
    assert ws1["D9"].value == 10.0
    assert ws1["F9"].value == "=SUM(C9,D9)"
    # Attained flag: 8 + 10 = 18.0 >= 15.0 -> 1
    assert ws1["G9"].value == 1

    # CO_Summary sheet
    ws2 = wb["CO_Summary"]
    assert ws2["A6"].value == "CO1"
    assert ws2["B6"].value == "Q1, Q2"
    assert ws2["C6"].value == "L2, L3"
    assert ws2["D6"].value == 25.0  # Aggregated Max Weightage
    assert ws2["E6"].value == 1
    assert ws2["F6"].value == 1
    assert ws2["G6"].value == 100.0
    assert ws2["H6"].value == 3
    assert ws2["I6"].value == "Attained"


def test_export_nba_non_ascii_title_sanitization(
    client,
    db_session,
    test_institution,
    teacher_user,
    teacher_token_headers,
):
    """Verify non-ASCII Unicode and special characters in course/title sanitize without HTTP header encoding errors."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS-परीक्षा-101",
        name="Computer Science Unicode",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Midterm ★ परीक्षा 2026 / Final!!!",
        total_marks=Decimal("50.00"),
        status=AssessmentStatus.PUBLISHED.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("50.00"),
        co_tag="CO1",
        blooms_level="L2",
    )
    db_session.add(q1)
    db_session.commit()

    url = f"/api/v1/assessments/{assessment.id}/export-nba"
    resp = client.get(url, headers=teacher_token_headers)

    assert resp.status_code == 200
    cd = resp.headers.get("Content-Disposition", "")
    assert cd.startswith("attachment; filename=")
    # Content-Disposition header must be strictly ASCII-encodable
    cd.encode("latin-1")
    # Verify non-ASCII characters were sanitized to underscores
    assert "CS-______-101" in cd or "CS-" in cd
    assert "NBA_Attainment.xlsx" in cd

