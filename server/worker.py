"""The worker. One job per thread; several threads share the queue.

    python -m server.worker                 # one thread, forever
    python -m server.worker --workers 2     # front and back in parallel
    python -m server.worker --once          # one claim, for cron or tests

Concurrency is Postgres `FOR UPDATE SKIP LOCKED` (core/jobs.py). Every block is written to
the ledger as it completes, so the SSE endpoint can read progress without an in-process
bus, and a worker restart loses at most the block in flight. The global MinerU/9B
semaphores in `core.run` keep several runs from overfilling the one L40S.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import threading
import time
import uuid

from core import jobs, store
from core.db import connect
from core.run import run_card

WORKER_ID = f"{socket.gethostname()}-{os.getpid()}"


def run_job(job: dict) -> None:
    payload = job["payload"] or {}
    run_id = uuid.UUID(payload["run_id"])
    try:
        run_card(
            card_id=payload["card_id"],
            run_id=run_id,
            routing=bool(payload.get("routing", True)),
            purpose=payload.get("purpose", "upload"),
        )
    except Exception as exc:  # the run row is marked failed; the job records why
        with connect() as conn:
            store.finish_run(conn, run_id, status="failed", error=str(exc)[:2000])
            jobs.finish(conn, job["id"], error=f"{type(exc).__name__}: {exc}"[:2000])
            conn.commit()
        raise
    with connect() as conn:
        jobs.finish(conn, job["id"])
        conn.commit()


def work_once(worker_id: str = WORKER_ID) -> bool:
    """Claim and run one job. Returns False when the queue is empty."""
    with connect() as conn:
        job = jobs.claim(conn, worker_id)
        conn.commit()
    if job is None:
        return False
    try:
        run_job(job)
    except Exception as exc:
        print(f"job {job['id']} failed: {exc}", flush=True)
        try:
            with connect() as conn:
                state = jobs.fail_retryable(conn, job["id"], str(exc)[:2000])
                conn.commit()
            print(f"job {job['id']} -> {state}", flush=True)
        except Exception as record_error:  # never let bookkeeping kill the worker
            print(f"job {job['id']}: could not record failure: {record_error}", flush=True)
    return True


def worker_loop(worker_id: str, poll: float) -> None:
    print(f"worker {worker_id} waiting for jobs", flush=True)
    while True:
        if not work_once(worker_id):
            time.sleep(poll)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="run one job and exit")
    ap.add_argument("--workers", type=int, default=1,
                    help="jobs in flight per process (threads share the queue)")
    ap.add_argument("--poll", type=float, default=0.5, help="idle sleep in seconds")
    ap.add_argument("--stale-minutes", type=int, default=30,
                    help="requeue jobs locked longer than this (dead worker)")
    args = ap.parse_args()

    with connect() as conn:
        recovered = jobs.requeue_stale(conn, args.stale_minutes)
        conn.commit()
    if recovered:
        print(f"requeued {len(recovered)} stale job(s): {recovered}", flush=True)

    if args.once:
        print(json.dumps({"worked": work_once(f"{WORKER_ID}-0")}))
        return

    workers = max(1, args.workers)
    if workers == 1:
        worker_loop(WORKER_ID, args.poll)
        return
    threads = [
        threading.Thread(
            target=worker_loop, args=(f"{WORKER_ID}-{index}", args.poll), daemon=True
        )
        for index in range(workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


if __name__ == "__main__":
    main()
