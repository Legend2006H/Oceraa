from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    get_current_active_user,
    get_current_student,
    get_db,
    require_role,
)
from app.models.assessment import Assessment, Question
from app.models.booklet import Booklet
from app.models.enrollment import Enrollment
from app.models.evaluation import (
    ApprovedMark,
    InquiryStatus,
    MarkRevisionAudit,
    ReevaluationInquiry,
)
from app.models.user import User, UserRole
from app.schemas.inquiry import (
    InquiryAcceptRequest,
    InquiryCreate,
    InquiryDismissRequest,
    InquiryRead,
)

router = APIRouter()


def _serialize_inquiry(inquiry: ReevaluationInquiry) -> InquiryRead:
    mark = inquiry.approved_mark
    booklet = mark.booklet if mark else None
    student = inquiry.student
    question = mark.question if mark else None
    assessment = booklet.assessment if booklet else None

    return InquiryRead(
        id=inquiry.id,
        approved_mark_id=inquiry.approved_mark_id,
        student_id=inquiry.student_id,
        student_note=inquiry.student_note,
        status=inquiry.status,
        teacher_response=inquiry.teacher_response,
        resolved_at=inquiry.resolved_at,
        created_at=inquiry.created_at,
        student_name=student.full_name if student else None,
        student_roll_number=student.roll_number if student else None,
        student_email=student.email if student else None,
        question_id=question.id if question else None,
        question_number=question.question_number if question else None,
        max_marks=question.max_marks if question else None,
        current_score=mark.final_score if mark else None,
        teacher_feedback=mark.teacher_feedback if mark else None,
        assessment_id=assessment.id if assessment else None,
        assessment_title=assessment.title if assessment else None,
    )


# ----------------------------------------------------------------------
# Student Endpoints
# ----------------------------------------------------------------------

@router.post(
    "/student/inquiries",
    response_model=InquiryRead,
    status_code=status.HTTP_201_CREATED,
)
def submit_student_inquiry(
    inquiry_in: InquiryCreate,
    db: Session = Depends(get_db),
    current_student: User = Depends(get_current_student),
):
    """
    Submits a clarification inquiry for an approved question mark:
    - Strictly bounded to enrolled student and their own mark.
    - Strictly bounded to 5 calendar days post-publication.
    - Anti-spam guard: at most 2 question inquiries per student per assessment.
    - One inquiry per question mark.
    """
    # 1. Fetch approved mark
    approved_mark = (
        db.query(ApprovedMark)
        .options(
            selectinload(ApprovedMark.booklet).selectinload(Booklet.assessment).selectinload(Assessment.course),
            selectinload(ApprovedMark.booklet).selectinload(Booklet.approved_marks),
            selectinload(ApprovedMark.question),
        )
        .filter(ApprovedMark.id == inquiry_in.approved_mark_id)
        .first()
    )
    if not approved_mark:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approved mark not found",
        )

    booklet = approved_mark.booklet
    if not booklet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booklet not found",
        )

    if booklet.triage_status != "EVALUATED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment results are not yet available",
        )

    # 2. Strict student ownership & peer data isolation check
    if booklet.student_id != current_student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: you can only submit inquiries for your own marks",
        )

    assessment = booklet.assessment
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 3. Multi-tenant boundary check
    if assessment.course.institution_id != current_student.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 4. Enrollment guard
    enrollment = (
        db.query(Enrollment)
        .filter(
            Enrollment.course_id == assessment.course_id,
            Enrollment.student_id == current_student.id,
        )
        .first()
    )
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student is not enrolled in this course",
        )

    # 5. Check if an inquiry already exists for this approved mark
    existing_for_mark = (
        db.query(ReevaluationInquiry)
        .filter(ReevaluationInquiry.approved_mark_id == approved_mark.id)
        .first()
    )
    if existing_for_mark:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An inquiry has already been submitted for this question",
        )

    # 6. Anti-spam constraint: max 2 distinct questions per assessment
    existing_inquiries = (
        db.query(ReevaluationInquiry)
        .join(ApprovedMark, ReevaluationInquiry.approved_mark_id == ApprovedMark.id)
        .join(Booklet, ApprovedMark.booklet_id == Booklet.id)
        .filter(
            Booklet.assessment_id == assessment.id,
            ReevaluationInquiry.student_id == current_student.id,
        )
        .all()
    )
    if len(existing_inquiries) >= 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum inquiry limit reached: students can submit inquiries for at most 2 questions per assessment",
        )

    # 7. 5-calendar-day window validation
    now = datetime.now(timezone.utc)
    approved_marks_list = booklet.approved_marks or []
    publication_date = assessment.published_at or max(
        (m.approved_at for m in approved_marks_list if m.approved_at),
        default=assessment.created_at,
    )
    if publication_date.tzinfo is None:
        publication_date = publication_date.replace(tzinfo=timezone.utc)

    if (now - publication_date).total_seconds() > 5 * 86400:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Clarification inquiry period has expired (limited to 5 calendar days from publication)",
        )

    # 8. Create and persist inquiry
    inquiry = ReevaluationInquiry(
        id=uuid.uuid4(),
        approved_mark_id=approved_mark.id,
        student_id=current_student.id,
        student_note=inquiry_in.student_note.strip(),
        status=InquiryStatus.OPEN.value,
        created_at=now,
    )
    db.add(inquiry)
    db.commit()
    db.refresh(inquiry)

    # Load relationships for serialization
    inquiry.approved_mark = approved_mark
    inquiry.student = current_student

    return _serialize_inquiry(inquiry)


