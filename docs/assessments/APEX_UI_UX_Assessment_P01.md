# APEX — UI/UX Assessment (P01 Baseline)

- **Project:** APEX — Enterprise Lead Response & Follow-up Operations
- **Case ID:** AA007
- **Assessment type:** Assessment only — no implementation or scope change
- **Baseline phase:** P01 — Durable Data, Scope and Audit
- **Reviewed commit:** `f031a4e4da420eec82cd5ca905dd52cf17c53efe`
- **Assessment branch:** `assessment/ui-ux-p01`
- **Assessment date:** 2026-12-05
**Repository:** https://github.com/parvathycr28/AA007-Lead-Follow-up-Prioritization-Intelligence-Development

---

## 1. Executive summary

The accepted P01 frontend is a scenario-driven lead-prioritization demonstration. It communicates the deterministic recommendation, score, reasons, engagement evidence, workflow execution and technical traceability. These are useful foundations for explaining why a lead receives a particular recommendation.

It is not yet a complete daily sales operations workspace. The first interaction is selecting and running a sample scenario rather than opening an assigned work queue. The inspected frontend does not provide the complete rep workflow for recording outreach, resolving an obligation, scheduling a callback or recording a disposition. It also does not provide the manager workflow for reviewing unassigned and overdue work, reassigning ownership or examining team-level response performance.

P01 adds durable, authenticated, organization/team-scoped backend records and APIs. The accepted frontend still uses the legacy demonstration routes rather than the P01 `/api/v1/` routes. Therefore, backend capability must not be confused with an implemented user-facing workflow.

The approved roadmap gives a clear progression:

- P02: manual and CSV intake.
- P03: versioned scoring, business-hour SLA, due and suppression logic.
- P04: rep workspace, action history, callbacks and dispositions.
- P05: manager queue, ownership, escalation and exception controls.
- P06: team metrics, drill-down, exports and data freshness.
- P07: optional explanation provider and deterministic fallback.
- P08: one approved read-only CRM adapter and assisted source reconciliation.

The assessment recommends preserving the existing explainability strengths while evolving the interface in the approved sequence. It does not recommend changing phase order or adding unapproved capabilities.

## 2. Assessment basis and method

### 2.1 Sources reviewed

1. Accepted P01 source baseline at commit `f031a4e4da420eec82cd5ca905dd52cf17c53efe`.
2. `frontend/src/App.tsx` and `frontend/src/App.css` from that baseline.
3. `backend/app/main.py`, legacy lead routes and P01 lead/obligation route modules.
4. P01 API models, database models and `docs/p01-validation.md`.
5. APEX Set 01 — Enterprise Product Bible, particularly:
   - `01_PRODUCT_BIBLE.md`
   - `02_REQUIREMENTS_AND_ACCEPTANCE.md`
   - `03_PHASE_ROADMAP_AND_DISCOVERY.md`
6. APEX Set 02 — Feeder Documents, particularly workflow contracts and workspace fixtures.
7. APEX Set 03 — Engineering Guardrails.
8. APEX Set 04 — Execution, Validation and Evidence.
9. Existing P01 evidence image: `docs/evidence/P01-V01/p01-workflow-hot-result.png`.
10. Official product documentation from Zoho CRM, HubSpot Sales Hub, Microsoft Dynamics 365 Sales and Salesforce Sales Cloud, used only to identify general interaction patterns.

### 2.2 Assessment limitations

This is a source and interface assessment, not a production usability study. It does not claim that representative sales users were interviewed or that a live customer environment was tested.

The existing screenshot provides a view of the workflow result screen. It does not prove that every screen state, viewport, keyboard interaction or permission scenario was tested. Responsive CSS breakpoints exist, but actual mobile usability remains to be manually verified.

P01 validation evidence records local Docker and synthetic-data validation. It should not be interpreted as proof of a commissioned customer pilot, live CRM integration or production operating readiness.

## 3. Existing UI inventory

The accepted `frontend/src/App.tsx` is a single-page, scenario-oriented workflow experience.

