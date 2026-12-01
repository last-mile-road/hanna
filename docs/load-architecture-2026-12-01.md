# Load architecture — one L40S first, then task-level dispatch (2026-12-01)

**Direction.** Keep both readers on the L40S until the measurements say
otherwise. The table path is fast on the L40S; the expected queue is the 9B
blocks, not MinerU. Do not add L4/T4/CPU readers yet.

## Phase 1 — what is live

- `hanna-worker --workers 2`: two threads share the Postgres queue
  (`FOR UPDATE SKIP LOCKED`), so the front and back jobs of one capture run in
  parallel.
- `core/dispatch.py`: one queue per engine, shared by every run in the worker
  process. `HANNA_MINERU_SLOTS=8` and `HANNA_LLM_SLOTS=8` are the global caps;
  the per-run `parallel: 8` no longer multiplies across four cards.
- The run submits every block call to the queue for its engine and waits for
  its own futures; `block_runs` remains the durable ledger.
- Per-group warm: the reader group waits for `mineru`; the VLM group waits for
  `llm`. On one L40S the table work starts at ~130 s while the 9B is still
  loading.
- The box remains one L40S with MinerU and the 9B; `max_inputs=8`.

**Why this first.** It removes the single-worker head-of-line block and the
per-run concurrency multiplication without a schema rewrite. Front, back and
several cards now share the two engine queues. Tested: `def_exam` on form19
through the CPU reader, 14/14, via the dispatcher.

## Phase 2b — durable task table and fairness

The run is still the unit that waits for its block futures. The next increment
makes the block a durable row so a dispatcher crash, a per-country fair queue
and a per-task retry are all possible. A `block_tasks` row per block:

```
id, run_id, block_id, engine (mineru|vlm), profile_id,
status, attempts, lease_until, result, unique(run_id, block_id)
```

A CPU dispatcher claims ready tasks per engine, batches same-engine work, and
writes `block_runs`/`observations` idempotently. The run state is derived from
its tasks. Front, back and other cards are independent.

- MinerU: multi-file batch of 4–8 crops; one request, per-file markdown.
- 9B: concurrent requests; vLLM batches internally (`max-num-seqs 64`).
- Global caps: MinerU 8 in flight, 9B 16–32; the caps are the contract, not the
  per-run profile.
- Fair queue by country/facility/field user; per-run cap; backpressure to the
  capture endpoint.
- A failed block retries alone; no whole-run evidence is cleared.

## Scaling

- Modal `max_containers` on the same app; the URL load-balances; the dispatcher
  stops at the plan’s GPU concurrency limit.
- Keep the L40S for both engines until the mix is measured. If the table path
  becomes the bottleneck, revisit a reader pool; the T4/CPU numbers already
  show 12/12 tables and 100% cells on valid crops.
- Warm window for a capture session; cold start is 6–12 minutes and dominates
  every batching gain.

## Invariants

- Task key `(run_id, block_id)`; unique constraint; one result write.
- The GPU is stateless: image in, markdown/JSON out, nothing stored.
- Every task carries country/run identity; no global “current job”.
- Per-engine caps are global across runs, per process now; the dispatcher makes
  them global across processes in Phase 2.

## Metrics

Queue depth per engine, in-flight, batch size, p50/p95 per engine, tables/s,
tokens/s, block errors, run completion, GPU utilisation, cold starts, cost per
card, per-country wait.
