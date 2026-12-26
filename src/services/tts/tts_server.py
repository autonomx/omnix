from __future__ import annotations

import logging

import base64
import asyncio
import io
import json
import os
import sys
import threading
import time
import traceback
import uuid
import wave
from pathlib import Path
from typing import Annotated, Any, Dict, List

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.config.env import env_int, environment
from app.config.runtime import DevicePermitSettings
from app.persistence.database import default_database
from app.persistence.device_permits import (
    DevicePermitError,
    DevicePermitUnavailable,
    configure_default_device_permit_service,
    device_permit_slot,
)
from app.runtime.model_executor import ModelExecutor
from app.runtime.paths import VOICE_CLONES_DIR
from app.runtime.gpu_lock import music_has_gpu
from app.runtime.net import bind_host
from app.security.model_service import ModelServiceMiddleware
from app.providers.voice_debug import text_fingerprint, voice_debug_log, voice_debug_log_path
from app.providers.tts_generation_parameters import generation_overrides
from services.tts.tts_engine_warm import warm_loaded_engine
from services.tts.tts_gpu import PARKED_STATUS, VoiceOnCard, VoiceParked
from services.tts.tts_trial_takes import install_trial_takes
from services.tts.tts_port_preflight import _preflight_tts_port
from services.tts.tts_requests import (
    MAX_TTS_TEXT_CHARS as MAX_TTS_TEXT_CHARS,
    TtsGenerateRequest,
    TtsGenerateStreamRequest,
    TtsGenerationParametersRequest,
    TtsParkRequest,
    TtsProviderSelectRequest,
    TtsVoiceCloneRequest,
    TtsWarmVoiceRequest,
)

logger = logging.getLogger(__name__)

# A call's warm-up only takes a free moment: a busy engine is already speaking.
VOICE_WARM_PERMIT_SECONDS = 0.2

app = FastAPI(title="Omnix TTS Service", version="1.0")
app.add_middleware(ModelServiceMiddleware)




_MAX_VOICE_CLONE_BYTES = 25 * 1024 * 1024

_TTS_PROVIDER: Any = None
_TTS_PROVIDER_ERROR: str = ""
_TTS_PROVIDER_NAME: str = "faster-qwen3-tts"
_TTS_MODEL_OWNER_GUARD: Any = None
# Serializes engine switches: one engine is loaded at a time.
_TTS_SWITCH_LOCK = threading.Lock()

# Generations running on the loaded engine. A switch lets them finish before it unloads the engine,
# for at most this long; meanwhile new requests that are not live speech hear "engine loading" (409)
# and wait. Live speech is never held back: a switch it asks for cuts the wait short.
SWITCH_DRAIN_SECONDS = env_int("OMNIX_TTS_SWITCH_DRAIN_SECONDS", 120, minimum=0, maximum=900)
_IN_FLIGHT = threading.Condition()
_IN_FLIGHT_COUNT = 0
_DRAINING = False
_URGENT_SWITCHES = 0
# The engine beside a song that is being made: whether it is parked, who asked it to speak, and the lock for loads.
_ON_CARD = VoiceOnCard()


class EngineLoading(RuntimeError):
    """An engine switch is under way; a request that is not live speech waits for it."""


def _begin_generation(*, realtime: bool = False, purpose: str | None = None) -> None:
    """Count a generation on the loaded engine; refused while a switch drains, unless it is live speech.

    ``purpose`` is given for speech that somebody asked for (it keeps a song from parking the engine)."""
    global _IN_FLIGHT_COUNT
    with _IN_FLIGHT:
        if _ON_CARD.parked:
            raise VoiceParked()
        if _DRAINING and not realtime:
            raise EngineLoading("an engine switch is waiting for running generations to finish")
        _IN_FLIGHT_COUNT += 1
        _ON_CARD.begin(purpose)


def _end_generation(purpose: str | None = None) -> None:
    global _IN_FLIGHT_COUNT
    with _IN_FLIGHT:
        _ON_CARD.end(purpose)
        _IN_FLIGHT_COUNT = max(0, _IN_FLIGHT_COUNT - 1)
        _IN_FLIGHT.notify_all()


def _drain_generations(timeout_seconds: float) -> int:
    """Hold back new generations and wait for running ones; returns how many were still running."""
    global _DRAINING
    deadline = time.monotonic() + max(0.0, timeout_seconds)
    with _IN_FLIGHT:
        _DRAINING = True
        while _IN_FLIGHT_COUNT and not _URGENT_SWITCHES:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            _IN_FLIGHT.wait(remaining)
        return _IN_FLIGHT_COUNT


def _stop_draining() -> None:
    global _DRAINING
    with _IN_FLIGHT:
        _DRAINING = False
        _IN_FLIGHT.notify_all()


