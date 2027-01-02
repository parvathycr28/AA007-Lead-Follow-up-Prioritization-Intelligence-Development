# APEX P08.1 — Requirement, Evidence, and Phase Map

**Date:** 2026-12-30
**Status:** Working traceability map; named P08.1 feeder received and inspected; user-supplied authorization recorded; governing Sets 01–04 revision and original Discussion #13 publication not independently verified

## 1. Evidence classifications

| Classification | Meaning |
|---|---|
| ACCEPTED BASELINE | Present in the accepted P08 application baseline or accepted predecessor evidence |
| REVIEWER DISPOSITION | Phase-level reviewer disposition supplied for the accepted phase |
| USER-REPORTED | Walkthrough information or evidence capture reported by the user; not independently inspected |
| RUNTIME-VERIFIED | Directly observed runtime response or repository metadata, within the stated verification boundary |
| RESEARCH INPUT | Competitor/product material or prior product review; not customer acceptance |
| PRODUCT PROPOSAL | Recommendation prepared for product-owner review |
| NOT_RUN | Action or validation was not performed |
| NOT_VERIFIED | Evidence is insufficient to establish the claim |
| BLOCKED | Required governing source, decision, approval, or evidence is unavailable |

## 2. Requirement and evidence traceability

| Area | Current evidence | P08.1 treatment | Remaining validation / boundary |
|---|---|---|---|
| Deterministic prioritization | Accepted P07/P08 application baseline; user-reported scenario outputs | Preserve as core product differentiator | Do not change scoring or rules in P08.1 |
| Explainability | User-reported HOT scenario, score breakdown, rules, agent outputs, workflow trace | Draft concise explanation plus expandable evidence contract | Independent screenshot review pending; audit persistence not inferred |
| Optional AI explanation | Accepted P07 controls; default disabled; deterministic outputs authoritative | Preserve AI as optional explanatory layer | Live provider qualification and customer/privacy approval remain unapproved |
| Representative queue | User-reported P04 authentication and empty queue retrieval | Draft representative workspace contract | No lead action tested; actual customer queue needs validation |
| Manager operations | User-reported P05 workspace, counts, unassigned and overdue items | Draft manager operations contract | Reassignment, deferral, and escalation actions NOT_RUN |
| Team reporting | User-reported P06 report and JSON export | Capture metric-definition and evidence questions | Audit persistence, cross-team isolation, and nonempty export NOT_VERIFIED or NOT_RUN as recorded |
| Manual/CSV intake | User-reported controls and empty conflict queue | Include intake and exceptions workspace | Manual staging, CSV processing, conflict resolution, and accepted-row processing NOT_RUN |
| Identity and source provenance | P08 accepted with limitations; P08-G02 remains open | Track identity and source-precedence decisions | Canonical identity, revision semantics, and conflict ownership require validation |
| SLA and eligibility | P06 report evidence; unknown eligibility observed | Make unknown and undefined states visible in concept | Customer definitions, calendars, thresholds, and eligibility rules remain open |
| Deferral and escalation | P05 accepted limitations and fail-closed boundaries | Do not imply unapproved actions or policies | Customer-approved rules, limits, thresholds, and recipients required |
| CRM provider qualification | P08 accepted with limitations | Keep APEX CRM-independent in concept | Provider qualification OPEN; production activation NOT AUTHORIZED |
| Competitor research | LeadSquared, HubSpot Sales Hub, and Zoho CRM research inputs | Inform proposed workspace patterns | Not proof of customer acceptance, live-account validation, or provider selection |
| Visual baseline | Product-owner positive feedback on standalone concept; dashboard screenshot now captured | Record consistent light/navy design direction | Dashboard screenshot awaits independent inspection; presentation guidance only; no application implementation authorized |
| P08.1 phase authorization | Full P08 closure and P08.1 authorization text supplied by the user; dated 2026-12-30; reviewer identified as FDE Engineering Review; authorizes P08.1 after P08 closure at `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4` | Treat P08.1 as authorized for research, assessment, design preparation, and standalone non-functional prototypes only | Named feeder ZIP received and inspected; original Discussion #13 page is inaccessible because Discussions is disabled, and supplied text is not independently authenticated against GitHub; owner-approved governing Sets 01–04 revision and detailed independent-review/closure workflow remain unverified |

## 3. Walkthrough and runtime evidence boundaries

### 3.1 Earlier walkthrough evidence

The earlier walkthrough evidence was provided as user-reported screen content. It must not be upgraded to independently verified test results.

- P04: authentication and queue retrieval reported successful; zero assigned obligations; lead action NOT_RUN.
- P05: manager workspace and queues reported available; reassignment, deferral, and escalation actions NOT_RUN.
- P06: report and export reported successful; audit persistence NOT_VERIFIED; cross-team isolation and nonempty export NOT_RUN.
- Manual/CSV: controls and empty conflict queue reported; staging, CSV processing, conflict resolution, and accepted-row processing NOT_RUN.
- Workflow scenarios: scenario outputs and Explainability & Audit details user-reported.
- Screenshot files and checksums are recorded; OCR text review is complete for V01-01 through V01-05 and V01-07 through V01-12, and V01-06 received a visual review. Full visual review of the other screenshots remains pending.

### 3.2 V01 runtime verification — 2026-12-30

The following runtime and source-checkout observations were obtained during P08.1 inspection:

| Check | Observed result | Evidence classification |
|---|---|---|
| Original application checkout | Docker Compose working directory identifies `AA007-Lead-Follow-up-Prioritization-Intelligence-Development` | RUNTIME-VERIFIED |
| Original checkout HEAD | `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4` | RUNTIME-VERIFIED |
| Accepted P08 revision | `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4` | ACCEPTED BASELINE |
| Source comparison | `git diff --stat` between accepted revision and checkout HEAD returned no differences | RUNTIME-VERIFIED |
| Original checkout working tree | Three untracked files observed: `frontend/src/IntakePanel.tsx.backup`, `repomix-p02-fresh.xml`, and `repomix-p02-fresh.xml.sha256`; no tracked modifications reported | RUNTIME-VERIFIED |
| Backend health | Internal request to `127.0.0.1:8002/api/assistant/health` returned HTTP 200 and `status: healthy` | RUNTIME-VERIFIED |
| Frontend health | `http://localhost:8080/` returned HTTP 200 | RUNTIME-VERIFIED |
| Frontend API proxy | `http://localhost:8080/api/assistant/health` returned HTTP 200 and `status: healthy` | RUNTIME-VERIFIED |
| PostgreSQL container | Reported healthy in Docker container inspection | RUNTIME-VERIFIED |
| Container source mounts | Backend and frontend containers reported no bind mounts | RUNTIME-VERIFIED |
| Backend image provenance | Image history shows application code copied into the image; no Git commit label was found | NOT_VERIFIED at image-commit level |
| Frontend image provenance | Docker Compose working directory and configuration labels identify the original checkout; no Git commit attestation established | NOT_VERIFIED at image-commit level |

**Runtime provenance conclusion:** The original application checkout is exactly at the accepted P08 revision, and the running application is associated with that checkout's Docker Compose project. Runtime health is verified. Because the container images do not provide an embedded Git commit attestation, do not claim that the image contents have been cryptographically or independently proven to originate from that exact commit.

### 3.3 Screenshot evidence register

**V01-01 — Landing/dashboard screenshot**

