import asyncio
import io
import json
import threading
import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient
import pymupdf

from app.core.jobs import job_tracker
from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.services.segmentation_service import extract_roll_and_student, segment_batch_pdf
from tests.conftest import create_token_headers_for_user


# ---------------------------------------------------------------------------
# Helpers for generating test PDFs
# ---------------------------------------------------------------------------

def make_test_pdf_with_pages(page_texts: list[str]) -> bytes:
    """Creates a multi-page PDF with custom text on each page."""
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page(width=612, height=792)
        if text:
            page.insert_text((72, 72), text)
    return doc.tobytes()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def clean_job_tracker():
    job_tracker.clear()
    yield
    job_tracker.clear()


@pytest.fixture
def mock_upload_fn():
    """Mock upload function tracking uploaded keys."""
    uploaded = []

    def _upload(fileobj, s3_key, **kwargs):
        uploaded.append(s3_key)
        return s3_key

    mock = MagicMock(side_effect=_upload)
    mock.uploaded = uploaded
    return mock


@pytest.fixture
def seg_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS301",
        name="Data Structures",
        description="Core DS Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def other_inst_course(db_session, other_institution, other_institution_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        instructor_id=other_institution_user.id,
        code="CS301",
        name="Data Structures",
        description="Horizon DS Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def student_1(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student1@apex.edu",
        full_name="Student One",
        role=UserRole.STUDENT.value,
        roll_number="CS-001",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def student_2(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student2@apex.edu",
        full_name="Student Two",
        role=UserRole.STUDENT.value,
        roll_number="CS-002",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def student_unenrolled(db_session, test_institution) -> User:
    """Student belonging to the same institution but not enrolled in seg_course."""
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unenrolled@apex.edu",
        full_name="Unenrolled Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-999",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def student_other_inst(db_session, other_institution) -> User:
    """Student belonging to a different institution."""
    user = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email="student@horizon.edu",
        full_name="Horizon Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-001",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def enrollments(db_session, seg_course, student_1, student_2):
    e1 = Enrollment(id=uuid.uuid4(), course_id=seg_course.id, student_id=student_1.id)
    e2 = Enrollment(id=uuid.uuid4(), course_id=seg_course.id, student_id=student_2.id)
    db_session.add_all([e1, e2])
    db_session.flush()
    return [e1, e2]


@pytest.fixture
def seg_assessment(db_session, seg_course, teacher_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=seg_course.id,
        teacher_id=teacher_user.id,
        title="DS Midterm 2026",
        total_marks=Decimal("100.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def other_inst_assessment(db_session, other_inst_course, other_institution_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=other_inst_course.id,
        teacher_id=other_institution_user.id,
        title="Horizon DS Midterm",
        total_marks=Decimal("100.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.ds.teacher@apex.edu",
        full_name="Prof. Unassigned DS",
        role=UserRole.TEACHER.value,
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def unassigned_teacher_headers(unassigned_teacher) -> dict:
    return create_token_headers_for_user(unassigned_teacher)


# ---------------------------------------------------------------------------
# Unit Tests: Roll Number & Student Extraction Heuristics
# ---------------------------------------------------------------------------

def test_extract_roll_and_student_labeled_match(student_1, student_2):
    text = "APEX UNIVERSITY\nRoll No: CS-001\nExam Booklet"
    roll, matched = extract_roll_and_student(text, [student_1, student_2])
    assert roll == "CS-001"
    assert matched is not None
    assert matched.id == student_1.id


def test_extract_roll_and_student_labeled_with_trailing_period(student_1, student_2):
    text = "APEX UNIVERSITY\nRoll No.: CS-001\nExam Booklet"
    roll, matched = extract_roll_and_student(text, [student_1, student_2])
    assert roll == "CS-001"
    assert matched is not None
    assert matched.id == student_1.id


def test_extract_roll_and_student_standalone_match(student_1, student_2):
    text = "APEX UNIVERSITY\nCandidate CS-002 Answer Sheet"
    roll, matched = extract_roll_and_student(text, [student_1, student_2])
    assert roll == "CS-002"
    assert matched is not None
    assert matched.id == student_2.id


def test_extract_roll_and_student_unenrolled_labeled(student_1, student_2):
    text = "Roll Number: EXT-999\nSubject: CS301"
    roll, matched = extract_roll_and_student(text, [student_1, student_2])
    assert roll == "EXT-999"
    assert matched is None


def test_extract_roll_and_student_empty_or_unreadable(student_1, student_2):
    text = "No candidate details found here."
    roll, matched = extract_roll_and_student(text, [student_1, student_2])
    assert roll is None
    assert matched is None


# ---------------------------------------------------------------------------
# Unit Tests: Slicing, Flagging, and S3 Uploads (segment_batch_pdf)
# ---------------------------------------------------------------------------

def test_segment_batch_pdf_regular_8_pages_two_ready_booklets(
    db_session,
    seg_assessment,
    enrollments,
    student_1,
    student_2,
    mock_upload_fn,
):
    job_id = uuid.uuid4()
    # 8 pages: pages 0-3 belong to student 1 (CS-001), pages 4-7 belong to student 2 (CS-002)
    page_texts = [
        "Roll No: CS-001\nQ1 Answer", "", "", "",
        "Roll No: CS-002\nQ1 Answer", "", "", "",
    ]
    pdf_bytes = make_test_pdf_with_pages(page_texts)

    booklets = segment_batch_pdf(
        job_id=job_id,
        assessment_id=seg_assessment.id,
        file_bytes=pdf_bytes,
        db=db_session,
        upload_fn=mock_upload_fn,
    )

    assert len(booklets) == 2
    # Verify Booklet 1
    b1 = booklets[0]
    assert b1.page_count == 4
    assert b1.student_id == student_1.id
    assert b1.roll_number_detected == "CS-001"
    assert b1.triage_status == TriageStatus.READY.value

    # Verify Booklet 2
    b2 = booklets[1]
    assert b2.page_count == 4
    assert b2.student_id == student_2.id
    assert b2.roll_number_detected == "CS-002"
    assert b2.triage_status == TriageStatus.READY.value

    # Verify S3 upload was invoked for both booklets
    assert mock_upload_fn.call_count == 2
    assert f"booklets/{b1.id}.pdf" in mock_upload_fn.uploaded[0]
    assert f"booklets/{b2.id}.pdf" in mock_upload_fn.uploaded[1]


def test_segment_batch_pdf_irregular_7_pages_flags_irregular_chunk(
    db_session,
    seg_assessment,
    enrollments,
    student_1,
    student_2,
    mock_upload_fn,
):
    job_id = uuid.uuid4()
    # 7 pages: 4 pages (CS-001) + 3 pages (CS-002)
    page_texts = [
        "Roll No: CS-001\nPage 1", "Page 2", "Page 3", "Page 4",
        "Roll No: CS-002\nPage 5", "Page 6", "Page 7",
    ]
    pdf_bytes = make_test_pdf_with_pages(page_texts)

    booklets = segment_batch_pdf(
        job_id=job_id,
        assessment_id=seg_assessment.id,
        file_bytes=pdf_bytes,
        db=db_session,
        upload_fn=mock_upload_fn,
    )

    assert len(booklets) == 2
    b1, b2 = booklets[0], booklets[1]

    # Booklet 1: 4 pages, valid enrolled student -> READY
    assert b1.page_count == 4
    assert b1.student_id == student_1.id
    assert b1.triage_status == TriageStatus.READY.value

    # Booklet 2: 3 pages -> strictly FLAGGED_UNREADABLE
    assert b2.page_count == 3
    assert b2.triage_status == TriageStatus.FLAGGED_UNREADABLE.value


def test_segment_batch_pdf_unreadable_roll_flagged(
    db_session,
    seg_assessment,
    enrollments,
    mock_upload_fn,
):
    job_id = uuid.uuid4()
    # 4 pages without any roll number or candidate info
    page_texts = ["Blurred scan header", "", "", ""]
    pdf_bytes = make_test_pdf_with_pages(page_texts)

    booklets = segment_batch_pdf(
        job_id=job_id,
        assessment_id=seg_assessment.id,
        file_bytes=pdf_bytes,
        db=db_session,
        upload_fn=mock_upload_fn,
    )

    assert len(booklets) == 1
    b = booklets[0]
    assert b.page_count == 4
    assert b.student_id is None
    assert b.roll_number_detected is None
    assert b.triage_status == TriageStatus.FLAGGED_UNREADABLE.value


def test_segment_batch_pdf_unenrolled_roll_flagged(
    db_session,
    seg_assessment,
    enrollments,
    mock_upload_fn,
):
    job_id = uuid.uuid4()
    # 4 pages with roll number not enrolled in course
    page_texts = ["Roll No: EXT-999\nAnswers", "", "", ""]
    pdf_bytes = make_test_pdf_with_pages(page_texts)

    booklets = segment_batch_pdf(
        job_id=job_id,
        assessment_id=seg_assessment.id,
        file_bytes=pdf_bytes,
        db=db_session,
        upload_fn=mock_upload_fn,
    )

    assert len(booklets) == 1
    b = booklets[0]
    assert b.page_count == 4
    assert b.student_id is None
    assert b.roll_number_detected == "EXT-999"
    assert b.triage_status == TriageStatus.FLAGGED_UNREADABLE.value


# ---------------------------------------------------------------------------
# Integration Tests: GET /api/v1/jobs/{job_id}/stream (SSE Streaming)
# ---------------------------------------------------------------------------

def test_sse_stream_completed_job_replays_events(client):
    job_id = uuid.uuid4()
    job_tracker.register_job(job_id)
    job_tracker.publish_event(job_id, "progress", {"progress": 50.0, "processed": 1, "total": 2})
    job_tracker.publish_event(
        job_id,
        "complete",
        {"progress": 100.0, "total_booklets": 2, "flagged_count": 0, "ready_count": 2},
    )

    response = client.get(f"/api/v1/jobs/{job_id}/stream")
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    body = response.text

    assert "event: progress" in body
    assert '"progress": 50.0' in body
    assert "event: complete" in body
    assert '"total_booklets": 2' in body


def test_sse_stream_non_existent_job_returns_404(client):
    random_id = uuid.uuid4()
    response = client.get(f"/api/v1/jobs/{random_id}/stream")
    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"


def test_sse_stream_error_event_on_failure(client):
    job_id = uuid.uuid4()
    job_tracker.register_job(job_id)
    job_tracker.publish_event(job_id, "error", {"error": "Corrupt PDF stream", "progress": 0.0})

    response = client.get(f"/api/v1/jobs/{job_id}/stream")
    assert response.status_code == 200
    body = response.text
    assert "event: error" in body
    assert "Corrupt PDF stream" in body


@pytest.mark.asyncio
async def test_live_sse_stream_active_job_order():
    job_id = uuid.uuid4()
    job_tracker.register_job(job_id)

    received_events = []

    async def consume():
        async for chunk in job_tracker.stream_events(job_id):
            if chunk.startswith("event:"):
                lines = chunk.strip().split("\n")
                event_name = lines[0].replace("event: ", "").strip()
                payload = json.loads(lines[1].replace("data: ", "").strip())
                received_events.append((event_name, payload))

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.01)

    # Publish events to active job
    job_tracker.publish_event(job_id, "progress", {"progress": 33.3, "processed": 1, "total": 3})
    await asyncio.sleep(0.01)
    job_tracker.publish_event(job_id, "progress", {"progress": 66.7, "processed": 2, "total": 3})
    await asyncio.sleep(0.01)
    job_tracker.publish_event(
        job_id,
        "complete",
        {"progress": 100.0, "total_booklets": 3, "flagged_count": 0, "ready_count": 3},
    )

    await asyncio.wait_for(task, timeout=2.0)

    assert len(received_events) == 3
    assert received_events[0] == ("progress", {"progress": 33.3, "processed": 1, "total": 3})
    assert received_events[1] == ("progress", {"progress": 66.7, "processed": 2, "total": 3})
    assert received_events[2] == (
        "complete",
        {"progress": 100.0, "total_booklets": 3, "flagged_count": 0, "ready_count": 3},
    )


@pytest.mark.asyncio
async def test_live_sse_stream_from_background_thread():
    job_id = uuid.uuid4()
    job_tracker.register_job(job_id)

    received_events = []

    async def consume():
        async for chunk in job_tracker.stream_events(job_id):
            if chunk.startswith("event:"):
                lines = chunk.strip().split("\n")
                event_name = lines[0].replace("event: ", "").strip()
                payload = json.loads(lines[1].replace("data: ", "").strip())
                received_events.append((event_name, payload))

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.01)

    # Publish from background thread using loop.call_soon_threadsafe
    def worker():
        job_tracker.publish_event(job_id, "progress", {"progress": 50.0})
        job_tracker.publish_event(job_id, "complete", {"progress": 100.0})

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()

    await asyncio.wait_for(task, timeout=2.0)

    assert len(received_events) == 2
    assert received_events[0][0] == "progress"
    assert received_events[1][0] == "complete"


# ---------------------------------------------------------------------------
# Integration Tests: GET /api/v1/assessments/{id}/triage
# ---------------------------------------------------------------------------

def test_get_assessment_triage_by_instructor(
    client,
    teacher_token_headers,
    seg_assessment,
    db_session,
    student_1,
):
    # Add ready booklet and flagged booklet
    b1 = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=student_1.id,
        roll_number_detected="CS-001",
        original_pdf_s3_key="s3://key1.pdf",
        page_count=4,
        triage_status=TriageStatus.READY.value,
    )
    b2 = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected="EXT-999",
        original_pdf_s3_key="s3://key2.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add_all([b1, b2])
    db_session.commit()

    response = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["assessment_id"] == str(seg_assessment.id)
    assert data["total_booklets"] == 2
    assert data["flagged_count"] == 1
    assert data["ready_count"] == 1
    assert len(data["booklets"]) == 2
    assert len(data["items"]) == 2

    # Verify student_name is serialized when available
    ready_item = next(b for b in data["booklets"] if b["id"] == str(b1.id))
    assert ready_item["student_name"] == "Student One"


def test_get_assessment_triage_by_admin(
    client,
    admin_token_headers,
    seg_assessment,
    db_session,
):
    response = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=admin_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["assessment_id"] == str(seg_assessment.id)
    assert data["total_booklets"] == 0


def test_get_assessment_triage_cross_tenant_forbidden(
    client,
    other_institution_token_headers,
    seg_assessment,
):
    response = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=other_institution_token_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"


def test_get_assessment_triage_unassigned_teacher_forbidden(
    client,
    unassigned_teacher_headers,
    seg_assessment,
):
    response = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=unassigned_teacher_headers,
    )
    assert response.status_code == 403
    assert "Only assigned course instructor or institution admin" in response.json()["detail"]


