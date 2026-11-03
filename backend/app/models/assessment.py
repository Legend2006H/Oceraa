import enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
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
)
from sqlalchemy.orm import relationship
from app.db.base import Base


class AssessmentStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    INGESTING = "INGESTING"
    GRADING = "GRADING"
    REVIEW_READY = "REVIEW_READY"
    PUBLISHED = "PUBLISHED"


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    teacher_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    total_marks = Column(Numeric(5, 2), nullable=False)
    status = Column(String(50), default=AssessmentStatus.DRAFT.value, nullable=False)
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    course = relationship("Course", back_populates="assessments")
    teacher = relationship("User", back_populates="created_assessments", foreign_keys=[teacher_id])
    questions = relationship(
        "Question",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="Question.question_number",
    )
    booklets = relationship(
        "Booklet",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="Booklet.created_at",
    )

    @property
    def institution_id(self):
        return self.course.institution_id if self.course else None

    __table_args__ = (
        CheckConstraint("total_marks > 0", name="ck_assessments_total_marks_positive"),
        CheckConstraint(
            "status IN ('DRAFT', 'INGESTING', 'GRADING', 'REVIEW_READY', 'PUBLISHED')",
            name="ck_assessments_status",
        ),
    )

    def __repr__(self) -> str:
        return f"<Assessment(id={self.id}, title='{self.title}', total_marks={self.total_marks})>"


class Question(Base):
    __tablename__ = "questions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_number = Column(Integer, nullable=False)
    max_marks = Column(Numeric(5, 2), nullable=False)
    co_tag = Column(String(20), nullable=False)
    blooms_level = Column(String(20), nullable=False)
    text_prompt = Column(Text, nullable=True)

    assessment = relationship("Assessment", back_populates="questions")
    rubric_criteria = relationship(
        "RubricCriteria",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="RubricCriteria.criterion_order",
    )

    __table_args__ = (
        UniqueConstraint("assessment_id", "question_number", name="uq_assessment_question_number"),
        CheckConstraint("question_number > 0", name="ck_questions_question_number_positive"),
        CheckConstraint("max_marks > 0", name="ck_questions_max_marks_positive"),
        CheckConstraint(
            "blooms_level IN ('L1', 'L2', 'L3', 'L4', 'L5', 'L6')",
            name="ck_questions_blooms_level",
        ),
        CheckConstraint(
            "co_tag IN ('CO1', 'CO2', 'CO3', 'CO4', 'CO5', 'CO6')",
            name="ck_questions_co_tag",
        ),
    )

    def __repr__(self) -> str:
        return f"<Question(id={self.id}, assessment_id={self.assessment_id}, question_number={self.question_number})>"


class RubricCriteria(Base):
    __tablename__ = "rubric_criteria"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id = Column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion_order = Column(Integer, nullable=False)
    description = Column(Text, nullable=False)
    marks = Column(Numeric(5, 2), nullable=False)
    accepted_alternatives = Column(Text, nullable=True)

    question = relationship("Question", back_populates="rubric_criteria")

    __table_args__ = (
        UniqueConstraint("question_id", "criterion_order", name="uq_question_criterion_order"),
        CheckConstraint("criterion_order > 0", name="ck_rubric_criteria_criterion_order_positive"),
        CheckConstraint("marks > 0", name="ck_rubric_criteria_marks_positive"),
    )

    def __repr__(self) -> str:
        return f"<RubricCriteria(id={self.id}, question_id={self.question_id}, order={self.criterion_order}, marks={self.marks})>"
