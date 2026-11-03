import enum
import uuid
from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    UUID,
    event,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session, relationship
from sqlalchemy.types import JSON

from app.db.base import Base


class InquiryStatus(str, enum.Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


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


class ApprovedMark(Base):
    __tablename__ = "approved_marks"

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
    evaluator_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    final_score = Column(Numeric(5, 2), nullable=False)
    teacher_feedback = Column(Text, nullable=True)
    approved_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    booklet = relationship("Booklet", backref="approved_marks")
    question = relationship("Question", backref="approved_marks")
    evaluator = relationship("User", foreign_keys=[evaluator_id])
    revision_audits = relationship(
        "MarkRevisionAudit",
        back_populates="approved_mark",
        cascade="all, delete-orphan",
        order_by="MarkRevisionAudit.timestamp",
    )
    inquiries = relationship(
        "ReevaluationInquiry",
        back_populates="approved_mark",
        cascade="all, delete-orphan",
        order_by="ReevaluationInquiry.created_at",
    )

    __table_args__ = (
        UniqueConstraint("booklet_id", "question_id", name="uq_approved_marks_booklet_question"),
        CheckConstraint("final_score >= 0", name="ck_approved_marks_final_score_non_negative"),
    )

    def __repr__(self) -> str:
        return (
            f"<ApprovedMark(id={self.id}, booklet_id={self.booklet_id}, "
            f"question_id={self.question_id}, final_score={self.final_score})>"
        )


class MarkRevisionAudit(Base):
    __tablename__ = "mark_revision_audits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    approved_mark_id = Column(
        UUID(as_uuid=True),
        ForeignKey("approved_marks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    modifier_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    previous_score = Column(Numeric(5, 2), nullable=True)
    new_score = Column(Numeric(5, 2), nullable=False)
    change_reason = Column(String(255), nullable=False)
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    approved_mark = relationship("ApprovedMark", back_populates="revision_audits")
    modifier = relationship("User", foreign_keys=[modifier_id])

    _modifier_name = None

    @property
    def modifier_name(self) -> Optional[str]:
        if self._modifier_name is not None:
            return self._modifier_name
        return self.modifier.full_name if self.modifier else None

    @modifier_name.setter
    def modifier_name(self, value: Optional[str]):
        self._modifier_name = value

    @property
    def question_id(self) -> Optional[uuid.UUID]:
        return self.approved_mark.question_id if self.approved_mark else None

    __table_args__ = (
        CheckConstraint("new_score >= 0", name="ck_mark_revision_audits_new_score_non_negative"),
    )

    def __repr__(self) -> str:
        return (
            f"<MarkRevisionAudit(id={self.id}, approved_mark_id={self.approved_mark_id}, "
            f"previous={self.previous_score}, new={self.new_score})>"
        )


@event.listens_for(MarkRevisionAudit, "before_update")
def block_audit_update(mapper, connection, target):
    raise ValueError("mark_revision_audits is strictly append-only; update operations are denied.")


@event.listens_for(MarkRevisionAudit, "before_delete")
def block_audit_delete(mapper, connection, target):
    raise ValueError("mark_revision_audits is strictly append-only; delete operations are denied.")


class ReevaluationInquiry(Base):
    __tablename__ = "reevaluation_inquiries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    approved_mark_id = Column(
        UUID(as_uuid=True),
        ForeignKey("approved_marks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_note = Column(String(300), nullable=False)
    status = Column(String(50), default=InquiryStatus.OPEN.value, nullable=False)
    teacher_response = Column(Text, nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    approved_mark = relationship("ApprovedMark", back_populates="inquiries")
    student = relationship("User", foreign_keys=[student_id])

    __table_args__ = (
        UniqueConstraint("approved_mark_id", name="uq_reevaluation_inquiries_approved_mark"),
        CheckConstraint(
            "status IN ('OPEN', 'RESOLVED', 'DISMISSED')",
            name="ck_reevaluation_inquiries_status",
        ),
        CheckConstraint(
            "length(student_note) >= 1 AND length(student_note) <= 300",
            name="ck_reevaluation_inquiries_student_note_length",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<ReevaluationInquiry(id={self.id}, mark_id={self.approved_mark_id}, "
            f"student_id={self.student_id}, status={self.status})>"
        )