def _provider_payload_ok(details: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return {
        "ok": True,
        "provider": _TTS_PROVIDER_NAME,
        "error": "",
        "details": dict(details or {}),
    }


def _provider_payload_fail(error: str, details: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return {
        "ok": False,
        "provider": _TTS_PROVIDER_NAME,
        "error": str(error),
        "details": dict(details or {}),
    }


def _load_provider(name: str) -> Any:
    """Construct one local TTS engine from its settings, without loading it."""
    from app.providers.audio_registry import get_audio_registry
    from app.providers.catalog import LOCAL_DEVICE, provider_supports
    from app.settings.access import load_settings

    if not provider_supports(name, LOCAL_DEVICE, "tts"):
        raise ValueError(f"{name!r} is not a local TTS engine")
    settings = load_settings() or {}
    provider = get_audio_registry().create_tts_provider(name, config=dict(settings.get(name) or {}))
    if provider is None:
        raise RuntimeError(f"TTS provider {name} could not be constructed")
    return provider


def _configured_provider_name() -> str:
    from app.providers.service import selected_tts_provider_id

    return selected_tts_provider_id()


def initialize_tts_provider(name: str | None = None) -> Dict[str, Any]:
    global _TTS_PROVIDER, _TTS_PROVIDER_ERROR, _TTS_PROVIDER_NAME
    try:
        _TTS_PROVIDER_NAME = name or _configured_provider_name()
        provider = _load_provider(_TTS_PROVIDER_NAME)
        startup_result: Dict[str, Any] = {}
        if hasattr(provider, "start"):
            with _ON_CARD.loading(_TTS_PROVIDER_NAME):
                startup_result = provider.start() or {}
            if not startup_result.get("running", False):
                raise RuntimeError(startup_result.get("error") or startup_result.get("message") or "provider_start_failed")

        _TTS_PROVIDER = provider
        _TTS_PROVIDER_ERROR = ""
        details: Dict[str, Any] = {}
        try:
            details["provider_class"] = type(_TTS_PROVIDER).__name__
            details["provider_name"] = getattr(_TTS_PROVIDER, "provider_name", _TTS_PROVIDER_NAME)
            details["configured_model"] = getattr(_TTS_PROVIDER, "_model_config", {}).get("model_name", "")
            details["configured_device"] = getattr(_TTS_PROVIDER, "device", "")
            if hasattr(_TTS_PROVIDER, "get_runtime_status"):
                details["runtime_status"] = _TTS_PROVIDER.get_runtime_status()
            if startup_result:
                details["startup"] = startup_result
        except Exception:
            logger.debug("suppressed error in %s", "initialize_tts_provider", exc_info=True)
        return _provider_payload_ok(details)
    except Exception as exc:
        _TTS_PROVIDER = None
        _TTS_PROVIDER_ERROR = f"{type(exc).__name__}: {exc}"
        return _provider_payload_fail(
            _TTS_PROVIDER_ERROR,
            {"traceback": traceback.format_exc(limit=8)},
        )


def _claim_tts_model_owner() -> None:
    global _TTS_MODEL_OWNER_GUARD
    permit_config = DevicePermitSettings.from_environment(environment())
    service = configure_default_device_permit_service(
        default_database(),
        device_id=permit_config.device_id,
        capacities={
            model_class: (capacity, reserved)
            for model_class, capacity, reserved in permit_config.capacities
        },
        lease_seconds=permit_config.lease_seconds,
        tts_model_owner=permit_config.tts_model_owner,
    )
    if _TTS_MODEL_OWNER_GUARD is None:
        _TTS_MODEL_OWNER_GUARD = service.hold_model_owner(
            "tts",
            holder_id=f"tts-server:{os.getpid()}",
            process_role="tts-server",
        )


def _handle_tts_model_owner_loss(provider: Any, guard: Any) -> None:
    global _TTS_PROVIDER, _TTS_PROVIDER_ERROR, _TTS_MODEL_OWNER_GUARD
    stop = getattr(provider, "stop", None)
    if callable(stop):
        stop()
    if _TTS_PROVIDER is provider:
        _TTS_PROVIDER = None
        _TTS_PROVIDER_ERROR = "local TTS model-owner lease was lost"
    if _TTS_MODEL_OWNER_GUARD is guard:
        _TTS_MODEL_OWNER_GUARD = None


def select_tts_provider(name: str, *, realtime: bool = False) -> dict[str, Any]:
    """Serve ``name``: let running generations finish, unload the current engine, then load the new one.

    A switch for live speech (``realtime``) does not wait for running generations, and cuts short a
    switch already waiting for them: someone is listening.
    """
    global _TTS_PROVIDER, _TTS_PROVIDER_ERROR, _URGENT_SWITCHES
    from app.providers.catalog import LOCAL_DEVICE, provider_supports

    if not provider_supports(name, LOCAL_DEVICE, "tts"):
        # Checked before unloading: a bad name must not leave the service empty.
        raise ValueError(f"{name!r} is not a local TTS engine")
    if realtime:
        with _IN_FLIGHT:
            _URGENT_SWITCHES += 1
            _IN_FLIGHT.notify_all()
    try:
        with _TTS_SWITCH_LOCK:
            if _TTS_PROVIDER is not None and _TTS_PROVIDER_NAME == name:
                return get_tts_service_status()
            try:
                return _switch_engine(name, drain_seconds=0.0 if realtime else SWITCH_DRAIN_SECONDS)
            finally:
                _stop_draining()
    finally:
        if realtime:
            with _IN_FLIGHT:
                _URGENT_SWITCHES -= 1


def _switch_engine(name: str, *, drain_seconds: float) -> dict[str, Any]:
    """Unload the current engine and load ``name`` (the caller holds the switch lock)."""
    global _TTS_PROVIDER, _TTS_PROVIDER_ERROR
    if _TTS_PROVIDER is not None:
        still_running = _drain_generations(drain_seconds)
        if still_running:
            voice_debug_log("tts", "tts_switch_interrupts_generations", provider=name, running=still_running)
    previous, _TTS_PROVIDER = _TTS_PROVIDER, None
    # Before stopping the old engine (a Fish process can take a while to end): a pinned request in
    # between hears "loading" (409, it waits), not "unavailable".
    _TTS_PROVIDER_ERROR = f"switching to {name}"
    stop = getattr(previous, "stop", None)
    if callable(stop):
        stop()
    if _ON_CARD.parked and _TTS_MODEL_OWNER_GUARD is None:
        _claim_tts_model_owner()  # its place was lost while the engine was parked
    status = initialize_tts_provider(name)
    if status.get("ok"):
        _ON_CARD.back()
    guard = _TTS_MODEL_OWNER_GUARD
    if status.get("ok") and guard is not None:
        provider = _TTS_PROVIDER
        if not guard.set_on_lost(lambda: _handle_tts_model_owner_loss(provider, guard)):
            status = get_tts_service_status()
    voice_debug_log("tts", "tts_provider_selected", provider=name, provider_ready=bool(status.get("ok")),
                    provider_error=status.get("error", ""))
    return status


class EngineSwapped(RuntimeError):
    """A voice tool has swapped another engine in; non-live requests wait instead of switching."""


# The swap the controller started (Voice Studio Phase 1 §6): which engine it swapped in,
# under which fence token, and which engine to restore. Live speech interrupts it.
_SWAP_LOCK = threading.Lock()
_SWAP: dict[str, Any] = {"fence": None, "engine": "", "restore": "", "interrupted": False}


def _swap_snapshot() -> dict[str, Any]:
    with _SWAP_LOCK:
        return dict(_SWAP)


def _park_engine(turn: int, quiet_seconds: float) -> dict[str, Any]:
    """Unload the engine for a song, keeping this service's place as owner. Refused while anything runs on it, when
    somebody was listening a moment ago, and when no song has the card."""
    global _TTS_PROVIDER, _TTS_PROVIDER_ERROR
    with _TTS_SWITCH_LOCK:
        if _ON_CARD.parked:
            _ON_CARD.turn = turn
            return {"ok": True}
        if not music_has_gpu():
            return {"ok": False, "code": "no_song"}
        if _swap_snapshot()["fence"] is not None:
            return {"ok": False, "code": "swapped"}
        provider = _TTS_PROVIDER
        # The voices stay listed while the engine is away.
        speakers = list(provider.get_speakers() or []) if hasattr(provider, "get_speakers") else []
        with _IN_FLIGHT:
            if _IN_FLIGHT_COUNT or not _ON_CARD.park(turn, speakers, quiet_seconds):
                return {"ok": False, "code": "speaking"}
        _TTS_PROVIDER, _TTS_PROVIDER_ERROR = None, "the voice engine is unloaded while a song is made"
        stop = getattr(provider, "stop", None)
        if callable(stop):
            stop()
    voice_debug_log("tts", "tts_engine_parked", provider=_TTS_PROVIDER_NAME, turn=turn)
    return {"ok": True}


def _parked_response(trace_id: str) -> JSONResponse:
    return JSONResponse({"success": False, "error": "music_has_gpu", "trace_id": trace_id},
                        status_code=PARKED_STATUS, headers={"X-Omnix-Voice-Trace": trace_id})


def _ensure_provider(name: str, *, realtime: bool = False, purpose: str = "call") -> None:
    """Serve the engine a request names; an empty name accepts the current one.

    Outside a swap this switches engines as before. During a swap only live
    speech switches (it interrupts the swap and gets the selected engine back);
    any other request for a different engine is refused (409) and waits.

    A parked engine comes back for a call, and for anyone once music has let go of the card; until then a reply or a
    job gets ``VoiceParked`` and music leaves after its take.
    """
    if _ON_CARD.asked(purpose):
        _ON_CARD.may_load(purpose)
        select_tts_provider(name or _TTS_PROVIDER_NAME, realtime=purpose == "call")
        return
    if not name or name == _TTS_PROVIDER_NAME:
        return
    with _SWAP_LOCK:
        swapping = _SWAP["fence"] is not None
        if swapping and realtime:
            _SWAP.update(fence=None, engine="", restore="", interrupted=True)
            voice_debug_log("tts", "tts_swap_interrupted_by_live_speech", requested=name)
        elif swapping:
            raise EngineSwapped(f"{_TTS_PROVIDER_NAME} is swapped in for a voice tool; {name} waits")
    select_tts_provider(name, realtime=realtime)


def _gpu_memory() -> dict[str, Any]:
    """Used and free memory on the accelerator: a CUDA device's VRAM, or Apple Silicon's unified memory."""
    from app.providers.gpu_report import gpu_memory

    return gpu_memory()


def get_tts_service_status() -> Dict[str, Any]:
    if _TTS_PROVIDER is not None:
        details: Dict[str, Any] = {}
        try:
            details["provider_class"] = type(_TTS_PROVIDER).__name__
            details["provider_name"] = getattr(_TTS_PROVIDER, "provider_name", _TTS_PROVIDER_NAME)
            details["configured_model"] = getattr(_TTS_PROVIDER, "_model_config", {}).get("model_name", "")
            details["configured_device"] = getattr(_TTS_PROVIDER, "device", "")
            if hasattr(_TTS_PROVIDER, "get_runtime_status"):
                details["runtime_status"] = _TTS_PROVIDER.get_runtime_status()
        except Exception:
            logger.debug("suppressed error in %s", "get_tts_service_status", exc_info=True)
        return _provider_payload_ok(details)
    return _provider_payload_fail(_TTS_PROVIDER_ERROR or "provider_not_initialized")


def _require_provider() -> Any:
    if _TTS_PROVIDER is None:
        raise RuntimeError(_TTS_PROVIDER_ERROR or "provider_not_initialized")
    return _TTS_PROVIDER


def _wav_response_from_base64(audio_base64: str, media_type: str = "audio/wav") -> Response:
    return Response(content=base64.b64decode(audio_base64), media_type=media_type)


def _pcm16_chunks_to_wav_response(chunks: List[bytes], sample_rate: int) -> Response:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"".join(chunks))
    return Response(content=buffer.getvalue(), media_type="audio/wav")


def _request_trace_id(value: str, prefix: str) -> str:
    candidate = str(value or "").strip()
    return candidate[:180] if candidate else f"{prefix}:{uuid.uuid4()}"


def _voice_reference_snapshot(speaker: str) -> dict[str, Any]:
    clone_dir = Path(VOICE_CLONES_DIR).resolve()
    requested = clone_dir / f"{speaker}.wav" if speaker else None
    default_ref = clone_dir / "default_ref.wav"
    wav_files = sorted(
        (path for path in clone_dir.glob("*.wav") if path.is_file()),
        key=lambda path: path.name.casefold(),
    ) if clone_dir.is_dir() else []

    resolved: Path | None = None
    strategy = "none"
    if requested is not None and requested.is_file():
        resolved = requested
        strategy = "exact_speaker"
    elif default_ref.is_file():
        resolved = default_ref
        strategy = "default_ref_fallback"
    elif wav_files:
        resolved = wav_files[0]
        strategy = "first_wav_fallback"

    return {
        "cwd": str(Path.cwd()),
        "voice_clones_dir": str(clone_dir),
        "voice_clones_dir_exists": clone_dir.is_dir(),
        "requested_speaker": speaker,
        "requested_path": str(requested) if requested is not None else "",
        "requested_path_exists": bool(requested and requested.is_file()),
        "resolution_strategy": strategy,
        "resolved_reference_path": str(resolved) if resolved is not None else "",
        "resolved_reference_name": resolved.name if resolved is not None else "",
        "resolved_reference_bytes": resolved.stat().st_size if resolved is not None else 0,
        "available_wav_files": [path.name for path in wav_files[:100]],
        "available_wav_count": len(wav_files),
    }


def _trace_response(response: Response, trace_id: str) -> Response:
    response.headers["X-Omnix-Voice-Trace"] = trace_id
    return response


_SYNTHESIS: ModelExecutor | None = None


def _synthesis() -> ModelExecutor:
    """Model calls run on their own pool (WP-7.1); device permits still gate the GPU."""
    global _SYNTHESIS
    if _SYNTHESIS is None:
        _SYNTHESIS = ModelExecutor(
            "tts-synthesis",
            env_int("OMNIX_TTS_SYNTHESIS_WORKERS", 8, minimum=1, maximum=64),
        )
    return _SYNTHESIS


async def _enter_device_permit(permit: Any) -> None:
    """Acquire without leaking a late grant if the request is cancelled."""
    acquire_task = asyncio.create_task(asyncio.to_thread(permit.__enter__))
    try:
        await asyncio.shield(acquire_task)
    except asyncio.CancelledError:
        try:
            await asyncio.shield(acquire_task)
        except Exception as exc:
            # No permit was granted, so there is nothing to release.
            voice_debug_log(
                "tts",
                "tts_device_permit_cancelled_acquire_failed",
                error_type=type(exc).__name__,
            )
        else:
            await asyncio.shield(asyncio.to_thread(permit.__exit__, None, None, None))
        raise


@app.on_event("startup")
async def on_startup() -> None:
    global _TTS_PROVIDER, _TTS_PROVIDER_ERROR, _TTS_MODEL_OWNER_GUARD
    try:
        # Provider settings live in PostgreSQL and are read in the local
        # workspace: the same bootstrap as the gateway, then the settings service.
        from app.persistence.startup import bootstrap_postgresql_runtime
        from app.settings.access import install_database_settings_service

        bootstrap_postgresql_runtime(default_database())
        install_database_settings_service(default_database())
        _claim_tts_model_owner()
        status = initialize_tts_provider()
        if status.get("ok") and _TTS_MODEL_OWNER_GUARD is not None:
            provider = _TTS_PROVIDER
            guard = _TTS_MODEL_OWNER_GUARD
            if not guard.set_on_lost(
                lambda: _handle_tts_model_owner_loss(provider, guard)
            ):
                status = get_tts_service_status()
        if not status.get("ok"):
            guard, _TTS_MODEL_OWNER_GUARD = _TTS_MODEL_OWNER_GUARD, None
            if guard is not None:
                guard.close()
    except Exception as exc:
        _TTS_PROVIDER = None
        _TTS_PROVIDER_ERROR = f"{type(exc).__name__}: {exc}"
        guard, _TTS_MODEL_OWNER_GUARD = _TTS_MODEL_OWNER_GUARD, None
        if guard is not None:
            guard.close()
        status = _provider_payload_fail(_TTS_PROVIDER_ERROR)
    voice_debug_log(
        "tts",
        "tts_service_started",
        trace_id="tts-service-startup",
        provider=_TTS_PROVIDER_NAME,
        provider_ready=bool(status.get("ok")),
        provider_error=status.get("error", ""),
        log_path=voice_debug_log_path("tts"),
        **_voice_reference_snapshot("default"),
    )
    if status.get("ok"):
        print(f"[TTS SERVER] READY provider={_TTS_PROVIDER_NAME}")
        threading.Thread(target=warm_loaded_engine, args=(_TTS_PROVIDER,), name="omnix-tts-engine-warm", daemon=True,
                         kwargs={"begin": _begin_generation, "end": _end_generation}).start()
    else:
        print(f"[TTS SERVER] NOT READY provider={_TTS_PROVIDER_NAME} error={status.get('error')}")


@app.on_event("shutdown")
async def on_shutdown() -> None:
    global _TTS_PROVIDER, _TTS_MODEL_OWNER_GUARD, _SYNTHESIS
    synthesis, _SYNTHESIS = _SYNTHESIS, None
    if synthesis is not None:
        synthesis.shutdown()
    provider, _TTS_PROVIDER = _TTS_PROVIDER, None
    stop = getattr(provider, "stop", None)
    if callable(stop):
        stop()
    guard, _TTS_MODEL_OWNER_GUARD = _TTS_MODEL_OWNER_GUARD, None
    if guard is not None:
        guard.close()


@app.get("/health")
def health() -> Dict[str, Any]:
    status = get_tts_service_status()
    on_card = _ON_CARD.report()
    # Parked is not a fault while the song has the card: the engine comes back for a call, and by itself after it.
    away = on_card["parked"] and music_has_gpu()
    ok = status["ok"] or away
    return {
        "ok": ok,
        "provider": status["provider"],
        "error": "" if ok else "model_unavailable",
        "status": "parked" if away else "ready" if ok else "not_ready",
        **on_card,
        "details": {key: status["details"][key] for key in
                    ("provider_class", "provider_name", "configured_model", "configured_device")
                    if key in status["details"]},
        # False while the engine is chosen but its model isn't in memory: the first words would load it.
        "model_loaded": False if on_card["parked"]
        else (status["details"].get("runtime_status") or {}).get("model_loaded"),
        # What the swap controller reads: the engine actually loaded, any swap, VRAM and host memory.
        "swap": _swap_snapshot(),
        "gpu": _gpu_memory(),
        "host": _host_memory(),
    }


@app.post("/api/tts/provider")
async def select_provider(request: TtsProviderSelectRequest) -> dict[str, Any]:
    """Load ``provider`` as the served engine, unloading the current one (refused during a swap)."""
    swap = _swap_snapshot()
    if swap["fence"] is not None and request.provider != _TTS_PROVIDER_NAME:
        return JSONResponse({"ok": False, "error": "engine_swapped", "swap": swap}, status_code=409)
    try:
        status = await asyncio.to_thread(select_tts_provider, request.provider)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not status.get("ok"):
        return JSONResponse(status, status_code=503)
    return status


class TtsSwapRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    fence_token: int = Field(ge=1)
    restore_provider: str = Field(default="", max_length=64)


def _host_memory() -> dict[str, Any]:
    """Host memory a load can still use (Windows: the commit left), when the platform reports it."""
    from app.models.host_memory import available_commit_bytes

    available = available_commit_bytes()
    return {} if available is None else {"commit_free_bytes": available}


@app.post("/api/tts/engine/swap")
async def swap_engine(request: TtsSwapRequest) -> dict[str, Any]:
    """The swap controller: unload the current engine and load ``provider`` under a fence token."""
    with _SWAP_LOCK:
        current = _SWAP["fence"]
        if current is not None and int(current) > request.fence_token:
            return JSONResponse({"ok": False, "error": "stale_fence", "swap": dict(_SWAP)}, status_code=409)
        _SWAP.update(fence=request.fence_token, engine=request.provider,
                     restore=request.restore_provider or _TTS_PROVIDER_NAME, interrupted=False)
    try:
        status = await asyncio.to_thread(select_tts_provider, request.provider)
    except ValueError as exc:
        with _SWAP_LOCK:
            _SWAP.update(fence=None, engine="", restore="")
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not status.get("ok"):
        with _SWAP_LOCK:
            _SWAP.update(fence=None, engine="", restore="")
        return JSONResponse({**status, "swap": _swap_snapshot()}, status_code=503)
    return {**status, "swap": _swap_snapshot(), "gpu": _gpu_memory()}


@app.post("/api/tts/engine/park")
async def park_engine(request: TtsParkRequest) -> dict[str, Any]:
    """The swap controller, once music has the card: unload the engine for a song. ``/api/tts/engine/restore`` brings
    it back. A refusal is an answer (``speaking``, ``no_song``, ``swapped``)."""
    answer = await asyncio.to_thread(_park_engine, request.fence_token, request.quiet_seconds)
    return {**answer, "gpu": _gpu_memory()}


@app.post("/api/tts/engine/restore")
async def restore_engine(request: TtsSwapRequest) -> dict[str, Any]:
    """End a swap: load ``provider`` (the selected engine) again. A newer fence is never undone."""
    with _SWAP_LOCK:
        current = _SWAP["fence"]
        if current is not None and int(current) > request.fence_token:
            return JSONResponse({"ok": False, "error": "stale_fence", "swap": dict(_SWAP)}, status_code=409)
    try:
        status = await asyncio.to_thread(select_tts_provider, request.provider)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with _SWAP_LOCK:
        if _SWAP["fence"] is None or int(_SWAP["fence"]) <= request.fence_token:
            if status.get("ok"):
                _SWAP.update(fence=None, engine="", restore="", interrupted=False)
            else:
                # The swap stays open until the selected engine is back: the controller retries the restore
                # (a load refused for host memory succeeds once memory frees), and live speech still interrupts.
                _SWAP.update(fence=request.fence_token, engine=request.provider, restore=request.provider)
    if not status.get("ok"):
        return JSONResponse({**status, "swap": _swap_snapshot()}, status_code=503)
    return {**status, "swap": _swap_snapshot(), "gpu": _gpu_memory()}


@app.get("/api/tts/speakers")
async def speakers() -> Dict[str, Any]:
    return await _synthesis().run(_speakers)


def _speakers() -> dict[str, Any]:
    trace_id = _request_trace_id("", "tts-speakers")
    if _ON_CARD.parked:
        return {"success": True, "provider": _TTS_PROVIDER_NAME, "speakers": _ON_CARD.speakers}
    try:
        provider = _require_provider()
        if hasattr(provider, "get_speakers"):
            result = provider.get_speakers()
            voice_debug_log(
                "tts",
                "tts_speakers_listed",
                trace_id=trace_id,
                speaker_ids=[
                    str(row.get("id") or row.get("name") or "")
                    for row in (result or [])
                    if isinstance(row, dict)
                ][:100],
                **_voice_reference_snapshot("default"),
            )
            return {
                "success": True,
                "provider": _TTS_PROVIDER_NAME,
                "speakers": result or [],
            }
        return {
            "success": True,
            "provider": _TTS_PROVIDER_NAME,
            "speakers": ["default"],
        }
    except Exception as exc:
        voice_debug_log(
            "tts",
            "tts_speakers_failed",
            trace_id=trace_id,
            error=exc,
        )
        raise HTTPException(status_code=503, detail="model_unavailable") from exc


@app.post("/api/tts/generate_audio")
async def generate_audio(
    request: TtsGenerateRequest,
    accept: Annotated[str | None, Header()] = None,
):
    """Synthesise one utterance. ``Accept: audio/wav`` returns the WAV bytes
    (WP-7.3); otherwise the JSON result carries them base64-encoded."""
    wants_wav = "audio/wav" in (accept or "").lower()
    return await _synthesis().run(_generate_audio, request, wants_wav)


@app.post("/api/tts/generation_parameters")
def generation_parameters(request: TtsGenerationParametersRequest) -> dict[str, Any]:
    """The complete settings a synthesis with these overrides would use, for render cache identity."""
    try:
        _ensure_provider(request.provider, purpose=request.purpose)
        provider = _require_provider()
    except EngineSwapped as exc:
        raise HTTPException(status_code=409, detail="engine_swapped") from exc
    except VoiceParked as exc:
        raise HTTPException(status_code=PARKED_STATUS, detail="music_has_gpu") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="model_unavailable") from exc
    overrides = generation_overrides(request.parameters)
    # A span's delivery is its own part of the render identity, not a setting.
    overrides.pop("instruct", None)
    resolver = getattr(provider, "resolve_generation_parameters", None)
    resolved = resolver(overrides) if callable(resolver) else overrides
    return {"parameters": dict(resolved)}


