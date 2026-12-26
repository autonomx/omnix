"""Standalone image service runtime with explicit multi-model lifecycle."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from pathlib import Path

from app.config.env import environment

import os
import threading
from time import monotonic
from typing import Any, AsyncIterator, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from app.security.model_service import ModelServiceMiddleware

environment()["OMNIX_IMAGE_SERVICE_MODE"] = "1"

from app.platform.image.config import get_active_image_provider_name, is_image_generation_enabled
from app.platform.image.downloads import download_image_model, get_image_local_model_status
from app.platform.image.lifecycle import (
    ImageLoadBudgetError,
    get_image_provider_cache_status,
    is_image_provider_loaded,
    load_image_provider,
    unload_all_image_providers,
    unload_image_provider,
)
from app.platform.image.providers.registry import get_image_provider_definition, list_image_providers
from app.platform.image.service import generate_image_local
from app.runtime.gpu_lock import MUSIC_HAS_GPU, GpuTaken, gpu_work, lock_report

from services.helper_models import held_vram_gb

from pydantic import BaseModel as _TypedRequestBaseModel, ConfigDict as _TypedRequestConfigDict, Field as _typed_field
from typing import Any as _TypedRequestAny

class _TypedRequestModel(_TypedRequestBaseModel):
    model_config = _TypedRequestConfigDict(extra="allow", populate_by_name=True)

class ProviderDownloadRequestBody(_TypedRequestModel):
    hf_token: _TypedRequestAny = None
    provider: _TypedRequestAny = None

class GenerateRequestBody(_TypedRequestModel):
    load_if_needed: _TypedRequestAny = None
    num_inference_steps: _TypedRequestAny = None
    provider: _TypedRequestAny = None
    steps: _TypedRequestAny = None

class ProviderLoadRequestBody(_TypedRequestModel):
    provider: _TypedRequestAny = None

class ProviderUnloadRequestBody(_TypedRequestModel):
    provider: _TypedRequestAny = None


app = FastAPI(title="Omnix Image Service")
app.add_middleware(ModelServiceMiddleware)

_MODEL_OPERATION_LOCK = threading.Lock()
_MODEL_OPERATION_TTL_SECONDS = 3600.0
_MODEL_OPERATION: tuple[str, str, float] = ("idle", "", monotonic())
_NDJSON = "application/x-ndjson"
_LOG = logging.getLogger(__name__)


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _provider_name(value: Any) -> str:
    return str(value or "").strip().lower() or "flux_klein"


def _set_model_operation(kind: str, provider: str = "") -> None:
    global _MODEL_OPERATION
    with _MODEL_OPERATION_LOCK:
        _MODEL_OPERATION = (
            str(kind or "idle"),
            _provider_name(provider) if provider else "",
            monotonic(),
        )


def _get_model_operation() -> Dict[str, str]:
    with _MODEL_OPERATION_LOCK:
        now = monotonic()
        kind, provider, updated_at = _MODEL_OPERATION
        if now - updated_at > _MODEL_OPERATION_TTL_SECONDS:
            kind, provider = "idle", ""
        return {
            "kind": kind,
            "provider": provider,
        }


def _model_definition(provider: str) -> Dict[str, Any]:
    return get_image_provider_definition(provider) or {
        "key": provider,
        "label": provider or "Image provider",
        "supports_local_model": False,
        "supports_download": False,
    }


def _model_label(provider: str) -> str:
    return str(_model_definition(provider).get("label") or provider or "Image provider")


def _local_model_status(provider: str) -> Dict[str, Any]:
    definition = _model_definition(provider)
    if not definition.get("supports_local_model"):
        return {"ok": True, "exists": True, "complete": True, "missing": [], "local_dir": ""}
    return get_image_local_model_status(provider)


def _model_status_entry(provider: str, operation: Dict[str, str] | None = None) -> Dict[str, Any]:
    provider = _provider_name(provider)
    definition = _model_definition(provider)
    loaded = is_image_provider_loaded(provider)
    away = not loaded and provider == _AWAY_FOR_SONG
    operation = operation or _get_model_operation()
    state = (
        operation.get("kind", "idle")
        if operation.get("kind") != "idle" and operation.get("provider") == provider
        else ("loaded" if loaded else "away_for_song" if away else "unloaded")
    )
    local_status = _local_model_status(provider)
    return {
        **definition,
        "provider": provider,
        "model": _model_label(provider),
        "loaded": loaded or away,  # a model that made room for a song comes back with the next picture
        "state": state,
        "local_model": local_status,
        "downloaded": bool(local_status.get("complete", True)),
    }


def image_model_status(provider: str | None = None) -> Dict[str, Any]:
    provider_name = _provider_name(provider or get_active_image_provider_name())
    operation = _get_model_operation()
    selected = _model_status_entry(provider_name, operation)
    enabled = is_image_generation_enabled()
    models = [
        _model_status_entry(str(definition.get("key") or ""), operation)
        for definition in list_image_providers()
        if definition.get("supports_local_model")
    ]
    return {
        "ok": bool(enabled and selected["local_model"].get("complete", True)),
        "service": "image",
        "enabled": enabled,
        "provider": provider_name,
        "model": selected["model"],
        "loaded": selected["loaded"],
        "state": selected["state"],
        "local_model": selected["local_model"],
        "downloaded": selected["downloaded"],
        "supports_download": bool(selected.get("supports_download")),
        "supports_image_to_image": bool(selected.get("supports_image_to_image")),
        "gated": bool(selected.get("gated")),
        "license": selected.get("license", ""),
        "repo_id": selected.get("repo_id", ""),
        "minimum_diffusers": selected.get("minimum_diffusers", ""),
        "minimum_torch": selected.get("minimum_torch", ""),
        "models": models,
        "cache": get_image_provider_cache_status(),
        "explicit_load_required": _truthy(environment().get("OMNIX_IMAGE_REQUIRE_EXPLICIT_LOAD", "1")),
    }


# Models a job loaded for itself, and how many such jobs are using each. Pressing Load takes the claim away.
_JOB_CLAIMS: dict[str, int] = {}
_LOAD_LOCK = threading.RLock()
# The model that made room for a song. It is loaded again for the next picture, unless somebody unloads it by hand.
_AWAY_FOR_SONG = ""


class _GenerationRefused(RuntimeError):
    """A job that may load its own model couldn't paint, for a reason its owner can act on."""

    def __init__(self, code: str, reason: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.reason = reason


def _load_model(provider: str, *, for_job: bool) -> Dict[str, Any]:
    """Load one image model in place of any other: for whoever pressed Load, or for a job that frees it again.

    The caller holds the graphics card's lock.
    """
    global _AWAY_FOR_SONG
    with _LOAD_LOCK:
        if is_image_provider_loaded(provider):
            if not for_job:
                _JOB_CLAIMS.pop(provider, None)
            elif provider in _JOB_CLAIMS:
                _JOB_CLAIMS[provider] += 1
            return {"ok": True, "provider": provider, "loaded": True, "already_loaded": True}
        _JOB_CLAIMS.clear()
        unload_all_image_providers()
        if not for_job or provider == _AWAY_FOR_SONG:
            for_job = False
            _AWAY_FOR_SONG = ""
        _set_model_operation("loading", provider)
        try:
            result = load_image_provider(provider)
        finally:
            _set_model_operation("idle")
        if for_job and result.get("ok") is not False:
            _JOB_CLAIMS[provider] = 1
        return result


def _free_job_model(provider: str) -> None:
    """The job is done: free the model it loaded, unless another such job uses it or somebody pressed Load."""
    with _LOAD_LOCK:
        users = _JOB_CLAIMS.get(provider, 0)
        if users > 1:
            _JOB_CLAIMS[provider] = users - 1
        elif users == 1:
            _JOB_CLAIMS.pop(provider)
            unload_image_provider(provider)


def _generate(payload: Dict[str, Any]) -> Any:
    """Generate one image, beside anything on the card but a song (``MUSIC_HAS_GPU``)."""
    try:
        with gpu_work("image"):
            return _generate_on_card(payload)
    except GpuTaken as exc:
        raise _GenerationRefused(MUSIC_HAS_GPU, str(exc)) from exc


def _generate_on_card(payload: Dict[str, Any]) -> Any:
    """A job marked ``load_if_needed`` loads the model first and frees what it loaded."""
    provider = _provider_name(payload.get("provider") or get_active_image_provider_name())
    if not payload.get("load_if_needed"):
        if provider == _AWAY_FOR_SONG and not is_image_provider_loaded(provider):
            try:
                _load_model(provider, for_job=False)
            except ImageLoadBudgetError as exc:
                raise _GenerationRefused("image_memory_short", exc.user_message) from exc
        return generate_image_local(payload)
    if not is_image_generation_enabled():
        raise _GenerationRefused("image_generation_disabled")
    if not _local_model_status(provider).get("complete", True):
        raise _GenerationRefused("image_model_not_downloaded")
    claimed = False
    try:
        try:
            with _LOAD_LOCK:
                _load_model(provider, for_job=True)
                claimed = provider in _JOB_CLAIMS
        except ImageLoadBudgetError as exc:
            raise _GenerationRefused("image_memory_short", exc.user_message) from exc
        result = generate_image_local(payload)
    finally:
        if claimed:
            _free_job_model(provider)
    if not result.ok and _ran_out_of_memory(str(result.error or "")):
        raise _GenerationRefused(
            "image_memory_short",
            "Not enough video memory to paint the picture. Close other GPU programs, or end live voice, then try again.",
        )
    return result


def _make_room_for_song() -> Dict[str, Any]:
    """Unload the model on the card while music holds the lock, and remember it for the next picture."""
    global _AWAY_FOR_SONG
    with _LOAD_LOCK:
        loaded = [str(definition.get("key") or "") for definition in list_image_providers()
                  if is_image_provider_loaded(str(definition.get("key") or ""))]
        if not loaded:
            return {"ok": True, "unloaded": ""}
        if loaded[0] not in _JOB_CLAIMS:
            _AWAY_FOR_SONG = loaded[0]
        _JOB_CLAIMS.clear()
        unload_all_image_providers()
        return {"ok": True, "unloaded": loaded[0]}


def _forget_song(provider: str = "") -> None:
    global _AWAY_FOR_SONG
    if not provider or provider == _AWAY_FOR_SONG:
        _AWAY_FOR_SONG = ""


def _preload(provider: str | None) -> Dict[str, Any]:
    global _AWAY_FOR_SONG
    try:
        with gpu_work("image"):
            return load_image_provider(provider)
    except GpuTaken:
        _AWAY_FOR_SONG = _provider_name(provider or get_active_image_provider_name())
        return {"ok": True, "provider": _AWAY_FOR_SONG, "loaded": False, "waiting_for_song": True}


def _ran_out_of_memory(error: str) -> bool:
    return "_insufficient_generation_vram" in error or "out of memory" in error.lower()


def _refused_response(refusal: _GenerationRefused) -> Dict[str, Any]:
    return {"ok": False, "status": "refused", "error": refusal.code, "metadata": {"reason": refusal.reason}}


def _publish_shared_output(local_path: str) -> dict[str, str]:
    """Copy the output to the shared bucket when blobs are remote (S3).

    Gateways on other hosts then read it from the bucket instead of this
    service's disk. Local blob storage keeps the single-host file handoff.
    """
    from app.persistence.blob_store import blob_backend, default_blob_store

    path = Path(local_path) if local_path else None
    if blob_backend() != "s3" or path is None or not path.is_file():
        return {}
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    checksum = digest.hexdigest()
    record = default_blob_store().put_file(f"image-outputs/{checksum[:2]}/{checksum}{path.suffix or '.png'}", path)
    return {"blob_key": record["storage_key"], "checksum_sha256": record["checksum_sha256"]}


def _generation_response(result) -> Dict[str, Any]:
    return {
        "ok": result.ok,
        "provider": result.provider,
        "status": result.status,
        "error": result.error,
        "asset_url": result.asset_url,
        "local_path": result.local_path,
        **(_publish_shared_output(result.local_path) if result.ok else {}),
        "seed": result.seed,
        "width": result.width,
        "height": result.height,
        "mime_type": result.mime_type,
        "metadata": result.metadata,
    }


def configure_device_permits() -> None:
    """Coordinate this process's GPU use with the other Omnix processes.

    Image model residency and generation slots are granted by the shared
    PostgreSQL permit service, as in the gateway and the TTS server. A
    service started without a database runs uncoordinated, for local tools.
    """
    from app.config.runtime import DevicePermitSettings
    from app.persistence.config import DatabaseConfigurationError
    from app.persistence.database import default_database
    from app.persistence.device_permits import configure_default_device_permit_service

    try:
        database = default_database()
    except DatabaseConfigurationError:
        _LOG.warning("image service has no database; device permits are not coordinated")
        return
    from app.persistence.startup import bootstrap_postgresql_runtime
    from app.settings.access import install_database_settings_service

    # Image provider settings (model directories, repositories) live in
    # PostgreSQL and are read in the local workspace, as in the gateway.
    bootstrap_postgresql_runtime(database)
    install_database_settings_service(database)
    permit_config = DevicePermitSettings.from_environment(environment())
    configure_default_device_permit_service(
        database,
        device_id=permit_config.device_id,
        capacities={
            model_class: (capacity, reserved)
            for model_class, capacity, reserved in permit_config.capacities
        },
        lease_seconds=permit_config.lease_seconds,
        tts_model_owner=permit_config.tts_model_owner,
    )


_PRELOAD_FAILED = False


@app.on_event("startup")
async def startup_load_provider():
    if not is_image_generation_enabled():
        _LOG.info("[IMAGE SERVICE] Image generation disabled; models remain unloaded.")
        return

    if not _truthy(environment().get("OMNIX_IMAGE_PRELOAD", "0")):
        _LOG.info("[IMAGE SERVICE] Ready for on-demand loading; image models are not resident.")
        return

    provider = environment().get("OMNIX_IMAGE_PROVIDER", "").strip() or None
    try:
        _LOG.info("[IMAGE SERVICE] Preloading image provider...")
        result = await run_in_threadpool(_preload, provider)
        _LOG.info('[IMAGE SERVICE] Image provider preload complete: %s', result)
    except Exception as exc:
        _LOG.warning('[IMAGE SERVICE] Image provider preload failed: %s', repr(exc))
        # Not ready: the desktop supervisor counts a service ready only when /health says so, and its memory check
        # covered the preload, not a load on the first request.
        global _PRELOAD_FAILED
        _PRELOAD_FAILED = True

    if not _truthy(environment().get("OMNIX_IMAGE_WARMUP", "0")):
        return

    try:
        if _AWAY_FOR_SONG:
            return
        _LOG.info("[IMAGE SERVICE] Running tiny image-model warmup...")
        warmup = await run_in_threadpool(
            generate_image_local,
            {
                "provider": provider or get_active_image_provider_name(),
                "prompt": "tiny warmup image, simple fantasy torch flame, no text",
                "negative_prompt": "text, watermark, logo",
                "width": 256,
                "height": 256,
                "steps": 1,
                "num_inference_steps": 1,
                "seed": 1,
                "warmup": True,
                "no_cache": True,
            },
        )
        _LOG.info('[IMAGE SERVICE] Warmup complete: %s', {"ok": warmup.ok, "error": warmup.error})
    except Exception as exc:
        _LOG.warning('[IMAGE SERVICE] Warmup failed: %s', repr(exc))


@app.get("/health")
def health():
    model = image_model_status()
    return {
        "ok": not _PRELOAD_FAILED,
        "status": "preload_failed" if _PRELOAD_FAILED else "ready",
        "service": "image",
        "enabled": is_image_generation_enabled(),
        "provider_mode": environment().get("OMNIX_IMAGE_SERVICE_MODE", ""),
        "model": model,
        "details": {"model": model},
        "lock": lock_report(),
        "gpu_gb": held_vram_gb(),
    }


@app.get("/provider/status")
def provider_status(provider: str = ""):
    return image_model_status(provider or None)


@app.post("/provider/download")
async def provider_download(request: Request, request_body: ProviderDownloadRequestBody):
    if not is_image_generation_enabled():
        raise HTTPException(status_code=503, detail="model_unavailable")
    payload = request_body.model_dump(exclude_unset=True, by_alias=True)
    payload = payload if isinstance(payload, dict) else {}
    provider = _provider_name(payload.get("provider"))
    hf_token = str(payload.get("hf_token") or "").strip()
    _set_model_operation("downloading", provider)
    try:
        if hf_token:
            result = await run_in_threadpool(download_image_model, provider, hf_token)
        else:
            result = await run_in_threadpool(download_image_model, provider)
        if result.get("ok") is False:
            raise HTTPException(status_code=500, detail="model_service_error")
        return {**result, "loaded": is_image_provider_loaded(provider), "status": image_model_status(provider)}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="model_service_error") from exc
    finally:
        hf_token = ""
        _set_model_operation("idle")