- Evidence ID: V01-01
- Evidence type: Direct application screenshot, user-captured
- Screen: Landing / dashboard
- Capture date: 2026-12-30
- Application URL: `http://localhost:8080`
- Source checkout: `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`
- Runtime health: Frontend and backend health checks returned HTTP 200.
- Intended image path: `docs/product-research/evidence/V01/V01-01-dashboard.png`
- Image availability: File exists at the intended path; SHA-256 verified as `655089adc5dedb5834868c8f4ea0f7d273025e6bf4b8f2ebcc1bce2a361a6860`.
- Displayed data classification: NOT_VERIFIED; OCR does not establish whether displayed data is synthetic, masked, or anonymized.
- Visible text observations: APEX product introduction; P04 Representative Workspace and P05 Manager Workspace entry panels; representative and manager API token inputs; queue connection controls.
- Interaction performed: Screenshot capture only; no record changes reported.
- Limitations: OCR confirms recognized text, not visual layout, colors, spacing, typography, or responsive behavior. Container image metadata does not independently attest the image's Git commit.
- Evidence status: SCREENSHOT INTEGRITY VERIFIED; TEXT CONTENT OCR-INSPECTED; FULL VISUAL REVIEW PENDING.

Do not infer that records are synthetic, masked, or anonymized until their displayed contents have been inspected.

Additional representative, manager, intake, explanation/audit, and reporting screenshots should be added as separate evidence entries only when actually captured and available for review.

#### V01-01 OCR inspection record

- **Inspection date:** 2026-12-30
- **Method:** Tesseract 5.4.0 applied locally to the saved PNG.
- **OCR output:** `docs/product-research/evidence/V01/V01-01-dashboard-ocr.txt`
- **OCR SHA-256:** `d375290c04b1a42d411a84235aa33ea213a8fc7efef201022d7d911972c3d14f`
- **OCR result:** Successfully extracted.
- **Observed product identity:** APEX — Lead Intelligence Platform.
- **Observed screen structure:** Product introduction followed by P04 Representative Workspace and P05 Manager Workspace entry panels.
- **Observed representative controls:** API bearer-token input and queue-review description.
- **Observed manager controls:** Manager API bearer-token input and Connect & load queue control.
- **Observed security notice:** Representative token is held in component memory and not saved to browser storage.
- **Product observation:** The captured screen is primarily a workspace-entry and authentication surface rather than a metrics-first management dashboard.
- **Visual inspection limitation:** OCR does not independently establish colors, layout proportions, spacing, typography, or responsive behavior.
- **Evidence status:** SCREENSHOT INTEGRITY VERIFIED; TEXT CONTENT OCR-INSPECTED; FULL VISUAL REVIEW PENDING.

### V01-02 — P04 Representative Workspace

- Screenshot: `evidence/V01/V01-02-representative-workspace.png`
- SHA-256: `568524af43c9d437c6d1eb1b9e0158ed49200e1c464f7d39dae3d977aa675098`
- OCR: `evidence/V01/V01-02-representative-workspace-ocr.txt`
- OCR SHA-256: `af5f678ebbba74d599cae4c8d43ff3f0c726facd1de4e9169cacb1db20ff282c`
- Inspection status: Screenshot integrity verified; text content OCR-inspected; full visual review pending.
- Observed state: P04 Representative Workspace entry panel, showing My Follow-up Queue, representative API bearer-token input, token-storage notice, and Connect & load queue control.
- Boundary: No bearer token entered; no queue loaded; no lead action performed. Queue contents and workflow behaviour are not evidenced by this capture.

### V01-03 — P05 Manager Workspace and Manual & CSV Intake

- Screenshot: `evidence/V01/V01-03-manager-workspace.png`
- SHA-256: `9c6ff5da3778de5b9f7754eb51b343f48109edf62120a52f3a2c659f2616133f`
- OCR: `evidence/V01/V01-03-manager-workspace-ocr.txt`
- OCR SHA-256: `88f3a72822233d6033c31c1792490ac872ff9d7592915b776cfc91d4918149ef`
- Inspection status: Screenshot checksum received; text content OCR-inspected; full visual review pending.
- Observed text: P05 Team Ownership & Escalations, manager token input, Connect & load workspace / queue controls, and the description of unassigned and overdue obligations, ownership management, and durable escalation alerts. Manual & CSV Lead Intake text and authorized staff token input are also visible in the OCR output.
- Boundary: No manager or staff token entered; no queue or workspace loaded; no ownership, escalation, or intake action performed. OCR does not establish actual queue data or panel layout.
- Capture note: Browser full-screen exit prompt appears in OCR; assess whether it affects screenshot quality during visual review.

### V01-04 — Manual & CSV Lead Intake

- Screenshot: `evidence/V01/V01-04-manual-csv-intake.png`
- SHA-256: `480880fdb5f806b8c55cd8427646a20af7d0a55eb2335c2528ec2f63fc0212af`
- OCR: `evidence/V01/V01-04-manual-csv-intake-ocr.txt`
- OCR SHA-256: `3e1213f3950e076b51f53767aa61f264b284ae0c9932264d25875353bffe24f6`
- Inspection status: Screenshot checksum received; text content OCR-inspected; full visual review pending.
- Observed text: Manual & CSV Lead Intake, authorized staff bearer-token input, in-memory token handling notice, manual lead entry, and fields for source, source revision, contact, stage, timestamps, follow-up, external record identity, declared need, and contact availability.
- Displayed values: `manual`, `Alex Morgan`, `WEB-IOOI`, `LEAD-IOOI`, and `alex@example.com`. Their origin and data classification have not been independently established.
- Boundary: No token entered; no staging, validation, processing, or record mutation performed.

### V01-05 — P06 Team Reporting

- Screenshot: `evidence/V01/V01-05-team-reporting.png`
- SHA-256: `3baaf58f65f593f01d2dc1a67431ab59941762b512dd4df68b408d859697f4d6`
- OCR: `evidence/V01/V01-05-team-reporting-ocr.txt`
- OCR SHA-256: `7423e7b362a3802b963bbec7aa671708a7c9b66e045af38d741134f324ace5c7`
- Inspection status: Screenshot checksum received; authenticated interface text OCR-inspected; full visual review pending.
- Observed: P06 Team Reporting, SLA cutoff selection, unassigned/overdue obligation summaries, team representative count, obligation details, reassignment controls, report execution and audited JSON export.
- Displayed snapshot: 1 unassigned obligation, 2 overdue obligations, 2 representatives. These are capture-time values, not independently validated metrics.
- Boundary: The manager workspace was authenticated and queues refreshed. No reassignment or export was performed as part of this evidence capture.
- Data classification: Lead identifiers and a representative username are visible; classification and synthetic-data provenance require confirmation.

### V01-06 — Authenticated P04 Representative Workspace

- Screenshot: `evidence/V01/V01-06-representative-workspace-authenticated.png`
- SHA-256: `050b49cc82cc42c924c17923b561d52e93a5f53c1762dae531b5b3cf0d6abb82`
- Inspection status: Screenshot checksum verified; visual review completed. OCR unavailable; no OCR text file created.
- Observed: P04 Representative Workspace, masked API bearer token field, queue-loaded confirmation, Assigned obligations panel showing 0 items, and Lead context empty-state prompt. P05 Manager Workspace heading is visible below.
- Displayed snapshot: 0 assigned obligations at capture time; this is a capture-time state, not an independently validated metric.
- UX observation: The captured workspace uses a dark navy interface.
- Boundary: Representative workspace authenticated and queue loaded. No lead was selected and no human action was recorded.


### V01-07 — P04 Representative Workspace with Assigned Lead