| Existing area | Current behavior | Assessment |
|---|---|---|
| APEX header and product identity | Displays APEX / Lead Intelligence Platform and product heading | Implemented |
| Workflow Scenarios | Loads sample scenario definitions and allows a scenario to be selected and run | Implemented |
| Mandatory Data Validation Test | Runs a sample missing-contact validation request | Implemented |
| Lead Record & Engagement | Shows the input lead snapshot and engagement events after execution | Implemented in the result view |
| Priority Recommendation | Displays the recommendation, score, reasons and suggested next action | Implemented |
| Rules, Scores & Evidence | Shows score breakdown, triggered rules, decision reasons, explanation and limitations | Implemented |
| Shared Workflow Context | Expandable technical view of the run-scoped context and agent outputs | Implemented |
| Agent Workflow Timeline | Shows agent sequence, responsibility, inputs, outputs and status | Implemented |
| Workflow Traceability | Displays workflow ID, audit reference, lead ID, timestamp and execution sequence | Implemented |
| Raw audit / execution details | Exposes recorded recommendation, agent outputs, raw JSON and errors | Implemented as technical detail |
| Loading and error feedback | Includes loading state and generic request error handling | Partially implemented |
| Operational lead list or assigned queue | No assigned-work queue was identified in the inspected frontend | Not implemented in this UI |
| Follow-up action recording | No complete rep action-entry and completion workflow was identified | Not implemented in this UI |
| Manager team workspace | No manager queue or team performance workspace was identified | Not implemented in this UI |
| P01 authenticated API integration | The inspected frontend calls legacy demonstration endpoints, not P01 `/api/v1/` endpoints | Backend-only for this frontend baseline |

### 3.1 What the current UI does well

- Makes the recommendation visually prominent.
- Shows the priority score and supporting decision reasons.
- Presents engagement evidence alongside the result.
- Explains the workflow sequence rather than hiding all execution behind one result.
- Provides technical traceability for inspection and debugging.
- Includes a missing-mandatory-data test path.
- Uses a consistent dark visual theme with clear contrast and emphasis.

### 3.2 What the current UI does not establish

- That a rep can see all assigned work in one place.
- That a rep can record an actual call, message, attempt or qualifying response.
- That a rep can create and resolve a callback commitment.
- That the system can distinguish an attempted contact from a qualifying human response through a user workflow.
- That a manager can see unassigned, at-risk and overdue work across a team.
- That a manager can reassign work with a reason and preserve the original due time.
- That a business activity history is available to operators.
- That P01 authenticated routes are connected to the accepted frontend.

The initial “Ready to evaluate leads” state is a demonstration starting state. It should not be presented as an operational empty-queue experience.

## 4. Screen-to-API mapping

### 4.1 Routes currently used by the inspected frontend

The inspected frontend uses these legacy demonstration endpoints:

| Frontend operation | Endpoint | Purpose |
|---|---|---|
| Load scenarios | `GET /api/leads/scenarios` | Retrieve sample scenario definitions |
| Run selected scenario | `POST /api/leads/scenarios/{scenario_name}/run` | Execute a named demonstration scenario |
| Run missing-contact validation | `POST /api/leads/prioritize` | Submit a sample lead payload for validation/prioritization |

These endpoints support the current demonstration experience. They are not substitutes for the durable P01 APIs.

### 4.2 P01 backend routes

The accepted P01 backend registers versioned lead and obligation routers. The following capabilities were identified in the P01 route modules:

| P01 endpoint | Backend capability | Current frontend status |
|---|---|---|
| `POST /api/v1/leads` | Authenticated lead creation and durable workflow-job submission; returns accepted job information | Not connected in inspected frontend |
| `GET /api/v1/leads/{lead_id}` | Authenticated, scope-checked lead detail and latest decision/job retrieval | Not connected in inspected frontend |
| `GET /api/v1/leads/export` | Authenticated export within the user's authorized scope | Not connected in inspected frontend |
| `POST /api/v1/obligations` | Authenticated obligation creation | Not connected in inspected frontend |
| `GET /api/v1/obligations/{obligation_id}` | Authenticated, scope-checked obligation retrieval | Not connected in inspected frontend |

P01 API schemas include lead identity and source fields, team association, received and contact timestamps, engagement events, latest decision/job information, and obligation details such as kind, due time, status and assigned user identifier.

The existence of a field such as `assigned_user_id` or `status` does not prove that an assignment or completion command is available. No list-all-obligations, obligation-completion or reassignment endpoint was confirmed in the inspected P01 route set.

### 4.3 P01 backend foundation not equivalent to UI coverage

