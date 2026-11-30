# MinerU optimisation on the local service — first measured pass

**Date:** 2026-11-27. **Reader:** MinerU 4.0.12, `mineru-api --tier standard
--concurrency 4`, local CPU (`llama-cpp-engine`), no GPU. **Cards:** form16,
form19, form21, form22, form23, form25, form30. **Blocks:** `def_exam`,
`nerve_assessment`. **Harness:** `benchmarks/mineru_optimize.py`.

This is Stage 0: the reader's crop, table render and concurrency, before any
VLM comparison. It is a local CPU measurement, not the Modal 4.1.3 box.

## Crop recipe: raw colour wins

| Variant | Cell accuracy | Table detected | p50 | p95 | Wall (14 jobs) |
|---|---:|---:|---:|---:|---:|
| **raw** | **14/14 (100%)** | 14/14 | **1.83 s** | 2.45 s | **26.3 s** |
| 2× | 13/14 (97.8%) | 14/14 | 5.05 s | 7.68 s | 71.0 s |

The 2× crop lost four cells on form30's disability table (`ehf_right_foot`,
`ehf_left_foot`, both lagophthalmos values). The raw colour crop kept them. This
matches the earlier lesson: the reader wants the paper, not an upscaled or
thresholded image.

## Concurrency: knee at 2 for latency, 4 for throughput

Same 14 crops, raw standard, `mineru-api --concurrency 4`:

| In flight | Wall | Throughput | p50 | p95 |
|---:|---:|---:|---:|---:|
| 1 | 26.9 s | 0.52 jobs/s | 1.89 s | 2.54 s |
| **2** | **16.4 s** | **0.85 jobs/s** | 2.60 s | **3.05 s** |
| 4 | 15.6 s | 0.90 jobs/s | 3.78 s | 7.29 s |
| 8 | 15.2 s | 0.92 jobs/s | 6.93 s | 10.98 s |

Concurrency 4 adds 6% throughput over 2 and more than doubles p95. For a
capture path, **2 in flight** is the safer setting; 4 is the ceiling before the
queueing cost dominates. Concurrency 8 is no better than 4 and much worse for a
single card.

The serialisation had two causes, not one: the proxy's single reader lock and
`mineru-api --concurrency 1` (its default). Both are now addressed in code:

- `deploy/modal_box.py`: MinerU no longer sits behind the proxy lock; Paddle
  still does.
- `deploy/modal_box.py`: `mineru-api --concurrency` is set from
  `HANNA_MINERU_CONCURRENCY`, default 4.
- `core/readers.py`: `parse_markdown` is the shared transport.
- `benchmarks/mineru_optimize.py`: the harness that produced these numbers.

## Consistency: deterministic on this path

Three repeats of the 14 raw/standard groups at concurrency 2: **14/14 groups
identical, 0 unstable**, 100% cell accuracy. MinerU's table path is
deterministic here, which is the property the VLM comparison will be measured
against.

## What this does not prove

- It is local **4.0.12 on CPU**, not the Modal **4.1.3 on GPU**. The box's
  `mineru-api` is now configured for 4 concurrent jobs, but the same harness has
  not been run against it in this pass. Run it with `MINERU_URL` and the box key
  before treating 2 as the production setting.
- Only `def_exam` and `nerve_assessment` were measured. The treatment grid is
  deliberately out: MinerU's cells are unreliable for hand-filled calendars.
- The ground truth has known defects where both readers disagreed; those fields
  still need owner adjudication before the demographic comparison.

## Reproduce

```bash
# local service
mineru-api --host 127.0.0.1 --port 8001 --tier standard \
  --allow-local-source --preload-models --concurrency 4 --retention-seconds 0

# crop comparison
MINERU_LOCAL_BASE=http://127.0.0.1:8001 MINERU_URL= \
  ~/.venv/bin/python benchmarks/mineru_optimize.py \
  --forms form16,form19,form21,form22,form23,form25,form30 \
  --blocks def_exam,nerve_assessment --variants raw,2x \
  --tiers standard --concurrency 1

# concurrency
MINERU_LOCAL_BASE=http://127.0.0.1:8001 MINERU_URL= \
  ~/.venv/bin/python benchmarks/mineru_optimize.py \
  --forms form16,form19,form21,form22,form23,form25,form30 \
  --blocks def_exam,nerve_assessment --variants raw \
  --tiers standard --concurrency 1,2,4,8

# box
MINERU_URL=https://<box>/parse/mineru MINERU_KEY=... \
  ~/.venv/bin/python benchmarks/mineru_optimize.py \
  --forms form16,form19,form21 --blocks def_exam,nerve_assessment \
  --variants raw --tiers standard --concurrency 1,2,4
```

## Modal box (4.1.3, L40S) is the reference

The box was deployed with the reader-lock change and
`mineru-api --concurrency 4`, then warmed. Cold start to `/ready` was **446 s**.
Same seven cards, same two table blocks, raw standard:

| In flight | Wall, 14 jobs | Throughput | p50 | p95 | Errors |
|---:|---:|---:|---:|---:|---:|
| 1 | 55.0 s | 0.25 jobs/s | 3.03 s | 4.89 s | 0 |
| 2 | 26.5 s | 0.53 jobs/s | 3.60 s | 4.73 s | 0 |
| 4 | 14.7 s | 0.95 jobs/s | 3.78 s | 4.47 s | 0 |
| **8** | **6.1 s** | **2.28 jobs/s** | **2.92 s** | **4.13 s** | **0** |

All four settings scored **14/14 table groups and 100% of cells**. Three repeats
at 8 in flight: 42 jobs in 19.2 s, p50 3.10 s, p95 4.39 s, **14/14 groups
identical**, 0 unstable.

The box is the opposite of the local CPU at the top end: the local service
stopped improving after 4, while the box kept scaling to 8. That is the reason
the box is the reference. It also means the pipeline's `mineru-standard`
profile should be raised from its current `parallel: 2`. Use 8 for a single
worker reading a back card with eight table blocks; use 4 if a second worker is
added, until a shared cap exists. The 8-way measurement was MinerU-only; the 9B
group shares the GPU in a live card, so re-run with both active before freezing
8.

The box's `mineru-api` was started with `--concurrency 4`, yet eight client
requests scaled better than four. The measurement is clear; the server-side
reason is not. Check the MinerU API log or its job counter before treating
`--concurrency 4` as a hard cap.

This was a MinerU-only load. In a live card the 9B group shares the same GPU and
runs at the same time. Eight table reads plus the 9B calls may not hold the same
p95. Re-run with the 9B group active, or keep the profile at 4 until that
measurement exists.

## Box vs local

| | Local 4.0.12 CPU | Modal 4.1.3 L40S |
|---|---|---|
| Accuracy, 14 table groups | 14/14 | 14/14 |
| p50 at best concurrency | 1.89 s at 1 | 2.92 s at 8 |
| Throughput at best | 0.90 jobs/s at 4 | 2.28 jobs/s at 8 |
| Cold start | none | 446 s |
| Consistency, 3 repeats | 14/14 stable | 14/14 stable |

For the pipeline, the box is the reader. The local service is a fast development
loop, not the reference.
