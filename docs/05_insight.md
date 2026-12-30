# Phase 5 · Insight (Steps 29–30)

**Gate G5: Insight validated** — *Status: Ready for independent review.*

---

## Step 29 · KPI Discovery (KPI Catalogue)

| KPI ID | Name | Persona | Type | Formula | Source Table(s) | Grain | Target | Refresh | Owner |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| KPI-01 | Active Job Demand | Executive / Recruiter | Leading | `COUNT(job_requirement.id)` | `job_requirement` | Global / Org | ≥ 100 (launch) | Real-time | Demand Lead |
| KPI-02 | Consultant-Open Share (`BR-04`) | Vendor Manager | Leading | `COUNT(is_open_to_consultants = TRUE) / COUNT(*)` | `job_requirement` | Global / Org | 30%–45% | Real-time | Vendor Lead |
| KPI-03 | Active Candidate Pool | Recruiter / Growth | Leading | `COUNT(candidate_profile.id)` | `candidate_profile` | Global | ≥ 10,000 (launch) | Real-time | Talent Acquisition |
| KPI-04 | Total Applications (`MOD-11`) | Executive | Lagging | `SUM(dw_fact_application.application_count)` | `dw_fact_application` | Org × Status | Exact match to OLTP | Daily / On-event | Data Eng |
| KPI-05 | Offer-to-Join Conversion | Executive / HR | Lagging | `JOINED / NULLIF(OFFERED + JOINED, 0)` | `dw_fact_application` | Org | ≥ 65% | Daily | HR Director |
| KPI-06 | Privacy Block Rate (`BR-05`) | Compliance Auditor | Leading | `COUNT(DISTINCT blocker_candidate_id) / COUNT(candidate_profile.id)` | `user_block`, `candidate_profile` | Global / Org | Monitor anomaly > 20% | Daily | Compliance |
| KPI-07 | Ledger Net Balance (`BR-11`) | Finance Officer | Lagging | `SUM(wallet_ledger.amount)` | `wallet_ledger` | Org | ≥ 0 (warn < ₹5,000) | Real-time | Finance |
| KPI-08 | Ingestion Quarantine Rate | Data Engineer | Leading | `quarantined_count / NULLIF(source_count, 0)` | `ingestion_run` | Batch | < 2% steady state | Per batch | Data Eng |

### KPI Tree
```mermaid
flowchart TD
    OUT["Business Outcome: Fast, Compliant Hiring Fill Rate"]
    OUT --> L1["Supply: KPI-03 Active Candidate Pool"]
    OUT --> L2["Demand: KPI-01 Active Jobs & KPI-02 Consultant Share"]
    OUT --> L3["Conversion: KPI-04 Funnel Volume & KPI-05 Offer-to-Join"]
    OUT --> L4["Trust & Risk: KPI-06 Privacy Blocks, KPI-07 Ledger Balance, KPI-08 Quarantine Rate"]
```

---

## Step 30 · Business Intelligence and Analytics (C-Suite)

- **Executive Dashboard:** [talentra_app.py](../talentra_app.py) exposes KPI-01 through KPI-04 in the top KPI row, the hiring-funnel bar chart & stage-ordered table from `dw_fact_application`, interactive BR-03/BR-04 job drill-downs, and BR-05 candidate visibility delta.
- **Source-to-Mart Reconciliation:** [scripts/reconcile_dw.py](../scripts/reconcile_dw.py) compares `dw_fact_application` (aggregated by `employer_organisation_id × status_code`) directly against `application JOIN job_requirement` and asserts **zero discrepancy** (enforced automatically by `tests/test_data_quality.py`).
- **Baseline Insight Narrative (Seed Dataset):**
  - Across 5 organisations and 10 open requisitions, **40% (4/10)** are open to external consultants (`BR-04`), matching the target 30–45% collaboration band.
  - Organisation `#1` (*Chadha Traders Pvt. Ltd.*) holds **2** jobs (1 consultant-open, 1 internal-only) and is blocked by **3 of 20 candidates (15%)**, leaving **17 visible candidates** (`BR-05`).
  - `dw_fact_application` tracks **30 total applications** evenly across the 6 lifecycle stages in the dev fixture (`seed_talentra.py`); use `--profile year1` in `generate_data_profile.py` for realistic funnel-drop-off analytics.
