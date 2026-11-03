from datetime import datetime, timezone
from decimal import Decimal
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_student, get_db
from app.core.storage import generate_presigned_url
from app.models.assessment import Assessment, Question
from app.models.booklet import Booklet, TriageStatus
from app.models.enrollment import Enrollment
from app.models.evaluation import ApprovedMark, ReevaluationInquiry
from app.models.user import User
from app.schemas.inquiry import StudentInquirySummary
from app.schemas.student_marksheet import (
    StudentApprovedMarkRead,
    StudentAssessmentSummaryRead,
    StudentBookletDetailRead,
    StudentInfoRead,
    StudentMarksheetResponse,
    StudentQuestionMark,
)

router = APIRouter()


def _assemble_student_marksheet(
    booklet: Booklet,
    assessment: Assessment,
    student: User,
    db: Session,
) -> StudentMarksheetResponse:
    # 1. Generate short-lived (15 minutes / 900s) presigned S3 URL
    presigned_url = generate_presigned_url(
        s3_key=booklet.original_pdf_s3_key,
        expires_in=900,
    )

    # 2. Fetch questions ordered by question_number
    questions = (
        db.query(Question)
        .filter(Question.assessment_id == assessment.id)
        .order_by(Question.question_number.asc())
        .all()
    )

    # 3. Fetch approved marks with evaluator user
    approved_marks = (
        db.query(ApprovedMark)
        .options(selectinload(ApprovedMark.evaluator))
        .filter(ApprovedMark.booklet_id == booklet.id)
        .all()
    )
    approved_marks_by_q = {m.question_id: m for m in approved_marks}

    mark_ids = [m.id for m in approved_marks]
    inquiries_by_mark = {}
    if mark_ids:
        inquiries = (
            db.query(ReevaluationInquiry)
            .filter(ReevaluationInquiry.approved_mark_id.in_(mark_ids))
            .all()
        )
        inquiries_by_mark = {inq.approved_mark_id: inq for inq in inquiries}

    total_obtained = Decimal("0.0")
    question_marks: List[StudentQuestionMark] = []

    for q in questions:
        app_mark = approved_marks_by_q.get(q.id)
        student_mark_read: Optional[StudentApprovedMarkRead] = None
        student_inquiry_summary: Optional[StudentInquirySummary] = None
        if app_mark:
            eval_name = app_mark.evaluator.full_name if app_mark.evaluator else None
            student_mark_read = StudentApprovedMarkRead(
                id=app_mark.id,
                booklet_id=app_mark.booklet_id,
                question_id=app_mark.question_id,
                final_score=app_mark.final_score,
                teacher_feedback=app_mark.teacher_feedback,
                approved_at=app_mark.approved_at,
                evaluator_name=eval_name,
            )
            total_obtained += Decimal(str(app_mark.final_score))

            if app_mark.id in inquiries_by_mark:
                inq = inquiries_by_mark[app_mark.id]
                student_inquiry_summary = StudentInquirySummary(
                    id=inq.id,
                    status=inq.status,
                    student_note=inq.student_note,
                    teacher_response=inq.teacher_response,
                    created_at=inq.created_at,
                    resolved_at=inq.resolved_at,
                )

        question_marks.append(
            StudentQuestionMark(
                question_id=q.id,
                question_number=q.question_number,
                max_marks=Decimal(str(q.max_marks)),
                co_tag=q.co_tag,
                blooms_level=q.blooms_level,
                text_prompt=q.text_prompt,
                approved_mark=student_mark_read,
                inquiry=student_inquiry_summary,
            )
        )

    # Calculate percentage
    total_assessment_marks = Decimal(str(assessment.total_marks))
    percentage = Decimal("0.0")
    if total_assessment_marks > Decimal("0"):
        percentage = round((total_obtained / total_assessment_marks) * Decimal("100"), 1)

    booklet_read = StudentBookletDetailRead(
        id=booklet.id,
        assessment_id=booklet.assessment_id,
        page_count=booklet.page_count,
        presigned_pdf_url=presigned_url,
        triage_status=booklet.triage_status,
        created_at=booklet.created_at,
    )

    assessment_summary = StudentAssessmentSummaryRead(
        id=assessment.id,
        course_id=assessment.course_id,
        title=assessment.title,
        total_marks=total_assessment_marks,
        status=assessment.status,
        published_at=assessment.published_at,
        total_obtained_marks=total_obtained,
        percentage=percentage,
    )

    student_info = StudentInfoRead(
        id=student.id,
        full_name=student.full_name,
        roll_number=student.roll_number,
        email=student.email,
    )

    return StudentMarksheetResponse(
        booklet=booklet_read,
        assessment=assessment_summary,
        student=student_info,
        questions=question_marks,
    )


@router.get(
    "/assessments/{assessment_id}/marksheet",
    response_model=StudentMarksheetResponse,
    status_code=status.HTTP_200_OK,
)
def get_student_assessment_marksheet(
    assessment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_student: User = Depends(get_current_student),
):
    """
    Returns the student's evaluated marksheet for a given assessment:
    - Enforces scoped student JWT authorization.
    - Strictly restricts results to current student's enrolled booklet.
    - Emits short-lived (15-min) presigned PDF URL.
    - Completely scrubs provisional AI tags, confidence metrics, and suggestions.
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

    # 2. Multi-tenant boundary check
    if assessment.course.institution_id != current_student.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 3. Enrollment guard: student must be enrolled in the course for this assessment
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

    # 4. Locate booklet for this student in this assessment
    booklet = (
        db.query(Booklet)
        .filter(
            Booklet.assessment_id == assessment.id,
            Booklet.student_id == current_student.id,
        )
        .first()
    )
    if not booklet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No marksheet found for this assessment",
        )

    # 4. Enforce evaluation completion guard
    if booklet.triage_status != TriageStatus.EVALUATED.value:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment results are not yet available",
        )

    return _assemble_student_marksheet(
        booklet=booklet,
        assessment=assessment,
        student=current_student,
        db=db,
    )


@router.get(
    "/booklets/{booklet_id}/marksheet",
    response_model=StudentMarksheetResponse,
    status_code=status.HTTP_200_OK,
)
def get_student_booklet_marksheet(
    booklet_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_student: User = Depends(get_current_student),
):
    """
    Returns marksheet by booklet ID with strict peer data isolation:
    - Verifies booklet belongs exclusively to current student.
    - If another student's booklet is requested, returns HTTP 403 Forbidden.
    - Completely scrubs provisional AI tags and exposes short-lived pre-signed PDF URL.
    """
    booklet = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.assessment).selectinload(Assessment.course),
        )
        .filter(Booklet.id == booklet_id)
        .first()
    )
    if not booklet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booklet not found",
        )

    # Strict peer data isolation check
    if booklet.student_id != current_student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: you can only access your own marksheet",
        )

    # Multi-tenant boundary check
    if booklet.assessment.course.institution_id != current_student.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # Enrollment guard: student must be enrolled in the course for this assessment
    enrollment = (
        db.query(Enrollment)
        .filter(
            Enrollment.course_id == booklet.assessment.course_id,
            Enrollment.student_id == current_student.id,
        )
        .first()
    )
    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student is not enrolled in this course",
        )

    if booklet.triage_status != TriageStatus.EVALUATED.value:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment results are not yet available",
        )

    return _assemble_student_marksheet(
        booklet=booklet,
        assessment=booklet.assessment,
        student=current_student,
        db=db,
    )