def test_get_assessment_triage_student_role_forbidden(
    client,
    student_token_headers,
    seg_assessment,
):
    response = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=student_token_headers,
    )
    assert response.status_code == 403


def test_get_assessment_triage_not_found(client, teacher_token_headers):
    random_id = uuid.uuid4()
    response = client.get(
        f"/api/v1/assessments/{random_id}/triage",
        headers=teacher_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Assessment not found"


# ---------------------------------------------------------------------------
# Integration Tests: PATCH /api/v1/booklets/{id}/realign
# ---------------------------------------------------------------------------

def test_realign_flagged_booklet_with_valid_enrolled_student(
    client,
    teacher_token_headers,
    seg_assessment,
    enrollments,
    student_1,
    db_session,
):
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected="CS-WRONG",
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_1.id)},
        headers=teacher_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(booklet.id)
    assert data["student_id"] == str(student_1.id)
    assert data["roll_number_detected"] == "CS-001"
    assert data["triage_status"] == TriageStatus.READY.value

    # Verify DB persistence
    db_session.refresh(booklet)
    assert booklet.student_id == student_1.id
    assert booklet.triage_status == TriageStatus.READY.value


def test_realign_booklet_with_unenrolled_student_rejected(
    client,
    teacher_token_headers,
    seg_assessment,
    enrollments,
    student_unenrolled,
    db_session,
):
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected=None,
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_unenrolled.id)},
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Student is not enrolled in this course"