P01 persistence models include records for leads, source observations, obligations, workflow jobs, workflow runs, actions, audit events, users, organizations and teams.

This is a meaningful backend foundation. However, a database model is not a screen, and a stored field is not necessarily an available user action. UI capabilities must be mapped to confirmed APIs and authorization rules before they are represented as implemented.

## 5. Backend-only P01 capabilities

The P01 validation record and route/model inspection support the following distinctions.

| Capability | P01 evidence | UI implication |
|---|---|---|
| Durable lead and workflow records | Persistence models, migrations and P01 validation | The UI can later display durable records when connected to the corresponding APIs |
| Organization/team/user scope | Authenticated routes and scope validation evidence | UI must respect server-authorized scope; hiding controls alone is not authorization |
| Lead creation | `POST /api/v1/leads` | A future intake screen can submit durable lead records |
| Lead detail retrieval | `GET /api/v1/leads/{lead_id}` | A future detail screen can retrieve a scoped record |
| Lead export | `GET /api/v1/leads/export` | A future export action can use the authorized export API |
| Obligation creation and retrieval | P01 obligation POST and GET routes | The backend can persist and retrieve an obligation, but the current UI does not provide a complete obligation work queue |
| Workflow and audit persistence | Workflow, action and audit models plus P01 validation | A future business history should present authorized, human-readable events separately from diagnostic traces |
| Restart durability and isolation | P01 validation evidence | These are backend properties, not visible UI workflows |

P01 validation reports durable persistence, restart checks, authorization and cross-scope isolation checks, idempotency checks, and local Docker validation with synthetic data. These results are evidence for the P01 gate; they are not evidence of a live customer pilot.

## 6. Representative user workflows

### 6.1 Sales representative workflow

| Workflow step | Current UI | Approved roadmap destination |
|---|---|---|
| Open assigned leads | Scenario selector rather than assigned queue | P04 Rep workspace |
| Identify what needs action now | Recommendation is shown after running a sample scenario; no operational queue was identified | P03 policy and due logic, surfaced in P04 |
| Open lead details and evidence | Demonstration result includes lead input and engagement evidence | P04 rep workspace and lead evidence |
| Record outreach attempt and channel | Not identified in current UI | P04 action history |
| Record qualifying response or outcome | Not identified in current UI | P04 action history and dispositions |
| Schedule a callback | Not identified as a rep workflow | P04 callbacks |
| Resolve or hand off work | Not identified as a complete workflow | P04 dispositions and handoff |
| Review prior activity | Technical workflow trace exists; full business activity history not established | P04 action history |

The key distinction is between a recommendation and a completed action. A recommendation such as `FOLLOW_UP_NOW` does not mean a rep has contacted the lead. The interface should preserve this distinction.

### 6.2 Manager workflow

| Manager need | Current UI | Approved roadmap destination |
|---|---|---|
| Review unassigned work | Not identified | P05 |
| Review at-risk and overdue commitments | A sample result may explain a rule, but no manager queue was identified | P05 |
| Review ownership by team | Not identified | P05 |
| Reassign an item with an audit reason | Not identified | P05 |
| Preserve due time when ownership changes | Not a visible workflow | P05, consistent with the approved contracts |
| Review exception controls | Sample validation exists; no team exception workspace | P05 |
| Review team response metrics | Not identified | P06 |
| Drill into the reporting denominator and contributing records | Not identified | P06 |

The approved product model expects managers to review old or unowned items, reassign with an audit reason and examine breach trends. Reassignment must not reset the due date.

## 7. Recommended information hierarchy

The future operational interface should make these concepts distinguishable:

1. **Lead identity and source context** — the canonical APEX lead identity, source, source reference and relevant stage.
2. **Ownership** — assigned rep, team and any unassigned or ownership-conflict state.
3. **Action eligibility** — whether the item is eligible for outreach, held, missing data or suppressed.
4. **Priority and urgency** — policy recommendation, reason codes and score where applicable.
5. **Obligation** — first-response or callback commitment, due instant, local display time and current state.
6. **Next valid action** — the action an authorized user can perform now.
7. **Business activity history** — human attempts, responses, callbacks, deferrals, handoffs and dispositions.
8. **Decision history** — prior policy assessments and the input/policy versions behind them.
9. **Technical diagnostics** — job IDs, worker traces and redacted execution details, available to authorized support roles.

