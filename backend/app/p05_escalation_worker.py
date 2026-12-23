"""Durable P05 escalation-task worker.

This worker provides queue claiming, lease recovery, bounded retries and
audit evidence. The production handler deliberately fails closed until
escalation policy and routing have explicit approval.

A future approved handler must make its database effects atomic and
idempotent. Notification delivery is a separate concern.
"""

import argparse
import logging
import os
import socket
import time
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models.audits import AuditEvent
from app.db.models.escalation_tasks import EscalationTask
from app.db.session import get_session_factory


logger = logging.getLogger("aa007.p05_escalation_worker")

DEFAULT_LEASE_SECONDS = 300
DEFAULT_POLL_INTERVAL = 5.0


class EscalationPolicyNotApproved(RuntimeError):
    """Raised when a task cannot execute without approved policy."""


def worker_identity() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


def _audit(
    db: Session,
    task: EscalationTask,
    action: str,
    worker_id: str,
    evidence: dict,
) -> None:
    """Write an idempotent audit event for a task state transition."""

    attempt = task.attempts
    db.add(
        AuditEvent(
            organization_id=task.organization_id,
            team_id=task.team_id,
            actor_id=task.triggered_by_user_id,
            action=action,
            entity_type="escalation_task",
            entity_id=str(task.id),
            before_snapshot=None,
            after_snapshot={
                "status": task.status,
                "attempts": task.attempts,
            },
            evidence={
                **evidence,
                "worker_id": worker_id,
                "attempt": attempt,
            },
            correlation_id=str(task.id),
            idempotency_key=(
                f"p05-escalation-task:{task.id}:{action}:{attempt}"
            ),
            occurred_at=datetime.now(timezone.utc),
        )
    )