@app.post("/generate")
async def generate(request: Request, request_body: GenerateRequestBody):
    """Generate one image.

    With ``Accept: application/x-ndjson`` the response streams one JSON line
    per provider step (``{"event": "progress", ...}``) and ends with
    ``{"event": "result", ...}`` or ``{"event": "error", ...}``; otherwise it
    is the result alone.
    """
    payload = request_body.model_dump(exclude_unset=True, by_alias=True)
    payload = payload if isinstance(payload, dict) else {}
    provider = _provider_name(payload.get("provider") or get_active_image_provider_name())
    definition = _model_definition(provider)
    explicit_load = _truthy(environment().get("OMNIX_IMAGE_REQUIRE_EXPLICIT_LOAD", "1"))
    needs_load = (explicit_load and definition.get("supports_local_model") and provider != _AWAY_FOR_SONG
                  and not is_image_provider_loaded(provider))
    if needs_load and not payload.get("load_if_needed"):
        raise HTTPException(status_code=503, detail="model_unavailable")
    if _NDJSON in request.headers.get("accept", ""):
        return StreamingResponse(_generation_events(payload), media_type=_NDJSON)
    try:
        result = await run_in_threadpool(_generate, payload)
    except _GenerationRefused as refusal:
        # Answered, not failed, as a refused load is: an error's body would be replaced with a bare code.
        return _refused_response(refusal)
    if not result.ok:
        raise HTTPException(status_code=500, detail="model_service_error")
    return await run_in_threadpool(_generation_response, result)