Recommendation, work status, eligibility, due state and disposition must not be collapsed into one status label. The approved workflow contract describes task states such as pending, assigned, in progress, resolved, held, snoozed and cancelled/replaced. Overdue is derived from an open obligation and its cutoff, not treated as a competing task status.

## 8. Candidate navigation and approved phase mapping

The following is an assessment proposal, not an instruction to implement all navigation immediately.

| Candidate navigation area | Primary purpose | Approved phase alignment |
|---|---|---|
| Overview | A concise operational summary and links into work requiring attention | P05–P06, after the underlying queues and metrics exist |
| Intake | Manual entry, CSV preview, row errors, duplicates and source exceptions | P02 |
| Rep Workspace | Assigned queue, lead evidence, next valid action and action history | P04, supported by P02–P03 |
| Follow-up Queue | Due and overdue commitments, callbacks and work state | P03–P04 |
| Obligations & SLAs | Due-time explanation, business calendar context and open commitment details | P03–P05 |
| Team Operations | Unassigned, at-risk and overdue work; ownership and escalation | P05 |
| Intelligence | Versioned policy assessment and decision explanation | P03; optional explanation provider in P07 |
| Reports & Metrics | Team measures, drill-down, exports and freshness | P06 |
| Audit & History | Business action history, decision history and restricted diagnostics | P01 foundation; rep action history in P04; reporting/drill-down in P06 |
| Integrations | Approved read-only CRM connection and source reconciliation | P08 |
| Administration | Governed profile, policy, calendar, access and configuration controls | Only as authorized by the approved product requirements and later qualification work |

Navigation should grow with the approved phase deliverables. Do not create empty menu items that imply unavailable capabilities. A small, useful P02 intake experience should not be blocked by designing every future screen in advance.

## 9. Current usability findings

### 9.1 First-screen hierarchy

The current screen presents the product identity and sample workflow controls before a business operator's assigned work. This makes sense for a demonstration, but it does not answer the first operational question: “What do I need to act on now?”

The future rep workspace should lead with eligible assigned work, due urgency and the next valid action. The future manager workspace should lead with unassigned, at-risk and overdue commitments.

### 9.2 Clicks and scrolling

The result experience contains multiple sections: lead input, recommendation, score/evidence, workflow context, agent timeline and raw traceability. This is useful for inspection but creates a long, vertically layered experience.

A future operational view should keep the next action and obligation visible without requiring a user to traverse technical diagnostics. Technical traceability can remain available in a separate expandable or role-restricted area.

### 9.3 Tables, search and filters

The inspected UI is organized around sample scenarios and result panels. A searchable, sortable operational table with useful filters was not identified.

When P04/P05 queues are introduced, the list should support practical filters such as owner, due state, eligibility, source, stage and team, subject to server-side scope. Keep the initial column set focused; avoid horizontal scrolling caused by excessive columns.

### 9.4 Loading, error, empty and permission states

The frontend includes loading and generic error feedback. It also has a demonstration-ready initial state.

The inspected frontend does not establish dedicated operational states for:
- an assigned queue with no eligible work;
- a queue where every item is held or missing required data;
- an expired or invalid authentication session;
- an authorization denial for a particular record or action;
- a stale or unavailable source connection;
- a conflict caused by a concurrent update.

These should be designed when the corresponding authenticated workspaces and APIs are implemented. The UI must not imply that a failed request means the queue is empty.

### 9.5 Desktop, mobile and responsive behavior

The accepted stylesheet contains responsive breakpoints around 850px and 560px, and some grid layouts stack at smaller widths. This is positive evidence of responsive intent.

It is not proof of usable mobile behavior. Actual browser testing is still required for queue tables, action forms, dialogs, long evidence panels and navigation at supported viewport sizes.

### 9.6 Accessibility and keyboard operation

This source review did not constitute a complete accessibility audit. Keyboard navigation, visible focus, screen-reader announcements, contrast at all states, form labels, error association and responsive zoom should be tested before operational release.

### 9.7 Business language versus AI/technical language

The current interface exposes agent names, workflow context, JSON outputs and execution traceability. These are useful for technical review but should not dominate the rep experience.

Business-facing language should explain:
- what requires action;
- why it requires action;
- when it is due;
- who owns it;
- what action is valid;
- what was recorded.

