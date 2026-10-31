import io
import uuid
from decimal import Decimal
from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
import pymupdf

from app.core.config import settings
from app.core.security import get_password_hash
from app.core.storage import upload_fileobj_to_s3
from app.models.assessment import Assessment, AssessmentStatus
from app.models.course import Course
from app.models.user import User, UserRole
from app.services.intake_service import PreflightResult, validate_pdf_preflight
from tests.conftest import create_token_headers_for_user


# ---------------------------------------------------------------------------
# Helpers for generating test PDFs
# ---------------------------------------------------------------------------

def make_pdf_bytes(pages: int = 1, img_w: int = 1700, img_h: int = 2200, page_w: int = 612, page_h: int = 792) -> bytes:
    """Creates a valid PDF with given page count and embedded image dimensions."""
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=page_w, height=page_h)
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, img_w, img_h), 0)
        page.insert_image(page.rect, pixmap=pix)
    return doc.tobytes()


def make_encrypted_pdf_bytes(password: str = "secret123") -> bytes:
    """Creates an AES-256 encrypted / password-protected PDF."""
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((50, 50), "Confidential Exam Document")
    return doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw=password,
        owner_pw="masterkey123",
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def test_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS401",
        name="Operating Systems",
        description="OS Core Course",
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
        code="CS401",
        name="Operating Systems",
        description="Horizon OS Course",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def unassigned_teacher(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="unassigned.os.teacher@apex.edu",
        full_name="Prof. Unassigned OS",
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
def test_assessment(db_session, test_course, teacher_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=test_course.id,
        teacher_id=teacher_user.id,
        title="Midterm OS Exam",
        total_marks=Decimal("50.00"),
        status=AssessmentStatus.DRAFT.value,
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
        title="Midterm Horizon OS Exam",
        total_marks=Decimal("50.00"),
        status=AssessmentStatus.DRAFT.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def mock_s3_upload():
    with patch("app.api.v1.assessments.upload_fileobj_to_s3") as mock_upload:
        mock_upload.side_effect = lambda fileobj, s3_key, **kwargs: s3_key
        yield mock_upload


# ---------------------------------------------------------------------------
# Unit Tests: validate_pdf_preflight service
# ---------------------------------------------------------------------------

def test_preflight_valid_single_and_multi_page():
    # 200 DPI (1700x2200 on 612x792 pt page)
    pdf_2_pages = make_pdf_bytes(pages=2, img_w=1700, img_h=2200)
    res = validate_pdf_preflight(pdf_2_pages)
    assert isinstance(res, PreflightResult)
    assert res.total_pages == 2

    # 300 DPI (2550x3300 on 612x792 pt page)
    pdf_4_pages = make_pdf_bytes(pages=4, img_w=2550, img_h=3300)
    res4 = validate_pdf_preflight(pdf_4_pages)
    assert res4.total_pages == 4


def test_preflight_empty_file_rejected():
    with pytest.raises(HTTPException) as exc_info:
        validate_pdf_preflight(b"")
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid or corrupt PDF document"


def test_preflight_corrupt_file_rejected():
    with pytest.raises(HTTPException) as exc_info:
        validate_pdf_preflight(b"NOT_A_VALID_PDF_STREAM_12345")
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid or corrupt PDF document"


def test_preflight_encrypted_pdf_rejected():
    enc_pdf = make_encrypted_pdf_bytes("secretpass")
    with pytest.raises(HTTPException) as exc_info:
        validate_pdf_preflight(enc_pdf)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Encrypted or password-protected PDFs are not supported"


def test_preflight_low_dpi_page_1_rejected():
    # 72 DPI (612x792 on 612x792 page)
    low_dpi_pdf = make_pdf_bytes(pages=1, img_w=612, img_h=792)
    with pytest.raises(HTTPException) as exc_info:
        validate_pdf_preflight(low_dpi_pdf)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Scan resolution on page 1 (72 DPI) is below minimum required 150 DPI"


def test_preflight_low_dpi_page_2_rejected():
    # Page 1: 200 DPI, Page 2: 100 DPI
    doc = pymupdf.open()
    p1 = doc.new_page(width=612, height=792)
    pix1 = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 1700, 2200), 0)
    p1.insert_image(p1.rect, pixmap=pix1)

    p2 = doc.new_page(width=612, height=792)
    pix2 = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 850, 1100), 0)
    p2.insert_image(p2.rect, pixmap=pix2)
    mixed_pdf = doc.tobytes()

    with pytest.raises(HTTPException) as exc_info:
        validate_pdf_preflight(mixed_pdf)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Scan resolution on page 2 (100 DPI) is below minimum required 150 DPI"


