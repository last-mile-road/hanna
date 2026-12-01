"""The per-engine dispatcher carries work from several runs onto one queue."""

import pytest

from core.dispatch import EngineDispatcher


def test_more_tasks_than_workers_all_complete():
    dispatcher = EngineDispatcher("test", 2)
    futures = [dispatcher.submit(lambda index=index: index * 2) for index in range(20)]
    assert [future.result(timeout=5) for future in futures] == [
        index * 2 for index in range(20)
    ]
    assert dispatcher.depth() == 0


def test_a_failed_task_does_not_kill_the_worker():
    dispatcher = EngineDispatcher("test", 1)

    def boom():
        raise ValueError("boom")

    failed = dispatcher.submit(boom)
    with pytest.raises(ValueError, match="boom"):
        failed.result(timeout=5)
    assert dispatcher.submit(lambda: "ok").result(timeout=5) == "ok"
