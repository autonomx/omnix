"""Everybody who speaks says what for, and what they see while a song is being made (roadmap section 7)."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.composition.gateway.main import create_gateway_app
from app.gpu import lock as gpu_lock
from app.gpu.lock import MUSIC_HAS_GPU, GpuTaken
from app.persistence.tenant import local_tenant_context
from app.providers.speech_purpose import current_purpose


class Store:
    def __init__(self) -> None:
        self.deferred: list[dict[str, Any]] = []

    def list_events(self, after_id: int, limit: int) -> list[Any]:
        return []

    def defer_job(self, job_id: str, **values: Any) -> Any:
        self.deferred.append({"id": job_id, **values})
        return SimpleNamespace(id=job_id, status="queued")


class Speaks:
    """A voice engine that notes what it is asked to speak for."""

    def __init__(self, refuses: bool = False) -> None:
        self.purposes: list[str] = []
        self.refuses = refuses

    def generate_audio_stream(self, **_values: Any) -> Iterator[Any]:
        self.purposes.append(current_purpose())
        if self.refuses:
            raise GpuTaken()
        yield [0.25, -0.25] * 1_200, 24_000, {"chunk_index": 0}


@pytest.fixture
def gateway() -> TestClient:
    return TestClient(create_gateway_app(job_store_factory=Store), base_url="http://127.0.0.1")


def _spoken(gateway: TestClient, monkeypatch: pytest.MonkeyPatch, provider: Speaks) -> list[dict[str, Any]]:
    from app.platform.voice import tts_pcm_websocket as socket

    monkeypatch.setattr(socket, "get_tts_provider", lambda: provider)
    for name in ("stream_log", "begin_stream"):
        monkeypatch.setattr(socket, name, lambda *_args, **_values: None)
    monkeypatch.setattr(socket, "end_stream", lambda *_args, **_values: 0)
    said: list[dict[str, Any]] = []
    with gateway.websocket_connect("ws://127.0.0.1/api/tts/stream/websocket") as websocket:
        websocket.send_json({"text": "Hello there", "diagnostics_stream_id": "chat-song"})
        while not said or said[-1]["type"] not in ("done", "error"):
            message = websocket.receive()
            if message.get("text"):
                import json

                said.append(json.loads(message["text"]))
    return said


def test_a_reply_read_aloud_is_a_reply_and_a_song_in_the_way_has_a_code(
        gateway: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    speaks, refused = Speaks(), Speaks(refuses=True)
    assert "code" not in _spoken(gateway, monkeypatch, speaks)[-1]
    last = _spoken(gateway, monkeypatch, refused)[-1]
    assert (last["type"], last["code"]) == ("error", MUSIC_HAS_GPU) and last["message"]
    assert speaks.purposes == refused.purposes == ["reply"]


def test_a_story_sentence_is_a_reply_and_a_song_in_the_way_is_a_423(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.voice import speech_service
    from app.providers import tts_service

    purposes: list[str] = []

    def stream(_text: str, *, speaker: str, generation: dict[str, Any]) -> Iterator[Any]:
        purposes.append(current_purpose())
        if speaker == "refused":
            raise GpuTaken()
        yield b"\0\0", 24_000

    monkeypatch.setattr(tts_service, "stream_audio_pcm16", stream)
    assert speech_service._first_piece("Hello.", "narrator", {})[1] == b"\0\0"
    assert current_purpose() == "call", "nothing of it stays behind"
    with pytest.raises(HTTPException) as refused:
        speech_service._first_piece("Hello.", "refused", {})
    assert refused.value.status_code == 423
    assert refused.value.detail["error"] == MUSIC_HAS_GPU and refused.value.detail["message"]
    assert purposes == ["reply", "reply"]


def test_getting_ready_to_speak_is_a_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.voice import tts_runtime_actions as actions

    speaks = Speaks()
    monkeypatch.setattr(actions, "get_tts_provider", lambda *_args: purposes.append(current_purpose()) or speaks)
    purposes: list[str] = []
    monkeypatch.setitem(actions.STATE, "status", "idle")
    actions.warm_tts_runtime("test")
    assert set(purposes + speaks.purposes) == {"reply"}


def test_a_call_sends_music_away_without_waiting_for_it(monkeypatch: pytest.MonkeyPatch) -> None:
    import threading

    asked, answered = threading.Event(), threading.Event()
    told: list[tuple[str, str]] = []

    def leave(when: str, by: str) -> None:
        told.append((when, by))
        asked.set()
        assert answered.wait(10)

    monkeypatch.setattr(gpu_lock, "ask_music_to_leave", leave)
    monkeypatch.setattr(gpu_lock, "music_url", lambda: "")
    gpu_lock.call_music_away("a live call")
    assert not told, "there is no music service"
    monkeypatch.setattr(gpu_lock, "music_url", lambda: "http://127.0.0.1:5601")
    gpu_lock.call_music_away("a live call")
    assert asked.wait(10) and told == [("now", "a live call")]
    answered.set()


def test_the_page_sees_the_song_and_stops_it(gateway: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.voice import tts_runtime_routes as routes

    song = {"away": True}
    told: list[tuple[str, str]] = []
    monkeypatch.setattr(routes, "music_has_gpu", lambda: song["away"])
    monkeypatch.setattr(routes, "song_was_stopped", lambda: told.append(("stopped", "")))
    monkeypatch.setattr(routes, "ask_music_to_leave",
                        lambda when, by: told.append((when, by)) or song.update(away=False))
    assert gateway.get("/api/tts/song").json() == {"away": True}
    assert not told, "looking stops nothing"
    assert gateway.post("/api/tts/song/stop", headers={"X-Omnix-Client": "test"}).json() == {"away": False}
    assert told == [("stopped", ""), ("now", "a spoken reply")]


# --- Jobs that find the voice lent to a song ------------------------------------------------------------------------


def test_a_voice_job_is_put_back_before_its_handler_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    from pydantic import BaseModel

    from app.jobs import gpu_turns
    from app.jobs.handlers import (
        JobExecutionContext,
        JobHandlerRegistry,
        JobHandlerSpec,
    )
    from app.jobs.models import ResourceClass

    class Nothing(BaseModel):
        pass

    ran: list[str] = []
    registry = JobHandlerRegistry([JobHandlerSpec(
        type=f"test.{resource.name.lower()}", input_model=Nothing, resource_class=resource,
        handler=lambda _context, job: ran.append(job.type) or job) for resource in (
            ResourceClass.GPU_TTS, ResourceClass.CPU)])
    held = {"voice": True}
    monkeypatch.setattr(gpu_turns, "music_url", lambda: "http://127.0.0.1:5601")
    store = Store()

    def execute(kind: str) -> None:
        job = SimpleNamespace(id="job:1", type=f"test.{kind}", input_payload={}, created_at="")
        registry.execute(JobExecutionContext(job_store=store, voice_held=lambda: held["voice"]), job)

    execute("gpu_tts")
    assert not ran and store.deferred == [
        {"id": "job:1", "delay_seconds": gpu_turns.WAIT_SECONDS, "reason": gpu_turns.WAITING_FOR_SONG}]
    execute("cpu")
    held["voice"] = False
    execute("gpu_tts")
    assert ran == ["test.cpu", "test.gpu_tts"] and len(store.deferred) == 1


@pytest.mark.parametrize("kind", ["preview", "chapter"])
def test_a_chapter_and_a_preview_wait_for_the_song(kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.audiobook import render_service

    job = {"id": "job:1", "lease_token": "lease", "status": "running",
           "input_payload": {"provider_id": "test", "model_id": "model", "model_revision": "1", "project_id": "book",
                             "chapter_id": "one", "source_revision_id": "source", "render_run_id": "run"}}
    deferred: list[dict[str, Any]] = []
    jobs = SimpleNamespace(
        claim_next=lambda *_args, **_values: job, mark_running=lambda *_args, **_values: job,
        get_job=lambda *_args, **_values: job, renew_lease=lambda *_args, **_values: None,
        defer=lambda _context, **values: deferred.append(values),
        fail=lambda *_args, **values: pytest.fail(str(values)))

    @contextmanager
    def work(_database: Any) -> Iterator[Any]:
        connection = SimpleNamespace(execute=lambda *_args: SimpleNamespace(fetchone=lambda: (False,)))
        yield SimpleNamespace(jobs=jobs, connection=connection, commit=lambda: None, rollback=lambda: None)

    def taken(*_args: Any) -> None:
        raise GpuTaken()

    monkeypatch.setattr(render_service, "unit_of_work", work)
    monkeypatch.setattr("app.apps.audiobook.leases.unit_of_work", work)
    monkeypatch.setattr(render_service, "higher_priority_tts_pending", lambda *_args: False)
    monkeypatch.setattr(render_service, "other_process_priority_pending", lambda: False)
    monkeypatch.setattr(render_service, "_tts_swap_pending", lambda: False)
    monkeypatch.setattr(render_service, "_voice_lent_to_song", lambda: kind == "preview")
    monkeypatch.setattr(render_service, "assert_model_revision",
                        taken if kind == "chapter" else lambda *_args: pytest.fail("a preview must not begin"))
    run = render_service.run_preview_once if kind == "preview" else render_service.run_render_once
    assert run(None, None, local_tenant_context(), worker_id="worker")
    assert [(row["job_id"], row["reason"]) for row in deferred] == [("job:1", render_service.WAITING_FOR_SONG)]
