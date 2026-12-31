from __future__ import annotations

import base64
import io
import json
import wave
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace

import pytest

from app.apps.audiobook.render_service import (
    RenderFailure,
    _pause_if_requested,
    _generation_progress_callback,
    _voice_for,
    decode_pcm_wav,
    higher_priority_tts_pending,
    run_render_once,
    run_preview_once,
    concatenate_preview_audio,
    _complete_span_preview,
    _synthesize,
    checked_cached_render,
    usable_cached_render,
)
from app.apps.audiobook.speech_budget import speech_token_budget
from app.assets.voice_clone_identity import voice_reference_revision
from app.persistence.blob_store import LocalBlobStore
from app.apps.audiobook.render_planner import RenderUnit
from app.apps.audiobook.speech_plan import build_speech_plan
from app.apps.audiobook.hashing import bytes_hash
from app.persistence.tenant import local_tenant_context


def _wav() -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes(b"\x00\x00" * 160)
    return buffer.getvalue()


def test_only_valid_lossless_provider_audio_is_accepted() -> None:
    content = _wav()
    audio, duration, rate = decode_pcm_wav({"success": True, "audio": base64.b64encode(content).decode()})
    assert audio == content
    assert duration == pytest.approx(0.01)
    assert rate == 16000
    with pytest.raises(RenderFailure):
        decode_pcm_wav({"success": False, "is_fallback": True, "audio": base64.b64encode(content).decode()})
    with pytest.raises(RenderFailure):
        decode_pcm_wav({"success": True, "audio": base64.b64encode(b"bad").decode()})


class _Connection:
    def __init__(self, pending: bool) -> None:
        self.pending = pending
        self.params = None

    def execute(self, _sql, params):
        self.sql = _sql
        self.params = params
        return self

    def fetchone(self):
        return (self.pending,)


def test_offline_priority_check_includes_realtime_and_preview() -> None:
    connection = _Connection(True)
    assert higher_priority_tts_pending(connection, local_tenant_context())
    assert "gpu:tts:realtime" in connection.params[2]
    assert "gpu:tts:preview" in connection.params[2]
    assert "available_at <= CURRENT_TIMESTAMP" in connection.sql
    assert "lease_expires_at > CURRENT_TIMESTAMP" in connection.sql


def test_generation_progress_persists_fractional_unit_progress(monkeypatch) -> None:
    class Jobs:
        def __init__(self) -> None:
            self.progress = None

        def update_progress(self, *_args, **kwargs):
            self.progress = kwargs["progress"]

    jobs = Jobs()

    @contextmanager
    def work(_database):
        yield SimpleNamespace(jobs=jobs, commit=lambda: None)

    monkeypatch.setattr("app.apps.audiobook.render_service.unit_of_work", work)
    callback = _generation_progress_callback(
        None, local_tenant_context(), job_id="job", worker_id="worker",
        lease_token="lease", completed=0, total=1,
    )

    callback(760, 2048)

    assert jobs.progress["current"] == pytest.approx(760 / 2048)
    assert jobs.progress["total"] == 1
    assert jobs.progress["unit_current"] == 760
    assert jobs.progress["unit_total"] == 2048


def test_pause_request_releases_render_lease_at_a_unit_boundary() -> None:
    calls = []

    class Jobs:
        def get_job(self, *_args, **_kwargs):
            return {"status": "running", "metadata": {"pause_requested": True}}

        def patch_job(self, _context, **kwargs):
            calls.append(("patch_job", kwargs))
            return {"id": kwargs["job_id"], "status": kwargs["status"]}

        def update_attempt_status(self, _context, **kwargs):
            calls.append(("update_attempt_status", kwargs))

    work = SimpleNamespace(jobs=Jobs())

    assert _pause_if_requested(
        work, local_tenant_context(), job_id="render-job", worker_id="worker", lease_token="lease",
    )
    (patch_name, patch), (attempt_name, attempt) = calls
    assert patch_name == "patch_job"
    # The pause is fenced by the caller's lease and releases it.
    assert (patch["lease_owner"], patch["lease_token"]) == ("worker", "lease")
    assert patch["status"] == "paused" and patch["clear_lease"] is True
    assert patch["metadata_remove"] == ("pause_requested",)
    assert attempt_name == "update_attempt_status"
    assert attempt["lease_token"] == "lease" and attempt["status"] == "paused"


