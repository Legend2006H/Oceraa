import enum
import uuid
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class DifficultyCategory(str, enum.Enum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    NOT_EVALUATED = "NOT_EVALUATED"


class DeductionThemeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    criterion_id: Optional[uuid.UUID] = None
    criterion_description: str
    affected_student_count: int
    cohort_percentage: float
    average_mark_loss: float
    sanitized_reason_summary: str


class QuestionAnalyticsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    question_id: uuid.UUID
    question_number: int
    max_marks: float
    co_tag: str
    blooms_level: str
    average_score: float
    difficulty_index: float
    difficulty_category: DifficultyCategory
    deduction_rate: float
    deduction_themes: List[DeductionThemeRead] = Field(default_factory=list)


class CohortAlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    severity: str = "WARNING"
    question_number: int
    criterion_description: Optional[str] = None
    cohort_percentage: float
    message: str


class AssessmentAnalyticsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assessment_id: uuid.UUID
    assessment_title: str
    course_id: Optional[uuid.UUID] = None
    course_code: Optional[str] = None
    total_marks: float
    total_students_evaluated: int
    average_score: float
    difficulty_category: DifficultyCategory
    questions: List[QuestionAnalyticsRead] = Field(default_factory=list)
    cohort_alerts: List[CohortAlertRead] = Field(default_factory=list)
