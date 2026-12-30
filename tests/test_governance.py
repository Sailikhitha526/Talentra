"""Steps 19, 34, 43 · Governance & Traceability Automated Checks."""

from __future__ import annotations

from scripts.build_traceability import OUTPUT_PATH, build_matrix


def test_traceability_matrix_zero_orphans_and_up_to_date() -> None:
    markdown, errors = build_matrix()
    assert errors == [], f"Traceability errors found: {errors}"
    assert OUTPUT_PATH.exists(), "docs/traceability_matrix.md missing"
    assert OUTPUT_PATH.read_text(encoding="utf-8") == markdown
