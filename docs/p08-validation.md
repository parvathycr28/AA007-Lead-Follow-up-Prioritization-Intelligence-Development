# APEX — P08 Validation Record

## Phase
P08 — Read-only CRM Feed and Reconciliation

## Requirement
AX-10: Support one approved read-only CRM connector, scoped mapping,
replay and stale-source behavior.

## Qualification status
P08-V01: NOT_RUN.
Provider qualification: OPEN.
No customer-approved CRM provider, commissioned sandbox, source mapping,
or customer-specific precedence policy has been established in the
available project evidence.

## Source and evidence lineage

- Accepted P07 predecessor merge: `fc3d3e7`.
- Accepted P07 evidence commit: `2c404a48045839dbdc12e0eb3567881cd32e23a5`.
- P07 accepted entry archive: `repomix-p08-entry-p07-accepted.xml` (checksum verified).
- P08 implementation and test commit: `4dfbf829a8fc82548d06147476b779465fd14a69`.
- P08 validation archive: `repomix-p08-validation.xml`; its SHA-256 is recorded in the accompanying sidecar and final handoff.
- Reviewer disposition: pending independent review; no P08 acceptance is claimed.

## 1. Scope and boundaries

P08 is limited to controlled, read-only ingestion from one customer-approved
CRM connection. The implementation must preserve the existing manual and CSV
intake paths independently of connector availability.

The connector may retrieve source records and source metadata. It must not
write to the CRM, create or schedule external activities, contact leads, or
perform other external business actions.

Provider-neutral engineering contracts and synthetic tests may be developed
before provider selection. They do not qualify a live provider or establish
customer approval.

## 2. Required behavior

- Scope each connection, mapping, import, source identity and cursor to its
  owning organization and approved team boundary.
- Keep source occurrence time separate from observation and local recording
  time.
- Identify a source record using an approved stable external identity.
- Treat an exact replay of the same source identity, revision and payload as
  an idempotent no-op.
- Preserve changed-payload conflicts for the same source revision as
  reviewable evidence; do not silently replace accepted data.
- Retain older or out-of-order source revisions as evidence without allowing
  them to overwrite newer accepted state.
- Make cursor/checkpoint advancement recoverable and atomic with durable
  receipt of the corresponding source events, or use an equivalent
  replay-safe design.
- Represent interrupted imports, revoked credentials, stale source data and
  unknown provider outcomes explicitly.
- Keep connector health and source freshness separate from business
  acknowledgment, lead eligibility, recommendation and obligation clocks.
- Preserve audit attribution, correlation and organization-scoped
  idempotency.
- Keep secrets out of audit evidence, ordinary logs, source snapshots and
  API responses.

## 3. P08-V01 — Read-only feed reconciliation

| Test case | Evidence status | Observed result and boundary |
|---|---|---|
| Exact page replay | PASS | `test_p08_exact_page_replay_returns_original_receipt_without_advancing_cursor` verifies original receipt/run identity, one source event, unchanged cursor, and unchanged downstream lead, observation, obligation and workflow-job counts. Synthetic bounded case only. |
| Same revision, changed payload | PASS | `test_p08_same_revision_changed_payload_is_retained_as_review_conflict` retains a changed payload as review evidence without replacing accepted state. The parametrized within-page test verifies both input orders: both conflicting payloads are retained for review, neither is accepted, and no lead or source observation is created. |
| Duplicate source revision | PASS | Same-page and new-page duplicate tests verify duplicate handling without inserting another source event. |
| Distinct revisions / possible out-of-order arrival | PASS | `test_p08_distinct_revisions_are_retained_for_review_without_chronology_assumption` retains a distinct revision for review and verifies the previously accepted lead is unchanged. It deliberately does not qualify provider chronology or identify which revision is newer. |
| Newer revision acceptance | NOT_RUN | No approved provider revision semantics or automatic update policy has been established. |
| Interrupted import / checkpoint recovery | NOT_RUN | Atomic bounded page persistence is exercised, but interruption and recovery across an unknown outcome are not demonstrated. |
| Unknown import outcome | NOT_RUN | No recovery protocol for an ambiguous provider response has been qualified. |
| Cursor continuation and recovery | NOT_RUN | Cursor version advancement and stale-version rejection are tested; provider cursor continuation/recovery is not. |
| Credential revoked | NOT_RUN | Synthetic credential references do not demonstrate actual revocation, rotation or secure secret management. |
| Stale source | NOT_RUN | No freshness threshold or stale-source operating behavior is qualified. |
| Mapping validation and review | PASS | Tests cover incomplete/unsupported and duplicate normalized targets, audited review, and reviewed-mapping immutability. Customer mapping approval remains open. |
| Cross-organization/team access | PASS | Tests cover selected connection and mapping scope boundaries. This is not evidence for every import, cursor and source-record access path. |
| Manual/CSV continuity during connector failure | NOT_RUN | The full backend regression passes, but no dedicated test simulates connector failure/revocation while exercising manual and CSV intake. |
| Read-only enforcement | PASS | The ingestion audit records `write_back=False`; no provider mutation operation is implemented in this bounded synthetic path. This is not live-provider qualification. |

