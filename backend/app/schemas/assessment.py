import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.assessment import AssessmentStatus


class BloomsLevel(str, enum.Enum):
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"
    L5 = "L5"
    L6 = "L6"


class CourseOutcomeTag(str, enum.Enum):
    CO1 = "CO1"
    CO2 = "CO2"
    CO3 = "CO3"
    CO4 = "CO4"
    CO5 = "CO5"
    CO6 = "CO6"


class RubricCriteriaCreate(BaseModel):
    criterion_order: int = Field(..., ge=1)
    description: str = Field(..., min_length=1)
    marks: Decimal = Field(
        ...,
        gt=0,
        le=Decimal("999.99"),
        max_digits=5,
        decimal_places=2,
    )
    accepted_alternatives: Optional[str] = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Criterion description cannot be empty or whitespace only")
        return stripped


class RubricCriteriaRead(BaseModel):
    id: uuid.UUID
    question_id: uuid.UUID
    criterion_order: int
    description: str
    marks: Decimal
    accepted_alternatives: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class QuestionCreate(BaseModel):
    question_number: int = Field(..., ge=1)
    max_marks: Decimal = Field(
        ...,
        gt=0,
        le=Decimal("999.99"),
        max_digits=5,
        decimal_places=2,
    )
    co_tag: CourseOutcomeTag
    blooms_level: BloomsLevel
    text_prompt: Optional[str] = None
    rubric_criteria: List[RubricCriteriaCreate] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_question(self) -> "QuestionCreate":
        if not self.rubric_criteria:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Question must contain at least one rubric criterion",
            )

        seen_orders = set()
        for c in self.rubric_criteria:
            if c.criterion_order in seen_orders:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Duplicate criterion order: {c.criterion_order}",
                )
            seen_orders.add(c.criterion_order)

        criteria_marks_sum = sum(Decimal(str(c.marks)) for c in self.rubric_criteria)
        if criteria_marks_sum != Decimal(str(self.max_marks)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Criteria marks sum ({criteria_marks_sum}) does not match Question {self.question_number} max marks ({self.max_marks})",
            )
        return self


class QuestionRead(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    question_number: int
    max_marks: Decimal
    co_tag: CourseOutcomeTag
    blooms_level: BloomsLevel
    text_prompt: Optional[str] = None
    rubric_criteria: List[RubricCriteriaRead] = []

    model_config = ConfigDict(from_attributes=True)


class AssessmentCreate(BaseModel):
    course_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=255)
    total_marks: Decimal = Field(
        ...,
        gt=0,
        le=Decimal("999.99"),
        max_digits=5,
        decimal_places=2,
    )
    questions: List[QuestionCreate] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Assessment title cannot be empty or whitespace only")
        return stripped

    @model_validator(mode="after")
    def validate_assessment(self) -> "AssessmentCreate":
        if not self.questions:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Assessment must contain at least one question",
            )

        seen_q_nums = set()
        for q in self.questions:
            if q.question_number in seen_q_nums:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Duplicate question number: {q.question_number}",
                )
            seen_q_nums.add(q.question_number)

        sum_q = sum(Decimal(str(q.max_marks)) for q in self.questions)
        if Decimal(str(self.total_marks)) != sum_q:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Total marks ({self.total_marks}) does not match sum of question marks ({sum_q})",
            )
        return self


class AssessmentRead(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    teacher_id: uuid.UUID
    title: str
    total_marks: Decimal
    status: AssessmentStatus
    created_at: datetime
    questions: List[QuestionRead] = []

    model_config = ConfigDict(from_attributes=True)


class AssessmentBatchFinalizeResponse(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    course_id: uuid.UUID
    teacher_id: uuid.UUID
    title: str
    total_marks: Decimal
    status: AssessmentStatus
    total_booklets: int
    finalized_at: datetime
    message: str

    model_config = ConfigDict(from_attributes=True)


class AssessmentReportDeliveryResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    assessment_id: uuid.UUID
    total_recipients: int
    message: str

    model_config = ConfigDict(from_attributes=True)


