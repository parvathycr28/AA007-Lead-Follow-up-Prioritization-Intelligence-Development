# P07 Validation — Optional Explanation Operating Controls

## Phase
P07 — Optional Explanation Operating Controls

## Scope
AX-09: Optional configured AI wording with deterministic fallback and limited evidence.

The implementation keeps deterministic workflow decisions authoritative. Explanation enhancement is opt-in and downstream of the business decision.

## P07-V01 — Provider-mode validation

| Scenario | Test behavior | Expected result |
|---|---|---|
| Provider off | Provider configuration unavailable | Deterministic fallback; no provider client call |
| Valid mock | Mock returns structurally valid wording | Explanation wording may change |
| Timeout | Mock raises a timeout exception | Deterministic fallback |
| Malformed output | Mock returns empty or malformed output | Deterministic fallback |
| Unsupported output | Mock omits the required action or score | Deterministic fallback |

The tests compare the deterministic recommendation and structured explanation evidence across provider modes.

## Durable worker integration

A database-backed worker integration test executes equivalent intake workflows with explanation enhancement disabled and enabled using a mocked provider.

The test verifies:
- Recommendation and priority score remain equivalent.
- Eligibility and reason codes remain equivalent.
- Initial response-clock evidence remains equivalent, excluding generated obligation identifiers.
- Agent sequence and normalized agent outputs remain equivalent.
- Only explanation wording and provider execution metadata differ.
- Both initial-response obligations retain the expected Friday-to-Monday deadline of 23 November 2026 at 09:20 Asia/Kolkata.
- Both workflow jobs complete.
- Persisted audit recommendation, score, and normalized response-clock evidence remain equivalent.

## P07-V01 durable scenario/provider matrix reconciliation

The bounded test `test_p07_v01_durable_scenario_provider_matrix` executes the four existing synthetic scenarios (A–D) through durable worker processing in five provider modes: provider off, valid mock, timeout, malformed output, and unsupported output. This exercises 20 scenario/mode combinations without a live provider request or additional application features.

The test verifies durable job completion, persisted workflow status and explanation trace, provider evidence allowlisting, and deterministic decision fields. Across modes it compares recommendation, priority score, eligibility, reason codes, initial response-clock evidence (normalizing generated obligation identifiers), agent sequence, and actionable queue membership/order. Eligible A/B records appear with their expected 23 November 2026 deadlines (09:20 and 09:30 Asia/Kolkata); contact-unavailable C and suppressed D are excluded from the actionable queue. Provider wording and execution metadata are the permitted differences.

Targeted developer result: `python -m pytest backend/tests/test_p02_intake.py::test_p07_v01_durable_scenario_provider_matrix -q -s` — **1 passed in 4.81s**. This is one test function exercising 20 combinations, not 20 separately collected pytest cases.

## Automated test results

Results observed during P07 implementation:

| Check | Result |
|---|---|
| Gemini explainer tests | 17 passed |
| Existing durable worker integration test | 1 passed |
| Durable A–D × five-mode matrix test | 1 passed (20 combinations) |
| Full backend regression suite, after matrix addition | 194 passed in 66.35s (2026-12-28) |
| Frontend TypeScript check | Passed |
| Frontend lint | Passed |
| Frontend production build | Passed |

The full backend suite was run after the durable worker integration test was added. The frontend checks were run successfully; no frontend source changes are part of this P07 implementation.

## Provider and environment boundaries

- Gemini behavior was tested using mocks.
- No live Gemini API request or live-provider integration test is claimed.
- The default `LLM_EXPLANATION_ENABLED` setting is `false`.
- The actual API key remains in local environment configuration and is not committed.
- No database migration is included in this change.

## Security and evidence handling

The external explanation request uses an explicit structured evidence allowlist:
- Recommendation action.
- Priority score.
- Score breakdown.
- Triggered business rules.
- Executed-agent information.

Free-text supporting reasons and the lead identifier are excluded from the provider request.

Provider response validation checks response type, format, length, and the presence of the exact action and priority score. This is structural validation; it does not independently prove semantic entailment for every generated statement.

Provider failures and rejected responses use deterministic fallback. Trace metadata records status, provider, model, reason, and latency. The recorded latency includes client setup and response validation; it is not a provider-only latency measurement.

## Outstanding limitations and decisions

- Live provider behavior has not been verified.
- Semantic entailment of generated wording is not independently established.
- Provider latency metadata includes local setup and validation overhead.
- Provider enablement remains an explicit deployment decision; the default remains disabled.

## Evidence status

The results above are developer-executed local test results. The bounded matrix and full backend suite were rerun on 2026-12-28; the 194-test suite includes the matrix test. They are not an independent reviewer execution or a commissioned production validation.

The P07 implementation source commit is `483d0f6` (`Complete P07 optional explanation operating controls`). The bounded P07-V01 validation test and reconciled documentation were committed at `e24de62`. The final sanitized handoff archive is `repomix-p07-bounded-validation.xml`; its SHA-256 is recorded in the matching `repomix-p07-bounded-validation.xml.sha256` sidecar.
