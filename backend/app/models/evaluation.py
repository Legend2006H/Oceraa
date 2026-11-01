import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    UUID,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.types import JSON

from app.db.base import Base


class ExtractedSegment(Base):
    __tablename__ = "extracted_segments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    booklet_id = Column(
        UUID(as_uuid=True),
        ForeignKey("booklets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = Column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number = Column(Integer, nullable=False)
    bounding_box = Column(JSON().with_variant(JSONB(), "postgresql"), nullable=True)
    extracted_text = Column(Text, nullable=True)
    diagram_detected = Column(Boolean, default=False, nullable=False)
    ocr_confidence = Column(Numeric(5, 2), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    booklet = relationship("Booklet", backref="extracted_segments")
    question = relationship("Question", backref="extracted_segments")
    provisional_judgments = relationship(
        "ProvisionalJudgment",
        back_populates="segment",
        cascade="all, delete-orphan",
        order_by="ProvisionalJudgment.created_at",
    )

    def __repr__(self) -> str:
        return (
            f"<ExtractedSegment(id={self.id}, booklet_id={self.booklet_id}, "
            f"question_id={self.question_id}, page={self.page_number})>"
        )


class ProvisionalJudgment(Base):
    __tablename__ = "provisional_judgments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    segment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("extracted_segments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion_id = Column(
        UUID(as_uuid=True),
        ForeignKey("rubric_criteria.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    suggested_marks = Column(Numeric(5, 2), nullable=False)
    confidence_score = Column(Numeric(5, 2), nullable=False)
    evidence_text = Column(Text, nullable=False)
    reasoning = Column(Text, nullable=False)
    requires_manual_review = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    segment = relationship("ExtractedSegment", back_populates="provisional_judgments")
    criterion = relationship("RubricCriteria")

    @property
    def awarded_marks(self):
        return self.suggested_marks

    @property
    def confidence(self):
        return self.confidence_score

    @property
    def evidence_quote(self):
        return self.evidence_text

    def __repr__(self) -> str:
        return (
            f"<ProvisionalJudgment(id={self.id}, criterion_id={self.criterion_id}, "
            f"marks={self.suggested_marks}, manual_review={self.requires_manual_review})>"
        )
