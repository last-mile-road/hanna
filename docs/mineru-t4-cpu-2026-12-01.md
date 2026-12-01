# MinerU on T4 and Modal CPU — quality and boot (2026-12-01)

**Question.** Can MinerU run on a T4 or CPU without losing table quality, and can
it start while the L40S/9B is still loading?

**Setup.** `deploy/modal_readers.py`, app `hanna-readers`, reuses the box image,
models volume and `hanna-box-key`. Two functions:

- `t4` — Tesla T4 16 GB, vLLM MinerU VLM in FP16, `mineru-api --tier advanced`,
  reader requests `tier=standard`.
- `cpu` — 8 CPU / 32 GiB, no GPU, `mineru-api --tier standard` with the CPU
  backend.

Same harness as the L40S reference: `benchmarks/mineru_optimize.py`, 7 cards,
`def_exam` + `nerve_assessment`, raw crop, standard, concurrency 1/2/4.

## Boot

| Reader | Ready |
|---|---:|
| T4 | 198 s |
| CPU | 21 s |
| L40S box, MinerU first engine | ~130 s |
| L40S box, 9B last engine | 369–563 s (6–12 min) |

The CPU reader is ready before the 9B has finished loading; the T4 is ready well
before it. The full box already starts MinerU first, so the overlap is available
inside the existing box; the reader-only app is for availability and cost, not
required for the overlap.

## Quality

| Reader | Tables found | Cell accuracy | Errors |
|---|---:|---:|---:|
| L40S reference | 14/14 | 100% | 0 |
| T4 | 12/14 | 90.7% | 0 |
| CPU | 12/14 | 90.7% | 0 |

The 12/14 is **form16 only**. Its crop returns 30 characters and no table on both
T4 and CPU; the other six cards are **12/12 tables, 100% cells, 0 errors** on both.
Form16 is the known EXIF/rotation/alignment failure in the seeded image, not a
reader failure: T4 and CPU produce the same empty crop, and the L40S reference
used a valid form16 crop. Fix the form16 image before claiming 7/7.

## Speed (14 jobs)

| Reader | conc | wall | p50 | p95 | jobs/s |
|---|---:|---:|---:|---:|---:|
| T4 | 1 | 58.08 s | 4.06 s | 4.68 s | 0.24 |
| T4 | 2 | 22.03 s | 3.38 s | 3.63 s | 0.64 |
| T4 | 4 | 11.64 s | 2.61 s | 3.64 s | 1.20 |
| CPU | 1 | 152.48 s | 8.40 s | 16.71 s | 0.09 |
| CPU | 2 | 100.04 s | 11.88 s | 23.67 s | 0.14 |
| CPU | 4 | 74.84 s | 16.40 s | 32.69 s | 0.19 |
| L40S (reference) | 8 | 6.1 s | 2.92 s | 4.13 s | 2.28 |

T4 at 4 is about twice the L40S wall time at 8, with a similar per-crop p50. CPU
is the slow option: useful for its 21 s boot and cost, not throughput. For a back
card with ~8 table blocks, T4 ~20 s, CPU ~2 min, L40S ~10–20 s.

## Cost (Modal base rates, 2026-12-01)

| Reader | GPU $/h | all-in $/h | 7-card sitting |
|---|---:|---:|---:|
| T4 | 0.59 | ~1.22 | ~$0.17 |
| CPU | — | ~0.63 | ~$0.07 |
| L40S box | 1.95 | ~2.58 | ~$0.86 |

The T4/CPU reader adds cost if it runs beside the L40S; it does not replace the
9B's GPU. The cost case is a reader-only deployment (table work) or an
availability fallback, not the whole card.

## Decision

- **Quality:** T4 and CPU preserve MinerU quality on valid crops (12/12, 100%).
  T4 FP16 and the CPU backend match the L40S on these six cards.
- **Boot:** CPU 21 s, T4 198 s, both before the 9B's 6–12 min. The overlap is
  real.
- **Cheapest overlap:** use the existing box's MinerU (ready ~130 s) and dispatch
  table blocks before the 9B is ready; no T4/CPU needed and no extra GPU cost.
- **Reader-only app:** keep `hanna-readers` for a table-only workload or when the
  L40S is unavailable. T4 is the throughput choice; CPU the instant-boot/cheap
  choice.
- **Do not claim 7/7** until form16 is fixed; the failure is the image, not the
  reader.
