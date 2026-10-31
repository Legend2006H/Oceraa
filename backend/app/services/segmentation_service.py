import io
import logging
import re
import uuid
from typing import Callable, List, Optional, Tuple
import pymupdf
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.jobs import job_tracker
from app.models.assessment import Assessment
from app.models.booklet import Booklet, TriageStatus
from app.models.enrollment import Enrollment
from app.models.user import User

logger = logging.getLogger(__name__)

ROLL_LABEL_REGEX = re.compile(
    r"(?i)\b(?:roll\s*(?:number|num\.?|no\.?)?|reg(?:\.|istration)?\s*(?:number|num\.?|no\.?)?|student\s*id)\s*[:.\-#=]*\s*([A-Za-z0-9\-_]+)"
)
FALLBACK_ROLL_REGEX = re.compile(
    r"\b([A-Z]{2,6}-\d{2,6}|\d{2,4}[A-Z]{2,6}\d{2,6})\b"
)


def extract_roll_and_student(
    first_page_text: str,
    enrolled_students: List[User],
) -> Tuple[Optional[str], Optional[User]]:
    """
    Extracts roll number from first page text and attempts to match with enrolled students.
    Returns (detected_roll_number, matched_enrolled_student).
    """
    if not first_page_text:
        return None, None

    # 1. Check for labeled pattern (e.g. 'Roll No: CS-001', 'Roll: EXT-999')
    match = ROLL_LABEL_REGEX.search(first_page_text)
    if match:
        candidate = match.group(1).strip()
        # Compare with enrolled students
        for student in enrolled_students:
            if student.roll_number and student.roll_number.strip().upper() == candidate.upper():
                return student.roll_number, student
        # Labeled roll number detected, but not in course enrollment
        return candidate, None

    # 2. Check if any enrolled student's roll number is present as a standalone token
    for student in enrolled_students:
        if student.roll_number and student.roll_number.strip():
            roll_str = student.roll_number.strip()
            pattern = r"\b" + re.escape(roll_str) + r"\b"
            if re.search(pattern, first_page_text, re.IGNORECASE):
                return student.roll_number, student

    # 3. Fallback: check general roll code patterns (not enrolled)
    fallback_match = FALLBACK_ROLL_REGEX.search(first_page_text)
    if fallback_match:
        candidate = fallback_match.group(1).strip()
        for student in enrolled_students:
            if student.roll_number and student.roll_number.strip().upper() == candidate.upper():
                return student.roll_number, student
        return candidate, None

    return None, None


