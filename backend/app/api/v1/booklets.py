from datetime import datetime, timezone
from decimal import Decimal
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db, require_role
from app.core.storage import generate_presigned_url
from app.models.assessment import Assessment, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.evaluation import (
    ApprovedMark,
    ExtractedSegment,
    MarkRevisionAudit,
    ProvisionalJudgment,
)
from app.models.user import User, UserRole
from app.schemas.booklet import (
    ApprovedMarkRead,
    AssessmentSummaryRead,
    BookletApprovalRequest,
    BookletDetailRead,
    BookletEvaluationResponse,
    BookletRead,
    BookletRealignRequest,
    MarkOverrideRequest,
    MarkRevisionAuditRead,
)

router = APIRouter()


@router.get("", response_model=List[BookletRead])
@router.get("/", response_model=List[BookletRead], include_in_schema=False)
def list_booklets(
    assessment_id: Optional[uuid.UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    List booklets, optionally filtered by assessment_id, respecting multi-tenant boundaries.
    """
    query = (
        db.query(Booklet)
        .join(Assessment, Booklet.assessment_id == Assessment.id)
        .join(Course, Assessment.course_id == Course.id)
        .options(
            selectinload(Booklet.student),
            selectinload(Booklet.assessment),
        )
        .filter(Course.institution_id == current_user.institution_id)
    )
    if assessment_id:
        query = query.filter(Booklet.assessment_id == assessment_id)
    
    booklets = query.order_by(Booklet.created_at.asc()).all()
    results = []
    for b in booklets:
        results.append(
            BookletRead(
                id=b.id,
                assessment_id=b.assessment_id,
                student_id=b.student_id,
                roll_number_detected=b.roll_number_detected,
                original_pdf_s3_key=b.original_pdf_s3_key,
                page_count=b.page_count,
                triage_status=b.triage_status,
                created_at=b.created_at,
                student_name=b.student.full_name if b.student else None,
            )
        )
    return results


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

    # Fetch approved marks for this booklet
    approved_marks = (
        db.query(ApprovedMark)
        .options(
            selectinload(ApprovedMark.revision_audits).selectinload(MarkRevisionAudit.modifier),
            selectinload(ApprovedMark.evaluator),
        )
        .filter(ApprovedMark.booklet_id == booklet.id)
        .all()
    )
    for m in approved_marks:
        if m.evaluator:
            m.evaluator_name = m.evaluator.full_name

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
        approved_marks=approved_marks,
    )


@router.post("/{id}/marks", response_model=ApprovedMarkRead)
def override_booklet_mark(
    id: uuid.UUID,
    override_in: MarkOverrideRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Overrides or sets the score for a specific question on a booklet:
    - Recalculates score deterministically.
    - Creates or updates approved_marks entry.
    - Strictly appends an immutable revision audit log row in mark_revision_audits.
    - Enforces course instructor / admin RBAC and institutional multi-tenancy.
    """
    booklet = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.assessment).selectinload(Assessment.course),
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
            detail="Only assigned course instructor or institution admin can override marks",
        )

    # Question validation
    question = (
        db.query(Question)
        .options(selectinload(Question.rubric_criteria))
        .filter(Question.id == override_in.question_id, Question.assessment_id == assessment.id)
        .first()
    )
    if not question:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found for this assessment",
        )

    score = Decimal(str(override_in.score))

    # Reject negative scores
    if score < Decimal("0"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Score cannot be negative",
        )

    # Reject score exceeding max marks
    if score > Decimal(str(question.max_marks)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Score {score} exceeds question maximum marks ({question.max_marks})",
        )

    # Find or create ApprovedMark
    approved_mark = (
        db.query(ApprovedMark)
        .filter(ApprovedMark.booklet_id == booklet.id, ApprovedMark.question_id == question.id)
        .first()
    )

    now = datetime.now(timezone.utc)
    change_reason = override_in.change_reason or "Manual teacher override"

    if approved_mark:
        previous_score = approved_mark.final_score
        approved_mark.final_score = score
        approved_mark.evaluator_id = current_user.id
        approved_mark.approved_at = now
        if override_in.teacher_feedback is not None:
            approved_mark.teacher_feedback = override_in.teacher_feedback
        db.add(approved_mark)
        db.flush()
    else:
        previous_score = None
        approved_mark = ApprovedMark(
            booklet_id=booklet.id,
            question_id=question.id,
            evaluator_id=current_user.id,
            final_score=score,
            teacher_feedback=override_in.teacher_feedback,
            approved_at=now,
        )
        db.add(approved_mark)
        db.flush()

    # Append strictly immutable revision audit
    audit = MarkRevisionAudit(
        approved_mark_id=approved_mark.id,
        modifier_id=current_user.id,
        previous_score=previous_score,
        new_score=score,
        change_reason=change_reason,
        timestamp=now,
    )
    db.add(audit)
    db.commit()
    db.refresh(approved_mark)

    # Re-query with loaded relations for response
    result = (
        db.query(ApprovedMark)
        .options(
            selectinload(ApprovedMark.revision_audits).selectinload(MarkRevisionAudit.modifier),
            selectinload(ApprovedMark.evaluator),
        )
        .filter(ApprovedMark.id == approved_mark.id)
        .first()
    )
    if result.evaluator:
        result.evaluator_name = result.evaluator.full_name
    return result


