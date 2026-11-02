from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.assessment import QuestionRead
from app.schemas.evaluation import ExtractedSegmentRead


class BookletRead(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    student_id: Optional[uuid.UUID] = None
    roll_number_detected: Optional[str] = None
    original_pdf_s3_key: str
    page_count: int
    triage_status: str
    created_at: datetime
    student_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class BookletDetailRead(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    student_id: Optional[uuid.UUID] = None
    roll_number_detected: Optional[str] = None
    original_pdf_s3_key: str
    presigned_pdf_url: str
    page_count: int
    triage_status: str
    created_at: datetime
    student_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class AssessmentSummaryRead(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    total_marks: Decimal
    status: str

    model_config = ConfigDict(from_attributes=True)


class MarkRevisionAuditRead(BaseModel):
    id: uuid.UUID
    approved_mark_id: uuid.UUID
    question_id: Optional[uuid.UUID] = None
    modifier_id: uuid.UUID
    previous_score: Optional[Decimal] = None
    new_score: Decimal
    change_reason: str
    timestamp: datetime
    modifier_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ApprovedMarkRead(BaseModel):
    id: uuid.UUID
    booklet_id: uuid.UUID
    question_id: uuid.UUID
    evaluator_id: uuid.UUID
    final_score: Decimal
    teacher_feedback: Optional[str] = None
    approved_at: datetime
    evaluator_name: Optional[str] = None
    revision_audits: List[MarkRevisionAuditRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class MarkOverrideRequest(BaseModel):
    question_id: uuid.UUID
    score: Optional[Decimal] = None
    final_score: Optional[Decimal] = None
    criterion_id: Optional[uuid.UUID] = None
    change_reason: Optional[str] = Field(default="Manual teacher override", max_length=255)
    teacher_feedback: Optional[str] = None

    @model_validator(mode="after")
    def validate_score_present(self) -> "MarkOverrideRequest":
        if self.score is None and self.final_score is None:
            raise ValueError("Either score or final_score must be provided")
        if self.score is None:
            self.score = self.final_score
        elif self.final_score is None:
            self.final_score = self.score
        return self


class BookletApprovalRequest(BaseModel):
    change_reason: Optional[str] = Field(
        default="Single-key teacher booklet confirmation", max_length=255
    )
    force: Optional[bool] = False


class BookletEvaluationResponse(BaseModel):
    booklet: BookletDetailRead
    assessment: AssessmentSummaryRead
    questions: List[QuestionRead] = Field(default_factory=list)
    segments: List[ExtractedSegmentRead] = Field(default_factory=list)
    approved_marks: List[ApprovedMarkRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)



class BookletRealignRequest(BaseModel):
    student_id: uuid.UUID


class AssessmentTriageResponse(BaseModel):
    assessment_id: uuid.UUID
    total_booklets: int
    flagged_count: int
    ready_count: int
    booklets: List[BookletRead]
    items: List[BookletRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

    def __init__(self, **data):
        super().__init__(**data)
        if not self.items and self.booklets:
            self.items = list(self.booklets)


class JobProgressEvent(BaseModel):
    event: str
    job_id: uuid.UUID
    progress: float
    message: Optional[str] = None
    total_booklets: Optional[int] = None
    flagged_count: Optional[int] = None
    ready_count: Optional[int] = None
    error: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
