# Phase 1 · Discover (Steps 01–05)

**Gate G1: Problem understood** — *Status: Ready for independent review.*

---

## Step 01 · Requirement Analysis Docket

### Goals
Deliver **Talentra**, Northbridge Workforce Systems' Job Search & Demand Management Platform, enabling employer organisations to publish scoped job demands, collaborate selectively with external consultants, protect candidate privacy via employer blocks, maintain an immutable credit/debit ledger, and track hiring-funnel KPIs from a star-schema analytics mart.

### Requirements Docket

| ID | Statement | Source | Priority | Actors | Ambiguity / Open Question Resolved |
| :--- | :--- | :--- | :---: | :--- | :--- |
| REQ-01 | Register and manage employer organisations with unique company names and industry classification. | Platform Brief (MOD-01) | Must | Admin, Recruiter | Uniqueness enforced on `company_name`. |
| REQ-02 | Maintain job requirements scoped to an owning employer organisation (`BR-03`). | Platform Brief (MOD-02, BR-03) | Must | Recruiter, Admin | Recruiter queries filter strictly by `employer_organisation_id`. |
| REQ-03 | Flag job requirements eligible for external recruitment consultants (`BR-04`). | Platform Brief (MOD-02, BR-04) | Must | Recruiter, Consultant | Boolean `is_open_to_consultants`, default `FALSE` (fail-closed). |
| REQ-04 | Store candidate profiles with unique email and searchable career summary. | Platform Brief (MOD-03) | Must | Candidate, Recruiter | PII classified in Step 12; `email` normalized lowercase. |
| REQ-05 | Track candidate job applications through a controlled 6-stage lifecycle without duplicate applications per job. | Platform Brief (MOD-04) | Must | Candidate, Recruiter | Legal transitions codified in Step 08 (`BR-12`). |
| REQ-06 | Allow candidates to block specific employer organisations from viewing their profiles (`BR-05`). | Platform Brief (MOD-05, BR-05) | Must | Candidate, Recruiter, API | `NOT EXISTS` filter on `user_block`; live `POST`/`DELETE /blocks`. |
| REQ-07 | Record external consultant agency engagements and commission rates for consultant-open jobs. | Platform Brief (MOD-06) | Should | Consultant, Admin | Commission bounded `0..100%`. |
| REQ-08 | Support interview scheduling and formal compensation offers tied to applications. | Platform Brief (MOD-07) | Should | Recruiter, Hiring Manager | One active offer record per application (`UNIQUE application_id`). |
| REQ-09 | Maintain an append-only financial wallet ledger per organisation prohibiting `UPDATE` and `DELETE` (`BR-11`). | Platform Brief (MOD-08, BR-11) | Must | Finance, Auditor, Admin | Corrections posted as `REFUND` or `ADJUSTMENT` rows. |
| REQ-10 | Capture outbound notification logs and compliance audit events across modules. | Platform Brief (MOD-09, MOD-10) | Should | System Job, Auditor | Append-friendly audit trail with `module_code`. |
| REQ-11 | Provide a star-schema analytics mart (`dw_fact_application`) aggregating applications by status and organisation (`MOD-11`). | Platform Brief (MOD-11) | Must | Executive, Analyst | Refreshed idempotently via `refresh_dw_fact_application()`. |
| REQ-12 | Expose operational & analytics REST endpoints (FastAPI :8001) and interactive executive dashboard (Streamlit :8501). | Platform Brief | Must | Recruiter, Executive, Analyst | Clean connection error handling when backend is offline. |
| REQ-13 | Provide repeatable ingestion with quarantine and row reconciliation so malformed external feeds never silently corrupt data. | DDD Lifecycle Step 25 | Should | Data Engineer, System Job | `source = loaded + quarantined`. |

### Explicit Out-of-Scope (v1)
- Automated payment gateway settlement & GST invoicing.
- Real-time video conferencing / calendar OAuth sync.
- Candidate passwordless SSO / production OAuth2 identity provider (tracked as Phase 2 security backlog; API notes unauthenticated local scope explicitly).
- AI résumé parsing / LLM ranking.

---

## Step 02 · Stakeholders, Personas and Roles

