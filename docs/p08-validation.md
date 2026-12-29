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
