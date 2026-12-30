# Talentra Traceability Matrix (Auto-Generated)

Generated from [artifact_registry.json](artifact_registry.json) by `scripts/build_traceability.py`.
One ID thread links `REQ → US → ENT → BR/DR/NFR → TC → Code → KPI`.

| REQ | Story | Entities | Rules / NFRs | Test IDs | Code Artifacts | KPIs |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-01` | `US-01` | `ENT-01:employer_organisation` | `DR-01` | `TC-DQ-01`, `TC-API-01` | `phase1_schema.sql`, `talentra_api.py` | `KPI-01` |
| `REQ-02` | `US-02` | `ENT-02:job_requirement` | `BR-03`, `DR-02` | `TC-BR03-01`, `TC-BR03-02`, `TC-DR02-01` | `phase1_schema.sql`, `talentra_api.py`, `talentra_app.py` | `KPI-01` |
| `REQ-03` | `US-03` | `ENT-02:job_requirement` | `BR-04` | `TC-BR04-01`, `TC-BR04-02` | `phase1_schema.sql`, `talentra_api.py`, `talentra_app.py` | `KPI-02` |
| `REQ-04` | `US-04` | `ENT-03:candidate_profile` | `DR-03` | `TC-DQ-02`, `TC-API-02` | `phase1_schema.sql`, `talentra_api.py` | `KPI-03` |
| `REQ-05` | `US-05` | `ENT-04:application` | `DR-04`, `BR-12` | `TC-BR12-01`, `TC-BR12-02`, `TC-DR04-01` | `phase1_schema.sql`, `migrations/V002__state_machine_and_quarantine.sql` | `KPI-04`, `KPI-05` |
| `REQ-06` | `US-06` | `ENT-05:user_block`, `ENT-03:candidate_profile` | `BR-05`, `DR-05` | `TC-BR05-01`, `TC-BR05-02`, `TC-BR05-03`, `TC-BR05-04` | `phase2_schema.sql`, `talentra_api.py`, `talentra_app.py` | `KPI-06` |
| `REQ-07` | `US-07` | `ENT-06:consultant_engagement` | `DR-06` | `TC-DR06-01` | `phase2_schema.sql`, `seed_talentra.py` | `KPI-02` |
| `REQ-08` | `US-08` | `ENT-07:interview_schedule`, `ENT-08:offer_record` | `DR-08` | `TC-DR08-01` | `phase2_schema.sql`, `seed_talentra.py` | `KPI-05` |
| `REQ-09` | `US-09` | `ENT-09:wallet_ledger` | `BR-11`, `DR-07` | `TC-BR11-01`, `TC-BR11-02` | `phase2_schema.sql`, `test_queries.sql` | `KPI-07` |
| `REQ-10` | `US-10` | `ENT-10:notification_log`, `ENT-11:audit_event` | `NFR-06` | `TC-DQ-03` | `phase3_schema.sql`, `seed_talentra.py` | `KPI-06` |
| `REQ-11` | `US-11` | `ENT-12:dw_dim_organisation`, `ENT-13:dw_dim_status`, `ENT-14:dw_fact_application` | `DR-09`, `MOD-11` | `TC-DW-01`, `TC-DW-02` | `phase3_schema.sql`, `scripts/reconcile_dw.py`, `talentra_api.py`, `talentra_app.py` | `KPI-04`, `KPI-05` |
| `REQ-12` | `US-12` | `ENT-01:employer_organisation`, `ENT-02:job_requirement`, `ENT-03:candidate_profile`, `ENT-14:dw_fact_application` | `NFR-01`, `NFR-02`, `NFR-05`, `NFR-09`, `NFR-10` | `TC-API-03`, `TC-SEC-01`, `TC-NFR-01`, `TC-NFR-02`, `TC-NFR-09` | `talentra_api.py`, `talentra_app.py` | `KPI-01`, `KPI-02`, `KPI-03`, `KPI-04` |
| `REQ-13` | `US-13` | `ENT-15:ingestion_run`, `ENT-16:ingestion_quarantine` | `NFR-08` | `TC-ING-01` | `migrations/V002__state_machine_and_quarantine.sql`, `scripts/ingest_pipeline.py`, `scripts/generate_data_profile.py` | `KPI-08` |
