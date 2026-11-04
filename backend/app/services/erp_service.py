import csv
import io
import re
from typing import Any, Callable, Dict, List, Optional, Union
from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.user import User, UserRole
from app.schemas.course import (
    ERPStudentPayload,
    ERPSyncRequest,
    ERPSyncResult,
    RosterRowError,
)

EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$"
)


def _normalize_key(k: str) -> str:
    return str(k).strip().lower().replace(" ", "_").replace("-", "_")


def _get_field(data: Dict[str, Any], *candidate_keys: str) -> Optional[str]:
    normalized_dict = {
        _normalize_key(k): v for k, v in data.items() if v is not None
    }
    for candidate in candidate_keys:
        cand_norm = _normalize_key(candidate)
        val = normalized_dict.get(cand_norm)
        if val is not None and str(val).strip():
            return str(val).strip()
    return None


def _to_dict(record: Union[Dict[str, Any], BaseModel, Any]) -> Dict[str, Any]:
    if isinstance(record, BaseModel):
        return record.model_dump()
    if isinstance(record, dict):
        return record
    try:
        return dict(record)
    except Exception:
        return {}


def normalize_collpoll(record: Union[Dict[str, Any], BaseModel]) -> Dict[str, str]:
    """CollPoll ERP normalization: registration_no, student_name, email_id."""
    data = _to_dict(record)
    roll = _get_field(
        data,
        "registration_no",
        "reg_no",
        "roll_number",
        "roll_no",
        "prn",
        "usn",
    )
    name = _get_field(data, "student_name", "full_name", "name")
    email = _get_field(data, "email_id", "email")
    return {
        "roll_number": roll or "",
        "full_name": name or "",
        "email": (email or "").strip().lower(),
    }


def normalize_mastersoft(record: Union[Dict[str, Any], BaseModel]) -> Dict[str, str]:
    """MasterSoft ERP normalization: prn, name, email."""
    data = _to_dict(record)
    roll = _get_field(
        data,
        "prn",
        "roll_number",
        "roll_no",
        "registration_no",
        "reg_no",
        "usn",
    )
    name = _get_field(data, "name", "full_name", "student_name")
    email = _get_field(data, "email", "email_id")
    return {
        "roll_number": roll or "",
        "full_name": name or "",
        "email": (email or "").strip().lower(),
    }


def normalize_contineo(record: Union[Dict[str, Any], BaseModel]) -> Dict[str, str]:
    """Contineo ERP normalization: usn, name, email."""
    data = _to_dict(record)
    roll = _get_field(
        data,
        "usn",
        "roll_number",
        "roll_no",
        "registration_no",
        "reg_no",
        "prn",
    )
    name = _get_field(data, "name", "full_name", "student_name")
    email = _get_field(data, "email", "email_id")
    return {
        "roll_number": roll or "",
        "full_name": name or "",
        "email": (email or "").strip().lower(),
    }


def normalize_generic(record: Union[Dict[str, Any], BaseModel]) -> Dict[str, str]:
    """Generic ERP normalization: roll_number, full_name, email."""
    data = _to_dict(record)
    roll = _get_field(
        data,
        "roll_number",
        "roll_no",
        "registration_no",
        "reg_no",
        "prn",
        "usn",
    )
    name = _get_field(data, "full_name", "name", "student_name")
    email = _get_field(data, "email", "email_id")
    return {
        "roll_number": roll or "",
        "full_name": name or "",
        "email": (email or "").strip().lower(),
    }


PROVIDER_NORMALIZERS: Dict[str, Callable[[Union[Dict[str, Any], BaseModel]], Dict[str, str]]] = {
    "collpoll": normalize_collpoll,
    "mastersoft": normalize_mastersoft,
    "contineo": normalize_contineo,
    "generic": normalize_generic,
}


def get_normalizer(provider: Optional[str]) -> Callable[[Union[Dict[str, Any], BaseModel]], Dict[str, str]]:
    p = (provider or "generic").strip().lower()
    return PROVIDER_NORMALIZERS.get(p, normalize_generic)


def normalize_student(
    record: Union[Dict[str, Any], BaseModel],
    provider: Optional[str] = "generic",
) -> Dict[str, str]:
    normalizer = get_normalizer(provider)
    return normalizer(record)


