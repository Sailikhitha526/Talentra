# Phase 4 · Platform (Steps 22–28)

**Gate G4: Data platform ready** — *Status: Ready for independent review.*

---

## Step 22 · Integration and Source Mapping

| Source / System | Direction | Contract / Format | Target Table(s) | Late / Duplicate / Malformed Behaviour | Owner |
| :--- | :---: | :--- | :--- | :--- | :--- |
| Internal FastAPI (`talentra_api.py`) | Inbound/Outbound | JSON over HTTP (`:8001`) | All OLTP + DW read | Pydantic validates types (`422`); `UNIQUE` returns `409`; FK error returns `404`. | Backend Lead |
| Job Demand Batch Feed (`JSONL`) | Inbound | `scripts/generate_data_profile.py` schema | `job_requirement` | Duplicate or invalid rows quarantined with `reason_code` in `ingestion_quarantine`. | Data Eng |
| Candidate Batch Feed (`JSONL`) | Inbound | `full_name`, `email`, `summary` | `candidate_profile` | Duplicate email or invalid format quarantined; existing records preserved. | Data Eng |
| Analytics Warehouse ETL | Internal | SQL `refresh_dw_fact_application()` | `dw_dim_*`, `dw_fact_application` | Idempotent upsert dimensions + full fact rebuild in single transaction. | Data Eng |
| Notification Sink (v2 planned) | Outbound | Recorded in `notification_log` | `notification_log` | Failed sends logged for retry; never block core transaction. | Platform Ops |

---

## Step 23 · Data Generation at Scale

`scripts/generate_data_profile.py` supports three modes:
- `--profile golden`: Small skewed fixture + deliberate invalid rows for Step 14/25 verification.
- `--profile year1`: Configurable scale generator (e.g., `--orgs 50 --jobs 400 --candidates 2000 --apps 5000`) preserving Pareto skew and state-funnel ratios from Step 13.
- Outputs deterministic JSONL files under `data/generated/` (gitignored or scratch) with zero real personal data.

---

## Step 24 · Data Seeding

- **Dev / Demo baseline:** [seed_talentra.py](../seed_talentra.py) (`TRUNCATE ... RESTART IDENTITY CASCADE`, deterministic `Faker.seed(42)` — running twice yields identical counts and state).
- **Test isolation:** [tests/conftest.py](../tests/conftest.py) tests against the seeded PostgreSQL instance and wraps destructive mutation tests cleanly or restores exact fixture state.

---

## Step 25 · Data Ingestion Pipeline (Validate → Transform → Load + Quarantine)

Implemented in [scripts/ingest_pipeline.py](../scripts/ingest_pipeline.py):
1. Creates an `ingestion_run` record (`source_name`, `started_at`, `status = 'RUNNING'`).
2. Reads each JSONL record, validates required fields, email format, numeric bounds (`open_positions > 0`, `max_salary >= min_salary`), and FK existence.
3. Valid rows are inserted cleanly; duplicate natural keys or validation failures are written to `ingestion_quarantine` with `reason_code` (`MISSING_FIELD`, `INVALID_EMAIL`, `INVALID_SALARY_RANGE`, `INVALID_POSITIONS`, `UNKNOWN_ORG_FK`, `DUPLICATE_KEY`).
4. Updates `ingestion_run` with `source_count`, `loaded_count`, `quarantined_count` and verifies:
   ```text
   source_count == loaded_count + quarantined_count
   ```
5. Prints a reconciliation summary and exits non-zero if counts ever fail to balance.

---

## Steps 26–28 · Automated Test Suites (CI-Ready)

| Step | Test File | Coverage | Command |
| :---: | :--- | :--- | :--- |
| **26** | [tests/test_data_quality.py](../tests/test_data_quality.py) | Completeness, uniqueness, validity, referential integrity, timeliness, and `dw_fact_application` reconciliation. | `pytest tests/test_data_quality.py` |
| **27** | [tests/test_business_rules.py](../tests/test_business_rules.py) | Positive, negative, and boundary tests for `BR-03`, `BR-04`, `BR-05`, `BR-11` (`UPDATE` & `DELETE`), `BR-12` (illegal state transitions), `CHECK`/`UNIQUE`/`FK`. | `pytest tests/test_business_rules.py` |
| **28** | [tests/test_nfr.py](../tests/test_nfr.py) | API p95 latency vs NFR-01/02, concurrent read stability (NFR-09), and backup/restore integrity check helper (`pg_dump` syntax/schema verification). | `pytest tests/test_nfr.py` |

CI configuration: [.github/workflows/ci.yml](../.github/workflows/ci.yml).
