from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid
import pytest
from app.core.security import create_access_token
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.evaluation import ApprovedMark, InquiryStatus, MarkRevisionAudit, ReevaluationInquiry
from app.models.institution import Institution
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
def inquiry_fixture_setup(db_session, test_institution, teacher_user, student_user):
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
    now = datetime.now(timezone.utc)
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=course.id,
        teacher_id=teacher_user.id,
        title="Mid-Term Examination",
        total_marks=Decimal("50.0"),
        status=AssessmentStatus.PUBLISHED.value,
        published_at=now - timedelta(days=1),  # Published 1 day ago
    )
    db_session.add(assessment)
    db_session.flush()

    # 4. Questions
    q1 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=1,
        max_marks=Decimal("20.0"),
        co_tag="CO1",
        blooms_level="L3",
        text_prompt="Explain AVL Tree rotations.",
    )
    q2 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=2,
        max_marks=Decimal("15.0"),
        co_tag="CO2",
        blooms_level="L4",
        text_prompt="Analyze QuickSort recurrence.",
    )
    q3 = Question(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        question_number=3,
        max_marks=Decimal("15.0"),
        co_tag="CO3",
        blooms_level="L2",
        text_prompt="Dijkstra vs Bellman-Ford.",
    )
    db_session.add_all([q1, q2, q3])
    db_session.flush()

    # 5. Booklet
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=assessment.id,
        student_id=student_user.id,
        original_pdf_s3_key=f"assessments/{assessment.id}/booklets/student.pdf",
        page_count=6,
        triage_status=TriageStatus.EVALUATED.value,
    )
    db_session.add(booklet)
    db_session.flush()

    # 6. Approved Marks
    m1 = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q1.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("14.0"),
        teacher_feedback="Solid reasoning, missing LR double-rotation case.",
        approved_at=now - timedelta(days=1),
    )
    m2 = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q2.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("10.0"),
        teacher_feedback="Recurrence tree diagram unclear.",
        approved_at=now - timedelta(days=1),
    )
    m3 = ApprovedMark(
        id=uuid.uuid4(),
        booklet_id=booklet.id,
        question_id=q3.id,
        evaluator_id=teacher_user.id,
        final_score=Decimal("12.0"),
        teacher_feedback="Good comparison.",
        approved_at=now - timedelta(days=1),
    )
    db_session.add_all([m1, m2, m3])
    db_session.commit()

    return {
        "course": course,
        "assessment": assessment,
        "booklet": booklet,
        "questions": [q1, q2, q3],
        "marks": [m1, m2, m3],
        "student": student_user,
        "teacher": teacher_user,
    }


def test_submit_inquiry_success(client, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    headers = create_student_token(student)

    payload = {
        "approved_mark_id": str(mark1.id),
        "student_note": "I included the LR double rotation diagram on page 2 bottom. Please check.",
    }

    response = client.post("/api/v1/student/inquiries", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["approved_mark_id"] == str(mark1.id)
    assert data["student_id"] == str(student.id)
    assert data["status"] == "OPEN"
    assert data["student_note"] == payload["student_note"]
    assert data["question_number"] == 1
    assert Decimal(str(data["current_score"])) == Decimal("14.0")


def test_submit_inquiry_second_question_success(client, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    mark2 = inquiry_fixture_setup["marks"][1]
    headers = create_student_token(student)

    # 1st inquiry
    res1 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Check question 1 diagram."},
        headers=headers,
    )
    assert res1.status_code == 201

    # 2nd inquiry
    res2 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark2.id), "student_note": "Check question 2 recurrence relation."},
        headers=headers,
    )
    assert res2.status_code == 201
    assert res2.json()["status"] == "OPEN"


