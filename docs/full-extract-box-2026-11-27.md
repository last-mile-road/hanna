# Full extraction on one L40S box: seven cards at once

**Date:** 2026-11-27. **Box:** one Modal container, one L40S, Qwen3.5-9B plus
MinerU 4.1.3, `routing-box.yaml`. **Cards:** form16, form19, form21, form22,
form23, form25, form30. **Pipeline:** the real `run_card`, not a block
benchmark: alignment, VLM blocks, MinerU tables, tick strips, card number,
validation and location. All cards were launched as separate processes at the
same time, with no stagger.

## Results

| Run | Cards | Total wall | Mean card wall | Mean accuracy | Failures |
|---|---:|---:|---:|---:|---:|
| Single card, form16 | 1 | 17.6 s | 17.6 s | 94.34% | 0 |
| All 7 at once, run 1 | 7 | **55.7 s** | 53.5 s | **94.61%** | 0 |
| All 7 at once, run 2 | 7 | 59.8 s | 59.8 s | 94.61% | 0 |
| All 7, 2 s stagger | 7 | **37.3 s** | 28.6 s | **94.90%** | 0 |

Per card, all at once:

| Card | Accuracy | Wall |
|---|---:|---:|
| form16 | 94.34% | 51.5 s |
| form19 | 87.76% | 51.5 s |
| form21 | 95.83% | 53.0 s |
| form22 | 92.31% | 53.0 s |
| form23 | 98.04% | 54.3 s |
| form25 | 97.96% | 55.7 s |
| form30 | 96.00% | 55.7 s |

The 2 s stagger raised form21 to 97.92% and cut mean card wall to 28.6 s. The
accuracy on the other cards was unchanged. That is the queue smoothness effect,
not a model change.

## What the load looked like

- All seven cards completed, no failures, no retries visible in the block table.
- Cards finished within about 4 s of each other in the all-at-once run. The
  queue was fair; no card was starved.
- MinerU table blocks finished in 2.6–12.6 s. The 9B blocks took 4–17.2 s.
  `clinical_history` was the slowest block in most cards.
- Single-card throughput was 3.4 cards/min; seven at once was 7.5 cards/min.
  Batching improved throughput about 2.2× while raising per-card latency about
  3×. That is the expected shape when one GPU serves both models.

## What it means

This is the strongest evidence for the whole-job box. A single L40S with the
9B and MinerU extracted seven real cards concurrently at **94.6%** mean
accuracy, in under a minute for the batch. The 2 s stagger completed the same
batch in 37 s at 94.9%. The accuracy is in the same range as the routed
pipeline's 94 to 95% on these cards, with one model on one GPU.

The weak cards are the known ones: form19's hand/feet 1/4 and skin 0/1, and
form16's 7/9 demographics. Those are 9B visual-annotation blocks, not a
concurrency failure. Form21, the hardest capture, was 95.8% at once and 97.9%
with a 2 s stagger.

The marginal GPU cost is small: 55.7 s on an L40S is about $0.030 at $1.95/h,
or $0.0043 per card. At 1,000 cards that is about $4.30 of GPU time, before warm
idle. The warm window, not the per-card compute, is the cost driver.

## Caveats

- The box was warm. Cold start is 446 s; that is the first-scan problem, not a
  throughput problem.
- These are the seven dummy cards, with the known ground-truth defects. The
  per-card numbers are not a new country baseline.
- The 2 s stagger is not a load model; it is a second operating point. The
  all-at-once run is the stress case.
- The local database front form row was given `language: Portuguese` and
  `variant: draft` so `run_card` would select it. That is a metadata correction,
  not an extraction change.
- The run used the real ledger, so it wrote runs, block runs and observations
  for these cards. The purpose is `full-extract-*`.

## Reproduce

```bash
# box must be warm
cd /home/sam/Documents/hanna_project/hanna_server
MINERU_LOCAL_BASE= ~/.venv/bin/python benchmarks/full_extract_box.py \
  --forms form16,form19,form21,form22,form23,form25,form30 \
  --purpose full-extract-box --stagger 0

# smooth queue
MINERU_LOCAL_BASE= ~/.venv/bin/python benchmarks/full_extract_box.py \
  --forms form16,form19,form21,form22,form23,form25,form30 \
  --purpose full-extract-stagger --stagger 2
```