def test_realign_booklet_with_inactive_student_rejected(
    client,
    teacher_token_headers,
    seg_assessment,
    seg_course,
    student_1,
    db_session,
):
    # Set student to inactive
    student_1.is_active = False
    db_session.add(student_1)
    db_session.commit()

    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected=None,
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_1.id)},
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Student is inactive"

    # Restore is_active
    student_1.is_active = True
    db_session.add(student_1)
    db_session.commit()


def test_realign_booklet_with_irregular_page_count_rejected(
    client,
    teacher_token_headers,
    seg_assessment,
    enrollments,
    student_1,
    db_session,
):
    # Booklet with page_count == 3 (irregular)
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected=None,
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=3,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_1.id)},
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    assert "irregular page count" in response.json()["detail"]


def test_realign_booklet_with_other_institution_student_rejected(
    client,
    teacher_token_headers,
    seg_assessment,
    enrollments,
    student_other_inst,
    db_session,
):
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected=None,
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_other_inst.id)},
        headers=teacher_token_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Student is not enrolled in this course"


def test_realign_booklet_cross_tenant_forbidden(
    client,
    other_institution_token_headers,
    seg_assessment,
    student_1,
    db_session,
):
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected=None,
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_1.id)},
        headers=other_institution_token_headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"


