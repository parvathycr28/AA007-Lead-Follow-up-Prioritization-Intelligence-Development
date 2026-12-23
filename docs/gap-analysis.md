# Cumulative Gap Analysis — AA007 / APEX

This document retains prior phase findings and records subsequent phase findings without silently changing earlier dispositions.

## P02 — AX-03: Authorized Manual and CSV Lead Intake

### Finding
P02-F01 — Identity Review Workflow

### Requirement
AX-03 — Authorized Manual and CSV Lead Intake.

Approved acceptance criterion:
"Import valid, duplicated and invalid rows twice. Exact replay makes no duplicate clocks or tasks. Conflicting data is reviewable."

### Validation Reference
P02-V01 — Manual and CSV Intake.

The validation runbook expects valid and invalid rows, an ambiguous source revision, a review queue, linked correction, and visible prior audit.

### Observed Implementation
- Conflicting source identities are detected during batch processing.
- Conflicting rows are assigned the `needs_review` status.
- Existing accepted source identities are protected from arbitrary overwrites.
- The correction service currently accepts rows with `invalid` status.
- A dedicated resolution action for `needs_review` rows is not currently exposed.

### Proposed Disposition
Detection and quarantine are implemented in P02. Dedicated resolution of identity conflicts is proposed as a deferred capability, subject to reviewer confirmation that AX-03 requires reviewability rather than a complete resolution workflow.

No additional application functionality is authorized by this record.

### Scope Boundary
Corrections to invalid rows and resolution of conflicting source identities are distinct workflows. This document does not claim that identity-conflict resolution or the complete P02-V01 correction journey has been demonstrated.

### Status
Pending reviewer confirmation of the proposed disposition.

---

## P04 — AX-06: Representative Workspace

### Validation Reference
P04-V01 — Representative Workspace and Action History.

### P04-G01 — Customer-approved contact-channel vocabulary

**Finding:** The approved contact-channel vocabulary and whether an explicit allowlist is required have not been supplied as a customer policy decision.

**Observed state:** The API accepts any nonblank channel string. No unsupported allowlist was invented.

**Disposition:** Accepted P04 limitation / open customer decision. This is not a confirmed implementation defect and does not independently block P04 acceptance.

**Follow-up:** Obtain the approved channel vocabulary and allowlist requirement from the customer/product owner before treating channel policy as finalized.

### P04-G02 — Exact tested source revision

**Finding:** The original validation report did not identify the exact tested P04 source revision and described validation against uncommitted working-tree changes.

**Reconciliation:** The validation baseline is now identified as `dfe9c9ca8993d2b314e168f07c4c62a171ff2ec2`, with source tree `ce9e4799a07f783349697c0ce88ebfee8394da0b`. Merge commit `47ab1b34027cdbb03ada7a7308537beec17dc109` has the same tree. Later commit `bb9a8c0cdcb41cd70cceb4a27d028603912a3a8a` changes checksum metadata and `.gitattributes` only and is not substituted for the tested source revision.

**Disposition:** Closed by validation-report reconciliation.

### P04-G03 — P04-V01 walkthrough and handoff evidence mapping

**Finding:** The original validation report did not clearly map the P04-V01 walkthrough evidence or distinguish the handoff verification variant.

**Reconciliation:** `docs/p04-validation.md` now maps the representative-workspace and response/callback observations, and separately identifies the handoff database-verification record, using the existing UI action-history observations, database inspections and named automated tests. It explicitly does not claim a separate P04 screenshot or standalone walkthrough artifact.

**Disposition:** Closed by evidence-mapping reconciliation using the existing verification records. No successful test was repeated solely to create documentation.

### P04 scope boundaries and customer decisions

- Assignment and reassignment remain outside P04 scope.
- Handoff records an action event and does not reassign an obligation.
- Customer-specific qualifying-response definitions and applicable contact/operational policies remain customer decisions.
- These boundaries are not represented as implemented functionality or approved customer policy.

### P04 reviewer disposition

- Reviewer: FDE Engineering Review
- Date: 2026-12-22
- Disposition: PASS WITH ACCEPTED LIMITATIONS
- Progression: P05 AUTHORIZED, SUBJECT TO APPROVED ENTRY GATES
- Reviewer assessment: no confirmed critical functional defect; remaining findings are customer policy and evidence traceability matters.
- P05 remains subject to published phase instructions, accepted P04 baseline verification, fresh sanitized entry Repomix, mandatory entry checks and gap analysis, and requirement-wise implementation and validation.

---

## Current cumulative status

- P02-F01: pending reviewer confirmation as previously recorded.
- P04-G01: accepted limitation; customer decision remains open.
- P04-G02: closed by exact source-revision reconciliation.
- P04-G03: closed by mapping existing P04-V01 verification evidence.
- P04: PASS WITH ACCEPTED LIMITATIONS.
- P05: PARTIAL IMPLEMENTATION VERIFIED — P05 OPEN.
- P06: not authorized; P05 acceptance remains outstanding.

## P05 — Manager Ownership and Escalations

