"""persist CRM mapping review state

Revision ID: c093f4086dd4
Revises: fe0a7fa19b3a
Create Date: 2026-12-29 15:44:21.551301

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c093f4086dd4'
down_revision: Union[str, Sequence[str], None] = 'fe0a7fa19b3a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "crm_field_mappings",
        sa.Column("review_decision", sa.String(length=10), nullable=True),
    )
    op.add_column(
        "crm_field_mappings",
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "crm_field_mappings",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "crm_field_mappings",
        sa.Column("review_notes", sa.String(length=1000), nullable=True),
    )
    op.create_foreign_key(
        "fk_crm_field_mappings_reviewer_organization",
        "crm_field_mappings",
        "app_users",
        ["reviewed_by_user_id", "organization_id"],
        ["id", "organization_id"],
    )
    op.create_check_constraint(
        "ck_crm_field_mappings_review_state",
        "crm_field_mappings",
        "(review_decision IS NULL AND reviewed_by_user_id IS NULL AND reviewed_at IS NULL AND review_notes IS NULL) "
        "OR (review_decision IS NOT NULL AND review_decision IN ('accept', 'reject') "
        "AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "ck_crm_field_mappings_review_state",
        "crm_field_mappings",
        type_="check",
    )
    op.drop_constraint(
        "fk_crm_field_mappings_reviewer_organization",
        "crm_field_mappings",
        type_="foreignkey",
    )
    op.drop_column("crm_field_mappings", "review_notes")
    op.drop_column("crm_field_mappings", "reviewed_at")
    op.drop_column("crm_field_mappings", "reviewed_by_user_id")
    op.drop_column("crm_field_mappings", "review_decision")