| Actor / Persona | Type | Goals | Key Permissions | Frequency |
| :--- | :--- | :--- | :--- | :--- |
| **Corporate Recruiter** (e.g., Chadha Traders) | Human | Manage own org's jobs, review visible candidates, advance applications. | Read/Write own org `job_requirement`, Read `candidate_profile` (filtered by `BR-05`), Update `application.status_code`. | Daily |
| **External Consultant / Agency** | Human | Source candidates strictly for consultant-open requisitions. | Read `job_requirement` where `is_open_to_consultants = TRUE` (`BR-04`), Read `consultant_engagement`. | Daily |
| **Job Candidate** | Human | Maintain profile, apply once per job, block employers from viewing profile. | Manage own `candidate_profile`, Create `application`, Create/Delete own `user_block` (`BR-05`). | Weekly |
| **Executive / C-Suite (Northbridge)** | Human | Monitor hiring funnel velocity, demand supply, and SLA health. | Read-only `dw_fact_application`, KPI dashboard (`MOD-11`). | Weekly |
| **Finance / Accounts Officer** | Human | Record wallet credits, debits, refunds; verify balances. | Insert-only `wallet_ledger` (`BR-11`); zero update/delete rights. | Weekly |
| **Compliance Auditor** *(edge actor)* | Human | Verify immutability, privacy blocks, and audit trails under DPDP Act 2023. | Read-only `audit_event`, `wallet_ledger`, `user_block`, `notification_log`. | Quarterly / On-demand |
| **Support Engineer** *(edge actor)* | Human | Triage failed feeds, inspect quarantined records, verify system health. | Read `ingestion_run`, `ingestion_quarantine`, API `/`. | As needed |
| **ETL / DW Scheduler** *(system actor)* | System | Run ingestion pipeline, refresh `dw_fact_application`, run DQ checks. | Execute `refresh_dw_fact_application()`, Write `dw_*`, Read source tables. | Hourly / Daily |

### Role–Permission Matrix

| Resource | Recruiter | Consultant | Candidate | Executive | Finance | Auditor | System ETL |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `employer_organisation` | R (own) | R (linked) | R (public) | R | R | R | R |
| `job_requirement` | CRUD (own) | R (`BR-04`) | R (open) | R | — | R | R |
| `candidate_profile` | R (`BR-05`) | R (`BR-05`) | CRU (own) | — | — | R (masked) | R |
| `application` | RU (own jobs) | C/R (open) | CR (own) | — | — | R | R |
| `user_block` | — | — | CRD (own) | — | — | R | R |
| `wallet_ledger` | — | — | — | R (agg) | CR (insert-only) | R | R |
| `dw_fact_application` | R (own) | — | — | R | — | R | CRUD (ETL) |
| `audit_event` | — | — | — | — | — | R | C |

---

## Step 03 · Feature Discovery & Competitor Benchmark

Benchmarked against three representative hiring/demand platforms (**Greenhouse**, **Naukri RMS**, **Workday Recruiting**):

| Feature | REQ Trace | Classification | Greenhouse | Naukri RMS | Workday Recruiting | Differentiation Note |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| Org-scoped job demand management (`BR-03`) | REQ-01, REQ-02 | Must-Have | Yes | Yes | Yes | Strict query & DB FK isolation per tenant org. |
| Consultant-open toggle (`BR-04`) | REQ-03, REQ-07 | Must-Have | Partial (agency portal) | Partial | Yes | First-class boolean flag with fail-closed default `FALSE`. |
| Candidate-initiated employer blocklist (`BR-05`) | REQ-06 | **Differentiator** | No | Limited (current employer only) | No | Live API-enforced multi-org `NOT EXISTS` blocklist. |
| Enforced 6-stage lifecycle state machine (`BR-12`) | REQ-05 | Must-Have | Yes (configurable) | Basic | Yes | DB-trigger enforced — illegal transitions blocked even in SQL. |
| Append-only wallet credit ledger (`BR-11`) | REQ-09 | **Differentiator** | No | Add-on credits (opaque) | Separate ERP module | Cryptically simple DB-trigger immutable ledger with explicit reversal types. |
| Star-schema analytics mart (`MOD-11`) | REQ-11 | Must-Have | Add-on BI | Basic reports | Yes | Built-in reconciled `dw_fact_application` refreshed via stored function. |
| Quarantine-first ingestion pipeline | REQ-13 | Should-Have | Partial | No | Yes | Explicit `ingestion_quarantine` table with reason codes & reconciliation. |

---

## Step 04 · NFR Discovery

| ID | Category | Metric | Numeric Target | Regulation / Basis | Test Method |
| :--- | :--- | :--- | :--- | :--- | :--- |
| NFR-01 | Performance | `GET /jobs` and `GET /candidates` p95 latency (baseline load) | ≤ 250 ms | Local API UX SLA | `tests/test_nfr.py` timing benchmark |
| NFR-02 | Performance | `dw_fact_application` aggregation query (`GET /analytics/applications-by-status`) | ≤ 150 ms | Executive dashboard load | `tests/test_nfr.py` timing benchmark |
| NFR-03 | Scale | Launch / 1-yr / 3-yr capacity design | 100 / 1,000 / 5,000 orgs; 50k / 500k / 2M apps | Step 13 volumetrics | Scale profile generator + EXPLAIN plan check |
| NFR-04 | Availability | Core API uptime target (production goal) | ≥ 99.5% monthly | Northbridge SLA | Health endpoint monitoring (`GET /`) |
| NFR-05 | Security | Parameterized SQL & zero hardcoded secrets | 0 SQLi findings; 0 secret hits | OWASP Top 10 (A03, A07) | `tests/test_api_functional_security.py` + `ruff`/secret scan |
| NFR-06 | Privacy | Candidate PII classification & block enforcement | 100% personal columns classified; 0 leaked blocked candidates | **DPDP Act 2023 (India)** | `tests/test_business_rules.py` (`BR-05`) + Step 12 register |
| NFR-07 | Data Integrity | Ledger immutability & zero orphan FKs | 100% UPDATE/DELETE blocked on `wallet_ledger`; 0 orphan rows | Financial auditability (`BR-11`) | `tests/test_business_rules.py` + `tests/test_data_quality.py` |
| NFR-08 | Reliability | Ingestion zero-silent-loss guarantee | `source_count == loaded_count + quarantined_count` (100%) | Data engineering SLA | `scripts/ingest_pipeline.py` reconciliation assertion |
| NFR-09 | Concurrency | Parallel read API requests without errors | 10 concurrent requests, 0% 5xx errors | Multi-recruiter usage | `tests/test_nfr.py` ThreadPoolExecutor check |
| NFR-10 | Accessibility | Dashboard semantic labeling & readable error messages | Clear labels + actionable remediation banner on API offline | WCAG 2.1 AA baseline | Manual UI checklist + UAT-06 |

