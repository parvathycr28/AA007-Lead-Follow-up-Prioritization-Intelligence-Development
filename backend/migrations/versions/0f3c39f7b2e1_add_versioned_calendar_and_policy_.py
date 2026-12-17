"""add versioned calendar and policy identifiers to obligations

Revision ID: 0f3c39f7b2e1
Revises: 586969c71b82
Create Date: 2026-12-17 15:58:23.002843

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0f3c39f7b2e1'
down_revision: Union[str, Sequence[str], None] = '586969c71b82'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "obligations",
        sa.Column("calendar_version", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "obligations",
        sa.Column("policy_id", sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("obligations", "policy_id")
    op.drop_column("obligations", "calendar_version")