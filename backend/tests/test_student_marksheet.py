from datetime import datetime, timezone
from decimal import Decimal
import uuid
import pytest
from app.core.security import create_access_token
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.evaluation import ApprovedMark, ExtractedSegment, ProvisionalJudgment
from app.models.user import User, UserRole


def create_student_token(student: User, scope: str = "student:results:read") -> dict:
    token = create_access_token(
        data={
            "sub": str(student.id),
            "institution_id": str(student.institution_id),
            "role": UserRole.STUDENT.value,
            "scope": scope,
            "token_type": "student_access",
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def evaluated_assessment_setup(db_session, test_institution, teacher_user, student_user):
    # 1. Course
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        code="CS301",
        name="Algorithms & Data Structures",
        instructor_id=teacher_user.id,
    )
    db_session.add(course)
    db_session.flush()

    # 2. Enrollment
    enrollment = Enrollment(
        course_id=course.id,
        student_id=student_user.id,
    )
    db_session.add(enrollment)
    db_session.flush()

    # 3. Assessment
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Mid-Term Examination",
        total_marks=Decimal("50.0"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    # 4. Questions & Rubric
    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("20.0"),
        co_tag="CO1",
        blooms_level="L3",
        text_prompt="Explain AVL Tree rotations with diagrams.",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("30.0"),
        co_tag="CO2",
        blooms_level="L4",
        text_prompt="Derive the time complexity of QuickSort average vs worst case.",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    c1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=1,
        description="AVL balance factor condition",
        marks=Decimal("10.0"),
    )
    c2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=2,
        description="Left-Right rotation steps",
        marks=Decimal("10.0"),
    )
    db_session.add_all([c1, c2])
    db_session.flush()

    # 5. Booklet
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-001",
        original_pdf_s3_key="booklets/cs301_student1_scanned.pdf",
        page_count=6,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    # 6. Extracted Segment and Provisional AI Judgment (MUST BE SCRUBBED)
    segment = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q1.id,
        page_number=1,
        extracted_text="Student wrote: balance factor = height(left) - height(right)",
        diagram_detected=False,
        ocr_confidence=Decimal("95.5"),
    )
    db_session.add(segment)
    db_session.flush()

    provisional = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=segment.id,
        criterion_id=c1.id,
        suggested_marks=Decimal("9.0"),
        confidence_score=Decimal("0.92"),
        evidence_text="Balance factor formula is correctly stated.",
        reasoning="Internal AI reasoning: student clearly understands AVL invariant.",
        requires_manual_review=False,
    )
    db_session.add(provisional)
    db_session.flush()

    # 7. Approved Marks by Teacher
    mark1 = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q1.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("18.5"),
        teacher_feedback="Great clarity on AVL rotation proofs.",
        approved_at=datetime.now(timezone.utc),
    )
    mark2 = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q2.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("26.0"),
        teacher_feedback="Clear recurrence relations and recursion tree derivation.",
        approved_at=datetime.now(timezone.utc),
    )
    db_session.add_all([mark1, mark2])
    db_session.flush()

    return {
        "course": course,
        "assessment": assessment,
        "booklet": booklet,
        "questions": [q1, q2],
        "marks": [mark1, mark2],
        "provisional": provisional,
    }


def test_get_marksheet_by_assessment_id_success(
    client, student_user, evaluated_assessment_setup
):
    headers = create_student_token(student_user)
    assessment = evaluated_assessment_setup["assessment"]
    booklet = evaluated_assessment_setup["booklet"]

    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()

    # Booklet check
    assert data["booklet"]["id"] == str(booklet.id)
    assert data["booklet"]["page_count"] == 6
    assert data["booklet"]["triage_status"] == TriageStatus.EVALUATED.value
    assert "presigned_pdf_url" in data["booklet"]
    assert len(data["booklet"]["presigned_pdf_url"]) > 0
    assert "X-Amz-Expires=900" in data["booklet"]["presigned_pdf_url"]

    # Assessment summary check
    assert data["assessment"]["id"] == str(assessment.id)
    assert data["assessment"]["title"] == "Mid-Term Examination"
    assert float(data["assessment"]["total_marks"]) == 50.0
    assert float(data["assessment"]["total_obtained_marks"]) == 44.5
    assert float(data["assessment"]["percentage"]) == 89.0

    # Student info check
    assert data["student"]["id"] == str(student_user.id)
    assert data["student"]["full_name"] == student_user.full_name
    assert data["student"]["roll_number"] == student_user.roll_number

    # Questions check
    assert len(data["questions"]) == 2
    q1_data = data["questions"][0]
    assert q1_data["question_number"] == 1
    assert float(q1_data["max_marks"]) == 20.0
    assert q1_data["co_tag"] == "CO1"
    assert q1_data["blooms_level"] == "L3"
    assert q1_data["approved_mark"] is not None
    assert float(q1_data["approved_mark"]["final_score"]) == 18.5
    assert q1_data["approved_mark"]["teacher_feedback"] == "Great clarity on AVL rotation proofs."
    assert q1_data["approved_mark"]["evaluator_name"] == "Prof. Alan Turing"

    q2_data = data["questions"][1]
    assert q2_data["question_number"] == 2
    assert float(q2_data["approved_mark"]["final_score"]) == 26.0

    # RIGOROUS PROVISIONAL AI SCRUBBING VERIFICATION
    # Ensure zero leak of internal AI tags, provisional judgments, confidence scores, reasoning
    raw_json_str = response.text.lower()
    assert "provisional_judgments" not in raw_json_str
    assert "confidence_score" not in raw_json_str
    assert "suggested_marks" not in raw_json_str
    assert "internal ai reasoning" not in raw_json_str
    assert "evidence_text" not in raw_json_str