@router.get(
    "/student/inquiries",
    response_model=List[InquiryRead],
    status_code=status.HTTP_200_OK,
)
def list_student_inquiries(
    db: Session = Depends(get_db),
    current_student: User = Depends(get_current_student),
):
    """
    Lists all clarification inquiries submitted by the current student.
    """
    inquiries = (
        db.query(ReevaluationInquiry)
        .options(
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.question),
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.booklet).selectinload(Booklet.assessment),
            selectinload(ReevaluationInquiry.student),
        )
        .filter(ReevaluationInquiry.student_id == current_student.id)
        .order_by(ReevaluationInquiry.created_at.desc())
        .all()
    )
    return [_serialize_inquiry(inq) for inq in inquiries]


# ----------------------------------------------------------------------
# Teacher Resolution Inbox (T-8) Endpoints
# ----------------------------------------------------------------------

@router.get(
    "/assessments/{assessment_id}/inquiries",
    response_model=List[InquiryRead],
    status_code=status.HTTP_200_OK,
)
def get_assessment_inquiries(
    assessment_id: uuid.UUID,
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Fetches clarification inquiries for a given assessment (Teacher Inbox T-8):
    - Validates tenant boundary and teacher assignment/admin authorization.
    - Optionally filters by inquiry status (OPEN, RESOLVED, DISMISSED).
    """
    assessment = (
        db.query(Assessment)
        .options(selectinload(Assessment.course))
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # RBAC check: teacher must be assigned instructor or course instructor or admin
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if user_role == UserRole.TEACHER.value:
        if (
            assessment.teacher_id != current_user.id
            and assessment.course.instructor_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    query = (
        db.query(ReevaluationInquiry)
        .join(ApprovedMark, ReevaluationInquiry.approved_mark_id == ApprovedMark.id)
        .join(Booklet, ApprovedMark.booklet_id == Booklet.id)
        .options(
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.question),
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.booklet).selectinload(Booklet.assessment),
            selectinload(ReevaluationInquiry.student),
        )
        .filter(Booklet.assessment_id == assessment_id)
    )

    if status_filter and status_filter.upper() != "ALL":
        query = query.filter(ReevaluationInquiry.status == status_filter.upper())

    inquiries = query.order_by(ReevaluationInquiry.created_at.desc()).all()
    return [_serialize_inquiry(inq) for inq in inquiries]


@router.post(
    "/assessments/{assessment_id}/inquiries/{inquiry_id}/accept",
    response_model=InquiryRead,
    status_code=status.HTTP_200_OK,
)
def accept_inquiry(
    assessment_id: uuid.UUID,
    inquiry_id: uuid.UUID,
    payload: InquiryAcceptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Accepts student inquiry and updates mark:
    - Validates tenant boundary and permissions.
    - Clamps new_score between 0 and Question.max_marks.
    - Appends immutable MarkRevisionAudit record.
    - Updates ApprovedMark.final_score.
    - Transitions inquiry status to RESOLVED with teacher explanation note.
    """
    # 1. Fetch assessment
    assessment = (
        db.query(Assessment)
        .options(selectinload(Assessment.course))
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if user_role == UserRole.TEACHER.value:
        if (
            assessment.teacher_id != current_user.id
            and assessment.course.instructor_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    # 2. Fetch inquiry with associated approved mark and question
    inquiry = (
        db.query(ReevaluationInquiry)
        .options(
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.question),
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.booklet).selectinload(Booklet.assessment),
            selectinload(ReevaluationInquiry.student),
        )
        .filter(ReevaluationInquiry.id == inquiry_id)
        .first()
    )
    if not inquiry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inquiry not found",
        )

    approved_mark = inquiry.approved_mark
    if not approved_mark or not approved_mark.booklet or approved_mark.booklet.assessment_id != assessment_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inquiry not found for this assessment",
        )

    # 3. Check status is OPEN
    if inquiry.status != InquiryStatus.OPEN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Inquiry is already {inquiry.status}",
        )

    # 4. Score range validation
    question = approved_mark.question
    new_score = round(Decimal(str(payload.new_score)), 2)
    max_marks = Decimal(str(question.max_marks))

    if new_score < Decimal("0") or new_score > max_marks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"New score must be between 0 and question maximum marks ({question.max_marks})",
        )

    # 5. Update ApprovedMark and append MarkRevisionAudit
    previous_score = approved_mark.final_score
    now = datetime.now(timezone.utc)

    approved_mark.final_score = new_score

    audit = MarkRevisionAudit(
        id=uuid.uuid4(),
        approved_mark_id=approved_mark.id,
        modifier_id=current_user.id,
        previous_score=previous_score,
        new_score=new_score,
        change_reason=f"Re-evaluation inquiry accepted: {payload.teacher_response or inquiry.student_note}"[:255],
        timestamp=now,
    )
    db.add(audit)

    # 6. Update Inquiry
    inquiry.status = InquiryStatus.RESOLVED.value
    inquiry.teacher_response = payload.teacher_response or "Re-evaluation inquiry accepted and mark adjusted."
    inquiry.resolved_at = now

    db.commit()
    db.refresh(inquiry)
    db.refresh(approved_mark)

    return _serialize_inquiry(inquiry)


