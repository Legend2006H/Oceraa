import uuid
from datetime import datetime, timezone
from decimal import Decimal
import pytest
import pymupdf

from app.core.jobs import job_tracker
from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.evaluation import ApprovedMark
from app.models.user import User, UserRole
from app.services.email_service import clear_outbox, email_outbox, send_student_scorecard_email
from app.services.report_delivery_service import (
    deliver_assessment_reports,
    generate_student_scorecard_pdf,
    run_report_delivery_task,
)
from tests.conftest import create_token_headers_for_user


@pytest.fixture(autouse=True)
def clean_state():
    clear_outbox()
    job_tracker.clear()
    yield
    clear_outbox()
    job_tracker.clear()


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.report.teacher@apex.edu",
        full_name="Prof. Other Instructor",
        role=UserRole.TEACHER.value,
        hashed_password=get_password_hash("teacherpass123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def report_assessment_setup(db_session, test_institution, teacher_user, student_user):
    # Course
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        code="CS301",
        name="Algorithms & Data Structures",
        instructor_id=teacher_user.id,
    )
    db_session.add(course)
    db_session.flush()

    # Enrollment
    enrollment = Enrollment(
        course_id=course.id,
        student_id=student_user.id,
    )
    db_session.add(enrollment)
    db_session.flush()

    # Assessment in REVIEW_READY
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

    # Questions & Rubric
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
        text_prompt="Derive QuickSort average vs worst case complexity.",
    )
    db_session.add_all([q1, q2])
    db_session.flush()

    c1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q1.id,
        criterion_order=1,
        description="Balance factor condition",
        marks=Decimal("20.0"),
    )
    c2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=q2.id,
        criterion_order=1,
        description="Recurrence derivation",
        marks=Decimal("30.0"),
    )
    db_session.add_all([c1, c2])
    db_session.flush()

    # Booklet evaluated
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        roll_number_detected=student_user.roll_number,
        original_pdf_s3_key="booklets/cs301_student1.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    # Approved Marks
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
        "student": student_user,
        "teacher": teacher_user,
    }


def test_send_reports_review_ready_success(
    client, teacher_user, report_assessment_setup, db_session
):
    """
    Valid Report Dispatch (REVIEW_READY):
    - Returns HTTP 202 Accepted with job_id and status 'ACCEPTED'.
    - Automatically transitions assessment status to PUBLISHED and sets published_at timestamp.
    - Delivers scorecard PDF to student email address via email_service outbox.
    - PDF attachment contains institution name, student name, roll number, course code,
      assessment total marks, score, percentage, Bloom's level, Course Outcome tags, and teacher feedback.
    - Terminal job_tracker event reports delivered_count == 1.
    """
    assessment = report_assessment_setup["assessment"]
    headers = create_token_headers_for_user(teacher_user)

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )

    assert response.status_code == 202, response.text
    data = response.json()
    assert data["status"] == "ACCEPTED"
    assert data["assessment_id"] == str(assessment.id)
    assert data["total_recipients"] == 1
    assert "job_id" in data

    # Check database status transition
    db_session.expire_all()
    refreshed_assessment = (
        db_session.query(Assessment).filter(Assessment.id == assessment.id).first()
    )
    assert refreshed_assessment.status == AssessmentStatus.PUBLISHED.value
    assert refreshed_assessment.published_at is not None

    # Check email outbox
    assert len(email_outbox) == 1
    sent_email = email_outbox[0]
    assert sent_email["recipient"] == "student@apex.edu"
    assert sent_email["student_name"] == "Alice Student"
    assert "CS301" in sent_email["subject"]
    assert "Mid-Term Examination" in sent_email["subject"]

    # Verify PDF attachment
    assert "pdf_bytes" in sent_email
    pdf_bytes = sent_email["pdf_bytes"]
    assert len(pdf_bytes) > 0
    assert sent_email["filename"] == "CS301_Mid-Term_Examination_CS-2026-001_Scorecard.pdf"

    # Parse generated PDF using PyMuPDF to verify content integrity
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    pdf_text = doc[0].get_text()
    doc.close()

    assert "Apex University" in pdf_text
    assert "Alice Student" in pdf_text
    assert "CS-2026-001" in pdf_text
    assert "student@apex.edu" in pdf_text
    assert "CS301" in pdf_text
    assert "Mid-Term Examination" in pdf_text
    assert "50.0" in pdf_text
    assert "44.5" in pdf_text  # 18.5 + 26.0 = 44.5
    assert "89.0%" in pdf_text  # 44.5 / 50.0 = 89%
    assert "CO1" in pdf_text
    assert "CO2" in pdf_text
    assert "L3" in pdf_text
    assert "L4" in pdf_text
    assert "Great clarity on AVL rotation proofs." in pdf_text
    assert "Clear recurrence relations and recursion tree derivation." in pdf_text

    # Verify job tracker completion
    job_id = data["job_id"]
    job_state = job_tracker.get_job(job_id)
    assert job_state is not None
    assert job_state.is_terminal is True
    complete_events = [e for e in job_state.history if e["event"] == "complete"]
    assert len(complete_events) == 1
    assert complete_events[0]["data"]["delivered_count"] == 1
    assert complete_events[0]["data"]["skipped_count"] == 0


