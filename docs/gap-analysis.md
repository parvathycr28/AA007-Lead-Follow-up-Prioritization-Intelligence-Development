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
- P05: authorized subject to approved entry gates.

## P05 — Manager Ownership and Escalations

### Scope
P05 introduces manager-scoped unassigned and overdue queues, governed reassignment, explicit escalation creation, and durable in-app escalation records.

### Customer Decisions Pending
The following policy values have not been supplied or approved:
- Permitted deferral durations and limits.
- Escalation levels and triggering thresholds.
- Escalation recipients and routing rules.

No defaults have been invented. Policy-driven automatic deferrals and escalations remain inactive until these decisions are approved. The current UI exposes no deferral action.

### Implementation Boundaries
- Reassignment preserves the obligation's original due time and policy/calendar versions.
- Escalation records are durable and idempotent for an obligation revision and escalation level.
- Escalation creation currently requires an explicit manager action, level, and recipient.
- Automated threshold evaluation, worker-driven escalation retries, and notification delivery are not implemented.
- The existing workflow worker is not treated as an escalation worker.
- The complete P05-V01 worker-interruption/retry scenario remains unverified.

### Validation
- P05 manager API tests: 8 passed.
- Full backend suite: 158 passed.
- Frontend TypeScript, lint, and production build: passed.
- Alembic: one head, 4dda9388cd92.
- Reassignment race test: exactly one concurrent assignment succeeds.
- Out-of-scope reassignment is denied and audited.
- Reassignment preserves the original due time.
- Repeated identical escalation creation returns the existing alert.

### Disposition
Pending reviewer confirmation. P05-V01 is not fully closed while worker-driven escalation retry and the outstanding customer policy decisions remain unresolved.
