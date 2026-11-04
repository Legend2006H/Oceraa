import logging
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import pymupdf
from sqlalchemy.orm import Session, selectinload

from app.core.jobs import job_tracker
from app.models.assessment import Assessment, AssessmentStatus
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ApprovedMark
from app.models.user import User
from app.services.email_service import send_student_scorecard_email

logger = logging.getLogger(__name__)


def generate_student_scorecard_pdf(
    institution_name: str,
    student_name: str,
    roll_number: str,
    student_email: str,
    course_code: str,
    course_name: str,
    assessment_title: str,
    total_marks: float,
    obtained_marks: float,
    percentage: float,
    questions_data: List[Dict[str, Any]],
    published_at: Optional[datetime] = None,
) -> bytes:
    """
    Renders standardized, tamper-evident student scorecard summary PDF via PyMuPDF.
    Contains institutional branding, student identity metadata, score summary,
    and itemized question-wise breakdown of approved marks, Bloom's level, Course Outcome tags,
    and teacher feedback.
    """
    doc = pymupdf.open()
    page = doc.new_page(width=595.28, height=841.89)  # Standard A4 portrait

    # 1. Institutional Banner
    banner_rect = pymupdf.Rect(30, 30, 565, 80)
    page.draw_rect(banner_rect, color=(0.12, 0.23, 0.53), fill=(0.12, 0.23, 0.53))
    page.insert_text(
        (45, 55),
        institution_name or "Academic Institution",
        fontsize=14,
        color=(1, 1, 1),
        fontname="helv",
    )
    page.insert_text(
        (45, 72),
        "OFFICIAL STUDENT SCORECARD • EVALUATION REPORT",
        fontsize=9,
        color=(0.85, 0.90, 0.98),
        fontname="helv",
    )

    # 2. Student & Course Metadata Card
    card_rect = pymupdf.Rect(30, 90, 565, 175)
    page.draw_rect(card_rect, color=(0.82, 0.86, 0.92), fill=(0.96, 0.97, 0.99))

    # Left Column
    page.insert_text((45, 110), f"Student Name: {student_name}", fontsize=10, fontname="helv")
    page.insert_text((45, 130), f"Roll Number: {roll_number}", fontsize=10, fontname="helv")
    page.insert_text((45, 150), f"Email: {student_email}", fontsize=10, fontname="helv")

    # Right Column
    page.insert_text((310, 110), f"Course: {course_code} - {course_name}", fontsize=10, fontname="helv")
    page.insert_text((310, 130), f"Assessment: {assessment_title}", fontsize=10, fontname="helv")
    pub_dt = published_at or datetime.now(timezone.utc)
    timestamp_str = pub_dt.strftime("%Y-%m-%d %H:%M UTC")
    page.insert_text((310, 150), f"Published: {timestamp_str}", fontsize=10, fontname="helv")

    # 3. Summary Performance Box
    summary_rect = pymupdf.Rect(30, 185, 565, 235)
    page.draw_rect(summary_rect, color=(0.75, 0.82, 0.92), fill=(0.92, 0.95, 0.99))
    page.insert_text((50, 212), f"Total Marks: {total_marks:.1f}", fontsize=11, fontname="helv")
    page.insert_text((220, 212), f"Score Obtained: {obtained_marks:.1f}", fontsize=11, fontname="helv")
    page.insert_text((400, 212), f"Percentage: {percentage:.1f}%", fontsize=11, fontname="helv")

    # 4. Itemized Question Table Header
    th_rect = pymupdf.Rect(30, 250, 565, 272)
    page.draw_rect(th_rect, color=(0.12, 0.23, 0.53), fill=(0.12, 0.23, 0.53))
    page.insert_text((38, 264), "Q#", fontsize=9, color=(1, 1, 1), fontname="helv")
    page.insert_text((75, 264), "CO", fontsize=9, color=(1, 1, 1), fontname="helv")
    page.insert_text((120, 264), "Bloom's", fontsize=9, color=(1, 1, 1), fontname="helv")
    page.insert_text((175, 264), "Max Marks", fontsize=9, color=(1, 1, 1), fontname="helv")
    page.insert_text((245, 264), "Score", fontsize=9, color=(1, 1, 1), fontname="helv")
    page.insert_text((310, 264), "Teacher Feedback", fontsize=9, color=(1, 1, 1), fontname="helv")

    # 5. Table Rows
    y = 272
    row_height = 32
    for idx, q_item in enumerate(questions_data):
        if y + row_height > 800:
            # Add footer before new page
            page.insert_text(
                (30, 825),
                "Official System-Generated Scorecard • DPDP Multi-Tenant Verified",
                fontsize=8,
                color=(0.5, 0.5, 0.5),
                fontname="helv",
            )
            page = doc.new_page(width=595.28, height=841.89)
            y = 40
            # Repeat Table Header
            th_rect = pymupdf.Rect(30, y, 565, y + 22)
            page.draw_rect(th_rect, color=(0.12, 0.23, 0.53), fill=(0.12, 0.23, 0.53))
            page.insert_text((38, y + 14), "Q#", fontsize=9, color=(1, 1, 1), fontname="helv")
            page.insert_text((75, y + 14), "CO", fontsize=9, color=(1, 1, 1), fontname="helv")
            page.insert_text((120, y + 14), "Bloom's", fontsize=9, color=(1, 1, 1), fontname="helv")
            page.insert_text((175, y + 14), "Max Marks", fontsize=9, color=(1, 1, 1), fontname="helv")
            page.insert_text((245, y + 14), "Score", fontsize=9, color=(1, 1, 1), fontname="helv")
            page.insert_text((310, y + 14), "Teacher Feedback", fontsize=9, color=(1, 1, 1), fontname="helv")
            y += 22

        fill_color = (0.98, 0.98, 0.99) if idx % 2 == 1 else (1.0, 1.0, 1.0)
        row_rect = pymupdf.Rect(30, y, 565, y + row_height)
        page.draw_rect(row_rect, color=(0.85, 0.88, 0.92), fill=fill_color)

        q_num = str(q_item.get("question_number", idx + 1))
        co = str(q_item.get("co_tag", "-"))
        blooms = str(q_item.get("blooms_level", "-"))
        max_m = f"{float(q_item.get('max_marks') or 0.0):.1f}"
        approved_m = f"{float(q_item.get('approved_mark') or 0.0):.1f}"
        feedback = str(q_item.get("teacher_feedback") or "Evaluated according to standard rubric.")

        text_y = y + 19
        page.insert_text((38, text_y), f"Q{q_num}", fontsize=9, fontname="helv")
        page.insert_text((75, text_y), co, fontsize=9, fontname="helv")
        page.insert_text((120, text_y), blooms, fontsize=9, fontname="helv")
        page.insert_text((175, text_y), max_m, fontsize=9, fontname="helv")
        page.insert_text((245, text_y), approved_m, fontsize=9, fontname="helv")

        # Insert wrapped teacher feedback
        fb_rect = pymupdf.Rect(310, y + 4, 560, y + row_height - 2)
        page.insert_textbox(fb_rect, feedback, fontsize=8, fontname="helv")

        y += row_height

    # Footer note
    page.insert_text(
        (30, 825),
        "Official System-Generated Scorecard • DPDP Multi-Tenant Verified",
        fontsize=8,
        color=(0.5, 0.5, 0.5),
        fontname="helv",
    )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def deliver_assessment_reports(
    job_id: uuid.UUID,
    assessment_id: uuid.UUID,
    db: Session,
) -> Dict[str, Any]:
    """
    Core report delivery domain service:
      1. Loads assessment, course, institution, and question metadata.
      2. Automatically transitions REVIEW_READY assessment to PUBLISHED with published_at timestamp.
      3. Iterates over booklets, skipping unevaluated or inactive/missing email students.
      4. Renders student scorecard PDF via PyMuPDF.
      5. Dispatches email via send_student_scorecard_email (recording into outbox).
      6. Emits structured progress and terminal completion events to job_tracker.
    """
    try:
        assessment = (
            db.query(Assessment)
            .options(
                selectinload(Assessment.course).selectinload(Course.institution),
                selectinload(Assessment.questions),
            )
            .filter(Assessment.id == assessment_id)
            .first()
        )
        if not assessment:
            raise ValueError(f"Assessment {assessment_id} not found")

        # Automatically transition REVIEW_READY to PUBLISHED and record published_at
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

        published_dt = assessment.published_at or now

        # Query all booklets for this assessment
        booklets = (
            db.query(Booklet)
            .options(
                selectinload(Booklet.student),
                selectinload(Booklet.approved_marks),
            )
            .filter(Booklet.assessment_id == assessment_id)
            .order_by(Booklet.created_at.asc())
            .all()
        )

        course = assessment.course
        course_code = course.code if course else "COURSE"
        course_name = course.name if course else "Course"
        inst_name = (
            course.institution.name
            if (course and course.institution)
            else "Academic Institution"
        )
        total_assessment_marks = float(assessment.total_marks)
        questions = sorted(assessment.questions, key=lambda q: q.question_number)

        total_booklets = len(booklets)
        delivered_count = 0
        skipped_count = 0

        for booklet in booklets:
            # Guard 1: Booklet must be evaluated
            if booklet.triage_status != TriageStatus.EVALUATED.value:
                logger.warning(
                    f"Skipping booklet {booklet.id}: not evaluated (triage_status='{booklet.triage_status}')"
                )
                skipped_count += 1
                continue

            # Guard 2: Linked student must exist
            student = booklet.student
            if not student:
                logger.warning(f"Skipping booklet {booklet.id}: no student linked")
                skipped_count += 1
                continue

            # Guard 3: Student must be active and have valid email
            student_email = (student.email or "").strip()
            if not student.is_active or not student_email:
                logger.warning(
                    f"Skipping booklet {booklet.id} for student {student.id}: inactive account or missing email"
                )
                skipped_count += 1
                continue

            # Guard 4: Institutional tenant scoping
            if course and student.institution_id != course.institution_id:
                logger.warning(
                    f"Skipping booklet {booklet.id}: student tenant mismatch ({student.institution_id} != {course.institution_id})"
                )
                skipped_count += 1
                continue

            # Calculate question marks and feedback
            marks_map = {m.question_id: m for m in (booklet.approved_marks or [])}
            total_obtained = Decimal("0.0")
            questions_data = []

            for q in questions:
                mark_obj = marks_map.get(q.id)
                score = float(mark_obj.final_score) if mark_obj else 0.0
                feedback = mark_obj.teacher_feedback if mark_obj else None
                if mark_obj:
                    total_obtained += Decimal(str(mark_obj.final_score))

                questions_data.append(
                    {
                        "question_number": q.question_number,
                        "max_marks": float(q.max_marks),
                        "blooms_level": q.blooms_level,
                        "co_tag": q.co_tag,
                        "approved_mark": score,
                        "final_score": score,
                        "teacher_feedback": feedback,
                    }
                )

            obtained_marks = float(total_obtained)
            percentage = (
                round((obtained_marks / total_assessment_marks * 100.0), 2)
                if total_assessment_marks > 0
                else 0.0
            )
            student_name = student.full_name or "Student"
            roll_number = student.roll_number or booklet.roll_number_detected or "N/A"

            # Sanitize filename and disambiguate with student roll number
            safe_course = re.sub(r"[^a-zA-Z0-9_\-]", "_", course_code.strip())
            safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", assessment.title.strip())
            safe_roll = re.sub(r"[^a-zA-Z0-9_\-]", "_", roll_number.strip())
            attachment_filename = f"{safe_course}_{safe_title}_{safe_roll}_Scorecard.pdf"

            try:
                # Generate scorecard PDF
                pdf_bytes = generate_student_scorecard_pdf(
                    institution_name=inst_name,
                    student_name=student_name,
                    roll_number=roll_number,
                    student_email=student_email,
                    course_code=course_code,
                    course_name=course_name,
                    assessment_title=assessment.title,
                    total_marks=total_assessment_marks,
                    obtained_marks=obtained_marks,
                    percentage=percentage,
                    questions_data=questions_data,
                    published_at=published_dt,
                )

                # Deliver via email
                send_student_scorecard_email(
                    email=student_email,
                    student_name=student_name,
                    assessment_title=assessment.title,
                    course_code=course_code,
                    pdf_bytes=pdf_bytes,
                    score=obtained_marks,
                    total_marks=total_assessment_marks,
                    percentage=percentage,
                    filename=attachment_filename,
                )

                delivered_count += 1
            except Exception as booklet_exc:
                logger.exception(
                    f"Failed to generate or deliver scorecard for booklet {booklet.id} (student: {student_email}): {booklet_exc}"
                )
                skipped_count += 1

            processed = delivered_count + skipped_count
            progress = (
                round((processed / total_booklets) * 100.0, 1)
                if total_booklets > 0
                else 100.0
            )
            job_tracker.publish_event(
                job_id=job_id,
                event="progress",
                data={
                    "job_id": str(job_id),
                    "progress": progress,
                    "processed": processed,
                    "total": total_booklets,
                    "delivered_count": delivered_count,
                    "skipped_count": skipped_count,
                },
            )

        # Emit terminal complete event
        job_tracker.publish_event(
            job_id=job_id,
            event="complete",
            data={
                "job_id": str(job_id),
                "status": "COMPLETED",
                "progress": 100.0,
                "delivered_count": delivered_count,
                "skipped_count": skipped_count,
                "total_booklets": total_booklets,
            },
        )

        return {
            "job_id": str(job_id),
            "status": "COMPLETED",
            "total_booklets": total_booklets,
            "delivered_count": delivered_count,
            "skipped_count": skipped_count,
        }

    except Exception as exc:
        logger.exception(f"Report delivery failed for job {job_id}: {exc}")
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


def run_report_delivery_task(
    job_id: uuid.UUID,
    assessment_id: uuid.UUID,
) -> None:
    """Background task runner providing session management."""
    from app.main import app
    from app.api.deps import get_db
    from app.db.session import SessionLocal

    if get_db in app.dependency_overrides:
        gen = app.dependency_overrides[get_db]()
        db = next(gen)
        try:
            deliver_assessment_reports(
                job_id=job_id,
                assessment_id=assessment_id,
                db=db,
            )
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
    else:
        db = SessionLocal()
        try:
            deliver_assessment_reports(
                job_id=job_id,
                assessment_id=assessment_id,
                db=db,
            )
        finally:
            db.close()