def test_offline_does_not_claim_a_chapter_while_preview_is_pending(monkeypatch) -> None:
    class Jobs:
        def claim_next(self, *_args, **_kwargs):
            raise AssertionError("offline work was claimed before preview finished")

    @contextmanager
    def work(_database):
        yield SimpleNamespace(connection=_Connection(True), jobs=Jobs(), rollback=lambda: None)

    monkeypatch.setattr("app.apps.audiobook.leases.unit_of_work", work)
    assert run_render_once(None, None, local_tenant_context(), worker_id="offline") is False


def test_offline_does_not_claim_when_another_tts_process_is_realtime_busy(monkeypatch) -> None:
    class Jobs:
        def claim_next(self, *_args, **_kwargs):
            raise AssertionError("offline work was claimed while realtime TTS was active")

    @contextmanager
    def work(_database):
        yield SimpleNamespace(connection=_Connection(False), jobs=Jobs(), rollback=lambda: None)

    monkeypatch.setattr("app.apps.audiobook.leases.unit_of_work", work)
    monkeypatch.setattr("app.apps.audiobook.render_service.higher_priority_tts_pending_anywhere", lambda _db: False)
    monkeypatch.setattr("app.apps.audiobook.render_service.other_process_priority_pending", lambda: True)
    assert run_render_once(None, None, local_tenant_context(), worker_id="offline") is False


def test_offline_render_uses_exact_cast_voice_profile(tmp_path) -> None:
    reference = tmp_path / "character.wav"
    reference.write_bytes(b"reference version one")
    unit = RenderUnit(
        span_id="span", ordinal=0, source_hash="a" * 64,
        annotation_id="annotation", annotation_revision=1,
        speaker_id="speaker", casting_id="casting", casting_revision=1,
        voice_profile_id="voice-cloning:character",
        voice_revision_hash=bytes_hash(reference.read_bytes()),
        delivery="", language="en", speech_plan=build_speech_plan("Hello."),
    )
    profiles = {unit.voice_profile_id: SimpleNamespace(
        storage_path=str(reference), metadata={"voice_clone_id": "character"})}
    assert _voice_for(unit, profiles, "faster-qwen3-tts") == unit.voice_profile_id
    # Fish S2 Pro resolves the same Voice Library id to the sample and its transcript.
    assert _voice_for(unit, profiles, "fish-s2-pro") == unit.voice_profile_id
    reference.write_bytes(b"new reference")
    with pytest.raises(RenderFailure, match="changed since casting"):
        _voice_for(unit, profiles, "faster-qwen3-tts")


def test_canonical_voice_id_cannot_fall_back_to_another_reference(monkeypatch) -> None:
    from app.providers.faster_qwen3_tts_provider import FasterQwen3TTSProvider

    monkeypatch.setattr("app.assets.canonical_voice_clones.discover_canonical_voice_clone_assets",
                        lambda: [])
    provider = FasterQwen3TTSProvider(config={"device": "cpu"})
    response = provider.generate_audio("Hello", speaker="voice-cloning:missing", language="en")
    assert response["success"] is False
    assert "No reference audio available" in response["error"]


def test_transcript_changes_invalidate_casting_and_render_identity(tmp_path):
    reference = tmp_path / "character.wav"
    reference.write_bytes(_wav())
    sidecar = tmp_path / "Character.json"
    sidecar.write_text(json.dumps({"ref_text": "Original words."}), encoding="utf-8")
    revision = voice_reference_revision(reference)
    unit = RenderUnit(
        span_id="span", ordinal=0, source_hash="a" * 64,
        annotation_id="annotation", annotation_revision=1,
        speaker_id="speaker", casting_id="casting", casting_revision=1,
        voice_profile_id="voice-cloning:character", voice_revision_hash=revision,
        delivery="", language="en", speech_plan=build_speech_plan("Hello."),
    )
    profiles = {unit.voice_profile_id: SimpleNamespace(storage_path=str(reference), metadata={})}
    _voice_for(unit, profiles, "faster-qwen3-tts")
    key = unit.identity(provider_id="provider", model_id="model", model_revision="revision",
                        generation_parameters={}, seed=None).key()
    sidecar.write_text(json.dumps({"ref_text": "Corrected words."}), encoding="utf-8")
    with pytest.raises(RenderFailure, match="changed since casting"):
        _voice_for(unit, profiles, "faster-qwen3-tts")
    revised = replace(unit, voice_revision_hash=voice_reference_revision(reference))
    assert revised.identity(provider_id="provider", model_id="model", model_revision="revision",
                            generation_parameters={}, seed=None).key() != key


