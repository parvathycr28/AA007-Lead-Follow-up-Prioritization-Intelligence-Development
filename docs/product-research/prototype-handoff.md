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

The five high-level product-direction items were formally accepted by the product owner on 2027-01-02, as recorded in `product-direction.md`. The screen contracts and customer-validation queue remain drafts; detailed screen-level requirements, customer policies, and operating decisions remain open.

## Recovered standalone artifacts

Two standalone HTML artifacts were recovered from the ChatGPT Library and materialized for inspection on 2027-01-02:

| Artifact | Size | SHA-256 | Current disposition |
|---|---:|---|---|
| `APEX_P08_1_standalone_product_concept.html` | 24,518 bytes | `05530dc715d88dbcaa4c64b3f8bbded238a012afc4f8a6f3475493a7ed048f00` | Alternate retained for reference; not selected as the preferred direction. |
| `APEX_P08_1_standalone_prototype.html` | 27,062 bytes | `d1c05b8d1eea7c9e3d8d1bdc92ad38cff6f753e3bb3580822c885d9ab47ffb8a` | **User-selected preferred candidate** for the six-workspace visual baseline. |

**Comparative review and disposition — 2027-01-02:** The product owner/user compared both recovered HTML artifacts and judged `APEX_P08_1_standalone_prototype.html` more coherent. Record this as the user's comparative visual judgment and preferred prototype direction. It is not independent reviewer acceptance or formal P08.1 phase closure.

The selected artifact remains a standalone, non-functional prototype. Source-level inspection has verified its six-workspace navigation, synthetic/demo labeling, interaction limitations, responsive CSS breakpoints, and absence of external scripts, API calls, browser storage, or CRM connections. Screen-to-evidence traceability is recorded in Appendix A of evidence-and-phase-map.md. Rendered visual review and responsive presentation review remain outstanding; no complete visual acceptance is claimed. Neither artifact is established as a version-controlled repository file.

The artifacts have not been copied into the application source repository. Their recovery does not authorize application implementation or alter the accepted P08 source.

## Phase boundary

This handoff does not authorize P08.2, application source changes, CRM integration, production activation, or P09. Any implementation requires separate authorization after P08.1 review and acceptance.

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
- Rendered visual review and responsive presentation review remain outstanding.
- Independent P08.1 review and formal phase acceptance remain outstanding. Governing-source and reviewer/closure authority verification is also open under CV-16.

## Product-owner six-workspace walkthrough — 2027-01-02

**Status:** COMPLETED — product-owner walkthrough captured.

**Recording:** `APEX_P08_1_Product_Owner_Six_Workspace_Walkthrough_2027-01-02.mp4`

**Artifact demonstrated:** `APEX_P08_1_standalone_prototype.html`

**Walkthrough evidence (product-owner-reported):**
- All six concept workspaces were demonstrated.
- No navigation or visual issues were reported during the walkthrough.
- The walkthrough used the standalone synthetic-data prototype.
- The prototype's non-functional controls and absence of backend, persistence, and CRM connectivity remain applicable limitations.
- Recording duration has not yet been verified.

**Evidence classification and boundary:**
- This is product-owner walkthrough evidence, not customer validation, independent reviewer acceptance, or formal P08.1 phase acceptance.
- The walkthrough does not establish that proposed workflows, metrics, or operating policies have been validated.
- No application source changes or implementation authorization result from this walkthrough.
