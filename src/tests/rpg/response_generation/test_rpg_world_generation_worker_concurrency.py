from __future__ import annotations

import threading
from collections import deque

import app.apps.rpg.genesis.worlds.generation_worker as generation_worker
from app.apps.rpg.genesis.worlds.generation_worker import (
    _WorkerPoolState,
    _worker_loop,
    world_generation_worker_limit,
)


def test_lmstudio_world_generation_defaults_to_two_workers() -> None:
    assert world_generation_worker_limit(
        {"OMNIX_RPG_WORLD_FORGE_PROVIDER": "lmstudio"}
    ) == 2


def test_lmstudio_namespaced_provider_defaults_to_two_workers() -> None:
    assert world_generation_worker_limit(
        {"OMNIX_RPG_WORLD_FORGE_PROVIDER": "llm:lmstudio"}
    ) == 2


def test_cloud_world_generation_keeps_bounded_parallelism() -> None:
    assert world_generation_worker_limit(
        {"OMNIX_RPG_WORLD_FORGE_PROVIDER": "cerebras"}
    ) == 2


def test_world_generation_worker_override_is_bounded() -> None:
    assert world_generation_worker_limit(
        {
            "OMNIX_RPG_WORLD_FORGE_PROVIDER": "lmstudio",
            "OMNIX_RPG_WORLD_GENERATION_WORKERS": "3",
        }
    ) == 2
    assert world_generation_worker_limit(
        {"OMNIX_RPG_WORLD_GENERATION_WORKERS": "99"}
    ) == 2


def test_worker_pool_survives_a_short_empty_queue_between_dag_jobs(
    monkeypatch,
) -> None:
    responses = iter(
        [
            None,
            {"ok": True, "status": "completed"},
            None,
            None,
        ]
    )
    calls: list[int] = []

    def run_once(**kwargs):
        del kwargs
        calls.append(1)
        return next(responses)

    monkeypatch.setattr(generation_worker, "run_world_generation_worker_once", run_once)
    monkeypatch.setattr(generation_worker, "_DAG_IDLE_POLL_SECONDS", 0)
    monkeypatch.setattr(generation_worker, "_DAG_IDLE_POLLS_BEFORE_STOP", 2)
    state = _WorkerPoolState()

    _worker_loop(1, None, state)

    assert len(calls) == 4
    assert state.completion_generation == 1
    assert state.stop is True


def test_work_queued_while_one_slot_is_busy_goes_to_the_idle_slot(monkeypatch) -> None:
    """An idle slot waited for the busy one's job to end, so a second world's layout sat queued for many minutes."""

    queue: deque[str] = deque(["long topic"])
    taken: list[str] = []
    long_started, long_may_end, second_done = threading.Event(), threading.Event(), threading.Event()

    def run_once(**_kwargs):
        try:
            job = queue.popleft()
        except IndexError:
            return None
        taken.append(job)
        if job == "long topic":
            long_started.set()
            assert long_may_end.wait(10)
        else:
            second_done.set()
        return {"ok": True, "status": "completed"}

    waiting = threading.Event()
    state = _WorkerPoolState()
    wait_for = state.condition.wait_for

    def noted_wait(predicate, timeout=None):
        waiting.set()
        return wait_for(predicate, timeout)

    monkeypatch.setattr(state.condition, "wait_for", noted_wait)
    monkeypatch.setattr(generation_worker, "run_world_generation_worker_once", run_once)
    monkeypatch.setattr(generation_worker, "_DAG_IDLE_POLL_SECONDS", 0)
    monkeypatch.setattr(generation_worker, "_calling_workspace", lambda: "workspace:one")
    monkeypatch.setattr(generation_worker, "_active_workspaces", {"workspace:one"})
    monkeypatch.setattr(generation_worker, "_pool_states", {"workspace:one": state})
    slots = [threading.Thread(target=_worker_loop, args=(slot, None, state), daemon=True) for slot in (1, 2)]
    try:
        for slot in slots:
            slot.start()
        assert long_started.wait(10) and waiting.wait(10)
        queue.append("second world's layout")
        assert generation_worker.kick_world_generation_worker() is False
        assert second_done.wait(10)
        assert taken == ["long topic", "second world's layout"]
    finally:
        long_may_end.set()
        for slot in slots:
            slot.join(10)
    assert not any(slot.is_alive() for slot in slots)


def test_work_queued_as_the_pool_stops_makes_it_start_over() -> None:
    state = _WorkerPoolState(stop=True)

    generation_worker._wake_pool(state)

    assert state.start_over is True
