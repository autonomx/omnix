"""Resumable chapter rendering over leased coarse jobs and immutable audio assets."""
from __future__ import annotations

import base64
import io
import logging
import tempfile
import sys
import time
import wave
from dataclasses import asdict
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.assets.content import asset_available, materialize_asset
from app.assets.canonical_voice_clones import discover_canonical_voice_clone_assets
from app.persistence.contracts import BlobStore
from app.assets.voice_clone_identity import voice_reference_revision

from app.jobs.gpu_turns import WAITING_FOR_SONG
from app.persistence.database import PostgresDatabase
from app.persistence.job_repository import PostgresJobRepository
from app.persistence.tenant import TenantContext
from app.persistence.tenant_scope import system_scope
from app.persistence.unit_of_work import unit_of_work
from app.providers.catalog import LOCAL_DEVICE, provider_supports
from app.providers.service import get_tts_provider
from app.providers.tts_priority import generation_class, other_process_priority_pending
from app.runtime.gpu_lock import GpuTaken, music_url

from .hashing import canonical_json, text_hash
from .leases import JOB_LEASE_SECONDS, claimed_job
from .render_cache import find_valid_render
from .render_planner import RenderUnit, load_chapter_units
from .model_identity import assert_model_revision
from .speech_budget import CODEC_STEPS_PER_SECOND, exhausted_speech_budget, speech_token_budget
from .take_check import RUN_ON_RETRIES, TakeCheck, run_on, speech_tail_seconds


_LOG = logging.getLogger(__name__)
# How long a chapter or a preview that found a song being made waits before it looks again.
_SONG_WAIT_SECONDS = 15
_HIGHER_PRIORITY = ("gpu:tts:realtime", "gpu:tts:preview", "gpu:tts")
# Offline renders use the CUDA-graph decode path; the provider's parity default
# (dynamic decode) measured slower than real time on a 4090. A job's explicit
# settings still win, and the provider retries a failed fast decode in parity mode.
_AUDIOBOOK_GENERATION_DEFAULTS: dict[str, Any] = {"parity_mode": False, "use_cuda_graphs": True}


