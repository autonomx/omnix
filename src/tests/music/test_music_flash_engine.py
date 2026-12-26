"""ACE Music v1 Flash's adapter, with a stand-in for Flash's own code: what it is asked, and what becomes of its sound."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.platform.music import audio
from app.platform.music.carried import carried, carry
from app.platform.music.contracts import SAMPLE_RATE, EngineRun
from app.platform.music.engines import ENGINES, FLASH_ENGINE
from services.music import ace_music_engine
from services.music.ace_music_engine import MARGIN, PAIR, AceMusicEngine, pairs, settings
from services.music.engine_child import RunFailed, engine_named

SONG = 60 * SAMPLE_RATE // PAIR * PAIR


def _tone(length: int, loud: float, pitch: float = 220.0) -> np.ndarray:
    wave = loud * np.sin(2 * np.pi * pitch * np.arange(length) / SAMPLE_RATE)
    return np.stack([wave, wave], axis=1).astype("<f4")


class Session:
    """Keeps its song on the disk as Flash's does, and remembers what it was asked."""

    asked: list[tuple[Any, ...]] = []

    def __init__(self, root: Path, options: dict[str, Any], key: str) -> None:
        self.directory, self.options, self.status = root / key, options, "created"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.pcm, self.events = self.directory / "audio.f32", []
        self.state: dict[str, Any] = {"metadata": {"bpm": "92", "keyscale": "G minor", "timesignature": "4", "language": "en"}}
        self.timeline, self.sound = SimpleNamespace(committed=0), np.zeros((0, 2), dtype="<f4")

    def emit(self, event: str, **fields: Any) -> None:
        self.events.append({"event": event, **fields})

    def save(self) -> None:
        self.sound.tofile(self.pcm)
        with (self.directory / "state.npz").open("wb") as file:
            np.savez(file, metadata=json.dumps({"committed": len(self.sound), "options": self.options}))

    @staticmethod
    def saved_metadata(path: Path) -> dict[str, Any]:
        with np.load(path) as saved:
            return dict(json.loads(saved["metadata"].item()))

    @classmethod
    def restore(cls, root: Path, key: str) -> Session:
        saved = cls.saved_metadata(root / key / "state.npz")
        old = cls(root, saved["options"], key)
        assert old.pcm.stat().st_size == saved["committed"] * 8 and (root / key / "events.jsonl").is_file()
        old.timeline.committed, old.sound = saved["committed"], np.fromfile(old.pcm, dtype="<f4").reshape(-1, 2)
        return old

    def new_branch(self, root: Path, options: dict[str, Any]) -> Session:
        raise AssertionError("the adapter names the new session")

    def replace(self, root: Path, seed: int, start: float, end: float, length: float | None, following: Any) -> Session:
        self.asked.append(("replace", seed, round(start * SAMPLE_RATE), round(end * SAMPLE_RATE), length, following))
        made = self.new_branch(root, self.options)
        made.sound = self.sound.copy()
        first, last = round(start * SAMPLE_RATE) - MARGIN, round(end * SAMPLE_RATE) + MARGIN
        made.sound[max(0, first):last] = _tone(len(made.sound[max(0, first):last]), 1.6, 330.0)
        return made

    def fork(self, root: Path, seed: int, seconds: float, *, overrides: dict[str, Any]) -> Session:
        cut = int(seconds * SAMPLE_RATE) // PAIR * PAIR
        self.asked.append(("fork", seed, cut, overrides))
        made = self.new_branch(root, {**self.options, **overrides})
        length = round(overrides["duration"] * SAMPLE_RATE) // PAIR * PAIR
        made.sound = np.concatenate([self.sound[:cut], _tone(length - cut, 0.5, 330.0)])
        return made


class Pipeline:
    fails = ""

    def run(self, session: Session) -> None:
        if self.fails:
            session.emit("error", message=self.fails)
            session.status = "failed"
            return
        session.emit("generation_progress", stage="music", current=50, total=100)
        session.emit("generation_progress", stage="dit", current=1, total=1)
        if not len(session.sound):
            session.sound = _tone(SONG, 1.25)
        session.status = "complete"
        session.save()


def _describe(old: Session, style: str, lyrics: str) -> None:
    Session.asked.append(("describe", old.options["caption"] != style, old.options["lyrics"] != lyrics))
    old.options = {**old.options, "caption": style, "lyrics": lyrics}


