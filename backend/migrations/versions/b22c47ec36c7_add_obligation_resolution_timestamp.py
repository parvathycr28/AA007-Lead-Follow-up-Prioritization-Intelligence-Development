
"""add obligation resolution timestamp

Revision ID: b22c47ec36c7
Revises: 0f3c39f7b2e1
Create Date: 2026-12-17 17:12:42.183871

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b22c47ec36c7"
down_revision: Union[str, Sequence[str], None] = "0f3c39f7b2e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the timestamp for completed obligations."""
    op.add_column(
        "obligations",
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Remove the obligation resolution timestamp."""
    op.drop_column("obligations", "resolved_at")