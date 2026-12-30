# Phase 3 · Prove (Steps 13–21)

**Gate G3: Model proven** — *Status: Ready for independent review.*

---

## Step 13 · Data Volumetrics and Distribution Profile

| Table | Seed (Dev) | Launch | Year 1 | Year 3 | Key Distribution & Skew Assumptions |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `employer_organisation` | 5 | 100 | 1,000 | 5,000 | Top 10% enterprises generate ~45% of open requisitions (Pareto skew). |
| `job_requirement` | 10 | 500 | 8,000 | 40,000 | ~35–40% consultant-open (`BR-04`); hiring surges in Q1 & Q3 (1.6× peak). |
| `candidate_profile` | 20 | 10,000 | 120,000 | 500,000 | 0% null `email`; regional cluster skew (metros ~60%). |
| `application` | 30 | 50,000 | 500,000 | 2,000,000 | Funnel skew (NOT uniform): ~45% `APPLIED`, 22% `SHORTLISTED`, 12% `INTERVIEWED`, 6% `OFFERED`, 4% `JOINED`, 11% `REJECTED`. |
| `user_block` | 4 | 500 | 6,000 | 25,000 | Power-law: small subset of candidates block 2–5 large employers. |
| `wallet_ledger` | 8 | 2,000 | 40,000 | 200,000 | Monthly billing bursts on days 1–5; ~70% `DEBIT`, 25% `CREDIT`, 5% `REFUND`/`ADJUSTMENT`. |
| `dw_fact_application` | ≤ 30 | ≤ 600 | ≤ 6,000 | ≤ 30,000 | Bounded strictly by `organisations × 6 status_codes`. |

---

## Step 14 · Sample Data Generation (Discovery)

- **Baseline deterministic seed (`seed_talentra.py`):** Uses `Faker("en_IN")` with `Faker.seed(42)` for exact reproducibility (`5` orgs with `Chadha Traders Pvt. Ltd.` = `#1`, `10` jobs with `4` consultant-open and `2` for org `#1`, `20` candidates, `30` applications across all 6 statuses, `4` blocks, `8` ledger entries).
- **Skewed & edge-case generator (`scripts/generate_data_profile.py`):** Produces realistic Pareto-skewed batch files (JSONL/CSV) **plus deliberate invalid records** (bad emails, `max_salary < min_salary`, `open_positions = 0`, invalid `status_code`, unknown org FK, duplicate applications) to exercise the quarantine pipeline (Step 25) and negative tests.

---

## Step 15 & Step 20 · Test Suites v1 & v2 (Pointer)

- Manual SQL verification: [test_queries.sql](../test_queries.sql) (`BR-03`, `BR-04`, `BR-05`, `MOD-11`, `BR-11` negative `UPDATE`).
- Automated positive, negative, boundary, and state-transition suites: [tests/test_business_rules.py](../tests/test_business_rules.py) and [tests/test_data_quality.py](../tests/test_data_quality.py).

---

## Step 16 · Schema Coverage Matrix (Workflow Step × Table)

| Workflow Step | Primary Table(s) | Read / Write | Audit / DW Impact | Covered? |
| :--- | :--- | :---: | :--- | :---: |
| Register employer org | `employer_organisation` | W | `audit_event`, `dw_dim_organisation` | Yes |
| Publish job (`BR-03`, `BR-04`) | `job_requirement` | W | `audit_event` | Yes |
| Query recruiter-scoped jobs (`BR-03`) | `job_requirement`, `employer_organisation` | R | Indexed on `employer_organisation_id` | Yes |
| Query consultant-open jobs (`BR-04`) | `job_requirement`, `consultant_engagement` | R | Indexed on `is_open_to_consultants` | Yes |
| Block employer (`BR-05`) | `user_block` | W/D | `audit_event` | Yes |
| Search candidates excluding blockers (`BR-05`) | `candidate_profile`, `user_block` | R | `NOT EXISTS` anti-join | Yes |
| Submit / transition application (`BR-12`) | `application` | W/U | Trigger `enforce_application_state_transition()` | Yes |
| Record interview & offer | `interview_schedule`, `offer_record` | W/U | `notification_log` | Yes |
| Post wallet credit/debit/refund (`BR-11`) | `wallet_ledger` | W (insert-only) | Trigger `prevent_ledger_modification()` | Yes |
| Refresh hiring-funnel mart (`MOD-11`) | `dw_fact_application`, `dw_dim_*` | W/R | `refresh_dw_fact_application()` | Yes |
| Quarantine invalid inbound row (Step 25) | `ingestion_run`, `ingestion_quarantine` | W | Reconciliation report | Yes (`V002`) |