def _wav_result_response(result: dict[str, Any], trace_id: str) -> Response:
    encoded = result.get("audio_base64") or result.get("audio") or ""
    headers = {"X-Omnix-Voice-Trace": trace_id}
    for header, key in (("X-Omnix-Sample-Rate", "sample_rate"), ("X-Omnix-Duration", "duration"),
                        ("X-Omnix-Generation-Strategy-Revision", "generation_strategy_revision")):
        if result.get(key) is not None:
            headers[header] = str(result[key])
    # The settings the model actually ran with: render provenance, not a guess.
    if isinstance(result.get("generation_parameters_used"), dict):
        headers["X-Omnix-Generation-Parameters"] = json.dumps(
            result["generation_parameters_used"], sort_keys=True, separators=(",", ":"), default=str,
        )
    return Response(content=base64.b64decode(encoded), media_type="audio/wav", headers=headers)


def _generate_audio(request: TtsGenerateRequest, wants_wav: bool = False):
    trace_id = _request_trace_id(request.trace_id, "tts-audio")
    started_at = time.perf_counter()
    snapshot = _voice_reference_snapshot(request.speaker)
    voice_debug_log(
        "tts",
        "tts_audio_request_received",
        trace_id=trace_id,
        speaker=request.speaker,
        language=request.language,
        text_chars=len(request.text),
        text_fingerprint=text_fingerprint(request.text),
        **snapshot,
    )
    if request.require_loaded and request.provider and request.provider != _TTS_PROVIDER_NAME:
        voice_debug_log("tts", "tts_audio_engine_not_loaded", trace_id=trace_id,
                        requested=request.provider, loaded=_TTS_PROVIDER_NAME)
        return JSONResponse(
            {"success": False, "error": "engine_not_loaded", "requested": request.provider,
             "loaded": _TTS_PROVIDER_NAME or "", "trace_id": trace_id},
            status_code=409,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )
    try:
        try:
            _ensure_provider(request.provider, purpose=request.purpose)
        except EngineSwapped as exc:
            return JSONResponse(
                {"success": False, "error": "engine_swapped", "detail": str(exc),
                 "loaded": _TTS_PROVIDER_NAME or "", "trace_id": trace_id},
                status_code=409,
                headers={"X-Omnix-Voice-Trace": trace_id, "Retry-After": "5"},
            )
        if _TTS_PROVIDER is None and str(_TTS_PROVIDER_ERROR or "").startswith("switching to"):
            # The engine is still loading (a swap or a switch): a pinned job waits, it does not fail.
            return _engine_loading_response(trace_id)
        try:
            _begin_generation(purpose=request.purpose)
        except EngineLoading:
            # A switch is letting running generations finish: this one waits for the next engine.
            return _engine_loading_response(trace_id)
        try:
            return _generate_on_engine(request, wants_wav, trace_id, started_at, snapshot)
        finally:
            _end_generation(request.purpose)
    except VoiceParked:
        return _parked_response(trace_id)
    except Exception as exc:
        voice_debug_log(
            "tts",
            "tts_audio_failed",
            trace_id=trace_id,
            speaker=request.speaker,
            elapsed_ms=round((time.perf_counter() - started_at) * 1000, 3),
            error=exc,
            **snapshot,
        )
        return JSONResponse(
            {
                "success": False,
                "provider": _TTS_PROVIDER_NAME,
                "error": "model_service_error",
                "trace_id": trace_id,
            },
            status_code=500,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )


