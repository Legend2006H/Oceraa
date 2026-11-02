"""create approved_marks and mark_revision_audits tables

Revision ID: 007_create_approved_marks_and_mark_revision_audits
Revises: 006_create_extracted_segments_and_provisional_judgments_tables
Create Date: 2026-11-02 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "007_create_approved_marks_and_mark_revision_audits"
down_revision: Union[str, None] = "006_create_extracted_segments_and_provisional_judgments_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "approved_marks",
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
        sa.Column(
            "evaluator_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("final_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("teacher_feedback", sa.Text(), nullable=True),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["booklet_id"],
            ["booklets.id"],
            name="fk_approved_marks_booklet_id_booklets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
            name="fk_approved_marks_question_id_questions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["evaluator_id"],
            ["users.id"],
            name="fk_approved_marks_evaluator_id_users",
        ),
        sa.UniqueConstraint("booklet_id", "question_id", name="uq_approved_marks_booklet_question"),
        sa.CheckConstraint("final_score >= 0", name="ck_approved_marks_final_score_non_negative"),
    )
    op.create_index("ix_approved_marks_booklet_id", "approved_marks", ["booklet_id"])
    op.create_index("ix_approved_marks_question_id", "approved_marks", ["question_id"])
    op.create_index("ix_approved_marks_evaluator_id", "approved_marks", ["evaluator_id"])

    op.create_table(
        "mark_revision_audits",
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
            "modifier_id",
            sa.UUID(),
            nullable=False,
        ),
        sa.Column("previous_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("new_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("change_reason", sa.String(length=255), nullable=False),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["approved_mark_id"],
            ["approved_marks.id"],
            name="fk_mark_revision_audits_approved_mark_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["modifier_id"],
            ["users.id"],
            name="fk_mark_revision_audits_modifier_id_users",
        ),
        sa.CheckConstraint("new_score >= 0", name="ck_mark_revision_audits_new_score_non_negative"),
    )
    op.create_index("ix_mark_revision_audits_approved_mark_id", "mark_revision_audits", ["approved_mark_id"])
    op.create_index("ix_mark_revision_audits_modifier_id", "mark_revision_audits", ["modifier_id"])

    bind = op.get_bind()
    if bind and bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION deny_mark_revision_audits_mutation()
            RETURNS TRIGGER AS $$
            BEGIN
                RAISE EXCEPTION 'mark_revision_audits is strictly append-only; update and delete operations are denied.';
            END;
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER trg_deny_audit_update_delete
            BEFORE UPDATE OR DELETE ON mark_revision_audits
            FOR EACH ROW
            EXECUTE FUNCTION deny_mark_revision_audits_mutation();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind and bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_deny_audit_update_delete ON mark_revision_audits;")
        op.execute("DROP FUNCTION IF EXISTS deny_mark_revision_audits_mutation;")

    op.drop_index("ix_mark_revision_audits_modifier_id", table_name="mark_revision_audits")
    op.drop_index("ix_mark_revision_audits_approved_mark_id", table_name="mark_revision_audits")
    op.drop_table("mark_revision_audits")

    op.drop_index("ix_approved_marks_evaluator_id", table_name="approved_marks")
    op.drop_index("ix_approved_marks_question_id", table_name="approved_marks")
    op.drop_index("ix_approved_marks_booklet_id", table_name="approved_marks")
    op.drop_table("approved_marks")