@pytest.fixture
def flash(monkeypatch: pytest.MonkeyPatch) -> AceMusicEngine:
    monkeypatch.setattr(Session, "asked", [])
    monkeypatch.setattr(ace_music_engine, "without_frame_noise", lambda sound: sound)
    engine = AceMusicEngine(FLASH_ENGINE)
    engine.identity = {"id": FLASH_ENGINE, "weights": {}}
    engine.session, engine.options, engine.pipeline = Session, dict, Pipeline()
    engine.executor = SimpleNamespace(
        describe_again=_describe, next_line=lambda given, old, new: None if old == new else 3)
    engine.sound_of = lambda path: np.memmap(path, dtype="<f4", mode="r").reshape(-1, 2)
    return engine


def _run(**more: Any) -> EngineRun:
    return EngineRun(**{"key": "take-1", "operation": "create", "seed": 7, "style": "folk", "lyrics": "[verse]\nOne\nTwo",
                        "length_samples": SONG, **more})


def _song(flash: AceMusicEngine, folder: Path) -> Path:
    path = folder / "song.flac"
    flash.make(_run(), None, path, lambda _stage, _share: None)
    return path


def test_the_engine_is_found_by_its_name_and_offers_only_what_it_does(flash: AceMusicEngine, tmp_path: Path) -> None:
    assert isinstance(engine_named(FLASH_ENGINE), AceMusicEngine)
    info = ENGINES[FLASH_ENGINE]
    # Flash takes 4,096 characters of both together.
    assert info.style_limit + info.lyrics_limit <= 4_096
    assert info.credit_url and info.owner_only and not info.outputs_may_teach and not info.styles and not info.sounds_like
    for operation in ("cover", "intro", "analyze"):
        assert operation not in info.operations
        with pytest.raises(RunFailed) as caught:
            flash.make(_run(operation=operation), tmp_path / "source.flac", tmp_path / "out.flac", lambda _s, _p: None)
        assert caught.value.code == "not_supported"


def test_a_song_is_asked_for_in_flashs_words() -> None:
    asked = settings(_run(tempo=92.0, musical_key="G minor", time_signature="4", language="en"))
    assert (asked["caption"], asked["duration"], asked["seed"], asked["bpm"]) == ("folk", 60.0, 7, 92.0)
    assert (asked["keyscale"], asked["timesignature"], asked["language"], asked["abc"]) == ("G minor", "4", "en", False)
    bare = settings(_run(style=" ", lyrics="words", instrumental=True))
    # Flash refuses a song without a style, and sings what it is given.
    assert bare["caption"] and bare["lyrics"] == ace_music_engine.INSTRUMENTAL


def test_a_new_song_is_brought_under_full_scale_and_carries_what_flash_remembers(flash: AceMusicEngine,
                                                                                tmp_path: Path) -> None:
    said: list[tuple[str, float]] = []
    target = tmp_path / "song.flac"
    made = flash.make(_run(), None, target, lambda stage, share: said.append((stage, share)))
    assert made.length_samples == SONG and made.tempo == 92.0 and made.musical_key == "G minor" and made.language == "en"
    assert made.lyrics == "[verse]\nOne\nTwo" and made.engine["id"] == FLASH_ENGINE
    peak = np.abs(audio.read(target).astype(np.float64)).max() / 2 ** 31
    assert 0.99 < peak < 1.0
    assert json.loads(np.load(io.BytesIO(carried(target)))["metadata"].item())["committed"] == SONG
    shares = [share for _stage, share in said]
    assert shares == sorted(shares) and [stage for stage, _share in said][:2] == ["planning", "generating"]
    # Nothing of the work is left beside the song.
    assert [path.name for path in tmp_path.iterdir()] == ["song.flac"]