def _engine_loading_response(trace_id: str) -> JSONResponse:
    return JSONResponse(
        {"success": False, "error": "engine_loading", "loaded": "", "requested": _TTS_PROVIDER_NAME or "",
         "trace_id": trace_id},
        status_code=409,
        headers={"X-Omnix-Voice-Trace": trace_id, "Retry-After": "5"},
    )


def _generate_on_engine(request: TtsGenerateRequest, wants_wav: bool, trace_id: str, started_at: float,
                        snapshot: dict[str, Any]):
    """One utterance on the loaded engine (counted as running, so a switch lets it finish)."""
    provider = _require_provider()

    blend: dict[str, Any] = {}
    if request.speaker_blend:
        from app.providers.catalog import VOICE_BLEND, provider_supports

        if not provider_supports(_TTS_PROVIDER_NAME, VOICE_BLEND, "tts"):
            return JSONResponse({"success": False, "error": "voice_blend_unsupported",
                                 "provider": _TTS_PROVIDER_NAME, "trace_id": trace_id}, status_code=422,
                                headers={"X-Omnix-Voice-Trace": trace_id})
        blend["speaker_blend"] = [part.model_dump() for part in request.speaker_blend]
    if hasattr(provider, "generate_audio"):
        result = provider.generate_audio(
            text=request.text,
            speaker=request.speaker,
            language=request.language,
            voice_trace_id=trace_id,
            **generation_overrides(request.parameters),
            **blend,
        )
    elif hasattr(provider, "generate_tts"):
        result = provider.generate_tts(
            text=request.text,
            speaker=request.speaker,
            language=request.language,
        )
    else:
        voice_debug_log(
            "tts",
            "tts_audio_provider_missing",
            trace_id=trace_id,
            provider_class=type(provider).__name__,
        )
        return JSONResponse(
            {"success": False, "error": "provider_missing_generate_audio", "trace_id": trace_id},
            status_code=500,
        )

    voice_debug_log(
        "tts",
        "tts_audio_completed",
        trace_id=trace_id,
        elapsed_ms=round((time.perf_counter() - started_at) * 1000, 3),
        success=bool(result.get("success")) if isinstance(result, dict) else None,
        is_fallback=bool(result.get("is_fallback")) if isinstance(result, dict) else None,
        error=result.get("error") if isinstance(result, dict) else None,
        resolution_strategy=snapshot["resolution_strategy"],
        resolved_reference_path=snapshot["resolved_reference_path"],
    )

    if isinstance(result, dict) and result.get("is_fallback"):
        return JSONResponse(
            {
                "success": False,
                "provider": _TTS_PROVIDER_NAME,
                "error": "tts_model_unavailable",
                "details": result,
                "trace_id": trace_id,
            },
            status_code=503,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )

    if isinstance(result, dict) and not result.get("success", False):
        result = {**result, "trace_id": trace_id}
        return JSONResponse(
            result,
            status_code=503,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )

    if isinstance(result, dict) and wants_wav:
        return _wav_result_response(result, trace_id)
    if isinstance(result, dict):
        result = {**result, "trace_id": trace_id}
    return result


