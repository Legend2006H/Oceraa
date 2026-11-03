"""create student_otps table

Revision ID: 008_create_student_otps_table
Revises: 007_create_approved_marks_and_mark_revision_audits
Create Date: 2026-11-03 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "008_create_student_otps_table"
down_revision: Union[str, None] = "007_create_approved_marks_and_mark_revision_audits"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_otps",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("otp_code", sa.String(length=10), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["users.id"],
            name="fk_student_otps_student_id_users",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_student_otps_student_id", "student_otps", ["student_id"])
    op.create_index("ix_student_otps_email", "student_otps", ["email"])


def downgrade() -> None:
    op.drop_index("ix_student_otps_email", table_name="student_otps")
    op.drop_index("ix_student_otps_student_id", table_name="student_otps")
    op.drop_table("student_otps")
