"""add CRM stewardship and freshness state

Revision ID: 1fa92b6acb76
Revises: c093f4086dd4
Create Date: 2026-12-29 16:52:42.608791

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1fa92b6acb76'
down_revision: Union[str, Sequence[str], None] = 'c093f4086dd4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "crm_connections",
        sa.Column("source_steward_user_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "crm_connections",
        sa.Column("freshness_sla_seconds", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_crm_connections_source_steward_user_id",
        "crm_connections",
        ["source_steward_user_id"],
    )
    op.create_foreign_key(
        "fk_crm_connections_steward_scope",
        "crm_connections",
        "app_users",
        ["source_steward_user_id", "organization_id", "team_id"],
        ["id", "organization_id", "team_id"],
    )
    op.create_check_constraint(
        "ck_crm_connections_positive_freshness_sla",
        "crm_connections",
        "freshness_sla_seconds IS NULL OR freshness_sla_seconds > 0",
    )
    op.add_column(
        "crm_checkpoints",
        sa.Column("last_successful_sync_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("crm_checkpoints", "last_successful_sync_at")
    op.drop_constraint(
        "ck_crm_connections_positive_freshness_sla",
        "crm_connections",
        type_="check",
    )
    op.drop_constraint(
        "fk_crm_connections_steward_scope",
        "crm_connections",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_crm_connections_source_steward_user_id",
        table_name="crm_connections",
    )
    op.drop_column("crm_connections", "freshness_sla_seconds")
    op.drop_column("crm_connections", "source_steward_user_id")
