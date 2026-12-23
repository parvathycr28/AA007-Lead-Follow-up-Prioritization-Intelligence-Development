# APEX — P05 Validation Record

Date: 2026-12-23
Phase: P05 — Manager Ownership and Escalations
Requirement: AX-07
Validation reference: P05-V01
Branch: p05/reviewer-gap-closure

## Validation scope

This record covers the fail-closed deferral boundary, durable escalation-task queue schema, separate escalation worker infrastructure, and regression validation. Policy-dependent deferral and escalation execution remain disabled.

The tests were run against the working tree on the branch above. The exact final tested commit must be recorded after all documentation and source changes are committed. The working tree was not clean during this validation.

## Requirements and observed results

| Check | Observed result | Evidence |
|---|---|---|
| Focused P05 manager API and worker tests | PASS — 18 passed (10 manager API, 8 worker) | `python -m pytest -q tests/test_p05_manager_api.py tests/test_p05_escalation_worker.py` |
| Full backend regression | PASS — 168 passed | `python -m pytest -q` |
| Python syntax checks | PASS | `python -m py_compile app/db/models/escalation_tasks.py app/p05_escalation_worker.py tests/test_p05_escalation_worker.py` |
| Worker CLI help | PASS | `python -m app.p05_escalation_worker --help` |
| Alembic migration heads | PASS — one head, `383a28863dce` | `alembic heads` |
| Application database revision | PASS — `383a28863dce` | `alembic current` |
| Test database revision | PASS — `383a28863dce` | `alembic current` against `aa007_p01_test` |
| Frontend TypeScript | PASS | `npx tsc --noEmit` |
| Frontend lint | PASS | `npm run lint` |
| Frontend production build | PASS | `npm run build` |
| Whitespace/error check | PASS | `git diff --check` |
| Out-of-scope deferral denial | PASS — HTTP 404; obligation unchanged; denial audit recorded | `test_out_of_scope_deferral_is_denied_and_audited` |
| Deferral without approved policy | PASS — rejected with HTTP 409; no deferral row; due time and row version unchanged; audit event recorded | `test_deferral_is_blocked_without_approved_policy` |
| Escalation without approved policy | PASS — rejected with HTTP 409; no alert persisted | `test_escalation_api_creation_is_blocked_pending_policy_approval` |

## Corrections and boundaries

- Added a manager deferral API request boundary.
- Deferral remains disabled pending approved duration, limit, and approval rules.
- A blocked deferral request is audited and does not alter the obligation deadline or row version.
- Escalation creation remains disabled pending approved levels, thresholds, and recipient routing.
- The existing escalation creation and idempotency implementation is behind an unconditional rejection. Successful alert creation and replay have not been verified.
- Added a separate durable escalation-task queue and worker module. Worker tests verify queued-task claiming, lease assignment, expired-lease recovery, retry scheduling with backoff, terminal failure at the attempt limit, worker ownership checks, and fail-closed handling.
- The default worker handler deliberately rejects policy-dependent escalation execution because no approved escalation policy or recipient routing exists. It does not create an escalation alert or send a notification. The infrastructure tests do not establish successful escalation creation, alert replay, or exactly-one-alert behavior.
- The cumulative gap analysis was corrected to remove the unsupported claim that repeated successful escalation creation returns an existing alert.

## Outstanding acceptance gaps

- P05-G01: operational deferral workflow, policy validation, atomic version checks, successful idempotent persistence, and deadline evidence.
- P05-G02: approved and governed escalation creation, recipient validation, durable creation/replay, and delivery boundary.
- P05-G03: worker queue, lease, retry, and expired-lease recovery infrastructure is implemented and tested. End-to-end recovery of an approved escalation through alert creation, without duplicate logical alerts, remains unverified.
- P05-G04: complete P05-V01 evidence, including the two-manager race, out-of-scope denial, worker interruption/retry, and exactly one logical escalation alert after recovery.

## Customer and Product Lead decisions

No Product Lead approval of an isolated synthetic policy has been evidenced. The instruction to proceed was not treated as policy approval.

The following decisions remain open:
- Deferral durations, limits, and approval rules.
- Escalation levels and thresholds.
- Escalation recipients and routing.
- Notification/delivery channel.

No unapproved operational policy has been activated.

## Reviewer disposition

Independent review disposition remains:

PARTIAL IMPLEMENTATION VERIFIED — P05 OPEN.

Bounded completion and independent retest are required. P05 closure and P06 progression are not claimed.

## Source and archive traceability

- Predecessor P05 merged baseline: `f370e3ac9f0049828e222212c8569d659a618467`.
- P05 tested implementation predecessor: `20bf41efaa3a51e13feb9736412ef467f18615f3`.
- Reviewer-gap closure branch base: `cf0122b1eaa25cf4dbb9a03e9fc1cc58e418e3b2` (`Preserve P05 evidence archive integrity`).
- Final tested source commit: `c8866e9a8a655fba0748754d5b6f90bdf5bb77f1` (`Add durable P05 escalation worker recovery`).
- Fresh reviewer-gap Repomix archive: `repomix-p05-reviewer-gap-closure.xml` (159 files, 199,786 tokens, 831,600 characters; 831,813 bytes); generated from source snapshot commit `75e83b989fc5fe6d3fc47760e559711e87b03682`. Security scan: no suspicious files detected. SHA-256: `0604b5a8400ef1fbcc4d0bf99e93387aca46c8cb81c6862883cbbc21e9470420`.
- Migration added on this branch: `383a28863dce` (`down_revision=4dda9388cd92`), creating the durable `escalation_tasks` queue.
- Worker test cases: claim and lease; expired-lease recovery; retry backoff; maximum-attempt terminal failure; ownership protection; fail-closed default handler; transient-handler retry; invalid lease configuration.
- Database drift observed during migration generation: live `escalation_alerts.recipient_user_id` is nullable in both application and test databases, while the existing model/migration definition is non-nullable. Both databases had zero escalation-alert rows and zero null recipients at inspection. The unrelated drift was not changed by this migration and must be reconciled separately.
- Fresh archive for this reviewer-gap closure branch: pending final commit and regeneration.
- Reviewer: pending independent retest.
