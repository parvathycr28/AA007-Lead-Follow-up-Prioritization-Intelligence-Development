"""add scoped lead row version

Revision ID: 007c520ee5cc
Revises: 65f3b8d49bfe
Create Date: 2026-11-26 05:56:02.295107

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '007c520ee5cc'
down_revision: Union[str, Sequence[str], None] = '65f3b8d49bfe'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    """Upgrade schema."""

    op.add_column(
        "scoped_leads",
        sa.Column(
            "row_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
    )

    op.create_check_constraint(
        "ck_scoped_leads_positive_row_version",
        "scoped_leads",
        "row_version >= 1",
    )

    op.alter_column(
        "scoped_leads",
        "row_version",
        server_default=None,
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_constraint(
        "ck_scoped_leads_positive_row_version",
        "scoped_leads",
        type_="check",
    )

    op.drop_column("scoped_leads", "row_version")