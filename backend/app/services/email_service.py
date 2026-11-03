import logging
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