def test_preview_processes_all_segments_and_combines_cached_and_generated_audio(tmp_path, monkeypatch):
    reference = tmp_path / "voice.wav"
    reference.write_bytes(_wav())
    first = RenderUnit(
        span_id="span", ordinal=0, source_hash="a" * 64,
        annotation_id="annotation", annotation_revision=1,
        speaker_id="speaker", casting_id="cast", casting_revision=1,
        voice_profile_id="voice-cloning:voice", voice_revision_hash=voice_reference_revision(reference),
        delivery="", language="en", speech_plan=build_speech_plan("First segment."),
        segment_index=0, segment_count=2,
    )
    second = replace(first, speech_plan=build_speech_plan("Second segment."), segment_index=1)
    payload = {"project_id": "book", "source_revision_id": "source", "chapter_id": "chapter",
               "span_id": "span", "provider_id": "test", "model_id": "model",
               "model_revision": "revision"}
    job = {"id": "preview", "lease_token": "lease", "input_payload": payload, "status": "running"}
    jobs = SimpleNamespace(
        claim_next=lambda *args, **kwargs: job, mark_running=lambda *args, **kwargs: job,
        get_job=lambda *args, **kwargs: job, renew_lease=lambda *args, **kwargs: None,
        fail=lambda *args, **kwargs: pytest.fail(str(kwargs)),
    )
    connection = SimpleNamespace(execute=lambda *args: SimpleNamespace(fetchone=lambda: ("source",)))

    @contextmanager
    def work(database):
        yield SimpleNamespace(jobs=jobs, connection=connection, commit=lambda: None, rollback=lambda: None)

    monkeypatch.setattr("app.apps.audiobook.render_service.unit_of_work", work)
    monkeypatch.setattr("app.apps.audiobook.leases.unit_of_work", work)  # the claim
    monkeypatch.setattr("app.apps.audiobook.render_service.assert_model_revision", lambda *args: None)
    monkeypatch.setattr("app.apps.audiobook.render_service.load_chapter_units", lambda *args, **kwargs: [first, second])
    monkeypatch.setattr("app.apps.audiobook.render_service.discover_canonical_voice_clone_assets", lambda: [
        SimpleNamespace(id=first.voice_profile_id, storage_path=str(reference), metadata={"voice_id": "voice"})])
    calls = []

    def generate(requests):
        calls.extend(requests)
        return [{"success": True, "audio": base64.b64encode(_wav()).decode()}]

    monkeypatch.setattr("app.apps.audiobook.render_service.get_tts_provider", lambda *args: SimpleNamespace(generate_audio_batch=generate))
    persisted = []
    monkeypatch.setattr("app.apps.audiobook.render_service._persist_effective_generation_parameters",
                        lambda *args, **kwargs: persisted.append(kwargs["effective"]))
    cached_key = first.identity(provider_id="test", model_id="model", model_revision="revision",
                                generation_parameters={"parity_mode": False, "use_cuda_graphs": True}, seed=None).key()
    monkeypatch.setattr("app.apps.audiobook.render_service.find_valid_render", lambda *args: (
        {"id": "cached-first", "audio_asset_id": "audio-first", "duration_seconds": 1.2} if args[-1] == cached_key else None))
    saved = []

    def save(*args, **kwargs):
        assert kwargs["complete_preview"] is False
        saved.append(kwargs["unit"].segment_index)
        return {"render_id": "generated-second", "audio_asset_id": "audio-second"}

    monkeypatch.setattr("app.apps.audiobook.render_service._save_render", save)
    completed = []
    monkeypatch.setattr("app.apps.audiobook.render_service._complete_span_preview", lambda *args, **kwargs: completed.extend(kwargs["refs"]))
    checked = []
    monkeypatch.setattr("app.apps.audiobook.render_service.speech_tail_seconds",
                        lambda audio, duration, language: checked.append(language) or 0.2)
    assert run_preview_once(None, None, local_tenant_context(), worker_id="worker")
    # The generated take is checked for speech past its text; the cached one has no audio to read here.
    assert checked == ["en"]
    assert [request["text"] for request in calls] == ["Second segment."]
    assert calls[0]["parameters"]["parity_mode"] is False
    # Each request is bounded by its text's speech budget, not the provider's global cap.
    assert calls[0]["parameters"]["max_new_tokens"] == speech_token_budget("Second segment.")
    assert persisted == [{"parity_mode": False, "use_cuda_graphs": True}]
    assert saved == [1]
    assert [ref["render_id"] for ref in completed] == ["cached-first", "generated-second"]


