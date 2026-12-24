# APEX — P06 Validation Record

Date: 2026-12-24
Phase: P06 — Team Reporting and Evidence
Requirement: AX-08
Validation reference: P06-V01
Branch: p06/team-reporting-evidence
Status: Engineering validation recorded; independent review pending.

## 1. Validation scope

P06 implements manager-scoped reporting for first-response SLA outcomes,
callback commitments, current backlog, coverage and drill-down evidence.
It provides a manager-only report API, an audited JSON export and a
manager workspace reporting panel.

The report uses the authenticated manager's organization and team.
Callers cannot override the report scope through request parameters.

## 2. P06-V01 synthetic reconciliation fixture

The fixture uses the Monday 23 November 2026, 10:00 cutoff.

| Record | Expected treatment |
|---|---|
| A | First response at 09:18 against 09:20 deadline: on time |
| A callback | Separate callback commitment due at 11:30 |
| B | Due by cutoff, no qualifying response: open breach |
| C | Missing contact data: excluded |
| D | Suppressed outreach: excluded |

Expected first-response denominator: 2.
Expected on-time outcomes: 1.
Expected open breaches: 1.
Expected on-time percentage: 50%.
Expected pending callback commitments: 1.
Expected excluded records: 2.

These are synthetic fixture values, not approved customer policy.

## 3. Validation results

| Check | Expected result | Observed result |
|---|---|---|
| P06 reporting tests | All focused tests pass | 12 passed |
| P06-V01 reconciliation | 1 on time, 1 open breach, 1 callback, 2 exclusions | Passed |
| Zero denominator | Percentage remains undefined | Passed |
| Late qualifying response | Late response is not counted as an open breach | Passed |
| Late-recorded response | Reported separately from cutoff-known outcomes | Passed |
| Correction-linked response | Excluded from confirmed metrics; ambiguous resolution not asserted | Passed |
| Team isolation | Manager sees only own team | Passed |
| Manager authorization | Non-manager report/export access denied | Passed |
| Export audit and minimization | Export is audited and omits raw PII | Passed |
| Deactivated manager | Report and export access denied | Passed |
| Backend regression suite | No regression | 181 passed |
| Alembic migration state | Database at migration head | 383a28863dce |
| Frontend TypeScript | No type errors | Passed |
| Frontend lint | No lint errors | Passed |
| Frontend production build | Build succeeds | Passed |
| Git whitespace validation | No diff-check errors | Passed |

## 4. Reporting semantics and limitations

- The first-response denominator includes eligible initial-response obligations
  due by the selected cutoff.
- Only qualifying response events recorded by the cutoff contribute to
  cutoff-known SLA outcomes.
- Qualifying responses recorded after the cutoff are reported separately.
- Callback obligations are reported separately from the initial-response SLA.
- Response duration is wall-clock elapsed time, not working-calendar duration.
- Correction-linked response evidence is excluded where its meaning is
  ambiguous; correction semantics are not fully implemented.
- Backlog and callback status are current-state snapshots, not reconstructed
  historical states at the selected cutoff.
- No approved at-risk threshold exists; the at-risk value remains undefined.
- Eligibility and suppression vocabulary are based on synthetic fixture
  conventions and are not approved customer mappings.
- AuditEvent has no recorded-at timestamp; historical knowledge-time
  reconstruction for lead-creation audit evidence is therefore limited.
- Export contains drill-down records and scope/cutoff metadata; it is not a
  full copy of every report summary field.
- Zero denominators and incomplete evidence coverage are explicitly surfaced.

## 5. Open customer and product decisions

The following decisions remain open and are not approved by this engineering
validation:

1. Pilot customer and operator scope — Product lead.
2. Qualifying response definition, working calendar and suppression vocabulary
   — Operations owner.
3. CRM source fields, precedence and commissioned scope — Source steward.
4. Access boundaries and approved RPO, RTO and load targets — Platform lead.
5. Second-profile owner and qualification — Product lead.