def test_send_reports_published_re_send_success(
    client, teacher_user, report_assessment_setup, db_session
):
    """
    Valid Report Dispatch (PUBLISHED):
    - When assessment is already in PUBLISHED status, returns HTTP 202 Accepted.
    - Background task re-generates and delivers scorecards to outbox.
    """
    assessment = report_assessment_setup["assessment"]
    assessment.status = AssessmentStatus.PUBLISHED.value
    assessment.published_at = datetime.now(timezone.utc)
    db_session.add(assessment)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "ACCEPTED"
    assert len(email_outbox) == 1
    assert email_outbox[0]["recipient"] == "student@apex.edu"


def test_send_reports_institution_admin_success(
    client, admin_user, report_assessment_setup
):
    """
    RBAC: Institution Admin can dispatch assessment reports for any course in their institution.
    """
    assessment = report_assessment_setup["assessment"]
    headers = create_token_headers_for_user(admin_user)

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "ACCEPTED"
    assert len(email_outbox) == 1


@pytest.mark.parametrize(
    "unfinalized_status",
    [
        AssessmentStatus.DRAFT.value,
        AssessmentStatus.INGESTING.value,
        AssessmentStatus.GRADING.value,
    ],
)
def test_send_reports_unfinalized_status_rejected(
    client, teacher_user, report_assessment_setup, db_session, unfinalized_status
):
    """
    Unfinalized Assessment State:
    - Reject assessments in DRAFT, INGESTING, or GRADING status with HTTP 400 Bad Request.
    """
    assessment = report_assessment_setup["assessment"]
    assessment.status = unfinalized_status
    db_session.add(assessment)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 400
    assert (
        f"Cannot send reports for assessment in '{unfinalized_status}' status (must be REVIEW_READY or PUBLISHED)"
        in response.json()["detail"]
    )
    assert len(email_outbox) == 0


def test_send_reports_empty_questions_rejected(
    client, teacher_user, test_institution, db_session
):
    """
    Empty Questions Guard:
    - Assessment without questions returns HTTP 400 'Assessment has no questions defined'.
    """
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        code="CS101",
        name="Intro to CS",
        instructor_id=teacher_user.id,
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Empty Exam",
        total_marks=Decimal("100.0"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Assessment has no questions defined"


def test_send_reports_empty_booklets_rejected(
    client, teacher_user, test_institution, db_session
):
    """
    Empty Booklets Guard:
    - Assessment without booklets returns HTTP 400 'Assessment has no booklets to deliver reports for'.
    """
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        code="CS102",
        name="Intro to CS 2",
        instructor_id=teacher_user.id,
    )
    db_session.add(course)
    db_session.flush()

    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Empty Booklets Exam",
        total_marks=Decimal("100.0"),
        status=AssessmentStatus.REVIEW_READY.value,
    )
    db_session.add(assessment)
    db_session.flush()

    q = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("100.0"),
        co_tag="CO1",
        blooms_level="L1",
    )
    db_session.add(q)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 400
    assert (
        response.json()["detail"]
        == "Assessment has no booklets to deliver reports for"
    )



def test_send_reports_student_forbidden(client, student_user, report_assessment_setup):
    """
    RBAC: Student user role is strictly forbidden from triggering batch report delivery (HTTP 403).
    """
    assessment = report_assessment_setup["assessment"]
    headers = create_token_headers_for_user(student_user)

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden: insufficient role permissions"


def test_send_reports_unassigned_teacher_forbidden(
    client, unassigned_teacher, report_assessment_setup
):
    """
    RBAC: Unassigned teacher cannot dispatch reports for another teacher's course (HTTP 403).
    """
    assessment = report_assessment_setup["assessment"]
    headers = create_token_headers_for_user(unassigned_teacher)

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 403
    assert (
        response.json()["detail"]
        == "Only assigned course instructor or institution admin can dispatch assessment reports"
    )


