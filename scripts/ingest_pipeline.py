"""Validate-Transform-Load ingestion pipeline with quarantine & reconciliation (Step 25).

Supports loading JSONL batches into `candidate_profile` or `job_requirement`.
Every rejected record is written to `ingestion_quarantine` with a reason code.
Enforces: source_count == loaded_count + quarantined_count.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import psycopg2
import psycopg2.errors

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def get_connection() -> psycopg2.extensions.connection:
    kwargs: dict[str, str] = {"dbname": os.getenv("PGDATABASE", "talentra")}
    for env_key, kw in (("PGUSER", "user"), ("PGHOST", "host"), ("PGPORT", "port")):
        val = os.getenv(env_key)
        if val:
            kwargs[kw] = val
    return psycopg2.connect(**kwargs)


def validate_candidate(row: dict[str, Any]) -> tuple[bool, str, str]:
    for field in ("full_name", "email", "summary"):
        val = row.get(field)
        if not isinstance(val, str) or not val.strip():
            return False, "MISSING_FIELD", f"Required field '{field}' is missing or blank."
    email = row["email"].strip().lower()
    if not EMAIL_RE.match(email):
        return False, "INVALID_EMAIL", f"Email '{email}' does not match basic format."
    return True, "", ""


def validate_job(row: dict[str, Any], valid_org_ids: set[int]) -> tuple[bool, str, str]:
    for field in ("employer_organisation_id", "title", "open_positions", "min_salary", "max_salary"):
        if field not in row or row[field] is None:
            return False, "MISSING_FIELD", f"Required field '{field}' is missing."
    if not isinstance(row["title"], str) or not row["title"].strip():
        return False, "MISSING_FIELD", "Job title must be a non-empty string."
    org_id = row["employer_organisation_id"]
    if not isinstance(org_id, int) or org_id not in valid_org_ids:
        return False, "UNKNOWN_ORG_FK", f"employer_organisation_id={org_id} does not exist."
    positions = row["open_positions"]
    if not isinstance(positions, int) or positions <= 0:
        return False, "INVALID_POSITIONS", f"open_positions={positions} must be > 0."
    min_sal = row["min_salary"]
    max_sal = row["max_salary"]
    if not isinstance(min_sal, (int, float)) or not isinstance(max_sal, (int, float)):
        return False, "INVALID_SALARY_RANGE", "Salary values must be numeric."
    if min_sal < 0 or max_sal < min_sal:
        return False, "INVALID_SALARY_RANGE", f"Invalid salary range: {min_sal}..{max_sal}."
    return True, "", ""


def ingest_jsonl(target_table: str, input_path: Path, source_name: str | None = None) -> dict[str, int]:
    if target_table not in ("candidate_profile", "job_requirement"):
        raise ValueError(f"Unsupported target_table: {target_table}")

    source_label = source_name or input_path.name
    raw_lines = [line for line in input_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    source_count = len(raw_lines)
    loaded_count = 0
    quarantined_count = 0

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ingestion_run (source_name, target_table, source_count, status)
                VALUES (%s, %s, %s, 'RUNNING')
                RETURNING id;
                """,
                (source_label, target_table, source_count),
            )
            run_id = cur.fetchone()[0]

            valid_org_ids: set[int] = set()
            if target_table == "job_requirement":
                cur.execute("SELECT id FROM employer_organisation;")
                valid_org_ids = {r[0] for r in cur.fetchall()}

            for row_number, line in enumerate(raw_lines, start=1):
                try:
                    payload = json.loads(line)
                    if not isinstance(payload, dict):
                        raise TypeError("JSON line must be an object.")
                except (ValueError, TypeError) as exc:
                    cur.execute(
                        """
                        INSERT INTO ingestion_quarantine
                            (run_id, target_table, row_number, reason_code, reason_detail, raw_payload)
                        VALUES (%s, %s, %s, %s, %s, %s::jsonb);
                        """,
                        (run_id, target_table, row_number, "MALFORMED_JSON", str(exc), json.dumps({"raw": line})),
                    )
                    quarantined_count += 1
                    continue

                if target_table == "candidate_profile":
                    ok, code, detail = validate_candidate(payload)
                else:
                    ok, code, detail = validate_job(payload, valid_org_ids)

                if not ok:
                    cur.execute(
                        """
                        INSERT INTO ingestion_quarantine
                            (run_id, target_table, row_number, reason_code, reason_detail, raw_payload)
                        VALUES (%s, %s, %s, %s, %s, %s::jsonb);
                        """,
                        (run_id, target_table, row_number, code, detail, json.dumps(payload)),
                    )
                    quarantined_count += 1
                    continue

                cur.execute("SAVEPOINT ingest_row;")
                try:
                    if target_table == "candidate_profile":
                        cur.execute(
                            """
                            INSERT INTO candidate_profile (full_name, email, summary)
                            VALUES (%s, %s, %s);
                            """,
                            (
                                payload["full_name"].strip(),
                                payload["email"].strip().lower(),
                                payload["summary"].strip(),
                            ),
                        )
                    else:
                        cur.execute(
                            """
                            INSERT INTO job_requirement (
                                employer_organisation_id, title, open_positions,
                                min_salary, max_salary, currency_code, is_open_to_consultants
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s);
                            """,
                            (
                                payload["employer_organisation_id"],
                                payload["title"].strip(),
                                payload["open_positions"],
                                payload["min_salary"],
                                payload["max_salary"],
                                str(payload.get("currency_code", "INR")).upper()[:3],
                                bool(payload.get("is_open_to_consultants", False)),
                            ),
                        )
                    cur.execute("RELEASE SAVEPOINT ingest_row;")
                    loaded_count += 1
                except psycopg2.errors.UniqueViolation as exc:
                    cur.execute("ROLLBACK TO SAVEPOINT ingest_row;")
                    cur.execute(
                        """
                        INSERT INTO ingestion_quarantine
                            (run_id, target_table, row_number, reason_code, reason_detail, raw_payload)
                        VALUES (%s, %s, %s, 'DUPLICATE_KEY', %s, %s::jsonb);
                        """,
                        (run_id, target_table, row_number, str(exc).splitlines()[0], json.dumps(payload)),
                    )
                    quarantined_count += 1

            cur.execute(
                """
                UPDATE ingestion_run
                SET loaded_count = %s,
                    quarantined_count = %s,
                    status = 'COMPLETED',
                    finished_at = NOW()
                WHERE id = %s;
                """,
                (loaded_count, quarantined_count, run_id),
            )

        if source_count != loaded_count + quarantined_count:
            raise RuntimeError(
                f"Reconciliation failed: source={source_count}, loaded={loaded_count}, quarantined={quarantined_count}"
            )

        return {
            "run_id": run_id,
            "source_count": source_count,
            "loaded_count": loaded_count,
            "quarantined_count": quarantined_count,
        }
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Talentra quarantine-first JSONL ingestion pipeline.")
    parser.add_argument("--table", required=True, choices=("candidate_profile", "job_requirement"))
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()

    try:
        report = ingest_jsonl(args.table, args.input)
        print(f"Ingestion reconciled OK ({args.table}): {report}")
    except (psycopg2.Error, OSError, ValueError, RuntimeError) as exc:
        print(f"Ingestion failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
