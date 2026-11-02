from decimal import Decimal
from unittest.mock import patch
import uuid
import pytest

from app.core.security import get_password_hash
from app.core.storage import generate_presigned_url
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ExtractedSegment, ProvisionalJudgment
from app.models.user import User, UserRole
from tests.conftest import create_token_headers_for_user


def test_generate_presigned_url():
    """Verify pre-signed URL generator sets bucket, key, and 900s expiration."""
    with patch("app.core.storage.get_s3_client") as mock_get_client:
        mock_s3 = mock_get_client.return_value
        mock_s3.generate_presigned_url.return_value = (
            "https://s3.ap-south-1.amazonaws.com/oceraa-scans/booklet_1.pdf?X-Amz-Expires=900&signature=abc"
        )

        url = generate_presigned_url(s3_key="scans/booklet_1.pdf", expires_in=900)
        assert "booklet_1.pdf" in url
        mock_s3.generate_presigned_url.assert_called_once_with(
            ClientMethod="get_object",
            Params={"Bucket": "oceraa-scans", "Key": "scans/booklet_1.pdf"},
            ExpiresIn=900,
        )


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.evaluation.teacher@apex.edu",
        full_name="Prof. Unassigned Evaluation",
        hashed_password=get_password_hash("teacherpass123"),
        role=UserRole.TEACHER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def unassigned_teacher_headers(unassigned_teacher) -> dict:
    return create_token_headers_for_user(unassigned_teacher)