## 6. Evidence and traceability

Accepted predecessor:
`856832ad4529808168a86daa9bdca2b74dd69599`

P06 entry archive:
`repomix-p06-entry-p05-accepted.xml`

Entry archive SHA-256:
`51cead488b3cdf09a22695960ccac0e2e78ea340479aca514717cf12e29f625f`

Tested implementation commit:
`4184950ecbd7f680b878238fbfabc6ad96d5ee7c`

Final sanitized Repomix archive:
`repomix-p06-team-reporting-final.xml`

Final archive result: 176 files.
Security scan: no suspicious files detected.

Checksum sidecar:
`repomix-p06-team-reporting-final.xml.sha256`

The archive and checksum sidecar are committed together in the evidence
handoff. Verify the committed pair using:
`sha256sum -c repomix-p06-team-reporting-final.xml.sha256`.

## 7. Reviewer disposition and evidence handoff

Reviewer: FDE Engineering Review
Review date: 2026-12-24
Disposition: PASS WITH ACCEPTED LIMITATIONS — EVIDENCE HANDOFF RECONCILIATION REQUIRED

The independent reviewer accepted the P06 engineering implementation and
P06-V01 functional assessment. The reported automated test results are
developer-executed evidence; independent execution of the test suite was not
performed. No application-source changes are required for this evidence-only
reconciliation.

Accepted limitations recorded in docs/gap-analysis.md:
- P06-G01 — Historical backlog and callback reconstruction is incomplete;
  these are current-state snapshots.
- P06-G02 — Response durations use wall-clock time, not working-calendar time.
- P06-G03 — Ambiguous correction-linked evidence is excluded; full correction
  reconciliation is deferred.
- P06-G04 — At-risk thresholds, parts of the historical evidence basis, and
  complete summary-field export remain unqualified or incomplete.

Engineering implementation: ACCEPTED.
Evidence handoff: pending commit and successful checksum verification of the
final archive and matching SHA-256 sidecar.
P06 closure: PASS WITH ACCEPTED LIMITATIONS, subject to evidence verification.
P07: AUTHORIZED SUBJECT TO PUBLISHED PHASE REQUIREMENTS, ACCEPTED P06 BASELINE
VERIFICATION, FRESH SANITIZED ENTRY REPOMIX, GAP ANALYSIS, AND NORMAL ENTRY GATES.

Customer/product decisions listed in Section 5 remain open; synthetic fixture
assumptions are not approved production policy.

## 3A. Focused automated test traceability

The following test functions provide the focused P06 evidence:

| Test function | Validation purpose |
|---|---|
| `test_p06_report_requires_authentication` | Unauthenticated report access denied |
| `test_p06_export_requires_authentication` | Unauthenticated export access denied |
| `test_p06_report_rejects_rep_role` | Representative cannot access manager report |
| `test_p06_export_rejects_rep_role` | Representative cannot export manager report |
| `test_p06_manager_can_read_scoped_report` | Authorized manager report access |
| `test_p06_manager_export_is_audited_and_pii_minimized` | Export audit and field minimization |
| `test_p06_deactivated_manager_cannot_read_or_export` | Deactivated manager access denied |
| `test_p06_v01_monday_1000_reconciliation_fixture` | P06-V01 synthetic reconciliation |
| `test_p06_zero_denominator_percentage_is_undefined` | Zero-denominator handling |
| `test_p06_late_qualifying_response_is_not_an_open_breach` | Late response classification |
| `test_p06_correction_linked_response_is_excluded_from_confirmed_metrics` | Ambiguous correction evidence exclusion |
| `test_p06_manager_report_isolated_from_other_team` | Team-scope isolation |

Focused test command:
`backend/.venv/Scripts/python.exe -m pytest backend/tests/test_p06_reporting.py -q`

Observed result: 12 passed.
