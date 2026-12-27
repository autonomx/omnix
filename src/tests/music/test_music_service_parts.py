"""The music service's small parts: what an engine needs, its runs on disk, its files, and ACE-Step's settings."""
from __future__ import annotations

import inspect
import os
import runpy
import time
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.platform.music import captions
from app.platform.music.contracts import (
    BLOCK_SAMPLES,
    SAMPLE_RATE,
    EngineRun,
    RunStatus,
)
from app.platform.music.engines import ENGINES
from services.music import ace_step_engine, engine_child, engine_files, needs, runs
from services.music.engine_child import RunFailed
from services.music.needs import Free, Needs, missing_to_load, missing_to_make, needs_of

MEASURED = Needs(gpu_load=9.0, songs=((180, 11.0), (480, 14.0)), ram=3.0, commit=12.0, ram_take=1.0, commit_take=2.0)


def test_a_song_needs_what_the_next_longer_measured_one_needed() -> None:
    assert MEASURED.gpu_for(60) == 11.0 and MEASURED.gpu_for(181) == 14.0 and MEASURED.gpu_for(999) == 14.0
    assert MEASURED.gpu_limit == 14.0 and replace(MEASURED, limit=15.0).gpu_limit == 15.0


def test_every_engine_omnix_offers_was_measured_and_may_take_what_it_was_measured_with() -> None:
    for name, info in ENGINES.items():
        measured = needs.MEASURED[name]
        if name == "fake":
            continue
        assert max(length for length, _peak in measured.songs) == info.longest_seconds
        assert measured.gpu_limit >= max(peak for _length, peak in measured.songs)
        assert measured.gpu_limit <= measured.gpu_for(info.longest_seconds) + needs.GPU_MARGIN_GB


@pytest.mark.parametrize(("free", "said"), [
    (Free(13.0, 5.0, 20.0), ""),
    (Free(12.9, 5.0, 20.0), "Music needs 13.0 GB of free graphics memory and 12.9 GB is free."),
    (Free(13.0, 4.9, 20.0), "Music needs 5.0 GB of free memory and 4.9 GB is free."),
    (Free(13.0, 5.0, 19.9), "Music needs 20.0 GB of free memory with the page file and 19.9 GB is free."),
    (Free(None, 5.0, 20.0), "How much graphics memory is free can't be read."),
])
def test_the_margins_are_kept_free_when_the_engine_loads(free: Free, said: str) -> None:
    assert missing_to_load(MEASURED, 180, free) == said


def test_a_loaded_engine_needs_only_what_a_take_adds() -> None:
    assert missing_to_make(MEASURED, 480, Free(7.0, 3.0, 10.0), held_gb=9.0) == ""
    assert "graphics memory" in missing_to_make(MEASURED, 480, Free(6.9, 3.0, 10.0), held_gb=9.0)
    assert missing_to_make(needs.NOTHING, 480, Free(None, None, None), held_gb=0) == ""