def parse_erp_csv(csv_text: str, provider: Optional[str] = "generic") -> List[Dict[str, str]]:
    """
    Parses CSV text into a normalized list of student dicts using the provider's field mappings.
    """
    if not csv_text or not csv_text.strip():
        return []

    cleaned_csv = csv_text.lstrip("\ufeff").strip()
    if not cleaned_csv:
        return []

    try:
        reader = csv.DictReader(io.StringIO(cleaned_csv))
        if not reader.fieldnames:
            return []

        normalizer = get_normalizer(provider)
        records: List[Dict[str, str]] = []
        for row in reader:
            # Skip completely blank lines
            if not any(v and str(v).strip() for v in row.values() if v is not None):
                continue
            records.append(normalizer(row))
        return records
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Malformed CSV content: {str(e)}",
        )


class MockERPClient:
    """
    Mock campus ERP client generating deterministic student rosters for integration testing.
    """

    def __init__(self, default_count: int = 60):
        self.default_count = default_count

    def fetch_roster(
        self,
        course_code: Optional[str] = None,
        count: Optional[int] = None,
    ) -> List[Dict[str, str]]:
        total = count if count is not None else self.default_count
        return self.generate_roster(course_code=course_code, count=total)

    @staticmethod
    def generate_roster(
        course_code: Optional[str] = None,
        count: int = 60,
    ) -> List[Dict[str, str]]:
        count = min(max(1, count), 1000)
        prefix_slug = (
            re.sub(r"[^a-zA-Z0-9-]", "", course_code.replace(" ", "-").replace("/", "-")).strip("-")
            if course_code
            else "MOCK"
        )
        if not prefix_slug:
            prefix_slug = "MOCK"
        prefix = f"{prefix_slug}-"
        code_tag = prefix_slug.lower()
        return [
            {
                "roll_number": f"{prefix}{i:03d}",
                "full_name": f"Mock Student {i}",
                "email": f"student{i}@{code_tag}.campus.edu",
            }
            for i in range(1, count + 1)
        ]

    get_roster = fetch_roster