@pytest.fixture
def assessment_setup(db_session, test_institution, teacher_user, student_user):
    """Seed course, assessment, question, rubric, booklet, and extracted segments."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Data Structures",
        code="CS201",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Mid-Term Examination",
        total_marks=Decimal("10.00"),
        status=AssessmentStatus.GRADING.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("5.00"),
        co_tag="CO1",
        blooms_level="L2",
        text_prompt="Explain AVL tree rotations.",
    )
    db_session.add(q1)
    db_session.flush()

    rc1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=1,
        description="Definition of balance factor",
        marks=Decimal("2.00"),
        accepted_alternatives="Height diff formula",
    )
    rc2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=2,
        description="Single and double rotation cases",
        marks=Decimal("3.00"),
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-001",
        original_pdf_s3_key="scans/booklet_cs001.pdf",
        page_count=4,
        triage_status=TriageStatus.READY.value,
    )
    db_session.add(booklet)
    db_session.flush()

    seg1 = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q1.id,
        page_number=1,
        bounding_box={"x": 0.12, "y": 0.25, "width": 0.75, "height": 0.15},
        extracted_text="Balance factor is the difference between left and right subtree heights.",
        diagram_detected=False,
        ocr_confidence=Decimal("0.95"),
    )
    seg2 = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q1.id,
        page_number=2,
        bounding_box={"x": 0.10, "y": 0.45, "width": 0.80, "height": 0.35},
        extracted_text="Tree diagram showing RR rotation",
        diagram_detected=True,
        ocr_confidence=Decimal("0.80"),
    )
    db_session.add_all([seg1, seg2])
    db_session.flush()

    pj1 = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=seg1.id,
        criterion_id=rc1.id,
        suggested_marks=Decimal("2.00"),
        confidence_score=Decimal("0.92"),
        evidence_text="Balance factor is the difference between left and right subtree heights.",
        reasoning="Correctly stated AVL balance factor definition.",
        requires_manual_review=False,
    )
    pj2 = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=seg2.id,
        criterion_id=rc2.id,
        suggested_marks=Decimal("1.50"),
        confidence_score=Decimal("0.60"),
        evidence_text="Tree diagram showing RR rotation",
        reasoning="Diagram detected requiring spatial verification.",
        requires_manual_review=True,
    )
    db_session.add_all([pj1, pj2])
    db_session.commit()

    return {
        "course": course,
        "assessment": assessment,
        "question": q1,
        "criteria": [rc1, rc2],
        "booklet": booklet,
        "segments": [seg1, seg2],
        "judgments": [pj1, pj2],
    }


def test_get_booklet_evaluation_success(client, teacher_token_headers, assessment_setup):
    """Test successful retrieval of evaluation workbench data."""
    booklet_id = assessment_setup["booklet"].id

    with patch("app.api.v1.booklets.generate_presigned_url") as mock_url:
        mock_url.return_value = "https://s3.ap-south-1.amazonaws.com/oceraa-scans/booklet.pdf?sig=test"

        response = client.get(
            f"/api/v1/booklets/{booklet_id}/evaluation",
            headers=teacher_token_headers,
        )

        assert response.status_code == 200
        data = response.json()

        # Check booklet detail
        booklet = data["booklet"]
        assert booklet["id"] == str(booklet_id)
        assert booklet["presigned_pdf_url"] == "https://s3.ap-south-1.amazonaws.com/oceraa-scans/booklet.pdf?sig=test"
        assert booklet["roll_number_detected"] == "CS-2026-001"
        assert booklet["page_count"] == 4

        # Check assessment summary
        assessment = data["assessment"]
        assert assessment["title"] == "Mid-Term Examination"
        assert float(assessment["total_marks"]) == 10.0

        # Check questions and criteria
        questions = data["questions"]
        assert len(questions) == 1
        assert questions[0]["question_number"] == 1
        assert len(questions[0]["rubric_criteria"]) == 2

        # Check segments and provisional judgments
        segments = data["segments"]
        assert len(segments) == 2
        seg1 = next(s for s in segments if s["page_number"] == 1)
        assert seg1["bounding_box"] == {"x": 0.12, "y": 0.25, "width": 0.75, "height": 0.15}
        assert seg1["diagram_detected"] is False
        assert len(seg1["provisional_judgments"]) == 1
        assert float(seg1["provisional_judgments"][0]["suggested_marks"]) == 2.0
        assert seg1["provisional_judgments"][0]["requires_manual_review"] is False

        seg2 = next(s for s in segments if s["page_number"] == 2)
        assert seg2["diagram_detected"] is True
        assert len(seg2["provisional_judgments"]) == 1
        assert seg2["provisional_judgments"][0]["requires_manual_review"] is True

        mock_url.assert_called_once_with(
            s3_key=assessment_setup["booklet"].original_pdf_s3_key,
            expires_in=900,
        )


def test_get_booklet_evaluation_unassigned_teacher_forbidden(
    client, unassigned_teacher_headers, assessment_setup
):
    """Test unassigned teacher from the same institution is rejected with 403."""
    booklet_id = assessment_setup["booklet"].id

    response = client.get(
        f"/api/v1/booklets/{booklet_id}/evaluation",
        headers=unassigned_teacher_headers,
    )
    assert response.status_code == 403
    assert (
        "Only assigned course instructor or institution admin can access evaluation workbench"
        in response.json()["detail"]
    )


def test_get_booklet_evaluation_admin_access(client, admin_token_headers, assessment_setup):
    """Test institutional admin can access evaluation workbench."""
    booklet_id = assessment_setup["booklet"].id

    with patch("app.api.v1.booklets.generate_presigned_url") as mock_url:
        mock_url.return_value = "https://s3.ap-south-1.amazonaws.com/oceraa-scans/booklet.pdf?sig=test"

        response = client.get(
            f"/api/v1/booklets/{booklet_id}/evaluation",
            headers=admin_token_headers,
        )
        assert response.status_code == 200


def test_get_booklet_evaluation_cross_tenant_forbidden(
    client, other_institution_token_headers, assessment_setup
):
    """Test cross-tenant access is rejected with 403."""
    booklet_id = assessment_setup["booklet"].id

    response = client.get(
        f"/api/v1/booklets/{booklet_id}/evaluation",
        headers=other_institution_token_headers,
    )
    assert response.status_code == 403
    assert "Cross-tenant access forbidden" in response.json()["detail"]


def test_get_booklet_evaluation_student_forbidden(
    client, student_token_headers, assessment_setup
):
    """Test student role is rejected with 403."""
    booklet_id = assessment_setup["booklet"].id

    response = client.get(
        f"/api/v1/booklets/{booklet_id}/evaluation",
        headers=student_token_headers,
    )
    assert response.status_code == 403


def test_get_booklet_evaluation_not_found(client, teacher_token_headers):
    """Test non-existent booklet returns 404."""
    random_id = uuid.uuid4()
    response = client.get(
        f"/api/v1/booklets/{random_id}/evaluation",
        headers=teacher_token_headers,
    )
    assert response.status_code == 404
