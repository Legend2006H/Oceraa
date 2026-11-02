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
        email="unassigned.audit.teacher@apex.edu",
        full_name="Prof. Unassigned Audit",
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
def audit_test_setup(db_session, test_institution, teacher_user, student_user):
    """Seed course, assessment, questions, rubric, booklet, segments, and provisional judgments."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Computer Architecture",
        code="CS301",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Mid-Term Assessment",
        total_marks=Decimal("15.00"),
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
        text_prompt="Explain pipelining hazards.",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("10.00"),
        co_tag="CO2",
        blooms_level="L3",
        text_prompt="Design a 4-bit carry lookahead adder.",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    rc1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=1,
        description="Hazard classification",
        marks=Decimal("2.00"),
    )
    rc2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=2,
        description="Resolution mechanisms",
        marks=Decimal("3.00"),
    )
    rc3 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q2.id,
        criterion_order=1,
        description="Boolean logic equations",
        marks=Decimal("5.00"),
    )
    rc4 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q2.id,
        criterion_order=2,
        description="Gate schematic diagram",
        marks=Decimal("5.00"),
    )
    db_session.add_all([rc1, rc2, rc3, rc4])
    db_session.flush()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-001",
        original_pdf_s3_key="scans/cs301_booklet_001.pdf",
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
        bounding_box={"x": 0.1, "y": 0.1, "width": 0.8, "height": 0.3},
        extracted_text="Structural, data, and control hazards explained.",
        diagram_detected=False,
        ocr_confidence=Decimal("0.96"),
    )
    seg2 = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q2.id,
        page_number=2,
        bounding_box={"x": 0.15, "y": 0.2, "width": 0.7, "height": 0.5},
        extracted_text="Generate and propagate logic equations derived.",
        diagram_detected=False,
        ocr_confidence=Decimal("0.92"),
    )
    db_session.add_all([seg1, seg2])
    db_session.flush()

    pj1 = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=seg1.id,
        criterion_id=rc1.id,
        suggested_marks=Decimal("2.00"),
        confidence_score=Decimal("0.90"),
        evidence_text="Hazards defined accurately.",
        reasoning="Complete classification.",
        requires_manual_review=False,
    )
    pj2 = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=seg1.id,
        criterion_id=rc2.id,
        suggested_marks=Decimal("2.50"),
        confidence_score=Decimal("0.85"),
        evidence_text="Forwarding and stalling noted.",
        reasoning="Good explanation.",
        requires_manual_review=False,
    )
    pj3 = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=seg2.id,
        criterion_id=rc3.id,
        suggested_marks=Decimal("4.00"),
        confidence_score=Decimal("0.88"),
        evidence_text="P and G equations given.",
        reasoning="Minor algebra typo.",
        requires_manual_review=False,
    )
    db_session.add_all([pj1, pj2, pj3])
    db_session.commit()

    return {
        "course": course,
        "assessment": assessment,
        "booklet": booklet,
        "q1": q1,
        "q2": q2,
        "seg1": seg1,
        "seg2": seg2,
        "rc1": rc1,
        "rc2": rc2,
        "rc3": rc3,
        "rc4": rc4,
    }


def test_score_override_creates_approved_mark_and_audit(client, db_session, audit_test_setup, teacher_token_headers, teacher_user):
    """Test initial mark override creates approved_marks and first audit record."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    payload = {
        "question_id": str(q1.id),
        "score": 4.0,
        "change_reason": "Teacher adjusted mark for detailed clarity",
        "teacher_feedback": "Well explained",
    }
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json=payload,
        headers=teacher_token_headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert float(data["final_score"]) == 4.0
    assert data["booklet_id"] == str(booklet.id)
    assert data["question_id"] == str(q1.id)
    assert data["evaluator_id"] == str(teacher_user.id)
    assert data["teacher_feedback"] == "Well explained"
    assert len(data["revision_audits"]) == 1
    assert data["revision_audits"][0]["previous_score"] is None
    assert float(data["revision_audits"][0]["new_score"]) == 4.0
    assert data["revision_audits"][0]["change_reason"] == "Teacher adjusted mark for detailed clarity"

    # Verify database persistence
    approved_mark = db_session.query(ApprovedMark).filter(
        ApprovedMark.booklet_id == booklet.id,
        ApprovedMark.question_id == q1.id,
    ).first()
    assert approved_mark is not None
    assert approved_mark.final_score == Decimal("4.00")

    audits = db_session.query(MarkRevisionAudit).filter(
        MarkRevisionAudit.approved_mark_id == approved_mark.id
    ).all()
    assert len(audits) == 1
    assert audits[0].previous_score is None
    assert audits[0].new_score == Decimal("4.00")
    assert audits[0].modifier_id == teacher_user.id


