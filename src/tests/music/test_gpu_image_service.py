"""The picture service beside songs: it waits for the card, makes room when asked and brings its model back."""
from __future__ import annotations

import secrets
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.gpu import lock as gpu_lock
from app.platform.image.models import ImageGenerationResponse
from app.security.service_token import service_headers
from services.image import image_service_runtime as runtime

KLEIN = "flux_klein"


@pytest.fixture
def card(monkeypatch: pytest.MonkeyPatch, tmp_path) -> SimpleNamespace:
    card = SimpleNamespace(loaded=set(), loads=[], asked=[])

    def load(provider: str) -> dict:
        card.loads.append(provider)
        card.loaded.add(provider)
        return {"ok": True, "provider": provider, "loaded": True}

    def paint(payload: dict) -> ImageGenerationResponse:
        assert payload["provider"] in card.loaded
        return ImageGenerationResponse(ok=True, provider=payload["provider"], status="completed")

    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    monkeypatch.setenv("OMNIX_GPU_LOCK_DIR", str(tmp_path))
    monkeypatch.setattr(runtime, "is_image_generation_enabled", lambda: True)
    monkeypatch.setattr(runtime, "is_image_provider_loaded", lambda provider: provider in card.loaded)
    monkeypatch.setattr(runtime, "load_image_provider", load)
    monkeypatch.setattr(runtime, "unload_image_provider", lambda p: card.loaded.discard(p) or {"ok": True})
    monkeypatch.setattr(runtime, "unload_all_image_providers", lambda: card.loaded.clear() or {"ok": True})
    monkeypatch.setattr(runtime, "generate_image_local", paint)
    monkeypatch.setattr(runtime, "_local_model_status", lambda _provider: {"ok": True, "complete": True})
    monkeypatch.setattr(runtime, "_AWAY_FOR_SONG", "")
    monkeypatch.setattr(runtime, "_JOB_CLAIMS", {})
    monkeypatch.setattr(gpu_lock, "ask_music_to_leave", lambda when, by, **_: card.asked.append((when, by)))
    return card


@pytest.fixture
def service(card: SimpleNamespace) -> TestClient:
    return TestClient(runtime.app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test", **service_headers()})


@pytest.fixture
def song(card: SimpleNamespace) -> Iterator[gpu_lock.FileLock]:
    lock = gpu_lock.FileLock(gpu_lock.lock_path())
    assert lock.acquire(alone=True)
    yield lock
    lock.release()


def paint(service: TestClient, **more: object) -> dict:
    return service.post("/generate", json={"provider": KLEIN, "prompt": "a harbour", **more}).json()


def test_a_picture_is_refused_while_a_song_is_made(service, song, card) -> None:
    card.loaded.add(KLEIN)
    answer = paint(service)
    assert (answer["status"], answer["error"]) == ("refused", gpu_lock.MUSIC_HAS_GPU)
    assert card.asked == [("after_take", "image")]
    assert "A song is being made" in service.post("/provider/load", json={"provider": KLEIN}).json()["error"]
    assert card.loads == []


def test_the_model_makes_room_and_comes_back_with_the_next_picture(service, song, card) -> None:
    card.loaded.add(KLEIN)
    assert service.post("/provider/make-room").json() == {"ok": True, "unloaded": KLEIN}
    assert not card.loaded
    status = service.get("/provider/status", params={"provider": KLEIN}).json()
    assert status["loaded"] and status["state"] == "away_for_song"
    song.release()
    assert paint(service)["ok"]
    assert card.loads == [KLEIN]
    assert service.get("/provider/status", params={"provider": KLEIN}).json()["state"] == "loaded"
    assert service.post("/provider/make-room").json()["unloaded"] == KLEIN
    assert paint(service, load_if_needed=True)["ok"]
    assert card.loaded == {KLEIN}, "a picture that loads for itself doesn't free the model somebody had loaded"


def test_unloading_by_hand_ends_the_promise(service, song, card) -> None:
    card.loaded.add(KLEIN)
    service.post("/provider/make-room")
    service.post("/provider/unload", json={"provider": KLEIN})
    song.release()
    assert service.post("/generate", json={"provider": KLEIN, "prompt": "a harbour"}).status_code == 503


def test_health_names_the_lock(service) -> None:
    health = service.get("/health").json()
    assert health["lock"] == gpu_lock.lock_report()
    assert health["gpu_gb"] == 0