def test_a_part_is_made_again_in_the_song_flash_had_and_the_rest_stays(flash: AceMusicEngine, tmp_path: Path) -> None:
    source, target = _song(flash, tmp_path), tmp_path / "redo.flac"
    start, end = 20 * SAMPLE_RATE, 30 * SAMPLE_RATE
    flash.make(_run(operation="redo", seed=9, working_start=start, working_end=end, lyrics="[verse]\nOne\nThree"),
               source, target, lambda _s, _p: None)
    first, last = pairs(start, end, SONG)
    assert Session.asked == [("describe", False, True), ("replace", 9, first, last, None, 3)]
    before, after = audio.read(source), audio.read(target)
    assert len(after) == len(before) and first <= start and last >= end
    outside = np.abs(np.delete(after.astype(np.int64) - before, np.s_[first - MARGIN:last + MARGIN], axis=0))
    assert outside.max() <= 4 << 8
    # The new part came louder than full scale at the song's level, and only that part was brought down.
    assert 0.99 < np.abs(after[first:last].astype(np.float64)).max() / 2 ** 31 < 1.0
    # A second change starts from the first one's record.
    flash.make(_run(operation="redo", working_start=0, working_end=start, lyrics="[verse]\n\nOne \nThree\n"), target, tmp_path / "again.flac",
               lambda _s, _p: None)
    # Its words are laid out a little differently, which is no change to them.
    assert Session.asked[-2] == ("describe", False, False) and Session.asked[-1][-1] is None
    assert Session.asked[-1][2:4] == (PAIR, pairs(0, start, SONG)[1])


def test_a_song_goes_on_from_where_it_was_cut(flash: AceMusicEngine, tmp_path: Path) -> None:
    source, target = _song(flash, tmp_path), tmp_path / "longer.flac"
    cut, length = 40 * SAMPLE_RATE, 90 * SAMPLE_RATE
    made = flash.make(_run(operation="continue", working_start=cut + 5, working_end=length, length_samples=length),
                      source, target, lambda _s, _p: None)
    assert Session.asked[-1] == ("fork", 7, cut // PAIR * PAIR, {"duration": 90.0})
    assert made.length_samples == length // PAIR * PAIR
    before, after = audio.read(source), audio.read(target)
    assert np.abs(after[:cut - MARGIN].astype(np.int64) - before[:cut - MARGIN]).max() <= 4 << 8


def test_a_song_flash_did_not_make_or_no_longer_fits_its_record_is_refused(flash: AceMusicEngine, tmp_path: Path) -> None:
    source = _song(flash, tmp_path)
    redo = _run(operation="redo", working_start=20 * SAMPLE_RATE, working_end=30 * SAMPLE_RATE)
    other = tmp_path / "other.flac"
    audio.write(other, audio.read(source))
    with pytest.raises(RunFailed) as caught:
        flash.make(redo, other, tmp_path / "out.flac", lambda _s, _p: None)
    assert caught.value.code == "not_its_own"
    audio.write(other, audio.read(source)[:30 * SAMPLE_RATE])
    carry(other, carried(source))
    with pytest.raises(RunFailed) as caught:
        flash.make(redo, other, tmp_path / "out.flac", lambda _s, _p: None)
    assert caught.value.code == "engine_failed" and not (tmp_path / "out.flac").exists()


@pytest.mark.parametrize(("said", "code"), [("CUDA out of memory", "out_of_memory"), ("it broke", "engine_failed")])
def test_flashs_own_reason_stays_in_the_log(flash: AceMusicEngine, tmp_path: Path, said: str, code: str) -> None:
    flash.pipeline.fails = said
    with pytest.raises(RunFailed) as caught:
        flash.make(_run(), None, tmp_path / "out.flac", lambda _s, _p: None)
    assert caught.value.code == code and said not in str(caught.value)


@pytest.mark.parametrize(("parts", "size"), [(2, 40_000_000), (30, 10)])
def test_a_record_that_unpacks_to_far_too_much_is_refused_before_it_is_opened(
        flash: AceMusicEngine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, parts: int, size: int) -> None:
    record = io.BytesIO()
    with zipfile.ZipFile(record, "w", zipfile.ZIP_DEFLATED) as file:
        file.writestr("omnix_level.json", "1.0")
        for number in range(parts):
            file.writestr(f"{number}.npy", b"\0" * size)
    source = tmp_path / "someone-elses.flac"
    audio.write(source, np.zeros((SONG, 2), dtype=np.int32))
    carry(source, record.getvalue())
    monkeypatch.setattr(Session, "saved_metadata", lambda _path: pytest.fail("opened"))
    with pytest.raises(RunFailed):
        flash.make(_run(operation="redo", working_start=0, working_end=PAIR), source, tmp_path / "new.flac",
                   lambda _stage, _share: None)
