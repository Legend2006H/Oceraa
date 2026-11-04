import io
import re
import uuid
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_active_user, get_db, require_role
from app.core.config import settings
from app.core.jobs import job_tracker
from app.core.storage import upload_fileobj_to_s3
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ApprovedMark, ExtractedSegment
from app.models.user import User, UserRole
from app.schemas.analytics import AssessmentAnalyticsResponse
from app.schemas.assessment import (
    AssessmentBatchFinalizeResponse,
    AssessmentCreate,
    AssessmentRead,
    AssessmentReportDeliveryResponse,
    BloomsLevel,
    CourseOutcomeTag,
)
from app.schemas.booklet import AssessmentTriageResponse
from app.schemas.intake import ScanUploadResponse
from app.services.analytics_service import compute_assessment_analytics
from app.services.intake_service import validate_pdf_preflight
from app.services.nba_export_service import generate_nba_export_bytes
from app.services.report_delivery_service import run_report_delivery_task
from app.services.segmentation_service import run_segmentation_task

router = APIRouter()


@router.get("", response_model=List[AssessmentRead])
@router.get("/", response_model=List[AssessmentRead], include_in_schema=False)
def list_assessments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    user_courses = (
        db.query(Course.id)
        .filter(Course.institution_id == current_user.institution_id)
        .all()
    )
    course_ids = [c[0] for c in user_courses]
    assessments = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.questions).selectinload(Question.rubric_criteria)
        )
        .filter(Assessment.course_id.in_(course_ids))
        .order_by(Assessment.created_at.desc())
        .all()
    )
    return assessments


@router.post("", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_assessment(
    assessment_in: AssessmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    # 1. Fetch course
    course = db.query(Course).filter(Course.id == assessment_in.course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    # 2. Multi-tenant boundary check
    if course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 3. RBAC & ownership check: must be assigned instructor or institution admin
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
            detail="Only assigned course instructor or institution admin can create assessments",
        )

    try:
        # 4. Create Assessment
        assessment = Assessment(
            course_id=assessment_in.course_id,
            teacher_id=current_user.id,
            title=assessment_in.title.strip(),
            total_marks=assessment_in.total_marks,
            status=AssessmentStatus.DRAFT.value,
        )
        db.add(assessment)
        db.flush()

        # 5. Create Questions and Rubric Criteria
        for q_in in assessment_in.questions:
            blooms_val = (
                q_in.blooms_level.value
                if isinstance(q_in.blooms_level, BloomsLevel)
                else str(q_in.blooms_level)
            )
            co_val = (
                q_in.co_tag.value
                if isinstance(q_in.co_tag, CourseOutcomeTag)
                else str(q_in.co_tag)
            )
            question = Question(
                assessment_id=assessment.id,
                question_number=q_in.question_number,
                max_marks=q_in.max_marks,
                co_tag=co_val,
                blooms_level=blooms_val,
                text_prompt=(
                    (q_in.text_prompt.strip() or None)
                    if q_in.text_prompt
                    else None
                ),
            )
            db.add(question)
            db.flush()

            for c_in in q_in.rubric_criteria:
                criterion = RubricCriteria(
                    question_id=question.id,
                    criterion_order=c_in.criterion_order,
                    description=c_in.description.strip(),
                    marks=c_in.marks,
                    accepted_alternatives=(
                        (c_in.accepted_alternatives.strip() or None)
                        if c_in.accepted_alternatives
                        else None
                    ),
                )
                db.add(criterion)

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Database integrity conflict while creating assessment",
        )

    # Re-fetch with eager loaded relationships
    persisted_assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course),
            selectinload(Assessment.questions).selectinload(Question.rubric_criteria),
        )
        .filter(Assessment.id == assessment.id)
        .first()
    )
    return persisted_assessment


@router.get("/{id}", response_model=AssessmentRead, status_code=status.HTTP_200_OK)
@router.get("/{id}/", response_model=AssessmentRead, status_code=status.HTTP_200_OK, include_in_schema=False)
def get_assessment(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course),
            selectinload(Assessment.questions).selectinload(Question.rubric_criteria),
        )
        .filter(Assessment.id == id)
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

    # Ownership check: course instructor or institution admin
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
            detail="Only assigned course instructor or institution admin can access assessment",
        )

    return assessment