Technical agent outputs, raw JSON and worker details should remain available as restricted diagnostics rather than being the primary explanation for sales users.

### 9.8 Labels and documentation alignment

The accepted frontend contains a `AA007 · PHASE 3` label, while this assessment reviews the accepted P01 baseline. The accepted architecture document also contains older Phase 3/demo-era framing. These are documentation and product-label alignment items to verify during an approved UI/documentation pass; this assessment does not change them.

## 10. CRM integration readiness and product boundary

The approved Product Bible supports a standalone operating profile first. Manual and CSV intake do not require a CRM connection. The roadmap places one approved read-only CRM adapter in P08.

The approved responsibility boundary is:

| Information or action | Authority |
|---|---|
| Source contact/opportunity, CRM stage and external identifiers | CRM when connected; standalone intake record when not connected |
| Queue ownership, due commitments, policy assessment, work status and rep decision | APEX |
| Actual outreach and qualification | Human operator in the approved channel; APEX records evidence and outcome |
| Consent, prohibited contact and suppression | Authority designated during discovery; suppressed records must not appear in actionable queues |
| AI wording | Optional explanation only; cannot change score, due time, assignment or operational state |

### Assessment recommendations

- Keep APEX's canonical operational identity distinct from an external CRM identifier.
- Preserve source provenance and external keys to avoid duplicate customer records.
- Treat CRM source data and APEX work commitments as different responsibilities.
- Keep the first manual/CSV workflow useful without a CRM.
- In P08, begin with the approved read-only connector and explicit source reconciliation.
- Do not introduce unapproved bi-directional writes, autonomous outreach or CRM-side workflow changes.
- Any future sharing back to a CRM must be a separately approved effect and adapter contract.

## 11. Competitor interaction-pattern observations

These references were reviewed for general interaction patterns, not for copying visual design or expanding APEX scope.

| Product | Observed documented pattern | Potential APEX lesson |
|---|---|---|
| Zoho CRM | Standard and custom list views, criteria-based filters, configurable columns and shared views | Give users focused queue views and avoid overloading the initial table |
| HubSpot Sales Hub | Sales workspace surfaces tasks due today, overdue and due tomorrow, with a task queue | Make due-state categories and the next action easy to find |
| Microsoft Dynamics 365 Sales | Prioritized work lists with search/filter/sort and next-best activity; record timelines consolidate interactions | Keep work prioritization and chronological business history connected |
| Salesforce Sales Cloud | Task list views for today's, open, overdue and completed work; record activity timelines summarize tasks, meetings, calls and emails | Separate the work queue from the record's full activity history |

Official references:

- Zoho CRM, Managing List Views: https://help.zoho.com/portal/en/kb/crm/customize-crm-account/managing-module-views/articles/list-view
- HubSpot, Review sales activity in the sales workspace: https://knowledge.hubspot.com/prospecting/review-sales-activity-in-the-sales-workspace
- Microsoft Dynamics 365, Sales accelerator work lists: https://learn.microsoft.com/en-us/dynamics365/sales/sales-accelerator-intro
- Microsoft Dynamics 365, Track activities in timeline: https://learn.microsoft.com/en-us/dynamics365/sales/timeline-activities
- Salesforce, Access the Tasks and Events list views: https://help.salesforce.com/s/articleView?id=000385406&language=en_US&type=1
- Salesforce, Manage Activities with the Activity Timeline: https://help.salesforce.com/s/articleView?id=xcloud.lex_pro_tips_activity_timeline.htm&language=en_US&type=5

**Interpretation:** These products demonstrate established patterns for queue views, due categories, configurable filters and activity timelines. They do not establish that APEX needs feature parity with a full CRM suite.

## 12. Prioritized recommendations

Recommendations are classified to protect the approved phase boundary.

### 12.1 Current-phase issue or alignment item

| Priority | Finding | Recommendation | Classification |
|---|---|---|---|
| P1 | Accepted frontend remains connected to legacy demonstration routes rather than P01 authenticated APIs | Record this as an integration gap; connect only through the approved phase scope and contracts | Current baseline alignment / future integration work |
| P1 | UI and architecture labels contain older Phase 3 framing while the reviewed accepted baseline is P01 | Verify labels and documentation during an approved documentation/UI pass | Current-phase documentation alignment |
| P2 | Technical diagnostics and business-facing result content share a long result experience | Preserve diagnostic detail but keep operational explanation concise when the rep workspace is built | Future-phase improvement |
| P2 | Generic errors and demo-ready state do not establish operational queue states | Define distinct empty, held, stale, permission and request-failure states alongside the relevant future APIs | Future-phase improvement |

