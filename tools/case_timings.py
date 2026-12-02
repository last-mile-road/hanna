"""Capture-to-HANNA-number timings, per form (capture) or per case.

    python tools/case_timings.py
    python tools/case_timings.py --per-case
    python tools/case_timings.py --csv /tmp/case_timings.csv

extraction_seconds = last run finished - capture submitted
review_seconds     = last review finished - last run finished
total_seconds      = HANNA number issued - capture submitted
total_to_review    = last review finished - capture submitted (works without a number)
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from core.db import connect

CAPTURE_COLUMNS = [
    "capture_id", "case_id", "submitted_at", "extraction_finished_at",
    "review_finished_at", "hanna_number", "hanna_number_at", "total_seconds",
    "extraction_seconds", "review_seconds", "total_to_review_seconds",
]
CASE_COLUMNS = [
    "case_id", "submitted_at", "extraction_finished_at", "review_finished_at",
    "hanna_number", "hanna_number_at", "total_seconds", "extraction_seconds",
    "review_seconds", "total_to_review_seconds",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-case", action="store_true",
                    help="one row per case instead of one per capture")
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--limit", type=int, default=100)
    args = ap.parse_args()

    view = "case_timings" if args.per_case else "capture_timings"
    columns = CASE_COLUMNS if args.per_case else CAPTURE_COLUMNS
    with connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT {', '.join(columns)} FROM {view} "
                "ORDER BY submitted_at DESC LIMIT :limit"
            ),
            {"limit": args.limit},
        ).mappings().all()

    if args.csv:
        with args.csv.open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(columns)
            for row in rows:
                writer.writerow([row[column] for column in columns])
        print(f"wrote {len(rows)} rows to {args.csv}")
        return

    for row in rows:
        print(
            f"{row[columns[0]]}  submit={row['submitted_at']}  "
            f"number={row['hanna_number'] or '-'}  "
            f"total={row['total_seconds']}s  "
            f"extract={row['extraction_seconds']}s  "
            f"review={row['review_seconds']}s  "
            f"to_review={row['total_to_review_seconds']}s"
        )


if __name__ == "__main__":
    main()