@router.post(
    "/assessments/{assessment_id}/inquiries/{inquiry_id}/dismiss",
    response_model=InquiryRead,
    status_code=status.HTTP_200_OK,
)
def dismiss_inquiry(
    assessment_id: uuid.UUID,
    inquiry_id: uuid.UUID,
    payload: InquiryDismissRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Dismisses student inquiry with required explanation note:
    - Leaves ApprovedMark.final_score unchanged.
    - Transitions inquiry status to DISMISSED with explanation.
    """
    # 1. Fetch assessment
    assessment = (
        db.query(Assessment)
        .options(selectinload(Assessment.course))
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if user_role == UserRole.TEACHER.value:
        if (
            assessment.teacher_id != current_user.id
            and assessment.course.instructor_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    # 2. Fetch inquiry
    inquiry = (
        db.query(ReevaluationInquiry)
        .options(
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.question),
            selectinload(ReevaluationInquiry.approved_mark).selectinload(ApprovedMark.booklet).selectinload(Booklet.assessment),
            selectinload(ReevaluationInquiry.student),
        )
        .filter(ReevaluationInquiry.id == inquiry_id)
        .first()
    )
    if not inquiry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inquiry not found",
        )

    approved_mark = inquiry.approved_mark
    if not approved_mark or not approved_mark.booklet or approved_mark.booklet.assessment_id != assessment_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inquiry not found for this assessment",
        )

    # 3. Check status is OPEN
    if inquiry.status != InquiryStatus.OPEN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Inquiry is already {inquiry.status}",
        )

    now = datetime.now(timezone.utc)
    inquiry.status = InquiryStatus.DISMISSED.value
    inquiry.teacher_response = payload.teacher_response.strip()
    inquiry.resolved_at = now

    db.commit()
    db.refresh(inquiry)

    return _serialize_inquiry(inquiry)
