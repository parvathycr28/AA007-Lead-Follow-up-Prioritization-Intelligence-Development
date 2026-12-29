"""make reviewed CRM mapping definitions immutable

Revision ID: b61e9d3a72c4
Revises: 8e4b2c91d6a0
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op


revision: str = "b61e9d3a72c4"
down_revision: Union[str, Sequence[str], None] = "8e4b2c91d6a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION prevent_reviewed_crm_mapping_definition_change()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF OLD.review_decision IS NOT NULL THEN
                IF NEW.review_decision IS NULL THEN
                    RAISE EXCEPTION
                        'A recorded CRM mapping review cannot be cleared'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.mapping_definition IS DISTINCT FROM OLD.mapping_definition
                   OR NEW.mapping_hash IS DISTINCT FROM OLD.mapping_hash
                THEN
                    RAISE EXCEPTION
                        'Reviewed CRM mapping definitions are immutable; create a new version'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_crm_mapping_reviewed_definition_immutable
        BEFORE UPDATE ON crm_field_mappings
        FOR EACH ROW
        EXECUTE FUNCTION prevent_reviewed_crm_mapping_definition_change();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_crm_mapping_reviewed_definition_immutable
        ON crm_field_mappings;
        """
    )
    op.execute(
        """
        DROP FUNCTION IF EXISTS prevent_reviewed_crm_mapping_definition_change();
        """
    )
