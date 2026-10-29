import csv
import io
import re
from dataclasses import dataclass
from typing import List, Tuple
from fastapi import HTTPException, status

from app.schemas.course import RosterRowError

EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$"
)


@dataclass
class RosterRowData:
    line_num: int
    roll_number: str
    full_name: str
    email: str


def parse_and_validate_roster_csv(
    content_text: str,
) -> Tuple[List[RosterRowData], List[RosterRowError]]:
    """
    Parses and validates CSV text content for student roster ingestion.
    Validates:
      - Required headers (Roll_Number, Full_Name, Email) case-insensitively
      - Roll number format (non-empty up to 50 chars)
      - Full name format (non-empty up to 255 chars)
      - Email format (valid email syntax up to 255 chars)
      - Intra-file duplicate roll numbers and emails
    """
    if not content_text or not content_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="CSV file is empty",
        )

    # Use csv.reader
    reader = csv.reader(io.StringIO(content_text))
    try:
        rows = list(reader)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Malformed CSV content: {str(e)}",
        )

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Missing required CSV header: Roll_Number",
        )

    # Parse headers
    header_row = [c.strip() for c in rows[0]]
    header_map = {}
    for idx, col in enumerate(header_row):
        norm = col.lower()
        if norm not in header_map:
            header_map[norm] = idx

    if "roll_number" not in header_map:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Missing required CSV header: Roll_Number",
        )
    if "full_name" not in header_map:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Missing required CSV header: Full_Name",
        )
    if "email" not in header_map:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Missing required CSV header: Email",
        )

    roll_idx = header_map["roll_number"]
    name_idx = header_map["full_name"]
    email_idx = header_map["email"]

    data_rows: List[RosterRowData] = []
    errors: List[RosterRowError] = []
    seen_rolls = set()
    seen_emails = set()

    for line_num, row in enumerate(rows[1:], start=2):
        # Skip completely blank lines
        if not row or all(cell.strip() == "" for cell in row):
            continue

        roll_number = row[roll_idx].strip() if roll_idx < len(row) else ""
        full_name = row[name_idx].strip() if name_idx < len(row) else ""
        email = row[email_idx].strip() if email_idx < len(row) else ""

        row_errors: List[RosterRowError] = []

        # Validate roll_number
        if not roll_number:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="roll_number",
                    message="Roll number is required",
                )
            )
        elif len(roll_number) > 50:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="roll_number",
                    message="Roll number must not exceed 50 characters",
                )
            )
        elif roll_number in seen_rolls:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="roll_number",
                    message=f"Duplicate roll number in CSV: {roll_number}",
                )
            )
        else:
            seen_rolls.add(roll_number)

        # Validate full_name
        if not full_name:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="full_name",
                    message="Full name is required",
                )
            )
        elif len(full_name) > 255:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="full_name",
                    message="Full name must not exceed 255 characters",
                )
            )

        # Validate email
        if not email:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="email",
                    message="Email is required",
                )
            )
        elif len(email) > 255:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="email",
                    message="Email must not exceed 255 characters",
                )
            )
        elif not EMAIL_REGEX.match(email):
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="email",
                    message=f"Invalid email format: {email}",
                )
            )
        elif email.lower() in seen_emails:
            row_errors.append(
                RosterRowError(
                    row=line_num,
                    field="email",
                    message=f"Duplicate email in CSV: {email}",
                )
            )
        else:
            seen_emails.add(email.lower())

        if row_errors:
            errors.extend(row_errors)
        else:
            data_rows.append(
                RosterRowData(
                    line_num=line_num,
                    roll_number=roll_number,
                    full_name=full_name,
                    email=email,
                )
            )

    if not data_rows and not errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="CSV contains no student records",
        )

    return data_rows, errors
