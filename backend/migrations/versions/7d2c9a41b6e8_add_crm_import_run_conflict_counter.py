"""add CRM import-run conflict counter

Revision ID: 7d2c9a41b6e8
Revises: a3d5142815a7
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7d2c9a41b6e8"
down_revision: Union[str, None] = "a3d5142815a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_crm_import_runs_nonnegative_counts",
        "crm_import_runs",
        type_="check",
    )
    op.add_column(
        "crm_import_runs",
        sa.Column(
            "records_conflicts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.alter_column(
        "crm_import_runs",
        "records_conflicts",
        server_default=None,
    )
    op.create_check_constraint(
        "ck_crm_import_runs_nonnegative_counts",
        "crm_import_runs",
        "records_received >= 0 AND records_processed >= 0 "
        "AND records_rejected >= 0 AND records_conflicts >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_crm_import_runs_nonnegative_counts",
        "crm_import_runs",
        type_="check",
    )
    op.drop_column("crm_import_runs", "records_conflicts")
    op.create_check_constraint(
        "ck_crm_import_runs_nonnegative_counts",
        "crm_import_runs",
        "records_received >= 0 AND records_processed >= 0 "
        "AND records_rejected >= 0",
    )
