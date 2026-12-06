"""add application resume_data

Revision ID: c3e5f912b401
Revises: b2d4e810a903
Create Date: 2026-12-06 11:54:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c3e5f912b401"
down_revision: Union[str, None] = "b2d4e810a903"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("resume_data", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("applications", "resume_data")
