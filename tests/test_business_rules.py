"""Steps 15, 20, 27 · Automated Business Rules, Constraints & State Machine Tests."""

from __future__ import annotations

import psycopg2.errors
import pytest

from scripts.generate_data_profile import generate_batch
from scripts.ingest_pipeline import ingest_jsonl


def test_tc_br03_recruiter_org_scoping(db_conn) -> None:
    """TC-BR03-01: Org #1 owns exactly 2 job requirements."""
    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM job_requirement WHERE employer_organisation_id = 1;")
        assert cur.fetchone()[0] == 2


def test_tc_br04_consultant_open_jobs(db_conn) -> None:
    """TC-BR04-01: Exactly 4 jobs are open to external consultants."""
    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM job_requirement WHERE is_open_to_consultants = TRUE;")
        assert cur.fetchone()[0] == 4


def test_tc_br05_not_exists_block_filter(db_conn) -> None:
    """TC-BR05-01: Org #1 sees 17 candidates (3 blocked out of 20)."""
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM candidate_profile c
            WHERE NOT EXISTS (
                SELECT 1 FROM user_block ub
                WHERE ub.blocker_candidate_id = c.id
                  AND ub.blocked_organisation_id = 1
            );
            """
        )
        assert cur.fetchone()[0] == 17


def test_tc_br11_wallet_ledger_rejects_update(db_conn) -> None:
    """TC-BR11-01: UPDATE on wallet_ledger must raise append-only trigger exception."""
    with db_conn.cursor() as cur, pytest.raises(
        psycopg2.errors.RaiseException,
        match="wallet_ledger is append-only; updates and deletes are not allowed",
    ):
        cur.execute("UPDATE wallet_ledger SET amount = 999 WHERE id = 1;")


def test_tc_br11_wallet_ledger_rejects_delete(db_conn) -> None:
    """TC-BR11-02: DELETE on wallet_ledger must raise append-only trigger exception."""
    with db_conn.cursor() as cur, pytest.raises(
        psycopg2.errors.RaiseException,
        match="wallet_ledger is append-only; updates and deletes are not allowed",
    ):
        cur.execute("DELETE FROM wallet_ledger WHERE id = 1;")


def test_tc_dr02_job_salary_and_positions_checks(db_conn) -> None:
    """TC-DR02-01: Negative/boundary CHECK constraints reject invalid job rows."""
    with db_conn.cursor() as cur:
        cur.execute("SAVEPOINT sp1;")
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute(
                """
                INSERT INTO job_requirement (employer_organisation_id, title, open_positions, min_salary, max_salary)
                VALUES (1, 'Invalid Positions', 0, 500000, 700000);
                """
            )
        cur.execute("ROLLBACK TO SAVEPOINT sp1;")
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute(
                """
                INSERT INTO job_requirement (employer_organisation_id, title, open_positions, min_salary, max_salary)
                VALUES (1, 'Inverted Salary', 1, 900000, 500000);
                """
            )


def test_tc_dr04_application_invalid_status_and_duplicate(db_conn) -> None:
    """TC-DR04-01: Invalid status_code rejected by CHECK; duplicate (job, candidate) rejected by UNIQUE."""
    with db_conn.cursor() as cur:
        cur.execute("SAVEPOINT sp_app;")
        with pytest.raises(psycopg2.errors.CheckViolation):
            cur.execute(
                "INSERT INTO application (job_id, candidate_id, status_code) VALUES (1, 19, 'HIRED_MAGIC');"
            )
        cur.execute("ROLLBACK TO SAVEPOINT sp_app;")
        cur.execute("SELECT job_id, candidate_id FROM application LIMIT 1;")
        existing_job, existing_cand = cur.fetchone()
        with pytest.raises(psycopg2.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO application (job_id, candidate_id, status_code) VALUES (%s, %s, 'APPLIED');",
                (existing_job, existing_cand),
            )


def test_tc_dr06_consultant_commission_bounds(db_conn) -> None:
    """TC-DR06-01: commission_pct must remain between 0 and 100."""
    with db_conn.cursor() as cur, pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute(
            """
            INSERT INTO consultant_engagement (job_id, consultant_agency, commission_pct)
            VALUES (1, 'Overpriced Agency', 150.00);
            """
        )


def test_tc_dr08_duplicate_offer_rejected(db_conn) -> None:
    """TC-DR08-01: One offer_record allowed per application_id."""
    with db_conn.cursor() as cur:
        cur.execute("SELECT application_id FROM offer_record LIMIT 1;")
        app_id = cur.fetchone()[0]
        with pytest.raises(psycopg2.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO offer_record (application_id, offered_salary) VALUES (%s, 1500000);",
                (app_id,),
            )


def test_tc_br12_application_legal_and_illegal_transitions(db_conn) -> None:
    """TC-BR12-01/02: Legal step succeeds; stage skip and post-terminal transitions fail."""
    with db_conn.cursor() as cur:
        cur.execute("SELECT id FROM application WHERE status_code = 'APPLIED' LIMIT 1;")
        applied_id = cur.fetchone()[0]

        # Negative: skip APPLIED -> JOINED
        cur.execute("SAVEPOINT sp_skip;")
        with pytest.raises(psycopg2.errors.RaiseException, match="Illegal application state transition"):
            cur.execute("UPDATE application SET status_code = 'JOINED' WHERE id = %s;", (applied_id,))
        cur.execute("ROLLBACK TO SAVEPOINT sp_skip;")

        # Positive: APPLIED -> SHORTLISTED -> INTERVIEWED -> OFFERED -> JOINED
        for next_state in ("SHORTLISTED", "INTERVIEWED", "OFFERED", "JOINED"):
            cur.execute("UPDATE application SET status_code = %s WHERE id = %s;", (next_state, applied_id))

        # Negative: post-terminal JOINED -> REJECTED
        cur.execute("SAVEPOINT sp_term;")
        with pytest.raises(psycopg2.errors.RaiseException, match="Illegal application state transition"):
            cur.execute("UPDATE application SET status_code = 'REJECTED' WHERE id = %s;", (applied_id,))
        cur.execute("ROLLBACK TO SAVEPOINT sp_term;")


def test_tc_ing_01_golden_ingestion_quarantine_and_reconcile(tmp_path, db_conn) -> None:
    """TC-ING-01: Mixed golden batch loads valid rows, quarantines invalid ones, and reconciles."""
    # Generate golden batch into pytest temp dir
    generate_batch(tmp_path, profile="golden", seed=99)
    jobs_file = tmp_path / "jobs_golden.jsonl"
    cand_file = tmp_path / "candidates_golden.jsonl"

    # Run ingestion directly (commits its own connection), then clean up inserted golden rows.
    job_report = ingest_jsonl("job_requirement", jobs_file, source_name="pytest_golden_jobs")
    cand_report = ingest_jsonl("candidate_profile", cand_file, source_name="pytest_golden_cands")
    try:
        assert job_report["source_count"] == job_report["loaded_count"] + job_report["quarantined_count"]
        assert job_report["loaded_count"] == 8
        assert job_report["quarantined_count"] == 3

        assert cand_report["source_count"] == cand_report["loaded_count"] + cand_report["quarantined_count"]
        assert cand_report["loaded_count"] == 10
        assert cand_report["quarantined_count"] == 2
    finally:
        with db_conn.cursor() as cur:
            cur.execute("DELETE FROM job_requirement WHERE title LIKE '%(GOLDEN-%';")
            cur.execute("DELETE FROM candidate_profile WHERE email LIKE '%.golden.%@example.in';")
            cur.execute("DELETE FROM ingestion_run WHERE source_name IN ('pytest_golden_jobs', 'pytest_golden_cands');")
        db_conn.commit()
