"""Auto-generate docs/data_dictionary_v2.md directly from PostgreSQL (Steps 10, 19, 43).

Run `--check` to verify zero drift between the live database schema and the
committed data dictionary file.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg2

DICT_PATH = Path(__file__).resolve().parent.parent / "docs" / "data_dictionary_v2.md"

CLASSIFICATION_OVERRIDES: dict[tuple[str, str], str] = {
    ("candidate_profile", "full_name"): "Personal (PII)",
    ("candidate_profile", "email"): "Personal (PII)",
    ("candidate_profile", "summary"): "Personal (PII)",
    ("notification_log", "recipient_email"): "Personal (PII)",
    ("user_block", "blocker_candidate_id"): "Confidential",
    ("user_block", "blocked_organisation_id"): "Confidential",
    ("wallet_ledger", "amount"): "Confidential (Financial)",
    ("wallet_ledger", "txn_type"): "Confidential (Financial)",
    ("wallet_ledger", "description"): "Confidential (Financial)",
}


def get_connection() -> psycopg2.extensions.connection:
    kwargs: dict[str, str] = {"dbname": os.getenv("PGDATABASE", "talentra")}
    for env_key, kw in (("PGUSER", "user"), ("PGHOST", "host"), ("PGPORT", "port")):
        val = os.getenv(env_key)
        if val:
            kwargs[kw] = val
    return psycopg2.connect(**kwargs)


def render_markdown() -> str:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.table_name, obj_description(pgc.oid) AS table_comment
                FROM information_schema.tables c
                INNER JOIN pg_class pgc ON pgc.relname = c.table_name
                INNER JOIN pg_namespace pgn ON pgn.oid = pgc.relnamespace AND pgn.nspname = c.table_schema
                WHERE c.table_schema = 'public' AND c.table_type = 'BASE TABLE'
                ORDER BY c.table_name;
                """
            )
            tables = cur.fetchall()

            lines = [
                "# Talentra Data Dictionary v2 (Auto-Generated)",
                "",
                "Generated directly from PostgreSQL `information_schema` by `scripts/generate_data_dictionary.py`.",
                "Do not edit manually; run `python scripts/generate_data_dictionary.py --check` to verify zero drift.",
                "",
            ]

            for table_name, table_comment in tables:
                lines.append(f"## `{table_name}`")
                if table_comment:
                    lines.append(f"_{table_comment}_")
                lines.append("")
                lines.append("| Column | Type | Nullable | Default | Classification |")
                lines.append("| :--- | :--- | :---: | :--- | :--- |")

                cur.execute(
                    """
                    SELECT column_name, data_type, character_maximum_length, is_nullable, column_default
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = %s
                    ORDER BY ordinal_position;
                    """,
                    (table_name,),
                )
                for col_name, data_type, max_len, is_nullable, col_default in cur.fetchall():
                    dtype = f"{data_type}({max_len})" if max_len else data_type
                    default_disp = f"`{col_default}`" if col_default else "—"
                    classification = CLASSIFICATION_OVERRIDES.get((table_name, col_name), "Internal")
                    lines.append(f"| `{col_name}` | `{dtype}` | {is_nullable} | {default_disp} | {classification} |")
                lines.append("")

            return "\n".join(lines).rstrip() + "\n"
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate or verify docs/data_dictionary_v2.md.")
    parser.add_argument("--check", action="store_true", help="Fail if committed dictionary drifts from live DB.")
    args = parser.parse_args()

    rendered = render_markdown()
    if args.check:
        if not DICT_PATH.exists():
            print(f"Missing {DICT_PATH}. Run without --check to generate.", file=sys.stderr)
            sys.exit(1)
        existing = DICT_PATH.read_text(encoding="utf-8")
        if existing != rendered:
            print("Schema drift detected between PostgreSQL and docs/data_dictionary_v2.md!", file=sys.stderr)
            sys.exit(1)
        print("OK: zero drift between PostgreSQL and docs/data_dictionary_v2.md.")
        return

    DICT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DICT_PATH.write_text(rendered, encoding="utf-8")
    print(f"Wrote {DICT_PATH} ({len(rendered.splitlines())} lines).")


if __name__ == "__main__":
    main()