async def _generation_events(payload: Dict[str, Any]) -> AsyncIterator[bytes]:
    loop = asyncio.get_running_loop()
    events: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()

    def report_progress(current: int, total: int, message: str = "Generating image") -> None:
        # Called on the generation thread; hand the step to the event loop.
        loop.call_soon_threadsafe(events.put_nowait, {
            "event": "progress", "current": int(current), "total": max(1, int(total)),
            "message": str(message),
        })

    payload["_progress_callback"] = report_progress
    generation = asyncio.ensure_future(run_in_threadpool(_generate, payload))
    while not generation.done() or not events.empty():
        step = asyncio.ensure_future(events.get())
        await asyncio.wait({step, generation}, return_when=asyncio.FIRST_COMPLETED)
        if step.done():
            yield _ndjson_line(step.result())
        else:
            step.cancel()
    try:
        result = generation.result()
    except _GenerationRefused as refusal:
        yield _ndjson_line({"event": "refused", **_refused_response(refusal)})
        return
    except Exception:
        yield _ndjson_line({"event": "error", "error": "model_service_error"})
        return
    if not result.ok:
        yield _ndjson_line({"event": "error", "error": "model_service_error"})
        return
    response = await run_in_threadpool(_generation_response, result)
    yield _ndjson_line({"event": "result", **response})


