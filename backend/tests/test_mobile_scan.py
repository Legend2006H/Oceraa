import io
import json
import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch
import numpy as np
from PIL import Image
import pymupdf
import pytest
from fastapi import HTTPException

from app.core.security import get_password_hash
from app.models.assessment import Assessment, AssessmentStatus
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from app.services.intake_service import (
    assemble_images_to_pdf,
    order_corners,
    parse_and_validate_corners,
    rectify_image_perspective,
    validate_and_decode_image,
)
from tests.conftest import create_token_headers_for_user


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------

def make_test_image_bytes(
    fmt: str = "PNG",
    width: int = 120,
    height: int = 160,
    color: str = "red",
) -> bytes:
    """Creates in-memory image bytes for testing."""
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def test_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS501",
        name="Distributed Systems",
        description="Core DS course",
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
        code="CS501",
        name="Distributed Systems Horizon",
        description="Horizon DS course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.ds@apex.edu",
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


@pytest.fixture
def enrolled_student(db_session, test_course, student_user) -> Enrollment:
    enrollment = Enrollment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        student_id=student_user.id,
    )
    db_session.add(enrollment)
    db_session.flush()
    return enrollment


@pytest.fixture
def unenrolled_student(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unenrolled@apex.edu",
        full_name="Bob Unenrolled",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-888",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def test_assessment(db_session, test_course, teacher_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        teacher_id=teacher_user.id,
        title="Midterm DS Exam",
        total_marks=Decimal("60.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def ingesting_assessment(db_session, test_course, teacher_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        teacher_id=teacher_user.id,
        title="Ingesting DS Exam",
        total_marks=Decimal("60.00"),
        status=AssessmentStatus.INGESTING.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def published_assessment(db_session, test_course, teacher_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        teacher_id=teacher_user.id,
        title="Published DS Exam",
        total_marks=Decimal("60.00"),
        status=AssessmentStatus.PUBLISHED.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def other_assessment(db_session, other_course, other_institution_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=other_course.id,
        teacher_id=other_institution_user.id,
        title="Horizon DS Exam",
        total_marks=Decimal("60.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def mock_s3_upload():
    with patch("app.api.v1.intake.upload_fileobj_to_s3") as mock_upload:
        mock_upload.side_effect = lambda fileobj, s3_key, **kwargs: s3_key
        yield mock_upload


# ---------------------------------------------------------------------------
# Unit Tests: intake_service module
# ---------------------------------------------------------------------------

def test_validate_and_decode_image_formats():
    for fmt in ("PNG", "JPEG", "WEBP"):
        img_bytes = make_test_image_bytes(fmt=fmt, width=80, height=100)
        arr = validate_and_decode_image(img_bytes)
        assert isinstance(arr, np.ndarray)
        assert arr.shape == (100, 80, 3)
        assert arr.dtype == np.uint8


def test_validate_and_decode_image_empty_and_corrupt_rejected():
    with pytest.raises(HTTPException) as exc1:
        validate_and_decode_image(b"")
    assert exc1.value.status_code == 400
    assert exc1.value.detail == "File is not a valid or readable image"

    with pytest.raises(HTTPException) as exc2:
        validate_and_decode_image(b"not_an_image_random_bytes_12345")
    assert exc2.value.status_code == 400
    assert exc2.value.detail == "File is not a valid or readable image"

    with pytest.raises(HTTPException) as exc3:
        validate_and_decode_image(b"%PDF-1.4 dummy pdf header")
    assert exc3.value.status_code == 400
    assert exc3.value.detail == "File is not a valid or readable image"


def test_order_corners():
    # Provide corners in arbitrary order: BR, TL, BL, TR
    pts = [[100, 100], [0, 0], [0, 100], [100, 0]]
    ordered = order_corners(pts)
    assert ordered == [(0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)]

    # Rotated/diamond corners where naive sum/diff might collapse
    diamond = [[50, 0], [100, 50], [50, 100], [0, 50]]
    ordered_diamond = order_corners(diamond)
    assert len(set(ordered_diamond)) == 4


def test_rectify_image_perspective():
    img_arr = np.zeros((100, 100, 3), dtype=np.uint8)
    img_arr[:, :] = [128, 64, 32]

    # Without corners
    unwarped = rectify_image_perspective(img_arr, corners=None)
    assert np.array_equal(unwarped, img_arr)

    # With 4 corners
    corners = [(10, 10), (90, 10), (90, 90), (10, 90)]
    rectified = rectify_image_perspective(img_arr, corners=corners)
    assert isinstance(rectified, np.ndarray)
    assert rectified.shape == (80, 80, 3)

    # Collinear corners raise HTTP 400
    collinear = [(10, 10), (20, 20), (30, 30), (40, 40)]
    with pytest.raises(HTTPException) as exc:
        rectify_image_perspective(img_arr, corners=collinear)
    assert exc.value.status_code == 400
    assert "collinear or degenerate" in exc.value.detail


def test_assemble_images_to_pdf():
    img1 = np.zeros((100, 80, 3), dtype=np.uint8)
    img2 = np.ones((120, 90, 3), dtype=np.uint8) * 255
    pdf_bytes = assemble_images_to_pdf([img1, img2])
    assert len(pdf_bytes) > 0

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        assert len(doc) == 2
        assert doc[0].rect.width == 612.0
        assert doc[0].rect.height == 792.0
    finally:
        doc.close()


def test_parse_and_validate_corners():
    # None or empty
    assert parse_and_validate_corners(None, 1) is None
    assert parse_and_validate_corners("", 2) is None
    assert parse_and_validate_corners("null", 1) is None

    # Single image with 4 points
    c_single = json.dumps([[10, 10], [90, 10], [90, 90], [10, 90]])
    res_single = parse_and_validate_corners(c_single, 1)
    assert res_single is not None
    assert len(res_single) == 1
    assert len(res_single[0]) == 4

    # Multi image with 2 sets of 4 points
    c_multi = json.dumps([
        [[10, 10], [90, 10], [90, 90], [10, 90]],
        [[0, 0], [100, 0], [100, 100], [0, 100]],
    ])
    res_multi = parse_and_validate_corners(c_multi, 2)
    assert res_multi is not None
    assert len(res_multi) == 2

    # Malformed JSON
    with pytest.raises(HTTPException) as exc_mal:
        parse_and_validate_corners("invalid json string", 1)
    assert exc_mal.value.status_code == 400
    assert exc_mal.value.detail == "Invalid corners format: must be 4 points per image"

    # Wrong point count (3 points)
    c_wrong_pts = json.dumps([[10, 10], [90, 10], [90, 90]])
    with pytest.raises(HTTPException) as exc_wrong_pts:
        parse_and_validate_corners(c_wrong_pts, 1)
    assert exc_wrong_pts.value.status_code == 400
    assert exc_wrong_pts.value.detail == "Invalid corners format: must be 4 points per image"

    # Count mismatch (1 corner set for 2 images)
    with pytest.raises(HTTPException) as exc_mismatch:
        parse_and_validate_corners(c_single, 2)
    assert exc_mismatch.value.status_code == 400
    assert exc_mismatch.value.detail == "Invalid corners format: must be 4 points per image"

    # NaN / Inf coordinates rejected
    c_nan = json.dumps([[float("nan"), 10], [90, 10], [90, 90], [10, 90]])
    with pytest.raises(HTTPException) as exc_nan:
        parse_and_validate_corners(c_nan, 1)
    assert exc_nan.value.status_code == 400
    assert exc_nan.value.detail == "Invalid corners format: must be 4 points per image"


# ---------------------------------------------------------------------------
# Integration Tests: POST /api/v1/intake/mobile-scan
# ---------------------------------------------------------------------------

def test_mobile_scan_happy_path_multi_image(
    client,
    teacher_token_headers,
    test_assessment,
    db_session,
    mock_s3_upload,
):
    img1 = make_test_image_bytes(fmt="PNG", color="blue")
    img2 = make_test_image_bytes(fmt="JPEG", color="green")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[
            ("files", ("page1.png", img1, "image/png")),
            ("files", ("page2.jpg", img2, "image/jpeg")),
        ],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert "booklet_id" in data
    assert uuid.UUID(data["booklet_id"])
    assert data["assessment_id"] == str(test_assessment.id)
    assert data["page_count"] == 2
    assert data["status"] == "COMPLETED"
    assert data["triage_status"] == "FLAGGED_UNREADABLE"
    assert data["student_id"] is None
    expected_s3_prefix = (
        f"institutions/{test_assessment.course.institution_id}/"
        f"assessments/{test_assessment.id}/booklets/{data['booklet_id']}.pdf"
    )
    assert data["s3_key"] == expected_s3_prefix

    # Verify S3 upload invocation
    assert mock_s3_upload.called
    call_kwargs = mock_s3_upload.call_args[1]
    assert call_kwargs["s3_key"] == expected_s3_prefix
    assert call_kwargs["content_type"] == "application/pdf"

    # Verify DB booklet record
    booklet = db_session.query(Booklet).filter(Booklet.id == uuid.UUID(data["booklet_id"])).first()
    assert booklet is not None
    assert booklet.page_count == 2
    assert booklet.original_pdf_s3_key == expected_s3_prefix
    assert booklet.triage_status == TriageStatus.FLAGGED_UNREADABLE.value

    # Verify assessment status transition from DRAFT to INGESTING
    db_session.refresh(test_assessment)
    assert test_assessment.status == AssessmentStatus.INGESTING.value


def test_mobile_scan_with_explicit_corners_rectification(
    client,
    teacher_token_headers,
    test_assessment,
    db_session,
    mock_s3_upload,
):
    img1 = make_test_image_bytes(fmt="PNG", width=200, height=200)
    corners_json = json.dumps([
        [[20, 20], [180, 25], [175, 185], [15, 180]]
    ])

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "corners": corners_json,
        },
        files=[("files", ("page1.png", img1, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["page_count"] == 1
    assert data["status"] == "COMPLETED"
    assert mock_s3_upload.called

    # Verify uploaded PDF embeds rectified image dimensions
    call_args = mock_s3_upload.call_args
    fileobj = call_args.kwargs.get("fileobj")
    fileobj.seek(0)
    uploaded_pdf = pymupdf.open(stream=fileobj.read(), filetype="pdf")
    try:
        page = uploaded_pdf[0]
        images = page.get_images()
        assert len(images) >= 1
        img_info = uploaded_pdf.extract_image(images[0][0])
        assert img_info["width"] == 160
        assert img_info["height"] == 160
    finally:
        uploaded_pdf.close()


def test_mobile_scan_enrolled_student_by_roll_number(
    client,
    teacher_token_headers,
    test_assessment,
    enrolled_student,
    student_user,
    db_session,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "roll_number": student_user.roll_number,
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] == str(student_user.id)
    assert data["roll_number_detected"] == student_user.roll_number
    assert data["triage_status"] == "READY"

    booklet = db_session.query(Booklet).filter(Booklet.id == uuid.UUID(data["booklet_id"])).first()
    assert booklet.student_id == student_user.id
    assert booklet.triage_status == TriageStatus.READY.value


def test_mobile_scan_enrolled_student_by_student_id(
    client,
    teacher_token_headers,
    test_assessment,
    enrolled_student,
    student_user,
    db_session,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "student_id": str(student_user.id),
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] == str(student_user.id)
    assert data["triage_status"] == "READY"


def test_mobile_scan_unmatched_student_not_enrolled(
    client,
    teacher_token_headers,
    test_assessment,
    unenrolled_student,
    db_session,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")

    # Pass unenrolled student roll number
    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "roll_number": unenrolled_student.roll_number,
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] is None
    assert data["triage_status"] == "FLAGGED_UNREADABLE"
    assert data["roll_number_detected"] == unenrolled_student.roll_number


def test_mobile_scan_unmatched_student_by_student_id_not_enrolled(
    client,
    teacher_token_headers,
    test_assessment,
    unenrolled_student,
    db_session,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")

    # Pass unenrolled student ID
    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "student_id": str(unenrolled_student.id),
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] is None
    assert data["triage_status"] == "FLAGGED_UNREADABLE"


def test_mobile_scan_empty_images_list_rejected(
    client,
    teacher_token_headers,
    test_assessment,
):
    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[],
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "At least one image file is required"


def test_mobile_scan_corrupted_file_rejected(
    client,
    teacher_token_headers,
    test_assessment,
):
    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[("files", ("corrupt.png", b"corrupted_non_image_bytes", "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "File is not a valid or readable image"


def test_mobile_scan_text_file_rejected(
    client,
    teacher_token_headers,
    test_assessment,
):
    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[("files", ("notes.txt", b"Hello world text content", "text/plain"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "File is not a valid or readable image"


def test_mobile_scan_malformed_corners_rejected(
    client,
    teacher_token_headers,
    test_assessment,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "corners": "{malformed_json_not_valid",
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid corners format: must be 4 points per image"


def test_mobile_scan_wrong_number_of_corner_points_rejected(
    client,
    teacher_token_headers,
    test_assessment,
):
    img = make_test_image_bytes(fmt="PNG")
    bad_corners = json.dumps([[10, 10], [90, 10], [90, 90]])  # only 3 points

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "corners": bad_corners,
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid corners format: must be 4 points per image"


def test_mobile_scan_cross_tenant_assessment_forbidden(
    client,
    teacher_token_headers,
    other_assessment,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(other_assessment.id)},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"


def test_mobile_scan_unassigned_teacher_forbidden(
    client,
    unassigned_teacher_headers,
    test_assessment,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=unassigned_teacher_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Only assigned course instructor or institution admin can upload scans"


def test_mobile_scan_student_role_forbidden(
    client,
    student_token_headers,
    test_assessment,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=student_token_headers,
    )

    assert response.status_code == 403


def test_mobile_scan_non_existent_assessment_not_found(
    client,
    teacher_token_headers,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(uuid.uuid4())},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Assessment not found"


def test_mobile_scan_published_assessment_rejected(
    client,
    teacher_token_headers,
    published_assessment,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(published_assessment.id)},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot upload scans for assessment in 'PUBLISHED' status"


def test_mobile_scan_institution_admin_can_upload(
    client,
    admin_token_headers,
    test_assessment,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(test_assessment.id)},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=admin_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "COMPLETED"


def test_mobile_scan_already_ingesting_status_accepted(
    client,
    teacher_token_headers,
    ingesting_assessment,
    db_session,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={"assessment_id": str(ingesting_assessment.id)},
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "COMPLETED"
    db_session.refresh(ingesting_assessment)
    assert ingesting_assessment.status == AssessmentStatus.INGESTING.value


def test_validate_and_decode_image_exif_orientation():
    img = Image.new("RGB", (120, 80), color=(255, 0, 0))
    exif = img.getexif()
    exif[0x0112] = 6  # 90 degrees CW rotation
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)

    arr = validate_and_decode_image(buf.getvalue())
    assert arr.shape == (120, 80, 3)


def test_mobile_scan_deactivated_enrolled_student_not_matched(
    client,
    teacher_token_headers,
    test_assessment,
    test_course,
    test_institution,
    db_session,
    mock_s3_upload,
):
    inactive_user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="inactive.student@apex.edu",
        full_name="Inactive Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-999",
        hashed_password=get_password_hash("password123"),
        is_active=False,
    )
    db_session.add(inactive_user)
    db_session.flush()

    enrollment = Enrollment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        student_id=inactive_user.id,
    )
    db_session.add(enrollment)
    db_session.flush()

    img = make_test_image_bytes(fmt="PNG")

    # Attempt match via roll_number
    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "roll_number": inactive_user.roll_number,
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] is None
    assert data["triage_status"] == "FLAGGED_UNREADABLE"

    # Attempt match via student_id
    response2 = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "student_id": str(inactive_user.id),
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response2.status_code == 201
    data2 = response2.json()
    assert data2["student_id"] is None
    assert data2["triage_status"] == "FLAGGED_UNREADABLE"


def test_mobile_scan_long_roll_number_truncated_safely(
    client,
    teacher_token_headers,
    test_assessment,
    mock_s3_upload,
):
    img = make_test_image_bytes(fmt="PNG")
    long_roll = "ROLL-" + "X" * 60

    response = client.post(
        "/api/v1/intake/mobile-scan",
        data={
            "assessment_id": str(test_assessment.id),
            "roll_number": long_roll,
        },
        files=[("files", ("page1.png", img, "image/png"))],
        headers=teacher_token_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] is None
    assert data["triage_status"] == "FLAGGED_UNREADABLE"
    assert data["roll_number_detected"] == long_roll[:50]
    assert len(data["roll_number_detected"]) == 50