All tests must verify both durable source evidence and business-side effects.
Where applicable, assert counts and identities for source observations,
leads, workflow jobs, initial obligations and audit events.

## 4. Source identity, chronology and mapping decisions

The existing `SourceObservation` model records organization, source,
external record ID, source revision, payload hash, payload snapshot,
observation time and recording time.

The existing intake path already supports organization-scoped source
identity, exact-revision replay detection, changed-payload conflict handling
and review of unseen revisions. These foundations do not by themselves
establish source revision chronology, connector cursor recovery, credential
revocation or freshness policy.

The following remain customer/product decisions and must not be inferred
from synthetic fixtures:

- Approved CRM provider, customer and connection scope.
- Stable external identity fields and source-to-internal field mappings.
- Source-of-truth and field precedence rules.
- Source steward and review ownership for ambiguous/conflicting updates.
- Mapping-review separation of duties, including whether creators may review their own mappings.
- Approved source chronology/version semantics.
- Freshness thresholds and stale-source operational treatment.
- Credential storage/rotation mechanism and access policy.
- Recovery, retention, capacity and operational service targets.

## 5. Security and operational boundaries

- Reuse authenticated application actors and server-side organization/team
  authorization.
- Do not accept organization or team scope solely from untrusted request
  payloads.
- Do not persist third-party credentials in plaintext or place them in
  audit snapshots, logs, import payloads or responses.
- A credential reference is not proof that a secure secret-management
  integration exists.
- The connector is read-only; no write-back endpoint or provider mutation
  operation is in scope.
- Connector failures must not disable manual or CSV intake.
- Preserve explicit exception ownership and traceable import outcomes.

### Current implementation boundary

The current page-ingestion endpoint accepts records and the next cursor
reference from the authenticated application caller. It does not yet fetch
records through an authenticated, customer-approved CRM provider adapter.
The cursor reference is persisted as a string; no credential-vault or
server-managed cursor-resolution integration has been demonstrated.

The simulated ingestion test fixture directly sets connection and mapping
activation state in the database and uses synthetic credential and cursor
references. These tests exercise bounded persistence, scoping, replay and
conflict behavior only. They do not validate public activation, provider
authentication, secure cursor storage, credential revocation or live-provider
qualification.

Accordingly, production CRM ingestion must remain disabled until the
provider adapter, secure credential/cursor handling and customer-approved
sandbox are implemented and qualified. Do not interpret simulated test
success as provider acceptance.

## 6. Evidence status and qualification

| Evidence item | Status |
|---|---|
| Bounded synthetic P08 service tests | PASS — developer-executed, bounded |
| Exact page replay and downstream duplicate-side-effect check | PASS — bounded synthetic case |
| Same-revision changed-payload conflict | PASS — bounded synthetic cases |
| Distinct-revision review without chronology assumption | PASS — bounded synthetic case; chronology qualification remains NOT_RUN |
| Mapping validation and selected scope authorization | PASS — bounded synthetic cases |
| Stale cursor-version rejection | PASS — bounded synthetic case; continuation/recovery remains NOT_RUN |
| Interrupted import and checkpoint recovery | NOT_RUN |
| Credential revocation behavior | NOT_RUN |
| Stale-source behavior | NOT_RUN |
| Manual/CSV continuity during connector failure | NOT_RUN |
| Commissioned provider sandbox validation | OPEN — provider and sandbox not approved |

Synthetic tests may establish bounded local engineering behavior only.
They must not be described as commissioned CRM, customer acceptance,
credential-vault, or live-provider evidence.

## 7. Execution record

### Developer-executed synthetic implementation checks — 2026-12-30