**Workflow coverage:** **100%** (11/11 steps mapped).

---

## Step 17 · Design-Based Refinement Log

| Ref ID | Gap Found | Change Made | Affected Artifact |
| :--- | :--- | :--- | :--- |
| REF-01 | `application.status_code` validated allowed values (`CHECK`) but allowed illegal stage skips (e.g., `APPLIED` → `JOINED`). | Added `enforce_application_state_transition()` `BEFORE UPDATE` trigger (`BR-12`). | `migrations/V002__state_machine_and_quarantine.sql` |
| REF-02 | No persistent table to quarantine rejected inbound records or store reconciliation metrics (Step 25). | Added `ingestion_run` and `ingestion_quarantine` tables. | `migrations/V002__state_machine_and_quarantine.sql` |
| REF-03 | Unused variable `where_sql` noticed during code review of `talentra_api.py` `applications_by_status`. | Removed unused variable while keeping `org_id` filter inside `LEFT JOIN` so zero-count stages stay visible. | `talentra_api.py` |

---

## Step 18 · Business Rules & Data Constraints v2 (Decision Table)

| Rule ID | Name | Enforcement Point | Linked Test ID(s) | Decision Logic |
| :--- | :--- | :--- | :--- | :--- |
| **BR-03** | Recruiter Org Scoping | SQL `WHERE employer_organisation_id = %s`, API `/jobs?org_id=` | `TC-BR03-01`, `TC-BR03-02` | If `org_id` given → return only jobs owned by `org_id`; else return all. |
| **BR-04** | Consultant Visibility | SQL `WHERE is_open_to_consultants = TRUE`, API `/jobs?open_to_consultants=` | `TC-BR04-01`, `TC-BR04-02` | Default `FALSE`; consultants receive only `TRUE` rows. |
| **BR-05** | Candidate Employer Block | SQL `NOT EXISTS` on `user_block`, API `/candidates?viewer_org_id=`, `/blocks` | `TC-BR05-01`..`04` | If `(candidate, viewer_org)` exists in `user_block` → exclude candidate. |
| **BR-11** | Immutable Wallet Ledger | Trigger `trg_wallet_ledger_immutable` (`BEFORE UPDATE OR DELETE`) | `TC-BR11-01`, `TC-BR11-02` | `INSERT` allowed; `UPDATE` or `DELETE` raises exception. |
| **BR-12** | Application State Machine | Trigger `trg_application_state_transition` (`BEFORE UPDATE OF status_code`) | `TC-BR12-01`, `TC-BR12-02` | Legal edge in transition table → allow; skip or post-terminal → raise exception. |
| **MOD-11** | Analytics Mart Integrity | `refresh_dw_fact_application()` + reconciliation script | `TC-DW-01`, `TC-DW-02` | `SUM(dw_fact_application.application_count) == COUNT(application)`. |

---

## Step 19 · Data Dictionary v2

Auto-generated directly from PostgreSQL `information_schema` and `pg_description`: [data_dictionary_v2.md](data_dictionary_v2.md).
Drift check command (also run in CI):
```bash
python scripts/generate_data_dictionary.py --check
```

---

## Step 21 · Baseline ER Diagram v1 & Physical Model

```mermaid
erDiagram
    employer_organisation ||--o{ job_requirement : owns
    employer_organisation ||--o{ user_block : blocked_by
    employer_organisation ||--o{ wallet_ledger : records
    job_requirement ||--o{ application : receives
    job_requirement ||--o{ consultant_engagement : engages
    candidate_profile ||--o{ application : submits
    candidate_profile ||--o{ user_block : places
    application ||--o{ interview_schedule : schedules
    application ||--o| offer_record : produces
    dw_dim_organisation ||--o{ dw_fact_application : groups
    dw_dim_status ||--o{ dw_fact_application : categorizes
```

- Versioned baseline: [migrations/V001__baseline_schema.sql](../migrations/V001__baseline_schema.sql)
- Evolution migration: [migrations/V002__state_machine_and_quarantine.sql](../migrations/V002__state_machine_and_quarantine.sql)
- Rollback script: [migrations/rollback_V002.sql](../migrations/rollback_V002.sql)
- **Partitioning note:** Not required at launch/Year 1 volume (≤ 500k rows); plan range partitioning on `application.applied_at` and `wallet_ledger.created_at` (by quarter) past 5M rows.