- Screenshot: `evidence/V01/V01-07-representative-lead-context.png`
- SHA-256: `940e6e43521d888a2b497ed1fcea44cfb4ed389f4ae10229a11fd096ee10c108`
- OCR: `evidence/V01/V01-07-representative-lead-context-ocr.txt`
- OCR SHA-256: `fe4a982bb51a3dd7d78bd9d47933a9616e9bcdcb11bf83caf5fbec69c663622f`
- Inspection status: Screenshot checksum verified; OCR completed with Tesseract 5.4.0. Full visual review pending.
- Observed: P04 Representative Workspace, one assigned obligation, lead identifier `LEAD-HOT-001`, status `assigned`, and a Lead context prompt asking the representative to select an assigned lead to review its evidence and action history.
- Displayed due date: 30 November 2026, 3:00 PM; UI displayed `OVERDUE`. This is a capture-time display, not an independently validated SLA result.
- Boundary: The existing obligation was assigned to the representative through the manager reassignment workflow before this capture. The reassignment was separately verified with one corresponding audit event and one action event. The screenshot shows the lead in the queue; it does not show an expanded lead profile, evidence history, or a representative action.


### V01-08 — P04 Representative Expanded Lead Context

- Screenshot: `evidence/V01/V01-08-representative-expanded-lead-context.png`
- SHA-256: `ca9753678647f5b393ce9cebcf94c78451d11b04526fffefa829a58f9529a2c2`
- OCR: `evidence/V01/V01-08-representative-expanded-lead-context-ocr.txt`
- OCR SHA-256: `ea87dd8a48fb9452a7a4a44fa9c621f71927112582791bd2c2826192cf9204f7`
- Inspection status: Screenshot checksum verified; OCR completed with Tesseract 5.4.0. Full visual review pending.
- Observed: Expanded details for `LEAD-HOT-001`; obligation status `assigned`; eligibility displayed as `Yes`; eligibility reason `OVERDUE_FOLLOW_UP`; deadline displayed as 30 November 2026, 3:00 PM; current obligation version displayed as 2. The visible **Action history** panel contains a `reassignment` event, status `reassigned`, actor `manager_workspace`, displayed at 30 December 2026, 5:54:11 PM.
- Human-action boundary: The interface displays controls for recording a representative action, including Attempt, Outcome, Stage, and Contact available. No representative action submission is evidenced by this screenshot.
- UX evidence: The expanded view exposes lead details, eligibility, deadline, reassignment history, and representative action controls in one workspace. This is a screen-level observation, not a usability validation.
- Data boundary: The displayed lead identifier and operational history require confirmation of synthetic-data provenance and classification.


### V01-09 — HOT Seed Scenario Business Evidence

- Screenshot: `evidence/V01/V01-09-hot-scenario-business-evidence.png`
- SHA-256: `a264b7bd1f9db5b0b1f8e8964e1730fd2d32af38281505f985d4d7e5ecaa44df`
- OCR: `evidence/V01/V01-09-hot-scenario-business-evidence-ocr.txt`
- OCR SHA-256: `ff5429723006ff83fd34970cd387b1c6dda188d6e6e729ba5b5625acee730366`
- Inspection status: Screenshot checksum verified; OCR completed with Tesseract 5.4.0. Full visual review pending.
- OCR limitation: The extracted text captures the recommendation, overdue reason, engagement-event labels, timestamps, and priority score, but does not reliably capture every displayed input field. The additional input details above were transcribed from the screen by the user and are not all independently confirmed by OCR.
- Scenario: HOT seed scenario (`LEAD-HOT-001`), executed once through the workflow scenario interface on 30 December 2026.
- Displayed business evidence: Recommendation `FOLLOW_UP_NOW`; priority score `95/100`; score components recency `30`, engagement `35`, fit `30`; triggered rule `OVERDUE_FOLLOW_UP`; decision reason: a committed follow-up is overdue.
- Input context reported in the workflow result: Website source, Enterprise software declared need, New stage, contact available, pending follow-up, overdue follow-up deadline, and two engagement events (`inquiry`, `meeting_attended`).
- Boundary: This is a separately constructed seed-scenario workflow, not a re-evaluation or mutation of the assigned P04 obligation. The scenario uses dynamically generated timestamps. No representative action was submitted.
- Data boundary: Seed-data provenance and classification should be confirmed; the screenshot alone does not establish either.


### V01-10 — HOT Scenario Explainability and Reviewer Context

- Screenshot: `evidence/V01/V01-10-hot-scenario-explainability-audit.png`
- SHA-256: `1937b1dc17a1e1ffb88b1b965dca55983c500abb6747f1e9c40d4f23c71d8f93`
- OCR: `evidence/V01/V01-10-hot-scenario-explainability-audit-ocr.txt`
- OCR SHA-256: `cf5a3a27ffe355a43e775eda454e793a5c893c904396106e7333fd14220a47d7`
- Inspection status: Screenshot checksum verified; OCR completed with Tesseract 5.4.0. Full visual review pending.
- Observed: Expanded `Explainability & Audit` reviewer view displays run-scoped shared workflow context, workflow ID `c0e20d55-a856-4c83-90e0-c3349ab8a98a`, audit reference `AUD-E2EE23ABB8F9`, normalized lead snapshot available, recency score 30, engagement score 35, fit score 30, and five recorded agent outputs.
- Execution summary: Lead record and engagement events initialized; Lead Intake outcome valid; five agent outputs recorded in shared context; final recommendation `FOLLOW_UP_NOW`.
- Boundary: The interface explicitly describes this context as belonging to one workflow execution and not as permanent or long-term memory. This screenshot/OCR does not establish durable audit persistence, the complete audit record, or the full execution trace.
- Data boundary: Workflow identifiers and displayed operational context are retained as evidence; seed-data provenance and classification remain to be confirmed.


### V01-11 — HOT Scenario Audit Trail and Storage Detail

- Screenshot: `evidence/V01/V01-11-hot-scenario-audit-details.png`
- SHA-256: `442e62668f28bee9d239a0b18bacb67a5350ec23c1939a67629127379b701fc7`
- OCR: `evidence/V01/V01-11-hot-scenario-audit-details-ocr.txt`
- OCR SHA-256: `f2665fe062aa57f096b8b498410e083b1ab0638d812acaf927e20c07242c5ee0`
- Inspection status: Screenshot checksum verified; OCR completed with Tesseract 5.4.0. Full visual review pending.
- Observed: The `03 / AUDIT TRAIL` section displays workflow traceability, workflow and audit references, lead ID, audit timestamp, recorded agent sequence, and execution trace/LLM metadata.
- Audit storage: The interface explicitly displays `In-memory - Process-local`. This is evidence of the displayed storage description, not durable audit retention.
- Trace excerpt: OCR identifies completed `build_context`, `Lead_intake`, `recency`, and `engagement` nodes, plus an `intake_router` selection with condition `INTAKE_VALID`. The OCR output is truncated and does not establish the complete trace.
- Cross-reference: The OCR ambiguously reads some characters in the audit reference and lead ID. Use V01-10 for the previously captured workflow and audit identifiers; do not treat uncertain OCR characters as corrections.
- Boundary: This is a screen-level observation of the demo audit view. Persistence beyond the process, retention, access controls, and recovery are not established.


### V01-12 — HOT Scenario Agent Execution and Recorded Output

