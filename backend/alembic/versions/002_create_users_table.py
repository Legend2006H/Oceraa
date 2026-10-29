"""create users table

Revision ID: 002_create_users_table
Revises: 001_create_institutions_table
Create Date: 2026-10-29 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "002_create_users_table"
down_revision: Union[str, None] = "001_create_institutions_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "institution_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("roll_number", sa.String(length=50), nullable=True),
        sa.Column("hashed_password", sa.String(length=255), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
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
            ["institution_id"],
            ["institutions.id"],
            name="fk_users_institution_id_institutions",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("institution_id", "email", name="uq_institution_email"),
        sa.UniqueConstraint("institution_id", "roll_number", name="uq_institution_roll"),
        sa.CheckConstraint(
            "role IN ('INSTITUTION_ADMIN', 'TEACHER', 'STUDENT')",
            name="ck_users_role",
        ),
    )
    op.create_index(
        "ix_users_institution_id",
        "users",
        ["institution_id"],
    )
    op.create_index(
        "ix_users_email",
        "users",
        ["email"],
    )


def downgrade() -> None:
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_institution_id", table_name="users")
    op.drop_table("users")
