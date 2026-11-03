"""create reevaluation_inquiries table and published_at on assessments

Revision ID: 009_create_reevaluation_inquiries_table
Revises: 008_create_student_otps_table
Create Date: 2026-11-03 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "009_create_reevaluation_inquiries_table"
down_revision: Union[str, None] = "008_create_student_otps_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add published_at column to assessments
    op.add_column(
        "assessments",
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 2. Create reevaluation_inquiries table
    op.create_table(
        "reevaluation_inquiries",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "approved_mark_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("student_note", sa.String(length=300), nullable=False),
        sa.Column(
            "status",
            sa.String(length=50),
            server_default="OPEN",
            nullable=False,
        ),
        sa.Column("teacher_response", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["approved_mark_id"],
            ["approved_marks.id"],
            name="fk_reevaluation_inquiries_approved_mark_id_approved_marks",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["users.id"],
            name="fk_reevaluation_inquiries_student_id_users",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "approved_mark_id",
            name="uq_reevaluation_inquiries_approved_mark",
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'RESOLVED', 'DISMISSED')",
            name="ck_reevaluation_inquiries_status",
        ),
        sa.CheckConstraint(
            "length(student_note) >= 1 AND length(student_note) <= 300",
            name="ck_reevaluation_inquiries_student_note_length",
        ),
    )

    op.create_index(
        "ix_reevaluation_inquiries_approved_mark_id",
        "reevaluation_inquiries",
        ["approved_mark_id"],
    )
    op.create_index(
        "ix_reevaluation_inquiries_student_id",
        "reevaluation_inquiries",
        ["student_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_reevaluation_inquiries_student_id",
        table_name="reevaluation_inquiries",
    )
    op.drop_index(
        "ix_reevaluation_inquiries_approved_mark_id",
        table_name="reevaluation_inquiries",
    )
    op.drop_table("reevaluation_inquiries")
    op.drop_column("assessments", "published_at")
