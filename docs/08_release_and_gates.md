# Phase 8 · Release & Quality Gates G1–G8 (Steps 42–46)

---

## Step 42 · Code Generation & Version Control
- Source artifacts live in `/home/antigravity`:
  - Schemas & migrations: `phase1/2/3_schema.sql`, `migrations/V001__baseline_schema.sql`, `migrations/V002__state_machine_and_quarantine.sql`, `migrations/rollback_V002.sql`
  - App & seed: `seed_talentra.py`, `talentra_api.py`, `talentra_app.py`
  - Data & governance scripts: `scripts/generate_data_profile.py`, `scripts/ingest_pipeline.py`, `scripts/generate_data_dictionary.py`, `scripts/build_traceability.py`, `scripts/reconcile_dw.py`
  - Test suites & CI: `tests/*.py`, `.github/workflows/ci.yml`
- **Commit convention:** Link commits to Story/Rule IDs (e.g., `feat(US-05,BR-12): add application state transition trigger`).

## Step 43 · AI Output Review & Verification Checklist
- [x] Unused variable (`where_sql`) removed from `talentra_api.py` (`REF-03`).
- [x] Zero hardcoded database passwords across Python/SQL/shell scripts.
- [x] Parameterized SQL (`%s`) used across all API queries and ingestion inserts.
- [x] Run `ruff check .` (`All checks passed!`, 0 errors).
- [x] Run `python scripts/generate_data_dictionary.py --check` (`OK: zero drift`).
- [x] Run `python scripts/build_traceability.py --check` (`OK: 0 orphans`).
- [ ] Optional dependency vulnerability scan (`pip-audit`) in CI / before production release.

## Step 44 · Test Execution & Defect Loop
Run all automated suites with one command:
```bash
pytest -v --tb=short
```
**Latest verified run (PostgreSQL 16):** `26 passed, 1 warning in 1.07s`.
Defect severity policy: **Critical/High** defects block release (G8); each defect records the lifecycle step that should have caught it.

## Step 45 · Release Package, Go/No-Go Checklist & Rollback Plan

### Release Notes — Talentra v1.0.0
- Initial release covering MOD-01 through MOD-11, BR-03/04/05/11/12 enforcement, quarantine-first ingestion, automated data dictionary & traceability generation, FastAPI backend (`:8001`), Streamlit dashboard (`:8501`), and automated pytest + GitHub Actions CI.

### Go / No-Go Checklist
- [ ] Migrations `V001` and `V002` applied cleanly on fresh database.
- [ ] `seed_talentra.py` executed twice with identical row counts.
- [ ] `scripts/reconcile_dw.py` confirms 0 drift between `application` and `dw_fact_application`.
- [ ] `scripts/generate_data_dictionary.py --check` passes.
- [ ] `scripts/build_traceability.py --check` passes.
- [ ] `pytest` passes (DQ, Business Rules, API/Functional/Security, NFR, Governance).
- [ ] `ruff check` reports 0 errors.
- [ ] Rollback script `migrations/rollback_V002.sql` rehearsed successfully on staging DB.
- [ ] Independent reviewer sign-off obtained for **G1–G8**.

### Rollback Plan (`V002` → `V001`)
```bash
psql -v ON_ERROR_STOP=1 -d talentra -f migrations/rollback_V002.sql
```
Verify: `trg_application_state_transition`, `ingestion_quarantine`, and `ingestion_run` are cleanly dropped while `phase1/2/3` core tables and `wallet_ledger` immutability trigger (`BR-11`) remain intact.

## Step 46 · Observe and Learn (Monitoring & Retrospective Template)

### Monitoring Targets (Live Production)
- **Health:** `GET /` returning `200` (`status = "running"`).
- **Latency:** Track p95 for `/jobs`, `/candidates`, `/analytics/applications-by-status` against NFR-01 (≤250ms) and NFR-02 (≤150ms).
- **Data Quality:** Track `ingestion_run.quarantined_count / source_count` (KPI-08 < 2%) and `reconcile_dw.py` daily.
- **Privacy & Security:** Alert on abnormal `user_block` spike (KPI-06 > 20%) and any HTTP 5xx/409 surge.

### Post-Release Retrospective Questions (Feed Back to Step 01)
1. How do real traffic volumes compare with Step 13 assumptions?
2. Which KPIs (Step 29) moved toward target vs. drifted?
3. Did any production defect escape a test step — and which Step (15, 20, 26–28, 35, 40–41) needs strengthening?
4. Next cycle priority candidates: JWT/RBAC tenant authentication, automated DPDP erasure endpoint, `/v1` pagination, email/SMS delivery integration.

---

## Independent Quality Gates Sign-Off (G1–G8)

> Per playbook p. 18: *"A reviewer who did not produce the work checks a gate: a mentor, a peer or a lead. Work never grades itself."*

| Gate | Phase | Exit Criteria | Evidence Artifact(s) | Status | Reviewer | Date |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| **G1** | Discover (1–5) | Every REQ has ID & actor; every NFR numeric; every must-have in workflow. | [01_discover.md](01_discover.md) | Pending Independent Review | _TBD_ | _TBD_ |
| **G2** | Model (6–12) | Dictionary complete; rules state enforcement; PII classified w/ retention. | [02_model.md](02_model.md), [data_dictionary_v2.md](data_dictionary_v2.md) | Pending Independent Review | _TBD_ | _TBD_ |
| **G3** | Prove (13–21) | 100% workflow coverage; suite v2 passes; DDL clean; ER v1 published. | [03_prove.md](03_prove.md), `migrations/V001..V002` | Pending Independent Review | _TBD_ | _TBD_ |
| **G4** | Platform (22–28) | Data loaded & reconciled; automated suites pass in CI; NFRs checked. | [04_platform.md](04_platform.md), `.github/workflows/ci.yml` | Pending Independent Review | _TBD_ | _TBD_ |
| **G5** | Insight (29–30) | Every KPI computable; dashboard reconciles with source. | [05_insight.md](05_insight.md), `scripts/reconcile_dw.py` | Pending Independent Review | _TBD_ | _TBD_ |
| **G6** | Specify (31–35) | PRD approved; zero unexplained traceability gaps; UAT defined. | [06_specify.md](06_specify.md), [traceability_matrix.md](traceability_matrix.md) | Pending Independent Review | _TBD_ | _TBD_ |
| **G7** | Design (36–41) | Every NFR maps to ADR; LLD complete; test suites exist. | [07_design.md](07_design.md), `tests/test_api_functional_security.py` | Pending Independent Review | _TBD_ | _TBD_ |
| **G8** | Release (42–46) | All suites pass; 0 crit/high defects; rollback rehearsed. | This file + CI/pytest results | Pending Independent Review | _TBD_ | _TBD_ |
