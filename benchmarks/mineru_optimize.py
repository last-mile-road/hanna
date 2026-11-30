"""MinerU optimisation harness: crop recipe, tier, table render and concurrency.

Stage 0 of the reader work. The question is not "does MinerU read a table" but
"which crop, tier and concurrency give the best cell accuracy per second, and
where does the reader stop scaling". The harness sends the same table crops to
the configured MinerU endpoint at 1, 2, 4 and 8 in flight, scores the parsed
cells against the country ground truth, and writes the latency and accuracy
evidence.

    # quick check, no network: build the crops and print the plan
    python benchmarks/mineru_optimize.py --dry-run

    # default run: 7 cards, def_exam + nerve, raw + 2x, standard, 1/2/4/8
    python benchmarks/mineru_optimize.py

    # full run: add the 1600 px long edge and the advanced tier
    python benchmarks/mineru_optimize.py \
        --variants raw,2x,long1600 --tiers standard,advanced --repeats 3

The endpoint is the same one the pipeline uses: `MINERU_URL` + `MINERU_KEY`, or
`MINERU_LOCAL_BASE` for a local `mineru-api`. The harness does not change
routing or write to the ledger.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import align, normalise, settings  # noqa: E402
from core.forms import Block, FormPack, load_form_pack  # noqa: E402
from core.readers import READERS, matrix, parse_markdown  # noqa: E402
from benchmark_harness import GroundTruth  # noqa: E402

DEFAULT_FORMS = "form16,form19,form21,form22,form23,form25,form30"
DEFAULT_BLOCKS = "def_exam,nerve_assessment"
DEFAULT_VARIANTS = "raw,2x"
DEFAULT_TIERS = "standard"
DEFAULT_CONCURRENCY = "1,2,4,8"


@dataclass
class Job:
    form: str
    block: Block
    variant: str
    tier: str
    repeat: int
    image_path: Path
    truth: dict[str, Any]
    concepts: dict[str, Any]


def _truth_path(form: str) -> Path | None:
    candidates = [
        settings.COUNTRY_DATA_DIR / "mozambique" / "ground_truth" / f"{form}.json",
        settings.COUNTRIES_DIR / "mozambique" / "ground_truth" / f"{form}.json",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def _variant(image, name: str):
    """One crop variant. Raw colour on purpose: MinerU wants the paper, not a
    thresholded image (the adaptive threshold makes it call a table a figure)."""
    if name == "raw":
        return image
    if name == "2x":
        return cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    if name == "long1600":
        height, width = image.shape[:2]
        scale = 1600 / max(height, width)
        if abs(scale - 1.0) < 0.01:
            return image
        return cv2.resize(image, None, fx=scale, fy=scale,
                          interpolation=cv2.INTER_CUBIC)
    if name == "pad":
        return cv2.copyMakeBorder(image, 24, 24, 24, 24,
                                  cv2.BORDER_CONSTANT, value=(255, 255, 255))
    raise ValueError(f"unknown crop variant {name!r}")


def _build_jobs(
    forms: list[str],
    blocks: list[str],
    variants: list[str],
    tiers: list[str],
    repeats: int,
    work: Path,
) -> tuple[list[Job], list[str]]:
    pack: FormPack = load_form_pack("mozambique")
    by_id = {block.id: block for block in pack.blocks}
    wanted = [by_id[name] for name in blocks if name in by_id]
    missing = [name for name in blocks if name not in by_id]
    template = settings.COUNTRIES_DIR / "mozambique" / "template.jpg"

    jobs: list[Job] = []
    problems: list[str] = []
    for form in forms:
        image_path = settings.IMAGES_DIR / f"{form}.jpg"
        truth_path = _truth_path(form)
        if not image_path.exists():
            problems.append(f"{form}: image missing at {image_path}")
            continue
        if truth_path is None:
            problems.append(f"{form}: ground truth missing")
            continue
        truth = GroundTruth.from_json(truth_path, settings.IMAGES_DIR).expected
        aligned = align.align_card(image_path, template)
        form_dir = work / form
        form_dir.mkdir(parents=True, exist_ok=True)
        for block in wanted:
            if not block.bbox:
                problems.append(f"{form}/{block.id}: no bbox")
                continue
            crop = align.crop_block(aligned.image, block.bbox)
            for variant in variants:
                image = _variant(crop, variant)
                path = form_dir / f"{block.id}__{variant}.jpg"
                align.save_jpeg(image, path)
                for tier in tiers:
                    for repeat in range(repeats):
                        jobs.append(Job(
                            form=form,
                            block=block,
                            variant=variant,
                            tier=tier,
                            repeat=repeat,
                            image_path=path,
                            truth=truth,
                            concepts=pack.concepts,
                        ))
    return jobs, problems + [f"block not in pack: {name}" for name in missing]


def _score(job: Job, markdown: str) -> tuple[dict[str, str], int, int, list[str]]:
    values = READERS[job.block.id](markdown)
    judged = 0
    correct = 0
    misses: list[str] = []
    for pair in job.block.pairs:
        expected = job.truth.get(pair.concept)
        if expected is None:
            continue
        result = normalise.compare(
            pair.value_type,
            values.get(pair.id),
            expected,
            job.concepts.get(pair.concept),
        )
        if result is None:
            continue
        judged += 1
        correct += int(result)
        if not result:
            misses.append(f"{pair.id}: {values.get(pair.id)!r} != {expected!r}")
    return values, judged, correct, misses


def _run_one(job: Job) -> dict[str, Any]:
    started = time.monotonic()
    try:
        payload, latency_ms = parse_markdown(job.image_path, job.tier)
        markdown = payload.get("markdown") or ""
        values, judged, correct, misses = _score(job, markdown)
        return {
            "form": job.form,
            "block": job.block.id,
            "variant": job.variant,
            "tier": job.tier,
            "repeat": job.repeat,
            "seconds": round(latency_ms / 1000, 3),
            "wall_seconds": round(time.monotonic() - started, 3),
            "chars": len(markdown),
            "table": bool(matrix(markdown)),
            "cells_parsed": len(values),
            "judged": judged,
            "correct": correct,
            "accuracy": round(correct / judged, 4) if judged else None,
            "misses": misses,
            "error": None,
            "parsed": values,
        }
    except Exception as exc:  # noqa: BLE001 - one failed crop must not stop the run
        return {
            "form": job.form,
            "block": job.block.id,
            "variant": job.variant,
            "tier": job.tier,
            "repeat": job.repeat,
            "seconds": round(time.monotonic() - started, 3),
            "wall_seconds": round(time.monotonic() - started, 3),
            "chars": 0,
            "table": False,
            "cells_parsed": 0,
            "judged": 0,
            "correct": 0,
            "accuracy": None,
            "misses": [],
            "error": f"{type(exc).__name__}: {exc}",
            "parsed": {},
        }


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    return round(ordered[index], 3)


def _summarise(rows: list[dict[str, Any]],
               config_wall: dict[tuple[str, str, int], float] | None = None
               ) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
    for row in rows:
        key = (row["variant"], row["tier"], row["concurrency"])
        groups.setdefault(key, []).append(row)
    config_wall = config_wall or {}
    summary: list[dict[str, Any]] = []
    for (variant, tier, concurrency), group in sorted(groups.items()):
        judged = sum(row["judged"] for row in group)
        correct = sum(row["correct"] for row in group)
        errors = [row for row in group if row["error"]]
        latencies = [row["seconds"] for row in group if not row["error"]]
        wall = config_wall.get((variant, tier, concurrency), max(
            (row["wall_seconds"] for row in group), default=0
        ))
        summary.append({
            "variant": variant,
            "tier": tier,
            "concurrency": concurrency,
            "jobs": len(group),
            "errors": len(errors),
            "judged": judged,
            "correct": correct,
            "accuracy": round(correct / judged, 4) if judged else None,
            "table_rate": round(
                sum(1 for row in group if row["table"]) / len(group), 4
            ) if group else None,
            "p50_s": round(statistics.median(latencies), 3) if latencies else None,
            "p95_s": _p95(latencies),
            "wall_s": round(wall, 3),
            "throughput_per_s": round(len(group) / wall, 3) if wall else None,
        })
    return summary


def _print_summary(summary: list[dict[str, Any]]) -> None:
    print("\nSUMMARY (accuracy, table detection, latency, throughput)")
    print(f"{'variant':10s} {'tier':10s} {'conc':>4s} {'jobs':>5s} {'acc':>7s} "
          f"{'table':>6s} {'p50':>7s} {'p95':>7s} {'wall':>7s} {'job/s':>7s} {'err':>4s}")
    for row in summary:
        print(
            f"{row['variant']:10s} {row['tier']:10s} {row['concurrency']:4d} "
            f"{row['jobs']:5d} "
            f"{(row['accuracy'] if row['accuracy'] is not None else -1):7.3f} "
            f"{(row['table_rate'] if row['table_rate'] is not None else -1):6.2f} "
            f"{(row['p50_s'] if row['p50_s'] is not None else -1):7.2f} "
            f"{(row['p95_s'] if row['p95_s'] is not None else -1):7.2f} "
            f"{row['wall_s']:7.2f} "
            f"{(row['throughput_per_s'] if row['throughput_per_s'] is not None else -1):7.2f} "
            f"{row['errors']:4d}"
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forms", default=DEFAULT_FORMS)
    ap.add_argument("--blocks", default=DEFAULT_BLOCKS)
    ap.add_argument("--variants", default=DEFAULT_VARIANTS)
    ap.add_argument("--tiers", default=DEFAULT_TIERS)
    ap.add_argument("--concurrency", default=DEFAULT_CONCURRENCY)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "output" / "mineru_optimize.json"))
    ap.add_argument("--csv", default=str(ROOT / "output" / "mineru_optimize.csv"))
    ap.add_argument("--work", default="/home/sam/tmp/opencode/mineru_optimize")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    forms = [item.strip() for item in args.forms.split(",") if item.strip()]
    blocks = [item.strip() for item in args.blocks.split(",") if item.strip()]
    variants = [item.strip() for item in args.variants.split(",") if item.strip()]
    tiers = [item.strip() for item in args.tiers.split(",") if item.strip()]
    concurrency = [int(item) for item in args.concurrency.split(",") if item.strip()]
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)

    jobs, problems = _build_jobs(forms, blocks, variants, tiers, args.repeats, work)
    for problem in problems:
        print(f"warning: {problem}")
    print(f"jobs: {len(jobs)} | forms: {len(forms)} | blocks: {blocks} | "
          f"variants: {variants} | tiers: {tiers} | concurrency: {concurrency}")
    if args.dry_run:
        for job in jobs[:12]:
            print(f"  {job.form:8s} {job.block.id:18s} {job.variant:9s} "
                  f"{job.tier:9s} {job.image_path}")
        print("dry run: crops written, no requests sent")
        return
    if not jobs:
        print("nothing to do")
        return

    rows: list[dict[str, Any]] = []
    config_wall: dict[tuple[str, str, int], float] = {}
    for variant in variants:
        for tier in tiers:
            subset = [job for job in jobs
                      if job.variant == variant and job.tier == tier]
            if not subset:
                continue
            for level in concurrency:
                print(f"\n== {variant}/{tier} concurrency {level} "
                      f"({len(subset)} jobs)")
                started = time.monotonic()
                with ThreadPoolExecutor(max_workers=max(1, level)) as pool:
                    futures = {pool.submit(_run_one, job): job for job in subset}
                    done = 0
                    for future in as_completed(futures):
                        row = future.result()
                        row["concurrency"] = level
                        rows.append(row)
                        done += 1
                        if done % max(1, len(subset) // 5) == 0:
                            print(f"  {done}/{len(subset)}")
                wall = round(time.monotonic() - started, 2)
                config_wall[(variant, tier, level)] = wall
                print(f"  wall {wall}s, {len(subset) / wall:.2f} jobs/s")

    summary = _summarise(rows, config_wall)
    _print_summary(summary)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": rows, "summary": summary}, indent=2,
                              ensure_ascii=False))
    csv_path = Path(args.csv)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "form", "block", "variant", "tier", "concurrency", "repeat",
            "seconds", "wall_seconds", "chars", "table", "cells_parsed",
            "judged", "correct", "accuracy", "error",
        ])
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in writer.fieldnames})
    print(f"\nwritten: {out}")
    print(f"written: {csv_path}")


if __name__ == "__main__":
    main()