def claim_task(
    db: Session,
    worker_id: str,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> UUID | None:
    """Claim one available task or recover one with an expired lease."""

    if lease_seconds <= 0:
        raise ValueError("lease_seconds must be greater than zero")

    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(seconds=lease_seconds)

    statement = (
        select(EscalationTask)
        .where(
            or_(
                (
                    (EscalationTask.status == "queued")
                    & (EscalationTask.available_at <= now)
                ),
                (
                    (EscalationTask.status == "running")
                    & (EscalationTask.locked_at <= stale_before)
                ),
            )
        )
        .order_by(
            EscalationTask.available_at.asc(),
            EscalationTask.created_at.asc(),
        )
        .with_for_update(skip_locked=True)
        .limit(1)
    )

    task = db.scalar(statement)

    if task is None:
        db.commit()
        return None

    if task.attempts >= task.max_attempts:
        task.status = "failed"
        task.locked_at = None
        task.locked_by = None
        task.last_error = "Maximum processing attempts exceeded."
        _audit(
            db,
            task,
            "obligation.escalation_task.exhausted",
            worker_id,
            {"reason": "MAXIMUM_ATTEMPTS_EXCEEDED"},
        )
        db.commit()
        return None

    recovered = task.status == "running"

    task.status = "running"
    task.attempts += 1
    task.locked_at = now
    task.locked_by = worker_id
    task.last_error = None

    task_id = task.id

    _audit(
        db,
        task,
        "obligation.escalation_task.claimed",
        worker_id,
        {
            "lease_seconds": lease_seconds,
            "recovered_expired_lease": recovered,
        },
    )

    db.commit()
    return task_id


def record_task_failure(
    db: Session,
    task_id: UUID,
    worker_id: str,
    error: Exception,
    retryable: bool = True,
) -> None:
    """Release a claimed task and either retry it or fail it permanently."""

    db.rollback()

    task = db.scalar(
        select(EscalationTask)
        .where(EscalationTask.id == task_id)
        .with_for_update()
    )

    if (
        task is None
        or task.status != "running"
        or task.locked_by != worker_id
    ):
        db.rollback()
        return

    task.last_error = type(error).__name__[:1000]
    task.locked_at = None
    task.locked_by = None

    if not retryable or task.attempts >= task.max_attempts:
        task.status = "failed"
        action = "obligation.escalation_task.failed"
    else:
        task.status = "queued"
        delay_seconds = min(
            30 * (2 ** (task.attempts - 1)),
            900,
        )
        task.available_at = (
            datetime.now(timezone.utc)
            + timedelta(seconds=delay_seconds)
        )
        action = "obligation.escalation_task.retry_scheduled"

    _audit(
        db,
        task,
        action,
        worker_id,
        {
            "error_type": type(error).__name__,
            "retryable": retryable,
        },
    )

    db.commit()


def complete_task(
    db: Session,
    task_id: UUID,
    worker_id: str,
) -> bool:
    """Complete a task only while this worker still owns its lease."""

    task = db.scalar(
        select(EscalationTask)
        .where(EscalationTask.id == task_id)
        .with_for_update()
    )

    if (
        task is None
        or task.status != "running"
        or task.locked_by != worker_id
    ):
        db.rollback()
        return False

    task.status = "completed"
    task.completed_at = datetime.now(timezone.utc)
    task.locked_at = None
    task.locked_by = None
    task.last_error = None

    _audit(
        db,
        task,
        "obligation.escalation_task.completed",
        worker_id,
        {"completion": "handler_returned_successfully"},
    )

    db.commit()
    return True


def policy_blocked_handler(task: EscalationTask) -> None:
    """Production handler: do not create alerts without approved policy."""

    raise EscalationPolicyNotApproved(
        "Escalation policy and recipient-routing rules are not approved."
    )


TaskHandler = Callable[[EscalationTask], None]


def process_one_task(
    db: Session,
    worker_id: str,
    handler: TaskHandler = policy_blocked_handler,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> bool:
    """Claim and process at most one task.

    The injectable handler supports isolated worker-infrastructure tests.
    The production default remains fail-closed.
    """

    task_id = claim_task(
        db,
        worker_id,
        lease_seconds=lease_seconds,
    )

    if task_id is None:
        return False

    task = db.get(EscalationTask, task_id)

    if task is None or task.locked_by != worker_id:
        return True

    try:
        handler(task)
        if not complete_task(db, task_id, worker_id):
            logger.warning(
                "Lost lease before completing escalation task %s",
                task_id,
            )
    except EscalationPolicyNotApproved as exc:
        logger.warning("Escalation task %s blocked by policy gate", task_id)
        record_task_failure(
            db,
            task_id,
            worker_id,
            exc,
            retryable=False,
        )
    except Exception as exc:
        logger.exception("Escalation task %s failed", task_id)
        record_task_failure(
            db,
            task_id,
            worker_id,
            exc,
            retryable=True,
        )

    return True


def run_worker(
    once: bool = False,
    poll_interval: float = DEFAULT_POLL_INTERVAL,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> None:
    """Run the fail-closed escalation-task worker."""

    if poll_interval <= 0:
        raise ValueError("poll_interval must be greater than zero")
    if lease_seconds <= 0:
        raise ValueError("lease_seconds must be greater than zero")

    worker_id = worker_identity()
    session_factory = get_session_factory()

    logger.info("P05 escalation worker started: %s", worker_id)

    try:
        while True:
            with session_factory() as db:
                processed = process_one_task(
                    db,
                    worker_id,
                    lease_seconds=lease_seconds,
                )

            if once:
                break

            if not processed:
                time.sleep(poll_interval)
    finally:
        logger.info("P05 escalation worker stopped: %s", worker_id)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AA007 P05 durable escalation-task worker"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process at most one task and exit.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=DEFAULT_POLL_INTERVAL,
    )
    parser.add_argument(
        "--lease-seconds",
        type=int,
        default=DEFAULT_LEASE_SECONDS,
    )

    args = parser.parse_args()

    if args.poll_interval <= 0:
        parser.error("--poll-interval must be greater than zero")

    if args.lease_seconds <= 0:
        parser.error("--lease-seconds must be greater than zero")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    run_worker(
        once=args.once,
        poll_interval=args.poll_interval,
        lease_seconds=args.lease_seconds,
    )


if __name__ == "__main__":
    main()
