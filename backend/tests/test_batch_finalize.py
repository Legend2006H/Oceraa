from datetime import datetime, timezone
from decimal import Decimal
import uuid
import pytest

from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import (
    ApprovedMark,
    ExtractedSegment,
    MarkRevisionAudit,
    ProvisionalJudgment,
)
from app.models.user import User, UserRole
from tests.conftest import create_token_headers_for_user


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.batch.teacher@apex.edu",
        full_name="Prof. Other Instructor",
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


def add_approved_mark(db_session, booklet, question, evaluator, score=Decimal("8.50")):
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
def batch_finalize_fixture(db_session, test_institution, teacher_user, student_user):
    """Seed course, assessment, questions, rubric criteria, and two booklets with approved marks."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Operating Systems",
        code="CS401",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="OS Midterm Exam",
        total_marks=Decimal("20.00"),
        status=AssessmentStatus.GRADING.value,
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
        text_prompt="Explain virtual memory page replacement.",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("10.00"),
        co_tag="CO2",
        blooms_level="L3",
        text_prompt="Implement Peterson's solution.",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    rc1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=1,
        description="Page replacement concept",
        marks=Decimal("10.00"),
    )
    rc2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q2.id,
        criterion_order=1,
        description="Peterson mutual exclusion proof",
        marks=Decimal("10.00"),
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    b1 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-001",
        original_pdf_s3_key=f"scans/b1-{uuid.uuid4()}.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    b2 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-002",
        original_pdf_s3_key=f"scans/b2-{uuid.uuid4()}.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add_all([b1, b2])
    db_session.flush()

    # Give both booklets approved marks for both questions
    for b in [b1, b2]:
        for q, score in [(q1, Decimal("8.50")), (q2, Decimal("9.00"))]:
            add_approved_mark(db_session, b, q, teacher_user, score)

    db_session.commit()

    return {
        "course": course,
        "assessment": assessment,
        "questions": [q1, q2],
        "rubric_criteria": [rc1, rc2],
        "booklets": [b1, b2],
        "teacher_user": teacher_user,
        "student_user": student_user,
    }


def test_batch_finalize_happy_path(client, teacher_token_headers, batch_finalize_fixture, db_session):
    """Happy path: All booklets evaluated and scored -> transitions assessment to REVIEW_READY."""
    assessment = batch_finalize_fixture["assessment"]

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["id"] == str(assessment.id)
    assert data["assessment_id"] == str(assessment.id)
    assert data["course_id"] == str(assessment.course_id)
    assert data["teacher_id"] == str(assessment.teacher_id)
    assert data["title"] == assessment.title
    assert Decimal(str(data["total_marks"])) == Decimal("20.00")
    assert data["status"] == "REVIEW_READY"
    assert data["total_booklets"] == 2
    assert "finalized_at" in data
    assert "REVIEW_READY" in data["message"]

    # Verify database persistence
    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.REVIEW_READY.value


def test_batch_finalize_trailing_slash_alias(client, teacher_token_headers, batch_finalize_fixture, db_session):
    """Verify endpoint trailing slash alias works identically."""
    assessment = batch_finalize_fixture["assessment"]

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch/",
        headers=teacher_token_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "REVIEW_READY"


def test_batch_finalize_unassigned_scores_blocked(client, teacher_token_headers, batch_finalize_fixture, db_session):
    """Deterministic guard: Booklet missing score for Question 2 blocks finalization with HTTP 400."""
    assessment = batch_finalize_fixture["assessment"]
    q1 = batch_finalize_fixture["questions"][0]
    student_user = batch_finalize_fixture["student_user"]
    teacher_user = batch_finalize_fixture["teacher_user"]

    # Create a 3rd booklet with EVALUATED triage, but only Question 1 scored
    b3 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-003",
        original_pdf_s3_key=f"scans/b3-{uuid.uuid4()}.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(b3)
    db_session.flush()

    # Only score Question 1 for b3 (Question 2 remains unassigned)
    add_approved_mark(db_session, b3, q1, teacher_user, score=Decimal("7.00"))
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "Cannot finalize batch" in detail
    assert str(b3.id) in detail
    assert "unassigned scores for Question(s): [2]" in detail

    # Assessment status remains GRADING
    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.GRADING.value


def test_batch_finalize_unreadable_triage_blocked(client, teacher_token_headers, batch_finalize_fixture, db_session):
    """Deterministic guard: Booklet with FLAGGED_UNREADABLE blocks finalization with HTTP 400."""
    assessment = batch_finalize_fixture["assessment"]
    b1 = batch_finalize_fixture["booklets"][0]

    b1.triage_status = TriageStatus.FLAGGED_UNREADABLE.value
    db_session.add(b1)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "Cannot finalize batch" in detail
    assert str(b1.id) in detail
    assert "booklet flagged as unreadable" in detail
    assert "FLAGGED_UNREADABLE" in detail

    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.GRADING.value


@pytest.mark.parametrize("status_val", [TriageStatus.READY.value, TriageStatus.PENDING.value])
def test_batch_finalize_pending_or_ready_triage_blocked(
    client, teacher_token_headers, batch_finalize_fixture, db_session, status_val
):
    """Deterministic guard: Booklet with READY or PENDING triage blocks finalization with HTTP 400."""
    assessment = batch_finalize_fixture["assessment"]
    b1 = batch_finalize_fixture["booklets"][0]

    b1.triage_status = status_val
    db_session.add(b1)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "Cannot finalize batch" in detail
    assert str(b1.id) in detail
    assert "booklet evaluation is incomplete" in detail

    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.GRADING.value


def test_batch_finalize_unreviewed_diagram_blocked(client, teacher_token_headers, batch_finalize_fixture, db_session):
    """Deterministic guard: Diagram detected on unapproved question blocks finalization."""
    assessment = batch_finalize_fixture["assessment"]
    q1 = batch_finalize_fixture["questions"][0]
    q2 = batch_finalize_fixture["questions"][1]
    student_user = batch_finalize_fixture["student_user"]
    teacher_user = batch_finalize_fixture["teacher_user"]

    # Create booklet with Question 1 approved, Question 2 unapproved with diagram detected
    b_diag = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-004",
        original_pdf_s3_key=f"scans/bdiag-{uuid.uuid4()}.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(b_diag)
    db_session.flush()

    add_approved_mark(db_session, b_diag, q1, teacher_user, score=Decimal("6.00"))

    # Add segment for Question 2 with diagram_detected = True
    seg = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=b_diag.id,
        question_id=q2.id,
        page_number=2,
        diagram_detected=True,
    )
    db_session.add(seg)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "unreviewed diagram detected for Question 2" in detail

    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.GRADING.value


def test_batch_finalize_unreviewed_manual_review_flag_blocked(
    client, teacher_token_headers, batch_finalize_fixture, db_session
):
    """Deterministic guard: requires_manual_review on unapproved question blocks finalization."""
    assessment = batch_finalize_fixture["assessment"]
    q1 = batch_finalize_fixture["questions"][0]
    q2 = batch_finalize_fixture["questions"][1]
    rc2 = batch_finalize_fixture["rubric_criteria"][1]
    student_user = batch_finalize_fixture["student_user"]
    teacher_user = batch_finalize_fixture["teacher_user"]

    # Create booklet with Question 1 approved, Question 2 unapproved with manual review flag
    b_manual = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-005",
        original_pdf_s3_key=f"scans/bmanual-{uuid.uuid4()}.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(b_manual)
    db_session.flush()

    add_approved_mark(db_session, b_manual, q1, teacher_user, score=Decimal("6.00"))

    # Add segment with provisional judgment requiring manual review for Question 2
    seg = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=b_manual.id,
        question_id=q2.id,
        page_number=2,
        diagram_detected=False,
    )
    db_session.add(seg)
    db_session.flush()

    pj = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=seg.id,
        criterion_id=rc2.id,
        suggested_marks=Decimal("5.00"),
        confidence_score=Decimal("0.40"),
        evidence_text="Incomplete proof steps",
        reasoning="Handwriting ambiguous",
        requires_manual_review=True,
    )
    db_session.add(pj)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "manual review flag unresolved for Question 2" in detail

    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.GRADING.value


@pytest.mark.parametrize(
    "invalid_status",
    [
        AssessmentStatus.DRAFT.value,
        AssessmentStatus.INGESTING.value,
        AssessmentStatus.REVIEW_READY.value,
        AssessmentStatus.PUBLISHED.value,
    ],
)
def test_batch_finalize_invalid_assessment_status_rejected(
    client, teacher_token_headers, batch_finalize_fixture, db_session, invalid_status
):
    """Status precondition: Reject finalization if assessment is not in GRADING status."""
    assessment = batch_finalize_fixture["assessment"]
    assessment.status = invalid_status
    db_session.add(assessment)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "must be in GRADING status to finalize" in detail


def test_batch_finalize_cross_tenant_forbidden(client, other_institution_token_headers, batch_finalize_fixture):
    """Institutional multi-tenancy: Reject cross-institution teacher with HTTP 403."""
    assessment = batch_finalize_fixture["assessment"]

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=other_institution_token_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"


def test_batch_finalize_unassigned_teacher_forbidden(client, unassigned_teacher_headers, batch_finalize_fixture):
    """RBAC: Reject teacher who is not assigned to course with HTTP 403."""
    assessment = batch_finalize_fixture["assessment"]

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=unassigned_teacher_headers,
    )
    assert response.status_code == 403
    assert "Only assigned course instructor or institution admin can finalize assessment batch" in response.json()["detail"]


def test_batch_finalize_student_forbidden(client, student_token_headers, batch_finalize_fixture):
    """RBAC: Reject student role with HTTP 403."""
    assessment = batch_finalize_fixture["assessment"]

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=student_token_headers,
    )
    assert response.status_code == 403


def test_batch_finalize_institution_admin_success(client, admin_token_headers, batch_finalize_fixture, db_session):
    """RBAC: Institution Admin can successfully finalize batch for any course in their institution."""
    assessment = batch_finalize_fixture["assessment"]

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=admin_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "REVIEW_READY"
    assert data["total_booklets"] == 2

    db_session.expire_all()
    refreshed = db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    assert refreshed.status == AssessmentStatus.REVIEW_READY.value


def test_batch_finalize_not_found(client, teacher_token_headers):
    """Not found: Non-existent UUID returns HTTP 404."""
    random_id = uuid.uuid4()
    response = client.post(
        f"/api/v1/assessments/{random_id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Assessment not found"


def test_batch_finalize_empty_booklets_blocked(client, teacher_token_headers, db_session, test_institution, teacher_user):
    """Empty assessment guard: Assessment with 0 booklets returns HTTP 400."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Empty Course",
        code="CS000",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Empty Exam",
        total_marks=Decimal("10.00"),
        status=AssessmentStatus.GRADING.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO1",
        blooms_level="L1",
        text_prompt="Question text",
    )
    db_session.add(q)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot finalize batch: no student booklets found for this assessment."


