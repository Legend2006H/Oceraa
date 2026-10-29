"""create assessments questions rubrics tables

Revision ID: 004_create_assessments_questions_rubrics_tables
Revises: 003_create_courses_and_enrollments_tables
Create Date: 2026-10-29 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "004_create_assessments_questions_rubrics_tables"
down_revision: Union[str, None] = "003_create_courses_and_enrollments_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create assessments table
    op.create_table(
        "assessments",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "course_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "teacher_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("total_marks", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "status",
            sa.String(length=50),
            server_default="DRAFT",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_assessments_course_id_courses",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"],
            ["users.id"],
            name="fk_assessments_teacher_id_users",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("total_marks > 0", name="ck_assessments_total_marks_positive"),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'INGESTING', 'GRADING', 'REVIEW_READY', 'PUBLISHED')",
            name="ck_assessments_status",
        ),
    )
    op.create_index("ix_assessments_course_id", "assessments", ["course_id"])
    op.create_index("ix_assessments_teacher_id", "assessments", ["teacher_id"])

    # 2. Create questions table
    op.create_table(
        "questions",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "assessment_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("question_number", sa.Integer(), nullable=False),
        sa.Column("max_marks", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("co_tag", sa.String(length=20), nullable=False),
        sa.Column("blooms_level", sa.String(length=20), nullable=False),
        sa.Column("text_prompt", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["assessments.id"],
            name="fk_questions_assessment_id_assessments",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("assessment_id", "question_number", name="uq_assessment_question_number"),
        sa.CheckConstraint("question_number > 0", name="ck_questions_question_number_positive"),
        sa.CheckConstraint("max_marks > 0", name="ck_questions_max_marks_positive"),
        sa.CheckConstraint(
            "blooms_level IN ('L1', 'L2', 'L3', 'L4', 'L5', 'L6')",
            name="ck_questions_blooms_level",
        ),
        sa.CheckConstraint(
            "co_tag IN ('CO1', 'CO2', 'CO3', 'CO4', 'CO5', 'CO6')",
            name="ck_questions_co_tag",
        ),
    )
    op.create_index("ix_questions_assessment_id", "questions", ["assessment_id"])

    # 3. Create rubric_criteria table
    op.create_table(
        "rubric_criteria",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("criterion_order", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("marks", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("accepted_alternatives", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
            name="fk_rubric_criteria_question_id_questions",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("question_id", "criterion_order", name="uq_question_criterion_order"),
        sa.CheckConstraint("criterion_order > 0", name="ck_rubric_criteria_criterion_order_positive"),
        sa.CheckConstraint("marks > 0", name="ck_rubric_criteria_marks_positive"),
    )
    op.create_index("ix_rubric_criteria_question_id", "rubric_criteria", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_rubric_criteria_question_id", table_name="rubric_criteria")
    op.drop_table("rubric_criteria")

    op.drop_index("ix_questions_assessment_id", table_name="questions")
    op.drop_table("questions")

    op.drop_index("ix_assessments_teacher_id", table_name="assessments")
    op.drop_index("ix_assessments_course_id", table_name="assessments")
    op.drop_table("assessments")