def test_preflight_small_icons_skipped_no_false_positive():
    # Page with a small icon (<100px, e.g. 50x50) should not trigger low DPI rejection
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), 0)
    page.insert_image(pymupdf.Rect(50, 50, 100, 100), pixmap=pix)
    icon_pdf = doc.tobytes()

    res = validate_pdf_preflight(icon_pdf)
    assert res.total_pages == 1


def test_preflight_corrupt_page_or_zero_dimensions_rejected():
    mock_doc = MagicMock()
    mock_page = MagicMock()
    mock_page.rect.width = 0
    mock_page.rect.height = 100
    mock_doc.__len__.return_value = 1
    mock_doc.is_encrypted = False
    mock_doc.needs_pass = False
    mock_doc.__getitem__.return_value = mock_page

    with patch("pymupdf.open", return_value=mock_doc):
        with pytest.raises(HTTPException) as exc_info:
            validate_pdf_preflight(b"%PDF-1.4 dummy")
        assert exc_info.value.status_code == 400
        assert exc_info.value.detail == "Invalid or corrupt PDF document"

    # Also verify exception during page iteration raises 400
    mock_doc.__getitem__.side_effect = RuntimeError("Corrupt page stream")
    with patch("pymupdf.open", return_value=mock_doc):
        with pytest.raises(HTTPException) as exc_info:
            validate_pdf_preflight(b"%PDF-1.4 dummy")
        assert exc_info.value.status_code == 400
        assert exc_info.value.detail == "Invalid or corrupt PDF document"


# ---------------------------------------------------------------------------
# Unit Tests: upload_fileobj_to_s3 storage helper
# ---------------------------------------------------------------------------

def test_storage_upload_fileobj_calls_boto3_with_aes256_and_chunking():
    mock_s3 = MagicMock()
    mock_s3.list_buckets.return_value = {"Buckets": [{"Name": "test-scans-bucket"}]}
    with patch("app.core.storage.get_s3_client", return_value=mock_s3):
        fake_data = io.BytesIO(b"%PDF-1.4 test")
        s3_key = "institutions/inst-1/assessments/asmt-1/batches/job-1.pdf"

        result = upload_fileobj_to_s3(
            fileobj=fake_data,
            s3_key=s3_key,
            bucket_name="test-scans-bucket",
        )

        assert result == s3_key
        assert mock_s3.list_buckets.called
        assert mock_s3.upload_fileobj.called
        call_kwargs = mock_s3.upload_fileobj.call_args[1]
        assert call_kwargs["Bucket"] == "test-scans-bucket"
        assert call_kwargs["Key"] == s3_key
        assert call_kwargs["ExtraArgs"]["ServerSideEncryption"] == "AES256"
        assert call_kwargs["ExtraArgs"]["ContentType"] == "application/pdf"
        assert call_kwargs["Config"].multipart_threshold == 5 * 1024 * 1024
        assert call_kwargs["Config"].multipart_chunksize == 5 * 1024 * 1024


def test_storage_s3_client_read_timeout_30():
    from app.core.storage import get_s3_client
    client = get_s3_client()
    assert client.meta.config.read_timeout == 30


# ---------------------------------------------------------------------------
# Integration Tests: POST /api/v1/assessments/{id}/upload-scans
# ---------------------------------------------------------------------------

def test_upload_scans_valid_by_teacher(client, teacher_token_headers, test_assessment, db_session, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=4, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 202
    data = response.json()
    assert "job_id" in data
    assert uuid.UUID(data["job_id"])
    assert data["status"] == "ACCEPTED"
    assert data["assessment_id"] == str(test_assessment.id)
    assert data["total_pages"] == 4
    expected_prefix = (
        f"institutions/{test_assessment.course.institution_id}/"
        f"assessments/{test_assessment.id}/batches/"
    )
    assert data["s3_key"].startswith(expected_prefix)
    assert data["s3_key"].endswith(f"{data['job_id']}.pdf")

    # Verify S3 upload invocation
    mock_s3_upload.assert_called_once()
    assert mock_s3_upload.call_args[1]["s3_key"] == data["s3_key"]
    assert mock_s3_upload.call_args[1]["bucket_name"] == settings.S3_BUCKET

    # Verify DB status transition to INGESTING
    db_session.refresh(test_assessment)
    assert test_assessment.status == AssessmentStatus.INGESTING.value


def test_upload_scans_valid_by_admin(client, admin_token_headers, test_assessment, db_session, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=2, img_w=2550, img_h=3300)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("admin_batch.pdf", pdf_bytes, "application/pdf")},
        headers=admin_token_headers,
    )

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "ACCEPTED"
    assert data["total_pages"] == 2
    mock_s3_upload.assert_called_once()

    db_session.refresh(test_assessment)
    assert test_assessment.status == AssessmentStatus.INGESTING.value