def test_submit_inquiry_exceeds_max_two_limit(client, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    mark2 = inquiry_fixture_setup["marks"][1]
    mark3 = inquiry_fixture_setup["marks"][2]
    headers = create_student_token(student)

    # Submit 1st inquiry
    res1 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Note 1"},
        headers=headers,
    )
    assert res1.status_code == 201

    # Submit 2nd inquiry
    res2 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark2.id), "student_note": "Note 2"},
        headers=headers,
    )
    assert res2.status_code == 201

    # Attempt 3rd inquiry -> must fail with HTTP 400
    res3 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark3.id), "student_note": "Note 3"},
        headers=headers,
    )
    assert res3.status_code == 400
    assert "Maximum inquiry limit reached: students can submit inquiries for at most 2 questions per assessment" in res3.json()["detail"]


def test_submit_duplicate_inquiry_for_same_question(client, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    headers = create_student_token(student)

    # Submit 1st inquiry
    res1 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "First note"},
        headers=headers,
    )
    assert res1.status_code == 201

    # Attempt duplicate inquiry for same mark
    res2 = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Second note for same mark"},
        headers=headers,
    )
    assert res2.status_code == 400
    assert "An inquiry has already been submitted for this question" in res2.json()["detail"]


def test_submit_inquiry_expired_past_5_days(client, db_session, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers = create_student_token(student)

    # Move published_at to 6 days ago
    assessment.published_at = datetime.now(timezone.utc) - timedelta(days=5, seconds=60)
    db_session.commit()

    res = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Please check my mark."},
        headers=headers,
    )
    assert res.status_code == 400
    assert "Clarification inquiry period has expired (limited to 5 calendar days from publication)" in res.json()["detail"]


def test_submit_inquiry_note_too_long(client, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    headers = create_student_token(student)

    # Note with 301 chars
    long_note = "a" * 301
    res = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": long_note},
        headers=headers,
    )
    assert res.status_code == 422


def test_submit_inquiry_note_empty_or_whitespace(client, inquiry_fixture_setup):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    headers = create_student_token(student)

    # Empty note
    res = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "   "},
        headers=headers,
    )
    assert res.status_code == 422


def test_submit_inquiry_cross_student_forbidden(client, db_session, test_institution, inquiry_fixture_setup):
    mark1 = inquiry_fixture_setup["marks"][0]

    # Create another student B
    student_b = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student_b@apex.edu",
        full_name="Bob Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-002",
        is_active=True,
    )
    db_session.add(student_b)
    db_session.commit()

    headers_b = create_student_token(student_b)

    # Student B attempts to submit inquiry for Student A's mark
    res = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Checking Alice's question."},
        headers=headers_b,
    )
    assert res.status_code == 403
    assert "Access forbidden: you can only submit inquiries for your own marks" in res.json()["detail"]


def test_submit_inquiry_unenrolled_forbidden(client, db_session, test_institution, inquiry_fixture_setup):
    mark1 = inquiry_fixture_setup["marks"][0]
    booklet = inquiry_fixture_setup["booklet"]

    # Student C owns the booklet but is not enrolled in the course
    student_c = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student_c@apex.edu",
        full_name="Charlie Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-003",
        is_active=True,
    )
    db_session.add(student_c)
    booklet.student_id = student_c.id
    db_session.commit()

    headers_c = create_student_token(student_c)

    res = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Checking question mark."},
        headers=headers_c,
    )
    assert res.status_code == 403
    assert "Student is not enrolled in this course" in res.json()["detail"]


def test_teacher_view_inquiries_inbox(client, inquiry_fixture_setup, teacher_token_headers):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers_student = create_student_token(student)

    # Student submits inquiry
    res = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Please re-evaluate step 2."},
        headers=headers_student,
    )
    assert res.status_code == 201

    # Teacher checks inbox
    res_inbox = client.get(
        f"/api/v1/assessments/{assessment.id}/inquiries",
        headers=teacher_token_headers,
    )
    assert res_inbox.status_code == 200
    inbox = res_inbox.json()
    assert len(inbox) == 1
    assert inbox[0]["student_name"] == "Alice Student"
    assert inbox[0]["question_number"] == 1
    assert inbox[0]["student_note"] == "Please re-evaluate step 2."
    assert inbox[0]["status"] == "OPEN"


