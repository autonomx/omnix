"""Jobs that work on the graphics card go back to their queue while a song is being made."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.gpu import lock as gpu_lock
from app.jobs import gpu_turns


class Store:
    def __init__(self) -> None:
        self.deferred: list[tuple[str, float, str]] = []

    def defer_job(self, job_id: str, *, delay_seconds: float, reason: str) -> SimpleNamespace:
        self.deferred.append((job_id, delay_seconds, reason))
        return SimpleNamespace(id=job_id, status="queued")

    def update_progress(self, *_args: object, **_kwargs: object) -> None:
        pass


def job(minutes_old: float = 0, **more: object) -> SimpleNamespace:
    created = datetime.now(UTC) - timedelta(minutes=minutes_old)
    return SimpleNamespace(id="job:1", created_at=created.isoformat(), **more)


@pytest.fixture(autouse=True)
def lock_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path))
    monkeypatch.delenv("OMNIX_MUSIC_URL", raising=False)


@pytest.fixture
def asked(monkeypatch):
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(gpu_lock, "ask_music_to_leave", lambda when, by, **_: calls.append((when, by)))
    return calls


def held(path):
    lock = gpu_lock.FileLock(path)
    assert lock.acquire(alone=True)
    return lock


def test_an_older_job_looks_less_often():
    store = Store()
    gpu_turns.step_back(store, job())
    gpu_turns.step_back(store, job(minutes_old=6))
    assert [delay for _id, delay, _reason in store.deferred] == [10.0, 20.0]
    assert gpu_turns.step_back(SimpleNamespace(), job()) is None
    assert gpu_turns.step_back_for(store, job(), RuntimeError("something else")) is None


def test_the_sign_holds_new_work_back_without_asking_music_to_leave(asked):
    sign = held(gpu_lock.sign_path())
    with pytest.raises(gpu_lock.GpuTaken), gpu_lock.gpu_job("image"):
        pytest.fail("the work started under the sign")
    sign.release()
    assert asked == []
    with gpu_lock.gpu_job("image"):
        assert not held_alone()


def held_alone() -> bool:
    return gpu_lock.FileLock(gpu_lock.lock_path()).acquire(alone=True)


def test_work_that_finds_the_card_taken_asks_music_to_leave_after_its_take(asked):
    lock = held(gpu_lock.lock_path())
    with pytest.raises(gpu_lock.GpuTaken), gpu_lock.gpu_job("image"):
        pytest.fail("the work started under music's lock")
    with pytest.raises(gpu_lock.GpuTaken), gpu_lock.gpu_work("speaker", ask=False):
        pytest.fail("the work started under music's lock")
    lock.release()
    assert asked == [("after_take", "image")]


@pytest.mark.parametrize("found_by", ["worker", "service"])
def test_a_picture_goes_back_to_its_queue(found_by, asked):
    from app.jobs.handlers import JobRun
    from app.platform.image.contracts import ImageGenerateInput
    from app.platform.image.jobs import run_image_job

    store, painted = Store(), []
    lock = held(gpu_lock.lock_path()) if found_by == "worker" else None

    def paint(payload):
        painted.append(payload)
        return SimpleNamespace(ok=False, error=gpu_lock.MUSIC_HAS_GPU, metadata={}, provider="", status="refused")

    run = JobRun(job=job(), input=ImageGenerateInput(prompt="A ship", load_if_needed=True), store=store, attempt=1,
                 max_attempts=3)
    assert run_image_job(run, generate_fn=paint).status == "queued"
    assert [reason for *_rest, reason in store.deferred] == [gpu_turns.WAITING_FOR_SONG]
    assert len(painted) == (0 if found_by == "worker" else 1)
    if lock:
        lock.release()
