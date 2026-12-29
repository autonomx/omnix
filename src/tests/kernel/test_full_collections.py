"""The full garbage collection waits for a quiet moment, and a limit forces it when none comes."""
from __future__ import annotations

import gc
import time
from collections.abc import Callable, Iterator

import pytest

from app.runtime.full_collections import FullCollections


@pytest.fixture
def passes() -> Iterator[list[int]]:
    """How many full passes were made, and the thresholds as they were, put back afterwards."""
    usual, made = gc.get_threshold(), []

    def note(phase: str, info: dict[str, int]) -> None:
        if phase == "start" and info["generation"] == 2:
            made.append(1)

    gc.collect()
    gc.callbacks.append(note)
    yield made
    gc.callbacks.remove(note)
    gc.set_threshold(*usual)


def _until(reached: Callable[[], bool], seconds: float = 5.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if reached():
            return True
        time.sleep(0.01)
    return False


def _middle_passes(count: int) -> None:
    for _ in range(count):
        gc.collect(1)


def test_a_due_pass_is_made_when_the_work_is_done_and_the_thresholds_come_back(passes: list[int]) -> None:
    usual = gc.get_threshold()
    collections = FullCollections(due=5, limit=50, quiet_seconds=0.02)
    with collections.held():
        assert gc.get_threshold() == (*usual[:2], 50)
        _middle_passes(8)
        time.sleep(0.1)
        assert passes == []
    assert _until(lambda: not collections.held_now())
    assert len(passes) == 1 and gc.get_threshold() == usual


def test_a_pass_that_is_not_due_is_not_made(passes: list[int]) -> None:
    collections = FullCollections(due=1000, limit=2000, quiet_seconds=0.02)
    with collections.held():
        pass
    assert _until(lambda: not collections.held_now())
    assert passes == []


def test_nothing_is_collected_while_other_work_is_under_way_or_a_call_goes_on(passes: list[int]) -> None:
    calls = [True]
    collections = FullCollections(due=1, limit=2000, quiet_seconds=0.02, busy_seconds=0.02)
    collections.when_busy(lambda: calls[0])
    with collections.held():
        with collections.held():
            _middle_passes(3)
        time.sleep(0.1)
        assert passes == []  # the outer piece goes on
    time.sleep(0.15)
    assert passes == [] and collections.held_now()  # the call goes on
    calls[0] = False
    assert _until(lambda: not collections.held_now())
    assert len(passes) == 1


def test_a_probe_that_fails_holds_nothing_back(passes: list[int]) -> None:
    def broken() -> bool:
        raise RuntimeError("no such call service")

    collections = FullCollections(due=1, limit=2000, quiet_seconds=0.02)
    collections.when_busy(broken)
    with collections.held():
        _middle_passes(3)
    assert _until(lambda: not collections.held_now())
    assert len(passes) == 1


def test_the_limit_makes_python_collect_in_the_middle_of_the_work(passes: list[int]) -> None:
    collections = FullCollections(due=1, limit=11, quiet_seconds=0.02)
    kept: list[list[int]] = []
    with collections.held():
        for _ in range(700 * 11 * 40):  # new objects that all live on: Python's own count comes to the limit
            kept.append([])
        assert passes
