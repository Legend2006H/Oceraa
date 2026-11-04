from datetime import datetime, timezone
from decimal import Decimal
import json
import uuid
import pytest

from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ApprovedMark, ExtractedSegment, ProvisionalJudgment
from app.models.user import User, UserRole
from tests.conftest import create_token_headers_for_user, get_cached_test_password_hash


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.analytics.teacher@apex.edu",
        full_name="Prof. Not Assigned",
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


@pytest.fixture
def other_inst_teacher(db_session, other_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email="other.teacher@horizon.edu",
        full_name="Prof. External",
        role=UserRole.TEACHER.value,
        hashed_password=get_password_hash("externalpass123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def other_inst_teacher_headers(other_inst_teacher) -> dict:
    return create_token_headers_for_user(other_inst_teacher)


@pytest.fixture
def sample_analytics_assessment(db_session, test_institution, teacher_user):
    """Seed course, assessment with 3 questions and rubric criteria."""
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Operating Systems",
        code="CS-302",
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Mid-Term Examination: Systems & Concurrency",
        total_marks=Decimal("50.00"),
        status=AssessmentStatus.PUBLISHED.value,
        published_at=datetime.now(timezone.utc),
    )
    db_session.add(assessment)
    db_session.flush()

    # Question 1: Max 10 marks (Easy - average score high)
    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("10.00"),
        co_tag="CO1",
        blooms_level="L2",
        text_prompt="Define process states and state transitions.",
    )
    # Question 2: Max 15 marks (Medium)
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("15.00"),
        co_tag="CO2",
        blooms_level="L3",
        text_prompt="Explain Round-Robin CPU scheduling with Gantt chart.",
    )
    # Question 3: Max 25 marks (Hard - boundary condition misconception)
    q3 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=3,
        max_marks=Decimal("25.00"),
        co_tag="CO3",
        blooms_level="L4",
        text_prompt="Implement Peterson's algorithm for mutual exclusion.",
    )
    db_session.add_all([q1, q2, q3])
    db_session.flush()

    # Rubric criteria for Q3
    c3_1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q3.id,
        criterion_order=1,
        description="Boundary Condition",
        marks=Decimal("10.00"),
    )
    c3_2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q3.id,
        criterion_order=2,
        description="Memory Ordering & Flags",
        marks=Decimal("15.00"),
    )
    db_session.add_all([c3_1, c3_2])
    db_session.flush()

    return {
        "course": course,
        "assessment": assessment,
        "q1": q1,
        "q2": q2,
        "q3": q3,
        "c3_1": c3_1,
        "c3_2": c3_2,
    }


