"""add stable source identity uniqueness

Revision ID: 586969c71b82
Revises: 52dac111ce84
Create Date: 2026-12-14 12:25:42.711242

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '586969c71b82'
down_revision: Union[str, Sequence[str], None] = '52dac111ce84'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "uq_scoped_leads_org_source_record_key",
        "scoped_leads",
        ["organization_id", "source_record_key"],
        unique=True,
        postgresql_where=sa.text("source_record_key IS NOT NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "uq_scoped_leads_org_source_record_key",
        table_name="scoped_leads",
    )
