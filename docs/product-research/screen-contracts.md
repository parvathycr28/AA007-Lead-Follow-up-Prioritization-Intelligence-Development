# APEX P08.1 — Draft Screen Contracts

**Date:** 2026-12-30
**Status:** Draft product contracts for review; not implementation specifications
**Design:** Professional light interface with navy navigation/headings and restrained status colors

## Shared contract

- Deterministic APEX outputs are authoritative for recommendation, priority, eligibility, and clocks.
- AI wording, if present, is optional and explanatory only.
- Missing or unknown evidence must not be silently treated as zero, low priority, or completion.
- Human actions must be distinguishable from recommendations and system-generated events.
- Ownership, timestamps, source provenance, and audit references should be available where relevant.
- Unknown policy must be presented as unknown or not configured, not inferred.
- Routine users should see concise explanations; technical trace and raw evidence should be expandable.
- All examples in the standalone concept use synthetic data.
- These contracts do not authorize application implementation.

## 1. Intelligence Dashboard

**Primary user:** Sales manager / operations lead

**Purpose:** Provide a high-level view of lead attention, follow-up workload, exceptions, and operational evidence.

**Information:**
- actionable lead counts and priority distribution;
- overdue, due-soon, and unassigned follow-up obligations;
- SLA outcomes with cutoff and denominator context;
- activity metrics distinguished from outcome metrics;
- validated targets compared with actual results, where applicable;
- unknown eligibility and missing evidence;
- callback and backlog summaries;
- data freshness and report cutoff;
- aggregate measures with access to supporting lead-level evidence where authorized.

**Actions:**
- filter by team, owner, period, and operational state;
- open a relevant queue or lead profile;
- inspect metric definitions and evidence basis.

**States and safeguards:**
- empty state must be distinct from zero performance;
- undefined percentages must remain undefined when the denominator is zero;
- current-state backlog must not be presented as historical cutoff state;
- unavailable thresholds and unknown eligibility must be visible.

**Acceptance questions:**
- Which measures are essential to each manager role?
- Which filters and time windows are required?
- Which metrics require customer-approved definitions?
- Which activity metrics must be distinguished from outcomes?
- Are target-versus-actual comparisons required?
- Which aggregate measures require lead-level drill-down and supporting evidence?

## 2. Representative Workspace

**Primary user:** Sales representative

**Purpose:** Help a representative identify and work assigned follow-up obligations.

**Information:**
- assigned leads and obligations;
- priority and recommended action;
- due, overdue, and next activity;
- last contact and interaction summary;
- related CRM activities, with open and completed states distinguishable;
- missing information and eligibility state;
- concise explanation of why attention is needed;
- saved views and configurable queue columns, subject to validated role needs.

**Actions:**
- filter and sort the queue;
- open a lead profile;
- record permitted human follow-up outcomes when separately authorized by product scope.

**States and safeguards:**
- empty queue must be explicit;
- no action should be implied merely by opening a lead;
- overdue and due-soon states must be distinguishable;
- missing data must not be presented as low priority.

**Acceptance questions:**
- Which personal views, saved views, configurable columns, and task categories are required?
- Which actions may representatives record?
- Which fields and activity details are essential?
- Which CRM activity states must be visible?
- How should recorded activities be distinguished from APEX obligations and fulfilment evidence?

## 3. Lead Intelligence Profile

**Primary user:** Representative / manager

**Purpose:** Present a consolidated, explainable view of one lead and its follow-up context.

**Information:**
- lead identity and source provenance;
- lifecycle stage and contact availability;
- last contact and interaction timeline;
- deterministic score and component breakdown;
- recommendation, named rules, and reason;
- obligation owner, due time, and response-clock evidence;
- data-quality warnings and unresolved identity conflicts.

**Actions:**
- inspect source and interaction history;
- expand scoring and rule evidence;
- inspect workflow and audit details;
- navigate to permitted ownership or follow-up workflows.

**States and safeguards:**
- distinguish source observations from normalized lead fields;
- show unresolved conflicts explicitly;
- distinguish absent data from negative evidence;
- do not imply that a recommendation contacted the lead.