def segment_batch_pdf(
    job_id: uuid.UUID,
    assessment_id: uuid.UUID,
    file_bytes: bytes,
    db: Session,
    upload_fn: Optional[Callable[..., str]] = None,
) -> List[Booklet]:
    """
    Core domain service:
      1. Slices multi-page batch PDF into 4-page booklets.
      2. Extracts roll numbers from the first page of each booklet.
      3. Validates against enrolled students of the assessment's course.
      4. Uploads booklet PDFs to S3.
      5. Persists Booklet entities with triage_status.
      6. Emits structured SSE events via job_tracker.
    """
    if upload_fn is None:
        from app.core.storage import upload_fileobj_to_s3
        upload_fn = upload_fileobj_to_s3

    try:
        assessment = (
            db.query(Assessment)
            .options(selectinload(Assessment.course))
            .filter(Assessment.id == assessment_id)
            .first()
        )
        if not assessment:
            raise ValueError(f"Assessment {assessment_id} not found")

        institution_id = assessment.course.institution_id

        # Query enrolled students for this course
        enrollments = (
            db.query(Enrollment)
            .options(selectinload(Enrollment.student))
            .filter(Enrollment.course_id == assessment.course_id)
            .all()
        )
        enrolled_students = [e.student for e in enrollments if e.student and e.student.is_active]

        # Open source PDF
        source_doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        try:
            total_pages = len(source_doc)

            if total_pages == 0:
                raise ValueError("PDF document has 0 pages")

            # Partition pages into 4-page chunks
            chunks: List[Tuple[int, int]] = []
            for start_idx in range(0, total_pages, 4):
                end_idx = min(start_idx + 3, total_pages - 1)
                chunks.append((start_idx, end_idx))

            total_chunks = len(chunks)
            created_booklets: List[Booklet] = []
            flagged_count = 0
            ready_count = 0

            for i, (start_idx, end_idx) in enumerate(chunks):
                chunk_page_count = end_idx - start_idx + 1

                # Extract first page text
                first_page = source_doc[start_idx]
                first_page_text = first_page.get_text() or ""

                detected_roll, matched_student = extract_roll_and_student(
                    first_page_text, enrolled_students
                )

                # Standard booklet is strictly 4 pages with matched enrolled student
                if chunk_page_count == 4 and matched_student is not None:
                    triage_status = TriageStatus.READY.value
                    student_id = matched_student.id
                    ready_count += 1
                else:
                    triage_status = TriageStatus.FLAGGED_UNREADABLE.value
                    student_id = None
                    flagged_count += 1

                # Slice PDF in memory
                booklet_doc = pymupdf.open()
                booklet_doc.insert_pdf(source_doc, from_page=start_idx, to_page=end_idx)
                booklet_bytes = booklet_doc.tobytes()
                booklet_doc.close()

                booklet_id = uuid.uuid4()
                booklet_s3_key = (
                    f"institutions/{institution_id}/"
                    f"assessments/{assessment_id}/"
                    f"booklets/{booklet_id}.pdf"
                )

                # Upload to private S3
                try:
                    upload_fn(
                        fileobj=io.BytesIO(booklet_bytes),
                        s3_key=booklet_s3_key,
                        bucket_name=settings.S3_BUCKET,
                        content_type="application/pdf",
                    )
                except Exception as s3_err:
                    logger.warning(f"S3 upload warning for booklet {booklet_id}: {s3_err}")

                booklet = Booklet(
                    id=booklet_id,
                    assessment_id=assessment_id,
                    student_id=student_id,
                    roll_number_detected=detected_roll,
                    original_pdf_s3_key=booklet_s3_key,
                    page_count=chunk_page_count,
                    triage_status=triage_status,
                )
                db.add(booklet)
                created_booklets.append(booklet)

                # Emit progress event
                progress = round(((i + 1) / total_chunks) * 100, 1)
                job_tracker.publish_event(
                    job_id=job_id,
                    event="progress",
                    data={
                        "job_id": str(job_id),
                        "progress": progress,
                        "processed": i + 1,
                        "total": total_chunks,
                        "booklet_id": str(booklet_id),
                        "status": triage_status,
                    },
                )
        finally:
            source_doc.close()

        db.commit()

        # Emit terminal complete event
        job_tracker.publish_event(
            job_id=job_id,
            event="complete",
            data={
                "job_id": str(job_id),
                "progress": 100.0,
                "total_booklets": total_chunks,
                "flagged_count": flagged_count,
                "ready_count": ready_count,
            },
        )

        return created_booklets

    except Exception as exc:
        db.rollback()
        logger.exception(f"Segmentation failed for job {job_id}: {exc}")
        job_tracker.publish_event(
            job_id=job_id,
            event="error",
            data={
                "job_id": str(job_id),
                "error": str(exc),
                "progress": 0.0,
            },
        )
        raise


def run_segmentation_task(
    job_id: uuid.UUID,
    assessment_id: uuid.UUID,
    file_bytes: bytes,
    upload_fn: Optional[Callable[..., str]] = None,
) -> None:
    """Background task runner providing session management."""
    from app.main import app
    from app.api.deps import get_db
    from app.db.session import SessionLocal

    if get_db in app.dependency_overrides:
        gen = app.dependency_overrides[get_db]()
        db = next(gen)
        try:
            segment_batch_pdf(
                job_id=job_id,
                assessment_id=assessment_id,
                file_bytes=file_bytes,
                db=db,
                upload_fn=upload_fn,
            )
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
    else:
        db = SessionLocal()
        try:
            segment_batch_pdf(
                job_id=job_id,
                assessment_id=assessment_id,
                file_bytes=file_bytes,
                db=db,
                upload_fn=upload_fn,
            )
        finally:
            db.close()