def test_send_reports_cross_tenant_forbidden(
    client, other_institution_user, report_assessment_setup
):
    """
    Multi-Tenancy: User from another institution cannot dispatch assessment reports (HTTP 403).
    """
    assessment = report_assessment_setup["assessment"]
    headers = create_token_headers_for_user(other_institution_user)

    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"


def test_send_reports_not_found(client, teacher_user):
    """
    Non-existent Assessment returns HTTP 404 'Assessment not found'.
    """
    random_id = uuid.uuid4()
    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{random_id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Assessment not found"


def test_send_reports_skips_unevaluated_booklets(
    client,
    teacher_user,
    report_assessment_setup,
    test_institution,
    db_session,
):
    """
    Batch resilience:
    - Assessment has 2 evaluated booklets and 1 unevaluated (PENDING) booklet.
    - Scorecards are delivered for the 2 evaluated booklets; unevaluated booklet is safely skipped.
    - Background job completes with delivered_count == 2.
    """
    assessment = report_assessment_setup["assessment"]
    course = report_assessment_setup["course"]
    q1 = report_assessment_setup["questions"][0]

    # Student 2 (Evaluated)
    student2 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student2@apex.edu",
        full_name="Bob Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-002",
        hashed_password=get_password_hash("pass123"),
        is_active=True,
    )
    # Student 3 (Unevaluated)
    student3 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student3@apex.edu",
        full_name="Charlie Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-003",
        hashed_password=get_password_hash("pass123"),
        is_active=True,
    )
    db_session.add_all([student2, student3])
    db_session.flush()

    enrollment2 = Enrollment(course_id=course.id, student_id=student2.id)
    enrollment3 = Enrollment(course_id=course.id, student_id=student3.id)
    db_session.add_all([enrollment2, enrollment3])
    db_session.flush()

    # Booklet 2 (EVALUATED)
    b2 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student2.id,
        roll_number_detected="CS-2026-002",
        original_pdf_s3_key="booklets/b2.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    # Booklet 3 (PENDING)
    b3 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student3.id,
        roll_number_detected="CS-2026-003",
        original_pdf_s3_key="booklets/b3.pdf",
        page_count=4,
        triage_status=TriageStatus.PENDING.value,
    )
    db_session.add_all([b2, b3])
    db_session.flush()

    m2 = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=b2.id,
        question_id=q1.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("15.0"),
        teacher_feedback="Solid answer.",
        approved_at=datetime.now(timezone.utc),
    )
    db_session.add(m2)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )

    assert response.status_code == 202, response.text
    data = response.json()
    assert data["total_recipients"] == 2

    # Exactly 2 emails delivered (Alice and Bob), Charlie skipped
    assert len(email_outbox) == 2
    recipients = {m["recipient"] for m in email_outbox}
    assert "student@apex.edu" in recipients
    assert "student2@apex.edu" in recipients
    assert "student3@apex.edu" not in recipients

    # Check job tracker
    job_id = data["job_id"]
    job_state = job_tracker.get_job(job_id)
    assert job_state is not None
    complete_events = [e for e in job_state.history if e["event"] == "complete"]
    assert complete_events[0]["data"]["delivered_count"] == 2
    assert complete_events[0]["data"]["skipped_count"] == 1


def test_send_reports_skips_inactive_or_missing_email_student(
    client,
    teacher_user,
    report_assessment_setup,
    test_institution,
    db_session,
):
    """
    Missing / Inactive Student Email Resilience:
    - Student user with missing/empty email or inactive status is skipped without crashing the batch.
    """
    assessment = report_assessment_setup["assessment"]
    course = report_assessment_setup["course"]

    # Inactive student
    inactive_student = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="inactive@apex.edu",
        full_name="Inactive Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-099",
        hashed_password=get_password_hash("pass123"),
        is_active=False,
    )
    db_session.add(inactive_student)
    db_session.flush()

    b_inactive = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=inactive_student.id,
        roll_number_detected="CS-2026-099",
        original_pdf_s3_key="booklets/b_inactive.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(b_inactive)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )

    assert response.status_code == 202, response.text
    # Active student receives email, inactive student skipped
    assert len(email_outbox) == 1
    assert email_outbox[0]["recipient"] == "student@apex.edu"

    # Terminal event confirms skipped count
    job_id = response.json()["job_id"]
    job_state = job_tracker.get_job(job_id)
    complete_events = [e for e in job_state.history if e["event"] == "complete"]
    assert complete_events[0]["data"]["delivered_count"] == 1
    assert complete_events[0]["data"]["skipped_count"] == 1