**Acceptance questions:**
- Which source fields and interactions are trusted?
- Which history must be retained and displayed?
- What identity conflicts require human resolution?

## 4. Manager Operations

**Primary user:** Sales manager / operations lead

**Purpose:** Support governed oversight of team ownership, overdue work, and exceptions.

**Information:**
- team workload and representative ownership;
- unassigned and overdue obligations;
- callback state;
- escalation state and audit reference;
- relevant deadline and policy evidence;
- manager reports, dashboards, and KPI summaries;
- activity metrics distinguished from outcome metrics;
- approved target-versus-actual measures, where applicable;
- authorized drill-down from aggregate team measures to individual leads and supporting evidence.

**Actions:**
- filter by team, owner, and exception type;
- inspect an obligation and its history;
- access separately authorized ownership workflows.

**States and safeguards:**
- role and organization/team scope must be enforced by the application;
- reassignment, deferral, and escalation must not be implied as available when policy or authorization is absent;
- no synthetic policy value is a customer-approved default;
- human decisions and system events must be auditable.

**Acceptance questions:**
- What workload and assignment factors are permitted?
- Which manager actions require approval?
- What deferral and escalation policies are approved?
- Which reports, dashboards, and KPIs are needed?
- Which activity and outcome metrics must remain separate?
- Is target-versus-actual reporting required?
- What manager drill-down and supporting evidence are necessary?

## 5. Intake and Exceptions

**Primary user:** Authorized intake operator / source steward

**Purpose:** Review incoming lead data and identify validation, identity, and source conflicts.

**Information:**
- manual and CSV intake status;
- source and external record identity;
- source revision and timestamps;
- validation failures and missing fields;
- duplicate or conflicting identity records;
- accepted, rejected, quarantined, or review-required states.

**Actions:**
- stage manual or CSV records;
- inspect validation results;
- review conflict records;
- perform resolution only where a separately approved workflow exists.

**States and safeguards:**
- no silent merge or overwrite of conflicting identity records;
- preserve source provenance and revision evidence;
- distinguish staged, accepted, processed, and quarantined states;
- empty review queue must be explicit.

**Acceptance questions:**
- What is the canonical identity key?
- Who owns source precedence and conflict resolution?
- Which fields are mandatory by source and lifecycle stage?

## 6. Explainability and Audit

**Primary user:** Manager / reviewer / authorized auditor

**Purpose:** Make deterministic decisions and workflow execution inspectable without exposing unnecessary technical complexity in routine work.

**Information:**
- workflow and audit identifiers;
- normalized input snapshot;
- agent outputs and score components;
- triggered rules and final recommendation;
- execution trace, errors, and timestamps;
- optional generated explanation and provider metadata, if enabled and approved.

**Actions:**
- expand technical trace;
- inspect decision evidence;
- inspect audit history and provenance.

**States and safeguards:**
- distinguish deterministic evidence from generated wording;
- show AI disabled, skipped, unavailable, or failed states accurately;
- no generated wording may change priority, recommendation, eligibility, or clocks;
- sensitive payloads and unnecessary personal data must not be exposed;
- a trace is not proof of durable audit retention unless persistence is verified.

**Acceptance questions:**
- Which evidence is needed by representatives, managers, and auditors?
- What audit retention and access rules apply?
- What privacy and provider approvals are required before any live AI use?

## Cross-screen acceptance dependencies

The following customer/product decisions remain open and are tracked in [`customer-validation-queue.md`](customer-validation-queue.md):

- SLA definitions, calendars, clock rules, and at-risk thresholds;
- deferral eligibility, durations, limits, and approvals;
- escalation levels, thresholds, recipients, and routing;
- lead identity, source precedence, and conflict ownership;
- eligibility and correction semantics;
- assignment and workload policy;
- CRM provider and connection qualification;
- AI provider, privacy, and operational approval;
- representative and manager role-specific workflows.

## Prototype boundary

The standalone P08.1 prototype is a nonfunctional product concept using illustrative synthetic data. Its controls do not connect to the application, backend, database, or CRM and must not be treated as working product behavior or acceptance evidence.
