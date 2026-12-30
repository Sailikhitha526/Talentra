"""Step 26 · Automated Data Quality & Analytics Mart Verification."""

from __future__ import annotations

from scripts.reconcile_dw import reconcile


def test_tc_dq_01_organisation_completeness_and_uniqueness(db_conn) -> None:
    """TC-DQ-01: Seeded organisations exist with unique non-null company names."""
    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*), COUNT(DISTINCT company_name) FROM employer_organisation;")
        total, distinct = cur.fetchone()
        assert total == 5
        assert distinct == total
        cur.execute("SELECT company_name FROM employer_organisation WHERE id = 1;")
        assert cur.fetchone()[0] == "Chadha Traders Pvt. Ltd."


def test_tc_dq_02_candidate_email_validity_and_uniqueness(db_conn) -> None:
    """TC-DQ-02: All candidate emails are unique, non-empty, and contain '@'."""
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*), COUNT(DISTINCT LOWER(email)),
                   COUNT(*) FILTER (WHERE email NOT LIKE '%_@_%._%')
            FROM candidate_profile;
            """
        )
        total, distinct_lower, invalid = cur.fetchone()
        assert total == 20
        assert distinct_lower == total
        assert invalid == 0


def test_tc_dq_03_audit_and_notification_tables_populated(db_conn) -> None:
    """TC-DQ-03: MOD-09 notification_log and MOD-10 audit_event hold seeded rows."""
    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM notification_log;")
        assert cur.fetchone()[0] >= 5
        cur.execute("SELECT COUNT(*) FROM audit_event;")
        assert cur.fetchone()[0] >= 5


def test_tc_dq_no_orphan_foreign_keys(db_conn) -> None:
    """Referential integrity sanity check across key child tables."""
    orphan_queries = [
        "SELECT COUNT(*) FROM job_requirement j LEFT JOIN employer_organisation o ON o.id = j.employer_organisation_id WHERE o.id IS NULL;",
        "SELECT COUNT(*) FROM application a LEFT JOIN job_requirement j ON j.id = a.job_id WHERE j.id IS NULL;",
        "SELECT COUNT(*) FROM application a LEFT JOIN candidate_profile c ON c.id = a.candidate_id WHERE c.id IS NULL;",
        "SELECT COUNT(*) FROM user_block u LEFT JOIN candidate_profile c ON c.id = u.blocker_candidate_id WHERE c.id IS NULL;",
        "SELECT COUNT(*) FROM wallet_ledger w LEFT JOIN employer_organisation o ON o.id = w.organisation_id WHERE o.id IS NULL;",
    ]
    with db_conn.cursor() as cur:
        for sql in orphan_queries:
            cur.execute(sql)
            assert cur.fetchone()[0] == 0, f"Orphan detected by: {sql}"


def test_tc_dw_01_fact_table_covers_all_statuses(db_conn) -> None:
    """TC-DW-01: dw_fact_application aggregates all 6 stages totaling 30 applications."""
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(DISTINCT status_code), COALESCE(SUM(application_count), 0)
            FROM dw_fact_application;
            """
        )
        statuses, total = cur.fetchone()
        assert statuses == 6
        assert total == 30


def test_tc_dw_02_fact_reconciles_with_source() -> None:
    """TC-DW-02: Zero drift between application source table and dw_fact_application."""
    assert reconcile() == []