def test_realign_booklet_unassigned_teacher_forbidden(
    client,
    unassigned_teacher_headers,
    seg_assessment,
    enrollments,
    student_1,
    db_session,
):
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=seg_assessment.id,
        student_id=None,
        roll_number_detected=None,
        original_pdf_s3_key="s3://booklet.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_1.id)},
        headers=unassigned_teacher_headers,
    )
    assert response.status_code == 403
    assert "Only assigned course instructor or institution admin" in response.json()["detail"]


def test_realign_non_existent_booklet_returns_404(
    client,
    teacher_token_headers,
    student_1,
):
    random_id = uuid.uuid4()
    response = client.patch(
        f"/api/v1/booklets/{random_id}/realign",
        json={"student_id": str(student_1.id)},
        headers=teacher_token_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Booklet not found"


# ---------------------------------------------------------------------------
# End-to-End Integration Flow: Upload -> Background Segmentation -> SSE -> Triage -> Realign
# ---------------------------------------------------------------------------

def test_e2e_segmentation_flow(
    client,
    teacher_token_headers,
    seg_assessment,
    enrollments,
    student_1,
    student_2,
    db_session,
):
    # 8-page batch: CS-001 (pages 0-3), unreadable (pages 4-7)
    page_texts = [
        "Roll No: CS-001\nValid booklet", "", "", "",
        "Blurry scan roll number unreadable", "", "", "",
    ]
    pdf_bytes = make_test_pdf_with_pages(page_texts)

    with patch("app.api.v1.assessments.upload_fileobj_to_s3") as mock_batch_s3, \
         patch("app.core.storage.upload_fileobj_to_s3") as mock_booklet_s3:
        mock_batch_s3.side_effect = lambda fileobj, s3_key, **kwargs: s3_key
        mock_booklet_s3.side_effect = lambda fileobj, s3_key, **kwargs: s3_key

        upload_res = client.post(
            f"/api/v1/assessments/{seg_assessment.id}/scans",
            files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
            headers=teacher_token_headers,
        )

        assert upload_res.status_code == 202
        assert mock_booklet_s3.call_count == 2
    job_id = upload_res.json()["job_id"]

    # 1. Verify SSE stream
    stream_res = client.get(f"/api/v1/jobs/{job_id}/stream")
    assert stream_res.status_code == 200
    assert "event: complete" in stream_res.text

    # 2. Verify triage dashboard
    triage_res = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=teacher_token_headers,
    )
    assert triage_res.status_code == 200
    triage_data = triage_res.json()
    assert triage_data["total_booklets"] == 2
    assert triage_data["ready_count"] == 1
    assert triage_data["flagged_count"] == 1

    # Locate the flagged booklet
    flagged_booklet = next(
        b for b in triage_data["booklets"]
        if b["triage_status"] == TriageStatus.FLAGGED_UNREADABLE.value
    )

    # 3. Realign flagged booklet to student 2
    realign_res = client.patch(
        f"/api/v1/booklets/{flagged_booklet['id']}/realign",
        json={"student_id": str(student_2.id)},
        headers=teacher_token_headers,
    )
    assert realign_res.status_code == 200
    assert realign_res.json()["triage_status"] == TriageStatus.READY.value
    assert realign_res.json()["student_id"] == str(student_2.id)

    # 4. Check triage again - now 2 ready, 0 flagged
    triage_res_2 = client.get(
        f"/api/v1/assessments/{seg_assessment.id}/triage",
        headers=teacher_token_headers,
    )
    assert triage_res_2.json()["ready_count"] == 2
    assert triage_res_2.json()["flagged_count"] == 0