def test_score_override_updates_score_and_appends_audit(client, db_session, audit_test_setup, teacher_token_headers, teacher_user):
    """Test updating existing approved mark updates score and appends audit record."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    # Initial override
    client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 3.5, "change_reason": "Initial score"},
        headers=teacher_token_headers,
    )

    # Second override
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 4.5, "change_reason": "Added credit for diagram"},
        headers=teacher_token_headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert float(data["final_score"]) == 4.5

    # Check 2 audit logs in append-only table
    audits = (
        db_session.query(MarkRevisionAudit)
        .join(ApprovedMark)
        .filter(ApprovedMark.booklet_id == booklet.id, ApprovedMark.question_id == q1.id)
        .order_by(MarkRevisionAudit.timestamp.asc())
        .all()
    )
    assert len(audits) == 2
    assert audits[0].previous_score is None
    assert audits[0].new_score == Decimal("3.50")
    assert audits[0].change_reason == "Initial score"

    assert audits[1].previous_score == Decimal("3.50")
    assert audits[1].new_score == Decimal("4.50")
    assert audits[1].change_reason == "Added credit for diagram"


def test_score_override_validations(client, audit_test_setup, teacher_token_headers):
    """Test validation constraints: negative marks, exceeding max marks, not found."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    # Reject score exceeding max marks (q1 max is 5.0)
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 6.0},
        headers=teacher_token_headers,
    )
    assert res.status_code == 400
    assert "exceeds" in res.json()["detail"].lower()

    # Reject negative score
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": -1.0},
        headers=teacher_token_headers,
    )
    assert res.status_code == 400
    assert "negative" in res.json()["detail"].lower()

    # Reject question from another assessment
    random_qid = uuid.uuid4()
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(random_qid), "score": 3.0},
        headers=teacher_token_headers,
    )
    assert res.status_code == 404


def test_audit_update_immutability_enforced(db_session, audit_test_setup, teacher_user):
    """Verify updating a mark_revision_audits row raises ValueError."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    app_mark = ApprovedMark(
        booklet_id=booklet.id,
        question_id=q1.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("4.00"),
    )
    db_session.add(app_mark)
    db_session.flush()

    audit = MarkRevisionAudit(
        approved_mark_id=app_mark.id,
        modifier_id=teacher_user.id,
        previous_score=None,
        new_score=Decimal("4.00"),
        change_reason="Baseline evaluation",
    )
    db_session.add(audit)
    db_session.flush()

    audit.new_score = Decimal("5.00")
    with pytest.raises(ValueError, match="strictly append-only; update operations are denied"):
        db_session.flush()


def test_audit_delete_immutability_enforced(db_session, audit_test_setup, teacher_user):
    """Verify deleting a mark_revision_audits row raises ValueError."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    app_mark = ApprovedMark(
        booklet_id=booklet.id,
        question_id=q1.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("4.00"),
    )
    db_session.add(app_mark)
    db_session.flush()

    audit = MarkRevisionAudit(
        approved_mark_id=app_mark.id,
        modifier_id=teacher_user.id,
        previous_score=None,
        new_score=Decimal("4.00"),
        change_reason="Baseline evaluation",
    )
    db_session.add(audit)
    db_session.flush()

    db_session.delete(audit)
    with pytest.raises(ValueError, match="strictly append-only; delete operations are denied"):
        db_session.flush()


