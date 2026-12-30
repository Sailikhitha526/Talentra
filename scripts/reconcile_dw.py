"""Reconcile dw_fact_application against transactional source tables (Step 30, MOD-11)."""

from __future__ import annotations

import os
import sys

import psycopg2


def get_connection() -> psycopg2.extensions.connection:
    kwargs: dict[str, str] = {"dbname": os.getenv("PGDATABASE", "talentra")}
    for env_key, kw in (("PGUSER", "user"), ("PGHOST", "host"), ("PGPORT", "port")):
        val = os.getenv(env_key)
        if val:
            kwargs[kw] = val
    return psycopg2.connect(**kwargs)


def reconcile() -> list[tuple]:
    """Return any mismatches between source application counts and dw_fact_application."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH src AS (
                    SELECT
                        jr.employer_organisation_id,
                        a.status_code,
                        COUNT(*)::INTEGER AS src_count
                    FROM application a
                    INNER JOIN job_requirement jr ON jr.id = a.job_id
                    GROUP BY jr.employer_organisation_id, a.status_code
                ),
                mart AS (
                    SELECT
                        employer_organisation_id,
                        status_code,
                        application_count AS mart_count
                    FROM dw_fact_application
                )
                SELECT
                    COALESCE(src.employer_organisation_id, mart.employer_organisation_id) AS org_id,
                    COALESCE(src.status_code, mart.status_code) AS status_code,
                    COALESCE(src.src_count, 0) AS src_count,
                    COALESCE(mart.mart_count, 0) AS mart_count
                FROM src
                FULL OUTER JOIN mart
                    ON src.employer_organisation_id = mart.employer_organisation_id
                   AND src.status_code = mart.status_code
                WHERE COALESCE(src.src_count, 0) <> COALESCE(mart.mart_count, 0)
                ORDER BY org_id, status_code;
                """
            )
            return cur.fetchall()
    finally:
        conn.close()


def main() -> None:
    mismatches = reconcile()
    if mismatches:
        print(f"DW RECONCILIATION FAILED: {len(mismatches)} mismatch(es): {mismatches}", file=sys.stderr)
        sys.exit(1)
    print("OK: dw_fact_application reconciles 100% with application source table.")


if __name__ == "__main__":
    main()
