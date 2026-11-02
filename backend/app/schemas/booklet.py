from datetime import datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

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


class BookletEvaluationResponse(BaseModel):
    booklet: BookletDetailRead
    assessment: AssessmentSummaryRead
    questions: List[QuestionRead] = Field(default_factory=list)
    segments: List[ExtractedSegmentRead] = Field(default_factory=list)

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
