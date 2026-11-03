from datetime import datetime
from decimal import Decimal
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator


class InquiryCreate(BaseModel):
    approved_mark_id: uuid.UUID
    student_note: str = Field(..., max_length=300)

    @field_validator("student_note")
    @classmethod
    def validate_student_note(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("note cannot be empty")
        if len(v) > 300:
            raise ValueError("note cannot exceed 300 characters")
        return v


class InquiryAcceptRequest(BaseModel):
    new_score: Decimal = Field(..., ge=0)
    teacher_response: Optional[str] = None


class InquiryDismissRequest(BaseModel):
    teacher_response: str = Field(..., min_length=1)

    @field_validator("teacher_response")
    @classmethod
    def validate_teacher_response(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("explanation note cannot be empty")
        return v


class StudentInquirySummary(BaseModel):
    id: uuid.UUID
    status: str
    student_note: str
    teacher_response: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class InquiryRead(BaseModel):
    id: uuid.UUID
    approved_mark_id: uuid.UUID
    student_id: uuid.UUID
    student_note: str
    status: str
    teacher_response: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime

    # Student metadata
    student_name: Optional[str] = None
    student_roll_number: Optional[str] = None
    student_email: Optional[str] = None

    # Question metadata
    question_id: Optional[uuid.UUID] = None
    question_number: Optional[int] = None
    max_marks: Optional[Decimal] = None
    current_score: Optional[Decimal] = None
    teacher_feedback: Optional[str] = None

    # Assessment metadata
    assessment_id: Optional[uuid.UUID] = None
    assessment_title: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