@router.post(
    "/{id}/scans",
    response_model=ScanUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@router.post(
    "/{id}/scans/",
    response_model=ScanUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    include_in_schema=False,
)
@router.post(
    "/{id}/upload-scans",
    response_model=ScanUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@router.post(
    "/{id}/upload-scans/",
    response_model=ScanUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    include_in_schema=False,
)
def upload_scans(
    id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    # 1. Fetch assessment
    assessment = (
        db.query(Assessment)
        .options(selectinload(Assessment.course))
        .filter(Assessment.id == id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 2. Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 3. RBAC & ownership check: course instructor or institution admin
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

    # 4. Status check: Reject upload if assessment is not DRAFT or INGESTING
    if assessment.status not in (AssessmentStatus.DRAFT.value, AssessmentStatus.INGESTING.value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot upload scans for assessment in '{assessment.status}' status (must be DRAFT or INGESTING)",
        )

    # 5. Read file content and run pre-flight quality checks
    file_bytes = file.file.read()
    preflight = validate_pdf_preflight(file_bytes)

    # 6. Stream chunked upload to encrypted S3 storage under tenant-isolated prefix
    job_id = uuid.uuid4()
    s3_key = (
        f"institutions/{assessment.course.institution_id}/"
        f"assessments/{assessment.id}/batches/{job_id}.pdf"
    )

    upload_fileobj_to_s3(
        fileobj=io.BytesIO(file_bytes),
        s3_key=s3_key,
        bucket_name=settings.S3_BUCKET,
        content_type="application/pdf",
    )

    # 7. Update assessment status to INGESTING
    assessment.status = AssessmentStatus.INGESTING.value
    db.add(assessment)
    db.commit()
    db.refresh(assessment)

    # 8. Register job and dispatch background segmentation
    job_tracker.register_job(job_id, metadata={"assessment_id": str(assessment.id)})
    background_tasks.add_task(
        run_segmentation_task,
        job_id=job_id,
        assessment_id=assessment.id,
        file_bytes=file_bytes,
    )

    return ScanUploadResponse(
        job_id=job_id,
        status="ACCEPTED",
        assessment_id=assessment.id,
        total_pages=preflight.total_pages,
        s3_key=s3_key,
    )


@router.get("/{id}/triage", response_model=AssessmentTriageResponse)
def get_assessment_triage(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Returns triage summary and booklet items for an assessment.
    Enforces multi-tenancy and RBAC (assigned instructor or institution admin).
    """
    assessment = (
        db.query(Assessment)
        .options(selectinload(Assessment.course))
        .filter(Assessment.id == id)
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

    # RBAC check: course instructor or institution admin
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
            detail="Only assigned course instructor or institution admin can access assessments",
        )

    booklets = (
        db.query(Booklet)
        .options(selectinload(Booklet.student))
        .filter(Booklet.assessment_id == id)
        .order_by(Booklet.created_at.asc())
        .all()
    )

    total_booklets = len(booklets)
    flagged_count = sum(
        1 for b in booklets if b.triage_status == TriageStatus.FLAGGED_UNREADABLE.value
    )
    ready_count = sum(
        1 for b in booklets if b.triage_status == TriageStatus.READY.value
    )

    return AssessmentTriageResponse(
        assessment_id=assessment.id,
        total_booklets=total_booklets,
        flagged_count=flagged_count,
        ready_count=ready_count,
        booklets=booklets,
    )


@router.post(
    "/{id}/finalize-batch",
    response_model=AssessmentBatchFinalizeResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/{id}/finalize-batch/",
    response_model=AssessmentBatchFinalizeResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def finalize_batch(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.TEACHER, UserRole.INSTITUTION_ADMIN)
    ),
):
    """
    Finalize an assessment batch:
    - Validate multi-tenancy and RBAC (assigned instructor or institution admin).
    - Validate assessment is in GRADING status.
    - Validate assessment has at least one question and at least one booklet.
    - Deterministic guard: ensure all booklets have triage_status == EVALUATED,
      approved marks for every question, and no unresolved diagram / manual review flags.
    - Atomically transition assessment status to REVIEW_READY.
    """
    # 1. Fetch assessment
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course),
            selectinload(Assessment.questions),
        )
        .filter(Assessment.id == id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 2. Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 3. RBAC check: assigned course instructor or institution admin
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
            detail="Only assigned course instructor or institution admin can finalize assessment batch",
        )

    # 4. Status check: must strictly be GRADING
    if assessment.status != AssessmentStatus.GRADING.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot finalize batch: assessment must be in GRADING status to finalize (current status: '{assessment.status}')",
        )

    # 5. Empty check: at least one question and one booklet
    questions = assessment.questions or []
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot finalize batch: no questions defined for this assessment.",
        )

    booklets = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.approved_marks),
            selectinload(Booklet.extracted_segments).selectinload(
                ExtractedSegment.provisional_judgments
            ),
        )
        .filter(Booklet.assessment_id == id)
        .order_by(Booklet.created_at.asc())
        .all()
    )

    if not booklets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot finalize batch: no student booklets found for this assessment.",
        )

    # 6. Deterministic blocking guards
    q_num_map = {q.id: q.question_number for q in questions}
    unresolved = []
    for booklet in booklets:
        issues = []
        if booklet.triage_status != TriageStatus.EVALUATED.value:
            if booklet.triage_status == TriageStatus.FLAGGED_UNREADABLE.value:
                issues.append(
                    f"booklet flagged as unreadable (triage_status is '{booklet.triage_status}')"
                )
            else:
                issues.append(
                    f"booklet evaluation is incomplete (triage_status is '{booklet.triage_status}', expected EVALUATED)"
                )

        marks = {m.question_id: m for m in booklet.approved_marks}
        missing_q = [q.question_number for q in questions if q.id not in marks]
        if missing_q:
            issues.append(f"unassigned scores for Question(s): {missing_q}")

        seen_diagram_q = set()
        seen_manual_review_q = set()
        for seg in (booklet.extracted_segments or []):
            if seg.question_id not in marks:
                has_manual_review = any(
                    pj.requires_manual_review for pj in (seg.provisional_judgments or [])
                )
                q_num = q_num_map.get(seg.question_id, str(seg.question_id))
                if seg.diagram_detected and seg.question_id not in seen_diagram_q:
                    seen_diagram_q.add(seg.question_id)
                    issues.append(f"unreviewed diagram detected for Question {q_num}")
                if has_manual_review and seg.question_id not in seen_manual_review_q:
                    seen_manual_review_q.add(seg.question_id)
                    issues.append(f"manual review flag unresolved for Question {q_num}")

        if issues:
            unresolved.append(f"Booklet {booklet.id} ({'; '.join(issues)})")

    if unresolved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot finalize batch: {len(unresolved)} booklet(s) have unresolved issues: {'; '.join(unresolved)}",
        )

    # 7. Transition to REVIEW_READY
    now = datetime.now(timezone.utc)
    assessment.status = AssessmentStatus.REVIEW_READY.value
    db.add(assessment)
    db.commit()
    db.refresh(assessment)

    return AssessmentBatchFinalizeResponse(
        id=assessment.id,
        assessment_id=assessment.id,
        course_id=assessment.course_id,
        teacher_id=assessment.teacher_id,
        title=assessment.title,
        total_marks=assessment.total_marks,
        status=AssessmentStatus.REVIEW_READY,
        total_booklets=len(booklets),
        finalized_at=now,
        message=f"Assessment batch finalized successfully. All {len(booklets)} booklet(s) approved and status transitioned to REVIEW_READY.",
    )


@router.get(
    "/{id}/export-nba",
    status_code=status.HTTP_200_OK,
    summary="Export NBA / NAAC Course Outcome attainment spreadsheet",
)
@router.get(
    "/{id}/export-nba/",
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def export_nba(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Export NBA/NAAC Course Outcome (CO) attainment matrix as a formatted Excel spreadsheet.
    Strictly restricted to assigned course instructor and institution admin.
    """
    # 1. RBAC check for allowed roles (reject students with 403)
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if user_role not in (UserRole.TEACHER.value, UserRole.INSTITUTION_ADMIN.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: insufficient role permissions",
        )

    # 2. Fetch assessment with course and questions
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course).selectinload(Course.institution),
            selectinload(Assessment.questions),
        )
        .filter(Assessment.id == id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 3. Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 4. Ownership check: assigned instructor or institution admin
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and assessment.course.instructor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can export NBA attainment data",
        )

    # 5. Assessment questions check
    if not assessment.questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment has no questions defined",
        )

    # 6. Fetch booklets and approved marks
    booklets = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.student),
            selectinload(Booklet.approved_marks),
        )
        .filter(Booklet.assessment_id == assessment.id)
        .order_by(Booklet.created_at)
        .all()
    )

    evaluated_booklets = [
        b
        for b in booklets
        if b.triage_status == TriageStatus.EVALUATED.value or len(b.approved_marks) > 0
    ]

    # 7. Generate Excel bytes
    inst_name = (
        assessment.course.institution.name
        if (assessment.course and assessment.course.institution)
        else "Institution"
    )
    c_code = assessment.course.code if assessment.course else "COURSE"
    c_name = assessment.course.name if assessment.course else "Course"

    excel_bytes = generate_nba_export_bytes(
        institution_name=inst_name,
        course_code=c_code,
        course_name=c_name,
        assessment_title=assessment.title,
        assessment_total_marks=float(assessment.total_marks),
        questions=sorted(assessment.questions, key=lambda q: q.question_number),
        evaluated_booklets=evaluated_booklets,
    )

    # 8. Sanitize filename for Content-Disposition header
    safe_code = re.sub(r"[^a-zA-Z0-9\-]", "_", c_code.strip())
    safe_title = re.sub(r"[^a-zA-Z0-9\-]", "_", assessment.title.strip())
    safe_code = re.sub(r"_+", "_", safe_code).strip("_") or "COURSE"
    safe_title = re.sub(r"_+", "_", safe_title).strip("_") or "Assessment"
    filename = f"{safe_code}_{safe_title}_NBA_Attainment.xlsx"

    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"'
    }
    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.post(
    "/{id}/send-reports",
    response_model=AssessmentReportDeliveryResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Asynchronously dispatch student scorecard PDF reports via email",
)
@router.post(
    "/{id}/send-reports/",
    response_model=AssessmentReportDeliveryResponse,
    status_code=status.HTTP_202_ACCEPTED,
    include_in_schema=False,
)
def send_reports(
    id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Asynchronously generate and deliver student scorecard summary PDFs via PyMuPDF:
    - Restrict report dispatch strictly to assigned course instructors and institution admins.
    - Enforce institutional multi-tenant scoping.
    - Validate assessment status: must be REVIEW_READY or PUBLISHED.
    - Automatically transition REVIEW_READY assessments to PUBLISHED and record published_at timestamp.
    - Validate assessment has questions and booklets.
    - Deliver reports asynchronously via FastAPI BackgroundTasks with tracking in job_tracker.
    """
    # 1. RBAC check for allowed roles (reject students with 403)
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if user_role not in (UserRole.TEACHER.value, UserRole.INSTITUTION_ADMIN.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: insufficient role permissions",
        )

    # 2. Fetch assessment with course and questions
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course),
            selectinload(Assessment.questions),
        )
        .filter(Assessment.id == id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 3. Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 4. Ownership check: assigned instructor or institution admin
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and assessment.course.instructor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can dispatch assessment reports",
        )

    # 5. Assessment status check (must be REVIEW_READY or PUBLISHED)
    if assessment.status not in (
        AssessmentStatus.REVIEW_READY.value,
        AssessmentStatus.PUBLISHED.value,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot send reports for assessment in '{assessment.status}' status (must be REVIEW_READY or PUBLISHED)",
        )

    # 6. Questions defined check
    if not assessment.questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment has no questions defined",
        )

    # 7. Booklets check
    booklets_count = (
        db.query(Booklet)
        .filter(Booklet.assessment_id == assessment.id)
        .count()
    )
    if booklets_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment has no booklets to deliver reports for",
        )

    # 8. Transition REVIEW_READY to PUBLISHED and record published_at
    now = datetime.now(timezone.utc)
    if assessment.status == AssessmentStatus.REVIEW_READY.value:
        assessment.status = AssessmentStatus.PUBLISHED.value
        assessment.published_at = now
        db.add(assessment)
        db.commit()
        db.refresh(assessment)
    elif assessment.status == AssessmentStatus.PUBLISHED.value and assessment.published_at is None:
        assessment.published_at = now
        db.add(assessment)
        db.commit()
        db.refresh(assessment)

    # 9. Count eligible recipients (filtered by tenant, evaluated status, active user, valid email)
    eligible_recipients_count = (
        db.query(Booklet)
        .join(User, Booklet.student_id == User.id)
        .filter(
            Booklet.assessment_id == assessment.id,
            Booklet.triage_status == TriageStatus.EVALUATED.value,
            User.institution_id == assessment.course.institution_id,
            User.is_active.is_(True),
            User.email.isnot(None),
            User.email != "",
        )
        .count()
    )

    # 10. Register job and dispatch background delivery task
    job_id = uuid.uuid4()
    job_tracker.register_job(
        job_id=job_id,
        metadata={
            "assessment_id": str(assessment.id),
            "type": "report_delivery",
        },
    )
    background_tasks.add_task(
        run_report_delivery_task,
        job_id=job_id,
        assessment_id=assessment.id,
    )

    return AssessmentReportDeliveryResponse(
        job_id=job_id,
        status="ACCEPTED",
        assessment_id=assessment.id,
        total_recipients=eligible_recipients_count,
        message=f"Report delivery initiated for {eligible_recipients_count} recipient(s)",
    )


@router.get(
    "/{id}/analytics",
    response_model=AssessmentAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get cohort difficulty and misconception analytics for an assessment",
)
@router.get(
    "/{id}/analytics/",
    response_model=AssessmentAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_assessment_analytics(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Cohort performance analytics, question facility difficulty indices, deduction rates,
    and clustered misconception themes. Strictly restricted to assigned course instructor
    and institution admin, scrubbed of all student PII.
    """
    # 1. RBAC check for allowed roles (reject students with 403)
    user_role = (
        current_user.role.value
        if isinstance(current_user.role, UserRole)
        else str(current_user.role)
    )
    if user_role not in (UserRole.TEACHER.value, UserRole.INSTITUTION_ADMIN.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: insufficient role permissions",
        )

    # 2. Fetch assessment with course and questions
    assessment = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course).selectinload(Course.institution),
            selectinload(Assessment.questions).selectinload(Question.rubric_criteria),
        )
        .filter(Assessment.id == id)
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # 3. Multi-tenant boundary check
    if assessment.course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

    # 4. Ownership check: assigned instructor or institution admin
    if (
        user_role != UserRole.INSTITUTION_ADMIN.value
        and assessment.course.instructor_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned course instructor or institution admin can access assessment analytics",
        )

    # 5. Assessment questions check
    if not assessment.questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment has no questions defined",
        )

    # 6. Compute and return cohort analytics
    return compute_assessment_analytics(db=db, assessment=assessment)



def get_course_assessments_helper(
    course_id: uuid.UUID,
    db: Session,
    current_user: User,
) -> List[Assessment]:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if course.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access forbidden",
        )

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
            detail="Only assigned course instructor or institution admin can access assessments",
        )

    assessments = (
        db.query(Assessment)
        .options(
            selectinload(Assessment.course),
            selectinload(Assessment.questions).selectinload(Question.rubric_criteria),
        )
        .filter(Assessment.course_id == course_id)
        .order_by(Assessment.created_at.desc())
        .all()
    )
    return assessments
