"""Skewed & edge-case synthetic data generator for Talentra (Steps 13, 14, 23).

Generates deterministic JSONL batch files:
  - golden profile: small skewed batch including deliberate invalid rows to
    exercise Step 25 quarantine & reconciliation.
  - year1 profile: larger Pareto-skewed batch matching Step 13 funnel ratios.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from faker import Faker

STATUS_WEIGHTS = [
    ("APPLIED", 0.45),
    ("SHORTLISTED", 0.22),
    ("INTERVIEWED", 0.12),
    ("OFFERED", 0.06),
    ("JOINED", 0.04),
    ("REJECTED", 0.11),
]


def weighted_status(rng: random.Random) -> str:
    roll = rng.random()
    acc = 0.0
    for code, weight in STATUS_WEIGHTS:
        acc += weight
        if roll <= acc:
            return code
    return "APPLIED"


def generate_batch(out_dir: Path, profile: str, seed: int) -> dict[str, int]:
    fake = Faker("en_IN")
    Faker.seed(seed)
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    if profile == "golden":
        num_jobs = 8
        num_candidates = 10
        include_invalid = True
    else:
        num_jobs = 150
        num_candidates = 500
        include_invalid = False

    jobs_path = out_dir / f"jobs_{profile}.jsonl"
    candidates_path = out_dir / f"candidates_{profile}.jsonl"
    funnel_path = out_dir / f"funnel_preview_{profile}.json"

    jobs: list[dict[str, object]] = []
    # Pareto skew: org #1 and #2 receive ~55% of requisitions.
    org_choices = [1, 1, 2, 2, 3, 4, 5]
    for i in range(num_jobs):
        min_sal = rng.choice([600000, 900000, 1200000, 1800000, 2400000])
        max_sal = min_sal + rng.choice([300000, 500000, 800000])
        jobs.append(
            {
                "employer_organisation_id": rng.choice(org_choices),
                "title": f"{fake.job()} ({profile.upper()}-{i + 1})",
                "open_positions": rng.choice([1, 1, 2, 3, 5]),
                "min_salary": min_sal,
                "max_salary": max_sal,
                "currency_code": "INR",
                "is_open_to_consultants": rng.random() < 0.38,
            }
        )

    candidates: list[dict[str, object]] = []
    for i in range(num_candidates):
        name = fake.name()
        slug = name.lower().replace(" ", ".").replace("'", "")
        candidates.append(
            {
                "full_name": name,
                "email": f"{slug}.{profile}.{i + 1}@example.in",
                "summary": f"{fake.job()} experienced in enterprise operations and analytics.",
            }
        )

    if include_invalid:
        # Deliberate invalid rows for Step 25 quarantine proof
        jobs.extend(
            [
                {
                    "employer_organisation_id": 1,
                    "title": "Bad Salary Range Role",
                    "open_positions": 2,
                    "min_salary": 2000000,
                    "max_salary": 1000000,
                    "currency_code": "INR",
                    "is_open_to_consultants": False,
                },
                {
                    "employer_organisation_id": 1,
                    "title": "Zero Positions Role",
                    "open_positions": 0,
                    "min_salary": 500000,
                    "max_salary": 800000,
                    "currency_code": "INR",
                    "is_open_to_consultants": True,
                },
                {
                    "employer_organisation_id": 9999,
                    "title": "Unknown Org FK Role",
                    "open_positions": 1,
                    "min_salary": 600000,
                    "max_salary": 900000,
                    "currency_code": "INR",
                    "is_open_to_consultants": False,
                },
            ]
        )
        candidates.extend(
            [
                {
                    "full_name": "Invalid Email Candidate",
                    "email": "not-an-email",
                    "summary": "Should be quarantined with INVALID_EMAIL.",
                },
                {
                    "full_name": "",
                    "email": "missing.name@example.in",
                    "summary": "Should be quarantined with MISSING_FIELD.",
                },
            ]
        )

    # Emit expected skewed funnel distribution preview (Step 13)
    funnel_counts: dict[str, int] = {code: 0 for code, _ in STATUS_WEIGHTS}
    total_apps = 100 if profile == "golden" else 5000
    for _ in range(total_apps):
        funnel_counts[weighted_status(rng)] += 1

    with jobs_path.open("w", encoding="utf-8") as fh:
        for row in jobs:
            fh.write(json.dumps(row) + "\n")

    with candidates_path.open("w", encoding="utf-8") as fh:
        for row in candidates:
            fh.write(json.dumps(row) + "\n")

    funnel_path.write_text(json.dumps(funnel_counts, indent=2) + "\n", encoding="utf-8")

    return {
        "jobs_rows": len(jobs),
        "candidates_rows": len(candidates),
        "funnel_preview_total": total_apps,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate skewed Talentra data profiles.")
    parser.add_argument("--profile", choices=("golden", "year1"), default="golden")
    parser.add_argument("--out-dir", type=Path, default=Path("data/generated"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    stats = generate_batch(args.out_dir, args.profile, args.seed)
    print(f"Generated profile '{args.profile}' in {args.out_dir}: {stats}")


if __name__ == "__main__":
    main()