def test_get_marksheet_by_booklet_id_success(
    client, student_user, evaluated_assessment_setup
):
    headers = create_student_token(student_user)
    booklet = evaluated_assessment_setup["booklet"]

    response = client.get(
        f"/api/v1/student/booklets/{booklet.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["booklet"]["id"] == str(booklet.id)
    assert float(data["assessment"]["total_obtained_marks"]) == 44.5


def test_cross_student_booklet_access_forbidden(
    client, db_session, test_institution, evaluated_assessment_setup
):
    # Create another student (Student B)
    student_b = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="bob@apex.edu",
        full_name="Bob Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-002",
        is_active=True,
    )
    db_session.add(student_b)
    db_session.flush()

    headers_b = create_student_token(student_b)
    booklet_a = evaluated_assessment_setup["booklet"]

    # Student B attempts to access Student A's booklet
    response = client.get(
        f"/api/v1/student/booklets/{booklet_a.id}/marksheet",
        headers=headers_b,
    )
    assert response.status_code == 403
    assert "Access forbidden" in response.json()["detail"]


def test_student_marksheet_assessment_no_booklet(
    client, db_session, test_institution, student_user, teacher_user
):
    # Assessment with no booklet for this student
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        code="CS302",
        name="Operating Systems",
        instructor_id=teacher_user.id,
    )
    db_session.add(course)
    db_session.flush()

    enrollment = Enrollment(
        course_id=course.id,
        student_id=student_user.id,
    )
    db_session.add(enrollment)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="OS Final Exam",
        total_marks=Decimal("100.0"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    headers = create_student_token(student_user)
    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 404
    assert "No marksheet found" in response.json()["detail"]


def test_student_marksheet_unevaluated_booklet(
    client, db_session, test_institution, student_user, teacher_user
):
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        code="CS303",
        name="Database Systems",
        instructor_id=teacher_user.id,
    )
    db_session.add(course)
    db_session.flush()

    enrollment = Enrollment(
        course_id=course.id,
        student_id=student_user.id,
    )
    db_session.add(enrollment)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="DB Midterm",
        total_marks=Decimal("40.0"),
        status=AssessmentStatus.GRADING.value,
    )
    db_session.add(assessment)
    db_session.flush()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        original_pdf_s3_key="booklets/unevaluated.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.flush()

    headers = create_student_token(student_user)
    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 404
    assert "Assessment results are not yet available" in response.json()["detail"]


def test_student_marksheet_unauthenticated(client, evaluated_assessment_setup):
    assessment = evaluated_assessment_setup["assessment"]
    response = client.get(f"/api/v1/student/assessments/{assessment.id}/marksheet")
    assert response.status_code == 401


def test_student_marksheet_missing_scope(client, student_user, evaluated_assessment_setup):
    # Token without "student:results:read"
    headers = create_student_token(student_user, scope="other:scope")
    assessment = evaluated_assessment_setup["assessment"]
    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient permissions"


def test_student_marksheet_teacher_role_rejected(
    client, teacher_token_headers, evaluated_assessment_setup
):
    assessment = evaluated_assessment_setup["assessment"]
    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=teacher_token_headers,
    )
    assert response.status_code == 403


def test_student_marksheet_cross_tenant_forbidden(
    client, db_session, other_institution, evaluated_assessment_setup
):
    # Student in other institution
    other_student = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email="student@horizon.edu",
        full_name="Charlie Horizon",
        role=UserRole.STUDENT.value,
        roll_number="HZ-001",
        is_active=True,
    )
    db_session.add(other_student)
    db_session.flush()

    headers = create_student_token(other_student)
    assessment = evaluated_assessment_setup["assessment"]
    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 403
    assert "Cross-tenant access forbidden" in response.json()["detail"]


def test_student_marksheet_unenrolled_student_forbidden(
    client, db_session, test_institution, evaluated_assessment_setup
):
    # Student in same institution but NOT enrolled in the course
    unenrolled_student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unenrolled@test.edu",
        full_name="Dave Unenrolled",
        role=UserRole.STUDENT.value,
        roll_number="CS-999",
        is_active=True,
    )
    db_session.add(unenrolled_student)
    db_session.flush()

    headers = create_student_token(unenrolled_student)
    assessment = evaluated_assessment_setup["assessment"]
    response = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers,
    )
    assert response.status_code == 403
    assert "Student is not enrolled in this course" in response.json()["detail"]