class ERPSyncService:
    def __init__(self, db: Optional[Session] = None):
        self.db = db

    def sync(self, course: Course, request: ERPSyncRequest) -> ERPSyncResult:
        if self.db is None:
            raise ValueError("Database session is required")
        return self.sync_course_roster(self.db, course, request)

    @classmethod
    def sync_course_roster(
        cls,
        db: Session,
        course: Course,
        request: ERPSyncRequest,
    ) -> ERPSyncResult:
        # 1. Determine student source records
        records: List[Dict[str, str]] = []
        is_mock = (
            (request.source_type and request.source_type.lower() == "mock")
            or (request.provider and request.provider.lower() == "mock")
        )

        if is_mock:
            mock_client = MockERPClient()
            count = request.count if request.count is not None else 60
            records = mock_client.fetch_roster(course_code=course.code, count=count)
        elif request.csv_data is not None or (
            request.source_type and request.source_type.lower() == "csv"
        ):
            if not request.csv_data or not request.csv_data.strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="No student records provided",
                )
            records = parse_erp_csv(request.csv_data, provider=request.provider)
        elif request.students is not None:
            if not request.students:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="No student records provided",
                )
            normalizer = get_normalizer(request.provider)
            records = [normalizer(s) for s in request.students]
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No student records provided",
            )

        if not records:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No student records provided",
            )

        # 2. Syntax & Intra-batch Validation
        errors: List[RosterRowError] = []
        seen_rolls: set = set()
        seen_emails: set = set()

        for idx, rec in enumerate(records, start=1):
            roll = rec.get("roll_number", "").strip()
            name = rec.get("full_name", "").strip()
            email = rec.get("email", "").strip()

            # Roll number validation
            if not roll:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="roll_number",
                        message="Roll number is required",
                    )
                )
            elif len(roll) > 50:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="roll_number",
                        message="Roll number must not exceed 50 characters",
                    )
                )
            elif roll in seen_rolls:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="roll_number",
                        message=f"Duplicate roll number in roster: {roll}",
                    )
                )
            else:
                seen_rolls.add(roll)

            # Full name validation
            if not name:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="full_name",
                        message="Full name is required",
                    )
                )
            elif len(name) > 255:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="full_name",
                        message="Full name must not exceed 255 characters",
                    )
                )

            # Email validation
            if not email:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="email",
                        message="Email is required",
                    )
                )
            elif len(email) > 255:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="email",
                        message="Email must not exceed 255 characters",
                    )
                )
            elif not EMAIL_REGEX.match(email):
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="email",
                        message=f"Invalid email format: {email}",
                    )
                )
            elif email.lower() in seen_emails:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="email",
                        message=f"Duplicate email in roster: {email}",
                    )
                )
            else:
                seen_emails.add(email.lower())

        if errors:
            errors.sort(key=lambda e: e.row)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=[err.model_dump() for err in errors],
            )

        # 3. Database State Validations (Non-student role collisions and cross-identity conflicts)
        for idx, rec in enumerate(records, start=1):
            roll = rec["roll_number"].strip()
            email = rec["email"].strip().lower()

            user_by_roll = (
                db.query(User)
                .filter(
                    User.institution_id == course.institution_id,
                    User.roll_number == roll,
                )
                .first()
            )
            user_by_email = (
                db.query(User)
                .filter(
                    User.institution_id == course.institution_id,
                    func.lower(User.email) == email,
                )
                .first()
            )

            # Non-student role collisions
            collision_detected = False
            for existing_u, field_name in (
                (user_by_roll, "roll_number"),
                (user_by_email, "email"),
            ):
                if existing_u is not None:
                    u_role = (
                        existing_u.role.value
                        if isinstance(existing_u.role, UserRole)
                        else str(existing_u.role)
                    )
                    if u_role != UserRole.STUDENT.value:
                        errors.append(
                            RosterRowError(
                                row=idx,
                                field=field_name,
                                message=f"Existing user with {field_name} has non-student role '{u_role}'",
                            )
                        )
                        collision_detected = True
                        break

            if collision_detected:
                continue

            # Identity conflicts
            if user_by_roll and user_by_email and user_by_roll.id != user_by_email.id:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="roll_number",
                        message=f"Roll number {roll} and email {email} belong to different existing users",
                    )
                )
            elif user_by_roll and user_by_roll.email.lower() != email:
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="roll_number",
                        message=f"Roll number {roll} is already registered to email {user_by_roll.email}",
                    )
                )
            elif (
                user_by_email
                and user_by_email.roll_number
                and user_by_email.roll_number != roll
            ):
                errors.append(
                    RosterRowError(
                        row=idx,
                        field="email",
                        message=f"Email {email} is already registered to roll number {user_by_email.roll_number}",
                    )
                )

        if errors:
            errors.sort(key=lambda e: e.row)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=[err.model_dump() for err in errors],
            )

        # 4. Atomic Deduplication & Persistence
        synced_count = 0
        enrolled_count = 0
        updated_count = 0

        try:
            existing_enrolled_student_ids = {
                row[0]
                for row in db.query(Enrollment.student_id)
                .filter(Enrollment.course_id == course.id)
                .all()
            }

            for rec in records:
                roll = rec["roll_number"].strip()
                name = rec["full_name"].strip()
                email = rec["email"].strip().lower()

                student = (
                    db.query(User)
                    .filter(
                        User.institution_id == course.institution_id,
                        (User.roll_number == roll)
                        | (func.lower(User.email) == email),
                    )
                    .first()
                )

                if not student:
                    student = User(
                        institution_id=course.institution_id,
                        email=email,
                        full_name=name,
                        role=UserRole.STUDENT.value,
                        roll_number=roll,
                        hashed_password=None,
                        is_active=True,
                    )
                    db.add(student)
                    db.flush()
                else:
                    updated_count += 1
                    is_dirty = False
                    if not student.roll_number and roll:
                        student.roll_number = roll
                        is_dirty = True
                    if name and student.full_name != name:
                        student.full_name = name
                        is_dirty = True
                    if is_dirty:
                        db.flush()

                if student.id not in existing_enrolled_student_ids:
                    enrollment = Enrollment(
                        course_id=course.id,
                        student_id=student.id,
                    )
                    db.add(enrollment)
                    db.flush()
                    existing_enrolled_student_ids.add(student.id)
                    enrolled_count += 1

                synced_count += 1

            db.commit()
        except Exception:
            db.rollback()
            raise

        return ERPSyncResult(
            synced_count=synced_count,
            enrolled_count=enrolled_count,
            updated_count=updated_count,
            status="success",
            message=f"Successfully synced {synced_count} student(s)",
        )