- Screenshot: `evidence/V01/V01-12-hot-scenario-recorded-output.png`
- SHA-256: `0d57a466697be25e0ef8955906a398aa838adeeb313b7139be3f2a947a1cac6e`
- OCR: `evidence/V01/V01-12-hot-scenario-recorded-output-ocr.txt`
- OCR SHA-256: `5e3b80b4b1eacd303f4b85d18223874c87e728cbd4996c155bb72356ac746668`
- Inspection status: Screenshot checksum verified; OCR completed with Tesseract 5.4.0. Full visual review pending.
- Observed: The `02 / AGENT EXECUTION` section displays an agent workflow timeline and states that only agents with recorded outputs are shown as executed. Five agents are indicated as executed.
- Structured output excerpt: Lead Intake Agent status `valid`; validated lead ID `LEAD-HOT-001`; source `Website`; declared need `Enterprise software`; stage `New`; contact available `true`; pending follow-up `true`; and errors as an empty array.
- Recency agent: The OCR captures its description and input context (validated lead and last-contact date).
- OCR limitation: The extracted text is partial and contains malformed timestamp characters and incomplete structured output. Do not use OCR-corrupted timestamp values as authoritative.
- Boundary: This is a reviewer-facing display of recorded workflow outputs. It does not establish durable storage or independent correctness of every agent calculation.

## 4. Phase and authorization map

| Phase / workstream | Status | Permitted boundary |
|---|---|---|
| P07 | PASS WITH ACCEPTED LIMITATIONS — CLOSED | Retain recorded limitations and provider restrictions |
| P08 | PASS WITH ACCEPTED LIMITATIONS — CLOSED | Retain P08-G01–G04 and live-provider qualification restrictions |
| P08.1 | AUTHORIZED — PRODUCT RESEARCH, UX BASELINE, INDEPENDENT PRODUCT OWNERSHIP | Research, document, prototype, reconcile evidence, and prepare review artifacts |
| P08.2 | NOT AUTHORIZED | No application implementation or source changes |
| P09 | HELD | No progression before formal P08.1 phase closure and separate authorization |
| P10 | NOT AUTHORIZED | Future operating-readiness phase; requires an approved capacity envelope and observed backup/restore results |
| P11 | NOT AUTHORIZED | Future second-profile qualification; requires independent approvals, explicit scope boundaries, and evidence handoff |
| Live CRM production activation | NOT AUTHORIZED | No production connection, customer data, write-back, or external lead contact |

The P08 reviewer did not independently rerun full tests/migrations, recalculate the raw-byte archive checksum, or exhaustively verify authorization and set-comparison behavior. Developer-executed test results must not be represented as independent reviewer execution.

The P08.1 runtime checks above are separate developer inspection evidence. They do not change the P08 reviewer disposition or close accepted limitations.

### 4.1 Product-owner research-direction decision

- **Decision:** The product owner independently selected and recorded the five recommendations below as the preferred P08.1 research direction.
- **Decision date:** 2027-01-02.
- **Decision authority:** Product owner, explicitly confirmed in the project conversation. This records the product owner's own research judgment; it is not Product Lead approval, customer validation, or formal phase acceptance.
- **Subsequent independent review:** FDE Product and Engineering Review, dated 2027-01-02, accepted the direction as a research direction. This reviewer disposition does not convert the recommendations into customer-approved requirements or authorize implementation.
- **Selected research direction:**
  1. CRM-independent APEX positioning as a Lead Intelligence and Follow-up Prioritization Platform.
  2. Deterministic prioritization and human-governed ownership.
  3. The six-workspace concept.
  4. The professional light visual baseline.
  5. The proposed competitor-inspired Adopt / Adapt / Reject recommendations.
- **Open limitations:** Customer validation, operating policies, provider qualification, and unresolved requirements remain open.
- **Authorization boundary:** This decision records preferred research direction only. It does not authorize P08.2 implementation, P09 progression, CRM integration, production activation, live customer data, write-back, or external lead contact.
- **Phase disposition:** P08.1 remains in progress pending its other completion-review requirements and a separate phase-level closure decision.

### 4.2 P08 closure and P08.1 phase authorization — 2026-12-30

- **Evidence classification:** USER-SUPPLIED GOVERNANCE RECORD; full authorization text pasted into the project conversation on 2027-01-02.
- **Reviewer named in record:** FDE Engineering Review.
- **Phase disposition stated:** P08 — PASS WITH ACCEPTED LIMITATIONS; formally CLOSED.
- **Accepted P08 baseline:** `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`.
- **Authorized next activity:** P08.1 — Human-Led Product Research and Independent Product Ownership.
- **Named phase instruction:** Discussion #13.
- **Named feeder:** `APEX_P08_1_Human_Led_Product_Research_RealRails_v1.3.8.zip`.
- **Authorized P08.1 activities:** Research, assessment, design preparation, and standalone non-functional prototypes.
- **Prohibited without separate authorization:** Accepted application-source changes, frontend implementation/redesign, backend or architectural changes, API/schema/security/business-rule changes, additional CRM features, live customer integrations, and production deployment.
- **Sequence:** P08 CLOSED → P08.1 → independent research-direction review → formal P08.1 phase closure → P09, subject to separate authorization. P09 must not commence before formal P08.1 closure and separate authorization.
- **P08.2:** No mandatory P08.2 phase; the supplied clarification explicitly supersedes possible P08.2 references in Discussion #13 or its feeder.
- **Continuing restrictions:** No real customer data, unapproved live CRM connection, CRM write-back, unauthorized external lead contact, automatic external business activities, or customer production activation.
- **Verification limitation:** The user reports that GitHub Discussions is disabled under repository Features and the Discussion #13 URL returns 404. The supplied full text is retained as user-supplied evidence of the authorization communicated to the user, but the original GitHub post, author identity, and publication record have not been independently authenticated. The named feeder ZIP has been received and its contents inspected; this does not independently authenticate its publication history or approval.
- **Governance consequence:** P08.1 is evidenced as authorized by the user-supplied record. This authorization is not P08.1 completion acceptance, does not close its remaining deliverables, and does not authorize P09. The product-owner research-direction decision and subsequent independent reviewer disposition are recorded separately in Sections 4.1 and 4.4.

### 4.3 Sanitized accepted P08 source archive — 2027-01-02

- **Evidence classification:** RUNTIME-VERIFIED ARCHIVE INTEGRITY AND PROVENANCE; packaging and verification results supplied by the product owner from local Git Bash/Python execution.
- **Source repository:** `AA007-Lead-Follow-up-Prioritization-Intelligence-Development`.
- **Accepted source branch and commit:** `main` at `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`.
- **Archive:** `C:\Users\ACER\Documents\AA007_P08_Accepted_Source_Code_ae0ca8f7.zip`.
- **SHA-256:** `c55e95de860aefd9a77ac976a43ba3a4afdec50d8bee0e9ad5ddcaaf39664193`.
- **Sidecar:** `AA007_P08_Accepted_Source_Code_ae0ca8f7.zip.sha256`.
- **Manifest:** `AA007_P08_Accepted_Source_Code_ae0ca8f7_manifest.txt`.
- **Archive contents:** 173 files, 1.5 MB staging tree; backend and frontend source, tests, migrations, and root build/runtime configuration.
- **Integrity checks:** ZIP integrity test passed; independently recomputed SHA-256 matched the sidecar; all 173 archive entries matched the staging tree byte-for-byte; no missing or unexpected entries.
- **Explicit exclusion:** `frontend/p02-intake-test.csv` was excluded to avoid distributing unverified contact names. Historical Repomix XML/checksum files, documentation, local `.env` files, untracked files, backups, `.git` metadata, dependencies, caches, and generated build output were also excluded.
- **Credential scan interpretation:** No AWS-key patterns, GitHub-token patterns, or private-key markers were found. The API-key assignment match was a configuration reference. Email-pattern matches used `example.com` or `example.test`. `backend/.env.example` contains a placeholder API key and retains `P08_CRM_INGESTION_ENABLED=false`. This bounded scan is not an independent security certification.
- **Source-repository verification:** The repository HEAD matched the accepted commit. No tracked working-tree or staged changes relative to that commit were found. Three untracked items remained (`frontend/src/IntakePanel.tsx.backup`, `repomix-p02-fresh.xml`, and `repomix-p02-fresh.xml.sha256`); none was included in the archive.
- **Scope interpretation:** This is a sanitized source snapshot of the accepted P08 commit, not a new application build, a source modification, a P08.1 implementation, or authorization for P08.2/P09, live CRM activation, or production deployment.
- **Reproducibility note:** The ZIP entries use sorted paths and fixed timestamps. The archive hash identifies this exact generated ZIP; a regenerated archive should be independently hashed and compared rather than assumed to have the same digest.