| Check | Command | Observed result |
|---|---|---|
| P08 exact page replay | `python -m pytest tests/test_p08_crm.py::test_p08_exact_page_replay_returns_original_receipt_without_advancing_cursor -q` | 1 passed in 3.74s |
| P08 CRM service tests | `python -m pytest tests/test_p08_crm.py -q` | 38 passed in 27.94s |
| Full backend regression suite | `python -m pytest tests -q` | 232 passed in 111.81s |

These results apply to the developer's uncommitted P08 working-tree candidate.
The replay test compares downstream persisted counts before and after exact
page replay for leads, source observations, obligations and workflow jobs.
The test fixture does not create an obligation, so this establishes no
additional obligation on replay in that fixture; it does not establish
obligation creation or replay behavior for an eligible lead.

The CRM test inventory also covers selected authentication and organization/
team scope controls, mapping validation and review, default-disabled
ingestion, stale cursor-version rejection, source-revision deduplication,
and changed-payload conflict retention. Within-page same-revision conflicts are order-independent: both records enter review and neither creates a lead or source observation. Distinct revisions are routed to
review without asserting provider chronology. These are bounded synthetic
application tests, not provider qualification.

The full backend regression is evidence that the existing test suite,
including manual and CSV intake tests, passes on this candidate. It is not a
dedicated simulation of connector outage, credential revocation or stale
source while manual/CSV intake is operating.

The P08 implementation and synthetic tests are committed as `4dfbf829a8fc82548d06147476b779465fd14a69`.
The developer-executed test results above were obtained on the working-tree
candidate immediately before this implementation commit. The committed
implementation is the source revision for the P08 validation archive.

P08-V01 acceptance remains NOT_RUN. Provider qualification remains OPEN.

For each further executed check, record:

- Named owner and tester.
- Accepted predecessor and exact tested commit.
- Test fixture and version, including whether synthetic or commissioned.
- Exact command or action.
- Expected and observed result.
- Artifact location and reviewer.
- Any remediation and retest as separate entries.

Do not change a NOT_RUN or OPEN status without corresponding evidence.
Use only PASS, FAIL, BLOCKED, NOT_RUN or reviewer-accepted NOT_APPLICABLE.

## 8. Closure requirements

P08 closure requires a runnable bounded capability, verified persistence and
audit reconciliation, replay-safe recovery, organization/team authorization,
manual/CSV continuity, explicit treatment of unresolved exceptions and
freshness, and review of all remaining limitations.

If no approved provider and commissioned sandbox are available, provider
qualification must remain OPEN. Synthetic engineering validation must not be
used to claim live-provider acceptance.

The final handoff must identify the exact tested commit and include a fresh,
sanitized Repomix archive generated from that exact revision with a verified
SHA-256 sidecar. Reviewer disposition must refer to that exact candidate.


## 9. Bounded completion evidence — 2026-12-30

### Candidate status and interpretation

This section supersedes the earlier `NOT_RUN` descriptions for the specific
synthetic behaviors listed below. Earlier execution records remain historical
and are not rewritten.

The bounded synthetic completion work is developer-executed evidence. It is
not independent reviewer verification, commissioned-provider qualification,
customer acceptance, or production authorization.

P08-V01 overall status remains **NOT_RUN pending complete candidate
validation and reviewer disposition**. Provider qualification remains OPEN.
Production CRM activation remains unauthorized.

### G02 — Identity, revisions and chronology

- `test_p08_newer_then_older_revisions_do_not_regress_accepted_source_state`
  verifies that the tested newer-then-older sequence does not regress
  accepted source state.
- Existing distinct-revision review tests continue to route revisions for
  review rather than infer provider chronology.
- Customer-approved stable identity, revision semantics, field precedence,
  automatic update policy and source-steward decisions remain OPEN.

### G04/G05 — Scoped synthetic adapter and operational attribution

- `SyntheticCRMProviderAdapter` exercises the existing canonical
  `P08CRMService.ingest_page` transaction path and shared intake pipeline.
- `test_p08_synthetic_adapter_continues_from_persisted_cursor` verifies
  sequential cursor continuation and terminal exhaustion.
- `test_p08_status_and_revocation_enforce_team_scope_and_manager_role`
  verifies selected manager-role and team-scope boundaries for status and
  revocation.
- `test_p08_revocation_blocks_synthetic_retrieval_without_mutating_ingested_state`
  verifies revocation audit attribution, source-steward evidence, blocked
  retrieval, unchanged accepted source state, cursor, receipts, leads and
  obligations, and idempotent repeated revocation.
- These tests do not establish a credential vault, live provider
  authentication, comprehensive authorization coverage or customer-approved
  operational ownership. G04 customer/operational decisions remain OPEN.

