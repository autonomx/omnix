"""An image job marked ``load_if_needed`` loads its model, paints and frees what it loaded (RPG opening screen, 2.6)."""
from __future__ import annotations

import json
import logging
import secrets
from types import SimpleNamespace

import pytest
from app.jobs.handlers import PermanentJobError, RetryableJobError
from app.models import catalog, host_memory
from app.platform.image import config as image_config
from app.platform.image import jobs, lifecycle
from app.platform.image.contracts import ImageGenerateInput
from app.platform.image.models import ImageGenerationResponse
from app.security.service_token import service_headers
from fastapi.testclient import TestClient

from services.image import image_service_runtime as runtime

KLEIN, KREA = "flux_klein", "krea2_turbo"
MARKED = {"provider": KLEIN, "prompt": "a harbour at dusk", "load_if_needed": True, "unload_after_generation": False}


class Card:
    """A graphics card that holds one image model."""

    def __init__(self) -> None:
        self.loaded: set[str] = set()
        self.loads: list[str] = []
        self.painted_with: list[str] = []
        self.refusal: Exception | None = None
        self.result = {"ok": True, "status": "completed", "error": ""}
        self.while_painting = lambda: None

    def load(self, provider: str) -> dict:
        if self.refusal is not None:
            raise self.refusal
        self.loads.append(provider)
        self.loaded.add(provider)
        return {"ok": True, "provider": provider, "loaded": True}

    def unload(self, provider: str) -> dict:
        self.loaded.discard(provider)
        return {"ok": True}

    def unload_all(self) -> dict:
        self.loaded.clear()
        return {"ok": True}

    def paint(self, payload: dict) -> ImageGenerationResponse:
        assert payload["provider"] in self.loaded
        self.painted_with.append(payload["provider"])
        self.while_painting()
        return ImageGenerationResponse(provider=payload["provider"], **self.result)


@pytest.fixture
def card(monkeypatch) -> Card:
    card = Card()
    monkeypatch.setenv("OMNIX_SERVICE_TOKEN", secrets.token_urlsafe(32))
    monkeypatch.setattr(runtime, "is_image_generation_enabled", lambda: True)
    monkeypatch.setattr(runtime, "is_image_provider_loaded", lambda provider=None: provider in card.loaded)
    monkeypatch.setattr(runtime, "load_image_provider", card.load)
    monkeypatch.setattr(runtime, "unload_image_provider", card.unload)
    monkeypatch.setattr(runtime, "unload_all_image_providers", card.unload_all)
    monkeypatch.setattr(runtime, "generate_image_local", card.paint)
    monkeypatch.setattr(runtime, "_local_model_status", lambda provider: {"complete": True})
    monkeypatch.setattr(runtime, "image_model_status", lambda provider=None: {"ok": True})
    monkeypatch.setattr(runtime, "_JOB_CLAIMS", {})
    return card


@pytest.fixture
def client(card):
    with TestClient(runtime.app, base_url="http://127.0.0.1", headers=service_headers()) as client:
        yield client


def _stream(client: TestClient, body: dict) -> list[dict]:
    answer = client.post("/generate", json=body, headers={"Accept": "application/x-ndjson"})
    assert answer.status_code == 200
    return [json.loads(line) for line in answer.text.splitlines() if line]


def test_a_marked_job_loads_paints_and_frees(card, client) -> None:
    assert client.post("/generate", json=MARKED).json()["ok"] is True
    assert card.loads == [KLEIN] and card.painted_with == [KLEIN] and card.loaded == set()


def test_a_job_without_the_mark_loads_nothing(card, client) -> None:
    unmarked = {key: value for key, value in MARKED.items() if key != "load_if_needed"}
    assert client.post("/generate", json=unmarked).status_code == 503
    assert card.loads == []


@pytest.mark.parametrize("failure", ["answer", "exception"])
def test_the_model_is_freed_when_painting_fails(card, client, failure) -> None:
    def broken() -> None:
        raise RuntimeError("the model fell over")

    if failure == "answer":
        card.result = {"ok": False, "status": "failed", "error": "nothing came"}
    else:
        card.while_painting = broken
    assert _stream(client, MARKED)[-1] == {"event": "error", "error": "model_service_error"}
    assert card.loads == [KLEIN] and card.loaded == set()


def test_a_model_loaded_before_stays(card, client) -> None:
    card.loaded.add(KLEIN)
    assert client.post("/generate", json=MARKED).json()["ok"] is True
    assert card.loads == [] and card.loaded == {KLEIN}


def test_load_pressed_while_it_paints_keeps_the_model(card, client) -> None:
    card.while_painting = lambda: runtime._load_model(KLEIN, for_job=False)
    client.post("/generate", json=MARKED)
    assert card.loads == [KLEIN] and card.loaded == {KLEIN}


def test_another_job_that_uses_the_same_model_isnt_robbed_of_it(card) -> None:
    inner = []

    def second() -> None:
        card.while_painting = lambda: None
        runtime._generate(dict(MARKED))
        inner.append(set(card.loaded))

    card.while_painting = second
    runtime._generate(dict(MARKED))
    assert inner == [{KLEIN}] and card.loaded == set() and card.loads == [KLEIN]


def test_the_active_model_makes_way_for_the_one_the_job_names(card, client, monkeypatch) -> None:
    monkeypatch.setattr(runtime, "get_active_image_provider_name", lambda: KREA)
    card.loaded.add(KREA)
    client.post("/generate", json=MARKED)
    assert card.painted_with == [KLEIN] and card.loaded == set()


