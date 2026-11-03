import enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    UUID,
)
from sqlalchemy.orm import relationship
from app.db.base import Base


class UserRole(str, enum.Enum):
    INSTITUTION_ADMIN = "INSTITUTION_ADMIN"
    TEACHER = "TEACHER"
    STUDENT = "STUDENT"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email = Column(String(255), nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)
    roll_number = Column(String(50), nullable=True)
    hashed_password = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    institution = relationship("Institution", back_populates="users")
    taught_courses = relationship("Course", back_populates="instructor", foreign_keys="Course.instructor_id")
    enrollments = relationship("Enrollment", back_populates="student", foreign_keys="Enrollment.student_id")
    created_assessments = relationship("Assessment", back_populates="teacher", foreign_keys="Assessment.teacher_id")
    otps = relationship("StudentOTP", back_populates="student", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("institution_id", "email", name="uq_institution_email"),
        UniqueConstraint("institution_id", "roll_number", name="uq_institution_roll"),
        CheckConstraint(
            "role IN ('INSTITUTION_ADMIN', 'TEACHER', 'STUDENT')",
            name="ck_users_role",
        ),
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"
