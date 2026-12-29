"""protect reviewed CRM mapping identity

Revision ID: 720e1dc2c510
Revises: b61e9d3a72c4
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op


revision: str = "720e1dc2c510"
down_revision: Union[str, Sequence[str], None] = "b61e9d3a72c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_reviewed_crm_mapping_definition_change()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
               OR NEW.organization_id IS DISTINCT FROM OLD.organization_id
               OR NEW.team_id IS DISTINCT FROM OLD.team_id
               OR NEW.connection_id IS DISTINCT FROM OLD.connection_id
               OR NEW.version IS DISTINCT FROM OLD.version
               OR NEW.created_by_user_id IS DISTINCT FROM OLD.created_by_user_id
               OR NEW.created_at IS DISTINCT FROM OLD.created_at
            THEN
                RAISE EXCEPTION
                    'CRM mapping identity, scope, version, and creator are immutable'
                    USING ERRCODE = 'check_violation';
            END IF;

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


def downgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_reviewed_crm_mapping_definition_change()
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