def test_generate_student_scorecard_pdf_structure():
    """
    Direct unit test for generate_student_scorecard_pdf:
    - Generates valid PDF bytes.
    - Inspects page text for required institutional, student, course, question, and feedback fields.
    """
    questions_data = [
        {
            "question_number": 1,
            "max_marks": 20.0,
            "blooms_level": "L3",
            "co_tag": "CO1",
            "approved_mark": 18.0,
            "teacher_feedback": "Excellent reasoning on tree balance.",
        },
        {
            "question_number": 2,
            "max_marks": 30.0,
            "blooms_level": "L4",
            "co_tag": "CO2",
            "approved_mark": 27.5,
            "teacher_feedback": "Clear complexity proofs.",
        },
    ]

    fixed_published_at = datetime(2026, 11, 4, 10, 30, tzinfo=timezone.utc)
    pdf_bytes = generate_student_scorecard_pdf(
        institution_name="Indian Institute of Technology",
        student_name="Rahul Sharma",
        roll_number="IIT-2026-101",
        student_email="rahul@iit.ac.in",
        course_code="CS601",
        course_name="Advanced Algorithms",
        assessment_title="Final Assessment",
        total_marks=50.0,
        obtained_marks=45.5,
        percentage=91.0,
        questions_data=questions_data,
        published_at=fixed_published_at,
    )

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    assert len(doc) == 1
    text = doc[0].get_text()
    doc.close()

    assert "Indian Institute of Technology" in text
    assert "Rahul Sharma" in text
    assert "IIT-2026-101" in text
    assert "rahul@iit.ac.in" in text
    assert "CS601" in text
    assert "Final Assessment" in text
    assert "Published: 2026-11-04 10:30 UTC" in text
    assert "45.5" in text
    assert "91.0%" in text
    assert "CO1" in text
    assert "CO2" in text
    assert "L3" in text
    assert "L4" in text
    assert "Excellent reasoning on tree balance." in text
    assert "Clear complexity proofs." in text


def test_send_student_scorecard_email_outbox():
    """
    Direct unit test for send_student_scorecard_email:
    - Appends message dictionary to inspectable email_outbox.
    - Attaches PDF bytes, sets subject, recipient, and formatted body.
    """
    dummy_pdf = b"%PDF-1.4 dummy pdf bytes for unit test"
    result = send_student_scorecard_email(
        email="test.student@univ.edu",
        student_name="Test Student",
        assessment_title="Quiz 1",
        course_code="MATH101",
        pdf_bytes=dummy_pdf,
        score=24.5,
        total_marks=25.0,
        percentage=98.0,
    )

    assert result is True
    assert len(email_outbox) == 1
    sent = email_outbox[0]
    assert sent["recipient"] == "test.student@univ.edu"
    assert sent["to"] == "test.student@univ.edu"
    assert sent["student_name"] == "Test Student"
    assert "MATH101 - Quiz 1" in sent["subject"]
    assert "24.5 / 25.0 (98.0%)" in sent["body"]
    assert sent["pdf_bytes"] == dummy_pdf
    assert sent["attachment_bytes"] == dummy_pdf


def test_send_reports_single_failure_does_not_abort_batch(
    client, teacher_user, report_assessment_setup, test_institution, db_session, monkeypatch
):
    """
    Resilience test:
    - When one student's email dispatch throws an unexpected exception,
      it is caught and skipped, allowing other students to successfully receive their reports.
    """
    assessment = report_assessment_setup["assessment"]
    course = report_assessment_setup["course"]

    # Student 2
    student2 = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student2.success@apex.edu",
        full_name="Bob Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-002",
        hashed_password=get_password_hash("pass123"),
        is_active=True,
    )
    db_session.add(student2)
    db_session.flush()

    enrollment2 = Enrollment(course_id=course.id, student_id=student2.id)
    db_session.add(enrollment2)
    db_session.flush()

    b2 = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student2.id,
        roll_number_detected="CS-2026-002",
        original_pdf_s3_key="booklets/b2.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(b2)
    db_session.commit()

    # Monkeypatch send_student_scorecard_email to fail only for Alice (first student)
    from app.services import report_delivery_service
    original_send = report_delivery_service.send_student_scorecard_email

    def faulty_send(*args, **kwargs):
        if kwargs.get("email") == "student@apex.edu":
            raise RuntimeError("Simulated network drop on SMTP provider")
        return original_send(*args, **kwargs)

    monkeypatch.setattr(report_delivery_service, "send_student_scorecard_email", faulty_send)

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 202

    # Exactly 1 email delivered (Bob), Alice skipped due to caught exception
    assert len(email_outbox) == 1
    assert email_outbox[0]["recipient"] == "student2.success@apex.edu"

    # Terminal event confirms 1 delivered, 1 skipped
    job_id = response.json()["job_id"]
    job_state = job_tracker.get_job(job_id)
    complete_events = [e for e in job_state.history if e["event"] == "complete"]
    assert complete_events[0]["data"]["delivered_count"] == 1
    assert complete_events[0]["data"]["skipped_count"] == 1