### 4.4 Independent P08.1 review — 2027-01-02

- **Reviewer:** FDE Product and Engineering Review.
- **Review date:** 2027-01-02.
- **Review references supplied:** Research branch `p08.1/research-handoff-2027-01-02`; submitted commit `f88ba1967d900a007694e2a68b5c35da5e824813`; accepted P08 baseline `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`.
- **Review disposition:** Substantial research progress acknowledged; product positioning accepted as a research direction; Adopt / Adapt / Reject recommendations substantially aligned; six screen contracts accepted as draft research guidance; preservation of application source and research-only scope verified.
- **Repository comparison reported by reviewer:** 30 changed files; one additional research commit; no divergence from the accepted P08 baseline; no application runtime source changes.
- **Formal phase status:** P08.1 closure remains PENDING final documentation and evidence review. The reviewer stated that no additional software development or restart of research is required.
- **P08.2 clarification:** P08.2 is not mandatory. Earlier possible P08.2 references are superseded. P09 remains subject to P08.1 closure and separate authorization.
- **Continuing boundaries:** No unauthorized application-source changes, frontend implementation, backend/API/schema/business-rule changes, CRM integration, live customer data, CRM write-back, unapproved external lead contact, or production activation. Provider qualification remains open. Prototype visuals are presentation guidance, not an engineering specification.
- **Research classification:** Activity/outcome, target/actual, configurable queues, CRM activity, KPI drill-down, exception presentation, and evidence-visibility observations remain research observations, proposals, or customer-validation questions unless separately approved. A prototype omission does not establish an application capability gap.
- **G01 governance access check:** The reviewer-specified repository is `FDE-Projects-Infocreon/APEX-Enterprise-Lead-Response-Follow-up-Operations`; supplied repository URL: `https://github.com/FDE-Projects-Infocreon/APEX-Enterprise-Lead-Response-Follow-up-Operations`. Local `git ls-remote` returned no `HEAD` output. The supplied Discussion #13 URL returned HTTP 404. Authenticated verification could not be attempted because GitHub CLI (`gh`) is not installed. These results do not establish that the repository or discussion does not exist; private access, renamed resources, or other access restrictions remain possible.
- **G01 consequence:** Retain the reviewer-supplied repository and Discussion #13 references as unverified governance references. Do not substitute the previously inspected related repository or claim that the governing revision or discussion publication was independently verified.
- **Evidence boundary:** This record transcribes the independent review disposition supplied in the project conversation. It does not claim that the original review message, reviewer identity, or private governance resources were independently authenticated through GitHub.

## 4.5 Final independent-review handoff tracker — G01–G08

**Recorded:** 2027-01-02
**Overall status:** PARTIALLY COMPLETE — final evidence handoff and formal P08.1 closure remain pending.

| ID | Required handoff item | Current evidence and disposition | Remaining action | Status |
|---|---|---|---|---|
| G01 | Reconcile authoritative governance repository, Sets 01–04, decision rights, and Discussion #13. | Reviewer-specified repository and Discussion #13 references are recorded in Section 4.4. `git ls-remote` returned no HEAD; Discussion #13 returned HTTP 404; authenticated access was not tested because `gh` is unavailable. | Obtain an authoritative accessible governance reference or written confirmation of the applicable governing revision, decision owners, and closure authority. Do not substitute the previously inspected related repository. | PARTIAL — ACCESS UNVERIFIED |
| G02 | Consolidate personal examination of the existing application and representative user journeys. | Accepted P08 source identity, runtime checks, V01-01–V01-12 evidence, OCR records, and reported journey outcomes are documented. Full visual review remains incomplete for V01-01–V01-05 and V01-07–V01-12. | Consolidate the personally examined journeys, observed outcomes, screenshot references, and explicit NOT_RUN/NOT_VERIFIED limitations into one reviewable record. | PARTIAL — CONSOLIDATION AND VISUAL REVIEW OPEN |
| G03 | Consolidate commercial product research, firsthand visual references, and personal observations. | Bounded desk research covers LeadSquared, HubSpot Sales Hub, and Zoho CRM. User-reported HubSpot walkthrough observations and vendor documentation are distinguished. Comprehensive live-product testing is not claimed. | Ensure the handoff contains accessible visual references and clearly attributed personal observations where available; retain desk-research and unverified observations as such. Do not invent live-product examination. | PARTIAL — EVIDENCE CONSOLIDATION OPEN |
| G04 | Record independent product-owner reasoning, selected direction, and decision authority. | Product-owner research-direction decision is recorded in Section 4.1. Independent reviewer disposition is recorded separately in Section 4.4. The reviewer accepted the direction as research guidance, not customer approval or implementation authorization. | Preserve this distinction in the final handoff; no additional product-direction decision is implied. | COMPLETE — RESEARCH DECISION RECORDED |
| G05 | Provide both prototype concepts, rendered previews, and visual-baseline evidence. | Both recovered HTML artifacts, hashes, comparative selection, and source-level inspection are recorded in `prototype-handoff.md`. The product owner's desktop review of the preferred original and manual six-workspace responsive-navigation verification of a separate review copy are also recorded, including the review-copy hash and size. | Make both concepts and the preferred candidate's rendered desktop and narrower-viewport previews, including the responsive-review copy, accessible to the reviewer; complete and record any remaining rendered visual review. | PARTIAL — RENDERED EVIDENCE OPEN |
| G06 | Provide a personal walkthrough recording or an agreed accessible live equivalent. | The six-workspace product-owner walkthrough recording is located at `C:\\Users\\ACER\\Pictures\\APEX_P08_1_Product_Owner_Six_Workspace_Walkthrough_2027-01-02.mp4` (544,188,168 bytes; approximately 519 MiB). MP4 metadata duration is 493.467 seconds (00:08:13.47). The product owner confirmed local playback. A Google Drive reviewer link was supplied: https://drive.google.com/file/d/1ipf2t6vxhii0wp5iA-8ifZ64N_pfmuN7/view?usp=sharing. The product owner tested the supplied video Drive link while signed into a separate Gmail account; the video opened and played successfully. The complete independent-review package folder was also uploaded and shared at https://drive.google.com/drive/folders/1GuNoh6V3SKnYr_MKWArS9nk9d9Tjc2ic?usp=sharing. The product owner confirmed that this folder link was tested from a separate Google account and that the reviewer could see and open the files. Access is verified for those tested accounts; anonymous access and access from every possible reviewer account have not been tested. | Retain the recording, supplied link, and successful separate-account playback test as handoff evidence. | COMPLETE — REVIEWER LINK ACCESS VERIFIED |
| G07 | Provide a fresh code-only Repomix from the accepted P08 source, with checksum and manifest. | Generated from accepted P08 commit `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4` using Repomix 1.19.0. XML: `C:\\Users\\ACER\\Documents\\AA007_P08_1_Accepted_P08_Code_Only_ae0ca8f7.xml` (1,129,085 bytes); SHA-256 `a0b4b82d72a832f5cf618a209581d5716743c78c7d2760812870a4171df721be`. Sidecar: `AA007_P08_1_Accepted_P08_Code_Only_ae0ca8f7.xml.sha256`; manifest: `AA007_P08_1_Accepted_P08_Code_Only_ae0ca8f7_manifest.txt`. The 225-file staging inventory exactly matched the accepted commit's tracked paths; the XML contains 171 unique textual entries, with no unexpected, excluded, or duplicate paths. SHA-256 verification and XML/path validation passed. `frontend/src/assets/hero.png` was skipped as a binary asset and is explicitly disclosed in the manifest. | Preserve the archive, sidecar, and manifest as handoff evidence; do not add research documents or generated evidence to the code-only archive. | COMPLETE — VERIFIED |
| G08 | Classify research scope and distinguish proposals from approved requirements. | Final cross-document inspection reconciled the evidence map, six screen contracts, product direction, customer-validation queue, README, and prototype handoff. Product-owner research direction, independent reviewer research-direction disposition, accepted P08 baseline, customer-validation questions, prototype limitations, and formal phase-closure status are distinguished. No prototype omission is presented as a verified application defect, and no research proposal is represented as a customer-approved requirement. | Preserve these distinctions in subsequent handoff revisions; reopen G08 if a material scope or approval claim changes. | COMPLETE — SCOPE CLASSIFICATION AND CROSS-DOCUMENT RECONCILIATION VERIFIED |

