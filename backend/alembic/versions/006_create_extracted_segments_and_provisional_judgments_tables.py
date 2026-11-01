"""create extracted_segments and provisional_judgments tables

Revision ID: 006_create_extracted_segments_and_provisional_judgments_tables
Revises: 005_create_booklets_table
Create Date: 2026-11-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "006_create_extracted_segments_and_provisional_judgments_tables"
down_revision: Union[str, None] = "005_create_booklets_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "extracted_segments",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "booklet_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column(
            "bounding_box",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column(
            "diagram_detected",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("ocr_confidence", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["booklet_id"],
            ["booklets.id"],
            name="fk_extracted_segments_booklet_id_booklets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
            name="fk_extracted_segments_question_id_questions",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_extracted_segments_booklet_id", "extracted_segments", ["booklet_id"])
    op.create_index("ix_extracted_segments_question_id", "extracted_segments", ["question_id"])

    op.create_table(
        "provisional_judgments",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "segment_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column(
            "criterion_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("suggested_marks", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("confidence_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column(
            "requires_manual_review",
            sa.Boolean(),
            server_default=sa.text("false"),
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
            ["segment_id"],
            ["extracted_segments.id"],
            name="fk_provisional_judgments_segment_id_extracted_segments",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["criterion_id"],
            ["rubric_criteria.id"],
            name="fk_provisional_judgments_criterion_id_rubric_criteria",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_provisional_judgments_segment_id", "provisional_judgments", ["segment_id"])
    op.create_index("ix_provisional_judgments_criterion_id", "provisional_judgments", ["criterion_id"])


def downgrade() -> None:
    op.drop_index("ix_provisional_judgments_criterion_id", table_name="provisional_judgments")
    op.drop_index("ix_provisional_judgments_segment_id", table_name="provisional_judgments")
    op.drop_table("provisional_judgments")
    op.drop_index("ix_extracted_segments_question_id", table_name="extracted_segments")
    op.drop_index("ix_extracted_segments_booklet_id", table_name="extracted_segments")
    op.drop_table("extracted_segments")
