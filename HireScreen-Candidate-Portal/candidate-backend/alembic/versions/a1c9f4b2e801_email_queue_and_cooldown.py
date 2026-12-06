"""email queue table and 3-month reapplication cooldown index

Revision ID: a1c9f4b2e801
Revises: 947689507b2c
Create Date: 2026-12-05 23:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1c9f4b2e801"
down_revision: Union[str, Sequence[str], None] = "947689507b2c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop permanent one-application constraint and add persistent email_outbox table."""
    with op.batch_alter_table("applications", schema=None) as batch_op:
        batch_op.drop_constraint("one_application_per_job", type_="unique")
        batch_op.create_index("ix_applications_account_job", ["account_id", "job_id", "created_at"], unique=False)

    op.create_table(
        "email_outbox",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("to_email", sa.String(length=254), nullable=False),
        sa.Column("subject", sa.String(length=240), nullable=False),
        sa.Column("text_body", sa.Text(), nullable=False),
        sa.Column("html_body", sa.Text(), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=False),
        sa.Column("locked_until", sa.DateTime(), nullable=True),
        sa.Column("locked_by", sa.String(length=80), nullable=True),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("email_outbox", schema=None) as batch_op:
        batch_op.create_index("ix_email_outbox_idempotency_key", ["idempotency_key"], unique=True)
        batch_op.create_index("ix_email_outbox_application_id", ["application_id"], unique=False)
        batch_op.create_index("ix_email_outbox_kind", ["kind"], unique=False)
        batch_op.create_index("ix_email_outbox_state", ["state"], unique=False)
        batch_op.create_index("ix_email_outbox_next_attempt_at", ["next_attempt_at"], unique=False)
        batch_op.create_index("ix_email_outbox_due", ["state", "next_attempt_at", "priority"], unique=False)


def downgrade() -> None:
    """Remove email_outbox and restore permanent unique constraint on applications."""
    with op.batch_alter_table("email_outbox", schema=None) as batch_op:
        batch_op.drop_index("ix_email_outbox_due")
        batch_op.drop_index("ix_email_outbox_next_attempt_at")
        batch_op.drop_index("ix_email_outbox_state")
        batch_op.drop_index("ix_email_outbox_kind")
        batch_op.drop_index("ix_email_outbox_application_id")
        batch_op.drop_index("ix_email_outbox_idempotency_key")
    op.drop_table("email_outbox")

    with op.batch_alter_table("applications", schema=None) as batch_op:
        batch_op.drop_index("ix_applications_account_job")
        batch_op.create_unique_constraint("one_application_per_job", ["account_id", "job_id"])