def test_upload_scans_trailing_slash_accepted(client, teacher_token_headers, test_assessment, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans/",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "ACCEPTED"
    assert data["total_pages"] == 1


def test_upload_scans_encrypted_pdf_rejected(client, teacher_token_headers, test_assessment, db_session, mock_s3_upload):
    enc_pdf = make_encrypted_pdf_bytes("lockedpassword")

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("encrypted.pdf", enc_pdf, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Encrypted or password-protected PDFs are not supported"
    mock_s3_upload.assert_not_called()

    # Status must not change to INGESTING
    db_session.refresh(test_assessment)
    assert test_assessment.status == AssessmentStatus.DRAFT.value


def test_upload_scans_low_dpi_rejected(client, teacher_token_headers, test_assessment, db_session, mock_s3_upload):
    # 72 DPI scan
    low_dpi_pdf = make_pdf_bytes(pages=1, img_w=612, img_h=792)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("low_dpi.pdf", low_dpi_pdf, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Scan resolution on page 1 (72 DPI) is below minimum required 150 DPI"
    mock_s3_upload.assert_not_called()

    db_session.refresh(test_assessment)
    assert test_assessment.status == AssessmentStatus.DRAFT.value


def test_upload_scans_corrupt_file_rejected(client, teacher_token_headers, test_assessment, mock_s3_upload):
    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("corrupt.pdf", b"corrupted non-pdf garbage bytes", "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or corrupt PDF document"
    mock_s3_upload.assert_not_called()


def test_upload_scans_zero_byte_file_rejected(client, teacher_token_headers, test_assessment, mock_s3_upload):
    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("empty.pdf", b"", "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or corrupt PDF document"
    mock_s3_upload.assert_not_called()


def test_upload_scans_cross_tenant_forbidden(client, other_institution_token_headers, test_assessment, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=other_institution_token_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-tenant access forbidden"
    mock_s3_upload.assert_not_called()


def test_upload_scans_unassigned_teacher_forbidden(client, unassigned_teacher_headers, test_assessment, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=unassigned_teacher_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Only assigned course instructor or institution admin can upload scans"
    mock_s3_upload.assert_not_called()


def test_upload_scans_student_role_forbidden(client, student_token_headers, test_assessment, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=student_token_headers,
    )

    assert response.status_code == 403
    mock_s3_upload.assert_not_called()


def test_upload_scans_unauthenticated_rejected(client, test_assessment, mock_s3_upload):
    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 401
    mock_s3_upload.assert_not_called()


def test_upload_scans_non_existent_assessment_returns_404(client, teacher_token_headers, mock_s3_upload):
    random_id = uuid.uuid4()
    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{random_id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Assessment not found"
    mock_s3_upload.assert_not_called()


@pytest.mark.parametrize("disallowed_status", [
    AssessmentStatus.GRADING.value,
    AssessmentStatus.REVIEW_READY.value,
    AssessmentStatus.PUBLISHED.value,
])
def test_upload_scans_disallowed_status_rejected(client, teacher_token_headers, test_assessment, db_session, mock_s3_upload, disallowed_status):
    test_assessment.status = disallowed_status
    db_session.add(test_assessment)
    db_session.commit()

    pdf_bytes = make_pdf_bytes(pages=1, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 400
    assert "must be DRAFT or INGESTING" in response.json()["detail"]
    mock_s3_upload.assert_not_called()


def test_upload_scans_allowed_when_already_ingesting(client, teacher_token_headers, test_assessment, db_session, mock_s3_upload):
    test_assessment.status = AssessmentStatus.INGESTING.value
    db_session.add(test_assessment)
    db_session.commit()

    pdf_bytes = make_pdf_bytes(pages=2, img_w=1700, img_h=2200)

    response = client.post(
        f"/api/v1/assessments/{test_assessment.id}/upload-scans",
        files={"file": ("batch.pdf", pdf_bytes, "application/pdf")},
        headers=teacher_token_headers,
    )

    assert response.status_code == 202
    assert response.json()["status"] == "ACCEPTED"
    mock_s3_upload.assert_called_once()

