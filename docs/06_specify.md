# Phase 6 · Specify (Steps 31–35)

**Gate G6: Specification signed off** — *Status: Ready for independent review.*

---

## Step 31 · Feature Analysis & Prioritised User Stories (MoSCoW)

| Story ID | REQ | MoSCoW | User Story | Acceptance Criteria (Given / When / Then) |
| :--- | :---: | :---: | :--- | :--- |
| US-01 | REQ-01 | Must | As an Admin, I can view registered employer organisations so jobs are scoped accurately. | **Given** seeded organisations, **When** I call `GET /organisations`, **Then** 5 orgs return with `#1 = Chadha Traders Pvt. Ltd.`. |
| US-02 | REQ-02 | Must | As a Recruiter, I can filter jobs by my organisation ID (`BR-03`). | **Given** `org_id=1`, **When** I call `GET /jobs?org_id=1`, **Then** only organisation `#1`'s 2 jobs are returned. |
| US-03 | REQ-03 | Must | As a Consultant, I can view only consultant-open jobs (`BR-04`). | **Given** 10 jobs where 4 have `is_open_to_consultants=TRUE`, **When** I call `GET /jobs?open_to_consultants=true`, **Then** exactly 4 rows return. |
| US-04 | REQ-04 | Must | As a Recruiter, I can browse candidate profiles with valid contact summaries. | **Given** 20 seeded candidates, **When** `viewer_org_id` is omitted, **Then** all 20 unique-email profiles return. |
| US-05 | REQ-05 | Must | As a Recruiter, I can move applications only through legal hiring stages (`BR-12`). | **Given** an `APPLIED` application, **When** updated to `SHORTLISTED`, **Then** it succeeds; **When** updated directly to `JOINED`, **Then** PostgreSQL rejects it. |
| US-06 | REQ-06 | Must | As a Candidate, I can block/unblock an employer from seeing my profile (`BR-05`). | **Given** candidate blocks org `#1`, **When** `GET /candidates?viewer_org_id=1` runs, **Then** candidate is excluded; **When** unblocked via `DELETE /blocks`, **Then** candidate reappears. |
| US-07 | REQ-07 | Should | As a Vendor Manager, I can track consultant agency commission rates per job. | **Given** a consultant engagement, **When** commission is outside `0..100`, **Then** DB `CHECK` rejects it. |
| US-08 | REQ-08 | Should | As a Hiring Manager, I can record interview rounds and at most one offer per application. | **Given** an existing `offer_record`, **When** a duplicate offer insert occurs, **Then** `UNIQUE` rejects it. |
| US-09 | REQ-09 | Must | As a Finance Officer, I can append wallet credits/debits while preventing edits or deletes (`BR-11`). | **Given** `wallet_ledger` row `id=1`, **When** `UPDATE` or `DELETE` is attempted, **Then** trigger raises `'wallet_ledger is append-only; updates and deletes are not allowed'`. |
| US-10 | REQ-10 | Should | As an Auditor, I can review notification and compliance audit logs. | **Given** seeded events, **When** querying `audit_event`, **Then** module-coded records exist for core operations. |
| US-11 | REQ-11 | Must | As an Executive, I can view reconciled application counts by status from `dw_fact_application` (`MOD-11`). | **Given** refreshed DW mart, **When** calling `GET /analytics/applications-by-status`, **Then** sum matches OLTP `COUNT(application)`. |
| US-12 | REQ-12 | Must | As a User, I can interact with live API metrics on the Streamlit dashboard with offline resilience. | **Given** API online, **Then** KPIs, chart, job filters, and block view render; **Given** API offline, **Then** clean remediation message displays. |
| US-13 | REQ-13 | Should | As a Data Engineer, I can ingest JSONL feeds while quarantining invalid rows with reason codes. | **Given** mixed valid/invalid batch, **When** `ingest_pipeline.py` runs, **Then** `source == loaded + quarantined` and every quarantined row states a reason. |

---

## Step 32 · Product Requirements Document (PRD)

### Vision
Talentra provides Northbridge Workforce Systems with a single auditable platform uniting demand scoping, selective consultant collaboration, candidate-controlled privacy, immutable financial tracking, and reconciled executive analytics.

### Target Personas
Corporate Recruiter, External Consultant, Job Candidate, Executive / C-Suite, Finance Officer, Compliance Auditor, Support Engineer, System ETL.

### In-Scope Release v1.0
- MOD-01 through MOD-11 PostgreSQL schemas (`phase1/2/3_schema.sql` + `migrations/V001`, `V002`).
- Reproducible seeding (`seed_talentra.py`) and skewed/edge-case data generator (`scripts/generate_data_profile.py`).
- Quarantine-first ingestion pipeline (`scripts/ingest_pipeline.py`) and DW reconciliation (`scripts/reconcile_dw.py`).
- FastAPI REST backend (`:8001`) and Streamlit operational/executive dashboard (`:8501`).
- Automated test suites (`tests/`) and CI workflow (`.github/workflows/ci.yml`).

