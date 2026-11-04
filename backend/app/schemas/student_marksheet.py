from datetime import datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.inquiry import StudentInquirySummary


class StudentApprovedMarkRead(BaseModel):
    id: uuid.UUID
    booklet_id: uuid.UUID
    question_id: uuid.UUID
    final_score: Decimal
    teacher_feedback: Optional[str] = None
    approved_at: datetime
    evaluator_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StudentQuestionMark(BaseModel):
    question_id: uuid.UUID
    question_number: int
    max_marks: Decimal
    co_tag: str
    blooms_level: str
    text_prompt: Optional[str] = None
    approved_mark: Optional[StudentApprovedMarkRead] = None
    inquiry: Optional[StudentInquirySummary] = None

    model_config = ConfigDict(from_attributes=True)


class StudentBookletDetailRead(BaseModel):
    id: uuid.UUID
    assessment_id: uuid.UUID
    page_count: int
    presigned_pdf_url: str
    triage_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentAssessmentSummaryRead(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    title: str
    total_marks: Decimal
    status: str
    published_at: Optional[datetime] = None
    total_obtained_marks: Decimal
    percentage: Decimal

    model_config = ConfigDict(from_attributes=True)


class StudentInfoRead(BaseModel):
    id: uuid.UUID
    full_name: str
    roll_number: Optional[str] = None
    email: str

    model_config = ConfigDict(from_attributes=True)


class StudentMarksheetResponse(BaseModel):
    booklet: StudentBookletDetailRead
    assessment: StudentAssessmentSummaryRead
    student: StudentInfoRead
    questions: List[StudentQuestionMark] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class StudentEnrolledCourseRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None
    instructor_name: Optional[str] = None
    enrolled_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentAssessmentItemRead(BaseModel):
    id: uuid.UUID
    course_id: uuid.UUID
    course_code: Optional[str] = None
    title: str
    total_marks: Decimal
    status: str
    published_at: Optional[datetime] = None
    booklet_id: Optional[uuid.UUID] = None
    total_obtained_marks: Optional[Decimal] = None
    is_evaluated: bool = False

    model_config = ConfigDict(from_attributes=True)
