from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Union
import uuid
from pydantic import BaseModel, ConfigDict, Field, model_validator


class CriterionEvaluationResult(BaseModel):
    """Structured criterion judgment returned by LLM or manual fallback."""
    criterion_id: uuid.UUID
    awarded_marks: Decimal = Field(..., ge=0)
    confidence: Decimal = Field(default=Decimal("1.0"), ge=0, le=1)
    evidence_quote: str = ""
    reasoning: str = ""
    requires_manual_review: bool = False

    model_config = ConfigDict(from_attributes=True)


class LLMEvaluationResponse(BaseModel):
    """Root model response envelope containing all evaluated criteria."""
    provisional_judgments: List[CriterionEvaluationResult] = Field(default_factory=list)


class ChunkEvaluationPayload(BaseModel):
    """Input payload for evaluating a single question chunk."""
    booklet_id: uuid.UUID
    question_id: uuid.UUID
    page_number: int = 1
    bounding_box: Optional[Dict[str, Any]] = None
    extracted_text: Optional[str] = None
    diagram_detected: bool = False
    ocr_confidence: Optional[Decimal] = None
    image_crops: Optional[List[Union[str, bytes]]] = None
    image_crop: Optional[Union[str, bytes]] = None
    pii_regions: Optional[List[Dict[str, float]]] = None
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    student_email: Optional[str] = None
    student_id: Optional[uuid.UUID] = None
    student_metadata: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)


class ProvisionalJudgmentRead(BaseModel):
    """Read schema for internal AI provisional judgment."""
    id: uuid.UUID
    segment_id: uuid.UUID
    criterion_id: uuid.UUID
    suggested_marks: Decimal
    confidence_score: Decimal
    evidence_text: str
    reasoning: str
    requires_manual_review: bool
    created_at: datetime
    awarded_marks: Optional[Decimal] = None
    confidence: Optional[Decimal] = None
    evidence_quote: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def populate_evaluation_aliases(self) -> "ProvisionalJudgmentRead":
        if self.awarded_marks is None:
            self.awarded_marks = self.suggested_marks
        if self.confidence is None:
            self.confidence = self.confidence_score
        if self.evidence_quote is None:
            self.evidence_quote = self.evidence_text
        return self


class ExtractedSegmentRead(BaseModel):
    """Read schema for persisted student answer extracted segment."""
    id: uuid.UUID
    booklet_id: uuid.UUID
    question_id: uuid.UUID
    page_number: int
    bounding_box: Optional[Dict[str, Any]] = None
    extracted_text: Optional[str] = None
    diagram_detected: bool = False
    ocr_confidence: Optional[Decimal] = None
    created_at: datetime
    provisional_judgments: List[ProvisionalJudgmentRead] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