### Explicitly Not Doing (v1.0)
- Live payment gateway charging (wallet entries are recorded internally).
- External email/SMS provider delivery (logged in `notification_log`).
- Full SSO / RBAC JWT identity provider (tracked for v2.0 before external internet exposure).
- Automated LLM résumé matching.

### Success Metrics
See KPI-01 through KPI-08 in [05_insight.md](05_insight.md) and numeric NFR-01 through NFR-10 in [01_discover.md](01_discover.md).

---

## Step 33 · Requirements vs. Database Gap Analysis

| Story | Mapped Table(s) / Column(s) | Gap Status | Resolution |
| :--- | :--- | :---: | :--- |
| US-01 | `employer_organisation(id, company_name, industry, created_at)` | None | Complete |
| US-02 | `job_requirement.employer_organisation_id` | None | Indexed (`idx_job_requirement_org`) |
| US-03 | `job_requirement.is_open_to_consultants` | None | Indexed (`idx_job_requirement_consultants`) |
| US-04 | `candidate_profile(id, full_name, email, summary, created_at)` | Note | Erasure tombstone workflow documented (Step 12); automated API endpoint deferred to v2. |
| US-05 | `application.status_code` + `trg_application_state_transition` | **Closed** | Added in `V002` migration (BR-12). |
| US-06 | `user_block(blocker_candidate_id, blocked_organisation_id)` | None | Unique pair + FK + `NOT EXISTS` query. |
| US-07 | `consultant_engagement(job_id, consultant_agency, commission_pct)` | None | Complete |
| US-08 | `interview_schedule`, `offer_record` | None | Complete |
| US-09 | `wallet_ledger` + `trg_wallet_ledger_immutable` | None | Complete |
| US-10 | `notification_log`, `audit_event` | Note | Automated API write-hooks into `audit_event` on `/blocks` mutations deferred to v2. |
| US-11 | `dw_dim_organisation`, `dw_dim_status`, `dw_fact_application` | None | Reconciled by `scripts/reconcile_dw.py`. |
| US-12 | Served via FastAPI + Streamlit (no extra table needed) | None | Complete |
| US-13 | `ingestion_run`, `ingestion_quarantine` | **Closed** | Added in `V002` migration. |

*Unused tables check:* Every table in `phase1/2/3_schema.sql` and `V002` maps to at least one requirement (`REQ-01`..`REQ-13`).

---

## Step 34 · Traceability Matrix (Pointer)

Auto-generated directly from [artifact_registry.json](artifact_registry.json) — never hand-edited:
- Output: **[traceability_matrix.md](traceability_matrix.md)**
- Generator & orphan check: `python scripts/build_traceability.py --check`

---

## Step 35 · UAT Scenarios Suite (Business Language)

| UAT ID | Persona | Scenario | Expected Business Outcome |
| :--- | :--- | :--- | :--- |
| UAT-01 | Recruiter (Chadha Traders) | Select `#1 — Chadha Traders Pvt. Ltd.` in Dashboard Organisation dropdown. | Exactly **2** jobs display (*Regional Sales Manager*, *Inventory Operations Analyst*). |
| UAT-02 | External Consultant | Enable `"Consultant-Open Jobs Only (BR-04)"` checkbox with `All Organisations`. | Exactly **4** consultant-open jobs display; internal-only roles remain hidden. |
| UAT-03 | Recruiter (Org `#1`) | Set `Viewer Organisation ID = 1` in Candidates section. | **17** of 20 candidates display; banner states **3 hidden by `user_block` (BR-05)**. |
| UAT-04 | Candidate (Live Privacy) | Add block for Candidate `#1` → Org `#1` via expander, refresh, then remove it. | Visible count drops from **17 → 16**, then restores cleanly to **17** upon unblock. |
| UAT-05 | Finance / Auditor | Attempt `UPDATE wallet_ledger SET amount = 999 WHERE id = 1;` in `psql`. | Command **fails** with `wallet_ledger is append-only; updates and deletes are not allowed`. |
| UAT-06 | Ops / User | Stop FastAPI backend and reload Streamlit dashboard. | Friendly error banner appears instructing user to start `uvicorn talentra_api:app --reload --port 8001` (no raw stack trace). |
| UAT-07 | Executive | Compare `Total Applications (MOD-11)` KPI and bar chart total against OLTP table count. | Both equal **30** across all 6 stages (`APPLIED` through `REJECTED`). |
| UAT-08 | Data Engineer | Run `ingest_pipeline.py` with golden mixed valid/invalid batch. | Valid rows load; bad rows land in `ingestion_quarantine` with reason codes; counts reconcile 100%. |