def test_booklet_approval_flow(client, db_session, audit_test_setup, teacher_token_headers, teacher_user):
    """Test spacebar booklet approval confirms provisional marks for all questions."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]
    q2 = audit_test_setup["q2"]

    # First override q1 manually to 3.0
    client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 3.0, "change_reason": "Manual adjustment"},
        headers=teacher_token_headers,
    )

    # Now approve booklet via spacebar/button endpoint
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/approve",
        json={"change_reason": "Spacebar confirmation"},
        headers=teacher_token_headers,
    )
    assert res.status_code == 200, res.text
    marks = res.json()
    assert len(marks) == 2

    q1_mark = next(m for m in marks if m["question_id"] == str(q1.id))
    q2_mark = next(m for m in marks if m["question_id"] == str(q2.id))

    # q1 should remain at manually overridden 3.0
    assert float(q1_mark["final_score"]) == 3.0
    # q2 should receive provisional sum (pj3 = 4.0)
    assert float(q2_mark["final_score"]) == 4.0

    db_session.refresh(booklet)
    assert booklet.triage_status == TriageStatus.EVALUATED.value


def test_booklet_approval_blocks_on_unresolved_diagram(client, db_session, audit_test_setup, teacher_token_headers):
    """Test approval blocks if an unreviewed question has diagram_detected=True unless forced."""
    booklet = audit_test_setup["booklet"]
    q2 = audit_test_setup["q2"]

    # Set diagram_detected=True on seg2 (q2)
    seg2 = db_session.query(ExtractedSegment).filter(ExtractedSegment.id == audit_test_setup["seg2"].id).first()
    seg2.diagram_detected = True
    db_session.commit()

    # Attempt approve without force
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/approve",
        json={"force": False},
        headers=teacher_token_headers,
    )
    assert res.status_code == 400
    assert "spatial verification required" in res.json()["detail"].lower()

    # Approve with force=True succeeds
    res_forced = client.post(
        f"/api/v1/booklets/{booklet.id}/approve",
        json={"force": True, "change_reason": "Teacher confirmed diagram review"},
        headers=teacher_token_headers,
    )
    assert res_forced.status_code == 200


def test_booklet_approval_blocks_on_requires_manual_review_without_diagram(
    client, db_session, audit_test_setup, teacher_token_headers
):
    """Test approval blocks if an unreviewed question has requires_manual_review=True even if diagram_detected=False."""
    booklet = audit_test_setup["booklet"]
    seg1 = db_session.query(ExtractedSegment).filter(ExtractedSegment.id == audit_test_setup["seg1"].id).first()
    seg1.diagram_detected = False
    for pj in seg1.provisional_judgments:
        pj.requires_manual_review = True
    db_session.commit()

    # Attempt approve without force
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/approve",
        json={"force": False},
        headers=teacher_token_headers,
    )
    assert res.status_code == 400
    assert "spatial verification required" in res.json()["detail"].lower()
    assert "manual review required" in res.json()["detail"].lower()
    assert str(seg1.question_id) in res.json()["detail"]


def test_get_booklet_audits(client, audit_test_setup, teacher_token_headers, teacher_user):
    """Test GET /{id}/audits returns audit ledger with modifier name."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    # Create two overrides
    client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 2.0, "change_reason": "Revision 1"},
        headers=teacher_token_headers,
    )
    client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 4.0, "change_reason": "Revision 2"},
        headers=teacher_token_headers,
    )

    res = client.get(
        f"/api/v1/booklets/{booklet.id}/audits",
        headers=teacher_token_headers,
    )
    assert res.status_code == 200, res.text
    audits = res.json()
    assert len(audits) == 2
    assert audits[0]["modifier_name"] == teacher_user.full_name
    assert audits[0]["question_id"] == str(q1.id)
    assert float(audits[0]["new_score"]) == 4.0
    assert float(audits[1]["new_score"]) == 2.0


def test_rbac_and_cross_tenant_restrictions(
    client,
    audit_test_setup,
    teacher_token_headers,
    admin_token_headers,
    student_token_headers,
    unassigned_teacher_headers,
    other_institution,
    db_session,
):
    """Verify tenant isolation and instructor/admin RBAC enforcement on override and audit endpoints."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    # Student cannot override
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 5.0},
        headers=student_token_headers,
    )
    assert res.status_code == 403

    # Teacher from outside course cannot override
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 5.0},
        headers=unassigned_teacher_headers,
    )
    assert res.status_code == 403

    # Cross-tenant teacher cannot override
    cross_tenant_teacher = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email="cross.teacher@horizon.edu",
        full_name="Cross Teacher",
        hashed_password=get_password_hash("password123"),
        role=UserRole.TEACHER.value,
        is_active=True,
    )
    db_session.add(cross_tenant_teacher)
    db_session.flush()
    cross_headers = create_token_headers_for_user(cross_tenant_teacher)

    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 5.0},
        headers=cross_headers,
    )
    assert res.status_code == 403
    assert "Cross-tenant access forbidden" in res.json()["detail"]

    # Cross-tenant user cannot approve booklet
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/approve",
        headers=cross_headers,
    )
    assert res.status_code == 403
    assert "Cross-tenant access forbidden" in res.json()["detail"]

    # Cross-tenant user cannot view audits
    res = client.get(
        f"/api/v1/booklets/{booklet.id}/audits",
        headers=cross_headers,
    )
    assert res.status_code == 403
    assert "Cross-tenant access forbidden" in res.json()["detail"]

    # Institution admin can override marks
    res = client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 4.5, "change_reason": "Admin review"},
        headers=admin_token_headers,
    )
    assert res.status_code == 200


def test_evaluation_workbench_includes_approved_marks(client, audit_test_setup, teacher_token_headers):
    """Test GET /{id}/evaluation includes approved marks in payload."""
    booklet = audit_test_setup["booklet"]
    q1 = audit_test_setup["q1"]

    # Override a mark
    client.post(
        f"/api/v1/booklets/{booklet.id}/marks",
        json={"question_id": str(q1.id), "score": 4.5, "change_reason": "Override before evaluation fetch"},
        headers=teacher_token_headers,
    )

    # Fetch evaluation
    res = client.get(
        f"/api/v1/booklets/{booklet.id}/evaluation",
        headers=teacher_token_headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert "approved_marks" in data
    assert len(data["approved_marks"]) == 1
    assert float(data["approved_marks"][0]["final_score"]) == 4.5
