import enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UUID,
)
from sqlalchemy.orm import relationship
from app.db.base import Base


class TriageStatus(str, enum.Enum):
    PENDING = "PENDING"
    FLAGGED_UNREADABLE = "FLAGGED_UNREADABLE"
    READY = "READY"
    EVALUATED = "EVALUATED"


class Booklet(Base):
    __tablename__ = "booklets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    roll_number_detected = Column(String(50), nullable=True)
    original_pdf_s3_key = Column(String(512), nullable=False)
    page_count = Column(Integer, nullable=False)
    triage_status = Column(
        String(50),
        default=TriageStatus.PENDING.value,
        nullable=False,
    )
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    assessment = relationship("Assessment", back_populates="booklets")
    student = relationship("User", foreign_keys=[student_id])

    @property
    def student_name(self) -> str | None:
        return self.student.full_name if self.student else None

    __table_args__ = (
        CheckConstraint(
            "triage_status IN ('PENDING', 'FLAGGED_UNREADABLE', 'READY', 'EVALUATED')",
            name="ck_booklets_triage_status",
        ),
        CheckConstraint("page_count > 0", name="ck_booklets_page_count_positive"),
    )

    def __repr__(self) -> str:
        return (
            f"<Booklet(id={self.id}, assessment_id={self.assessment_id}, "
            f"student_id={self.student_id}, status='{self.triage_status}')>"
        )