def test_realign_booklet_by_admin(
    client,
    admin_token_headers,
    seg_assessment,
    enrollments,
    student_1,
    db_session,
):
    booklet = Booklet(
        assessment_id=seg_assessment.id,
        student_id=None,
        original_pdf_s3_key="dummy_key.pdf",
        page_count=4,
        triage_status=TriageStatus.FLAGGED_UNREADABLE.value,
    )
    db_session.add(booklet)
    db_session.commit()
    db_session.refresh(booklet)

    response = client.patch(
        f"/api/v1/booklets/{booklet.id}/realign",
        json={"student_id": str(student_1.id)},
        headers=admin_token_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["triage_status"] == TriageStatus.READY.value
    assert data["student_id"] == str(student_1.id)


def test_segmentation_task_failure_rollback_and_error_event(
    db_session,
):
    bad_assessment_id = uuid.uuid4()
    job_id = uuid.uuid4()
    pdf_bytes = b"%PDF-1.4 dummy invalid content"

    with pytest.raises(ValueError, match="Assessment .* not found"):
        segment_batch_pdf(
            job_id=job_id,
            assessment_id=bad_assessment_id,
            file_bytes=pdf_bytes,
            db=db_session,
        )

    job = job_tracker.get_job(job_id)
    assert job is not None
    assert job.is_terminal is True
    error_events = [ev for ev in job.history if ev["event"] == "error"]
    assert len(error_events) == 1
    assert "error" in error_events[0]["data"]

