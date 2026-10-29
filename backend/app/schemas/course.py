import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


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