def test_an_engine_nobody_measured_has_no_needs_until_they_are_given(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OMNIX_MUSIC_NEEDS", raising=False)
    assert needs_of("no-such-engine") is None and needs_of("fake") == needs.NOTHING
    monkeypatch.setenv("OMNIX_MUSIC_NEEDS", '{"no-such-engine": {"gpu_load": 5, "songs": [[180, 7.5]], "ram": 2}}')
    assert needs_of("no-such-engine") == Needs(gpu_load=5.0, songs=((180, 7.5),), ram=2.0)
    monkeypatch.setenv("OMNIX_MUSIC_NEEDS", "not json")
    assert needs_of("no-such-engine") is None


def test_a_run_that_was_cut_off_is_ended_after_a_restart(tmp_path: Path) -> None:
    store = runs.RunStore(tmp_path)
    store.begin(EngineRun(key="request:1", operation="create", length_samples=SAMPLE_RATE))
    store.save(RunStatus(key="request:2", state="done", progress=1.0))
    again = runs.RunStore(tmp_path)
    assert again.status("request:1").state == "ended" and again.status("request:2").state == "done"
    assert again.status("request:3").state == "missing"


def test_a_running_takes_source_is_never_replaced_or_dropped(tmp_path: Path) -> None:
    store = runs.RunStore(tmp_path)
    store.put_source("request:1", b"first")
    store.begin(EngineRun(key="request:1", operation="redo", length_samples=SAMPLE_RATE))
    store.put_source("request:1", b"second")
    store.collected("request:1")
    assert store.source("request:1").read_bytes() == b"first"
    store.save(RunStatus(key="request:1", state="done"))
    store.collected("request:1")
    assert not store.source("request:1").exists() and store.status("request:1").state == "done"


def test_what_a_stopped_engine_left_goes_with_its_run(tmp_path: Path) -> None:
    store = runs.RunStore(tmp_path)

    def left_behind() -> Path:
        folder = store.sound("request:1").parent / f"{runs.SCRATCH}abc"
        folder.mkdir(parents=True)
        (folder / "part.npy").write_bytes(b"part")
        return folder

    for over in (lambda: store.begin(EngineRun(key="request:1", operation="create", length_samples=SAMPLE_RATE)),
                 lambda: store.collected("request:1")):
        folder = left_behind()
        store.save(RunStatus(key="request:1", state="done"))
        over()
        assert not folder.exists()


def test_an_engines_logs_go_a_day_later(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine_child.tempfile, "tempdir", str(tmp_path))
    old, recent = engine_child.fresh_folder(), engine_child.fresh_folder()
    (tmp_path / "someone-elses").mkdir()
    long_ago = time.time() - 25 * 3600
    for folder in (old, tmp_path / "someone-elses"):
        os.utime(folder, (long_ago, long_ago))
    assert engine_child.fresh_folder().is_dir()
    assert (old.exists(), recent.exists(), (tmp_path / "someone-elses").exists()) == (False, True, True)


def test_old_runs_go_but_not_the_one_being_made(tmp_path: Path) -> None:
    store = runs.RunStore(tmp_path)
    store.save(RunStatus(key="old", state="done"))
    store.begin(EngineRun(key="making", operation="create", length_samples=SAMPLE_RATE))
    long_ago = time.time() - 2 * runs.KEEP_SECONDS
    for folder in tmp_path.iterdir():
        os.utime(folder, (long_ago, long_ago))
    store.save(RunStatus(key="new", state="done"))
    assert store.sweep() == 1
    assert [store.status(key).state for key in ("old", "making", "new")] == ["missing", "running", "done"]


def test_an_engine_is_installed_when_every_file_has_its_size(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = [SimpleNamespace(path="a.py", size=3), SimpleNamespace(path="sub/b.bin", size=2)]
    monkeypatch.setattr(engine_files.catalog, "load", lambda: SimpleNamespace(
        model=lambda _id: SimpleNamespace(files=files, revision="abc")))
    monkeypatch.setattr(engine_files, "model_folder", lambda model_id: tmp_path / model_id)
    assert len(engine_files.missing_files("ace-step-1.5-turbo")) == 4
    for model_id in (engine_files.CODE, engine_files.CORE):
        (tmp_path / model_id / "sub").mkdir(parents=True)
        (tmp_path / model_id / "a.py").write_bytes(b"abc")
        (tmp_path / model_id / "sub" / "b.bin").write_bytes(b"xy")
    assert engine_files.what_is_missing("ace-step-1.5-turbo") == ""
    (tmp_path / engine_files.CORE / "sub" / "b.bin").write_bytes(b"x")
    assert engine_files.missing_files("ace-step-1.5-turbo") == [f"{engine_files.CORE}/sub/b.bin"]
    assert "Install it in Models" in engine_files.what_is_missing("ace-step-1.5-turbo")
    options = engine_files.load_options("ace-step-1.5-turbo")
    assert Path(options["dit"]) == tmp_path / engine_files.CORE / "acestep-v15-turbo"
    assert Path(engine_files.load_options("ace-step-1.5-xl-turbo")["dit"]) == tmp_path / engine_files.XL_TURBO


def test_an_engine_with_an_environment_of_its_own_needs_that_too(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    python = tmp_path / "flash-python.exe"
    monkeypatch.setenv("OMNIX_MUSIC_FLASH_PYTHON", str(python))
    monkeypatch.setattr(engine_files, "missing_files", lambda _engine: [])
    assert engine_files.interpreter("ace-step-1.5-turbo") == ""
    assert engine_files.what_is_missing("ace-step-1.5-turbo") == ""
    assert "OMNIX_SETUP_MUSIC_FLASH=1" in engine_files.what_is_missing(engine_files.FLASH)
    python.write_bytes(b"")
    assert engine_files.interpreter(engine_files.FLASH) == str(python)
    assert engine_files.what_is_missing(engine_files.FLASH) == ""


def test_every_engines_parts_are_in_the_catalog() -> None:
    from app.platform.music.engines import ENGINES

    assert set(engine_files.PARTS) == set(ENGINES)
    known = engine_files.catalog.load()
    for parts in engine_files.PARTS.values():
        for model_id in parts.models:
            entry = known.model(model_id)
            assert entry.kind == "music" and entry.files
        if parts.dit:
            assert any(file.path.startswith(parts.dit + "/") for file in known.model(parts.dit_model).files)


def _run(**values: object) -> EngineRun:
    return EngineRun.model_validate({
        "key": "r:1", "operation": "create", "seed": 7, "style": "slow folk", "lyrics": "[Verse]\nOne line",
        "length_samples": 10 * SAMPLE_RATE, **values})


def test_a_new_song_is_planned_but_its_style_is_not_rewritten() -> None:
    values = ace_step_engine.settings(_run(tempo=92.4, language="en"), None)
    assert (values["task_type"], values["thinking"], values["use_cot_caption"]) == ("text2music", True, False)
    assert (values["caption"], values["bpm"], values["duration"], values["shift"]) == ("slow folk", 92, 10.0, 3.0)
    assert ace_step_engine.settings(_run(instrumental=True, lyrics=""), None)["lyrics"] == "[Instrumental]"
    assert ace_step_engine.settings(_run(trained_style="style-1"), None)["thinking"] is False


def test_an_edit_names_its_working_part_and_keeps_its_loudness(tmp_path: Path) -> None:
    redo = _run(operation="redo", working_start=2 * SAMPLE_RATE, working_end=4 * SAMPLE_RATE, difference=0.3)
    values = ace_step_engine.settings(redo, tmp_path / "song.flac")
    assert (values["repainting_start"], values["repainting_end"], values["repaint_strength"]) == (2.0, 4.0, 0.3)
    assert values["enable_normalization"] is False and values["thinking"] is False
    with pytest.raises(RunFailed, match="missing"):
        ace_step_engine.settings(redo, None)
    cover = ace_step_engine.settings(_run(operation="cover", cover_strength=0.4), tmp_path / "song.flac")
    assert "reference_audio" not in cover
    like = ace_step_engine.settings(_run(sounds_like=True), None, tmp_path / "like.flac")
    assert like["reference_audio"] == str(tmp_path / "like.flac") and like["task_type"] == "text2music"
    with pytest.raises(RunFailed):
        ace_step_engine.settings(_run(sounds_like=True), None)
    assert (cover["task_type"], cover["audio_cover_strength"]) == ("cover", 0.4)


class _Tensor:
    """What of a torch tensor is used."""

    def __init__(self, values: np.ndarray) -> None:
        self.values = values

    def detach(self) -> _Tensor:
        return self

    cpu = float = detach

    def numpy(self) -> np.ndarray:
        return self.values


def test_the_engines_sound_becomes_whole_blocks_or_exactly_what_the_edit_needs() -> None:
    sound = np.stack([np.full(BLOCK_SAMPLES * 2 + 5, 0.5), np.full(BLOCK_SAMPLES * 2 + 5, 2.0)])
    made = ace_step_engine.as_samples(_Tensor(sound), None)
    assert made.shape == (BLOCK_SAMPLES * 2, 2) and made.dtype == np.int32
    assert made[0, 0] == (1 << 22) << 8 and made[0, 1] == ((1 << 23) - 1) << 8
    longer = ace_step_engine.as_samples(_Tensor(sound[:1]), BLOCK_SAMPLES * 3)
    assert longer.shape == (BLOCK_SAMPLES * 3, 2) and not longer[-1].any() and (longer[:, 0] == longer[:, 1]).all()
    sound[0, 3] = np.nan
    with pytest.raises(RunFailed):
        ace_step_engine.as_samples(_Tensor(sound), None)


def test_line_times_follow_the_text_that_was_sent() -> None:
    def said(text: str, start: float) -> SimpleNamespace:
        return SimpleNamespace(text=text, start=start, end=start + 1, confidence=0.8)

    times = ace_step_engine.line_times(
        "[Chorus]\nSame line\nOther\nSame line", [said("[Chorus]", 0), said("Same line", 1), said("Same line", 5)])
    assert [(time.index, time.start_sample) for time in times] == [(0, SAMPLE_RATE), (2, 5 * SAMPLE_RATE)]


def test_memory_errors_are_told_apart() -> None:
    assert ace_step_engine.failed("CUDA out of memory. Tried to allocate").code == "out_of_memory"
    assert ace_step_engine.failed("Insufficient free VRAM (3 GB)").code == "out_of_memory"
    assert ace_step_engine.failed("KeyError: 'x'").code == "engine_failed"


def test_aces_answers_become_a_take_or_our_words(tmp_path: Path) -> None:
    asked = {}

    def generate(_dit: object, _planner: object, params: dict, config: dict, *, save_dir: object, progress: object):
        asked.update(params, **config)
        progress(0.3, desc="planning")
        progress(0.6)
        return answer

    engine = ace_step_engine.AceStepEngine("ace-step-1.5-turbo")
    engine.dit = engine.planner = SimpleNamespace(llm_initialized=True)
    engine.identity = {"id": "ace-step-1.5-turbo"}
    engine.torch = SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda: None))
    engine.inference = SimpleNamespace(GenerationParams=dict, GenerationConfig=dict, generate_music=generate)
    answer = SimpleNamespace(success=True, error=None, status_message="", extra_outputs={
        "lm_metadata": {"bpm": "118", "keyscale": "N/A", "timesignature": "4"}},
        audios=[{"sample_rate": SAMPLE_RATE, "tensor": _Tensor(np.zeros((2, SAMPLE_RATE)))}])
    stages: list[str] = []
    made = engine.make(_run(), None, tmp_path / "out.flac", lambda stage, _share: stages.append(stage))
    assert made.length_samples == SAMPLE_RATE and made.tempo == 118.0 and made.musical_key == ""
    assert stages == ["planning", "planning", "generating", "decoding"] and asked["seeds"] == [7]
    answer = SimpleNamespace(success=False, error="CUDA out of memory", status_message="", audios=[], extra_outputs={})
    with pytest.raises(RunFailed) as caught:
        engine.make(_run(), None, tmp_path / "out.flac", lambda _stage, _share: None)
    assert caught.value.code == "out_of_memory"


def test_a_long_description_ends_where_a_sentence_ends() -> None:
    cut = ace_step_engine.whole_sentences
    assert cut("A lute.  It builds.", 100) == "A lute. It builds."
    assert cut("A lute plays alone. Then the drums and a choir come in.", 38) == "A lute plays alone."
    assert cut("A lute. Then slow drums, a choir and a fiddle come in", 40) == "A lute. Then slow drums"
    assert cut("one two three four", 12) == "one two"
    assert cut("At 3.5 minutes the choir comes in and goes on", 20) == "At 3.5 minutes the"


@pytest.mark.parametrize(("style", "singer", "asked"), [
    ("folk with a female lead vocal", "", "folk with a female lead vocal"),
    ("A gentle, breathy female lead vocal. Her voice is close.", "male", "A gentle, breathy male lead vocal. His voice is close."),
    ("A male lead with a female choir", "male", "A male lead with a female choir"),
    ("A female lead with a male choir", "male", "A male lead with a female choir"),
    ("folk rock, lute", "female", "Female lead vocal. folk rock, lute"),
    ("a woman sings", "male", "Male lead vocal. a man sings"),
])
def test_the_owner_says_who_sings(style: str, singer: Any, asked: str) -> None:
    assert captions.sung_by(style, singer, 512) == asked
    assert len(captions.sung_by("slow drums. " * 42, "male", 512)) <= 512


def test_without_a_style_ace_describes_the_recording_once_and_follows_that(tmp_path: Path) -> None:
    asked: list[dict] = []
    listened: list[str] = []

    def listen(path: str) -> str:
        listened.append(Path(path).name)
        return "codes"

    heard = SimpleNamespace(success=True, caption="folk rock,  lute and drums" + " warm" * 200, language="en", bpm=96,
                            keyscale="D minor", timesignature="N/A")
    engine = ace_step_engine.AceStepEngine("ace-step-1.5-turbo")
    engine.planner = SimpleNamespace(llm_initialized=True)
    engine.dit = SimpleNamespace(convert_src_audio_to_codes=listen)
    engine._make_room = lambda: None  # type: ignore[method-assign]
    engine.identity = {"id": "ace-step-1.5-turbo"}
    engine.torch = SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda: None))
    engine.inference = SimpleNamespace(
        GenerationParams=dict, GenerationConfig=dict, understand_music=lambda _planner, _codes: heard,
        generate_music=lambda _dit, _planner, params, _config, **_more: asked.append(params) or SimpleNamespace(
            success=True, error=None, status_message="", extra_outputs={},
            audios=[{"sample_rate": SAMPLE_RATE, "tensor": _Tensor(np.zeros((2, SAMPLE_RATE)))}]))
    first, second = tmp_path / "one.flac", tmp_path / "two.flac"
    first.write_bytes(b"toss")
    second.write_bytes(b"toss")

    def make(reference: Path, **values: object) -> object:
        return engine.make(_run().model_copy(update={"sounds_like": True, "style": "", **values}), None,
                           tmp_path / "out.flac", lambda _stage, _share: None, reference=reference)

    made = make(first)
    assert made.style_used.startswith("folk rock, lute and drums warm") and 500 < len(made.style_used) <= 512
    assert made.tempo == 96.0 and made.musical_key == "D minor"
    assert asked[-1]["caption"] == made.style_used and asked[-1]["bpm"] == 96
    assert made.heard.style.startswith(made.style_used.rstrip(".")) and (made.heard.tempo, made.heard.musical_key) == (96.0, "D minor")
    make(second, tempo=140.0)
    assert listened == ["one.flac"] and asked[-1]["bpm"] == 140, "another take of the same recording"
    sung = make(first, singer="male")
    assert sung.style_used.startswith("Male lead vocal. folk rock, lute")
    assert sung.heard.style.startswith("folk rock, lute"), "what was heard, without the singer that was asked for"
    assert make(first, singer="male", instrumental=True, lyrics="").style_used == made.style_used
    told = make(first, style="hip-hop")
    assert told.style_used == "hip-hop" and told.heard is None and listened == ["one.flac"]
    heard.caption = ""
    second.write_bytes(b"other")
    with pytest.raises(RunFailed) as caught:
        make(second)
    assert caught.value.code == "analyze_failed"


