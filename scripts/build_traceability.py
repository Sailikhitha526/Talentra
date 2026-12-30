"""Generate docs/traceability_matrix.md from docs/artifact_registry.json (Step 34).

Verifies zero orphan requirements (every REQ has story, entities, rules, tests,
code files, and KPIs) and verifies that all referenced code files exist on disk.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "docs" / "artifact_registry.json"
OUTPUT_PATH = ROOT / "docs" / "traceability_matrix.md"


def build_matrix() -> tuple[str, list[str]]:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []

    lines = [
        "# Talentra Traceability Matrix (Auto-Generated)",
        "",
        "Generated from [artifact_registry.json](artifact_registry.json) by `scripts/build_traceability.py`.",
        "One ID thread links `REQ → US → ENT → BR/DR/NFR → TC → Code → KPI`.",
        "",
        "| REQ | Story | Entities | Rules / NFRs | Test IDs | Code Artifacts | KPIs |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    required_keys = ("req_id", "story_id", "entities", "rules", "tests", "code", "kpis")
    for item in registry.get("items", []):
        for key in required_keys:
            if not item.get(key):
                errors.append(f"{item.get('req_id', 'UNKNOWN')} missing non-empty '{key}'.")
        for rel_path in item.get("code", []):
            if not (ROOT / rel_path).exists():
                errors.append(f"{item.get('req_id')} references missing code file: {rel_path}")

        lines.append(
            f"| `{item['req_id']}` | `{item['story_id']}` | "
            f"{', '.join(f'`{e}`' for e in item['entities'])} | "
            f"{', '.join(f'`{r}`' for r in item['rules'])} | "
            f"{', '.join(f'`{t}`' for t in item['tests'])} | "
            f"{', '.join(f'`{c}`' for c in item['code'])} | "
            f"{', '.join(f'`{k}`' for k in item['kpis'])} |"
        )

    lines.append("")
    return "\n".join(lines), errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or validate traceability matrix.")
    parser.add_argument("--check", action="store_true", help="Fail on orphan links or file drift.")
    args = parser.parse_args()

    markdown, errors = build_matrix()
    if errors:
        for err in errors:
            print(f"TRACEABILITY ERROR: {err}", file=sys.stderr)
        sys.exit(1)

    if args.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text(encoding="utf-8") != markdown:
            print("Traceability matrix is out of date. Run scripts/build_traceability.py.", file=sys.stderr)
            sys.exit(1)
        print("OK: traceability matrix is valid and up to date (0 orphans).")
        return

    OUTPUT_PATH.write_text(markdown, encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} cleanly (0 errors).")


if __name__ == "__main__":
    main()