@app.post("/api/tts/generate_stream_audio")
async def generate_stream_audio(request: TtsGenerateStreamRequest):
    return await _synthesis().run(_generate_stream_audio, request)


def _generate_stream_audio(request: TtsGenerateStreamRequest):
    trace_id = _request_trace_id(request.trace_id, "tts-stream")
    started_at = time.perf_counter()
    snapshot = _voice_reference_snapshot(request.speaker)
    voice_debug_log(
        "tts",
        "tts_stream_request_received",
        trace_id=trace_id,
        speaker=request.speaker,
        language=request.language,
        text_chars=len(request.text),
        text_fingerprint=text_fingerprint(request.text),
        chunk_size=request.chunk_size,
        **snapshot,
    )
    provider = None
    try:
        # Streamed speech is someone listening now: it interrupts a voice-tool swap.
        _ensure_provider(request.provider, realtime=True, purpose=request.purpose)
        provider = _require_provider()
        if not hasattr(provider, "generate_audio_stream"):
            voice_debug_log(
                "tts",
                "tts_stream_provider_missing",
                trace_id=trace_id,
                provider_class=type(provider).__name__,
            )
            return JSONResponse(
                {"success": False, "error": "provider_missing_generate_audio_stream", "trace_id": trace_id},
                status_code=500,
                headers={"X-Omnix-Voice-Trace": trace_id},
            )

        pcm_chunks: List[bytes] = []
        sample_rate = 24000
        print(
            f"[TTS SERVER] generate_stream_audio speaker={request.speaker!r} "
            f"language={request.language!r} text_len={len(request.text)} trace_id={trace_id}"
        )

        # Counted, so a switch lets it finish; never held back.
        _begin_generation(realtime=True, purpose=request.purpose)
        try:
            for audio_chunk, sr, timing in provider.generate_audio_stream(
                text=request.text,
                speaker=request.speaker,
                language=request.language,
                chunk_size=request.chunk_size,
                temperature=request.temperature,
                top_k=request.top_k,
                top_p=request.top_p,
                repetition_penalty=request.repetition_penalty,
                append_silence=request.append_silence,
                max_new_tokens=request.max_new_tokens,
                voice_trace_id=trace_id,
            ):
                if audio_chunk is None:
                    continue
                sample_rate = sr or sample_rate
                pcm = (audio_chunk * 32767).astype("int16").tobytes()
                pcm_chunks.append(pcm)
        finally:
            _end_generation(request.purpose)

        response = _pcm16_chunks_to_wav_response(pcm_chunks, sample_rate)
        voice_debug_log(
            "tts",
            "tts_stream_completed",
            trace_id=trace_id,
            speaker=request.speaker,
            elapsed_ms=round((time.perf_counter() - started_at) * 1000, 3),
            chunk_count=len(pcm_chunks),
            pcm_bytes=sum(len(chunk) for chunk in pcm_chunks),
            sample_rate=sample_rate,
            resolution_strategy=snapshot["resolution_strategy"],
            resolved_reference_path=snapshot["resolved_reference_path"],
        )
        return _trace_response(response, trace_id)
    except VoiceParked:
        return _parked_response(trace_id)
    except Exception as exc:
        print(f"[TTS SERVER] generate_stream_audio error: {exc}")
        print(traceback.format_exc())
        voice_debug_log(
            "tts",
            "tts_stream_failed",
            trace_id=trace_id,
            speaker=request.speaker,
            elapsed_ms=round((time.perf_counter() - started_at) * 1000, 3),
            provider_class=type(provider).__name__ if provider is not None else "",
            error=exc,
            traceback=traceback.format_exc(limit=12),
            **snapshot,
        )
        return JSONResponse(
            {
                "success": False,
                "provider": _TTS_PROVIDER_NAME,
                "error": "model_service_error",
                "trace_id": trace_id,
            },
            status_code=500,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )


@app.post("/api/tts/live-call/warm-voice")
async def warm_live_call_voice(request: TtsWarmVoiceRequest) -> dict[str, str]:
    """A call's warm-up: nothing when the voice is ready, and it gives way when the engine is busy.

    It never holds up a reply: live speech is ahead of it in the permit queue, and a busy engine means it is already
    speaking. Its answer is advice, so nothing here is an error for the caller.
    """
    if _ON_CARD.asked(request.purpose):
        # A call is about to begin: its voice comes back now, not at its first word.
        try:
            await asyncio.to_thread(lambda: _ensure_provider("", purpose=request.purpose))
        except VoiceParked:
            return {"status": "parked"}
    provider = _TTS_PROVIDER
    if provider is None or not hasattr(provider, "warm_voice"):
        return {"status": "unsupported"}
    if request.provider and request.provider != _TTS_PROVIDER_NAME:
        return {"status": "other_engine"}
    if await asyncio.to_thread(provider.voice_ready, request.speaker):
        return {"status": "ready"}
    permit = device_permit_slot("tts", priority="interactive", timeout_seconds=VOICE_WARM_PERMIT_SECONDS)
    try:
        await _enter_device_permit(permit)
    except DevicePermitError:  # includes the permit being unavailable
        return {"status": "busy"}
    try:
        try:
            _begin_generation()
        except (EngineLoading, VoiceParked):
            return {"status": "busy"}
        try:
            await asyncio.to_thread(provider.warm_voice, request.speaker, request.language, device_permit_held=True)
        finally:
            _end_generation()
    finally:
        await asyncio.to_thread(permit.__exit__, None, None, None)
    return {"status": "warmed"}


