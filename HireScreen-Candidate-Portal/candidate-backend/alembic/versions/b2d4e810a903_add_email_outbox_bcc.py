"""add bcc_emails column to email_outbox

Revision ID: b2d4e810a903
Revises: a1c9f4b2e801
Create Date: 2026-12-05 23:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2d4e810a903"
down_revision: Union[str, Sequence[str], None] = "a1c9f4b2e801"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add optional bcc_emails column to email_outbox for interviewer copies."""
    with op.batch_alter_table("email_outbox", schema=None) as batch_op:
        batch_op.add_column(sa.Column("bcc_emails", sa.String(length=500), nullable=True))


def downgrade() -> None:
    """Remove bcc_emails column from email_outbox."""
    with op.batch_alter_table("email_outbox", schema=None) as batch_op:
        batch_op.drop_column("bcc_emails")
