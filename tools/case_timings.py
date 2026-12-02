"""Capture-to-HANNA-number timings, from the case_timings view.

    python tools/case_timings.py
    python tools/case_timings.py --csv /tmp/case_timings.csv

The clock starts when the first capture row is admitted (the phone's submit) and
ends when the HANNA number is issued. Extraction seconds and review seconds are
also shown, so a cold Modal start is visible as extraction time.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from core.db import connect

COLUMNS = [
    "case_id", "submitted_at", "extraction_finished_at", "review_finished_at",
    "hanna_number", "hanna_number_at", "total_seconds", "extraction_seconds",
    "review_seconds",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--limit", type=int, default=100)
    args = ap.parse_args()

    with connect() as conn:
        rows = conn.execute(
            text(
                "SELECT case_id, submitted_at, extraction_finished_at, "
                "       review_finished_at, hanna_number, hanna_number_at, "
                "       total_seconds, extraction_seconds, review_seconds "
                "  FROM case_timings "
                " ORDER BY submitted_at DESC LIMIT :limit"
            ),
            {"limit": args.limit},
        ).mappings().all()

    if args.csv:
        with args.csv.open("w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLUMNS)
            for row in rows:
                writer.writerow([row[column] for column in COLUMNS])
        print(f"wrote {len(rows)} rows to {args.csv}")
        return

    for row in rows:
        print(
            f"{row['case_id']}  submit={row['submitted_at']}  "
            f"number={row['hanna_number'] or '-'}  "
            f"total={row['total_seconds']}s  "
            f"extract={row['extraction_seconds']}s  "
            f"review={row['review_seconds']}s"
        )


if __name__ == "__main__":
    main()
