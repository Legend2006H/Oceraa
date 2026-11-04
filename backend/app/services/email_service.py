import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# In-memory inspectable outbox for testing and debugging
email_outbox: List[Dict[str, Any]] = []
outbox = email_outbox


def get_outbox() -> List[Dict[str, Any]]:
    return email_outbox


def clear_outbox() -> None:
    email_outbox.clear()


def send_student_otp_email(
    email: str,
    otp_code: str,
    student_name: Optional[str] = None,
) -> bool:
    """
    Email delivery service stub for student OTPs.
    Logs message delivery and records payload into inspectable outbox.
    """
    greeting = f"Hello {student_name}," if student_name else "Hello,"
    body = (
        f"{greeting}\n\n"
        f"Your verification code for accessing exam results is: {otp_code}\n"
        f"This code will expire in 10 minutes.\n\n"
        f"If you did not request this code, please ignore this email."
    )
    delivery = {
        "to": email,
        "recipient": email,
        "otp_code": otp_code,
        "student_name": student_name,
        "subject": "Your Exam Result Access Verification Code",
        "body": body,
    }
    email_outbox.append(delivery)
    logger.info(f"Student OTP sent to {email} [code: {otp_code}]")
    return True


def send_student_scorecard_email(
    email: str,
    student_name: Optional[str],
    assessment_title: str,
    course_code: str,
    pdf_bytes: bytes,
    score: Optional[float] = None,
    total_marks: Optional[float] = None,
    percentage: Optional[float] = None,
    filename: Optional[str] = None,
) -> bool:
    """
    Deliver official student scorecard PDF attachment via email.
    Logs delivery and records outbound message and PDF bytes into inspectable outbox.
    """
    greeting = f"Dear {student_name}," if student_name else "Dear Student,"
    score_line = (
        f"\nTotal Score: {score:.1f} / {total_marks:.1f} ({percentage:.1f}%)\n"
        if (score is not None and total_marks is not None and percentage is not None)
        else ""
    )
    body = (
        f"{greeting}\n\n"
        f"Your official scorecard for {course_code} - {assessment_title} has been published.{score_line}\n"
        f"Please find your itemized evaluation marksheet attached as a PDF.\n\n"
        f"Best regards,\n"
        f"Academic Evaluation Office"
    )
    if not filename:
        safe_course = re.sub(r"[^a-zA-Z0-9_\-]", "_", course_code.strip())
        safe_title = re.sub(r"[^a-zA-Z0-9_\-]", "_", assessment_title.strip())
        filename = f"{safe_course}_{safe_title}_Scorecard.pdf"
    else:
        # Sanitize filename removing invalid characters
        filename = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", filename.strip())

    delivery = {
        "to": email,
        "recipient": email,
        "email": email,
        "student_name": student_name,
        "course_code": course_code,
        "assessment_title": assessment_title,
        "subject": f"Official Scorecard: {course_code} - {assessment_title}",
        "body": body,
        "pdf_bytes": pdf_bytes,
        "attachment_bytes": pdf_bytes,
        "filename": filename,
        "attachments": [
            {
                "filename": filename,
                "content": pdf_bytes,
                "mimetype": "application/pdf",
            }
        ],
    }
    email_outbox.append(delivery)
    logger.info(
        f"Student scorecard sent to {email} for {course_code} - {assessment_title} (PDF attachment size: {len(pdf_bytes)} bytes)"
    )
    return True