@pytest.mark.parametrize(("free", "limit", "stays"), [(8.0, 0.0, True), (2.0, 0.0, False), (8.0, 15.0, False), (8.0, 18.0, True)])
def test_the_planner_goes_when_the_sound_has_no_room_beside_it(free: float, limit: float, stays: bool) -> None:
    gib = 1024 ** 3
    engine = ace_step_engine.AceStepEngine("ace-step-1.5-xl-turbo")
    engine.limit, engine.core = limit, "core"
    engine.torch = SimpleNamespace(cuda=SimpleNamespace(
        mem_get_info=lambda _card: (free * gib, 24 * gib), memory_reserved=lambda _card: 14.6 * gib,
        memory_allocated=lambda _card: 14.5 * gib, empty_cache=lambda: None))
    engine.planner = SimpleNamespace(llm="weights", llm_initialized=True, llm_tokenizer="words", constrained_processor="rules")
    engine._make_room()
    assert engine.planner.llm_initialized is stays and (engine.planner.llm is not None) is stays


def test_a_planner_that_left_reads_only_its_weights_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """Its word list takes 25 seconds to read, and two takes of one song would each wait for it."""
    read: list[str] = []

    def weights(path: str, _device: str) -> tuple[bool, str]:
        read.append(Path(path).name)
        engine.planner.llm_initialized = True
        return True, "read"

    def everything(*_args: object, **_options: object) -> tuple[str, bool]:
        read.append("everything")
        engine.planner.llm_initialized = True
        return "read", True

    monkeypatch.setattr(ace_step_engine, "straight_to_the_card", lambda _torch: nullcontext())
    monkeypatch.setattr(ace_step_engine, "held_to", lambda _gb: nullcontext())
    engine = ace_step_engine.AceStepEngine("ace-step-1.5-xl-turbo")
    engine.torch, engine.core = None, "core"
    engine.planner = SimpleNamespace(
        llm_initialized=False, llm_tokenizer=None, constrained_processor=None, initialize=everything,
        _load_pytorch_model=weights)
    engine._load_planner()
    engine._load_planner()
    engine.planner.llm_initialized, engine.planner.llm_tokenizer, engine.planner.constrained_processor = False, "words", "rules"
    engine._load_planner()
    assert read == ["everything", ace_step_engine.PLANNER]


