# Phase 7 · Design (Steps 36–41)

**Gate G7: Design approved** — *Status: Ready for independent review.*

---

## Step 36 · Prototyping & Feedback Log

The interactive Streamlit dashboard (`talentra_app.py`) doubles as the functional stakeholder validation UI for key journeys (KPI overview, BR-03/BR-04 job filters, BR-05 live block controls). Formal pre-code wireframes were skipped during the initial single-pass build (logged transparently in the audit); the feedback table below captures UI polish adjustments verified on edge cases:

| Feedback ID | Journey | Edge Case Checked | Action Taken |
| :--- | :--- | :--- | :--- |
| FB-01 | API Offline (`US-12`) | FastAPI stopped on `:8001` | Added explicit `ConnectionError` / `Timeout` / `HTTPError` handlers + `uvicorn` start banner. |
| FB-02 | Empty Stage (`US-11`) | Filtering analytics by an org missing a status | Used `LEFT JOIN dw_fact_application` onto `dw_dim_status` so all 6 stages render cleanly (count `0`). |
| FB-03 | Empty Block Result (`US-06`) | Org with no visible candidates or invalid org ID | Explicit `st.warning` and clear `hidden_count` banner. |

---

## Step 37 · Architecture Definition & ADRs

| ADR ID | Title | Choice | Satisfies NFR | Rejected Option(s) & Trade-off |
| :--- | :--- | :--- | :---: | :--- |
| ADR-01 | Primary Datastore | **PostgreSQL** (`talentra`) | NFR-03, NFR-06, NFR-07 | SQLite (no production concurrency / weaker trigger ecosystem); MongoDB (poor FK/ledger guarantees). |
| ADR-02 | Database-Enforced Rules | Triggers for `BR-11` & `BR-12`; `CHECK`/`UNIQUE`/`FK` | NFR-07 | App-layer-only validation (can be bypassed by scripts or SQL). |
| ADR-03 | Backend API Framework | **FastAPI** + `psycopg2` `RealDictCursor` | NFR-01, NFR-05, NFR-09 | Django DRF (heavier ORM indirection); Flask (no automatic OpenAPI/Pydantic validation). |
| ADR-04 | BI / Operational UI | **Streamlit** consuming REST API (`:8001`) | NFR-10 | Direct DB reads from UI (bypasses API contract and `BR-05` centralization). |
| ADR-05 | Privacy Filtering Pattern | `NOT EXISTS` anti-join on `user_block` (`BR-05`) | NFR-06, NFR-01 | Python post-filtering (wastes memory, risks leaking counts/pagination bugs). |
| ADR-06 | Analytics Architecture | Star schema (`dw_dim_*`, `dw_fact_application`) | NFR-02, NFR-03 | Live heavy `GROUP BY` across transactional joins on every dashboard load. |

---

## Step 38 · High-Level Design (HLD)

```mermaid
flowchart LR
    USER["User / Recruiter / Exec"] --> UI["Streamlit Dashboard\n:8501 (talentra_app.py)"]
    UI -->|"HTTP JSON (timeout 8s)"| API["FastAPI Backend\n:8001 (talentra_api.py)"]
    API -->|"Parameterized SQL (RealDictCursor)"| DB[("PostgreSQL: talentra\nOLTP + Triggers + MOD-11 DW")]
    BATCH["JSONL Batch Feed"] --> ING["ingest_pipeline.py"]
    ING -->|"Valid rows"| DB
    ING -->|"Invalid rows + reason"| Q["ingestion_quarantine\n& ingestion_run"]
    DW["reconcile_dw.py /\nrefresh_dw_fact_application()"] --> DB
```

**Failure Handling:**
- API offline → UI renders banner with `uvicorn` remediation (8s request timeout, no hang).
- DB offline → FastAPI catches `psycopg2.Error` and returns HTTP `503`.
- Duplicate/missing block → FastAPI returns HTTP `409` (duplicate) or `404` (missing FK/row).
- Malformed batch feed → `ingest_pipeline.py` isolates bad rows in `ingestion_quarantine` without halting valid rows.

---

## Step 39 · Low-Level Design (LLD) & API Contracts

Base URL: `http://127.0.0.1:8001` (live OpenAPI JSON auto-served at `/openapi.json` and Swagger UI at `/docs`).

| Method & Path | Query / Body | Success | Errors | Enforced Rule IDs |
| :--- | :--- | :---: | :---: | :--- |
| `GET /` | — | `200 {"project":"Talentra","status":"running"}` | — | Health (NFR-04) |
| `GET /organisations` | — | `200 list[Org]` | `503` | REQ-01 |
| `GET /jobs` | `org_id?: int > 0`, `open_to_consultants?: bool` | `200 list[Job]` | `422`, `503` | **BR-03**, **BR-04** |
| `GET /candidates` | `viewer_org_id?: int > 0` | `200 list[Candidate]` | `422`, `503` | **BR-05** (`NOT EXISTS`) |
| `GET /analytics/applications-by-status` | `org_id?: int > 0` | `200 list[StatusCount]` | `422`, `503` | **MOD-11** |
| `GET /blocks` | `org_id?: int > 0` | `200 list[Block]` | `422`, `503` | **BR-05** |
| `POST /blocks` | `{"blocker_candidate_id":int,"blocked_organisation_id":int}` | `201 Block` | `404`, `409`, `422`, `503` | **BR-05**, DR-05 |
| `DELETE /blocks` | JSON body **or** query params `blocker_candidate_id`, `blocked_organisation_id` | `200 {"deleted":true,...}` | `400`, `404`, `422`, `503` | **BR-05** |

**Security & Reliability Notes:**
- All SQL parameters passed via `psycopg2` `%s` bind placeholders — zero string interpolation of user inputs.
- *Future v2 contract roadmap:* API versioning prefix (`/v1/...`), keyset/limit-offset pagination for Year-1 volumes, `Idempotency-Key` header on writes, and JWT tenant auth binding `viewer_org_id` to caller identity.

---

## Steps 40–41 · Test Suites (Functional, Contract, E2E & Security)

Implemented in **[tests/test_api_functional_security.py](../tests/test_api_functional_security.py)**:
- Functional & equivalence/boundary tests for `/`, `/organisations`, `/jobs`, `/candidates`, `/analytics/applications-by-status` (`org_id=0` → `422`, negative IDs → `422`, non-existent org → `[]`).
- Contract verification against FastAPI OpenAPI schema and JSON field types.
- End-to-end **BR-05** block lifecycle (`POST /blocks` → duplicate `409` → candidate disappears from `GET /candidates?viewer_org_id=1` → `DELETE /blocks` → candidate reappears → repeat `DELETE` → `404`).
- OWASP Top 10 / security tests: SQL injection payloads in query parameters (`422` / no leakage), malformed JSON (`422`), cross-org visibility check ensuring internal-only jobs stay excluded when `open_to_consultants=true`.
