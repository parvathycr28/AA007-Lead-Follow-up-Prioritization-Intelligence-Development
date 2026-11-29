# P01 — Durable Data, Scope and Audit Validation

- **Case ID:** AA007
- **Case Study:** Lead Follow-up Prioritization Intelligence
- **Product:** APEX — Lead Intelligence Platform
- **Phase:** P01 — Durable Data, Scope and Audit
- **Validation:** P01-V01
- **Environment:** Local Docker Compose with synthetic validation data
- **Status:** P01-V01 local validation passed; evidence package reviewed; feature branch pushed and merged into Development main.

## 1. Objective

Verify that scoped leads, workflow jobs, decisions, obligations and audit events are durably persisted, and that organization, team and role boundaries are enforced.

## 2. Database and migration validation

| Check | Result | Evidence |
|---|---|---|
| PostgreSQL database available | PASS | Docker PostgreSQL container healthy |
| Initial migration | PASS | Migration chain applied to isolated test database |
| Repeated migration | PASS | Repeated `alembic upgrade head` completed |
| Migration revision | PASS | `007c520ee5cc (head)` |
| Migration model consistency | PASS | `alembic check` reported no new upgrade operations |
| Docker migration configuration | PASS | Alembic configuration and migration scripts included in backend image |
| Database data retained across backend rebuild/restart | PASS | Lead, decision, job and obligation retrieved after restart |

## 3. Durable workflow validation

| Check | Result | Evidence |
|---|---|---|
| Scoped lead creation | PASS | API returned HTTP 202 |
| Workflow job processing | PASS | Separate worker process completed the job |
| Decision persistence | PASS | Hot scenario decision retrieved from database |
| Recommendation | PASS | `FOLLOW_UP_NOW` |
| Score | PASS | 95 |
| Reason code | PASS | `OVERDUE_FOLLOW_UP` |
| Workflow audit | PASS | `lead.created` and `workflow.evaluated` audit events verified |
| Obligation creation | PASS | API returned HTTP 201 |
| Obligation audit | PASS | `obligation.created` audit event verified |
| Lead and decision after backend restart | PASS | Same lead, decision and completed job retrieved |
| Obligation after backend rebuild/restart | PASS | Same obligation and due date retrieved |

## 4. Authentication and authorization validation

| Check | Result | Evidence |
|---|---|---|
| Unauthenticated lead read | PASS | HTTP 401 |
| Unauthenticated lead creation | PASS | HTTP 401 |
| Unauthenticated export | PASS | HTTP 401 |
| Representative own-team access | PASS | Automated API and security tests |
| Representative cross-team denial | PASS | HTTP 404 |
| Manager team restriction | PASS | Automated API and security tests |
| Admin access within own organization | PASS | Automated API tests |
| Admin cross-organization denial | PASS | Automated API tests |
| Duplicate textual lead IDs across organizations | PASS | Separate UUIDs and isolated reads |
| Cross-organization export isolation | PASS | Each representative exported only its organization's scoped lead |
| Cross-team export isolation | PASS | Other team's lead not disclosed |
| Cross-organization obligation read | PASS | HTTP 404 |
| Cross-team obligation read and creation | PASS | HTTP 404 |

## 5. Idempotency validation

| Check | Result | Evidence |
|---|---|---|
| Lead replay with same key and same payload | PASS | Same lead and job UUID returned |
| Lead replay with same key and changed payload | PASS | HTTP 409 Conflict |
| Obligation replay with same key and same payload | PASS | Same obligation UUID returned |
| Obligation replay with changed payload | PASS | Automated service test returned conflict |
| Duplicate obligation logical sequence | PASS | Automated service test returned conflict |

## 6. Automated test results

| Test suite | Result |
|---|---|
| Complete backend test suite | PASS — 44 tests |
| Worker persistence and separate-process tests | PASS |
| API authentication and scope tests | PASS |
| Obligation persistence and idempotency tests | PASS |
| P00 workflow regression tests | PASS |
| Frontend ESLint | PASS |
| Frontend TypeScript and production build | PASS |
| Docker Compose configuration validation | PASS |
| Source patch whitespace review | PASS — no source-code whitespace errors; generated snapshot trailing spaces noted |

## 7. Docker validation

The following services were verified healthy:

- PostgreSQL database
- FastAPI backend
- Nginx frontend

The application health endpoint returned HTTP 200 through the frontend proxy.

## 8. Evidence classification and limitations

All P01 runtime validation described in this document was performed locally using Docker Compose and synthetic test records.

This evidence does not claim production deployment, live customer-data validation, commissioned business calendars, or approval of the synthetic obligation policy values.

The evidence package contains three screenshots and a refreshed Repomix source snapshot. The Repomix security scan passed, and a separate check confirmed that local database credential values were not included.

## 9. Final evidence checklist

- [x] Application and workflow result screenshot
- [x] Database persistence and migration evidence screenshot
- [x] Authorization and cross-scope validation screenshot
- [x] Fresh sanitized `repomix-output.xml`
- [x] Repomix security scan passed
- [x] Local credential exclusion verified
- [x] Repomix SHA-256 recorded separately
- [x] Final Git status and change review
- [x] Final P01 evidence review