def test_teacher_accept_inquiry_success_and_marksheet_recalculated(
    client,
    inquiry_fixture_setup,
    teacher_token_headers,
    db_session,
):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers_student = create_student_token(student)

    # Student submits inquiry
    res_sub = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Please re-check step 2."},
        headers=headers_student,
    )
    assert res_sub.status_code == 201
    inquiry_id = res_sub.json()["id"]

    # Teacher accepts with updated score
    accept_payload = {
        "new_score": 18.0,
        "teacher_response": "Found double rotation in appendix, full marks awarded for step 2.",
    }
    res_accept = client.post(
        f"/api/v1/assessments/{assessment.id}/inquiries/{inquiry_id}/accept",
        json=accept_payload,
        headers=teacher_token_headers,
    )
    assert res_accept.status_code == 200
    acc_data = res_accept.json()
    assert acc_data["status"] == "RESOLVED"
    assert acc_data["teacher_response"] == accept_payload["teacher_response"]
    assert acc_data["resolved_at"] is not None

    # Verify ApprovedMark in DB updated
    db_session.expire_all()
    updated_mark = db_session.query(ApprovedMark).filter(ApprovedMark.id == mark1.id).first()
    assert Decimal(str(updated_mark.final_score)) == Decimal("18.0")

    # Verify MarkRevisionAudit created
    audit = (
        db_session.query(MarkRevisionAudit)
        .filter(MarkRevisionAudit.approved_mark_id == mark1.id)
        .first()
    )
    assert audit is not None
    assert Decimal(str(audit.previous_score)) == Decimal("14.0")
    assert Decimal(str(audit.new_score)) == Decimal("18.0")
    assert "Re-evaluation inquiry accepted" in audit.change_reason

    # Verify student marksheet query reflects updated score and recalculates total & percentage
    # Initial: 14 + 10 + 12 = 36 / 50 (72.0%)
    # Updated: 18 + 10 + 12 = 40 / 50 (80.0%)
    res_sheet = client.get(
        f"/api/v1/student/assessments/{assessment.id}/marksheet",
        headers=headers_student,
    )
    assert res_sheet.status_code == 200
    sheet = res_sheet.json()
    assert Decimal(str(sheet["assessment"]["total_obtained_marks"])) == Decimal("40.0")
    assert Decimal(str(sheet["assessment"]["percentage"])) == Decimal("80.0")
    # Verify inquiry object attached on question 1
    q1_data = next(q for q in sheet["questions"] if q["question_number"] == 1)
    assert q1_data["inquiry"] is not None
    assert q1_data["inquiry"]["status"] == "RESOLVED"
    assert q1_data["inquiry"]["teacher_response"] == accept_payload["teacher_response"]


def test_teacher_accept_inquiry_invalid_score(
    client,
    inquiry_fixture_setup,
    teacher_token_headers,
):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers_student = create_student_token(student)

    res_sub = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Score check."},
        headers=headers_student,
    )
    inquiry_id = res_sub.json()["id"]

    # Exceeds question max_marks (20.0) -> attempt 25.0
    res_over = client.post(
        f"/api/v1/assessments/{assessment.id}/inquiries/{inquiry_id}/accept",
        json={"new_score": 25.0, "teacher_response": "Extra marks"},
        headers=teacher_token_headers,
    )
    assert res_over.status_code == 400
    assert "New score must be between 0 and question maximum marks (20.00)" in res_over.json()["detail"]