def test_batch_finalize_empty_questions_blocked(client, teacher_token_headers, db_session, test_institution, teacher_user):
    """Empty assessment guard: Assessment with 0 questions returns HTTP 400."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="No Questions Course",
        code="CS001",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="No Questions Exam",
        total_marks=Decimal("10.00"),
        status=AssessmentStatus.GRADING.value,
    )
    db_session.add(assessment)
    db_session.commit()

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot finalize batch: no questions defined for this assessment."


def test_batch_finalize_preserves_existing_marks_and_audits(
    client, teacher_token_headers, batch_finalize_fixture, db_session
):
    """Never modify or delete existing approved_marks or mark_revision_audits during batch finalization."""
    assessment = batch_finalize_fixture["assessment"]

    marks_before = db_session.query(ApprovedMark).all()
    audits_before = db_session.query(MarkRevisionAudit).all()
    assert len(marks_before) == 4
    assert len(audits_before) == 4

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/finalize-batch",
        headers=teacher_token_headers,
    )
    assert response.status_code == 200

    db_session.expire_all()
    marks_after = db_session.query(ApprovedMark).all()
    audits_after = db_session.query(MarkRevisionAudit).all()
    assert len(marks_after) == 4
    assert len(audits_after) == 4

    marks_before_dict = {m.id: (m.final_score, m.question_id, m.booklet_id) for m in marks_before}
    marks_after_dict = {m.id: (m.final_score, m.question_id, m.booklet_id) for m in marks_after}
    assert marks_before_dict == marks_after_dict

    audits_before_dict = {a.id: (a.previous_score, a.new_score, a.change_reason) for a in audits_before}
    audits_after_dict = {a.id: (a.previous_score, a.new_score, a.change_reason) for a in audits_after}
    assert audits_before_dict == audits_after_dict