def test_the_child_fails_a_run_by_the_reason_its_engine_gave(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run as a module it would hold ``RunFailed`` twice, and an engine's own reason would be lost."""
    called: list[str] = []
    monkeypatch.setattr("services.music.engine_child.main", lambda: called.append("by name"))
    with pytest.warns(RuntimeWarning, match="engine_child"):
        runpy.run_module("services.music.engine_child", run_name="__main__")
    assert called == ["by name"]


def test_ace_step_still_sees_the_arguments_of_what_omnix_wraps() -> None:
    """ACE-Step passes only the arguments it finds in the function's signature."""
    made: list[tuple[str, int | None]] = []

    class Dit:
        def generate_music(self, captions: str, src_audio: str = "") -> None:
            made.append((captions, None))

        def tiled_encode(self, audio: str, chunk_size: int | None = None) -> None:
            made.append((audio, chunk_size))

    engine = ace_step_engine.AceStepEngine("ace-step-1.5-xl-turbo")
    engine.dit, engine._make_room = Dit(), lambda: made.append(("room", None))
    engine._wrap_the_sound()
    assert list(inspect.signature(engine.dit.generate_music).parameters) == ["captions", "src_audio"]
    engine.dit.generate_music("folk")
    engine.dit.tiled_encode("song")
    assert made == [("room", None), ("folk", None), ("song", ace_step_engine.READ_SAMPLES)]