@router.post("/{id}/approve", response_model=List[ApprovedMarkRead])
def approve_booklet(
    id: uuid.UUID,
    approval_in: Optional[BookletApprovalRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Approves all questions in a booklet (e.g. single-key Spacebar confirmation):
    - Converts all provisional scores to approved marks where not yet overridden.
    - Emits immutable revision audit records.
    - If required review / unassigned diagram remains unresolved and force=False, prompts teacher before sign-off.
    - Enforces course instructor / admin RBAC and institutional multi-tenancy.
    """
    booklet = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.assessment).selectinload(Assessment.course),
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
            detail="Only assigned course instructor or institution admin can approve booklets",
        )

    force = approval_in.force if approval_in else False
    change_reason = (
        approval_in.change_reason
        if approval_in and approval_in.change_reason
        else "Single-key teacher booklet confirmation"
    )

    # Fetch existing approved marks
    existing_marks = {
        m.question_id: m
        for m in db.query(ApprovedMark)
        .filter(ApprovedMark.booklet_id == booklet.id)
        .all()
    }

    # Check for unassigned diagram or manual review required on questions that haven't been manually overridden
    if not force:
        unresolved_segments = (
            db.query(ExtractedSegment)
            .options(selectinload(ExtractedSegment.provisional_judgments))
            .filter(
                ExtractedSegment.booklet_id == booklet.id,
            )
            .all()
        )
        for seg in unresolved_segments:
            if seg.question_id not in existing_marks:
                has_manual_review = any(
                    pj.requires_manual_review for pj in (seg.provisional_judgments or [])
                )
                if seg.diagram_detected or has_manual_review:
                    reason = "Unresolved diagram" if seg.diagram_detected else "Manual review required"
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Spatial verification required: {reason} detected for Question {seg.question_id}. Please review before sign-off.",
                    )

    # Fetch all questions for this assessment
    questions = (
        db.query(Question)
        .filter(Question.assessment_id == assessment.id)
        .order_by(Question.question_number.asc())
        .all()
    )

    # Fetch all provisional judgments for this booklet
    segments = (
        db.query(ExtractedSegment)
        .options(selectinload(ExtractedSegment.provisional_judgments))
        .filter(ExtractedSegment.booklet_id == booklet.id)
        .all()
    )

    now = datetime.now(timezone.utc)

    for q in questions:
        if q.id in existing_marks:
            continue

        # Calculate provisional score by summing provisional judgments for this question
        provisional_score = Decimal("0.0")
        q_segments = [s for s in segments if s.question_id == q.id]
        seen_criteria = set()
        for seg in q_segments:
            for pj in seg.provisional_judgments:
                if pj.criterion_id and pj.criterion_id in seen_criteria:
                    continue
                if pj.suggested_marks is not None:
                    provisional_score += Decimal(str(pj.suggested_marks))
                    if pj.criterion_id:
                        seen_criteria.add(pj.criterion_id)

        # Clamp between 0 and max_marks
        if provisional_score > Decimal(str(q.max_marks)):
            provisional_score = Decimal(str(q.max_marks))
        if provisional_score < Decimal("0"):
            provisional_score = Decimal("0")

        app_mark = ApprovedMark(
            booklet_id=booklet.id,
            question_id=q.id,
            evaluator_id=current_user.id,
            final_score=provisional_score,
            approved_at=now,
        )
        db.add(app_mark)
        db.flush()

        audit = MarkRevisionAudit(
            approved_mark_id=app_mark.id,
            modifier_id=current_user.id,
            previous_score=None,
            new_score=provisional_score,
            change_reason=change_reason,
            timestamp=now,
        )
        db.add(audit)

    booklet.triage_status = TriageStatus.EVALUATED.value
    db.add(booklet)
    db.commit()

    # Query all approved marks for booklet
    all_approved = (
        db.query(ApprovedMark)
        .options(
            selectinload(ApprovedMark.revision_audits).selectinload(MarkRevisionAudit.modifier),
            selectinload(ApprovedMark.evaluator),
        )
        .filter(ApprovedMark.booklet_id == booklet.id)
        .all()
    )
    for m in all_approved:
        if m.evaluator:
            m.evaluator_name = m.evaluator.full_name
    return all_approved


@router.get("/{id}/audits", response_model=List[MarkRevisionAuditRead])
def get_booklet_audits(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Returns full append-only audit history of mark revisions for a booklet.
    Enforces course instructor / admin RBAC and institutional multi-tenancy.
    """
    booklet = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.assessment).selectinload(Assessment.course),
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
            detail="Only assigned course instructor or institution admin can view audit logs",
        )

    audits = (
        db.query(MarkRevisionAudit)
        .join(ApprovedMark, MarkRevisionAudit.approved_mark_id == ApprovedMark.id)
        .options(
            selectinload(MarkRevisionAudit.modifier),
            selectinload(MarkRevisionAudit.approved_mark),
        )
        .filter(ApprovedMark.booklet_id == booklet.id)
        .order_by(MarkRevisionAudit.timestamp.desc())
        .all()
    )
    for a in audits:
        if a.modifier:
            a.modifier_name = a.modifier.full_name
    return audits