def test_get_analytics_assigned_teacher_success(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    fixture = sample_analytics_assessment
    assessment = fixture["assessment"]
    q1 = fixture["q1"]
    q2 = fixture["q2"]
    q3 = fixture["q3"]
    c3_1 = fixture["c3_1"]

    # Seed 10 evaluated students/booklets
    for i in range(10):
        student = User(
            id=uuid.uuid4(),
            institution_id=test_institution.id,
            email=f"student_{i}@apex.edu",
            full_name=f"Student {i}",
            role=UserRole.STUDENT.value,
            roll_number=f"CS-2026-{100+i}",
            hashed_password=get_cached_test_password_hash(),
            is_active=True,
        )
        db_session.add(student)
        db_session.flush()

        booklet = Booklet(
            id=uuid.uuid4(),
            assessment_id=assessment.id,
            student_id=student.id,
            roll_number_detected=student.roll_number,
            original_pdf_s3_key=f"scans/booklet_{i}.pdf",
            page_count=4,
            triage_status=TriageStatus.EVALUATED.value,
        )
        db_session.add(booklet)
        db_session.flush()

        # Q1: all score 10.0 (Easy, P = 1.0)
        m1 = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q1.id,
            evaluator_id=teacher_user.id,
            final_score=Decimal("10.00"),
        )
        # Q2: all score 9.0 (Medium: 9/15 = 0.60)
        m2 = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q2.id,
            evaluator_id=teacher_user.id,
            final_score=Decimal("9.00"),
        )
        # Q3: 6 students score 25 (full marks), 4 students score 8 (40% lose marks on Boundary Condition)
        q3_score = Decimal("25.00") if i < 6 else Decimal("8.00")
        m3 = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q3.id,
            evaluator_id=teacher_user.id,
            final_score=q3_score,
            teacher_feedback="Boundary Condition missed" if i >= 6 else "Good work",
        )
        db_session.add_all([m1, m2, m3])

        if i >= 6:
            # Add provisional judgment indicating deduction on criterion c3_1
            segment = ExtractedSegment(
                id=uuid.uuid4(),
                booklet_id=booklet.id,
                question_id=q3.id,
                page_number=2,
            )
            db_session.add(segment)
            db_session.flush()
            pj = ProvisionalJudgment(
                id=uuid.uuid4(),
                segment_id=segment.id,
                criterion_id=c3_1.id,
                suggested_marks=Decimal("3.00"),  # lost 7 marks on Boundary Condition
                confidence_score=Decimal("0.95"),
                evidence_text="Missing while loop boundary condition",
                reasoning="Did not verify while loop boundary check",
            )
            db_session.add(pj)

    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()

    assert data["assessment_id"] == str(assessment.id)
    assert data["assessment_title"] == assessment.title
    assert data["total_students_evaluated"] == 10
    assert data["average_score"] == 37.2
    assert data["difficulty_category"] == "EASY"
    assert len(data["questions"]) == 3

    # Check Question 1 (Easy, 100% score)
    q1_data = next(q for q in data["questions"] if q["question_number"] == 1)
    assert q1_data["difficulty_index"] == 1.0
    assert q1_data["difficulty_category"] == "EASY"
    assert q1_data["deduction_rate"] == 0.0

    # Check Question 2 (Medium, 9/15 = 0.60)
    q2_data = next(q for q in data["questions"] if q["question_number"] == 2)
    assert q2_data["difficulty_index"] == 0.60
    assert q2_data["difficulty_category"] == "MEDIUM"
    assert q2_data["deduction_rate"] == 100.0

    # Check Question 3 (Hard, 40% deduction on Boundary Condition)
    q3_data = next(q for q in data["questions"] if q["question_number"] == 3)
    assert q3_data["deduction_rate"] == 40.0
    assert len(q3_data["deduction_themes"]) >= 1

    theme = q3_data["deduction_themes"][0]
    assert theme["criterion_description"] == "Boundary Condition"
    assert theme["affected_student_count"] == 4
    assert theme["cohort_percentage"] == 40.0


def test_get_analytics_institution_admin_success(
    client, db_session, admin_token_headers, sample_analytics_assessment
):
    assessment = sample_analytics_assessment["assessment"]
    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=admin_token_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["assessment_id"] == str(assessment.id)
    assert "questions" in data


def test_get_analytics_unauthenticated_fails(client, sample_analytics_assessment):
    assessment = sample_analytics_assessment["assessment"]
    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics")
    assert res.status_code == 401


def test_get_analytics_student_role_fails(
    client, student_token_headers, sample_analytics_assessment
):
    assessment = sample_analytics_assessment["assessment"]
    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=student_token_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Forbidden: insufficient role permissions"


def test_get_analytics_unassigned_teacher_fails(
    client, unassigned_teacher_headers, sample_analytics_assessment
):
    assessment = sample_analytics_assessment["assessment"]
    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=unassigned_teacher_headers)
    assert res.status_code == 403
    assert (
        res.json()["detail"]
        == "Only assigned course instructor or institution admin can access assessment analytics"
    )


def test_get_analytics_cross_tenant_fails(
    client, other_inst_teacher_headers, sample_analytics_assessment
):
    assessment = sample_analytics_assessment["assessment"]
    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=other_inst_teacher_headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Cross-tenant access forbidden"


