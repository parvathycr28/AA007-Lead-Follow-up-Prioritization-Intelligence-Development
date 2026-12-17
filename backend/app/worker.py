
import argparse
import logging
import os
import socket
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.jobs import WorkflowJob
from app.db.models.leads import ScopedLead
from app.db.models.runs import WorkflowRun
from app.db.session import get_session_factory
from app.models.lead import EngagementEvent, LeadRecord
from app.services.workflow_service import WorkflowService


logger = logging.getLogger("aa007.worker")

ENGINE_VERSION = "aa007-workflow-v1.0.0"
POLICY_VERSION = "lead-priority-rules-v1.0.0"
DEFAULT_LEASE_SECONDS = 300


def worker_identity() -> str:
    """Return a process-specific worker identity."""
    return f"{socket.gethostname()}:{os.getpid()}"


def claim_job(
    db: Session,
    worker_id: str,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> UUID | None:
    """Atomically claim one available job using PostgreSQL row locking."""

    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(seconds=lease_seconds)

    statement = (
        select(WorkflowJob)
        .where(
            or_(
                (
                    (WorkflowJob.status == "queued")
                    & (WorkflowJob.available_at <= now)
                ),
                (
                    (WorkflowJob.status == "running")
                    & (WorkflowJob.locked_at <= stale_before)
                ),
            )
        )
        .order_by(
            WorkflowJob.available_at.asc(),
            WorkflowJob.created_at.asc(),
        )
        .with_for_update(skip_locked=True)
        .limit(1)
    )

    job = db.scalar(statement)

    if job is None:
        db.commit()
        return None

    if job.attempts >= job.max_attempts:
        job.status = "failed"
        job.locked_at = None
        job.locked_by = None
        job.last_error = "Maximum processing attempts exceeded."
        db.commit()
        return None

    job.status = "running"
    job.attempts += 1
    job.locked_at = now
    job.locked_by = worker_id
    job.last_error = None

    job_id = job.id
    db.commit()

    return job_id


def build_workflow_inputs(
    lead: ScopedLead,
    payload: dict[str, Any],
) -> tuple[LeadRecord, list[EngagementEvent]]:
    """Reconstruct the original workflow inputs."""

    lead_record = LeadRecord(
        lead_id=lead.lead_id,
        source=lead.source,
        created_at=lead.received_at,
        last_contact_at=lead.last_contact_at,
        declared_need=lead.declared_need,
        stage=lead.stage,
        contact_available=lead.contact_available,
        pending_follow_up=lead.pending_follow_up,
        follow_up_due_at=lead.follow_up_due_at,
    )

    engagement_events = [
        EngagementEvent.model_validate(item)
        for item in payload.get("engagement_events", [])
    ]

    return lead_record, engagement_events


def resolve_eligibility(
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Read persisted hard-gate results, failing closed when absent."""

    eligibility = payload.get("eligibility")

    if not isinstance(eligibility, dict):
        return {
            "eligible": False,
            "reason_codes": ["ELIGIBILITY_NOT_EVALUATED"],
        }

    eligible = eligibility.get("eligible")
    reason_codes = eligibility.get("reason_codes")

    if (
        not isinstance(eligible, bool)
        or not isinstance(reason_codes, list)
        or not all(isinstance(code, str) for code in reason_codes)
    ):
        return {
            "eligible": False,
            "reason_codes": ["INVALID_ELIGIBILITY_RESULT"],
        }

    if eligible and reason_codes:
        return {
            "eligible": False,
            "reason_codes": [
                "INCONSISTENT_ELIGIBILITY_RESULT",
                *reason_codes,
            ],
        }

    return {
        "eligible": eligible,
        "reason_codes": reason_codes,
    }


def response_clock_snapshot(
    payload: dict[str, Any],
) -> dict[str, Any] | None:
    """Read the immutable original response-clock snapshot from the job."""

    obligation_id = payload.get("initial_obligation_id")
    snapshot = payload.get("initial_response_clock")

    if not obligation_id and snapshot is None:
        return None

    if not obligation_id or not isinstance(snapshot, dict):
        raise RuntimeError(
            "The initial response-clock snapshot is missing or inconsistent."
        )

    required_fields = (
        "obligation_id",
        "kind",
        "due_at",
        "calendar_id",
        "calendar_version",
        "policy_id",
        "policy_version",
    )

    if any(
        not isinstance(snapshot.get(field), str)
        or not snapshot[field].strip()
        for field in required_fields
    ):
        raise RuntimeError(
            "The initial response-clock snapshot is incomplete."
        )

    try:
        parsed_obligation_id = UUID(str(obligation_id))
        snapshot_obligation_id = UUID(snapshot["obligation_id"])
        due_at = datetime.fromisoformat(
            snapshot["due_at"].replace("Z", "+00:00")
        )
    except (ValueError, TypeError, AttributeError) as exc:
        raise RuntimeError(
            "The initial response-clock snapshot contains invalid data."
        ) from exc

    if parsed_obligation_id != snapshot_obligation_id:
        raise RuntimeError(
            "The initial response-clock obligation IDs do not match."
        )

    if due_at.tzinfo is None or due_at.utcoffset() is None:
        raise RuntimeError(
            "The initial response-clock due date must include a timezone."
        )

    if snapshot["kind"] != "initial":
        raise RuntimeError(
            "The initial response-clock has an unsupported obligation kind."
        )

    # Return the stored values, not values from current policy definitions.
    return {
        "obligation_id": snapshot["obligation_id"],
        "kind": snapshot["kind"],
        "due_at": snapshot["due_at"],
        "calendar_id": snapshot["calendar_id"],
        "calendar_version": snapshot["calendar_version"],
        "policy_id": snapshot["policy_id"],
        "policy_version": snapshot["policy_version"],
    }


def safe_input_snapshot(
    lead: ScopedLead,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Create a bounded, non-secret snapshot of evaluation inputs."""

    return {
        "internal_lead_id": str(lead.id),
        "external_lead_id": lead.lead_id,
        "source": lead.source,
        "stage": lead.stage,
        "received_at": lead.received_at.isoformat(),
        "last_contact_at": (
            lead.last_contact_at.isoformat()
            if lead.last_contact_at
            else None
        ),
        "declared_need": lead.declared_need,
        "contact_available": lead.contact_available,
        "synthetic_outreach_status": payload.get(
            "synthetic_outreach_status"
        ),
        "eligibility": resolve_eligibility(payload),
        "initial_response_clock": response_clock_snapshot(payload),
        "pending_follow_up": lead.pending_follow_up,
        "follow_up_due_at": (
            lead.follow_up_due_at.isoformat()
            if lead.follow_up_due_at
            else None
        ),
        "engagement_events": payload.get(
            "engagement_events", []
        ),
    }


def persist_job_result(
    db: Session,
    job_id: UUID,
    worker_id: str,
) -> None:
    """Evaluate a claimed job and atomically persist its decision and audit."""

    job = db.scalar(
        select(WorkflowJob)
        .where(WorkflowJob.id == job_id)
        .with_for_update()
    )

    if job is None or job.status != "running":
        raise RuntimeError("Claimed job is no longer available.")

    if job.locked_by != worker_id:
        raise RuntimeError("Worker no longer owns the claimed job.")

    lead = db.scalar(
        select(ScopedLead).where(
            ScopedLead.id == job.lead_id,
            ScopedLead.organization_id == job.organization_id,
            ScopedLead.team_id == job.team_id,
        )
    )

    if lead is None:
        raise RuntimeError("The scoped lead for this job was not found.")

    creation_audit = db.scalar(
        select(AuditEvent).where(
            AuditEvent.organization_id == job.organization_id,
            AuditEvent.team_id == job.team_id,
            AuditEvent.action == "lead.created",
            AuditEvent.correlation_id == str(job.id),
        )
    )

    if creation_audit is None:
        raise RuntimeError("The initiating audit record was not found.")

    lead_record, engagement_events = build_workflow_inputs(
        lead,
        job.payload,
    )

    context = WorkflowService.execute(
        lead_record=lead_record,
        engagement_events=engagement_events,
        record_demo_audit=False,
        enable_gemini_explanation=False,
    )

    if context.workflow_status != "completed":
        raise RuntimeError(
            "Deterministic workflow execution did not complete."
        )

    recommendation = context.final_recommendation or {}

    action = recommendation.get("action")
    score = recommendation.get("priority_score")
    reason_codes = recommendation.get("triggered_rules", [])

    if action not in {
        "FOLLOW_UP_NOW",
        "FOLLOW_UP_SOON",
        "NURTURE",
        "REQUEST_DATA",
    }:
        raise RuntimeError("Workflow returned an unsupported recommendation.")

    if score is None:
        raise RuntimeError("Workflow returned no priority score.")

    if not isinstance(reason_codes, list):
        raise RuntimeError("Workflow returned invalid reason codes.")

    eligibility = resolve_eligibility(job.payload)
    clock_snapshot = response_clock_snapshot(job.payload)

    input_snapshot = safe_input_snapshot(lead, job.payload)

    decision_snapshot = {
        "workflow_id": context.workflow_id,
        "recommendation": recommendation,
        "eligibility": eligibility,
        "initial_response_clock": clock_snapshot,
        "explanation": context.explanation or {},
        "agent_sequence": list(context.agent_outputs.keys()),
        "agent_outputs": context.agent_outputs,
        "execution_trace": context.execution_trace,
        "workflow_status": context.workflow_status,
    }

    run = WorkflowRun(
        organization_id=job.organization_id,
        team_id=job.team_id,
        lead_id=lead.id,
        as_of=context.started_at,
        engine_version=ENGINE_VERSION,
        policy_version=POLICY_VERSION,
        eligible=eligibility["eligible"],
        recommendation=action,
        score=score,
        reason_codes=reason_codes,
        input_snapshot=input_snapshot,
        decision_snapshot=decision_snapshot,
    )

    db.add(run)
    db.flush()

    audit = AuditEvent(
        organization_id=job.organization_id,
        team_id=job.team_id,
        actor_id=creation_audit.actor_id,
        action="workflow.evaluated",
        entity_type="workflow_run",
        entity_id=str(run.id),
        after_snapshot={
            "recommendation": action,
            "score": float(score),
            "eligible": eligibility["eligible"],
            "eligibility_reason_codes": eligibility["reason_codes"],
            "reason_codes": reason_codes,
            "run_id": str(run.id),
        },
        evidence={
            "job_id": str(job.id),
            "workflow_id": context.workflow_id,
            "worker_id": worker_id,
            "initiating_user_id": str(creation_audit.actor_id),
            "engine_version": ENGINE_VERSION,
            "scoring_policy_version": POLICY_VERSION,
            "eligibility": eligibility,
            "initial_response_clock": clock_snapshot,
            "agent_sequence": list(context.agent_outputs.keys()),
            "execution_trace": context.execution_trace,
        },
        correlation_id=str(job.id),
        idempotency_key=f"workflow-evaluated:{job.id}",
        occurred_at=context.started_at,
    )

    db.add(audit)

    job.status = "completed"
    job.completed_at = datetime.now(timezone.utc)
    job.locked_at = None
    job.locked_by = None
    job.last_error = None

    db.commit()


def record_job_failure(
    db: Session,
    job_id: UUID,
    worker_id: str,
    error: Exception,
) -> None:
    """Record a bounded error and retry or fail the job."""

    db.rollback()

    job = db.scalar(
        select(WorkflowJob)
        .where(WorkflowJob.id == job_id)
        .with_for_update()
    )

    if job is None or job.status != "running":
        db.rollback()
        return

    if job.locked_by != worker_id:
        db.rollback()
        return

    safe_error = type(error).__name__

    job.last_error = safe_error[:2000]
    job.locked_at = None
    job.locked_by = None

    if job.attempts >= job.max_attempts:
        job.status = "failed"
    else:
        job.status = "queued"
        delay_seconds = min(30 * (2 ** (job.attempts - 1)), 900)
        job.available_at = (
            datetime.now(timezone.utc)
            + timedelta(seconds=delay_seconds)
        )

    db.commit()


def process_one_job(
    db: Session,
    worker_id: str,
) -> bool:
    """Claim and process one available job."""

    job_id = claim_job(db, worker_id)

    if job_id is None:
        return False

    try:
        persist_job_result(db, job_id, worker_id)
        logger.info("Completed job %s", job_id)
    except Exception as exc:
        logger.exception("Job %s failed.", job_id)
        record_job_failure(db, job_id, worker_id, exc)

    return True


def run_worker(
    once: bool = False,
    poll_interval: float = 5.0,
) -> None:
    """Run the durable worker until stopped or one job is processed."""

    worker_id = worker_identity()
    session_factory = get_session_factory()

    logger.info("Worker started: %s", worker_id)

    try:
        while True:
            with session_factory() as db:
                processed = process_one_job(db, worker_id)

            if once:
                break

            if not processed:
                time.sleep(poll_interval)

    finally:
        logger.info("Worker stopped: %s", worker_id)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AA007 durable workflow worker"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process at most one available job and exit.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=5.0,
        help="Seconds to wait when no job is available.",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    if args.poll_interval <= 0:
        parser.error("--poll-interval must be greater than zero.")

    run_worker(
        once=args.once,
        poll_interval=args.poll_interval,
    )


if __name__ == "__main__":
    main()