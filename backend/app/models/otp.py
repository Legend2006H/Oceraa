import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UUID,
)
from sqlalchemy.orm import relationship
from app.db.base import Base


class StudentOTP(Base):
    __tablename__ = "student_otps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email = Column(String(255), nullable=False, index=True)
    otp_code = Column(String(10), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    student = relationship("User", back_populates="otps")

    def __repr__(self) -> str:
        return (
            f"<StudentOTP(id={self.id}, student_id={self.student_id}, "
            f"email='{self.email}', attempts={self.attempts}, is_used={self.is_used})>"
        )
