import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentRosterItemRead(BaseModel):
    id: uuid.UUID
    roll_number: Optional[str] = None
    name: str
    email: str
    enrolled_at: datetime
    status: str = "ACTIVE"

    model_config = ConfigDict(from_attributes=True)


class SingleStudentEnrollRequest(BaseModel):
    roll_number: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)

    @field_validator("roll_number")
    @classmethod
    def validate_roll(cls, v: str) -> str:
        s = v.strip().upper()
        if not s:
            raise ValueError("Roll number cannot be empty")
        return s

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Name cannot be empty")
        return s

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        s = v.strip().lower()
        if "@" not in s or "." not in s:
            raise ValueError("Invalid email format")
        return s


class CourseCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    instructor_id: Optional[uuid.UUID] = None

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Course code cannot be empty or whitespace only")
        if len(stripped) > 50:
            raise ValueError("Course code must not exceed 50 characters")
        return stripped

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Course name cannot be empty or whitespace only")
        if len(stripped) > 255:
            raise ValueError("Course name must not exceed 255 characters")
        return stripped


class CourseRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None
    instructor_id: uuid.UUID
    institution_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RosterRowError(BaseModel):
    row: int
    field: Optional[str] = None
    message: str = ""
    error: Optional[str] = None

    def model_post_init(self, __context) -> None:
        if not self.message and self.error:
            self.message = self.error
        elif not self.error and self.message:
            self.error = self.message


class RosterImportResult(BaseModel):
    imported_count: int
    enrolled_count: int
    status: str = "success"
    errors: Optional[List[RosterRowError]] = None


class ERPStudentPayload(BaseModel):
    roll_number: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[str] = None

    # Alternative ERP provider field mappings
    registration_no: Optional[str] = None
    student_name: Optional[str] = None
    email_id: Optional[str] = None
    prn: Optional[str] = None
    name: Optional[str] = None
    usn: Optional[str] = None

    model_config = ConfigDict(extra="allow")

    @field_validator("roll_number", mode="before")
    @classmethod
    def strip_roll_number(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            stripped = v.strip()
            return stripped or None
        return v

    @field_validator("full_name", mode="before")
    @classmethod
    def strip_full_name(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            stripped = v.strip()
            return stripped or None
        return v

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            stripped = v.strip().lower()
            return stripped or None
        return v


class ERPSyncRequest(BaseModel):
    provider: Optional[str] = "generic"
    source_type: Optional[str] = None
    students: Optional[List[ERPStudentPayload]] = None
    csv_data: Optional[str] = None
    count: Optional[int] = None

    model_config = ConfigDict(extra="allow")


class ERPSyncResult(BaseModel):
    synced_count: int
    enrolled_count: int
    updated_count: int
    status: str = "success"
    message: Optional[str] = None
    errors: Optional[List[RosterRowError]] = None

    model_config = ConfigDict(from_attributes=True)
