"""Run all known cards through the single Modal box in quick succession.

Every card goes through the whole pipeline: 9B for the VLM blocks, MinerU for
the tables, tick strips and the card number on the same box. The script starts
one `run_card` process per card, optionally staggered, and records wall time,
accuracy and the per-block latency lines.

    python benchmarks/full_extract_box.py
    python benchmarks/full_extract_box.py --stagger 2 --forms form16,form19

The box must be warm. The script checks nothing about the box; run `/warm` and
`/ready` first. It writes to the normal run ledger.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FORMS = "form16,form19,form21,form22,form23,form25,form30"


def parse_accuracy(output: str) -> float | None:
    match = re.search(r'"accuracy":\s*([0-9.]+)', output)
    return float(match.group(1)) if match else None


def parse_run_id(output: str) -> str | None:
    match = re.search(r'"run_id":\s*"([^"]+)"', output)
    return match.group(1) if match else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forms", default=DEFAULT_FORMS)
    ap.add_argument("--purpose", default="full-extract-box")
    ap.add_argument("--stagger", type=float, default=0.0,
                    help="seconds between launches; 0 starts all at once")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--out", default=str(ROOT / "output" / "full_extract_box.json"))
    args = ap.parse_args()

    forms = [item.strip() for item in args.forms.split(",") if item.strip()]
    env = dict(os.environ)
    # The box is the reader. An empty local base is deliberate: .env sets it
    # for local development, and a non-empty value would bypass the box.
    env["MINERU_LOCAL_BASE"] = ""

    started = time.monotonic()
    jobs: list[dict] = []
    for form in forms:
        command = [
            sys.executable, "tools/run_card.py",
            "--form", form,
            "--routing",
            "--routing-file", "routing-box.yaml",
            "--purpose", args.purpose,
        ]
        proc = subprocess.Popen(
            command, cwd=str(ROOT), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        jobs.append({"form": form, "proc": proc, "start": time.monotonic()})
        print(f"started {form} pid={proc.pid}")
        if args.stagger:
            time.sleep(args.stagger)

    results: list[dict] = []
    for job in jobs:
        proc = job["proc"]
        try:
            output, _ = proc.communicate(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            output, _ = proc.communicate()
            results.append({
                "form": job["form"],
                "status": "timeout",
                "wall_s": round(time.monotonic() - job["start"], 2),
                "accuracy": None,
                "run_id": None,
                "output_tail": output[-4000:],
            })
            print(f"{job['form']:8s} timeout")
            continue
        wall = round(time.monotonic() - job["start"], 2)
        block_lines = [
            line for line in output.splitlines()
            if re.match(r"^\S+\s+(done|partial|failed|empty)\s+\d+/\d+", line)
        ]
        results.append({
            "form": job["form"],
            "status": "done" if proc.returncode == 0 else f"exit {proc.returncode}",
            "wall_s": wall,
            "accuracy": parse_accuracy(output),
            "run_id": parse_run_id(output),
            "blocks": block_lines,
            "output_tail": output[-2000:] if proc.returncode != 0 else "",
        })
        print(f"{job['form']:8s} {results[-1]['status']:8s} "
              f"{results[-1]['accuracy']} {wall:6.1f}s")

    total = round(time.monotonic() - started, 2)
    done = [row for row in results if row["accuracy"] is not None]
    summary = {
        "forms": len(forms),
        "done": len(done),
        "total_wall_s": total,
        "mean_wall_s": round(sum(row["wall_s"] for row in results) / len(results), 2)
        if results else None,
        "max_wall_s": max((row["wall_s"] for row in results), default=None),
        "mean_accuracy": round(sum(row["accuracy"] for row in done) / len(done), 4)
        if done else None,
        "stagger_s": args.stagger,
    }
    print("\nSUMMARY", json.dumps(summary, indent=2))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "results": results}, indent=2,
                              ensure_ascii=False))
    print(f"written: {out}")


if __name__ == "__main__":
    main()
