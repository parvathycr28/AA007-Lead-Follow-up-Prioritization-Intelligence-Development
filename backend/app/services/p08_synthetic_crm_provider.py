"""Fixture-backed, read-only CRM provider for bounded P08 validation.

This adapter is deliberately not a production CRM integration. It supplies
deterministic fixture pages to the existing P08 ingestion service.
"""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.crm import CRMCheckpoint, CRMConnection
from app.db.models.identity import AppUser
from app.models.p08_api import (
    P08CRMPageIngestRequest,
    P08CRMPageRecord,
)
from app.services.p08_crm_service import P08CRMService


class SyntheticCRMProviderAdapter:
    PROVIDER_KEY = "simulated_test_adapter"

    @classmethod
    def ingest_next_page(
        cls,
        db: Session,
        user: AppUser,
        connection_id: UUID,
        mapping_id: UUID,
        stream_key: str,
        pages: list[dict],
    ):
        """Fetch the fixture page after the persisted cursor and ingest it.

        Each page has: page_key, records, and next_cursor_reference.
        The first page is selected when no checkpoint cursor exists.
        Subsequent pages are selected by matching the persisted cursor to
        the preceding page's next_cursor_reference.
        """
        P08CRMService._require_connection_manager(user)

        connection_query = select(CRMConnection).where(
            CRMConnection.id == connection_id,
            CRMConnection.organization_id == user.organization_id,
        )
        if user.role != "admin":
            connection_query = connection_query.where(
                CRMConnection.team_id == user.team_id
            )

        connection = db.scalar(connection_query)
        if connection is None:
            raise HTTPException(
                status_code=404,
                detail="CRM connection not found.",
            )

        if connection.provider_key != cls.PROVIDER_KEY:
            raise HTTPException(
                status_code=409,
                detail="Connection is not configured for the synthetic test adapter.",
            )

        if connection.status == "revoked":
            raise HTTPException(
                status_code=409,
                detail="Synthetic CRM credentials are revoked; retrieval is blocked.",
            )

        if (
            connection.status != "active"
            or not connection.credential_reference
        ):
            raise HTTPException(
                status_code=409,
                detail="Synthetic CRM connection is unavailable.",
            )

        checkpoint = db.scalar(
            select(CRMCheckpoint).where(
                CRMCheckpoint.connection_id == connection.id,
                CRMCheckpoint.organization_id == user.organization_id,
                CRMCheckpoint.team_id == connection.team_id,
                CRMCheckpoint.stream_key == stream_key,
            )
        )

        cursor_reference = (
            checkpoint.cursor_reference if checkpoint is not None else None
        )
        cursor_version = (
            checkpoint.cursor_version if checkpoint is not None else 0
        )

        if cursor_reference is None:
            # A non-zero version with no next cursor means the fixture stream
            # has reached its terminal page; never restart from page zero.
            if cursor_version > 0:
                return None
            page_index = 0
        else:
            previous_page_index = next(
                (
                    index
                    for index, page in enumerate(pages)
                    if page.get("next_cursor_reference") == cursor_reference
                ),
                None,
            )
            if previous_page_index is None:
                raise HTTPException(
                    status_code=409,
                    detail="Synthetic provider cursor cannot be reconciled to the fixture.",
                )
            page_index = previous_page_index + 1

        if page_index >= len(pages):
            return None

        page = pages[page_index]
        request = P08CRMPageIngestRequest(
            mapping_id=mapping_id,
            stream_key=stream_key,
            idempotency_key=f"synthetic:{stream_key}:{page['page_key']}",
            page_key=page["page_key"],
            expected_cursor_version=cursor_version,
            next_cursor_reference=page.get("next_cursor_reference"),
            records=[
                P08CRMPageRecord.model_validate(record)
                for record in page["records"]
            ],
        )

        return P08CRMService.ingest_page(
            db,
            user,
            connection_id,
            request,
        )