### G06 — Interrupted import and unknown outcome recovery

Developer-executed tests passed:

- `test_p08_interrupted_page_rolls_back_and_identical_retry_commits_once`
  verifies rollback on a simulated pre-commit interruption and successful
  identical retry.
- `test_p08_committed_page_with_lost_response_recovers_original_receipt`
  verifies recovery of the original receipt after commit succeeds but the
  response is lost.
- `test_p08_synthetic_adapter_resumes_after_interruption_between_pages`
  verifies that an interruption after page one does not advance the
  checkpoint, and retry resumes at page two without duplicating page one.
- `test_p08_synthetic_adapter_continues_from_persisted_cursor` verifies
  ordinary multi-page continuation and terminal exhaustion.

These are controlled synthetic failure simulations, not tests of a live
provider's network, cursor or delivery semantics.

### G07 — Simulated credential revocation

`test_p08_revocation_blocks_synthetic_retrieval_without_mutating_ingested_state`
passed. It verifies the application-level revoked state blocks subsequent
synthetic retrieval and preserves accepted records, obligations, receipts
and checkpoint state. It also verifies an attributable audit event and that
repeated revocation does not create another revocation audit event.

Real credential revocation, rotation, vault integration and provider-side
access termination remain unqualified.

### G08 — Connector freshness

`test_p08_connection_freshness_uses_controlled_clock_and_sla` passed.
It verifies the configured freshness SLA at 299, 300 and 301 seconds after
the last successful retrieval, and verifies that a failed next-page attempt
does not refresh `last_successful_sync_at` or advance the cursor.

This is connector freshness evidence only. It does not change or qualify
lead eligibility, recommendation, response deadlines or obligation clocks.
Customer-approved freshness thresholds and operational stale-source
treatment remain OPEN.

### G09 — Eligible lead and obligation replay

`test_p08_eligible_crm_lead_replay_preserves_initial_obligation` passed.
Using a test-only eligibility decision at the shared intake boundary, it
verifies initial obligation creation and exact page replay preservation of
lead identity, source observation, workflow job, obligation identity and
deadline, with no additional downstream records.

The test-only eligibility seam does not add eligibility fields to the CRM
provider payload or mapping and does not establish provider-supplied
eligibility semantics.

### G10 — Manual and CSV continuity

`test_p08_manual_and_csv_intake_remain_available_after_crm_revocation`
passed. It verifies manual and CSV intake can each stage and process leads
while the CRM connection remains revoked.

This is a bounded application test, not a production availability or
operational service-level guarantee.

### Current disposition

| Requirement | Bounded synthetic evidence | Remaining boundary |
|---|---|---|
| G01 Provider/customer qualification | OPEN | Approved provider, customer scope and commissioned sandbox |
| G02 Identity/chronology/mapping | PARTIAL | Customer/source-steward decisions and approved semantics |
| G03 Recovery/revocation/freshness | PARTIAL | Vault integration, real provider semantics, policies and operational targets |
| G04 Authorization/ownership | PARTIAL | Selected scope and audit tests; customer operating ownership remains open |
| G05 Synthetic provider adapter | IMPLEMENTED / TESTED | Synthetic adapter only; no live provider qualification |
| G06 Interrupted/unknown outcome recovery | TESTED | Controlled synthetic failure and retry cases |
| G07 Revocation behavior | TESTED | Application-level simulated revocation only |
| G08 Freshness behavior | TESTED | Controlled synthetic clock and configured SLA |
| G09 Eligible obligation replay | TESTED | Test-only eligibility seam; bounded replay case |
| G10 Manual/CSV continuity | TESTED | Bounded application test |
| G11 Cumulative documentation | UPDATED | Reviewer confirmation still required |

### Final developer test execution — 2026-12-30

- `python -m pytest tests/test_p08_crm.py -q` — **49 passed in 19.96s**.
- `python -m pytest tests -q` — **243 passed in 57.80s**.
- The full backend regression run includes the P08 CRM module tests.

### Validation still required before handoff

- Verify migration state and repository consistency.
- Run `git diff --check` and inspect the final diff.
- Regenerate the sanitized Repomix evidence archive from the exact final
  candidate revision and verify its SHA-256 sidecar.
- Obtain reviewer confirmation against that exact candidate.

No independent reviewer execution, complete migration re-execution,
independent raw-byte checksum recalculation or exhaustive Sets 01–04
comparison is claimed by this developer record.

P08 closure and P09 progression remain pending reviewer disposition.
Production activation remains unauthorized.