### G01–G08 closure rule

- A tracker item may be marked COMPLETE only when its stated evidence is accessible and verified, or when the reviewer explicitly accepts a documented limitation.
- An unavailable private governance resource must remain ACCESS UNVERIFIED; it must not be represented as nonexistent.
- A reported filename is not proof that a recording or artifact is accessible.
- The sanitized source ZIP and research-document Repomix remain separate artifacts; only the independently verified fresh code-only archive, checksum, and manifest satisfy G07.
- Completion of G01–G08 evidence preparation does not itself constitute formal P08.1 phase closure.
- No application-source modification, implementation, P08.2, or P09 authorization is granted by this tracker.

## 5. Governance-source limitation

A Product Bible review copy (Set 01, v0.1.0, dated 2026-11-23) was identified in uploaded Library materials. It is marked for review and identifies its starting point as the separate repository `AA007-Lead-Follow-up-Prioritization-Intelligence` at source revision `027802146ee21690e005e64030cd33a4043a2d5a`. This differs from the current Development repository and accepted P08 baseline (`ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`). Its authority and applicability are not verified.

The full P08 closure/P08.1 authorization text supplied on 2027-01-02 establishes the communicated authorization and engineering boundary for P08.1; see Section 4.2.

The FDE Adaptive Phase Execution & Approval Guide v1.1 (22 November 2026), recovered from uploaded Library materials, states a generic governance model: the published phase post governs; the designated project lead/owner or formally delegated reviewer must explicitly approve a proposed execution-plan deviation; and only the designated reviewer approves formal phase closure and progression. The guide is a reusable team companion and does not establish that its generic approval and closure procedure was adopted for P08.1. The independent review supplied on 2027-01-02 is recorded in Section 4.4 under the reviewer label **FDE Product and Engineering Review**. Its recorded disposition accepts the product direction as research guidance and the six screen contracts as draft research guidance; it also confirms that no additional software development or restart of research is required. This records that an independent review was reported as completed, but does not independently authenticate the reviewer's identity or establish that the reviewer was formally designated or delegated phase-closure authority under the governing Sets 01–04. The reviewer-specified repository `FDE-Projects-Infocreon/APEX-Enterprise-Lead-Response-Follow-up-Operations` returned no HEAD line from the recorded `git ls-remote` check, and the Discussion #13 URL returned HTTP 404; authenticated access was not tested because `gh` was unavailable. These results do not establish that the private repository or discussion does not exist. Accordingly, the owner-approved governing Sets 01–04 revision, canonical product decision log, formally designated P08.1 closure authority, and applicable formal phase-closure procedure remain unverified. Formal P08.1 closure therefore remains pending; this limitation does not negate the recorded independent review or reverse the P08.1 authorization in Section 4.2.

A separate inspection of the related repository `AA007-Lead-Follow-up-Prioritization-Intelligence` on 2027-01-02 found branch `main` at HEAD `271dcf1031fd9230f334e9e59fbc0f524e2846b0`. Its only documentation file is `docs/architecture.md`; no Sets 01–04, product decision log, approval record, or phase-governance document was found. Its README describes deterministic application decision authority, not P08.1 approval or closure ownership. The repository had an untracked `backups/` directory, which was left untouched. This inspection does not establish the authoritative Sets 01–04 revision or identify the P08.1 independent reviewer.

The application repository was confirmed by the user as the intended location for the new Customer Validation Queue. That confirmation does not establish that the queue is an existing governance-owned register or that its contents have been approved.

The queue and research documents remain working P08.1 artifacts. P08.1 itself is authorized, and the independent research-direction review is recorded in Section 4.4. The reviewer reported that no additional software development or restart of research is required. Formal phase closure remains pending final documentation and evidence review. The owner-approved Sets 01–04 revision, formal closure authority, and applicable P08.1 closure procedure remain unverified as described above and in G01. Customer validation and the remaining G01–G08 evidence actions also remain open. This limitation does not reverse the authorization in Section 4.2 or the product-direction decision recorded in Section 4.1.

## 6. P08.1 completion review checklist