def test_get_analytics_assessment_not_found(client, teacher_token_headers):
    random_id = uuid.uuid4()
    res = client.get(f"/api/v1/assessments/{random_id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 404
    assert res.json()["detail"] == "Assessment not found"


def test_get_analytics_assessment_without_questions(
    client, db_session, test_institution, teacher_user, teacher_token_headers
):
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        name="Empty Course",
        code="CS-000",
    )
    db_session.add(course)
    db_session.flush()

    empty_assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Empty Assessment",
        total_marks=Decimal("100.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(empty_assessment)
    db_session.flush()

    res = client.get(f"/api/v1/assessments/{empty_assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 400
    assert res.json()["detail"] == "Assessment has no questions defined"


def test_get_analytics_zero_evaluated_booklets(
    client, teacher_token_headers, sample_analytics_assessment
):
    assessment = sample_analytics_assessment["assessment"]
    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_students_evaluated"] == 0
    assert data["average_score"] == 0.0
    assert data["difficulty_category"] == "NOT_EVALUATED"
    assert len(data["questions"]) == 3
    for q in data["questions"]:
        assert q["average_score"] == 0.0
        assert q["difficulty_index"] == 0.0
        assert q["difficulty_category"] == "NOT_EVALUATED"
        assert q["deduction_rate"] == 0.0
        assert q["deduction_themes"] == []
    assert data["cohort_alerts"] == []


def test_get_analytics_perfect_scores(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    fixture = sample_analytics_assessment
    assessment = fixture["assessment"]
    q1 = fixture["q1"]

    # 3 students scoring 100% on Q1
    for i in range(3):
        student = User(
            id=uuid.uuid4(),
            institution_id=test_institution.id,
            email=f"perfect_student_{i}@apex.edu",
            full_name=f"Top Student {i}",
            role=UserRole.STUDENT.value,
            roll_number=f"CS-PERF-{i}",
            hashed_password=get_cached_test_password_hash(),
            is_active=True,
        )
        db_session.add(student)
        db_session.flush()

        booklet = Booklet(
            id=uuid.uuid4(),
            assessment_id=assessment.id,
            student_id=student.id,
            roll_number_detected=student.roll_number,
            original_pdf_s3_key=f"scans/perfect_{i}.pdf",
            page_count=2,
            triage_status=TriageStatus.EVALUATED.value,
        )
        db_session.add(booklet)
        db_session.flush()

        mark = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q1.id,
            evaluator_id=teacher_user.id,
            final_score=Decimal("10.00"),
        )
        db_session.add(mark)

    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()
    q1_data = next(q for q in data["questions"] if q["question_number"] == 1)
    assert q1_data["difficulty_index"] == 1.0
    assert q1_data["difficulty_category"] == "EASY"
    assert q1_data["deduction_rate"] == 0.0
    assert q1_data["deduction_themes"] == []


def test_get_analytics_high_deduction_alert(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    """
    Given an assessment where 42% of students lost marks on Question 3 due to a Boundary Condition criterion,
    when analytics are fetched, then an alert stating:
    '42% of students lost marks on Question 3 (Boundary Condition)' is returned.
    """
    fixture = sample_analytics_assessment
    assessment = fixture["assessment"]
    q3 = fixture["q3"]
    c3_1 = fixture["c3_1"]

    # 100 students: exactly 42 lose marks on Boundary Condition
    total_cohort = 100
    affected_count = 42

    for i in range(total_cohort):
        student = User(
            id=uuid.uuid4(),
            institution_id=test_institution.id,
            email=f"alert_stud_{i}@apex.edu",
            full_name=f"Student {i}",
            role=UserRole.STUDENT.value,
            roll_number=f"CS-2026-ALERT-{i}",
            hashed_password=get_cached_test_password_hash(),
            is_active=True,
        )
        db_session.add(student)
        db_session.flush()

        booklet = Booklet(
            id=uuid.uuid4(),
            assessment_id=assessment.id,
            student_id=student.id,
            roll_number_detected=student.roll_number,
            original_pdf_s3_key=f"scans/alert_{i}.pdf",
            page_count=3,
            triage_status=TriageStatus.EVALUATED.value,
        )
        db_session.add(booklet)
        db_session.flush()

        # Did this student lose marks on Boundary Condition?
        lost_marks = i < affected_count
        score = Decimal("15.00") if lost_marks else Decimal("25.00")

        mark = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q3.id,
            evaluator_id=teacher_user.id,
            final_score=score,
            teacher_feedback="Boundary Condition issue" if lost_marks else "Full marks",
        )
        db_session.add(mark)

        if lost_marks:
            segment = ExtractedSegment(
                id=uuid.uuid4(),
                booklet_id=booklet.id,
                question_id=q3.id,
                page_number=1,
            )
            db_session.add(segment)
            db_session.flush()

            pj = ProvisionalJudgment(
                id=uuid.uuid4(),
                segment_id=segment.id,
                criterion_id=c3_1.id,
                suggested_marks=Decimal("0.00"),  # lost 10 marks
                confidence_score=Decimal("0.90"),
                evidence_text="Did not handle boundary condition in Peterson lock",
                reasoning="Boundary condition omitted entirely",
            )
            db_session.add(pj)

    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()

    # Check alert messages
    alert_messages = [a["message"] for a in data["cohort_alerts"]]
    expected_alert = "42% of students lost marks on Question 3 (Boundary Condition)"
    assert expected_alert in alert_messages


def test_get_analytics_pii_exclusion_audit(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    """
    RIGOROUS PII AUDIT:
    Guarantees no student PII (student_id, roll_number, student_name, email, booklet_id)
    appears in keys or string values anywhere in the analytics JSON response payload.
    """
    fixture = sample_analytics_assessment
    assessment = fixture["assessment"]
    q1 = fixture["q1"]

    sensitive_roll = "CS-PII-SECRET-777"
    sensitive_name = "SuperSecret StudentName"
    sensitive_email = "supersecret.student@apex.edu"

    student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email=sensitive_email,
        full_name=sensitive_name,
        role=UserRole.STUDENT.value,
        roll_number=sensitive_roll,
        hashed_password=get_password_hash("pass"),
        is_active=True,
    )
    db_session.add(student)
    db_session.flush()

    sensitive_booklet_id = uuid.uuid4()
    booklet = Booklet(
        id=sensitive_booklet_id,
        assessment_id=assessment.id,
        student_id=student.id,
        roll_number_detected=sensitive_roll,
        original_pdf_s3_key="scans/sensitive.pdf",
        page_count=2,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    mark = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q1.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("7.00"),
        teacher_feedback=f"Feedback mentioning {sensitive_name} and {sensitive_email}",
    )
    db_session.add(mark)
    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200

    raw_json_str = res.text
    parsed_json = res.json()

    # 1. Check prohibited key names
    forbidden_keys = {"student_id", "roll_number", "student_name", "email", "booklet_id"}

    def check_keys(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                assert k not in forbidden_keys, f"Found forbidden PII key: {k}"
                check_keys(v)
        elif isinstance(obj, list):
            for item in obj:
                check_keys(item)

    check_keys(parsed_json)

    # 2. Check forbidden specific student values in serialized response string
    assert sensitive_roll not in raw_json_str
    assert sensitive_name not in raw_json_str
    assert sensitive_email not in raw_json_str
    assert str(sensitive_booklet_id) not in raw_json_str
    assert str(student.id) not in raw_json_str


def test_analytics_is_strictly_idempotent_read_only(
    client, db_session, teacher_token_headers, sample_analytics_assessment
):
    """
    Never modify or mutate database records during analytics retrieval.
    Calling the endpoint repeatedly produces identical results without modifying table row counts.
    """
    assessment = sample_analytics_assessment["assessment"]

    # Record initial counts
    b_count_before = db_session.query(Booklet).count()
    m_count_before = db_session.query(ApprovedMark).count()
    q_count_before = db_session.query(Question).count()

    res1 = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res1.status_code == 200

    res2 = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res2.status_code == 200

    assert res1.json() == res2.json()

    # Ensure no rows were added or deleted
    assert db_session.query(Booklet).count() == b_count_before
    assert db_session.query(ApprovedMark).count() == m_count_before
    assert db_session.query(Question).count() == q_count_before


def test_stale_provisional_loss_ignored_when_approved_mark_is_full_score(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    """
    If a student had a provisional deduction on a rubric criterion, but the teacher
    awarded full marks via ApprovedMark, the stale provisional loss is ignored.
    """
    fixture = sample_analytics_assessment
    assessment = fixture["assessment"]
    q3 = fixture["q3"]
    c3_1 = fixture["c3_1"]

    student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="override_student@apex.edu",
        full_name="Override Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-OVR-1",
        hashed_password=get_cached_test_password_hash(),
        is_active=True,
    )
    db_session.add(student)
    db_session.flush()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student.id,
        roll_number_detected=student.roll_number,
        original_pdf_s3_key="scans/override.pdf",
        page_count=2,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    segment = ExtractedSegment(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q3.id,
        page_number=1,
    )
    db_session.add(segment)
    db_session.flush()

    # Provisional AI suggested only 2 marks (loss of 8 marks)
    pj = ProvisionalJudgment(
        id=uuid.uuid4(),
        segment_id=segment.id,
        criterion_id=c3_1.id,
        suggested_marks=Decimal("2.00"),
        confidence_score=Decimal("0.50"),
        evidence_text="Weak boundary check",
        reasoning="Deducted",
    )
    db_session.add(pj)

    # Teacher overruled to full 25.00 marks
    mark = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q3.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("25.00"),
    )
    db_session.add(mark)
    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()

    q3_data = next(q for q in data["questions"] if q["question_number"] == 3)
    assert q3_data["deduction_rate"] == 0.0
    # Stale provisional deduction was ignored because student got full marks on Q3
    assert q3_data["deduction_themes"] == []


def test_question_deduction_critical_severity_when_ge_50(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    """
    Fallback alert for question deduction rate >= 50% sets severity to CRITICAL.
    """
    fixture = sample_analytics_assessment
    assessment = fixture["assessment"]
    q1 = fixture["q1"]  # Has no rubric criteria attached

    # 4 students: 3 get 5/10 (loss), 1 gets 10/10 -> 75% deduction rate
    for i in range(4):
        student = User(
            id=uuid.uuid4(),
            institution_id=test_institution.id,
            email=f"sev_student_{i}@apex.edu",
            full_name=f"Sev Student {i}",
            role=UserRole.STUDENT.value,
            roll_number=f"CS-SEV-{i}",
            hashed_password=get_cached_test_password_hash(),
            is_active=True,
        )
        db_session.add(student)
        db_session.flush()

        booklet = Booklet(
            id=uuid.uuid4(),
            assessment_id=assessment.id,
            student_id=student.id,
            roll_number_detected=student.roll_number,
            original_pdf_s3_key=f"scans/sev_{i}.pdf",
            page_count=2,
            triage_status=TriageStatus.EVALUATED.value,
        )
        db_session.add(booklet)
        db_session.flush()

        score = Decimal("5.00") if i < 3 else Decimal("10.00")
        mark = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q1.id,
            evaluator_id=teacher_user.id,
            final_score=score,
        )
        db_session.add(mark)

    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()

    # Find alert for Question 1
    q1_alerts = [a for a in data["cohort_alerts"] if a["question_number"] == 1]
    assert len(q1_alerts) == 1
    assert q1_alerts[0]["severity"] == "CRITICAL"
    assert q1_alerts[0]["cohort_percentage"] == 75.0


def test_question_difficulty_category_hard_and_overall_metrics(
    client, db_session, test_institution, teacher_user, teacher_token_headers, sample_analytics_assessment
):
    """
    Evaluated question with facility index P < 0.40 produces difficulty_category == 'HARD',
    and cohort overall average and difficulty category are verified.
    """
    course = sample_analytics_assessment["course"]
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Operating Systems Hard Exam",
        total_marks=Decimal("20.00"),
        status=AssessmentStatus.PUBLISHED.value,
        published_at=datetime.now(timezone.utc),
    )
    db_session.add(assessment)
    db_session.flush()

    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("20.00"),
        co_tag="CO1",
        blooms_level="L5",
        text_prompt="Formal verification of synchronization invariants.",
    )
    db_session.add(q1)
    db_session.flush()

    # 4 students evaluated: average score = (4.0 + 6.0 + 5.0 + 5.0) / 4 = 5.0 / 20.0 = 0.25 (HARD)
    scores = [Decimal("4.00"), Decimal("6.00"), Decimal("5.00"), Decimal("5.00")]
    for i, s in enumerate(scores):
        student = User(
            id=uuid.uuid4(),
            institution_id=test_institution.id,
            email=f"hard_student_{i}@apex.edu",
            full_name=f"Hard Student {i}",
            role=UserRole.STUDENT.value,
            roll_number=f"CS-HARD-{i}",
            hashed_password=get_cached_test_password_hash(),
            is_active=True,
        )
        db_session.add(student)
        db_session.flush()

        booklet = Booklet(
            id=uuid.uuid4(),
            assessment_id=assessment.id,
            student_id=student.id,
            roll_number_detected=student.roll_number,
            original_pdf_s3_key=f"scans/hard_{i}.pdf",
            page_count=2,
            triage_status=TriageStatus.EVALUATED.value,
        )
        db_session.add(booklet)
        db_session.flush()

        mark = ApprovedMark(
            id=uuid.uuid4(),
            booklet_id=booklet.id,
            question_id=q1.id,
            evaluator_id=teacher_user.id,
            final_score=s,
        )
        db_session.add(mark)

    db_session.flush()

    res = client.get(f"/api/v1/assessments/{assessment.id}/analytics", headers=teacher_token_headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_students_evaluated"] == 4
    assert data["average_score"] == 5.0
    assert data["difficulty_category"] == "HARD"

    q1_data = next(q for q in data["questions"] if q["question_number"] == 1)
    assert q1_data["difficulty_index"] == 0.25
    assert q1_data["difficulty_category"] == "HARD"