### Scope

P05 addresses manager-scoped unassigned and overdue queues, governed reassignment, obligation deferral, and durable in-app escalation records. Operational deferral and escalation policy behavior must remain disabled until the required customer decisions are approved.

### Customer decisions pending

The following policy values have not been supplied or approved:

- Permitted deferral durations, limits, and approval rules.
- Escalation levels and triggering thresholds.
- Escalation recipients and routing rules.
- Notification and delivery channel.

No production defaults or synthetic policy values have been authorized. The user's instruction to proceed is not Product Lead approval of a synthetic policy.

### Implementation boundaries and gap register

**P05-G01 — Explicit deferral workflow: OPEN**

- Added a manager API request boundary for deferral.
- The endpoint checks manager access and team scope.
- Requests are audited and return HTTP 409 while deferral policy is unapproved.
- The blocked request does not create an `ObligationDeferral` record or change the obligation due time or row version.
- Focused test verifies the blocked behavior and audit evidence.
- This is not an operational deferral workflow. Approved duration/limit rules, atomic version-checked persistence, successful idempotent deferral, and preservation of original deadline evidence remain unimplemented or unverified.
- The UI does not expose a deferral action.

**P05-G02 — Governed escalation execution: OPEN / DISABLED**

- Escalation creation is explicitly rejected with HTTP 409 pending approved levels, thresholds, and recipient-routing rules.
- No escalation alert is created by the current API path.
- The persistence model and intended idempotency logic exist behind the fail-closed guard, but successful creation and replay have not been demonstrated.
- Do not describe escalation creation as currently operational or claim that repeated creation returns an existing alert.
- Customer-facing automated escalation and notification delivery remain disabled.

**P05-G03 — Worker interruption recovery: PARTIALLY IMPLEMENTED / OPEN**

- Added a separate durable `escalation_tasks` queue with organization-scoped idempotency and logical identity constraints, bounded attempt counts, task status, availability time, lease ownership, and error evidence.
- Added a distinct P05 escalation worker. It claims queued tasks using row locking and skip-locked semantics, assigns a lease, increments attempts, and records audit events.
- Expired running-task leases can be reclaimed. Retryable handler failures are requeued with bounded exponential backoff; exhausted or non-retryable tasks become terminal failures.
- Focused tests cover claiming, lease recovery, retry scheduling, attempt exhaustion, ownership checks, and fail-closed default handling.
- The default handler deliberately blocks policy-dependent escalation execution because approved levels, thresholds, recipients, and routing are absent. No alert creation or notification delivery is performed.
- End-to-end recovery of an approved escalation through successful alert creation, with exactly one logical alert after interruption/retry, remains unimplemented or unverified. G03 therefore remains open.

**P05-G04 — Complete P05-V01: OPEN**

The previously verified manager reassignment scenarios remain recorded:

- Two-manager reassignment race: exactly one concurrent assignment succeeds.
- Out-of-scope reassignment is denied and audited.
- Reassignment preserves the original due time.
- Reassignment idempotency and scope controls remain part of the previously tested implementation.

The complete P05-V01 acceptance scenario is not closed. Worker infrastructure now demonstrates lease recovery and retry scheduling, but evidence of exactly one logical escalation alert after recovery remains outstanding. Successful escalation creation/replay also remains blocked by the unapproved policy.

### Current validation evidence

- Focused P05 manager API and escalation worker tests: 18 passed (10 manager API, 8 worker).
- Full backend regression suite: 168 passed.
- Python syntax checks for the new escalation-task model, worker, and worker tests: passed.
- Worker CLI help: passed.
- Frontend TypeScript check: passed.
- Frontend lint: passed.
- Frontend production build: passed.
- Alembic migration graph: one head, `383a28863dce`.
- Application database revision: `383a28863dce`.
- Test database revision: `383a28863dce`.
- Deferral blocked-request test: HTTP 409, no deferral row, unchanged due time and row version, blocked audit event present.
- Escalation blocked-creation test: HTTP 409, no alert persisted.
- Worker tests verify task claim/lease, expired-lease recovery, retry backoff, terminal attempt exhaustion, ownership protection, fail-closed handling, transient-handler retry, and invalid lease configuration.
- The default worker handler fails closed; these tests do not establish successful escalation alert creation, successful alert replay, exactly-one-alert behavior after recovery, or complete P05-V01 acceptance.
- Migration inspection identified pre-existing schema drift: `escalation_alerts.recipient_user_id` is nullable in both live databases although the model and original migration declare it non-nullable. No alert rows or null recipient values were present at inspection. This unrelated drift was not altered by the new queue migration.

### Disposition

P05 remains OPEN. The independent engineering review disposition remains:

PARTIAL IMPLEMENTATION VERIFIED — BOUNDED P05 COMPLETION AND RETEST REQUIRED.

No P05 closure or P06 progression is claimed. Product Lead approval is required before enabling or validating policy-dependent operational deferrals and escalations. The corrected implementation and evidence package must receive independent reviewer retest.