- [x] Reconcile P07 and P08 closure status in the existing gap register using supplied reviewer dispositions.
- [x] Create an initial Customer Validation Queue in the user-confirmed application repository.
- [x] Document proposed APEX product positioning and competitor research recommendations.
- [x] Draft six workspace screen contracts.
- [x] Record standalone prototype purpose, design direction, and limitations.
- [x] Map requirements, evidence classifications, and phase boundaries.
- [x] Verify original application checkout is at accepted P08 commit `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`.
- [x] Verify backend health, frontend health, and frontend API proxy health.
- [x] Capture V01-01 landing/dashboard screenshot (user-reported; visual review pending).
- [x] Confirm V01-01 screenshot file placement and checksum.
- [x] OCR-inspect V01-01 text content.
- [ ] Complete full visual inspection of V01-01 image.
- [x] Capture V01-02 through V01-12 screenshot evidence and verify recorded image checksums.
- [x] OCR-inspect V01-02 through V01-05 and V01-07 through V01-12; reconcile findings with the evidence register (V01-06 OCR unavailable).
- [x] Complete recorded visual review of V01-06 authenticated representative workspace.
- [ ] Complete full visual review of V01-01 through V01-05 and V01-07 through V01-12.
- [x] Capture and OCR-inspect additional HOT scenario business evidence, reviewer context, audit trail, and agent outputs (V01-09 through V01-12); full visual review remains pending.
- [x] Record the product owner's independent product-direction decision (2027-01-02; Section 4.1); the independent reviewer subsequently accepted it as research direction, not as customer approval or implementation authorization (Section 4.4).
- [x] Obtain and inspect the named P08.1 feeder ZIP; reconcile its requirements against the supplied 2026-12-30 authorization.
- [x] Record the independent P08.1 research-direction review and its stated disposition (Section 4.4); formal phase-closure authority and procedure remain unverified.
- [ ] Verify the owner-approved governing Sets 01–04 revision and formal P08.1 closure authority/procedure using an authoritative governance reference; retain Discussion #13 access as unverified (G01).
- [x] Reconcile open questions against the six screen contracts; document proposed accountable/supporting roles and minimum closure evidence. Named decision-makers and customer validation remain open in CV-01–CV-18.
- [x] Consolidate bounded competitor desk research for LeadSquared, HubSpot Sales Hub, and Zoho CRM; classify vendor sources and product-owner-reported observations; record Adopt / Adapt / Reject recommendations and the product owner's selection of the preferred research direction (2027-01-02). Independent live-product testing and customer validation were not performed and are not claimed.
- [x] Conduct the product-owner six-workspace walkthrough; locate the MP4, verify its metadata duration, and record product-owner-confirmed local playback. The supplied Drive link was successfully opened and played from a separate Gmail account; G06 reviewer-link access verified.
- [x] Compare the two recovered standalone prototype alternatives, record the product owner's preferred candidate, complete source-level inspection, and add the six-workspace screen-to-evidence traceability appendix.
- [ ] Complete remaining rendered visual review of the preferred prototype and reconcile any material findings with the screen contracts.
- [x] Generate and verify the sanitized 173-file accepted-P08 source archive and SHA256 (Section 4.3); retain it as a separate source-snapshot artifact.
- [x] Generate the fresh code-only Repomix from accepted P08 commit `ae0ca8f7de9a7ffbae7256c32419e5332af57cd4`; verify its 171 XML paths, 225-path staging inventory, SHA-256 sidecar, and manifest (G07).
- [x] Reconcile outgoing P08.1 evidence artifacts: 12 screenshot hashes and 11 OCR hashes verified against files; V01-06 OCR exception documented. The research handoff working tree contains only the three documented research-file modifications; the accepted application checkout has no tracked source modifications and retains three pre-existing untracked files (`frontend/src/IntakePanel.tsx.backup`, `repomix-p02-fresh.xml`, and `repomix-p02-fresh.xml.sha256`), left untouched.
- [x] Review all P08.1 artifacts together and record an explicit working disposition: prepared for independent review; not formally accepted or closed (Section 8).

## 7. Closure condition

P08.1 must not be described as formally accepted or fully closed merely because the research-direction review has occurred or these working documents exist.

The independent review dated 2027-01-02 is recorded in Section 4.4, including its disposition, reported evidence scope, limitations, and authorization boundary. That review accepted the research direction and draft screen contracts, but did not close P08.1.

P08.1 remains an authorized working research and product-ownership checkpoint. Outstanding validation, governance reconciliation, rendered visual review, and final documentation/evidence review remain open pending a separate formal phase-closure decision.

## Appendix A — Six-workspace screen-to-evidence traceability

**Date:** 2027-01-02

**Purpose:** Connect the six draft screen contracts and preferred standalone prototype to existing P08 evidence, P08.1 research inputs, intended user roles, and outstanding validation. This appendix extends the existing evidence map; it does not create new product requirements or upgrade evidence classifications.

| Workspace | Intended role | Contract requirements and prototype coverage | Relevant P08 evidence | Relevant P08.1 research inputs | Open validation and phase boundary |
|---|---|---|---|---|---|
| Intelligence Dashboard | Sales manager / operations lead | Lead attention, priority distribution, overdue/due-soon/unassigned obligations, SLA context, activity versus outcome metrics, validated targets versus actuals, data freshness, and authorized drill-down. Prototype coverage is partial; source inspection did not identify explicit activity-versus-outcome reporting or target-versus-actual measures. | P06 report and JSON export are USER-REPORTED. V01-05 captures the reporting interface and displayed counts; screenshot integrity and OCR are recorded, but full visual review remains pending. Audit persistence, cross-team isolation, and nonempty export are not established. | LeadSquared ACE SPM vendor article describes individual/team performance, activity and outcome metrics, goals, and performance reporting. Zoho Reports and Analytics Dashboards documentation describes reports, charts, KPIs, and sharing. These are RESEARCH INPUTS, not customer requirements. | Validate metric definitions, denominators, cutoffs, target ownership, filters, permissions, and evidence drill-down. Do not treat illustrative prototype metrics as live reporting. No implementation authorized in P08.1. |
| Representative Workspace | Sales representative | Assigned obligations, recommended action, due/overdue state, next activity, last contact, related CRM activities, saved views, configurable columns, and explicit empty states. Prototype coverage is partial; explicit CRM activity states and obligation-fulfilment evidence are not established. | P04 authentication and empty queue retrieval are USER-REPORTED. V01-06 records an authenticated empty queue and received visual review. V01-07 and V01-08 record the assigned lead and expanded context; screenshot/OCR evidence is recorded, with full visual review pending. No representative action submission is evidenced. | HubSpot Sales Hub walkthrough findings are USER-REPORTED. Zoho Leads/List Views and Tasks, Meetings and Calls documentation describe criteria-based views, configurable columns, related activities, and open/completed activity concepts. | Validate representative queue fields, saved views, permitted actions, activity history, and the distinction between CRM activities and APEX obligations and fulfilment evidence. No lead-contact or workflow action is authorized by the prototype. |
| Lead Intelligence Profile | Representative / manager | Consolidated lead identity and source provenance, lifecycle stage, interaction history, deterministic score, named rules, recommendation, obligation ownership/deadline, response-clock evidence, data-quality warnings, and identity conflicts. Prototype coverage is partial; unresolved identity-conflict handling is not explicit. | V01-08 records expanded lead context, eligibility display, deadline, obligation version, and reassignment history. V01-09 records the HOT seed-scenario recommendation, score components, and triggered rule. These are screenshot/OCR and user-transcribed evidence within their stated limits, not proof of durable audit retention or customer data provenance. | Competitor research provides adjacent lead-record, activity-history, and lead-management patterns from HubSpot and Zoho. No competitor observation is treated as proof of APEX identity-resolution requirements. | Validate trusted source fields, identity keys, source precedence, interaction history, conflict ownership, and the meaning of fulfilment evidence. Preserve deterministic scoring and distinguish absent data from negative evidence. No scoring or rule changes authorized in P08.1. |
| Manager Operations | Sales manager / operations lead | Team workload, ownership, unassigned and overdue obligations, callback and escalation state, policy evidence, reports/KPIs, activity versus outcome metrics, target-versus-actual measures, and authorized drill-down. Prototype coverage is partial; KPI reporting, target comparisons, and supporting-evidence drill-down are not explicit. | P05 manager workspace and queue availability are USER-REPORTED; reassignment, deferral, and escalation were NOT_RUN in the earlier walkthrough. V01-05 captures reporting controls and displayed counts. The separately recorded reassignment of `LEAD-HOT-001` has one corresponding audit event and one action event, as recorded in the earlier runtime evidence. | LeadSquared ACE SPM vendor descriptions cover individual/team performance and goals. Zoho Home Tab and Reports/Dashboards documentation describes manager pages, reports, KPIs, and sharing. HubSpot manager visibility findings are USER-REPORTED. | Validate workload factors, assignment authority, approval requirements, escalation and deferral policies, manager metrics, and access-controlled drill-down. Do not infer customer-approved policies from P08 synthetic or test scenarios. |
| Intake and Exceptions | Authorized intake operator / source steward | Manual/CSV intake, source identity and revision, timestamps, validation failures, missing fields, duplicates/conflicts, and staged/accepted/rejected/quarantined states. Prototype coverage is partial; detailed source-revision and conflict-resolution evidence is not established. | P08 accepted the manual/CSV continuity boundary with limitations. Intake controls and an empty conflict queue were USER-REPORTED. V01-03 and V01-04 contain screenshot/OCR observations of intake controls and fields. Staging, CSV processing, conflict resolution, and accepted-row processing were NOT_RUN. | Zoho Leads documentation describes multiple lead-entry routes, configurable fields, and manual/rule-based assignment. This is vendor documentation, not proof of APEX intake requirements or tested provider behavior. | Validate canonical identity, source precedence, mandatory fields by source/stage, revision semantics, quarantine criteria, and conflict ownership. No silent merge/overwrite or unapproved resolution workflow may be inferred. |
| Explainability and Audit | Manager / reviewer / authorized auditor | Workflow and audit identifiers, normalized input snapshot, score components, triggered rules, final recommendation, execution trace, errors, timestamps, and optional AI/provider metadata. Prototype has good concept coverage, but does not demonstrate durable persistence or real audit execution. | V01-09 through V01-12 record HOT scenario business evidence, reviewer context, audit display, and agent outputs. V01-11 explicitly displays process-local in-memory audit storage. These captures do not establish durable retention, complete trace integrity, or recovery. P08 accepted deterministic outputs as authoritative and optional AI as explanatory only. | Competitor research informs general expectations for visible activity, reporting, and management evidence. It does not establish APEX audit-retention, privacy, or AI-provider requirements. | Validate evidence access by role, retention, privacy, audit completeness, and any future provider approval. Generated wording must never change deterministic priority, recommendation, eligibility, or clocks. Live AI use and durable audit claims remain subject to separate verification and approval. |

