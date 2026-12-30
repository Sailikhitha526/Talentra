# Talentra — Job Search & Demand Management Platform

**Northbridge Workforce Systems**

An end-to-end PostgreSQL, FastAPI, and Streamlit platform covering modules **MOD-01** through **MOD-11** with enforced database constraints, an append-only financial ledger trigger, privacy block filtering, and a star-schema analytics mart.

## Architecture

```mermaid
flowchart LR
    UI["Streamlit Dashboard\n(talentra_app.py :8501)"] --> API["FastAPI Backend\n(talentra_api.py :8001)"]
    API --> DB[("PostgreSQL: talentra\nphase1 / phase2 / phase3 schemas")]
    SEED["seed_talentra.py\n(Faker + psycopg2)"] --> DB
    TEST["test_queries.sql\n(BR-03..BR-11 & MOD-11)"] --> DB
```

| File | Purpose |
| :--- | :--- |
| [phase1_schema.sql](phase1_schema.sql) | MOD-01–04: `employer_organisation`, `job_requirement`, `candidate_profile`, `application` |
| [phase2_schema.sql](phase2_schema.sql) | MOD-05–08: `user_block`, `consultant_engagement`, `interview_schedule`, `offer_record`, `wallet_ledger` + `prevent_ledger_modification()` trigger |
| [phase3_schema.sql](phase3_schema.sql) | MOD-09–11: `notification_log`, `audit_event`, `dw_dim_organisation`, `dw_dim_status`, `dw_fact_application`, `refresh_dw_fact_application()` |
| [seed_talentra.py](seed_talentra.py) | Deterministic seed: 5 orgs (`Chadha Traders Pvt. Ltd.` = #1), 10 jobs (4 consultant-open, 2 for org #1), 20 candidates, 30 applications across all 6 statuses, sample blocks, ledger entries, and DW refresh |
| [test_queries.sql](test_queries.sql) | SQL verification queries for BR-03, BR-04, BR-05, MOD-11, and BR-11 failure test |
| [talentra_api.py](talentra_api.py) | FastAPI service on port `8001` with `RealDictCursor` PostgreSQL queries |
| [talentra_app.py](talentra_app.py) | Streamlit dashboard on port `8501` consuming the live API |
| [setup_and_run.sh](setup_and_run.sh) | Creates `.venv`, installs dependencies, resets `talentra`, applies schemas, and seeds data |
| [requirements.txt](requirements.txt) | Python dependencies |

## Verified Business Rules

| Rule / Module | Enforcement | Verification |
| :--- | :--- | :--- |
| **BR-03** | Recruiter job scoping by `employer_organisation_id` | `GET /jobs?org_id=1`, `test_queries.sql`, Dashboard org dropdown |
| **BR-04** | Consultant visibility via `is_open_to_consultants = TRUE` | `GET /jobs?open_to_consultants=true`, `test_queries.sql`, Dashboard checkbox |
| **BR-05** | `NOT EXISTS` filter on `user_block` hiding candidates who blocked `viewer_org_id` | `GET /candidates?viewer_org_id=1`, `POST /blocks`, `DELETE /blocks`, Dashboard controls |
| **BR-11** | `BEFORE UPDATE OR DELETE` trigger `prevent_ledger_modification()` on `wallet_ledger` raises `'wallet_ledger is append-only; updates and deletes are not allowed'` | `UPDATE wallet_ledger SET amount = 999 WHERE id = 1;` in `test_queries.sql` |
| **MOD-11** | Star schema analytics mart (`dw_fact_application`) aggregating counts by `status_code` and `employer_organisation_id` | `GET /analytics/applications-by-status`, Dashboard KPIs/chart/table |

## Setup & Run

> Database connections use standard `libpq` environment defaults (`PGDATABASE=talentra`, optional `PGUSER`, `PGHOST`, `PGPORT`) with no hardcoded passwords.

1. **Bootstrap database, schemas, and seed data:**

   ```bash
   chmod +x setup_and_run.sh
   ./setup_and_run.sh
   ```

2. **Start the FastAPI backend (Terminal 1):**

   ```bash
   source .venv/bin/activate
   uvicorn talentra_api:app --reload --port 8001
   ```

   Health check: `GET http://127.0.0.1:8001/` → `{"project": "Talentra", "status": "running"}`

   Key endpoints:
   - `GET /jobs?org_id=1&open_to_consultants=true`
   - `GET /candidates?viewer_org_id=1`
   - `GET /analytics/applications-by-status`
   - `GET /organisations`
   - `GET /blocks`, `POST /blocks`, `DELETE /blocks`

3. **Start the Streamlit dashboard (Terminal 2):**

   ```bash
   source .venv/bin/activate
   streamlit run talentra_app.py --server.port 8501
   ```

4. **Run verification queries (optional):**

   ```bash
   psql -d talentra -f test_queries.sql
   ```

   The final BR-11 `UPDATE wallet_ledger` statement is intentionally expected to fail with:
   `ERROR:  wallet_ledger is append-only; updates and deletes are not allowed`
