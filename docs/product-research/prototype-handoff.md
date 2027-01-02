# APEX P08.1 — Standalone Prototype Handoff

**Date:** 2026-12-30
**Artifact:** APEX standalone product concept
**Status:** Design direction reviewed positively by product owner; not an application implementation

## Purpose

The standalone prototype communicates the proposed six-workspace APEX product experience and the professional light visual direction.

It is a research and discussion artifact. It is not a working application release, production UI, functional specification, or proof of backend behavior.

## Design direction

- White and light-grey surfaces.
- Navy navigation, headings, and primary actions.
- Restrained semantic status colors.
- Readable activity timelines.
- Concise decision explanations with expandable technical evidence.
- AI information presented in light-blue panels using the same overall theme.
- Deterministic evidence and optional generated wording remain visually distinguishable.

## Workspace coverage

1. Intelligence Dashboard
2. Representative Workspace
3. Lead Intelligence Profile
4. Manager Operations
5. Intake and Exceptions
6. Explainability and Audit

The six workspaces are concept-level navigation and information groupings. Their inclusion does not establish approved application routes or implementation scope.

## Interaction and data limitations

- Illustrative synthetic data only.
- No application API, backend, database, or CRM connection.
- No real authentication or authorization.
- No persistent state or real workflow execution.
- Concept controls do not perform reassignment, deferral, escalation, intake, or lead-contact actions.
- Displayed metrics and records are illustrative, not live operational evidence.

## Acceptance boundary

The product owner expressed positive approval of the visual concept and requested continuation with the consistent light theme. This is design-direction feedback, not formal acceptance of every screen, workflow, metric, policy, or implementation requirement.

On 2027-01-02, the product owner independently selected five high-level recommendations as the preferred P08.1 research direction. The independent reviewer subsequently accepted that direction as research guidance, not as customer approval or an implementation specification. The screen contracts and customer-validation queue remain drafts; detailed screen-level requirements, customer policies, and operating decisions remain open.

## Recovered standalone artifacts

Two standalone HTML artifacts were recovered from the ChatGPT Library and materialized for inspection on 2027-01-02:

| Artifact | Size | SHA-256 | Current disposition |
|---|---:|---|---|
| `APEX_P08_1_standalone_product_concept.html` | 24,518 bytes | `05530dc715d88dbcaa4c64b3f8bbded238a012afc4f8a6f3475493a7ed048f00` | Alternate retained for reference; not selected as the preferred direction. |
| `APEX_P08_1_standalone_prototype.html` | 27,062 bytes | `d1c05b8d1eea7c9e3d8d1bdc92ad38cff6f753e3bb3580822c885d9ab47ffb8a` | **User-selected preferred candidate** for the six-workspace visual baseline. |

**Comparative review and disposition — 2027-01-02:** The product owner/user compared both recovered HTML artifacts and judged `APEX_P08_1_standalone_prototype.html` more coherent. Record this as the user's comparative visual judgment and preferred prototype direction. It is not independent reviewer acceptance or formal P08.1 phase closure.

**Manual rendered review — 2027-01-02:** The product owner reviewed the preferred original in a desktop browser, navigated its six workspaces, and reported no obvious visual defects. A narrower-viewport check at 390×844 exposed a navigation gap in the original: its desktop sidebar was hidden and no mobile replacement navigation was available. A separate review copy, `APEX_P08_1_standalone_prototype_responsive_review.html`, was therefore created in Downloads; the original preferred artifact was not edited. The review copy is 28,551 bytes, SHA-256 `5886e10a9d4c515af0dff482d60b10a3d9844eff025a69a6fad1857fec3e954a`. It adds a six-option mobile workspace selector while retaining the desktop sidebar. The product owner opened the review copy and confirmed the selector was visible at 390×844 and 700×844, and that all six selections updated workspace content and the breadcrumb. This is manual product-owner browser verification only; no automated viewport, browser-compatibility, or accessibility testing is claimed. The review copy is a separate local artifact, not a version-controlled repository file and not part of the application source repository.

The selected original artifact remains a standalone, non-functional prototype. Source-level inspection has verified its six-workspace navigation, synthetic/demo labeling, interaction limitations, responsive CSS breakpoints, and absence of external scripts, API calls, browser storage, or CRM connections. The manual rendered checks above supplement, but do not replace, source inspection or constitute complete visual acceptance. Screen-to-evidence traceability is recorded in Appendix A of evidence-and-phase-map.md. Reviewer-accessible rendered previews and any remaining full visual review remain outstanding. Neither recovered original artifact nor the separate responsive-review copy is established as a version-controlled repository file.

The artifacts have not been copied into the application source repository. Their recovery does not authorize application implementation or alter the accepted P08 source.

## Phase boundary

P08.2 is not mandatory and is not authorized. This handoff does not authorize application source changes, CRM integration, production activation, or P09. Any implementation requires separate authorization after formal P08.1 closure.

## Source-level prototype inspection — 2027-01-02

