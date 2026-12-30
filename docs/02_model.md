# Phase 2 · Model (Steps 06–12)

**Gate G2: Model defined** — *Status: Ready for independent review.*

---

## Step 06 · Entities Discovery (`ENT-` Catalogue)

| ID | Entity / Table | Module | Definition | Data Owner |
| :--- | :--- | :---: | :--- | :--- |
| ENT-01 | `employer_organisation` | MOD-01 | Registered employer company publishing demands. | Platform Admin |
| ENT-02 | `job_requirement` | MOD-02 | Open hiring requisition belonging to an employer org. | Corporate Recruiter |
| ENT-03 | `candidate_profile` | MOD-03 | Individual job seeker profile and summary. | Candidate |
| ENT-04 | `application` | MOD-04 | Association linking a candidate to a job across 6 lifecycle states. | Corporate Recruiter |
| ENT-05 | `user_block` | MOD-05 | Candidate privacy rule preventing a specific org from viewing their profile. | Candidate |
| ENT-06 | `consultant_engagement` | MOD-06 | External staffing agency assignment for a consultant-open job. | Vendor Manager |
| ENT-07 | `interview_schedule` | MOD-07 | Scheduled interview round linked to an application. | Hiring Manager |
| ENT-08 | `offer_record` | MOD-07 | Formal compensation offer issued for an application. | HR Operations |
| ENT-09 | `wallet_ledger` | MOD-08 | Immutable append-only financial credit/debit/refund ledger. | Finance Officer |
| ENT-10 | `notification_log` | MOD-09 | Audit log of outbound email/SMS/in-app notifications. | Platform Ops |
| ENT-11 | `audit_event` | MOD-10 | Cross-module compliance event log. | Compliance Auditor |
| ENT-12 | `dw_dim_organisation` | MOD-11 | Star-schema dimension for employer organisations. | Data Engineering |
| ENT-13 | `dw_dim_status` | MOD-11 | Star-schema dimension defining stage order and labels. | Data Engineering |
| ENT-14 | `dw_fact_application` | MOD-11 | Star-schema fact mart aggregating applications by org × status. | Data Engineering |
| ENT-15 | `ingestion_run` *(V002)* | Step 25 | Batch metadata recording source, loaded, and quarantined counts. | Data Engineering |
| ENT-16 | `ingestion_quarantine` *(V002)* | Step 25 | Rejected inbound records stored with payload and `reason_code`. | Data Engineering |

---

## Step 07 · Attributes Discovery (Stored vs. Derived Highlights)

Full column-level types, nullability, defaults, constraints, and comments are auto-extracted from PostgreSQL into [data_dictionary_v2.md](data_dictionary_v2.md) via `scripts/generate_data_dictionary.py`.

| Attribute Kind | Example | Storage Strategy |
| :--- | :--- | :--- |
| Stored core values | `job_requirement.min_salary`, `max_salary`, `is_open_to_consultants` | Persisted columns with `CHECK` constraints. |
| Derived aggregates | `application_count` per `(employer_organisation_id, status_code)` | Materialized inside `dw_fact_application` (refreshed via `refresh_dw_fact_application()`). |
| Derived KPI | `hidden_candidate_count` (`total_candidates - visible_candidates`) | Computed at runtime in `talentra_app.py` / SQL query. |
| Derived wallet balance | `SUM(amount)` grouped by `organisation_id` | Derived on read from append-only `wallet_ledger` (never mutated in-place). |

---

## Step 08 · Entity Lifecycle and State Machines

### `application.status_code` (`BR-12`, enforced by `V002` trigger)

```mermaid
stateDiagram-v2
    [*] --> APPLIED
    APPLIED --> SHORTLISTED
    APPLIED --> REJECTED
    SHORTLISTED --> INTERVIEWED
    SHORTLISTED --> REJECTED
    INTERVIEWED --> OFFERED
    INTERVIEWED --> REJECTED
    OFFERED --> JOINED
    OFFERED --> REJECTED
    JOINED --> [*]
    REJECTED --> [*]
```

| Current State | Allowed Next States | Terminal? | Triggered By | Guard Condition |
| :--- | :--- | :---: | :--- | :--- |
| `APPLIED` | `SHORTLISTED`, `REJECTED` | No | Recruiter | Application exists; candidate not blocked (`BR-05`). |
| `SHORTLISTED` | `INTERVIEWED`, `REJECTED` | No | Recruiter / Hiring Manager | Interview panel assigned or rejection reason logged. |
| `INTERVIEWED` | `OFFERED`, `REJECTED` | No | Hiring Manager | Panel outcome recorded. |
| `OFFERED` | `JOINED`, `REJECTED` | No | HR / Candidate | Offer accepted or declined. |
| `JOINED` | *(none)* | **Yes** | — | Final hired state. |
| `REJECTED` | *(none)* | **Yes** | — | Final closed state. |

**Illegal Transitions (Negative Test Cases):**
- `APPLIED` → `INTERVIEWED`, `OFFERED`, or `JOINED` (stage skip prohibited).
- `SHORTLISTED` → `OFFERED` or `JOINED`.
- `INTERVIEWED` → `JOINED`.
- `JOINED` → any other state (cannot un-hire via status overwrite).
- `REJECTED` → any other state (re-application requires a fresh review workflow).

### Secondary Stateful Entities
- `interview_schedule.outcome`: `PENDING` → `PASSED` | `FAILED` | `RESCHEDULED`
- `offer_record.offer_status`: `EXTENDED` → `ACCEPTED` | `DECLINED` | `WITHDRAWN`

