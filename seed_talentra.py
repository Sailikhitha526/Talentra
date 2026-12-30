"""Seed script for Talentra — Job Search & Demand Management Platform.

Populates PostgreSQL database `talentra` with reproducible sample data covering
MOD-01 through MOD-11 without any hardcoded database passwords.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import psycopg2
from faker import Faker

STATUS_CODES = (
    "APPLIED",
    "SHORTLISTED",
    "INTERVIEWED",
    "OFFERED",
    "JOINED",
    "REJECTED",
)


def get_connection() -> psycopg2.extensions.connection:
    """Connect to local PostgreSQL `talentra` using libpq defaults / env vars."""
    conn_kwargs: dict[str, str] = {
        "dbname": os.getenv("PGDATABASE", "talentra"),
    }
    for env_key, kwarg in (
        ("PGUSER", "user"),
        ("PGHOST", "host"),
        ("PGPORT", "port"),
    ):
        value = os.getenv(env_key)
        if value:
            conn_kwargs[kwarg] = value
    return psycopg2.connect(**conn_kwargs)


def seed_database() -> None:
    fake = Faker("en_IN")
    Faker.seed(42)
    now = datetime.now(UTC)

    organisations = [
        ("Chadha Traders Pvt. Ltd.", "Wholesale & Supply Chain"),
        ("Meridian FinTech Solutions", "Financial Services"),
        ("Kaveri Precision Engineering", "Industrial Manufacturing"),
        ("Vayu Cloud Technologies", "Enterprise SaaS"),
        ("Solstice Retail Ventures", "Consumer Retail"),
    ]

    # Exactly 10 jobs:
    # - Exactly 2 belonging to org #1 (Chadha Traders Pvt. Ltd.)
    # - Exactly 4 marked is_open_to_consultants = True (indices 0, 2, 5, 8)
    job_specs = [
        # Org #1 (2 jobs: 1 consultant-open, 1 internal-only)
        (1, "Regional Sales Manager", 2, Decimal(1200000), Decimal(1800000), "INR", True),
        (1, "Inventory Operations Analyst", 3, Decimal(650000), Decimal(950000), "INR", False),
        # Org #2
        (2, "Senior Risk Engineer", 1, Decimal(2200000), Decimal(3000000), "INR", True),
        (2, "Compliance Associate", 2, Decimal(900000), Decimal(1350000), "INR", False),
        # Org #3
        (3, "CNC Production Lead", 2, Decimal(1100000), Decimal(1600000), "INR", False),
        (3, "Embedded Systems Architect", 1, Decimal(2600000), Decimal(3500000), "INR", True),
        # Org #4
        (4, "Platform Backend Engineer", 4, Decimal(1800000), Decimal(2800000), "INR", False),
        (4, "Product Data Analyst", 2, Decimal(1400000), Decimal(2100000), "INR", False),
        # Org #5
        (5, "Omnichannel Category Manager", 1, Decimal(1600000), Decimal(2400000), "INR", True),
        (5, "Store Workforce Planner", 3, Decimal(750000), Decimal(1100000), "INR", False),
    ]

    consultant_agencies = [
        "Northbridge Talent Partners",
        "Apex Executive Search",
        "Horizon Staffing Group",
    ]

    role_summaries = [
        "Full-stack software engineer with 6 years building Python, PostgreSQL, and distributed APIs.",
        "Supply chain and procurement specialist focused on FMCG distribution and ERP optimisation.",
        "Data analyst experienced in SQL warehousing, demand forecasting, and executive BI dashboards.",
        "Risk and compliance professional skilled in BFSI controls, audits, and regulatory reporting.",
        "Industrial operations lead with Lean Six Sigma certification and multi-site team management.",
        "Category and retail growth manager with strong P&L ownership across digital and store channels.",
        "Embedded firmware architect delivering low-power STM32 and industrial IoT platforms.",
        "HR and workforce planner specialising in shift forecasting, recruitment funnels, and SLA tracking.",
        "Cloud backend developer proficient in FastAPI, Docker, Kubernetes, and observability tooling.",
        "Regional B2B sales manager with a proven record expanding distributor networks across North India.",
    ]

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            # TRUNCATE resets identities cleanly; wallet_ledger trigger only guards UPDATE/DELETE.
            cur.execute(
                """
                TRUNCATE TABLE
                    dw_fact_application,
                    dw_dim_status,
                    dw_dim_organisation,
                    audit_event,
                    notification_log,
                    offer_record,
                    interview_schedule,
                    consultant_engagement,
                    wallet_ledger,
                    user_block,
                    application,
                    candidate_profile,
                    job_requirement,
                    employer_organisation
                RESTART IDENTITY CASCADE;
                """
            )

            # 1. Seed 5 Employer Organisations (MOD-01)
            org_ids: list[int] = []
            for idx, (company_name, industry) in enumerate(organisations):
                cur.execute(
                    """
                    INSERT INTO employer_organisation (company_name, industry, created_at)
                    VALUES (%s, %s, %s)
                    RETURNING id;
                    """,
                    (company_name, industry, now - timedelta(days=120 - idx * 10)),
                )
                org_ids.append(cur.fetchone()[0])

            # 2. Seed 10 Job Requirements (MOD-02; BR-03 & BR-04)
            job_ids: list[int] = []
            consultant_job_ids: list[int] = []
            for idx, (org_id, title, positions, min_sal, max_sal, currency, open_consultants) in enumerate(job_specs):
                cur.execute(
                    """
                    INSERT INTO job_requirement (
                        employer_organisation_id,
                        title,
                        open_positions,
                        min_salary,
                        max_salary,
                        currency_code,
                        is_open_to_consultants,
                        created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id;
                    """,
                    (
                        org_id,
                        title,
                        positions,
                        min_sal,
                        max_sal,
                        currency,
                        open_consultants,
                        now - timedelta(days=60 - idx * 3),
                    ),
                )
                job_id = cur.fetchone()[0]
                job_ids.append(job_id)
                if open_consultants:
                    consultant_job_ids.append(job_id)

            # 3. Seed 20 Candidate Profiles (MOD-03)
            candidate_ids: list[int] = []
            candidate_emails: list[str] = []
            used_emails: set[str] = set()
            for idx in range(20):
                full_name = fake.name()
                base_slug = full_name.lower().replace(" ", ".").replace("'", "")
                email = f"{base_slug}.{idx + 1}@example.in"
                while email in used_emails:
                    email = f"candidate.{idx + 1}.{fake.user_name()}@example.in"
                used_emails.add(email)
                summary = role_summaries[idx % len(role_summaries)]
                cur.execute(
                    """
                    INSERT INTO candidate_profile (full_name, email, summary, created_at)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id;
                    """,
                    (full_name, email, summary, now - timedelta(days=90 - idx * 2)),
                )
                candidate_ids.append(cur.fetchone()[0])
                candidate_emails.append(email)

            # 4. Seed 30 Applications across all 6 status codes (5 per status, unique pairs)
            application_ids_by_status: dict[str, list[int]] = {s: [] for s in STATUS_CODES}
            created_pairs: set[tuple[int, int]] = set()
            for app_idx in range(30):
                job_id = job_ids[app_idx % len(job_ids)]
                candidate_offset = (app_idx + (app_idx // len(job_ids)) * 3) % len(candidate_ids)
                candidate_id = candidate_ids[candidate_offset]
                while (job_id, candidate_id) in created_pairs:
                    candidate_offset = (candidate_offset + 1) % len(candidate_ids)
                    candidate_id = candidate_ids[candidate_offset]
                created_pairs.add((job_id, candidate_id))

                status_code = STATUS_CODES[app_idx % len(STATUS_CODES)]
                applied_at = now - timedelta(days=45 - app_idx)
                cur.execute(
                    """
                    INSERT INTO application (job_id, candidate_id, status_code, applied_at)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id;
                    """,
                    (job_id, candidate_id, status_code, applied_at),
                )
                application_ids_by_status[status_code].append(cur.fetchone()[0])

            # 5. Seed User Blocks (MOD-05 / BR-05)
            # Candidates 3, 7, and 12 block organisation #1 (Chadha Traders Pvt. Ltd.).
            # Candidate 5 blocks organisation #2.
            blocks = [
                (candidate_ids[2], org_ids[0]),
                (candidate_ids[6], org_ids[0]),
                (candidate_ids[11], org_ids[0]),
                (candidate_ids[4], org_ids[1]),
            ]
            for blocker_id, blocked_org_id in blocks:
                cur.execute(
                    """
                    INSERT INTO user_block (blocker_candidate_id, blocked_organisation_id, created_at)
                    VALUES (%s, %s, %s);
                    """,
                    (blocker_id, blocked_org_id, now - timedelta(days=12)),
                )

            # 6. Seed Consultant Engagements for consultant-open jobs (MOD-06 / BR-04)
            for idx, job_id in enumerate(consultant_job_ids):
                agency = consultant_agencies[idx % len(consultant_agencies)]
                cur.execute(
                    """
                    INSERT INTO consultant_engagement (job_id, consultant_agency, commission_pct, assigned_at)
                    VALUES (%s, %s, %s, %s);
                    """,
                    (job_id, agency, Decimal("8.33"), now - timedelta(days=30 - idx * 4)),
                )

            # 7. Seed Interview Schedules & Offers (MOD-07)
            for app_id in application_ids_by_status["INTERVIEWED"]:
                cur.execute(
                    """
                    INSERT INTO interview_schedule (application_id, round_name, interviewer, scheduled_at, outcome)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (app_id, "Technical & Domain Panel", fake.name(), now + timedelta(days=2), "PENDING"),
                )

            for idx, app_id in enumerate(application_ids_by_status["OFFERED"] + application_ids_by_status["JOINED"]):
                offer_status = "ACCEPTED" if idx >= len(application_ids_by_status["OFFERED"]) else "EXTENDED"
                cur.execute(
                    """
                    INSERT INTO offer_record (application_id, offered_salary, currency_code, offer_status, extended_at)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (
                        app_id,
                        Decimal(1200000 + idx * 150000),
                        "INR",
                        offer_status,
                        now - timedelta(days=10 - idx),
                    ),
                )

            # 8. Seed Append-Only Wallet Ledger entries (MOD-08 / BR-11)
            ledger_rows = [
                (org_ids[0], Decimal("50000.00"), "CREDIT", "Initial demand publishing wallet deposit"),
                (org_ids[0], Decimal("-4500.00"), "DEBIT", "Job listing activation fee: Regional Sales Manager"),
                (org_ids[1], Decimal("120000.00"), "CREDIT", "Enterprise quarterly credit top-up"),
                (org_ids[2], Decimal("75000.00"), "CREDIT", "Onboarding wallet credit"),
                (org_ids[3], Decimal("95000.00"), "CREDIT", "SaaS hiring campaign credit allocation"),
                (org_ids[3], Decimal("-12000.00"), "DEBIT", "Featured candidate outreach bundle"),
                (org_ids[4], Decimal("40000.00"), "CREDIT", "Retail seasonal hiring deposit"),
                (org_ids[4], Decimal("2500.00"), "REFUND", "Duplicate listing charge reversal"),
            ]
            for idx, (org_id, amount, txn_type, description) in enumerate(ledger_rows):
                cur.execute(
                    """
                    INSERT INTO wallet_ledger (organisation_id, amount, txn_type, description, created_at)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (org_id, amount, txn_type, description, now - timedelta(days=35 - idx * 3)),
                )

            # 9. Seed Notifications (MOD-09) & Audit Events (MOD-10)
            for idx in range(5):
                cur.execute(
                    """
                    INSERT INTO notification_log (recipient_email, channel, subject, sent_at)
                    VALUES (%s, %s, %s, %s);
                    """,
                    (
                        candidate_emails[idx],
                        "EMAIL",
                        f"Application status update from Talentra (#{idx + 1})",
                        now - timedelta(days=5 - idx),
                    ),
                )

            audit_entries = [
                ("MOD-01", "employer_organisation", org_ids[0], "ORG_REGISTERED", "Registered Chadha Traders Pvt. Ltd."),
                ("MOD-02", "job_requirement", consultant_job_ids[0], "BR-04_ENABLED", "Job marked open to external consultants."),
                ("MOD-05", "user_block", 1, "BR-05_BLOCK_CREATED", "Candidate blocked employer organisation #1."),
                ("MOD-08", "wallet_ledger", 1, "BR-11_LEDGER_APPEND", "Initial immutable wallet credit recorded."),
                ("MOD-11", "dw_fact_application", None, "DW_REFRESH", "Refreshed analytics star schema fact table."),
            ]
            for module_code, entity_name, entity_id, action_type, details in audit_entries:
                cur.execute(
                    """
                    INSERT INTO audit_event (module_code, entity_name, entity_id, action_type, details)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (module_code, entity_name, entity_id, action_type, details),
                )

            # 10. Populate MOD-11 star schema dimensions and dw_fact_application from application
            cur.execute("SELECT refresh_dw_fact_application();")

            # Print concise summary counts
            summary_queries = {
                "employer_organisation": "SELECT COUNT(*) FROM employer_organisation;",
                "job_requirement": "SELECT COUNT(*) FROM job_requirement;",
                "consultant_open_jobs": "SELECT COUNT(*) FROM job_requirement WHERE is_open_to_consultants = TRUE;",
                "org_1_jobs": "SELECT COUNT(*) FROM job_requirement WHERE employer_organisation_id = 1;",
                "candidate_profile": "SELECT COUNT(*) FROM candidate_profile;",
                "application": "SELECT COUNT(*) FROM application;",
                "user_block": "SELECT COUNT(*) FROM user_block;",
                "wallet_ledger": "SELECT COUNT(*) FROM wallet_ledger;",
                "dw_fact_application_rows": "SELECT COUNT(*) FROM dw_fact_application;",
                "dw_fact_total_applications": "SELECT COALESCE(SUM(application_count), 0) FROM dw_fact_application;",
            }
            print("Talentra database seeded successfully:")
            for label, query in summary_queries.items():
                cur.execute(query)
                print(f"  - {label}: {cur.fetchone()[0]}")
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        seed_database()
    except psycopg2.Error as exc:
        print(f"Database error while seeding Talentra: {exc}", file=sys.stderr)
        sys.exit(1)
