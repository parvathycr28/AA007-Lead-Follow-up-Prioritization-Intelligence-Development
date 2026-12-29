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

| Test case | Expected result |
|---|---|
| Exact replay | No duplicate accepted lead, source observation, workflow job or obligation |
| Same revision, changed payload | Conflict is retained for review; accepted state is not silently overwritten |
| Older revision arrives late | Historical evidence is retained; accepted newer state does not regress |
| Newer revision arrives | Chronology and approved mapping rules determine whether it is accepted or routed for review |
| Interrupted import | Durable events can be replayed safely; checkpoint does not skip uncommitted events |
| Unknown import outcome | State is explicit and recoverable; retry does not duplicate business obligations |
| Credential revoked | Import is blocked, revocation is visible, and manual/CSV intake remains usable |
| Stale source | Freshness is exposed separately from business follow-up state |
| Cross-organization/team access | Unauthorized connection, mapping, import and source data access is denied |
| Manual/CSV continuity | Existing manual and CSV workflows continue when the connector is unavailable |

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
| Exact replay and duplicate-obligation checks | NOT_RUN |
| Out-of-order revision checks | NOT_RUN |
| Interrupted import and checkpoint recovery | NOT_RUN |
| Credential revocation behavior | NOT_RUN |
| Stale-source behavior | NOT_RUN |
| Cross-scope authorization | NOT_RUN |
| Manual/CSV continuity regression | NOT_RUN |
| Commissioned provider sandbox validation | OPEN — provider and sandbox not approved |

Synthetic tests may establish bounded local engineering behavior only.
They must not be described as commissioned CRM, customer acceptance,
credential-vault, or live-provider evidence.

## 7. Execution record

### Developer-executed synthetic implementation checks — 2026-12-29

| Check | Command | Observed result |
|---|---|---|
| P08 CRM service tests | `python -m pytest tests/test_p08_crm.py -q` | 37 passed in 26.05s |
| Full backend regression suite | `python -m pytest tests -q` | 231 passed in 105.99s |
| Python compilation | `python -m py_compile app/services/p08_crm_service.py tests/test_p08_crm.py` | Passed |
| Whitespace checks | `git diff --check` and `git diff --cached --check` | Clean |

These results apply to the developer's uncommitted P08 working-tree candidate,
based on branch HEAD `46b8b0ae186678b3e5ca3fb2204a35a08eea2944`.
The P08 changes themselves were not represented by that commit.
They are synthetic local engineering evidence, not an exact committed
revision, commissioned provider test, or independent reviewer result.

The P08 CRM suite exercises the bounded cases identified in its test
inventory, including authentication and selected scope controls, mapping
review, default-disabled ingestion, replay, conflicts, cursor-version
rejection and database mapping immutability. It does not establish live
provider authentication, credential revocation, interrupted-import
recovery, freshness qualification, or manual/CSV continuity.

P08-V01 acceptance therefore remains NOT_RUN. Provider qualification
remains OPEN.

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
