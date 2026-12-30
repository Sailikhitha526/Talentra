# Talentra Data Dictionary v2 (Auto-Generated)

Generated directly from PostgreSQL `information_schema` by `scripts/generate_data_dictionary.py`.
Do not edit manually; run `python scripts/generate_data_dictionary.py --check` to verify zero drift.

## `application`
_MOD-04: Tracks candidate applications across the six hiring lifecycle stages._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('application_id_seq'::regclass)` | Internal |
| `job_id` | `integer` | NO | — | Internal |
| `candidate_id` | `integer` | NO | — | Internal |
| `status_code` | `character varying(20)` | NO | — | Internal |
| `applied_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `audit_event`
_MOD-10: Compliance and operational audit trail across platform modules._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('audit_event_id_seq'::regclass)` | Internal |
| `module_code` | `character varying(10)` | NO | — | Internal |
| `entity_name` | `character varying(80)` | NO | — | Internal |
| `entity_id` | `integer` | YES | — | Internal |
| `action_type` | `character varying(40)` | NO | — | Internal |
| `details` | `text` | NO | — | Internal |
| `recorded_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `candidate_profile`
_MOD-03: Candidate profiles searchable by recruiters subject to BR-05 block rules._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('candidate_profile_id_seq'::regclass)` | Internal |
| `full_name` | `character varying(150)` | NO | — | Personal (PII) |
| `email` | `character varying(255)` | NO | — | Personal (PII) |
| `summary` | `text` | NO | — | Personal (PII) |
| `created_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `consultant_engagement`
_MOD-06: Agency engagements linked to consultant-open job requirements (BR-04)._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('consultant_engagement_id_seq'::regclass)` | Internal |
| `job_id` | `integer` | NO | — | Internal |
| `consultant_agency` | `character varying(150)` | NO | — | Internal |
| `commission_pct` | `numeric` | NO | `8.33` | Internal |
| `is_active` | `boolean` | NO | `true` | Internal |
| `assigned_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `dw_dim_organisation`

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `employer_organisation_id` | `integer` | NO | — | Internal |
| `company_name` | `character varying(150)` | NO | — | Internal |
| `industry` | `character varying(100)` | NO | — | Internal |
| `loaded_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `dw_dim_status`

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `status_code` | `character varying(20)` | NO | — | Internal |
| `stage_order` | `smallint` | NO | — | Internal |
| `stage_label` | `character varying(60)` | NO | — | Internal |

## `dw_fact_application`
_MOD-11: Star schema analytics mart aggregating application counts by status_code and employer_organisation_id._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('dw_fact_application_id_seq'::regclass)` | Internal |
| `employer_organisation_id` | `integer` | NO | — | Internal |
| `status_code` | `character varying(20)` | NO | — | Internal |
| `application_count` | `integer` | NO | — | Internal |
| `refreshed_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `employer_organisation`
_MOD-01: Registered employer organisations on Talentra._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('employer_organisation_id_seq'::regclass)` | Internal |
| `company_name` | `character varying(150)` | NO | — | Internal |
| `industry` | `character varying(100)` | NO | — | Internal |
| `created_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `ingestion_quarantine`
_Step 25: Quarantined inbound records rejected during validate-transform-load._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('ingestion_quarantine_id_seq'::regclass)` | Internal |
| `run_id` | `integer` | NO | — | Internal |
| `target_table` | `character varying(80)` | NO | — | Internal |
| `row_number` | `integer` | NO | — | Internal |
| `reason_code` | `character varying(60)` | NO | — | Internal |
| `reason_detail` | `text` | NO | — | Internal |
| `raw_payload` | `jsonb` | NO | — | Internal |
| `recorded_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `ingestion_run`
_Step 25: Reconciliation metadata for batch ingestion runs._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('ingestion_run_id_seq'::regclass)` | Internal |
| `source_name` | `character varying(150)` | NO | — | Internal |
| `target_table` | `character varying(80)` | NO | — | Internal |
| `source_count` | `integer` | NO | `0` | Internal |
| `loaded_count` | `integer` | NO | `0` | Internal |
| `quarantined_count` | `integer` | NO | `0` | Internal |
| `status` | `character varying(20)` | NO | `'RUNNING'::character varying` | Internal |
| `started_at` | `timestamp with time zone` | NO | `now()` | Internal |
| `finished_at` | `timestamp with time zone` | YES | — | Internal |

## `interview_schedule`
_MOD-07: Interview rounds tied to active applications._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('interview_schedule_id_seq'::regclass)` | Internal |
| `application_id` | `integer` | NO | — | Internal |
| `round_name` | `character varying(80)` | NO | — | Internal |
| `interviewer` | `character varying(150)` | NO | — | Internal |
| `scheduled_at` | `timestamp with time zone` | NO | — | Internal |
| `outcome` | `character varying(30)` | NO | `'PENDING'::character varying` | Internal |

## `job_requirement`
_MOD-02: Open job requisitions scoped to employer organisations (BR-03) and consultant visibility flag (BR-04)._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('job_requirement_id_seq'::regclass)` | Internal |
| `employer_organisation_id` | `integer` | NO | — | Internal |
| `title` | `character varying(180)` | NO | — | Internal |
| `open_positions` | `integer` | NO | `1` | Internal |
| `min_salary` | `numeric` | NO | — | Internal |
| `max_salary` | `numeric` | NO | — | Internal |
| `currency_code` | `character(3)` | NO | `'INR'::bpchar` | Internal |
| `is_open_to_consultants` | `boolean` | NO | `false` | Internal |
| `created_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `notification_log`
_MOD-09: Outbound workflow notifications sent to recruiters and candidates._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('notification_log_id_seq'::regclass)` | Internal |
| `recipient_email` | `character varying(255)` | NO | — | Personal (PII) |
| `channel` | `character varying(20)` | NO | `'EMAIL'::character varying` | Internal |
| `subject` | `character varying(200)` | NO | — | Internal |
| `sent_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `offer_record`
_MOD-07: Formal compensation offers issued for shortlisted/interviewed candidates._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('offer_record_id_seq'::regclass)` | Internal |
| `application_id` | `integer` | NO | — | Internal |
| `offered_salary` | `numeric` | NO | — | Internal |
| `currency_code` | `character(3)` | NO | `'INR'::bpchar` | Internal |
| `offer_status` | `character varying(30)` | NO | `'EXTENDED'::character varying` | Internal |
| `extended_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `user_block`
_MOD-05 (BR-05): Candidates blocking specific employer organisations from viewing their profiles._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('user_block_id_seq'::regclass)` | Internal |
| `blocker_candidate_id` | `integer` | NO | — | Confidential |
| `blocked_organisation_id` | `integer` | NO | — | Confidential |
| `created_at` | `timestamp with time zone` | NO | `now()` | Internal |

## `wallet_ledger`
_MOD-08 (BR-11): Immutable append-only credit/debit ledger per employer organisation._

| Column | Type | Nullable | Default | Classification |
| :--- | :--- | :---: | :--- | :--- |
| `id` | `integer` | NO | `nextval('wallet_ledger_id_seq'::regclass)` | Internal |
| `organisation_id` | `integer` | NO | — | Internal |
| `amount` | `numeric` | NO | — | Confidential (Financial) |
| `txn_type` | `character varying(20)` | NO | — | Confidential (Financial) |
| `description` | `text` | NO | — | Confidential (Financial) |
| `created_at` | `timestamp with time zone` | NO | `now()` | Internal |
