"""One per-engine task queue for every run in this worker process.

The run is no longer the unit of scheduling for GPU calls. Each block call is
submitted to the queue for its engine (MinerU or the 9B); a fixed number of
workers per engine drain the queue. Front, back and several cards share those
queues, so the one L40S sees a full batch instead of one run's eight calls at a
time.

The queue is in-process and intentionally small: `block_runs` remains the durable
ledger, and a crashed worker falls back to the run-level retry. The durable
`block_tasks` table is the next step for crash recovery and per-country fairness.
"""

from __future__ import annotations

import os
import queue
import threading
from concurrent.futures import Future
from typing import Any, Callable

# One queue per engine. The counts are the global caps: several runs submit,
# these workers drain. Keep them at the box's proxy/engine ceilings.
MINERU_WORKERS = max(1, int(os.environ.get("HANNA_MINERU_SLOTS", "8")))
LLM_WORKERS = max(1, int(os.environ.get("HANNA_LLM_SLOTS", "8")))


class EngineDispatcher:
    def __init__(self, name: str, workers: int):
        self.name = name
        self.workers = workers
        self._queue: queue.Queue[tuple[Future, Callable, tuple, dict]] = queue.Queue()
        for index in range(workers):
            threading.Thread(
                target=self._loop, name=f"dispatch-{name}-{index}", daemon=True
            ).start()

    def submit(self, fn: Callable, *args: Any, **kwargs: Any) -> Future:
        future: Future = Future()
        self._queue.put((future, fn, args, kwargs))
        return future

    def depth(self) -> int:
        return self._queue.qsize()

    def _loop(self) -> None:
        while True:
            future, fn, args, kwargs = self._queue.get()
            try:
                if not future.set_running_or_notify_cancel():
                    continue
                try:
                    future.set_result(fn(*args, **kwargs))
                except BaseException as exc:  # noqa: BLE001 - carried to the caller
                    future.set_exception(exc)
            finally:
                self._queue.task_done()


MINERU = EngineDispatcher("mineru", MINERU_WORKERS)
LLM = EngineDispatcher("llm", LLM_WORKERS)


def stats() -> dict[str, int]:
    return {"mineru_queued": MINERU.depth(), "llm_queued": LLM.depth()}
