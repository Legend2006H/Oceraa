import base64
import logging
import re
from typing import Any, Dict, List, Optional, Union
import pymupdf

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
)
ROLL_REGEX = re.compile(
    r"(?i)\b(roll\s*(?:no|num|number)?\s*[:=-]\s*)([A-Za-z0-9_-]+)"
)
STUDENT_ID_REGEX = re.compile(
    r"(?i)\b(student\s*(?:id|no|num|number)?\s*[:=-]\s*)([A-Za-z0-9_-]+)"
)
NAME_LABEL_REGEX = re.compile(
    r"(?i)\b(name\s*[:=-]\s*)([^\r\n,;\t]{2,60})"
)
EMAIL_LABEL_REGEX = re.compile(
    r"(?i)\b(email\s*[:=-]\s*)([^\s,\n]+)"
)


def strip_student_pii(
    text: Optional[str],
    student_name: Optional[str] = None,
    roll_number: Optional[str] = None,
    email: Optional[str] = None,
    student_id: Optional[Union[str, Any]] = None,
    student_metadata: Optional[Dict[str, Any]] = None,
    replacement: str = "[REDACTED]",
) -> str:
    """
    Sanitizes student Personally Identifiable Information (PII) from prompt text.
    Strips explicit identifiers (name, roll number, email, student ID) and
    pattern-matched identifier headers (Roll No: ..., Name: ..., etc.).
    """
    if not text:
        return ""

    sanitized = text

    # Extract metadata if passed as a dictionary
    if student_metadata:
        student_name = student_name or student_metadata.get("student_name") or student_metadata.get("full_name")
        roll_number = roll_number or student_metadata.get("roll_number") or student_metadata.get("roll_number_detected")
        email = email or student_metadata.get("email") or student_metadata.get("student_email")
        student_id = student_id or student_metadata.get("student_id") or student_metadata.get("id")

    # 1. Redact specific known identifiers if provided
    if roll_number and str(roll_number).strip():
        sanitized = re.sub(re.escape(str(roll_number).strip()), replacement, sanitized, flags=re.IGNORECASE)

    if email and str(email).strip():
        sanitized = re.sub(re.escape(str(email).strip()), replacement, sanitized, flags=re.IGNORECASE)

    if student_id and str(student_id).strip():
        sanitized = re.sub(re.escape(str(student_id).strip()), replacement, sanitized, flags=re.IGNORECASE)

    if student_name and str(student_name).strip():
        name_clean = str(student_name).strip()
        sanitized = re.sub(re.escape(name_clean), replacement, sanitized, flags=re.IGNORECASE)
        # Redact individual name tokens (length >= 3) to prevent partial leaks
        for token in name_clean.split():
            token_clean = token.strip()
            if len(token_clean) >= 3 and token_clean.lower() not in {"and", "the", "for", "with"}:
                sanitized = re.sub(rf"\b{re.escape(token_clean)}\b", replacement, sanitized, flags=re.IGNORECASE)

    # 2. Pattern-based redaction
    sanitized = EMAIL_REGEX.sub(replacement, sanitized)
    sanitized = ROLL_REGEX.sub(rf"\g<1>{replacement}", sanitized)
    sanitized = STUDENT_ID_REGEX.sub(rf"\g<1>{replacement}", sanitized)
    sanitized = NAME_LABEL_REGEX.sub(rf"\g<1>{replacement}", sanitized)
    sanitized = EMAIL_LABEL_REGEX.sub(rf"\g<1>{replacement}", sanitized)

    return sanitized


def redact_pii_from_crop(
    crop: Union[str, bytes],
    pii_regions: Optional[List[Dict[str, float]]] = None,
) -> Union[str, bytes]:
    """
    Masks PII regions on cropped answer images before outbound LLM dispatch.
    If no pii_regions are specified, returns the crop as-is.
    Supports bytes, base64 strings, and data URIs.
    """
    if not crop:
        return crop

    if not pii_regions:
        return crop

    # If it's a remote URL and not base64, return as-is if cannot parse
    if isinstance(crop, str) and (crop.startswith("http://") or crop.startswith("https://")):
        logger.warning("Remote image URL provided to redact_pii_from_crop; skipping local redaction")
        return crop

    is_data_uri = False
    prefix = ""
    raw_bytes: bytes

    if isinstance(crop, str):
        if crop.startswith("data:image"):
            is_data_uri = True
            prefix, b64_str = crop.split(",", 1)
            raw_bytes = base64.b64decode(b64_str)
        else:
            try:
                raw_bytes = base64.b64decode(crop)
            except Exception:
                # If not valid base64, return original
                return crop
    else:
        raw_bytes = crop

    try:
        pix = pymupdf.Pixmap(raw_bytes)
        # Ensure colorspace is RGB or Gray
        if pix.colorspace is None:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)

        width = pix.width
        height = pix.height

        for region in pii_regions:
            if "x0" in region and "y0" in region and "x1" in region and "y1" in region:
                x0, y0 = int(region["x0"]), int(region["y0"])
                x1, y1 = int(region["x1"]), int(region["y1"])
            else:
                # Normalized coordinates (0.0 to 1.0)
                x = region.get("x", 0.0)
                y = region.get("y", 0.0)
                w = region.get("width", 0.0)
                h = region.get("height", 0.0)
                x0 = int(x * width)
                y0 = int(y * height)
                x1 = int((x + w) * width)
                y1 = int((y + h) * height)

            x0 = max(0, min(x0, width))
            y0 = max(0, min(y0, height))
            x1 = max(0, min(x1, width))
            y1 = max(0, min(y1, height))

            if x1 > x0 and y1 > y0:
                # Mask with white fill
                fill_color = [255] * pix.n
                pix.set_rect(pymupdf.IRect(x0, y0, x1, y1), fill_color)

        output_bytes = pix.tobytes("png")
        if isinstance(crop, str):
            encoded = base64.b64encode(output_bytes).decode("utf-8")
            return f"{prefix},{encoded}" if is_data_uri else encoded
        return output_bytes

    except Exception as exc:
        logger.error("Failed to mask PII from image crop: %s", exc)
        return crop