def test_send_reports_eligible_recipients_excludes_cross_tenant_user(
    client, teacher_user, report_assessment_setup, other_institution, db_session
):
    """
    Multi-tenant isolation:
    - User belonging to another institution is excluded from eligible_recipients_count.
    """
    assessment = report_assessment_setup["assessment"]

    # Student from different institution linked to a booklet
    cross_tenant_student = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email="crosstenant@horizon.edu",
        full_name="Cross Tenant Student",
        role=UserRole.STUDENT.value,
        roll_number="HORIZON-001",
        hashed_password=get_password_hash("pass123"),
        is_active=True,
    )
    db_session.add(cross_tenant_student)
    db_session.flush()

    b_cross = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=cross_tenant_student.id,
        roll_number_detected="HORIZON-001",
        original_pdf_s3_key="booklets/bcross.pdf",
        page_count=4,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(b_cross)
    db_session.commit()

    headers = create_token_headers_for_user(teacher_user)
    response = client.post(
        f"/api/v1/assessments/{assessment.id}/send-reports",
        headers=headers,
    )
    assert response.status_code == 202
    # Only the local student is counted in total_recipients, not the cross-tenant student
    assert response.json()["total_recipients"] == 1
    # Only local student receives email
    assert len(email_outbox) == 1
    assert email_outbox[0]["recipient"] == "student@apex.edu"


def test_generate_student_scorecard_pdf_multi_page():
    """
    Direct unit test verifying multi-page scorecard generation:
    - Generates scorecard with 20 questions (exceeding single-page 800pt limit).
    - Verifies doc contains at least 2 pages.
    - Verifies table headers and later questions appear on subsequent page.
    - Verifies handling of None in max_marks and approved_mark.
    """
    questions_data = [
        {
            "question_number": i + 1,
            "max_marks": 5.0 if i > 0 else None,  # Test None handling
            "blooms_level": f"L{(i % 6) + 1}",
            "co_tag": f"CO{(i % 4) + 1}",
            "approved_mark": 4.0 if i > 0 else None,  # Test None handling
            "teacher_feedback": f"Detailed feedback for question {i + 1} with rubric criteria.",
        }
        for i in range(20)
    ]

    pdf_bytes = generate_student_scorecard_pdf(
        institution_name="Apex Engineering College",
        student_name="Priya Patel",
        roll_number="AEC-2026-404",
        student_email="priya.patel@apex.edu",
        course_code="EE401",
        course_name="Power Systems",
        assessment_title="Comprehensive Midterm",
        total_marks=100.0,
        obtained_marks=80.0,
        percentage=80.0,
        questions_data=questions_data,
    )

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    assert len(doc) >= 2

    page1_text = doc[0].get_text()
    assert "Apex Engineering College" in page1_text
    assert "Priya Patel" in page1_text
    assert "Q1" in page1_text

    page2_text = doc[1].get_text()
    # Continuation page repeats column headers
    assert "Teacher Feedback" in page2_text
    assert "Q#" in page2_text
    # Questions past threshold appear on page 2
    assert "Q18" in page2_text or "Q20" in page2_text
    assert "Official System-Generated Scorecard" in page2_text
    assert "DPDP Multi-Tenant Verified" in page2_text
    doc.close()


def test_deliver_assessment_reports_unexpected_error_publishes_error_event(db_session):
    """
    Error resilience verification:
    - Verifies that when deliver_assessment_reports encounters an unhandled exception,
      it publishes an 'error' event to job_tracker and marks the job as terminal.
    """
    job_id = uuid.uuid4()
    job_tracker.register_job(job_id=job_id, metadata={"type": "test_failure"})

    non_existent_id = uuid.uuid4()
    with pytest.raises(ValueError, match="Assessment .* not found"):
        deliver_assessment_reports(
            job_id=job_id,
            assessment_id=non_existent_id,
            db=db_session,
        )

    job_state = job_tracker.get_job(job_id)
    assert job_state is not None
    assert job_state.is_terminal is True
    error_events = [e for e in job_state.history if e["event"] == "error"]
    assert len(error_events) == 1
    assert "not found" in error_events[0]["data"]["error"]
    assert error_events[0]["data"]["progress"] == 0.0