class RenderFailure(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


def _generation_progress_callback(
    database: PostgresDatabase,
    context: TenantContext,
    *,
    job_id: str,
    worker_id: str,
    lease_token: str,
    completed: int,
    total: int,
) -> Any:
    """Persist throttled token-level progress for providers that expose it."""
    last_update = 0.0
    last_renewal = time.monotonic()
    disabled = False

    def report(current: int, token_total: int) -> None:
        nonlocal disabled, last_update, last_renewal
        if disabled:
            return
        now = time.monotonic()
        if current < token_total and now - last_update < 0.35:
            return
        last_update = now
        safe_total = max(1, int(token_total))
        fraction = min(1.0, max(0.0, float(current) / safe_total))
        try:
            with unit_of_work(database) as work:
                if now - last_renewal >= 60:
                    work.jobs.renew_lease(
                        context, job_id=job_id, worker_id=worker_id,
                        lease_token=lease_token, lease_seconds=JOB_LEASE_SECONDS,
                    )
                    last_renewal = now
                work.jobs.update_progress(
                    context, job_id=job_id, worker_id=worker_id,
                    lease_token=lease_token,
                    progress={
                        "current": min(float(total), completed + fraction),
                        "total": max(1, int(total)),
                        "unit_current": max(0, int(current)),
                        "unit_total": safe_total,
                        "message": (
                            f"Generating audio for unit {completed + 1} of {total} "
                            f"({max(0, int(current))}/{safe_total} codec steps)"
                        ),
                    },
                )
                work.commit()
        except Exception:
            # A progress write must never fail an otherwise valid TTS request.
            disabled = True
            _LOG.debug("unable to persist render progress for job %s", job_id, exc_info=True)

    return report


def _effective_generation_parameters(provider: Any, requested: dict[str, Any]) -> dict[str, Any]:
    requested = {**_AUDIOBOOK_GENERATION_DEFAULTS, **requested}
    resolver = getattr(provider, "resolve_generation_parameters", None)
    resolved = resolver(dict(requested)) if callable(resolver) else dict(requested)
    if not isinstance(resolved, dict):
        raise RenderFailure("TTS provider returned invalid effective generation parameters",
                            retryable=False)
    return dict(resolved)


def _resolved_job_parameters(
    database: PostgresDatabase, context: TenantContext, provider: Any, payload: dict[str, Any],
    job_id: str,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """The job's and each character's complete generation parameters, pinned in the job.

    Characters with their own performance levels carry their own parameters
    (``speaker_generation_parameters``); everyone else uses the job's.
    """
    requested = dict(payload.get("generation_parameters") or {})
    requested_speakers = {str(key): dict(value) for key, value in
                          dict(payload.get("speaker_generation_parameters") or {}).items()}
    settings = _effective_generation_parameters(provider, requested)
    speakers = {key: _effective_generation_parameters(provider, value)
                for key, value in requested_speakers.items()}
    if settings != requested or speakers != requested_speakers:
        _persist_effective_generation_parameters(
            database, context, job_id=job_id, effective=settings,
            speakers=speakers if requested_speakers else None,
        )
        payload["generation_parameters"] = settings
        payload["speaker_generation_parameters"] = speakers
    return settings, speakers


def _persist_effective_generation_parameters(
    database: PostgresDatabase, context: TenantContext, *, job_id: str,
    effective: dict[str, Any], speakers: dict[str, dict[str, Any]] | None = None,
) -> None:
    with unit_of_work(database) as work:
        current = work.jobs.get_job(context, job_id)
        if current is not None and current["module"] == "audiobook":
            input_payload = dict(current.get("input_payload") or {})
            input_payload["generation_parameters"] = effective
            if speakers is not None:
                input_payload["speaker_generation_parameters"] = speakers
            work.jobs.patch_job(
                context,
                job_id=job_id,
                input_payload=input_payload,
            )
        work.commit()


def _gpu_memory_bytes() -> dict[str, int]:
    torch = sys.modules.get("torch")
    if torch is None:
        return {}
    try:
        if torch.cuda.is_available():
            return {"allocated": int(torch.cuda.memory_allocated()),
                    "reserved": int(torch.cuda.memory_reserved()),
                    "peak_allocated": int(torch.cuda.max_memory_allocated())}
    except (AttributeError, RuntimeError):
        pass
    return {}


def decode_pcm_wav(response: dict[str, Any]) -> tuple[bytes, float, int]:
    if not response.get("success") or response.get("is_fallback"):
        raise RenderFailure(str(response.get("error") or "TTS provider returned no valid audio"))
    try:
        content = base64.b64decode(str(response["audio"]), validate=True)
        with wave.open(io.BytesIO(content), "rb") as reader:
            frames = reader.getnframes()
            sample_rate = reader.getframerate()
            sample_width = reader.getsampwidth()
            if reader.getcomptype() != "NONE" or frames <= 0 or sample_rate <= 0 or sample_width not in {2, 3, 4}:
                raise RenderFailure("TTS output must be non-empty lossless PCM WAV", retryable=False)
            duration = frames / sample_rate
    except (KeyError, ValueError, EOFError, wave.Error, TypeError) as exc:
        raise RenderFailure("TTS output is not valid PCM WAV", retryable=True) from exc
    return content, duration, sample_rate


def codec_steps_per_second(settings: dict[str, Any]) -> float:
    """The engine's codec rate: its resolved parameters name it unless it is Qwen's 12.5 Hz."""
    return float(settings.get("codec_steps_per_second") or CODEC_STEPS_PER_SECOND)


def unit_token_budget(unit: RenderUnit, settings: dict[str, Any]) -> int:
    """The codec steps this unit may use under these settings (see ``speech_budget``)."""
    return speech_token_budget(unit.speech_plan.tts_input_text, settings.get("max_new_tokens"),
                               codec_steps_per_second(settings))


def usable_cached_render(cached: dict[str, Any] | None, budget: int,
                         steps_per_second: float = CODEC_STEPS_PER_SECOND) -> dict[str, Any] | None:
    """A cached render, unless it is a model runaway that used up its budget: those are generated again."""
    if cached is None or exhausted_speech_budget(float(cached["duration_seconds"]), budget, steps_per_second):
        return None
    return cached


def checked_cached_render(cached: dict[str, Any] | None, blobs: BlobStore, language: str,
                          take_check: TakeCheck | None = None) -> dict[str, Any] | None:
    """A cached render, unless a check of its audio finds it ran on past its text (``take_check``).

    A take that was checked when it was generated is not checked again, nor one whose
    audio cannot be read here. Renders are immutable, so an older take is checked each
    time it is reused, until a generated take with the same key supersedes it.
    """
    if cached is None or take_check is None:
        return cached
    if (cached.get("diagnostics") or {}).get("speech_tail_seconds") is not None or not cached.get("storage_key"):
        return cached
    audio = blobs.read_bytes(cached["storage_key"], expected_checksum=cached["audio_checksum"])
    tail = take_check(audio, float(cached["duration_seconds"]), language)
    if run_on(tail):
        _LOG.warning("cached render %s runs on %.1f s past its text; generating it again", cached["id"], tail)
        return None
    return cached


def _reusable_render(database: PostgresDatabase, context: TenantContext, blobs: BlobStore, key: str,
                     unit: RenderUnit, settings: dict[str, Any]) -> dict[str, Any] | None:
    """The cached render to reuse for ``key``, if any; its audio is checked outside any transaction."""
    with unit_of_work(database) as work:
        cached = usable_cached_render(find_valid_render(work.connection, context, blobs, key),
                                      unit_token_budget(unit, settings), codec_steps_per_second(settings))
        work.rollback()
    return checked_cached_render(cached, blobs, unit.language, speech_tail_seconds)


def _generate(provider: Any, text: str, unit: RenderUnit, speaker: str, parameters: dict[str, Any],
              progress_callback: Any) -> dict[str, Any]:
    generate_with_progress = getattr(provider, "generate_audio_with_progress", None)
    if progress_callback is not None and callable(generate_with_progress):
        return generate_with_progress(
            text, speaker=speaker, language=unit.language,
            progress_callback=progress_callback, **parameters,
        )
    return provider.generate_audio_batch([{
        "text": text, "speaker": speaker, "language": unit.language, "parameters": parameters,
    }])[0]


def _synthesize(
    provider: Any, unit: RenderUnit, speaker: str, settings: dict[str, Any], *,
    progress_callback: Any = None, take_check: TakeCheck | None = None,
) -> tuple[dict[str, Any], bytes, float, int, dict[str, Any]]:
    """Generate one unit within its token budget; a runaway is retried once in parity mode.

    With ``take_check``, a take that runs on past its text (``take_check.run_on``) is
    generated again up to ``RUN_ON_RETRIES`` times and the take with the shortest tail
    is kept. The budget and the retries are runtime safety bounds, not part of the
    render identity: audio that ends on its own is the same with or without them.
    """
    text = unit.speech_plan.tts_input_text.strip()
    budget = unit_token_budget(unit, settings)
    rate = codec_steps_per_second(settings)
    bounded = {**settings, "max_new_tokens": budget, "instruct": unit.delivery}
    attempts = [bounded] if settings.get("parity_mode") else [bounded, {**bounded, "parity_mode": True}]
    run_on_retries = 0
    for retries, parameters in enumerate(attempts):
        response = _generate(provider, text, unit, speaker, parameters, progress_callback)
        audio, duration, sample_rate = decode_pcm_wav(response)
        if exhausted_speech_budget(duration, budget, rate):
            _LOG.warning("speech model ran out its %s-step budget for span %s (parity_mode=%s)",
                         budget, unit.span_id, parameters.get("parity_mode"))
            continue
        tail = take_check(audio, duration, unit.language) if take_check is not None else None
        while run_on(tail) and run_on_retries < RUN_ON_RETRIES:
            run_on_retries += 1
            _LOG.warning("take for span %s runs on %.1f s past its text; generating it again (%s/%s)",
                         unit.span_id, tail, run_on_retries, RUN_ON_RETRIES)
            candidate = _generate(provider, text, unit, speaker, parameters, progress_callback)
            candidate_audio, candidate_duration, candidate_rate = decode_pcm_wav(candidate)
            if exhausted_speech_budget(candidate_duration, budget, rate):
                continue
            candidate_tail = take_check(candidate_audio, candidate_duration, unit.language)
            if candidate_tail is not None and candidate_tail < tail:
                response, audio, duration, sample_rate, tail = (
                    candidate, candidate_audio, candidate_duration, candidate_rate, candidate_tail)
        if not isinstance(response.get("generation_parameters_used"), dict):
            sent = {key: value for key, value in parameters.items() if key != "instruct"}
            response = {**response, "generation_parameters_used": sent}
        return response, audio, duration, sample_rate, {
            "token_budget": budget, "runaway_retries": retries,
            "run_on_retries": run_on_retries, "speech_tail_seconds": tail,
        }
    raise RenderFailure(
        f"The speech model did not finish “{text[:60]}” within {budget / rate:.0f} s, "
        "even after a retry in parity mode. Edit or remove this passage in Quotes, then render again.",
    )


def higher_priority_tts_pending(connection: Any, context: TenantContext) -> bool:
    return PostgresJobRepository(connection).has_pending_higher_priority_tts(
        context,
        resource_classes=tuple(_HIGHER_PRIORITY),
    )


def higher_priority_tts_pending_anywhere(database: PostgresDatabase) -> bool:
    """The render loop serves every account, so a chapter render also yields to another account's previews
    and realtime speech (``voice.swap``: the GPU's TTS jobs of every workspace)."""
    with system_scope("voice.swap"), unit_of_work(database) as work:
        pending = PostgresJobRepository(work.connection).has_pending_higher_priority_tts(
            None, resource_classes=tuple(_HIGHER_PRIORITY),
        )
        work.rollback()
    return pending


def _checkpoint(
    work: Any, context: TenantContext, *, job_id: str, worker_id: str,
    lease_token: str, batch_id: str, render_key: str, completed: int, total: int,
    cache_hits: int, generated: int,
) -> None:
    work.connection.execute(
        """
        UPDATE omnix_audiobook_render_batches
           SET completed_keys = completed_keys || %s::jsonb, updated_at = CURRENT_TIMESTAMP
         WHERE workspace_id = %s AND id = %s
           AND NOT completed_keys @> %s::jsonb
        """, (canonical_json([render_key]), context.workspace_id, batch_id,
              canonical_json([render_key])),
    )
    work.jobs.renew_lease(
        context, job_id=job_id, worker_id=worker_id,
        lease_token=lease_token, lease_seconds=JOB_LEASE_SECONDS,
    )
    work.jobs.update_progress(
        context, job_id=job_id, worker_id=worker_id, lease_token=lease_token,
        progress={"current": completed, "total": total,
                  "cache_hits": cache_hits, "generated": generated,
                  "message": f"{completed}/{total} render units complete"},
    )


def _pause_if_requested(
    work: Any, context: TenantContext, *, job_id: str,
    worker_id: str, lease_token: str,
) -> bool:
    """Release a render lease when the UI requested pause at a safe boundary."""
    current = work.jobs.get_job(context, job_id)
    if not current or current["status"] == "cancel_requested":
        return False
    if not bool((current.get("metadata") or {}).get("pause_requested")):
        return False
    updated = work.jobs.patch_job(
        context,
        job_id=job_id,
        expected_statuses=("leased", "running"),
        lease_owner=worker_id,
        lease_token=lease_token,
        status="paused",
        metadata_set={"paused": True},
        metadata_remove=("pause_requested",),
        clear_lease=True,
    )
    if updated is None:
        return False
    work.jobs.update_attempt_status(
        context,
        job_id=job_id,
        lease_token=lease_token,
        expected_statuses=("leased", "running"),
        status="paused",
    )
    return True


def _voice_for(unit: RenderUnit, profiles: dict[str, Any], provider_id: str) -> str:
    profile = profiles.get(unit.voice_profile_id)
    if profile is None or not asset_available(profile):
        raise RenderFailure(f"voice profile {unit.voice_profile_id} is unavailable", retryable=False)
    if voice_reference_revision(materialize_asset(profile)) != unit.voice_revision_hash:
        raise RenderFailure(f"voice profile {unit.voice_profile_id} changed since casting", retryable=False)
    if provider_supports(provider_id, LOCAL_DEVICE, "tts"):
        # The local engines resolve Voice Library ids to sample + transcript.
        return unit.voice_profile_id
    return str(profile.metadata.get("voice_clone_id") or profile.metadata.get("voice_id") or "")


def _save_render(
    database: PostgresDatabase, blobs: BlobStore, context: TenantContext, *,
    job_id: str, worker_id: str, lease_token: str, batch_id: str | None,
    unit: RenderUnit, render_key: str, provider_id: str, model_id: str,
    model_revision: str, generation_parameters: dict[str, Any], seed: int | None,
    audio: bytes, duration: float, sample_rate: int, completed: int, total: int,
    diagnostics: dict[str, Any] | None = None,
    actual_generation_parameters: dict[str, Any] | None = None,
    cache_hits: int = 0, generated: int = 1,
    complete_preview: bool = True,
) -> dict[str, str]:
    asset_id = f"ab:audio:{uuid4().hex}"
    storage_key = f"audiobook/render/{asset_id.split(':')[-1]}.wav"
    blob = blobs.put_bytes(storage_key, audio)
    render_id = f"ab:render:{uuid4().hex}"
    try:
        with unit_of_work(database) as work:
            work.assets.create(context, {
                "id": asset_id, "module": "audiobook", "asset_type": "render",
                "mime_type": "audio/wav", "byte_size": blob["byte_size"],
                "checksum_sha256": blob["checksum_sha256"],
                "storage_provider": blob["storage_provider"], "storage_key": storage_key,
                "generation_job_id": job_id,
                "metadata": {"render_key": render_key, "span_id": unit.span_id},
            })
            work.connection.execute(
                """
                INSERT INTO omnix_audiobook_renders
                    (id, workspace_id, span_id, render_key, annotation_id, casting_id,
                     speech_plan_hash, tts_input_text, transformations, provider,
                     generation_settings, audio_asset_id, audio_checksum,
                     duration_seconds, sample_rate, diagnostics)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb,
                        %s::jsonb, %s, %s, %s, %s, %s::jsonb)
                """,
                (render_id, context.workspace_id, unit.span_id,
                 render_key, unit.annotation_id, unit.casting_id,
                 unit.speech_plan.hash, unit.speech_plan.tts_input_text,
                 canonical_json([asdict(item) for item in unit.speech_plan.transformations]),
                 canonical_json({"id": provider_id, "model_id": model_id,
                                 "model_revision": model_revision}),
                 canonical_json({"parameters": generation_parameters,
                                 "actual_parameters": actual_generation_parameters or generation_parameters,
                                 "seed": seed}),
                 asset_id, blob["checksum_sha256"], duration, sample_rate,
                 canonical_json({"job_id": job_id, "cache_hit": False,
                                 **(diagnostics or {})})),
            )
            if batch_id is None and complete_preview:
                work.jobs.complete(
                    context, job_id=job_id, worker_id=worker_id,
                    lease_token=lease_token,
                    output_refs=[{"render_id": render_id, "audio_asset_id": asset_id}],
                    progress={"current": 1, "total": 1, "message": "preview ready"},
                )
            elif batch_id is not None:
                _checkpoint(
                    work, context, job_id=job_id, worker_id=worker_id,
                    lease_token=lease_token, batch_id=batch_id, render_key=render_key,
                    completed=completed, total=total,
                    cache_hits=cache_hits, generated=generated,
                )
            else:
                work.jobs.renew_lease(context, job_id=job_id, worker_id=worker_id,
                                      lease_token=lease_token, lease_seconds=JOB_LEASE_SECONDS)
                work.jobs.update_progress(
                    context, job_id=job_id, worker_id=worker_id, lease_token=lease_token,
                    progress={"current": completed, "total": total,
                              "message": "generating span preview"},
                )
            work.commit()
    except Exception:
        if blob["created"]:
            blobs.delete(storage_key)
        raise
    return {"render_id": render_id, "audio_asset_id": asset_id}


def _tts_swap_pending() -> bool:
    """A job waits for another engine to be swapped in, or one holds the GPU: let the GPU go first.

    During a swap (or an engine selection) the selected engine is not loaded,
    and a chapter claimed then would fail instead of waiting. A song only holds chapters back when
    the voice engine has to make room for it.
    """
    try:
        from app.persistence.tts_music_turns import chapters_held_for_music
        from app.persistence.tts_swap import swap_requests_pending, swap_state

        if swap_requests_pending():
            return True
        state = swap_state()
        return chapters_held_for_music() if state.for_music else not state.idle
    except Exception:
        return False  # coordination unavailable: render as before


def _put_back_for_song(
    database: PostgresDatabase, context: TenantContext, job_id: str, *, worker_id: str, lease_token: str,
) -> None:
    """The voice engine is lent to a song: wait for it without spending an attempt. What was read so far is kept."""
    with unit_of_work(database) as work:
        work.jobs.defer(context, job_id=job_id, worker_id=worker_id, lease_token=lease_token,
                        delay_seconds=_SONG_WAIT_SECONDS, reason=WAITING_FOR_SONG)
        work.commit()


def _voice_lent_to_song() -> bool:
    if not music_url():
        return False
    from app.persistence.tts_music_turns import voice_held_for_music

    return voice_held_for_music()


def run_render_once(
    database: PostgresDatabase, blobs: BlobStore, context: TenantContext,
    *, worker_id: str,
) -> bool:
    with claimed_job(database, context, worker_id=worker_id, job_type="audiobook.render-chapter",
                     resource_class="gpu:tts:offline",
                     wait=lambda connection: bool(higher_priority_tts_pending(connection, context)
                                                  or higher_priority_tts_pending_anywhere(database)
                                                  or other_process_priority_pending() or _tts_swap_pending())) as job:
        if job is None:
            return False
        return _render_claimed(database, blobs, context, job, worker_id=worker_id)


def _render_claimed(
    database: PostgresDatabase, blobs: BlobStore, context: TenantContext,
    job: dict[str, Any], *, worker_id: str,
) -> bool:
    job_id, token = job["id"], job["lease_token"]
    payload = job["input_payload"]
    try:
        assert_model_revision(payload["provider_id"], payload["model_id"],
                              payload["model_revision"])
        provider = get_tts_provider(payload["provider_id"])
        if provider is None:
            raise RenderFailure(f"TTS provider {payload['provider_id']} is unavailable")
        job_settings, speaker_settings = _resolved_job_parameters(
            database, context, provider, payload, job_id,
        )
        with unit_of_work(database) as work:
            units = load_chapter_units(
                work.connection, context, project_id=payload["project_id"],
                chapter_id=payload["chapter_id"],
            )
            work.rollback()
        profiles = {item.id: item for item in discover_canonical_voice_clone_assets()}
        requests = [
            (unit, unit.identity(
                provider_id=payload["provider_id"], model_id=payload["model_id"],
                model_revision=payload["model_revision"],
                generation_parameters=speaker_settings.get(unit.speaker_id, job_settings),
                seed=payload.get("seed"),
            ).key()) for unit in units
        ]
        batch_id = f"ab:batch:{job_id}"
        with unit_of_work(database) as work:
            work.connection.execute(
                """
                INSERT INTO omnix_audiobook_render_batches
                    (id, workspace_id, chapter_id, job_id, shard_ordinal,
                     start_ordinal, end_ordinal, desired_keys)
                VALUES (%s, %s, %s, %s, 0, 0, %s, %s::jsonb)
                ON CONFLICT (chapter_id, job_id, shard_ordinal)
                DO UPDATE SET desired_keys = EXCLUDED.desired_keys, updated_at = CURRENT_TIMESTAMP
                """, (batch_id, context.workspace_id, payload["chapter_id"], job_id,
                      max(1, len(requests)), canonical_json([key for _, key in requests])),
            )
            work.commit()
        completed = 0
        cache_hits = 0
        generated = 0
        for unit, key in requests:
            settings = speaker_settings.get(unit.speaker_id, job_settings)
            assert_model_revision(payload["provider_id"], payload["model_id"],
                                  payload["model_revision"])
            speaker = _voice_for(unit, profiles, payload["provider_id"])
            cached = _reusable_render(database, context, blobs, key, unit, settings)
            with unit_of_work(database) as work:
                current = work.jobs.get_job(context, job_id)
                if current["status"] == "cancel_requested":
                    work.jobs.acknowledge_cancel(
                        context, job_id=job_id, worker_id=worker_id, lease_token=token,
                    )
                    work.commit()
                    return True
                if _pause_if_requested(
                    work, context, job_id=job_id, worker_id=worker_id, lease_token=token,
                ):
                    work.commit()
                    return True
                if cached is not None:
                    completed += 1
                    cache_hits += 1
                    _checkpoint(
                        work, context, job_id=job_id, worker_id=worker_id,
                        lease_token=token, batch_id=batch_id, render_key=key,
                        completed=completed, total=len(requests),
                        cache_hits=cache_hits, generated=generated,
                    )
                    work.commit()
                    continue
                work.rollback()
            while True:
                with unit_of_work(database) as work:
                    current = work.jobs.get_job(context, job_id)
                    if current["status"] == "cancel_requested":
                        work.jobs.acknowledge_cancel(
                            context, job_id=job_id, worker_id=worker_id, lease_token=token,
                        )
                        work.commit()
                        return True
                    if _pause_if_requested(
                        work, context, job_id=job_id, worker_id=worker_id, lease_token=token,
                    ):
                        work.commit()
                        return True
                    busy = (higher_priority_tts_pending(work.connection, context)
                            or higher_priority_tts_pending_anywhere(database)
                            or other_process_priority_pending())
                    work.jobs.renew_lease(
                        context, job_id=job_id, worker_id=worker_id,
                        lease_token=token, lease_seconds=JOB_LEASE_SECONDS,
                    )
                    work.commit()
                if not busy:
                    break
                time.sleep(0.5)
            cached = _reusable_render(database, context, blobs, key, unit, settings)
            with unit_of_work(database) as work:
                if cached is not None:
                    completed += 1
                    cache_hits += 1
                    _checkpoint(
                        work, context, job_id=job_id, worker_id=worker_id,
                        lease_token=token, batch_id=batch_id, render_key=key,
                        completed=completed, total=len(requests),
                        cache_hits=cache_hits, generated=generated,
                    )
                    work.commit()
                    continue
                work.rollback()
            speaker = _voice_for(unit, profiles, payload["provider_id"])
            before_gpu = _gpu_memory_bytes()
            started_at = time.perf_counter()
            with generation_class("offline"):
                response, audio, duration, sample_rate, bounds = _synthesize(
                    provider, unit, speaker, settings, take_check=speech_tail_seconds,
                    progress_callback=_generation_progress_callback(
                        database, context, job_id=job_id, worker_id=worker_id,
                        lease_token=token, completed=completed,
                        total=len(requests),
                    ),
                )
            wall_seconds = time.perf_counter() - started_at
            _voice_for(unit, profiles, payload["provider_id"])
            completed += 1
            generated += 1
            _save_render(
                database, blobs, context, job_id=job_id, worker_id=worker_id,
                lease_token=token, batch_id=batch_id, unit=unit, render_key=key,
                provider_id=payload["provider_id"], model_id=payload["model_id"],
                model_revision=payload["model_revision"], generation_parameters=settings,
                seed=payload.get("seed"), audio=audio, duration=duration,
                sample_rate=sample_rate, completed=completed, total=len(requests),
                cache_hits=cache_hits, generated=generated,
                actual_generation_parameters=dict(
                    response.get("generation_parameters_used") or settings
                ),
                diagnostics={"batch_size": 1,
                             "input_characters": len(unit.speech_plan.tts_input_text.strip()),
                             "generation_wall_seconds": wall_seconds,
                             "real_time_factor": wall_seconds / duration,
                             "generation_strategy_revision":
                                 response.get("generation_strategy_revision"),
                             "gpu_before_bytes": before_gpu,
                             "gpu_after_bytes": _gpu_memory_bytes(), **bounds},
            )
        with unit_of_work(database) as work:
            work.connection.execute(
                "UPDATE omnix_audiobook_render_batches SET status = 'completed', updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s AND id = %s",
                (context.workspace_id, batch_id),
            )
            work.jobs.complete(
                context, job_id=job_id, worker_id=worker_id, lease_token=token,
                output_refs=[{"chapter_id": payload["chapter_id"], "render_count": completed}],
                progress={"current": completed, "total": completed,
                          "cache_hits": cache_hits, "generated": generated,
                          "message": "chapter rendered"},
            )
            current_run = work.connection.execute(
                "SELECT settings->>'current_render_run_id' FROM omnix_audiobook_projects WHERE workspace_id = %s AND id = %s FOR UPDATE",
                (context.workspace_id, payload["project_id"]),
            ).fetchone()
            if current_run and current_run[0] == payload["render_run_id"]:
                chapter_id = str(payload["chapter_id"])
                work.jobs.create_job_once(context, {
                    "id": f"ab:assemble:{text_hash(str(payload['render_run_id']) + ':' + chapter_id)}",
                    "module": "audiobook", "job_type": "audiobook.assemble-chapter",
                    "resource_class": "cpu", "priority": 0,
                    "input_payload": dict(payload), "max_attempts": 3,
                })
            rendered_jobs = work.jobs.query_jobs(
                context,
                module="audiobook",
                job_type="audiobook.render-chapter",
                input_fields=(("render_run_id", str(payload["render_run_id"])),),
                order_by="created_asc",
                limit=500,
            )
            incomplete = [job for job in rendered_jobs if job["status"] != "completed"]
            if not incomplete:
                if current_run and current_run[0] == payload["render_run_id"]:
                    for rendered_job in sorted(
                        rendered_jobs,
                        key=lambda job: str((job["input_payload"] or {}).get("chapter_id") or ""),
                    ):
                        render_input = dict(rendered_job["input_payload"] or {})
                        chapter_id = str(render_input["chapter_id"])
                        assembly_job_id = f"ab:assemble:{text_hash(str(payload['render_run_id']) + ':' + chapter_id)}"
                        work.jobs.create_job_once(context, {
                            "id": assembly_job_id,
                            "module": "audiobook", "job_type": "audiobook.assemble-chapter",
                            "resource_class": "cpu", "priority": 0,
                            "input_payload": dict(render_input), "max_attempts": 3,
                        })
                work.connection.execute(
                    """
                    UPDATE omnix_audiobook_projects SET state = 'mastering', updated_at = CURRENT_TIMESTAMP
                     WHERE workspace_id = %s AND id = %s
                       AND settings->>'current_render_run_id' = %s
                    """, (context.workspace_id, payload["project_id"], payload["render_run_id"]),
                )
            work.commit()
    except GpuTaken:
        _put_back_for_song(database, context, job_id, worker_id=worker_id, lease_token=token)
    except Exception as exc:
        _LOG.exception("Audiobook chapter rendering failed for job %s", job_id)
        with unit_of_work(database) as work:
            work.jobs.fail(
                context, job_id=job_id, worker_id=worker_id, lease_token=token,
                error={"code": "render_failed", "message": str(exc),
                       "retryable": getattr(exc, "retryable", True)},
            )
            work.commit()
    return True


def _storage(asset: dict[str, Any] | None) -> tuple[Any, Any] | None:
    """``(storage_key, checksum_sha256)`` of an asset, or ``None``."""
    return (asset["storage_key"], asset["checksum_sha256"]) if asset is not None else None


def _complete_span_preview(
    database: PostgresDatabase, blobs: BlobStore, context: TenantContext, *,
    job_id: str, worker_id: str, lease_token: str, refs: list[dict[str, str]],
) -> None:
    """Publish one playable clip after every segment is attested."""
    output_ref: dict[str, Any] = dict(refs[0])
    storage_key = None
    persisted = False
    try:
        if len(refs) > 1:
            with unit_of_work(database) as work:
                assets = [_storage(work.assets.asset_fields(context, ref["audio_asset_id"], active_only=True))
                          for ref in refs]
                work.rollback()
            with tempfile.TemporaryDirectory(prefix="omnix-preview-", dir=blobs.scratch_dir()) as temporary:
                path = Path(temporary) / "preview.wav"
                concatenate_preview_audio(blobs, assets, path)
                asset_id = f"ab:preview-audio:{uuid4().hex}"
                storage_key = f"audiobook/preview/{uuid4().hex}.wav"
                blob = blobs.put_file(storage_key, path)
            output_ref = {"audio_asset_id": asset_id,
                          "render_ids": [ref["render_id"] for ref in refs]}
        with unit_of_work(database) as work:
            current = work.jobs.get_job(context, job_id)
            if current["status"] == "cancel_requested":
                work.jobs.acknowledge_cancel(context, job_id=job_id, worker_id=worker_id,
                                            lease_token=lease_token)
                work.commit()
                return
            if storage_key:
                work.assets.create(context, {
                    "id": asset_id, "module": "audiobook", "asset_type": "render",
                    "mime_type": "audio/wav", "byte_size": blob["byte_size"],
                    "checksum_sha256": blob["checksum_sha256"],
                    "storage_provider": blob["storage_provider"], "storage_key": storage_key,
                    "generation_job_id": job_id, "metadata": {"render_ids": output_ref["render_ids"]},
                })
            work.jobs.complete(
                context, job_id=job_id, worker_id=worker_id, lease_token=lease_token,
                output_refs=[output_ref],
                progress={"current": len(refs), "total": len(refs), "message": "preview ready"},
            )
            work.commit()
            persisted = True
    finally:
        if storage_key and not persisted:
            blobs.delete(storage_key)


def concatenate_preview_audio(blobs: BlobStore, assets: list[Any], path: Path) -> None:
    """Concatenate lossless segments in source order without mastering or pauses."""
    if not assets or any(asset is None for asset in assets):
        raise RenderFailure("preview segment asset is unavailable")
    with wave.open(str(path), "wb") as writer:
        expected = None
        for asset in assets:
            with blobs.open_verified(str(asset[0]), expected_checksum=str(asset[1])) as handle:
                with wave.open(handle, "rb") as reader:
                    params = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate())
                    if expected is None:
                        expected = params
                        writer.setnchannels(params[0])
                        writer.setsampwidth(params[1])
                        writer.setframerate(params[2])
                    elif params != expected:
                        raise RenderFailure("preview segment audio formats differ", retryable=False)
                    while frames := reader.readframes(65536):
                        writer.writeframesraw(frames)


def run_preview_once(
    database: PostgresDatabase, blobs: BlobStore, context: TenantContext,
    *, worker_id: str,
) -> bool:
    """Render one explicitly requested span with the same identity as offline work."""
    with claimed_job(database, context, worker_id=worker_id, job_type="audiobook.preview-span",
                     resource_class="gpu:tts:preview") as job:
        if job is None:
            return False
        return _preview_claimed(database, blobs, context, job, worker_id=worker_id)


def _preview_claimed(
    database: PostgresDatabase, blobs: BlobStore, context: TenantContext,
    job: dict[str, Any], *, worker_id: str,
) -> bool:
    job_id, token = job["id"], job["lease_token"]
    payload = job["input_payload"]
    try:
        if _voice_lent_to_song():
            raise GpuTaken()
        assert_model_revision(payload["provider_id"], payload["model_id"],
                              payload["model_revision"])
        with unit_of_work(database) as work:
            current = work.connection.execute(
                "SELECT current_source_revision_id FROM omnix_audiobook_projects WHERE workspace_id = %s AND id = %s",
                (context.workspace_id, payload["project_id"]),
            ).fetchone()
            if current is None or str(current[0]) != payload["source_revision_id"]:
                raise RenderFailure("preview source revision is no longer current", retryable=False)
            units = load_chapter_units(
                work.connection, context, project_id=payload["project_id"],
                chapter_id=payload["chapter_id"], span_id=payload["span_id"],
                voice_profile_id=payload.get("voice_profile_id"),
                voice_revision_hash=payload.get("voice_revision_hash"),
            )
            work.rollback()
        if not units:
            raise RenderFailure("preview span is no longer renderable", retryable=False)
        provider = get_tts_provider(payload["provider_id"])
        if provider is None:
            raise RenderFailure(f"TTS provider {payload['provider_id']} is unavailable")
        job_settings, speaker_settings = _resolved_job_parameters(
            database, context, provider, payload, job_id,
        )
        profiles = {item.id: item for item in discover_canonical_voice_clone_assets()}
        refs = []
        for unit in units:
            settings = speaker_settings.get(unit.speaker_id, job_settings)
            speaker = _voice_for(unit, profiles, payload["provider_id"])
            key = unit.identity(
                provider_id=payload["provider_id"], model_id=payload["model_id"],
                model_revision=payload["model_revision"],
                generation_parameters=settings, seed=payload.get("seed"),
            ).key()
            with unit_of_work(database) as work:
                current_job = work.jobs.get_job(context, job_id)
                if current_job["status"] == "cancel_requested":
                    work.jobs.acknowledge_cancel(
                        context, job_id=job_id, worker_id=worker_id, lease_token=token,
                    )
                    work.commit()
                    return True
                work.jobs.renew_lease(context, job_id=job_id, worker_id=worker_id,
                                      lease_token=token, lease_seconds=JOB_LEASE_SECONDS)
                work.commit()
            cached = _reusable_render(database, context, blobs, key, unit, settings)
            if cached is not None:
                refs.append({"render_id": cached["id"], "audio_asset_id": cached["audio_asset_id"]})
                continue
            speaker = _voice_for(unit, profiles, payload["provider_id"])
            before_gpu = _gpu_memory_bytes()
            started_at = time.perf_counter()
            with generation_class("preview"):
                response, audio, duration, sample_rate, bounds = _synthesize(provider, unit, speaker, settings,
                                                                             take_check=speech_tail_seconds)
            wall_seconds = time.perf_counter() - started_at
            _voice_for(unit, profiles, payload["provider_id"])
            refs.append(_save_render(
                database, blobs, context, job_id=job_id, worker_id=worker_id,
                lease_token=token, batch_id=None, unit=unit, render_key=key,
                provider_id=payload["provider_id"], model_id=payload["model_id"],
                model_revision=payload["model_revision"], generation_parameters=settings,
                seed=payload.get("seed"), audio=audio, duration=duration,
                sample_rate=sample_rate, completed=len(refs) + 1, total=len(units),
                complete_preview=False,
                actual_generation_parameters=dict(response.get("generation_parameters_used") or settings),
                diagnostics={"batch_size": 1,
                             "input_characters": len(unit.speech_plan.tts_input_text.strip()),
                             "generation_wall_seconds": wall_seconds,
                             "real_time_factor": wall_seconds / duration,
                             "generation_strategy_revision": response.get("generation_strategy_revision"),
                             "gpu_before_bytes": before_gpu,
                             "gpu_after_bytes": _gpu_memory_bytes(), **bounds},
            ))
        _complete_span_preview(
            database, blobs, context, job_id=job_id, worker_id=worker_id,
            lease_token=token, refs=refs,
        )
    except GpuTaken:
        _put_back_for_song(database, context, job_id, worker_id=worker_id, lease_token=token)
    except Exception as exc:
        _LOG.exception("Audiobook span preview failed for job %s", job_id)
        with unit_of_work(database) as work:
            work.jobs.fail(
                context, job_id=job_id, worker_id=worker_id, lease_token=token,
                error={"code": "preview_failed", "message": str(exc),
                       "retryable": getattr(exc, "retryable", True)},
            )
            work.commit()
    return True