@app.post("/api/tts/live-call/stream")
async def generate_live_call_stream(request: TtsGenerateStreamRequest):
    """Stream little-endian PCM16 while holding admission through disconnect."""
    trace_id = _request_trace_id(request.trace_id, "tts-live-stream")
    # Live speech always wins: it interrupts a voice-tool swap.
    try:
        await asyncio.to_thread(lambda: _ensure_provider(request.provider, realtime=True, purpose=request.purpose))
    except VoiceParked:
        return _parked_response(trace_id)
    provider = _require_provider()
    if not hasattr(provider, "generate_audio_stream"):
        return JSONResponse(
            {"success": False, "error": "provider_missing_generate_audio_stream", "trace_id": trace_id},
            status_code=503,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )

    permit = device_permit_slot("tts", priority="realtime", timeout_seconds=1.0)
    try:
        await _enter_device_permit(permit)
    except DevicePermitUnavailable:
        return JSONResponse(
            {"success": False, "error": "tts_capacity_saturated", "trace_id": trace_id},
            status_code=429,
            headers={"Retry-After": "1", "X-Omnix-Voice-Trace": trace_id},
        )
    except DevicePermitError:
        return JSONResponse(
            {"success": False, "error": "tts_admission_unavailable", "trace_id": trace_id},
            status_code=503,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )

    # Counted until the stream is finalized, so a switch lets it finish; live speech is never held back.
    try:
        _begin_generation(realtime=True, purpose=request.purpose)
    except VoiceParked:  # a song parked the engine between the two: the caller asks again
        await asyncio.to_thread(permit.__exit__, None, None, None)
        return _parked_response(trace_id)
    decode = {} if request.parity_mode is None else {"parity_mode": request.parity_mode}
    try:
        stream = provider.generate_audio_stream(
            text=request.text,
            speaker=request.speaker,
            language=request.language,
            chunk_size=request.chunk_size,
            temperature=request.temperature,
            top_k=request.top_k,
            top_p=request.top_p,
            repetition_penalty=request.repetition_penalty,
            append_silence=request.append_silence,
            max_new_tokens=request.max_new_tokens,
            voice_trace_id=trace_id,
            _device_permit_held=True,
            **decode,
        )
    except Exception:
        _end_generation(request.purpose)
        await asyncio.to_thread(permit.__exit__, None, None, None)
        return JSONResponse(
            {"success": False, "error": "tts_provider_unavailable", "trace_id": trace_id},
            status_code=503,
            headers={"X-Omnix-Voice-Trace": trace_id},
        )

    release_lock = threading.Lock()
    permit_released = False

    def release_device_permit() -> None:
        nonlocal permit_released
        with release_lock:
            if permit_released:
                return
            permit_released = True
        permit.__exit__(None, None, None)

    finalization_lock = threading.Lock()
    stream_finalized = False

    def finalize_stream() -> None:
        nonlocal stream_finalized
        with finalization_lock:
            if stream_finalized:
                return
            stream_finalized = True
        try:
            close = getattr(stream, "close", None)
            if callable(close):
                close()
        finally:
            _end_generation(request.purpose)
            release_device_permit()

    def pcm_chunks():
        try:
            for audio_chunk, _sample_rate, _timing in stream:
                if audio_chunk is None:
                    continue
                import numpy as np

                pcm = np.asarray(audio_chunk, dtype=np.float32).reshape(-1)
                yield (np.clip(pcm, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        finally:
            finalize_stream()

    return StreamingResponse(
        pcm_chunks(),
        media_type="application/x-omnix-pcm16",
        headers={
            "X-Omnix-Audio-Format": "pcm_s16le",
            "X-Omnix-Sample-Rate": str(getattr(provider, "sample_rate", 24_000)),
            "X-Omnix-Channels": "1",
            "X-Omnix-Voice-Trace": trace_id,
        },
        background=BackgroundTask(finalize_stream),
    )


install_trial_takes(app, sys.modules[__name__])  # /api/tts/trial_takes: choosing a clone's section

@app.post("/api/tts/voice_clone")
async def voice_clone(
    voice_id: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    gender: Annotated[str, Form()] = "neutral",
    language: Annotated[str, Form()] = "en",
    ref_text: Annotated[str, Form()] = "",
):
    """Multipart upload: the reference audio plus its fields (WP-7.3).

    The gateway client always sent multipart; the endpoint used to expect a
    JSON body without the audio, so cloning over HTTP could not succeed.
    """
    audio = await file.read(_MAX_VOICE_CLONE_BYTES + 1)
    if len(audio) > _MAX_VOICE_CLONE_BYTES:
        raise HTTPException(status_code=413, detail="reference_audio_too_large")
    if not audio:
        raise HTTPException(status_code=422, detail="reference_audio_required")
    request = TtsVoiceCloneRequest(voice_id=voice_id, gender=gender, language=language, ref_text=ref_text)
    return await _synthesis().run(_voice_clone, request, audio)


def _voice_clone(request: TtsVoiceCloneRequest, audio_data: bytes):
    """Counted as running on the loaded engine, so a switch lets it finish (or it waits for the switch)."""
    try:
        _ensure_provider("", purpose="job")
        _begin_generation()
    except EngineLoading:
        return _engine_loading_response(_request_trace_id("", "tts-clone"))
    except VoiceParked:
        return _parked_response(_request_trace_id("", "tts-clone"))
    try:
        return _voice_clone_on_engine(request, audio_data)
    finally:
        _end_generation()


def _voice_clone_on_engine(request: TtsVoiceCloneRequest, audio_data: bytes):
    trace_id = _request_trace_id("", "tts-clone")
    voice_debug_log(
        "tts",
        "tts_voice_clone_requested",
        trace_id=trace_id,
        voice_id=request.voice_id,
        language=request.language,
        ref_text_chars=len(request.ref_text),
        ref_text_fingerprint=text_fingerprint(request.ref_text),
        voice_clones_dir=str(Path(VOICE_CLONES_DIR).resolve()),
    )
    try:
        provider = _require_provider()
        if not hasattr(provider, "voice_clone"):
            return JSONResponse(
                {"success": False, "error": "provider_missing_voice_clone", "trace_id": trace_id},
                status_code=500,
            )

        result = provider.voice_clone(
            voice_id=request.voice_id,
            audio_data=audio_data,
            ref_text=request.ref_text or None,
        )
        voice_debug_log(
            "tts",
            "tts_voice_clone_completed",
            trace_id=trace_id,
            voice_id=request.voice_id,
            success=bool(result.get("success")) if isinstance(result, dict) else None,
            error=result.get("error") if isinstance(result, dict) else None,
            **_voice_reference_snapshot(request.voice_id),
        )
        if isinstance(result, dict) and not result.get("success", False):
            return JSONResponse(
                {"success": False, "error": str(result.get("error") or "voice_clone_failed"), "trace_id": trace_id},
                status_code=503,
            )
        return result
    except Exception as exc:
        voice_debug_log(
            "tts",
            "tts_voice_clone_failed",
            trace_id=trace_id,
            voice_id=request.voice_id,
            error=exc,
        )
        return JSONResponse(
            {
                "success": False,
                "provider": _TTS_PROVIDER_NAME,
                "error": "model_service_error",
                "trace_id": trace_id,
            },
            status_code=500,
        )


if __name__ == "__main__":
    import uvicorn

    from app.observability.logging import configure_logging

    configure_logging()
    host = bind_host()
    port = env_int("OMNIX_TTS_PORT", 5101, minimum=1, maximum=65535)
    if not _preflight_tts_port(host, port):
        sys.exit(1)
    uvicorn.run(app, host=host, port=port)