def test_a_refusal_for_memory_says_why_in_both_answers(card, client) -> None:
    card.refusal = lifecycle.ImageLoadBudgetError("flux_klein_insufficient_memory", "8.0 GB free, about 22 GB needed.")
    refused = {"ok": False, "status": "refused", "error": "image_memory_short",
               "metadata": {"reason": "8.0 GB free, about 22 GB needed."}}
    assert client.post("/generate", json=MARKED).json() == refused
    assert _stream(client, MARKED) == [{"event": "refused", **refused}]
    assert card.loaded == set()


def test_a_card_that_fills_up_while_painting_is_named_as_that(card, client) -> None:
    card.result = {"ok": False, "status": "failed", "error": "CUDA out of memory. Tried to allocate 2.00 GiB"}
    [last] = _stream(client, MARKED)
    assert last["error"] == "image_memory_short" and "video memory" in last["metadata"]["reason"]


def test_a_model_that_isnt_downloaded_is_named_as_that(card, client, monkeypatch) -> None:
    monkeypatch.setattr(runtime, "_local_model_status", lambda provider: {"complete": False})
    assert client.post("/generate", json=MARKED).json()["error"] == "image_model_not_downloaded"
    assert card.loads == []


# The job: one attempt, and a reason the page has words for.

def _run(result=None, error: Exception | None = None, *, marked: bool = True, attempt: int = 1, assets=None) -> None:
    def generate(payload):
        if error is not None:
            raise error
        return result

    run = SimpleNamespace(
        store=SimpleNamespace(), job=SimpleNamespace(id="job:1"), attempt=attempt,
        input=ImageGenerateInput(prompt="a harbour", provider_id="image:flux_klein", load_if_needed=marked),
    )
    jobs.run_image_job(run, generate_fn=generate, asset_store=assets)


@pytest.mark.parametrize(("result", "error", "code", "message"), [
    (SimpleNamespace(ok=False, error="image_memory_short", metadata={"reason": "8 GB free"}), None,
     "image_memory_short", "8 GB free"),
    (SimpleNamespace(ok=False, error="image_generation_disabled", metadata={}), None, "image_generation_disabled", ""),
    (None, RuntimeError("image_service_unreachable:refused"), "image_service_unreachable", ""),
    (None, RuntimeError("image_service_not_configured"), "image_service_unreachable", ""),
    (None, RuntimeError("image_service_http_500:model_service_error"), "image_generation_failed",
     "The picture couldn't be painted"),
])
def test_a_marked_job_ends_at_its_first_failure(result, error, code, message) -> None:
    with pytest.raises(PermanentJobError) as caught:
        _run(result, error)
    assert caught.value.code == code
    assert str(caught.value) == (message or code)


def test_a_marked_job_whose_worker_died_doesnt_load_the_model_again() -> None:
    with pytest.raises(PermanentJobError) as caught:
        _run(None, AssertionError("it painted"), attempt=2)
    assert caught.value.code == "image_generation_failed"


@pytest.mark.parametrize("error", [FileNotFoundError("gone"), OSError("disk full")])
def test_a_marked_job_whose_picture_cant_be_kept_ends_too(monkeypatch, error) -> None:
    def broken(*_args):
        raise error

    monkeypatch.setattr(jobs, "require_execution_authority", lambda *_args: None)
    monkeypatch.setattr(jobs, "_store_image_asset", broken)
    painted = SimpleNamespace(ok=True)
    with pytest.raises(PermanentJobError) as caught:
        _run(painted, assets=SimpleNamespace())
    assert str(caught.value) == "The picture couldn't be painted"
    with pytest.raises(RetryableJobError):
        _run(painted, assets=SimpleNamespace(), marked=False)


def test_other_image_jobs_are_still_tried_again() -> None:
    with pytest.raises(RetryableJobError):
        _run(None, RuntimeError("image_service_http_500:model_service_error"), marked=False)


def test_only_a_marked_job_tells_the_service_to_load() -> None:
    assert "load_if_needed" not in ImageGenerateInput(prompt="x").provider_payload()
    assert ImageGenerateInput(prompt="x", load_if_needed=True).provider_payload()["load_if_needed"] is True


# The check that keeps a load from using up the computer's memory, without the desktop app's numbers.

@pytest.fixture
def from_source(monkeypatch):
    monkeypatch.delenv("OMNIX_MODEL_LOAD_COMMIT_MB", raising=False)
    monkeypatch.setattr(image_config, "get_provider_config", lambda provider: {})
    monkeypatch.setattr(host_memory, "available_commit_bytes", lambda: 12 * 2**30)


@pytest.mark.parametrize("provider", ["flux_klein", "z_image_turbo"])
def test_started_from_source_a_load_with_too_little_memory_is_refused(from_source, provider) -> None:
    with pytest.raises(lifecycle.ImageLoadBudgetError, match="available_gib=12.00") as caught:
        lifecycle._validate_commit_budget(provider)
    assert "12.0 GB free" in caught.value.user_message and "Close other programs" in caught.value.user_message


def test_a_model_nobody_measured_loads_with_a_warning(from_source, caplog) -> None:
    with caplog.at_level(logging.WARNING, logger=lifecycle.__name__):
        lifecycle._validate_commit_budget(KREA)
    assert "nobody has measured" in caplog.text


def test_the_catalogue_knows_what_scenes_model_needs_everywhere_it_runs() -> None:
    known = catalog.load()
    assert known.option_commit_mb("flux2-klein-4b", "windows-x64") == 22528
    assert known.option_commit_mb("flux2-klein-4b", "linux-x64")
    assert known.option_commit_mb("krea-2-turbo", "windows-x64") is None
