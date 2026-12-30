import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.crm import (
    CRMCheckpoint,
    CRMConnection,
    CRMFieldMapping,
    CRMImportRun,
    CRMPageReceipt,
    CRMSourceEvent,
)
from app.db.models.identity import AppUser
from app.db.models.tenancy import Team
from app.models.p08_api import (
    P08ConnectionCreateRequest,
    P08ConnectionListResponse,
    P08ConnectionResponse,
    P08ConnectionStatusResponse,
    P08CheckpointFreshnessResponse,
    P08FieldMappingCreateRequest,
    P08FieldMappingListResponse,
    P08FieldMappingResponse,
    P08FieldMappingReviewRequest,
    P08FieldMappingReviewResponse,
    P08CRMPageIngestRequest,
    P08CRMPageIngestResponse,
)


class P08CRMService:
    UNQUALIFIED_PROVIDER = "unqualified"

    @staticmethod
    def _canonical_hash(value: object) -> str:
        canonical = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _mapped_payload(
        payload: dict[str, object],
        mapping_definition: dict[str, str],
    ) -> dict[str, object]:
        return {
            target: payload[source_field]
            for target, source_field in mapping_definition.items()
            if source_field in payload
        }

    @staticmethod
    def _require_connection_manager(user: AppUser) -> None:
        if not user.is_active:
            raise HTTPException(
                status_code=403,
                detail="An active account is required.",
            )

        if user.role not in {"admin", "manager"}:
            raise HTTPException(
                status_code=403,
                detail="CRM connection management is restricted to administrators and team managers.",
            )

        if user.role == "manager" and user.team_id is None:
            raise HTTPException(
                status_code=403,
                detail="A team manager must belong to a team.",
            )

    @staticmethod
    def _response(connection: CRMConnection) -> P08ConnectionResponse:
        return P08ConnectionResponse(
            id=connection.id,
            organization_id=connection.organization_id,
            team_id=connection.team_id,
            name=connection.name,
            provider_key=connection.provider_key,
            status=connection.status,
            created_at=connection.created_at,
            updated_at=connection.updated_at,
        )

    @classmethod
    def create_draft(
        cls,
        db: Session,
        user: AppUser,
        request: P08ConnectionCreateRequest,
    ) -> P08ConnectionResponse:
        cls._require_connection_manager(user)

        try:
            team = db.scalar(
                select(Team).where(
                    Team.id == request.team_id,
                    Team.organization_id == user.organization_id,
                )
            )

            if team is None:
                raise HTTPException(
                    status_code=404,
                    detail="Team not found.",
                )

            if user.role == "manager" and team.id != user.team_id:
                raise HTTPException(
                    status_code=404,
                    detail="Team not found.",
                )

            connection = CRMConnection(
                organization_id=user.organization_id,
                team_id=team.id,
                created_by_user_id=user.id,
                name=request.name.strip(),
                provider_key=cls.UNQUALIFIED_PROVIDER,
                credential_reference=None,
                status="draft",
                configuration={},
            )
            db.add(connection)
            db.flush()

            db.add(
                AuditEvent(
                    organization_id=user.organization_id,
                    team_id=team.id,
                    actor_id=user.id,
                    action="crm_connection.draft_created",
                    entity_type="crm_connection",
                    entity_id=str(connection.id),
                    before_snapshot=None,
                    after_snapshot={
                        "team_id": str(team.id),
                        "name": connection.name,
                        "provider_key": cls.UNQUALIFIED_PROVIDER,
                        "status": "draft",
                    },
                    evidence={
                        "operation": "p08_create_draft_connection",
                        "provider_qualification": "not_approved",
                        "credentials_configured": False,
                        "write_back_enabled": False,
                    },
                    correlation_id=str(uuid4()),
                    idempotency_key=None,
                )
            )

            db.commit()
            db.refresh(connection)
            return cls._response(connection)

        except HTTPException:
            db.rollback()
            raise
        except IntegrityError as exc:
            db.rollback()
            constraint_name = getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None,
            )
            if constraint_name == "uq_crm_connections_org_team_name":
                raise HTTPException(
                    status_code=409,
                    detail="A connection with that name already exists for this team.",
                ) from exc
            raise
        except Exception:
            db.rollback()
            raise

    @classmethod
    def list_connections(
        cls,
        db: Session,
        user: AppUser,
    ) -> P08ConnectionListResponse:
        cls._require_connection_manager(user)

        statement = select(CRMConnection).where(
            CRMConnection.organization_id == user.organization_id,
        )

        if user.role == "manager":
            statement = statement.where(
                CRMConnection.team_id == user.team_id,
            )

        connections = db.scalars(
            statement.order_by(
                CRMConnection.created_at.desc(),
                CRMConnection.id,
            )
        ).all()

        records = [
            cls._response(connection)
            for connection in connections
        ]

        return P08ConnectionListResponse(
            count=len(records),
            connections=records,
        )


    @classmethod
    def revoke_connection(
        cls,
        db: Session,
        user: AppUser,
        connection_id: UUID,
    ) -> P08ConnectionResponse:
        cls._require_connection_manager(user)
        try:
            connection = db.scalar(
                select(CRMConnection)
                .where(
                    CRMConnection.id == connection_id,
                    CRMConnection.organization_id == user.organization_id,
                    *(
                        [CRMConnection.team_id == user.team_id]
                        if user.role == "manager"
                        else []
                    ),
                )
                .with_for_update()
            )
            if connection is None:
                raise HTTPException(status_code=404, detail="CRM connection not found.")

            previous_status = connection.status
            if previous_status != "revoked":
                connection.status = "revoked"
                connection.updated_at = datetime.now(timezone.utc)
                db.add(
                    AuditEvent(
                        organization_id=user.organization_id,
                        team_id=connection.team_id,
                        actor_id=user.id,
                        action="crm_connection.revoked",
                        entity_type="crm_connection",
                        entity_id=str(connection.id),
                        before_snapshot={"status": previous_status},
                        after_snapshot={"status": "revoked"},
                        evidence={
                            "operation": "p08_revoke_connection",
                            "provider_key": connection.provider_key,
                            "source_steward_user_id": (
                                str(connection.source_steward_user_id)
                                if connection.source_steward_user_id
                                else None
                            ),
                            "retrieval_blocked": True,
                            "write_back_enabled": False,
                        },
                        correlation_id=str(uuid4()),
                        idempotency_key=None,
                    )
                )
                db.commit()
                db.refresh(connection)
            return cls._response(connection)
        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise

    @classmethod
    def connection_status(
        cls,
        db: Session,
        user: AppUser,
        connection_id: UUID,
        now: datetime | None = None,
    ) -> P08ConnectionStatusResponse:
        cls._require_connection_manager(user)
        connection = db.scalar(
            select(CRMConnection).where(
                CRMConnection.id == connection_id,
                CRMConnection.organization_id == user.organization_id,
                *(
                    [CRMConnection.team_id == user.team_id]
                    if user.role == "manager"
                    else []
                ),
            )
        )
        if connection is None:
            raise HTTPException(status_code=404, detail="CRM connection not found.")

        current_time = now or datetime.now(timezone.utc)
        if current_time.tzinfo is None or current_time.utcoffset() is None:
            raise ValueError("Freshness evaluation time must include a timezone.")

        checkpoints = db.scalars(
            select(CRMCheckpoint)
            .where(
                CRMCheckpoint.connection_id == connection.id,
                CRMCheckpoint.organization_id == user.organization_id,
                CRMCheckpoint.team_id == connection.team_id,
            )
            .order_by(CRMCheckpoint.stream_key)
        ).all()

        freshness_records = []
        for checkpoint in checkpoints:
            last_success = checkpoint.last_successful_sync_at
            if connection.freshness_sla_seconds is None:
                freshness_state = "not_configured"
            elif last_success is None:
                freshness_state = "never_succeeded"
            else:
                freshness_state = (
                    "stale"
                    if last_success + timedelta(
                        seconds=connection.freshness_sla_seconds
                    ) < current_time
                    else "fresh"
                )
            freshness_records.append(
                P08CheckpointFreshnessResponse(
                    stream_key=checkpoint.stream_key,
                    checkpoint_status=checkpoint.status,
                    cursor_version=checkpoint.cursor_version,
                    last_successful_sync_at=last_success,
                    freshness_state=freshness_state,
                )
            )

        return P08ConnectionStatusResponse(
            connection_id=connection.id,
            connection_status=connection.status,
            source_steward_user_id=connection.source_steward_user_id,
            freshness_sla_seconds=connection.freshness_sla_seconds,
            checkpoints=freshness_records,
        )

    @staticmethod
    def _mapping_response(mapping: CRMFieldMapping) -> P08FieldMappingResponse:
        return P08FieldMappingResponse(
            id=mapping.id,
            connection_id=mapping.connection_id,
            organization_id=mapping.organization_id,
            team_id=mapping.team_id,
            version=mapping.version,
            status=mapping.status,
            mapping_definition=mapping.mapping_definition,
            mapping_hash=mapping.mapping_hash,
            review_decision=mapping.review_decision,
            reviewed_by_user_id=mapping.reviewed_by_user_id,
            reviewed_at=mapping.reviewed_at,
            review_notes=mapping.review_notes,
            created_at=mapping.created_at,
        )

    @classmethod
    def create_mapping(
        cls,
        db: Session,
        user: AppUser,
        connection_id: UUID,
        request: P08FieldMappingCreateRequest,
    ) -> P08FieldMappingResponse:
        cls._require_connection_manager(user)

        try:
            connection = db.scalar(
                select(CRMConnection)
                .where(
                    CRMConnection.id == connection_id,
                    CRMConnection.organization_id == user.organization_id,
                    *(
                        [CRMConnection.team_id == user.team_id]
                        if user.role == "manager"
                        else []
                    ),
                )
                .with_for_update()
            )
            if connection is None:
                raise HTTPException(status_code=404, detail="CRM connection not found.")

            if connection.status != "draft" or connection.provider_key != cls.UNQUALIFIED_PROVIDER:
                raise HTTPException(
                    status_code=409,
                    detail="Mappings can only be drafted for an unqualified draft connection.",
                )

            latest_version = db.scalar(
                select(CRMFieldMapping.version)
                .where(CRMFieldMapping.connection_id == connection.id)
                .order_by(CRMFieldMapping.version.desc())
                .limit(1)
            )
            version = (latest_version or 0) + 1

            canonical = json.dumps(
                request.mapping_definition,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            mapping_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

            mapping = CRMFieldMapping(
                organization_id=connection.organization_id,
                team_id=connection.team_id,
                connection_id=connection.id,
                created_by_user_id=user.id,
                version=version,
                status="draft",
                mapping_definition=request.mapping_definition,
                mapping_hash=mapping_hash,
            )
            db.add(mapping)
            db.flush()

            db.add(
                AuditEvent(
                    organization_id=user.organization_id,
                    team_id=connection.team_id,
                    actor_id=user.id,
                    action="crm_field_mapping.draft_created",
                    entity_type="crm_field_mapping",
                    entity_id=str(mapping.id),
                    before_snapshot=None,
                    after_snapshot={
                        "connection_id": str(connection.id),
                        "version": version,
                        "status": "draft",
                        "mapping_hash": mapping_hash,
                    },
                    evidence={
                        "operation": "p08_create_mapping_draft",
                        "provider_qualification": "not_approved",
                        "mapping_activated": False,
                    },
                    correlation_id=str(uuid4()),
                    idempotency_key=None,
                )
            )

            db.commit()
            db.refresh(mapping)
            return cls._mapping_response(mapping)

        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise

    @classmethod
    def list_mappings(
        cls,
        db: Session,
        user: AppUser,
        connection_id: UUID,
    ) -> P08FieldMappingListResponse:
        cls._require_connection_manager(user)

        connection = db.scalar(
            select(CRMConnection).where(
                CRMConnection.id == connection_id,
                CRMConnection.organization_id == user.organization_id,
                *(
                    [CRMConnection.team_id == user.team_id]
                    if user.role == "manager"
                    else []
                ),
            )
        )
        if connection is None:
            raise HTTPException(status_code=404, detail="CRM connection not found.")

        mappings = db.scalars(
            select(CRMFieldMapping)
            .where(
                CRMFieldMapping.connection_id == connection.id,
                CRMFieldMapping.organization_id == user.organization_id,
                CRMFieldMapping.team_id == connection.team_id,
            )
            .order_by(CRMFieldMapping.version.desc())
        ).all()

        records = [cls._mapping_response(mapping) for mapping in mappings]
        return P08FieldMappingListResponse(count=len(records), mappings=records)

    @classmethod
    def review_mapping(
        cls,
        db: Session,
        user: AppUser,
        mapping_id: UUID,
        request: P08FieldMappingReviewRequest,
    ) -> P08FieldMappingReviewResponse:
        cls._require_connection_manager(user)

        try:
            mapping = db.scalar(
                select(CRMFieldMapping).where(
                    CRMFieldMapping.id == mapping_id,
                    CRMFieldMapping.organization_id == user.organization_id,
                    *(
                        [CRMFieldMapping.team_id == user.team_id]
                        if user.role == "manager"
                        else []
                    ),
                )
                .with_for_update()
            )
            if mapping is None:
                raise HTTPException(status_code=404, detail="CRM mapping not found.")

            connection = db.scalar(
                select(CRMConnection).where(
                    CRMConnection.id == mapping.connection_id,
                    CRMConnection.organization_id == user.organization_id,
                    CRMConnection.team_id == mapping.team_id,
                )
            )
            if connection is None:
                raise HTTPException(status_code=404, detail="CRM connection not found.")

            if mapping.status != "draft" or connection.status != "draft":
                raise HTTPException(
                    status_code=409,
                    detail="Only draft mappings on draft connections can be reviewed.",
                )

            reviewed_at = datetime.now(timezone.utc)
            previous_review = {
                "decision": mapping.review_decision,
                "reviewed_by_user_id": (
                    str(mapping.reviewed_by_user_id)
                    if mapping.reviewed_by_user_id
                    else None
                ),
                "reviewed_at": (
                    mapping.reviewed_at.isoformat()
                    if mapping.reviewed_at
                    else None
                ),
                "notes": mapping.review_notes,
            }
            mapping.review_decision = request.decision
            mapping.reviewed_by_user_id = user.id
            mapping.reviewed_at = reviewed_at
            mapping.review_notes = request.notes

            db.add(
                AuditEvent(
                    organization_id=user.organization_id,
                    team_id=mapping.team_id,
                    actor_id=user.id,
                    action="crm_field_mapping.reviewed",
                    entity_type="crm_field_mapping",
                    entity_id=str(mapping.id),
                    before_snapshot={
                        "status": mapping.status,
                        "review": previous_review,
                    },
                    after_snapshot={
                        "decision": request.decision,
                        "reviewer_id": str(user.id),
                        "notes": request.notes,
                        "mapping_status": "draft",
                        "reviewed_at": reviewed_at.isoformat(),
                    },
                    evidence={
                        "operation": "p08_review_mapping",
                        "mapping_version": mapping.version,
                        "mapping_hash": mapping.mapping_hash,
                        "notes": request.notes,
                        "provider_qualification": "not_approved",
                        "mapping_activated": False,
                    },
                    correlation_id=str(uuid4()),
                    idempotency_key=None,
                )
            )
            db.commit()

            return P08FieldMappingReviewResponse(
                mapping_id=mapping.id,
                decision=request.decision,
                mapping_status="draft",
                provider_qualification="not_approved",
                reviewed_at=reviewed_at,
            )

        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise


    @staticmethod
    def ingest_page(
        db: Session,
        user: AppUser,
        connection_id: UUID,
        request: P08CRMPageIngestRequest,
    ) -> P08CRMPageIngestResponse:
        P08CRMService._require_connection_manager(user)

        if os.getenv("P08_CRM_INGESTION_ENABLED", "").strip().lower() != "true":
            raise HTTPException(
                status_code=503,
                detail="CRM ingestion is disabled pending provider qualification.",
            )

        try:
            connection_query = select(CRMConnection).where(
                CRMConnection.id == connection_id,
                CRMConnection.organization_id == user.organization_id,
            )
            if user.role != "admin":
                connection_query = connection_query.where(
                    CRMConnection.team_id == user.team_id
                )

            connection = db.scalar(
                connection_query.with_for_update()
            )
            if connection is None:
                raise HTTPException(status_code=404, detail="CRM connection not found.")

            if (
                connection.status != "active"
                or connection.provider_key == P08CRMService.UNQUALIFIED_PROVIDER
                or not connection.credential_reference
            ):
                raise HTTPException(
                    status_code=409,
                    detail="CRM connection is not qualified and active for ingestion.",
                )

            mapping = db.scalar(
                select(CRMFieldMapping)
                .where(
                    CRMFieldMapping.id == request.mapping_id,
                    CRMFieldMapping.connection_id == connection.id,
                    CRMFieldMapping.organization_id == user.organization_id,
                    CRMFieldMapping.team_id == connection.team_id,
                )
                .with_for_update()
            )
            if mapping is None:
                raise HTTPException(status_code=404, detail="CRM mapping not found.")

            if (
                mapping.status != "active"
                or mapping.review_decision != "accept"
                or mapping.reviewed_by_user_id is None
                or mapping.reviewed_at is None
            ):
                raise HTTPException(
                    status_code=409,
                    detail="CRM mapping must be active and accepted before ingestion.",
                )

            checkpoint = db.scalar(
                select(CRMCheckpoint)
                .where(
                    CRMCheckpoint.connection_id == connection.id,
                    CRMCheckpoint.stream_key == request.stream_key,
                    CRMCheckpoint.organization_id == user.organization_id,
                    CRMCheckpoint.team_id == connection.team_id,
                )
                .with_for_update()
            )
            if checkpoint is None:
                checkpoint = CRMCheckpoint(
                    organization_id=user.organization_id,
                    team_id=connection.team_id,
                    connection_id=connection.id,
                    stream_key=request.stream_key,
                    cursor_version=0,
                    status="uninitialized",
                )
                db.add(checkpoint)
                db.flush()

            page_key_hash = P08CRMService._canonical_hash(request.page_key)
            page_content = {
                "mapping_id": str(request.mapping_id),
                "stream_key": request.stream_key,
                "expected_cursor_version": request.expected_cursor_version,
                "next_cursor_reference": request.next_cursor_reference,
                "records": [
                    {
                        "external_record_id": record.external_record_id,
                        "source_revision": record.source_revision,
                        "source_occurred_at": (
                            record.source_occurred_at.isoformat()
                            if record.source_occurred_at
                            else None
                        ),
                        "payload": record.payload,
                    }
                    for record in request.records
                ],
            }
            page_payload_hash = P08CRMService._canonical_hash(page_content)

            previous_receipt = db.scalar(
                select(CRMPageReceipt).where(
                    CRMPageReceipt.checkpoint_id == checkpoint.id,
                    CRMPageReceipt.page_key_hash == page_key_hash,
                )
            )
            if previous_receipt is not None:
                if previous_receipt.page_payload_hash != page_payload_hash:
                    raise HTTPException(
                        status_code=409,
                        detail="CRM page key was already used with different content.",
                    )

                db.rollback()
                return P08CRMPageIngestResponse(
                    import_run_id=previous_receipt.import_run_id,
                    checkpoint_id=previous_receipt.checkpoint_id,
                    page_receipt_id=previous_receipt.id,
                    status="replayed",
                    replayed=True,
                    cursor_version=previous_receipt.cursor_version_after,
                    records_received=previous_receipt.records_received,
                    records_inserted=previous_receipt.records_inserted,
                    records_duplicates=previous_receipt.records_duplicates,
                    records_conflicts=previous_receipt.records_conflicts,
                )

            if checkpoint.status in {"stale", "blocked"}:
                raise HTTPException(
                    status_code=409,
                    detail="CRM checkpoint is stale or blocked and requires reconciliation.",
                )

            if checkpoint.cursor_version != request.expected_cursor_version:
                raise HTTPException(
                    status_code=409,
                    detail="CRM cursor version does not match the expected version.",
                )

            scoped_idempotency_key = (
                f"{connection.id}:{request.idempotency_key}"
            )
            if len(scoped_idempotency_key) > 150:
                scoped_idempotency_key = P08CRMService._canonical_hash(
                    scoped_idempotency_key
                )

            existing_run = db.scalar(
                select(CRMImportRun).where(
                    CRMImportRun.organization_id == user.organization_id,
                    CRMImportRun.idempotency_key == scoped_idempotency_key,
                )
            )
            if existing_run is not None:
                raise HTTPException(
                    status_code=409,
                    detail="CRM import idempotency key has already been used.",
                )

            now = datetime.now(timezone.utc)
            correlation_id = str(uuid4())
            import_run = CRMImportRun(
                organization_id=user.organization_id,
                team_id=connection.team_id,
                connection_id=connection.id,
                mapping_id=mapping.id,
                initiated_by_user_id=user.id,
                idempotency_key=scoped_idempotency_key,
                correlation_id=correlation_id,
                status="running",
                records_received=len(request.records),
                started_at=now,
            )
            db.add(import_run)
            db.flush()

            from collections import defaultdict

            from app.models.intake_api import IntakeBatchCreate, IntakeRowInput
            from app.services.intake_processing_service import process_intake_batch
            from app.services.intake_service import stage_intake_batch

            inserted = 0
            duplicates = 0
            conflicts = 0
            rejected = 0
            intake_accepted = 0
            intake_review = 0
            intake_batch_id = None
            page_revision_hashes: dict[tuple[str, str], set[str]] = {}
            records_by_external_id = defaultdict(set)
            page_revision_payload_hashes = defaultdict(set)
            mapped_records = []

            for record in request.records:
                if record.source_occurred_at is not None and (
                    record.source_occurred_at.tzinfo is None
                    or record.source_occurred_at.utcoffset() is None
                ):
                    raise HTTPException(
                        status_code=422,
                        detail="CRM source occurrence timestamps must include a timezone.",
                    )

                mapped_payload = P08CRMService._mapped_payload(
                    record.payload,
                    mapping.mapping_definition,
                )
                payload_hash = P08CRMService._canonical_hash(mapped_payload)
                revision_key = (
                    record.external_record_id,
                    record.source_revision,
                )
                records_by_external_id[record.external_record_id].add(
                    record.source_revision
                )
                page_revision_payload_hashes[revision_key].add(payload_hash)
                mapped_records.append(
                    (record, mapped_payload, payload_hash, revision_key)
                )

            intake_candidates = []
            intake_events = []

            for record, mapped_payload, payload_hash, revision_key in mapped_records:
                existing_events = db.scalars(
                    select(CRMSourceEvent).where(
                        CRMSourceEvent.organization_id == user.organization_id,
                        CRMSourceEvent.connection_id == connection.id,
                        CRMSourceEvent.external_record_id == record.external_record_id,
                        CRMSourceEvent.source_revision == record.source_revision,
                    )
                ).all()
                known_payload_hashes = {
                    event.payload_hash for event in existing_events
                }
                known_payload_hashes.update(
                    page_revision_hashes.get(revision_key, set())
                )

                if payload_hash in known_payload_hashes:
                    duplicates += 1
                    continue

                prior_identity_event = db.scalar(
                    select(CRMSourceEvent.id).where(
                        CRMSourceEvent.organization_id == user.organization_id,
                        CRMSourceEvent.connection_id == connection.id,
                        CRMSourceEvent.external_record_id == record.external_record_id,
                    ).limit(1)
                )

                review_reason = None
                if (
                    known_payload_hashes
                    or len(page_revision_payload_hashes[revision_key]) > 1
                ):
                    review_reason = "same_revision_payload_conflict"
                elif len(records_by_external_id[record.external_record_id]) > 1:
                    review_reason = "multiple_page_revisions_require_review"
                elif prior_identity_event is not None:
                    review_reason = "existing_identity_revision_review"
                elif (
                    len(record.external_record_id) > 200
                    or len(record.source_revision) > 150
                ):
                    review_reason = "intake_identity_value_too_long"

                page_revision_hashes.setdefault(revision_key, set()).add(
                    payload_hash
                )

                event = CRMSourceEvent(
                    organization_id=user.organization_id,
                    team_id=connection.team_id,
                    connection_id=connection.id,
                    import_run_id=import_run.id,
                    external_record_id=record.external_record_id,
                    source_revision=record.source_revision,
                    payload_hash=payload_hash,
                    payload_snapshot=mapped_payload,
                    source_occurred_at=record.source_occurred_at,
                    received_at=now,
                    processing_status="needs_review" if review_reason else "pending",
                    review_reason=review_reason,
                )
                db.add(event)
                inserted += 1

                if review_reason:
                    conflicts += 1
                    continue

                source_name = f"crm:{connection.id}"
                intake_values = {
                    **mapped_payload,
                    "source": source_name,
                }
                if record.source_occurred_at is not None:
                    intake_values["source_occurred_at"] = (
                        record.source_occurred_at.isoformat()
                    )

                intake_candidates.append(
                    IntakeRowInput(
                        source=source_name,
                        external_record_id=record.external_record_id,
                        source_revision=record.source_revision,
                        values=intake_values,
                    )
                )
                intake_events.append(event)

            db.flush()

            if intake_candidates:
                intake_request = IntakeBatchCreate(
                    intake_type="manual",
                    idempotency_key=f"crm:{connection.id}:{import_run.id}",
                    source=f"crm:{connection.id}",
                    team_id=connection.team_id,
                    rows=intake_candidates,
                )
                intake_batch, _, _ = stage_intake_batch(
                    db,
                    user,
                    intake_request,
                    commit=False,
                )
                db.flush()
                intake_batch_id = str(intake_batch.id)

                _, intake_rows = process_intake_batch(
                    db,
                    user,
                    intake_batch.id,
                    commit=False,
                )

                for event, row in zip(intake_events, intake_rows):
                    event.processed_at = now
                    if row.status == "accepted":
                        event.processing_status = "accepted"
                        event.review_reason = None
                        intake_accepted += 1
                    else:
                        event.processing_status = "needs_review"
                        event.review_reason = (
                            "shared_intake_invalid"
                            if row.status == "invalid"
                            else "shared_intake_needs_review"
                        )
                        intake_review += 1
                        conflicts += 1
                        if row.status == "invalid":
                            rejected += 1

            db.flush()

            next_version = checkpoint.cursor_version + 1
            checkpoint.cursor_reference = request.next_cursor_reference
            checkpoint.cursor_version = next_version
            checkpoint.status = "ready"
            checkpoint.last_event_received_at = now
            checkpoint.last_successful_sync_at = now
            checkpoint.updated_at = now

            import_run.records_processed = inserted + duplicates
            import_run.records_rejected = rejected
            import_run.records_conflicts = conflicts
            import_run.status = (
                "completed_with_errors"
                if conflicts or rejected or intake_review
                else "completed"
            )
            import_run.completed_at = now

            receipt = CRMPageReceipt(
                organization_id=user.organization_id,
                team_id=connection.team_id,
                connection_id=connection.id,
                import_run_id=import_run.id,
                checkpoint_id=checkpoint.id,
                page_key_hash=page_key_hash,
                page_payload_hash=page_payload_hash,
                next_cursor_reference=request.next_cursor_reference,
                cursor_version_after=next_version,
                records_received=len(request.records),
                records_inserted=inserted,
                records_duplicates=duplicates,
                records_conflicts=conflicts,
                committed_at=now,
            )
            db.add(receipt)
            db.flush()

            db.add(
                AuditEvent(
                    organization_id=user.organization_id,
                    team_id=connection.team_id,
                    actor_id=user.id,
                    action="crm.page_ingested",
                    entity_type="crm_import_run",
                    entity_id=str(import_run.id),
                    before_snapshot={
                        "cursor_version": request.expected_cursor_version,
                    },
                    after_snapshot={
                        "cursor_version": next_version,
                        "status": import_run.status,
                        "records_received": len(request.records),
                        "records_inserted": inserted,
                        "records_duplicates": duplicates,
                        "records_conflicts": conflicts,
                        "records_rejected": rejected,
                        "intake_batch_id": intake_batch_id,
                        "intake_accepted": intake_accepted,
                        "intake_review": intake_review,
                    },
                    evidence={
                        "operation": "p08_ingest_page",
                        "connection_id": str(connection.id),
                        "mapping_id": str(mapping.id),
                        "mapping_version": mapping.version,
                        "mapping_hash": mapping.mapping_hash,
                        "page_key_hash": page_key_hash,
                        "page_payload_hash": page_payload_hash,
                        "provider_qualification": "not_independently_verified",
                        "chronology": (
                            "first_seen_records_shared_intake;"
                            "existing_or_ambiguous_revisions_require_review"
                        ),
                        "intake_batch_id": intake_batch_id,
                        "intake_accepted": intake_accepted,
                        "intake_review": intake_review,
                        "write_back": False,
                    },
                    correlation_id=correlation_id,
                    idempotency_key=scoped_idempotency_key,
                )
            )

            db.commit()
            return P08CRMPageIngestResponse(
                import_run_id=import_run.id,
                checkpoint_id=checkpoint.id,
                page_receipt_id=receipt.id,
                status=import_run.status,
                replayed=False,
                cursor_version=next_version,
                records_received=len(request.records),
                records_inserted=inserted,
                records_duplicates=duplicates,
                records_conflicts=conflicts,
            )

        except HTTPException:
            db.rollback()
            raise
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="CRM page conflicted with an existing durable receipt or scoped record.",
            )
        except Exception:
            db.rollback()
            raise