No source-code correction is made or requested by this assessment.

### 12.2 Future-phase improvements already represented in the approved roadmap

| Priority | Recommendation | Approved phase |
|---|---|---|
| P1 | Build manual and CSV intake with preview, field errors, row correction, dedupe and replay-safe handling | P02 |
| P1 | Present versioned decision evidence, due-time context, business-hour SLA and suppression/eligibility distinctly | P03 |
| P1 | Create the rep workspace with assigned work, lead evidence, action history, callback scheduling and dispositions | P04 |
| P1 | Create the manager queue for unassigned, at-risk and overdue commitments, ownership, escalation and exceptions | P05 |
| P2 | Add team metrics with denominator, cutoff, exclusions, drill-down, export and freshness | P06 |
| P2 | Keep optional explanatory provider output downstream of deterministic authority and provide deterministic fallback | P07 |
| P2 | Add one approved read-only CRM adapter with source reconciliation and explicit provenance | P08 |
| P2 | Provide governed administration and support views only as required by approved profile, policy and qualification scope | Later approved requirements and qualification |

### 12.3 Optional enhancements requiring separate approval

The following are not treated as approved phase deliverables by this assessment:

- Bi-directional CRM updates or automatic CRM ownership changes.
- Automated email, messaging or calling to customers.
- Predictive conversion forecasting beyond the approved deterministic policy.
- Automated workload balancing or round-robin assignment beyond approved ownership controls.
- Advanced configurable playbooks or multi-channel orchestration.
- Additional CRM providers or multiple simultaneous production connectors.
- Custom analytics beyond the approved P06 measures.

These ideas require a separate scope decision and must not be introduced by implication.

## 13. Screenshot evidence and captions

### Figure 1 — Existing APEX workflow result

**Source:** `docs/evidence/P01-V01/p01-workflow-hot-result.png`

The existing workflow result screenshot shows the lead context and engagement evidence, a prominent `Follow Up Now` recommendation, a priority score of 95/100, and suggested next-step guidance.

**Assessment:** The recommendation and supporting evidence are easy to identify. However, the result view does not demonstrate a control for recording that the lead was contacted, resolving the obligation or scheduling the next callback. It is evidence of decision explanation, not proof of a completed rep workflow.

Before public submission, verify that the screenshot contains no sensitive customer data or credentials. Do not alter the original evidence image as part of this assessment.

### Related P01 technical evidence

The following existing files are backend/validation evidence, not substitutes for business-workspace screenshots:

- `docs/evidence/P01-V01/p01-cross-organization-denial.png`
- `docs/evidence/P01-V01/p01-database-migration-health.png`

No screenshot is claimed for a rep queue or manager dashboard because those workflows were not identified in the inspected frontend baseline.

## 14. Scope confirmation

This assessment:

- does not modify application source code, APIs, database models or navigation;
- does not add a new workflow or agent;
- does not change P01 acceptance evidence;
- does not change the approved P02–P11 phase order;
- does not introduce a CRM dependency before the approved P08 scope;
- does not authorize autonomous customer contact;
- does not treat backend models or API fields as proof of a completed UI;
- does not block the next approved development phase.

Any proposed phase split, reorder or scope deviation must be raised on the relevant approved GitHub phase discussion and requires explicit approval from the designated lead.

## 15. Conclusion

The current APEX UI is a useful explainable-prioritization demonstration with visible decision evidence and technical traceability. P01 provides a durable and scoped backend foundation, but the accepted frontend does not yet expose the operational work loop described by the Enterprise Product Bible.

The most important evolution is not a cosmetic redesign. It is a phase-aligned transition from scenario execution to operational work:

**P02 intake → P03 policy and due logic → P04 rep action workflow → P05 manager controls → P06 measurement.**

The interface should preserve explainability while making ownership, eligibility, due commitments, human actions and business history explicit. This is the recommended direction within the approved roadmap; implementation remains subject to the corresponding phase scope and acceptance gates.