---

## Step 09 · Logical ER Model v0 & Cardinality

- `employer_organisation` **1 : N** `job_requirement` (an org owns 0..N jobs; every job belongs to exactly 1 org).
- `job_requirement` **1 : N** `application` (a job receives 0..N applications; every application targets exactly 1 job).
- `candidate_profile` **1 : N** `application` (a candidate submits 0..N applications; every application belongs to 1 candidate; `UNIQUE(job_id, candidate_id)` resolves the M:N relationship).
- `candidate_profile` **M : N** `employer_organisation` resolved via junction table `user_block` (`UNIQUE(blocker_candidate_id, blocked_organisation_id)`).
- `job_requirement` **1 : N** `consultant_engagement` (`UNIQUE(job_id, consultant_agency)`).
- `application` **1 : N** `interview_schedule` and **1 : 0..1** `offer_record`.
- `employer_organisation` **1 : N** `wallet_ledger` (`ON DELETE RESTRICT` to preserve immutable financial history).
- **History Strategy:** Transactional operational tables stay in 3NF current state; financial movements use append-only event rows (`wallet_ledger`); cross-module history uses `audit_event`; analytics uses snapshot refresh into `dw_fact_application`.

---

## Step 10 · Data Dictionary v1 (Baseline Pointer)

The authoritative column-level dictionary is maintained in PostgreSQL DDL (`phase1/2/3_schema.sql`, `migrations/V002__state_machine_and_quarantine.sql`) and exported directly by `scripts/generate_data_dictionary.py` to **[data_dictionary_v2.md](data_dictionary_v2.md)** so it cannot drift from the physical database.

---

## Step 11 · Data Rules and Constraints Catalogue (v1)

| ID | Table(s) | Rule Summary | Enforcement Point |
| :--- | :--- | :--- | :--- |
| DR-01 | `employer_organisation` | `company_name` must be unique and non-null. | Database (`UNIQUE NOT NULL`) |
| DR-02 | `job_requirement` | `open_positions > 0`, `min_salary >= 0`, `max_salary >= min_salary`. | Database (`CHECK`) |
| DR-03 | `candidate_profile` | `email` must be unique and non-null. | Database (`UNIQUE NOT NULL`) |
| DR-04 | `application` | `status_code` must be one of the 6 canonical values; `(job_id, candidate_id)` unique. | Database (`CHECK`, `UNIQUE`) |
| DR-05 | `user_block` | `(blocker_candidate_id, blocked_organisation_id)` unique; FKs valid. | Database (`UNIQUE`, `FK`) |
| DR-06 | `consultant_engagement` | `commission_pct` between `0` and `100`; `(job_id, consultant_agency)` unique. | Database (`CHECK`, `UNIQUE`) |
| DR-07 | `wallet_ledger` | `txn_type IN ('CREDIT','DEBIT','REFUND','ADJUSTMENT')`; org FK `RESTRICT` delete. | Database (`CHECK`, `FK RESTRICT`) |
| DR-08 | `offer_record` | `offered_salary >= 0`; at most one offer per `application_id`. | Database (`CHECK`, `UNIQUE`) |
| DR-09 | `dw_fact_application` | `application_count >= 0`; `SUM(application_count)` equals `COUNT(*)` in `application`. | Database (`CHECK`) + `scripts/reconcile_dw.py` |

---

## Step 12 · Data Classification and Privacy Register (DPDP Act 2023)

| Table.Column | Classification | Masking Rule (Non-Prod / Logs) | Retention | Consent / Erasure Strategy |
| :--- | :---: | :--- | :--- | :--- |
| `candidate_profile.full_name` | **Personal (PII)** | Synthetic Faker data in dev/test; redact initials in logs. | Active + 24 months post-inactivity | Subject to erasure: anonymize to `Deleted Candidate #<id>` preserving FK analytics. |
| `candidate_profile.email` | **Personal (PII)** | Mask `a***@domain` in audit/exports; synthetic `@example.in` in seed. | Active + 24 months post-inactivity | Replace with tombstone `erased-<id>@invalid.local` on DPDP erasure request. |
| `candidate_profile.summary` | **Personal (PII)** | Never log raw text; truncate/redact in support dumps. | Active + 24 months post-inactivity | Clear to `""` / `REDACTED` on erasure request. |
| `notification_log.recipient_email` | **Personal (PII)** | Hash or mask before external analytics export. | 12 months | Purge or anonymize with candidate erasure. |
| `user_block.*` | **Confidential** | Visible only to owning candidate & Compliance Auditor; never exposed to blocked org. | Until unblocked + 12 mo audit | Cascade delete only after regulatory audit hold expires. |
| `wallet_ledger.*` | **Confidential (Financial)** | Restrict to Finance/Auditor roles; no PII stored. | 8 years (statutory financial records) | Immutable (`BR-11`); never erased; org deletion restricted. |
| `employer_organisation.company_name`, `industry` | **Internal / Public** | None required for company name. | Life of contract + 3 yrs | Deactivate rather than hard delete. |
| `job_requirement.*` | **Internal / Public** | Salary bands public only if flagged; consultant view restricted by `BR-04`. | Closed + 24 months | Retain anonymized metrics for `MOD-11`. |
| `dw_fact_application.*` | **Internal (Aggregated)** | No PII — aggregated counts only. | 5 years | Safe for long-term BI retention without individual linkage. |