def test_combined_preview_preserves_every_frame_in_source_order(tmp_path):
    blobs = LocalBlobStore(tmp_path / "blobs")
    assets = []
    expected = b""
    for index, sample in enumerate((b"\x01\x00", b"\x02\x00")):
        buffer = io.BytesIO()
        frames = sample * 160
        expected += frames
        with wave.open(buffer, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(16000)
            writer.writeframes(frames)
        record = blobs.put_bytes(f"{index}.wav", buffer.getvalue())
        assets.append((f"{index}.wav", record["checksum_sha256"]))
    output = tmp_path / "preview.wav"
    concatenate_preview_audio(blobs, assets, output)
    with wave.open(str(output), "rb") as reader:
        assert reader.getnframes() == 320
        assert reader.readframes(320) == expected


@pytest.mark.parametrize("canceled", [False, True])
def test_combined_preview_publication_honors_cancellation(tmp_path, monkeypatch, canceled):
    blobs = LocalBlobStore(tmp_path / "blobs")
    records = {}
    refs = []
    for index in range(2):
        key = f"segments/{index}.wav"
        blob = blobs.put_bytes(key, _wav())
        records[f"audio-{index}"] = (key, blob["checksum_sha256"])
        refs.append({"render_id": f"render-{index}", "audio_asset_id": f"audio-{index}"})
    created, completed, acknowledged = [], [], []

    class Connection:
        def execute(self, sql, params):
            return SimpleNamespace(fetchone=lambda: records[params[1]])

    @contextmanager
    def work(database):
        yield SimpleNamespace(
            connection=Connection(), assets=SimpleNamespace(
                create=lambda context, record: created.append(record),
                asset_fields=lambda context, asset_id, **_kwargs: dict(zip(("storage_key", "checksum_sha256"), records[asset_id])),
            ),
            jobs=SimpleNamespace(
                get_job=lambda *args: {"status": "cancel_requested" if canceled else "running"},
                acknowledge_cancel=lambda *args, **kwargs: acknowledged.append(kwargs["job_id"]),
                complete=lambda *args, **kwargs: completed.extend(kwargs["output_refs"]),
            ), commit=lambda: None, rollback=lambda: None,
        )

    monkeypatch.setattr("app.apps.audiobook.render_service.unit_of_work", work)
    _complete_span_preview(None, blobs, local_tenant_context(), job_id="preview",
                           worker_id="worker", lease_token="lease", refs=refs)
    if canceled:
        assert acknowledged == ["preview"]
        assert created == completed == []
        assert list((blobs.root / "audiobook" / "preview").glob("*.wav")) == []
    else:
        assert len(created) == len(completed) == 1
        assert completed[0]["render_ids"] == ["render-0", "render-1"]
        assert completed[0]["audio_asset_id"] == created[0]["id"]
        assert created[0]["generation_job_id"] == "preview"
        audio = blobs.read_bytes(created[0]["storage_key"], expected_checksum=created[0]["checksum_sha256"])
        with wave.open(io.BytesIO(audio), "rb") as reader:
            assert reader.getnframes() == 320


def test_audiobook_renders_default_to_cuda_graph_decode_but_explicit_settings_win():
    from app.apps.audiobook.render_service import _effective_generation_parameters

    class Provider:
        def resolve_generation_parameters(self, parameters=None):
            return {"parity_mode": True, "use_cuda_graphs": True, "temperature": 0.9, **dict(parameters or {})}

    assert _effective_generation_parameters(Provider(), {})["parity_mode"] is False
    assert _effective_generation_parameters(Provider(), {"parity_mode": True})["parity_mode"] is True
    assert _effective_generation_parameters(Provider(), {"temperature": 0.7}) == {
        "parity_mode": False, "use_cuda_graphs": True, "temperature": 0.7}


def _wav_seconds(seconds: float, rate: int = 16000) -> str:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(bytes(2 * int(seconds * rate)))
    return base64.b64encode(buffer.getvalue()).decode()


def _unit(text: str) -> RenderUnit:
    return RenderUnit(
        span_id="span", ordinal=0, source_hash="a" * 64, annotation_id="annotation", annotation_revision=1,
        speaker_id="speaker", casting_id="cast", casting_revision=1, voice_profile_id="voice",
        voice_revision_hash="b" * 64, delivery="calm", language="en", speech_plan=build_speech_plan(text),
    )


@pytest.mark.parametrize("durations,settings,sent_parity,retries", [
    ([1.0], {"parity_mode": False}, [False], 0),
    ([60.0, 1.0], {"parity_mode": False}, [False, True], 1),
    ([1.0], {"parity_mode": True}, [True], 0),
])
def test_synthesis_is_bounded_by_its_text_and_retries_a_runaway_in_parity_mode(durations, settings, sent_parity, retries):
    requests = []

    def generate(batch):
        requests.extend(batch)
        return [{"success": True, "audio": _wav_seconds(durations[len(requests) - 1])}]

    unit = _unit("he began.")
    response, _audio, duration, _rate, bounds = _synthesize(
        SimpleNamespace(generate_audio_batch=generate), unit, "voice", {**settings, "max_new_tokens": 2048},
    )
    budget = speech_token_budget("he began.")
    assert budget < 100
    assert [request["parameters"]["parity_mode"] for request in requests] == sent_parity
    assert all(request["parameters"]["max_new_tokens"] == budget for request in requests)
    assert all(request["parameters"]["instruct"] == "calm" for request in requests)
    assert duration == pytest.approx(1.0) and bounds == {
        "token_budget": budget, "runaway_retries": retries, "run_on_retries": 0, "speech_tail_seconds": None}
    # Provenance records what was actually sent, including the retry's parity decode.
    assert response["generation_parameters_used"]["parity_mode"] is sent_parity[-1]
    assert "instruct" not in response["generation_parameters_used"]


@pytest.mark.parametrize("parity_mode,calls", [(False, 2), (True, 1)])
def test_synthesis_fails_the_unit_when_the_model_never_stops(parity_mode, calls):
    requests = []

    def generate(batch):
        requests.extend(batch)
        return [{"success": True, "audio": _wav_seconds(163.0)}]

    with pytest.raises(RenderFailure, match="did not finish “Phew…”") as failure:
        _synthesize(SimpleNamespace(generate_audio_batch=generate), _unit("Phew…"), "voice",
                    {"parity_mode": parity_mode})
    assert failure.value.retryable is True
    assert len(requests) == calls


def test_progress_reporting_providers_receive_the_bounded_request():
    seen = []

    def generate_with_progress(text, *, speaker, language, progress_callback, **parameters):
        seen.append((text, speaker, language, parameters))
        return {"success": True, "audio": _wav_seconds(0.5)}

    provider = SimpleNamespace(generate_audio_with_progress=generate_with_progress,
                               generate_audio_batch=lambda _batch: pytest.fail("batch path used"))
    _synthesize(provider, _unit("Hello there."), "voice", {"parity_mode": False}, progress_callback=lambda *_: None)
    assert seen[0][:3] == ("Hello there.", "voice", "en")
    assert seen[0][3]["max_new_tokens"] == speech_token_budget("Hello there.")


def test_cached_runaway_renders_are_generated_again():
    budget = speech_token_budget("—Claire asked.")
    assert usable_cached_render(None, budget) is None
    assert usable_cached_render({"duration_seconds": 1.4}, budget) == {"duration_seconds": 1.4}
    assert usable_cached_render({"duration_seconds": 162.9}, budget) is None


def _take_provider(durations: list[float]):
    requests = []

    def generate(batch):
        requests.extend(batch)
        return [{"success": True, "audio": _wav_seconds(durations[len(requests) - 1]),
                 "take": len(requests)}]

    return SimpleNamespace(generate_audio_batch=generate), requests


def _tails_by_duration(tails: dict[float, float | None]):
    def check(audio, duration, language):
        assert language == "en" and audio[:4] == b"RIFF"
        return tails[round(duration, 1)]
    return check


def test_a_take_that_runs_on_past_its_text_is_generated_again_and_the_shortest_tail_kept():
    provider, requests = _take_provider([6.0, 5.0, 2.0])
    response, _audio, duration, _rate, bounds = _synthesize(
        provider, _unit("Perugius stopped moving."), "voice", {"parity_mode": False},
        take_check=_tails_by_duration({6.0: 4.5, 5.0: 3.1, 2.0: 0.3}),
    )
    assert len(requests) == 3 and all(request["parameters"]["parity_mode"] is False for request in requests)
    assert response["take"] == 3 and duration == pytest.approx(2.0)
    assert bounds["run_on_retries"] == 2 and bounds["speech_tail_seconds"] == 0.3


def test_run_on_retries_stop_at_their_limit_and_keep_the_best_checked_take():
    provider, requests = _take_provider([6.0, 4.0, 7.0, 1.0])
    response, _audio, _duration, _rate, bounds = _synthesize(
        provider, _unit("Perugius stopped moving."), "voice", {"parity_mode": False},
        take_check=_tails_by_duration({6.0: 4.5, 4.0: 2.6, 7.0: None, 1.0: 0.1}),
    )
    # An unchecked retry never replaces a measured take; the fourth take is never asked for.
    assert len(requests) == 3 and response["take"] == 2
    assert bounds["run_on_retries"] == 2 and bounds["speech_tail_seconds"] == 2.6


@pytest.mark.parametrize("tail", [None, 0.0, 2.0])
def test_takes_that_end_with_their_text_or_cannot_be_checked_are_kept(tail):
    provider, requests = _take_provider([1.0])
    *_, bounds = _synthesize(provider, _unit("he began."), "voice", {"parity_mode": False},
                             take_check=lambda *_: tail)
    assert len(requests) == 1
    assert bounds["run_on_retries"] == 0 and bounds["speech_tail_seconds"] == tail


def test_cached_takes_are_checked_once_for_speech_past_their_text(tmp_path):
    blobs = LocalBlobStore(tmp_path / "blobs")
    audio = base64.b64decode(_wav_seconds(5.0))
    stored = blobs.put_bytes("audiobook/render/take.wav", audio)
    cached = {"id": "ab:render:old", "duration_seconds": 5.0, "storage_key": "audiobook/render/take.wav",
              "audio_checksum": stored["checksum_sha256"], "diagnostics": {}}
    seen = []

    def check(tail):
        def measure(data, duration, language):
            seen.append((data == audio, duration, language))
            return tail
        return measure

    assert checked_cached_render(cached, blobs, "en", check(4.0)) is None
    assert checked_cached_render(cached, blobs, "en", check(0.4)) is cached
    assert checked_cached_render(cached, blobs, "en", check(None)) is cached
    assert seen == [(True, 5.0, "en")] * 3
    # A take measured when it was generated, or with no audio to read, is not checked again.
    measured = {**cached, "diagnostics": {"speech_tail_seconds": 2.4}}
    assert checked_cached_render(measured, blobs, "en", check(9.0)) is measured
    assert checked_cached_render({**cached, "storage_key": None}, blobs, "en", check(9.0)) is not None
    assert checked_cached_render(None, blobs, "en", check(9.0)) is None
    assert len(seen) == 3