def _ndjson_line(event: Dict[str, Any]) -> bytes:
    return (json.dumps(event, default=str) + "\n").encode("utf-8")


def _load_by_hand(provider: str) -> Dict[str, Any]:
    with gpu_work("image"):
        return _load_model(provider, for_job=False)


@app.post("/provider/load")
async def provider_load(request: Request, request_body: ProviderLoadRequestBody):
    if not is_image_generation_enabled():
        raise HTTPException(status_code=503, detail="model_unavailable")
    payload = request_body.model_dump(exclude_unset=True, by_alias=True)
    provider = _provider_name(payload.get("provider") if isinstance(payload, dict) else None)
    _set_model_operation("loading", provider)
    try:
        local_status = _local_model_status(provider)
        if not local_status.get("complete", True):
            raise HTTPException(status_code=503, detail="model_unavailable")
        try:
            result = await run_in_threadpool(_load_by_hand, provider)
        except GpuTaken as exc:
            return {"ok": False, "provider": provider, "error": str(exc), "status": image_model_status(provider)}
        except ImageLoadBudgetError as exc:
            # Answered, not failed: error bodies are replaced with codes, and this reason is the user's to act on.
            return {"ok": False, "provider": provider, "error": exc.user_message,
                    "status": image_model_status(provider)}
        if result.get("ok") is False:
            raise HTTPException(status_code=500, detail="model_service_error")
        return {**result, "status": image_model_status(provider)}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="model_service_error") from exc
    finally:
        _set_model_operation("idle")


@app.post("/provider/unload")
async def provider_unload(request: Request, request_body: ProviderUnloadRequestBody):
    payload = request_body.model_dump(exclude_unset=True, by_alias=True)
    provider = _provider_name(payload.get("provider") if isinstance(payload, dict) else None)
    _forget_song(provider)
    _set_model_operation("unloading", provider)
    try:
        result = await run_in_threadpool(unload_image_provider, provider)
        if result.get("ok") is False:
            raise HTTPException(status_code=500, detail="model_service_error")
        return {**result, "status": image_model_status(provider)}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="model_service_error") from exc
    finally:
        _set_model_operation("idle")


@app.post("/provider/unload_all")
async def provider_unload_all():
    _forget_song()
    _set_model_operation("unloading")
    try:
        return await run_in_threadpool(unload_all_image_providers)
    finally:
        _set_model_operation("idle")


@app.post("/provider/make-room")
async def provider_make_room():
    """For the swap controller, while music holds the graphics card's lock: nothing is being painted then."""
    return await run_in_threadpool(_make_room_for_song)
