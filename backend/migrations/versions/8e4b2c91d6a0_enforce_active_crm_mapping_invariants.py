"""enforce active CRM mapping invariants

Revision ID: 8e4b2c91d6a0
Revises: 7d2c9a41b6e8
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8e4b2c91d6a0"
down_revision: Union[str, Sequence[str], None] = "7d2c9a41b6e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_crm_field_mappings_active_requires_acceptance",
        "crm_field_mappings",
        "status != 'active' OR (review_decision = 'accept' "
        "AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
    )
    op.create_index(
        "uq_crm_field_mappings_one_active_per_connection",
        "crm_field_mappings",
        ["connection_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_crm_field_mappings_one_active_per_connection",
        table_name="crm_field_mappings",
    )
    op.drop_constraint(
        "ck_crm_field_mappings_active_requires_acceptance",
        "crm_field_mappings",
        type_="check",
    )
