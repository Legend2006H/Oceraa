"""create booklets table

Revision ID: 005_create_booklets_table
Revises: 004_create_assessments_questions_rubrics_tables
Create Date: 2026-10-31 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "005_create_booklets_table"
down_revision: Union[str, None] = "004_create_assessments_questions_rubrics_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "booklets",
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
        sa.Column(
            "student_id",
            sa.UUID(),
            nullable=True,
        ),
        sa.Column("roll_number_detected", sa.String(length=50), nullable=True),
        sa.Column("original_pdf_s3_key", sa.String(length=512), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column(
            "triage_status",
            sa.String(length=50),
            server_default="PENDING",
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
            ["assessment_id"],
            ["assessments.id"],
            name="fk_booklets_assessment_id_assessments",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["users.id"],
            name="fk_booklets_student_id_users",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "triage_status IN ('PENDING', 'FLAGGED_UNREADABLE', 'READY', 'EVALUATED')",
            name="ck_booklets_triage_status",
        ),
        sa.CheckConstraint("page_count > 0", name="ck_booklets_page_count_positive"),
    )
    op.create_index("ix_booklets_assessment_id", "booklets", ["assessment_id"])
    op.create_index("ix_booklets_student_id", "booklets", ["student_id"])


def downgrade() -> None:
    op.drop_index("ix_booklets_student_id", table_name="booklets")
    op.drop_index("ix_booklets_assessment_id", table_name="booklets")
    op.drop_table("booklets")
