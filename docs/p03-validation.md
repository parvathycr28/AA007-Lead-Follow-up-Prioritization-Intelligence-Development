# P03 — Versioned Scoring and Response Deadlines

**Case ID:** AA007
**Product:** Lead Follow-up Prioritization Intelligence
**Phase:** P03 — Versioned Scoring and Response Deadlines
**Branch:** `p03-versioned-scoring-response-deadlines`
**Predecessor accepted commit:** `f20290ae7edae059aa5515a64ec8a05608dfe568`

## 1. Validation purpose

P03 adds versioned working-calendar and response-policy definitions, business-time deadline calculation, eligibility hard gates, initial-response and callback obligations, deadline-state evaluation, and preservation of original clock evidence during replay.

P03 must preserve P02 deterministic scoring behavior, recommendation thresholds, reason codes, and existing API contracts.

This document records local implementation and automated test evidence. It does not represent customer policy approval, production readiness, or final reviewer acceptance.

## 2. Synthetic policy baseline

The implementation uses the following synthetic test configuration:

| Setting | Value |
|---|---|
| Calendar ID | `APEX-WEEKDAY` |
| Calendar version | `1.0.0` |
| Policy ID | `APEX-RESPONSE` |
| Policy version | `1.0.0` |
| Timezone | `Asia/Kolkata` |
| Working days | Monday–Friday |
| Working hours | 09:00–18:00 |
| Fixture holidays | None |
| Initial-response target | 30 business minutes |

The initial-response deadline is calculated from the original accepted intake timestamp.

A callback obligation uses its explicitly committed callback timestamp. It is a separate obligation and does not reuse the initial-response duration.

Due-time equality is handled as follows:

- An unresolved obligation evaluated exactly at its due time is `due`.
- An unresolved obligation evaluated after its due time is `overdue`.
- A resolution timestamp at or before the due time is `on_time`.
- A resolution timestamp after the due time is `late`.

**Approval limitation:** These values are synthetic implementation and validation fixtures. They are not represented as customer-approved operating policy. Customer confirmation is required before operational adoption.

## 3. Implementation evidence

### 3.1 Versioned policy and calendar

- Added immutable working-calendar definition.
- Added immutable response-policy definition.
- Added explicit timezone handling.
- Added business-minute deadline calculation across working-day boundaries.
- Added calendar and policy identifiers and versions to obligation evidence.

### 3.2 Eligibility

- Added explicit eligibility evaluation.
- Missing contact data fails closed.
- Synthetic outreach status `suppressed` fails closed.
- Unknown or missing outreach status fails closed.
- Eligibility is kept separate from the original P02 scoring result.
- Lead detail exposes both `eligible` and `actionable`.

The vocabulary `eligible` and `suppressed` is synthetic until the customer confirms the actual source fields and suppression rules.

### 3.3 Initial-response and callback obligations

- Accepted eligible intake creates an initial-response obligation.
- Initial-response due time is based on the original received timestamp.
- Callback creation uses an explicit committed callback timestamp.
- Callback and initial-response obligations use separate logical sequences.
- Resolution records an explicit resolution timestamp and derives deadline state.
- Resolution creates an audit event.
- Existing P01 obligation creation and retrieval routes remain available.

### 3.4 Replay and evidence preservation

- Original initial-response clock evidence is stored with the accepted intake job payload.
- Worker processing preserves the stored clock snapshot.
- Replay does not recalculate the original deadline using newer policy or calendar definitions.
- Identical source replay does not create duplicate leads, observations, jobs, or initial-response obligations.
- Later source revisions requiring review do not overwrite the accepted lead or create another clock.
- Assignment-field changes are tested not to modify the stored deadline or policy/calendar evidence.

### 3.5 P02 behavior preservation

- Existing scoring logic and recommendation thresholds remain unchanged.
- Original recommendation, score, and reason codes remain available even when eligibility is false.
- Identical fixed inputs produce the same P02 recommendation and explanation evidence.

## 4. P03 validation results

Full backend regression was run against the isolated test database `aa007_p01_test`.

Command:

```bash
python -c "import os, pytest; from dotenv import load_dotenv; from sqlalchemy.engine import make_url; load_dotenv('.env'); url = make_url(os.environ['DATABASE_URL']).set(host='localhost', port=5433, database='aa007_p01_test'); os.environ['P01_TEST_DATABASE_URL'] = url.render_as_string(hide_password=False); raise SystemExit(pytest.main(['-q']))"
```

134 passed, 1 warning in 28.02s

The warning is a Starlette deprecation warning in the callback timestamp validation test. It does not represent a test failure.

## 5. Known implementation boundaries

1. No dedicated reassignment API or service was found. Assignment invariance is verified through a database-level field-change test.
2. The eligibility API exposes `actionable`; frontend rep-queue filtering has not been verified.
3. Aggregate response-deadline reporting is not implemented in P03.
4. The customer must define which logged human responses qualify as satisfying the response clock.
5. Synthetic suppression vocabulary and source-field mapping require customer confirmation.

## 6. Outstanding customer decisions

- Pilot customer and operator scope.
- Qualifying human response definition.
- Working calendar, timezone, holidays and response targets.
- Suppression statuses and their source fields.
- CRM source fields, precedence and commissioned scope.
- Access boundaries and approved RPO, RTO and load.
- Second-profile owner and qualification.

## 7. Database migration evidence

Current migration: `b22c47ec36c7 (head)`.

- `0f3c39f7b2e1` — versioned calendar and policy identifiers on obligations.
- `b22c47ec36c7` — obligation resolution timestamp.

## 8. Validation disposition

- **Local automated regression:** PASS — 134 passed, 1 deprecation warning.
- **Customer policy approval:** OPEN.
- **Dedicated reassignment workflow:** NOT IMPLEMENTED; database-level invariance tested.
- **Frontend rep-queue suppression:** NOT VERIFIED.
- **Aggregate reporting:** DEFERRED.
- **Final P03 reviewer/FDE acceptance:** PENDING.

This document records local implementation and automated test evidence only. It does not claim customer approval or final phase acceptance.
