import uuid
from datetime import datetime, timezone
from statistics import median

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.actions import ActionEvent
from app.db.models.audits import AuditEvent
from app.db.models.identity import AppUser
from app.db.models.leads import ScopedLead
from app.db.models.obligations import Obligation
from app.models.p06_api import (
    P06BacklogSummary,
    P06CallbackSummary,
    P06CoverageSummary,
    P06DrillDownRecord,
    P06SlaSummary,
    P06TeamReportResponse,
)


class P06ReportingService:
    ACTIVE_STATUSES = {"pending", "assigned", "in_progress"}

    @staticmethod
    def _require_manager(user: AppUser) -> None:
        if user.role != "manager" or user.team_id is None:
            raise HTTPException(
                status_code=403,
                detail="Team reporting is available to team managers.",
            )

    @staticmethod
    def _aware(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise HTTPException(
                status_code=422,
                detail="Report cutoff must include a timezone.",
            )
        return value.astimezone(timezone.utc)

    @classmethod
    def build_report(
        cls,
        db: Session,
        user: AppUser,
        cutoff: datetime,
        *,
        generated_at: datetime | None = None,
    ) -> P06TeamReportResponse:
        cls._require_manager(user)
        cutoff = cls._aware(cutoff)
        generated_at = cls._aware(
            generated_at or datetime.now(timezone.utc)
        )

        audits = db.scalars(
            select(AuditEvent).where(
                AuditEvent.organization_id == user.organization_id,
                AuditEvent.team_id == user.team_id,
                AuditEvent.action == "lead.created",
                AuditEvent.entity_type == "scoped_lead",
                AuditEvent.occurred_at <= cutoff,
            )
        ).all()

        eligible_obligation_ids = set()
        exclusion_counts: dict[str, int] = {}
        eligible_records = 0
        excluded_records = 0
        unknown_records = 0
        missing_clock_records = 0

        for audit in audits:
            evidence = audit.evidence or {}
            eligibility = evidence.get("eligibility")

            if not isinstance(eligibility, dict):
                eligibility = (audit.after_snapshot or {}).get(
                    "eligible"
                )
                if isinstance(eligibility, bool):
                    eligibility = {"eligible": eligibility}

            if not isinstance(eligibility, dict) or not isinstance(
                eligibility.get("eligible"), bool
            ):
                unknown_records += 1
                continue

            if eligibility["eligible"] is False:
                excluded_records += 1
                reasons = eligibility.get("reason_codes") or []
                if not reasons:
                    exclusion_counts["UNSPECIFIED"] = (
                        exclusion_counts.get("UNSPECIFIED", 0) + 1
                    )
                for reason in reasons:
                    key = str(reason)
                    exclusion_counts[key] = (
                        exclusion_counts.get(key, 0) + 1
                    )
                continue

            eligible_records += 1
            clock = evidence.get("initial_obligation") or {}
            obligation_id = clock.get("obligation_id")

            if not obligation_id:
                obligation_id = (audit.after_snapshot or {}).get(
                    "initial_obligation_id"
                )

            if not obligation_id:
                missing_clock_records += 1
                continue

            try:
                eligible_obligation_ids.add(uuid.UUID(str(obligation_id)))
            except (ValueError, TypeError, AttributeError):
                missing_clock_records += 1

        obligation_rows = db.execute(
            select(Obligation, ScopedLead)
            .join(
                ScopedLead,
                (ScopedLead.id == Obligation.lead_id)
                & (ScopedLead.organization_id == Obligation.organization_id)
                & (ScopedLead.team_id == Obligation.team_id),
            )
            .where(
                Obligation.organization_id == user.organization_id,
                Obligation.team_id == user.team_id,
                Obligation.kind == "initial",
                Obligation.id.in_(eligible_obligation_ids)
                if eligible_obligation_ids
                else False,
            )
        ).all()

        found_obligation_ids = {row[0].id for row in obligation_rows}
        missing_clock_records += len(
            eligible_obligation_ids - found_obligation_ids
        )
        obligation_rows = [
            row for row in obligation_rows
            if row[0].due_at <= cutoff
        ]
        obligations = [row[0] for row in obligation_rows]
        received_at_by_obligation = {
            row[0].id: row[1].received_at for row in obligation_rows
        }
        obligation_ids = [item.id for item in obligations]

        events = []
        if obligation_ids:
            events = db.scalars(
                select(ActionEvent).where(
                    ActionEvent.organization_id == user.organization_id,
                    ActionEvent.team_id == user.team_id,
                    ActionEvent.obligation_id.in_(obligation_ids),
                    ActionEvent.action_type == "response",
                    ActionEvent.occurred_at <= cutoff,
                    ActionEvent.recorded_at <= cutoff,
                )
            ).all()

        late_recorded_response_events = 0
        if obligation_ids and generated_at > cutoff:
            late_recorded_events = db.scalars(
                select(ActionEvent).where(
                    ActionEvent.organization_id == user.organization_id,
                    ActionEvent.team_id == user.team_id,
                    ActionEvent.obligation_id.in_(obligation_ids),
                    ActionEvent.action_type == "response",
                    ActionEvent.occurred_at <= cutoff,
                    ActionEvent.recorded_at > cutoff,
                    ActionEvent.recorded_at <= generated_at,
                )
            ).all()
            late_recorded_response_events = sum(
                1 for event in late_recorded_events
                if (event.evidence or {}).get("qualifies_as_response") is True
            )

        correction_events = []
        response_event_ids = [event.id for event in events]
        if response_event_ids:
            correction_events = db.scalars(
                select(ActionEvent).where(
                    ActionEvent.organization_id == user.organization_id,
                    ActionEvent.team_id == user.team_id,
                    ActionEvent.corrects_event_id.in_(response_event_ids),
                    ActionEvent.occurred_at <= cutoff,
                    ActionEvent.recorded_at <= cutoff,
                )
            ).all()

        all_evidence_events = events + correction_events
        event_by_id = {
            event.id: event for event in all_evidence_events
        }
        ambiguous_obligation_ids = set()

        for event in all_evidence_events:
            if event.corrects_event_id is None:
                continue

            ambiguous_obligation_ids.add(event.obligation_id)
            corrected_event = event_by_id.get(event.corrects_event_id)
            if corrected_event is not None:
                ambiguous_obligation_ids.add(
                    corrected_event.obligation_id
                )

        qualifying_events = {}
        for event in events:
            if event.obligation_id in ambiguous_obligation_ids:
                continue

            evidence = event.evidence or {}
            if evidence.get("qualifies_as_response") is not True:
                continue

            current = qualifying_events.get(event.obligation_id)
            if current is None or event.occurred_at < current.occurred_at:
                qualifying_events[event.obligation_id] = event

        on_time = 0
        late = 0
        open_breaches = 0
        invalid_evidence_count = 0
        durations = []
        drill_down = []
        policy_versions = set()
        calendar_versions = set()

        for obligation in obligations:
            event = qualifying_events.get(obligation.id)
            response_at = event.occurred_at if event else None

            if obligation.id in ambiguous_obligation_ids:
                response_minutes = None
                deadline_state = "evidence_ambiguous"
            elif response_at is not None:
                received_at = received_at_by_obligation[obligation.id]
                response_minutes = (
                    response_at - received_at
                ).total_seconds() / 60

                if response_minutes < 0:
                    response_minutes = None
                    deadline_state = "evidence_invalid"
                    invalid_evidence_count += 1
                elif response_at <= obligation.due_at:
                    deadline_state = "on_time"
                    on_time += 1
                    durations.append(response_minutes)
                else:
                    deadline_state = "late"
                    late += 1
                    durations.append(response_minutes)
            else:
                response_minutes = None
                deadline_state = (
                    "overdue" if obligation.due_at < cutoff else "due"
                )
                if deadline_state == "overdue":
                    open_breaches += 1

            if obligation.policy_version:
                policy_versions.add(obligation.policy_version)
            if obligation.calendar_version:
                calendar_versions.add(obligation.calendar_version)

            drill_down.append(
                P06DrillDownRecord(
                    obligation_id=str(obligation.id),
                    obligation_kind=obligation.kind,
                    status=obligation.status,
                    due_at=obligation.due_at,
                    resolved_at=(
                        response_at
                        if deadline_state in {"on_time", "late"}
                        else None
                    ),
                    deadline_state=deadline_state,
                    response_minutes=(
                        round(response_minutes, 2)
                        if response_minutes is not None
                        else None
                    ),
                    policy_version=obligation.policy_version,
                    calendar_version=obligation.calendar_version,
                )
            )

        denominator = len(obligations)
        callback_rows = db.scalars(
            select(Obligation).where(
                Obligation.organization_id == user.organization_id,
                Obligation.team_id == user.team_id,
                Obligation.kind == "callback",
                Obligation.created_at <= generated_at,
            )
        ).all()

        callback_pending = [
            item for item in callback_rows
            if item.status in cls.ACTIVE_STATUSES
        ]
        callback_overdue = [
            item for item in callback_pending
            if item.due_at < generated_at
        ]
        callback_resolved = [
            item for item in callback_rows
            if item.status == "resolved"
        ]

        backlog_rows = db.scalars(
            select(Obligation).join(
                ScopedLead,
                (ScopedLead.id == Obligation.lead_id)
                & (ScopedLead.organization_id == Obligation.organization_id)
                & (ScopedLead.team_id == Obligation.team_id),
            ).where(
                Obligation.organization_id == user.organization_id,
                Obligation.team_id == user.team_id,
                Obligation.status.in_(cls.ACTIVE_STATUSES),
                ScopedLead.identity_status == "accepted",
            )
        ).all()

        backlog_unassigned = [
            item for item in backlog_rows
            if item.assigned_user_id is None
        ]
        backlog_overdue = [
            item for item in backlog_rows
            if item.due_at < generated_at
        ]

        drill_down.sort(key=lambda item: item.due_at)

        limitations = [
            "Backlog and callback statuses are current-state snapshots, not historical reconstructions at the SLA cutoff.",
            "At-risk backlog is not calculated because no approved threshold is available.",
            "SLA outcomes include only qualifying response events recorded by the cutoff; late-recorded qualifying events are reported separately.",
            "Action-event correction semantics are not implemented; correction-linked events are excluded.",
            "Synthetic calendar and policy versions are evidence of configured fixtures, not customer-approved policy.",
        ]

        if denominator == 0:
            limitations.append(
                "SLA denominator is zero; on-time percentage is undefined, not 0%."
            )

        if unknown_records or missing_clock_records:
            limitations.append(
                "Coverage is incomplete because some eligible or created records lack authoritative eligibility or clock evidence."
            )

        if late_recorded_response_events:
            limitations.append(
                f"{late_recorded_response_events} qualifying response event(s) occurred by cutoff but were recorded after cutoff and are excluded from cutoff-known SLA outcomes."
            )

        if ambiguous_obligation_ids:
            limitations.append(
                "Correction-linked response evidence exists; affected obligations are excluded from confirmed response metrics pending defined correction semantics."
            )

        if invalid_evidence_count:
            limitations.append(
                f"{invalid_evidence_count} response event(s) have timestamps before lead receipt and are excluded from confirmed response metrics."
            )

        return P06TeamReportResponse(
            organization_scope=str(user.organization_id),
            team_scope=str(user.team_id),
            cutoff=cutoff,
            generated_at=generated_at,
            policy_versions=sorted(policy_versions),
            calendar_versions=sorted(calendar_versions),
            sla=P06SlaSummary(
                denominator=denominator,
                confirmed_outcome_basis=(
                    on_time + late + open_breaches
                ),
                on_time=on_time,
                late=late,
                open_breaches=open_breaches,
                on_time_percentage=(
                    round(
                        on_time
                        / (on_time + late + open_breaches)
                        * 100,
                        2,
                    )
                    if (on_time + late + open_breaches)
                    else None
                ),
                confirmed_response_count=len(durations),
                median_response_minutes=(
                    round(median(durations), 2) if durations else None
                ),
                p90_response_minutes=(
                    round(
                        sorted(durations)[
                            max(0, int(0.9 * len(durations) + 0.999999) - 1)
                        ],
                        2,
                    )
                    if durations
                    else None
                ),
            ),
            callbacks=P06CallbackSummary(
                total=len(callback_rows),
                pending=len(callback_pending),
                overdue=len(callback_overdue),
                resolved=len(callback_resolved),
            ),
            backlog=P06BacklogSummary(
                snapshot_at=generated_at,
                total_open=len(backlog_rows),
                unassigned=len(backlog_unassigned),
                overdue=len(backlog_overdue),
                at_risk=None,
                historical_reconstruction="CURRENT_STATE_ONLY",
            ),
            coverage=P06CoverageSummary(
                eligible_records=eligible_records,
                excluded_records=excluded_records,
                unknown_eligibility_records=unknown_records,
                missing_clock_records=missing_clock_records,
                late_recorded_response_events=late_recorded_response_events,
                exclusion_reason_counts=exclusion_counts,
            ),
            drill_down=drill_down,
            evidence_limitations=limitations,
        )