**Artifact inspected:** `APEX_P08_1_standalone_prototype.html`

**Artifact identity:**
- Size: 27,062 bytes.
- SHA-256: `d1c05b8d1eea7c9e3d8d1bdc92ad38cff6f753e3bb3580822c885d9ab47ffb8a`.
- The inspected artifact matches the user-selected preferred candidate recorded above.

**Inspection classification:** Source-level inspection of the recovered standalone HTML. This is not a rendered visual acceptance test, functional application test, or independent P08.1 review.

**Verified source-level properties:**
- Six workspace navigation entries are present.
- Synthetic/demo-environment labeling is present.
- The prototype explicitly identifies the absence of a backend, persistence, and CRM connection.
- Workspace navigation switches between concept views.
- Responsive CSS breakpoints are present.
- No external script dependencies, API calls, browser storage, or CRM connections were identified in the inspected source.
- Business workflow controls remain illustrative; they do not execute real reassignment, deferral, escalation, intake, or lead-contact actions.

**Screen-contract coverage assessment:**

| Workspace | Source-level assessment | Outstanding coverage |
|---|---|---|
| Intelligence Dashboard | Partial | Activity-versus-outcome reporting and validated target-versus-actual measures are not explicit. |
| Representative Workspace | Partial | Explicit CRM activity history, open/completed states, and fulfilment evidence are not established. |
| Lead Intelligence Profile | Partial | Unresolved identity-conflict handling is not explicit. |
| Manager Operations | Partial | KPI reporting, target-versus-actual measures, and supporting-evidence drill-down are not explicit. |
| Intake and Exceptions | Partial | Detailed source-revision and conflict-resolution evidence is not established. |
| Explainability and Audit | Good concept coverage | Durable persistence and audit execution are not demonstrated; the prototype is non-functional. |

**Disposition:**
- Retain the user-selected prototype as the preferred six-workspace concept.
- Record the identified gaps as prototype coverage gaps, not as proof that the application lacks those capabilities.
- Keep detailed screen requirements and customer operating policies open for validation.
- Do not modify application source or treat this inspection as authorization for P08.2 or P09.

**Remaining handoff checks:**
- Manual desktop review and the six-workspace responsive-navigation check are recorded above. Reviewer-accessible rendered previews and any remaining full visual review remain outstanding.
- Independent review of the research direction and draft screen contracts is recorded in evidence-and-phase-map.md, Section 4.4. Formal P08.1 phase closure remains outstanding pending final documentation and evidence review. Governing-source and decision-rights verification remains open under CV-16.

## Product-owner six-workspace walkthrough — 2027-01-02

**Status:** COMPLETED — product-owner walkthrough captured.

**Recording:** `APEX_P08_1_Product_Owner_Six_Workspace_Walkthrough_2027-01-02.mp4`

**Local artifact:** `C:\\Users\\ACER\\Pictures\\APEX_P08_1_Product_Owner_Six_Workspace_Walkthrough_2027-01-02.mp4`

**Recording metadata and playback:**
- File size: 544,188,168 bytes (approximately 519 MiB).
- MP4 metadata duration: 493.467 seconds (00:08:13.47).
- Product owner confirmed that the recording opens and plays on the local Windows computer.

**Reviewer delivery:**
- Walkthrough recording: https://drive.google.com/file/d/1ipf2t6vxhii0wp5iA-8ifZ64N_pfmuN7/view?usp=sharing
- Complete independent-review package folder: https://drive.google.com/drive/folders/1GuNoh6V3SKnYr_MKWArS9nk9d9Tjc2ic?usp=sharing
- The complete package contains the four research documents, accepted P08 source archive and integrity files, three standalone prototype artifacts, walkthrough recording, README, and SHA-256 checksum manifest.
- Product owner reports that the package folder is shared with the intended reviewer.
- Product owner confirmed that the package folder link was tested from a separate Google account and that the reviewer could see and open the files. Folder access is verified for that tested account; anonymous access and access from every possible reviewer account are not claimed.
- Product owner separately tested the walkthrough recording link from a separate Gmail account; the video opened and played successfully.
- G06 reviewer-link access verification is complete for the tested account. This delivery evidence does not constitute independent reviewer acceptance or formal P08.1 phase closure.

**Artifact demonstrated:** `APEX_P08_1_standalone_prototype.html`

**Walkthrough evidence (product-owner-reported):**
- All six concept workspaces were demonstrated.
- No navigation or visual issues were reported during the walkthrough.
- The walkthrough used the standalone synthetic-data prototype.
- The prototype's non-functional controls and absence of backend, persistence, and CRM connectivity remain applicable limitations.

**Evidence classification and boundary:**
- This is product-owner walkthrough evidence, not customer validation, independent reviewer acceptance, or formal P08.1 phase acceptance.
- The walkthrough does not establish that proposed workflows, metrics, or operating policies have been validated.
- No application source changes or implementation authorization result from this walkthrough.