### Appendix A.1 — Evidence interpretation rules

1. **ACCEPTED BASELINE** identifies capabilities or restrictions established by the accepted P08 baseline; it does not mean every proposed screen element is already implemented.
2. **USER-REPORTED** identifies walkthrough or runtime information supplied by the product owner that has not been independently inspected.
3. **RUNTIME-VERIFIED** applies only to the exact runtime or repository check performed and does not establish untested business behavior.
4. **Screenshot/OCR evidence** establishes file integrity and recognized or transcribed screen content within the recorded limits. It does not substitute for full visual review or prove that displayed data is synthetic.
5. **RESEARCH INPUT** identifies competitor documentation or walkthrough findings. Vendor descriptions, user-reported observations, and firsthand live-product observations must remain distinguishable.
6. **PRODUCT PROPOSAL** identifies a suggested APEX treatment. It is not a customer-approved requirement unless separately validated and accepted.
7. **NOT_RUN**, **NOT_VERIFIED**, and **BLOCKED** must remain explicit where applicable. An empty queue, absent evidence, or unavailable policy must not be interpreted as successful completion or a zero-valued business result.

### Appendix A.2 — Phase and authorization interpretation

- The six workspaces were selected as the preferred P08.1 research concept, not approved as application routes or an implementation specification.
- This traceability appendix is research and review documentation within the authorized P08.1 boundary.
- P08.1 does not authorize application-source changes, frontend implementation, backend or schema changes, CRM integration, production activation, live customer data, write-back, or external lead contact.
- P08.2 is not a mandatory phase and is not authorized. The independent reviewer accepted the P08.1 research direction and draft screen contracts on 2027-01-02; formal P08.1 phase closure remains pending final documentation and evidence review. P09 remains HELD pending that closure and separate authorization.
- Completion of this appendix does not close the outstanding rendered visual review, customer-validation, governance reconciliation, or independent phase-acceptance requirements. The evidence archive verification and product-owner walkthrough are recorded as completed, subject to their documented evidence limitations.

## 8. Consolidated P08.1 working disposition — 2027-01-02

**Disposition: INDEPENDENT RESEARCH-DIRECTION REVIEW RECORDED — P08.1 FORMAL PHASE CLOSURE PENDING.**

### Review scope

The product-owner working review consolidates the P08.1 research and evidence package: README, product direction, six screen contracts, customer-validation queue, prototype handoff, this evidence and phase map (including V01 records and the six-workspace traceability appendix), `docs/gap-analysis.md`, bounded competitor research, the preferred standalone prototype and its source-level inspection, and the sanitized accepted-P08 source archive.

### Recorded outcome

- On 2027-01-02, the product owner independently selected five high-level recommendations as the preferred research direction: CRM-independent APEX positioning; deterministic prioritization with human-governed ownership; the six-workspace concept; the professional light visual baseline; and competitor-informed Adopt / Adapt / Reject recommendations. The independent reviewer subsequently accepted this direction as research guidance, not as customer approval or an implementation specification (Section 4.4).
- The research package, supporting evidence records, preferred prototype selection, source-level inspection, screenshot/OCR checksum reconciliation, and sanitized 173-file accepted-P08 archive verification are recorded as completed, subject to their stated evidence limitations.
- The product-owner walkthrough is not customer validation, independent review, or formal phase acceptance. The recording duration and recording-file location have not been verified.
- The preferred prototype remains a non-functional standalone concept. Product-owner manual desktop review and a separate responsive-review copy's six-workspace navigation check are recorded in `prototype-handoff.md`; these do not constitute complete visual acceptance or reviewer-accessible rendered evidence.
- The Product Bible's primary and secondary customer profiles remain hypotheses, not confirmed target segments or validated first-customer decisions.

### Outstanding conditions

- Checklist item 353 remains open: make the preferred prototype's rendered desktop and narrower-viewport previews accessible to the reviewer, complete any remaining rendered visual review, and reconcile material findings with the screen contracts. The product owner's manual responsive-navigation check is recorded in `prototype-handoff.md` and does not close this item.
- Customer validation remains open under CV-01–CV-15 and CV-17–CV-18. CV-16 is only partially reconciled; governing-source authority and the phase-closure workflow remain unverified.
- The owner-approved governing Sets 01–04 revision, canonical decision source, and full governance decision-rights record remain unverified. The reviewer-specified repository returned no `HEAD` from `git ls-remote`; Discussion #13 returned HTTP 404; authenticated access could not be tested because `gh` is not installed. See Section 4.4. The reviewer identity and closure authority are recorded as supplied in the independent review message, not independently authenticated against GitHub.
- The prototype's documented six-workspace coverage gaps remain research findings requiring validation; they are not implementation authorization.
- Independent reviewer acceptance of the research direction and draft screen contracts is recorded in Section 4.4. Formal P08.1 phase closure is still pending final documentation and evidence review; no formal closure decision is recorded.

### Authorization boundary

This disposition does not authorize application-source changes, implementation, P08.2, P09, CRM integrations, live customer data, CRM write-back, external lead contact, production activation, or any expansion beyond the supplied P08.1 research and non-functional prototype authorization. P08 remains at its accepted baseline. P08.2 is not mandatory and is not authorized. P09 remains HELD pending formal P08.1 closure and separate authorization.

### Review and closure status

This is a product-owner working disposition updated to reflect the independent review dated 2027-01-02. The reviewer accepted substantial research progress and the product direction as research guidance, but explicitly left P08.1 formal closure pending final documentation and evidence review. P08.1 is therefore NOT formally closed. Outstanding validation, governance reconciliation, rendered visual review, final evidence handoff, and formal phase-closure requirements remain open.
