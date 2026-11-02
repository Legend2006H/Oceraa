import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db, require_role
from app.core.storage import generate_presigned_url
from app.models.assessment import Assessment, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.evaluation import ExtractedSegment, ProvisionalJudgment
from app.models.user import User, UserRole
from app.schemas.booklet import (
    AssessmentSummaryRead,
    BookletDetailRead,
    BookletEvaluationResponse,
    BookletRead,
    BookletRealignRequest,
)

router = APIRouter()


@router.patch("/{id}/realign", response_model=BookletRead)
def realign_booklet(
    id: uuid.UUID,
    realign_in: BookletRealignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Realigns a flagged or misaligned booklet by assigning a valid enrolled student,
    updating roll number, and transitioning triage_status to READY.
    """
    booklet = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.assessment).selectinload(Assessment.course),
            selectinload(Booklet.student),
        )
        .filter(Booklet.id == id)
        .first()
    )
    if not booklet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booklet not found",
        )

    course = booklet.assessment.course

    # Multi-tenant boundary check
    if course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # RBAC check: assigned instructor or institution admin
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and course.instructor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can realign booklets",
        )

    # Validate student exists and belongs to this institution
    student = (
        db.query(User)
        .filter(
            User.id == realign_in.student_id,
            User.institution_id == current_user.institution_id,
        )
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student is not enrolled in this course",
        )

    # Validate student is active
    if not student.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student is inactive",
        )

    # Validate student enrollment in this assessment's course
    enrollment = (
        db.query(Enrollment)
        .filter(
            Enrollment.course_id == course.id,
            Enrollment.student_id == realign_in.student_id,
        )
        .first()
    )
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student is not enrolled in this course",
        )

    # Validate booklet page count is exactly 4
    if booklet.page_count != 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot realign booklet with irregular page count (must be exactly 4 pages)",
        )

    # Update booklet
    booklet.student_id = student.id
    booklet.roll_number_detected = student.roll_number
    booklet.triage_status = TriageStatus.READY.value

    db.add(booklet)
    db.commit()
    db.refresh(booklet)

    return booklet


@router.get("/{id}/evaluation", response_model=BookletEvaluationResponse)
def get_booklet_evaluation(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Returns full evaluation details for a booklet:
    - Booklet metadata with short-lived (15-min / 900s) presigned S3 URL.
    - Assessment metadata.
    - Questions with rubric criteria.
    - Extracted segments with AI provisional judgments and bounding boxes.
    Enforces institutional tenant isolation and RBAC.
    """
    booklet = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.assessment).selectinload(Assessment.course),
            selectinload(Booklet.student),
        )
        .filter(Booklet.id == id)
        .first()
    )
    if not booklet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booklet not found",
        )

    assessment = booklet.assessment
    course = assessment.course

    # Multi-tenant boundary check
    if course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # RBAC check: assigned instructor or institution admin
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and course.instructor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can access evaluation workbench",
        )

    # Fetch questions and rubric criteria ordered
    questions = (
        db.query(Question)
        .options(selectinload(Question.rubric_criteria))
        .filter(Question.assessment_id == assessment.id)
        .order_by(Question.question_number.asc())
        .all()
    )

    # Fetch extracted segments with provisional judgments
    segments = (
        db.query(ExtractedSegment)
        .options(selectinload(ExtractedSegment.provisional_judgments))
        .filter(ExtractedSegment.booklet_id == booklet.id)
        .order_by(ExtractedSegment.page_number.asc())
        .all()
    )

    # Generate 15-minute presigned S3 URL (AD-7 / NFR-S3)
    presigned_url = generate_presigned_url(
        s3_key=booklet.original_pdf_s3_key,
        expires_in=900,
    )

    booklet_detail = BookletDetailRead(
        id=booklet.id,
        assessment_id=booklet.assessment_id,
        student_id=booklet.student_id,
        roll_number_detected=booklet.roll_number_detected,
        original_pdf_s3_key=booklet.original_pdf_s3_key,
        presigned_pdf_url=presigned_url,
        page_count=booklet.page_count,
        triage_status=booklet.triage_status,
        created_at=booklet.created_at,
        student_name=booklet.student_name,
    )

    assessment_summary = AssessmentSummaryRead(
        id=assessment.id,
        course_id=assessment.course_id,
        title=assessment.title,
        total_marks=assessment.total_marks,
        status=assessment.status,
    )

    return BookletEvaluationResponse(
        booklet=booklet_detail,
        assessment=assessment_summary,
        questions=questions,
        segments=segments,
    )