---

## Step 05 · Business Workflow Analysis

### Core Workflows

```mermaid
flowchart TD
    subgraph WF1["WF-01: Job Demand Publication (REQ-02, REQ-03)"]
        A1["Recruiter creates job_requirement"] --> A2{"Validate open_positions > 0 & max >= min salary"}
        A2 -->|Invalid| A3["Reject (CHECK constraint / 422)"]
        A2 -->|Valid| A4{"Open to consultants?"}
        A4 -->|TRUE| A5["Visible to consultants + eligible for consultant_engagement"]
        A4 -->|FALSE| A6["Internal org scope only (BR-03)"]
    end

    subgraph WF2["WF-02: Candidate Privacy & Discovery (REQ-04, REQ-06)"]
        B1["Candidate manages user_block"] --> B2["Recruiter queries GET /candidates?viewer_org_id=X"]
        B2 --> B3["NOT EXISTS check on user_block (BR-05)"]
        B3 --> B4["Return only non-blocking candidates"]
    end

    subgraph WF3["WF-03: Application Lifecycle (REQ-05, REQ-08)"]
        C1["APPLIED"] --> C2["SHORTLISTED"] --> C3["INTERVIEWED"] --> C4["OFFERED"] --> C5["JOINED"]
        C1 --> CX["REJECTED"]
        C2 --> CX
        C3 --> CX
        C4 --> CX
    end

    subgraph WF4["WF-04: Wallet Ledger & Analytics (REQ-09, REQ-11)"]
        D1["Finance inserts CREDIT/DEBIT/REFUND"] --> D2["wallet_ledger append-only"]
        D2 -->|UPDATE/DELETE attempt| D3["Trigger raises exception (BR-11)"]
        C5 --> D4["refresh_dw_fact_application()"] --> D5["dw_fact_application + Dashboard KPIs"]
    end
```

### Exception Catalogue

| Exception ID | Workflow | Trigger / Failure Mode | System Behaviour | Owner |
| :--- | :--- | :--- | :--- | :--- |
| EXC-01 | WF-01 | `max_salary < min_salary` or `open_positions <= 0` | PostgreSQL `CHECK` rejects insert/update; ingestion quarantines with reason code. | Backend / Data Eng |
| EXC-02 | WF-02 | Duplicate `(blocker_candidate_id, blocked_organisation_id)` | `UNIQUE` constraint triggers HTTP `409 Conflict`. | Backend |
| EXC-03 | WF-02 | Unblock non-existent block pair | `DELETE /blocks` returns HTTP `404 Not Found`. | Backend |
| EXC-04 | WF-02 | Block references non-existent candidate or org ID | FK violation returns HTTP `404 Not Found`. | Backend |
| EXC-05 | WF-03 | Duplicate application `(job_id, candidate_id)` | `UNIQUE` constraint rejects duplicate row. | Data Eng |
| EXC-06 | WF-03 | Illegal status skip (e.g., `APPLIED` → `JOINED`) or post-terminal change (`REJECTED` → `OFFERED`) | `enforce_application_state_transition()` raises exception (`BR-12`). | Data Eng |
| EXC-07 | WF-04 | Attempted `UPDATE` or `DELETE` on `wallet_ledger` | `prevent_ledger_modification()` raises exception (`BR-11`); reversal requires `REFUND`/`ADJUSTMENT`. | Finance / DBA |
| EXC-08 | WF-04 | Refund / cancellation of job listing charge | Append new positive `REFUND` ledger entry referencing original debit in `description`. | Finance |
| EXC-09 | Ingestion | Malformed CSV/JSON record, bad email, invalid status, unknown FK | Row routed to `ingestion_quarantine` with `reason_code`; batch continues and reconciles. | Data Eng |
| EXC-10 | UI / API | FastAPI backend unreachable or DB down | Streamlit shows actionable connection banner; FastAPI returns HTTP `503`. | Ops |
