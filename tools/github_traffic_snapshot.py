#!/usr/bin/env python3
"""Snapshot GitHub repository traffic into versioned CSV and JSON files.

GitHub keeps only 14 days of traffic. This script fetches the four traffic
endpoints and upserts daily views/clones, plus a dated snapshot of referrers and
paths. It is designed to run from a scheduled GitHub Action.

Environment:
  GITHUB_REPOSITORY  owner/repo, set by Actions
  GITHUB_TOKEN       default Actions token
  TRAFFIC_TOKEN      optional classic PAT with repo scope; preferred if set
  TRAFFIC_OUT        output directory, default metrics/github-traffic
"""

import csv
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "last-mile-road/hanna")
TOKEN = os.environ.get("TRAFFIC_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUT = Path(os.environ.get("TRAFFIC_OUT", "metrics/github-traffic"))
RAW = OUT / "raw"
API = "https://api.github.com"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")

README = """# GitHub traffic snapshots

Weekly snapshots of the GitHub traffic API for `last-mile-road/hanna`.

GitHub only exposes the last 14 days, so the schedule must run at least weekly.
Views and clones are upserted by date. Referrers and paths are dated snapshots of
the current 14-day window.

| File | Columns |
|---|---|
| `views.csv` | `date, views, uniques` |
| `clones.csv` | `date, clones, uniques` |
| `referrers.csv` | `snapshot_date, referrer, count, uniques` |
| `paths.csv` | `snapshot_date, path, title, count, uniques` |
| `raw/YYYY-MM-DD.json` | the four full API responses |

`uniques` is GitHub's approximate unique count. This data is aggregate; it does
not identify visitors or show geography.
"""


def api(path):
    req = urllib.request.Request(
        f"{API}/repos/{REPO}{path}",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "hanna-traffic-snapshot",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        print(f"{path}: HTTP {exc.code} {detail}", file=sys.stderr)
        raise


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def upsert(path, rows, key, fields):
    existing = {row[key]: row for row in read_csv(path)}
    for row in rows:
        existing[row[key]] = row
    write_csv(path, [existing[k] for k in sorted(existing)], fields)


def snapshot(path, rows, fields):
    existing = [
        row for row in read_csv(path) if row["snapshot_date"] != TODAY
    ]
    existing.extend(rows)
    write_csv(path, existing, fields)


def main():
    if not TOKEN:
        sys.exit("TRAFFIC_TOKEN or GITHUB_TOKEN is required")

    views = api("/traffic/views")
    clones = api("/traffic/clones")
    referrers = api("/traffic/popular/referrers")
    paths = api("/traffic/popular/paths")

    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / f"{TODAY}.json").write_text(
        json.dumps(
            {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "repository": REPO,
                "views": views,
                "clones": clones,
                "referrers": referrers,
                "paths": paths,
            },
            indent=2,
        )
        + "\n"
    )

    upsert(
        OUT / "views.csv",
        [
            {
                "date": item["timestamp"][:10],
                "views": item["count"],
                "uniques": item["uniques"],
            }
            for item in views.get("views", [])
        ],
        "date",
        ["date", "views", "uniques"],
    )

    upsert(
        OUT / "clones.csv",
        [
            {
                "date": item["timestamp"][:10],
                "clones": item["count"],
                "uniques": item["uniques"],
            }
            for item in clones.get("clones", [])
        ],
        "date",
        ["date", "clones", "uniques"],
    )

    snapshot(
        OUT / "referrers.csv",
        [
            {
                "snapshot_date": TODAY,
                "referrer": item.get("referrer", ""),
                "count": item.get("count", 0),
                "uniques": item.get("uniques", 0),
            }
            for item in referrers
        ],
        ["snapshot_date", "referrer", "count", "uniques"],
    )

    snapshot(
        OUT / "paths.csv",
        [
            {
                "snapshot_date": TODAY,
                "path": item.get("path", ""),
                "title": item.get("title", ""),
                "count": item.get("count", 0),
                "uniques": item.get("uniques", 0),
            }
            for item in paths
        ],
        ["snapshot_date", "path", "title", "count", "uniques"],
    )

    (OUT / "README.md").write_text(README)
    print(f"wrote {OUT} for {TODAY}")


if __name__ == "__main__":
    main()
