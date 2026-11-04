import io
import logging
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db, require_role
from app.core.config import settings
from app.core.storage import upload_fileobj_to_s3
from app.models.assessment import Assessment, AssessmentStatus
from app.models.booklet import Booklet, TriageStatus
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from app.schemas.intake import MobileScanResponse
from app.services.intake_service import (
    assemble_images_to_pdf,
    parse_and_validate_corners,
    rectify_image_perspective,
    validate_and_decode_image,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/mobile-scan",
    response_model=MobileScanResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/mobile-scan/",
    response_model=MobileScanResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def mobile_scan(
    assessment_id: str = Form(...),
    student_id: Optional[str] = Form(None),
    roll_number: Optional[str] = Form(None),
    corners: Optional[str] = Form(None),
    files: list[UploadFile] = File(default=[]),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Mobile Camera Scanning intake endpoint.
    Accepts multi-page images, performs perspective rectification and deskewing,
    assembles pages into an encrypted S3 PDF booklet, matches course enrollment,
    and creates a Booklet record.
    """
    # 1. Parse and validate assessment ID
    try:
        asmt_id = uuid.UUID(str(assessment_id).strip())
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 2. Fetch assessment with associated course
    assessment = (
        db.query(Assessment)
        .options(selectinload(Assessment.course))
        .filter(Assessment.id == asmt_id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 3. Institutional multi-tenant scoping check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 4. RBAC & instructor ownership / admin privilege check
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and assessment.course.instructor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can upload scans",
        )

    # 5. Assessment status check: must be DRAFT or INGESTING
    if assessment.status not in (AssessmentStatus.DRAFT.value, AssessmentStatus.INGESTING.value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot upload scans for assessment in '{assessment.status}' status",
        )

    # 6. Gather and validate uploaded files
    all_files = list(files)
    if file is not None:
        all_files.append(file)

    try:
        uploaded_files = [f for f in all_files if f.filename and f.filename.strip()]
        if not uploaded_files:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one image file is required",
            )

        # 7. Validate and parse corners JSON if provided
        corners_list = parse_and_validate_corners(corners, len(uploaded_files))

        # 8. Decode, validate, and rectify each image
        rectified_images = []
        for idx, upload in enumerate(uploaded_files):
            content = upload.file.read()
            if not content or len(content) == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File is not a valid or readable image",
                )
            img_array = validate_and_decode_image(content)
            img_corners = corners_list[idx] if corners_list else None
            rectified = rectify_image_perspective(img_array, corners=img_corners)
            rectified_images.append(rectified)

        # 9. Assemble rectified images into multi-page PDF booklet
        pdf_bytes = assemble_images_to_pdf(rectified_images)

        # 10. Student auto-linking against active course enrollment
        matched_student_id = None
        detected_roll_number = None

        parsed_student_id = None
        if student_id and student_id.strip():
            try:
                parsed_student_id = uuid.UUID(student_id.strip())
            except (ValueError, AttributeError):
                parsed_student_id = None

        clean_roll_number = roll_number.strip() if roll_number and roll_number.strip() else None

        # Check match via student_id
        if parsed_student_id is not None:
            enrollment = (
                db.query(Enrollment)
                .filter(
                    Enrollment.course_id == assessment.course_id,
                    Enrollment.student_id == parsed_student_id,
                )
                .first()
            )
            if enrollment:
                student_user = (
                    db.query(User)
                    .filter(
                        User.id == parsed_student_id,
                        User.institution_id == assessment.course.institution_id,
                        User.is_active.is_(True),
                    )
                    .first()
                )
                if student_user:
                    matched_student_id = student_user.id
                    detected_roll_number = student_user.roll_number or clean_roll_number

        # Check match via roll_number if not already matched
        if matched_student_id is None and clean_roll_number:
            student_user = (
                db.query(User)
                .join(Enrollment, Enrollment.student_id == User.id)
                .filter(
                    Enrollment.course_id == assessment.course_id,
                    User.institution_id == assessment.course.institution_id,
                    User.roll_number == clean_roll_number,
                    User.is_active.is_(True),
                )
                .first()
            )
            if student_user:
                matched_student_id = student_user.id
                detected_roll_number = clean_roll_number

        if matched_student_id is not None:
            triage_status = TriageStatus.READY.value
        else:
            triage_status = TriageStatus.FLAGGED_UNREADABLE.value
            detected_roll_number = clean_roll_number

        if detected_roll_number is not None:
            detected_roll_number = detected_roll_number[:50]

        # 11. Stream chunked upload to encrypted S3 storage under tenant-isolated path
        booklet_id = uuid.uuid4()
        s3_key = (
            f"institutions/{assessment.course.institution_id}/"
            f"assessments/{assessment.id}/booklets/{booklet_id}.pdf"
        )

        upload_fileobj_to_s3(
            fileobj=io.BytesIO(pdf_bytes),
            s3_key=s3_key,
            bucket_name=settings.S3_BUCKET,
            content_type="application/pdf",
        )

        # 12. Create Booklet record and transition assessment status atomically
        booklet = Booklet(
            id=booklet_id,
            assessment_id=assessment.id,
            student_id=matched_student_id,
            roll_number_detected=detected_roll_number,
            original_pdf_s3_key=s3_key,
            page_count=len(rectified_images),
            triage_status=triage_status,
        )
        db.add(booklet)

        if assessment.status == AssessmentStatus.DRAFT.value:
            assessment.status = AssessmentStatus.INGESTING.value
            db.add(assessment)

        db.commit()
        db.refresh(booklet)

        return MobileScanResponse(
            booklet_id=booklet.id,
            assessment_id=assessment.id,
            page_count=booklet.page_count,
            s3_key=booklet.original_pdf_s3_key,
            triage_status=booklet.triage_status,
            student_id=booklet.student_id,
            roll_number_detected=booklet.roll_number_detected,
            status="COMPLETED",
        )
    finally:
        for f in all_files:
            try:
                f.file.close()
            except Exception:
                pass