def test_teacher_accept_inquiry_long_note_truncates_audit_reason_cleanly(
    client,
    inquiry_fixture_setup,
    teacher_token_headers,
    db_session,
):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers_student = create_student_token(student)

    # 300 character note
    long_note = "A" * 300
    res_sub = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": long_note},
        headers=headers_student,
    )
    assert res_sub.status_code == 201
    inquiry_id = res_sub.json()["id"]

    # Teacher accepts with empty response note -> change_reason would overflow without truncation
    res_acc = client.post(
        f"/api/v1/assessments/{assessment.id}/inquiries/{inquiry_id}/accept",
        json={"new_score": 18.0},
        headers=teacher_token_headers,
    )
    assert res_acc.status_code == 200

    # Verify audit record exists and change_reason length is <= 255
    db_session.expire_all()
    audit = db_session.query(MarkRevisionAudit).filter(
        MarkRevisionAudit.approved_mark_id == mark1.id
    ).order_by(MarkRevisionAudit.timestamp.desc()).first()
    assert audit is not None
    assert len(audit.change_reason) <= 255
    assert audit.change_reason.startswith("Re-evaluation inquiry accepted: AAAAA")


def test_teacher_dismiss_inquiry_success(
    client,
    inquiry_fixture_setup,
    teacher_token_headers,
    db_session,
):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers_student = create_student_token(student)

    res_sub = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Re-evaluate question."},
        headers=headers_student,
    )
    inquiry_id = res_sub.json()["id"]

    dismiss_payload = {
        "teacher_response": "Marks awarded match the rubric criteria. Double rotation was incomplete.",
    }
    res_dismiss = client.post(
        f"/api/v1/assessments/{assessment.id}/inquiries/{inquiry_id}/dismiss",
        json=dismiss_payload,
        headers=teacher_token_headers,
    )
    assert res_dismiss.status_code == 200
    dis_data = res_dismiss.json()
    assert dis_data["status"] == "DISMISSED"
    assert dis_data["teacher_response"] == dismiss_payload["teacher_response"]
    assert dis_data["resolved_at"] is not None

    # Score remains unchanged
    db_session.expire_all()
    mark = db_session.query(ApprovedMark).filter(ApprovedMark.id == mark1.id).first()
    assert Decimal(str(mark.final_score)) == Decimal("14.0")

    # MarkRevisionAudit not added
    audits = db_session.query(MarkRevisionAudit).filter(MarkRevisionAudit.approved_mark_id == mark1.id).all()
    assert len(audits) == 0


def test_resolve_already_resolved_or_dismissed_inquiry(
    client,
    inquiry_fixture_setup,
    teacher_token_headers,
):
    student = inquiry_fixture_setup["student"]
    mark1 = inquiry_fixture_setup["marks"][0]
    assessment = inquiry_fixture_setup["assessment"]
    headers_student = create_student_token(student)

    res_sub = client.post(
        "/api/v1/student/inquiries",
        json={"approved_mark_id": str(mark1.id), "student_note": "Review question."},
        headers=headers_student,
    )
    inquiry_id = res_sub.json()["id"]

    # Dismiss inquiry
    client.post(
        f"/api/v1/assessments/{assessment.id}/inquiries/{inquiry_id}/dismiss",
        json={"teacher_response": "First dismissal"},
        headers=teacher_token_headers,
    )

    # Attempt second resolve -> HTTP 400
    res_dup = client.post(
        f"/api/v1/assessments/{assessment.id}/inquiries/{inquiry_id}/accept",
        json={"new_score": 16.0},
        headers=teacher_token_headers,
    )
    assert res_dup.status_code == 400
    assert "Inquiry is already DISMISSED" in res_dup.json()["detail"]


def test_cross_tenant_teacher_forbidden(
    client,
    inquiry_fixture_setup,
    other_institution_token_headers,
):
    assessment = inquiry_fixture_setup["assessment"]

    # Teacher from another institution attempts to access inbox
    res = client.get(
        f"/api/v1/assessments/{assessment.id}/inquiries",
        headers=other_institution_token_headers,
    )
    assert res.status_code == 403
    assert "Cross-tenant access forbidden" in res.json()["detail"]
