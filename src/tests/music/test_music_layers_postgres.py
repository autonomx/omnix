"""Splitting a version into layers and mixing them, on PostgreSQL with a stand-in for the audio service."""
from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.gpu.lock import GpuTaken
from app.platform.music import audio, files, layer_jobs, service, takes
from app.platform.music.inputs import (
    CreateSong,
    LayerLevel,
    MixSong,
    RedoPart,
    SplitLayers,
)
from app.platform.music.splice import EditError, to_audio, to_float
from app.platform.voice.contracts import AudioServiceUnavailable, AudioToolRequestError

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
SHARES = {"vocals": 0.4, "drums": 0.3, "bass": 0.2}


class Separator:
    """Every stem is a fixed share of what it is given."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.asked = folder, list[tuple[str, tuple[str, ...]]]()
        self.trouble: Exception | None = None
        self.before: Callable[[], None] = lambda: None

    def stems(self, song: bytes, filename: str, *, model: str, wanted: tuple[str, ...]) -> dict[str, bytes]:
        self.asked.append((model, wanted))
        self.before()
        if self.trouble is not None:
            raise self.trouble
        given = self.folder / filename
        given.write_bytes(song)
        found = {}
        for name in wanted:
            path = self.folder / f"{name}.flac"
            audio.write(path, to_audio(to_float(audio.read(given)) * SHARES[name]))
            found[name] = path.read_bytes()
        return found


@pytest.fixture
def separator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Separator:
    made = Separator(tmp_path)
    monkeypatch.setattr(layer_jobs, "client_factory", lambda: made)
    return made


def _song(studio: Any) -> Any:
    request = takes.submit(*studio.where, CreateSong(form_key="form-0001", style="folk", length_seconds=30, language="en",
                                                     lyrics="[Verse 1]\nRain on the harbour\nLights in the bay"))
    studio.work_all()
    return takes.keep(*studio.where, request.id, 1)


def _split(studio: Any, version_id: str, key: str = "form-split") -> Any:
    return takes.submit(*studio.where, SplitLayers(form_key=key, operation="layers", source_version_id=version_id))


def _mix(studio: Any, version_id: str, *levels: LayerLevel) -> Any:
    request = takes.submit(*studio.where, MixSong(form_key="form-mix-1", operation="mix", source_version_id=version_id,
                                                  levels=list(levels)))
    studio.work_all()
    [take] = takes.get_request(*studio.where, request.id).takes
    assert take.state == "ready", take.error_message
    return service.get_version(*studio.where, take.version_id)


def _space(studio: Any) -> int:
    return service.storage(*studio.where, 10).versions


def _sound(asset_id: str) -> np.ndarray:
    return to_float(audio.read(files.local_file(asset_id)))


def test_a_split_song_adds_up_and_is_split_once(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    before = _space(studio)
    request = _split(studio, song.version_id)
    assert len(request.takes) == 1
    assert request.song_title == song.detail.song.title != ""
    studio.work_all()
    assert separator.asked == [("roformer", ("vocals",)), ("demucs", ("drums", "bass"))]
    version = service.get_version(*studio.where, song.version_id)
    assert [layer.kind for layer in version.layers] == ["vocals", "drums", "bass", "other"]
    total = sum(_sound(layer.audio_asset_id) for layer in version.layers)
    assert np.allclose(total, _sound(version.audio_asset_id), atol=4)
    # Nothing to choose, so no request is left on the page, and the space it takes is told.
    assert [each.operation for each in takes.list_requests(*studio.where)] == ["create"]
    held = sum(layer.audio_bytes for layer in version.layers)
    assert held > 0 and _space(studio) == before + held
    with pytest.raises(service.MusicConflict):
        _split(studio, song.version_id, "form-split-2")
    with pytest.raises(service.MusicConflict):
        takes.more_takes(*studio.where, request.id, 1)
    with pytest.raises(service.MusicConflict):
        takes.keep(*studio.where, request.id, 1)


def test_a_mix_needs_the_layers(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    with pytest.raises(EditError, match="Split the song"):
        _mix(studio, song.version_id, LayerLevel(kind="vocals", gain=0))


def test_karaoke_keeps_the_words_and_an_edit_of_it_stays_unsung(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    _split(studio, song.version_id)
    studio.work_all()
    source = service.get_version(*studio.where, song.version_id)
    version = _mix(studio, song.version_id, LayerLevel(kind="vocals", gain=0))
    assert (version.kind, version.instrumental, version.length_samples) == ("mix", True, source.length_samples)
    assert [line.text for line in version.lyrics] == [line.text for line in source.lyrics] and version.layers == []
    assert np.allclose(_sound(version.audio_asset_id), _sound(source.audio_asset_id) * 0.6, atol=4)
    assert service.get_song(*studio.where, version.song_id).song.current_version_id == version.id
    redo = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", source_version_id=version.id,
                                                start=480_000, end=960_000))
    studio.work_all()
    asked = studio.engine.started[-1]
    assert asked.lyrics == "" and asked.instrumental
    again = service.get_version(*studio.where, takes.keep(*studio.where, redo.id, 1).version_id)
    assert again.instrumental and len(again.lyrics) == len(version.lyrics)


@pytest.mark.parametrize("trouble", [GpuTaken("a song"), AudioServiceUnavailable("The audio service isn't running.")])
def test_a_split_waits_for_the_card_and_for_the_service(studio: Any, separator: Separator, trouble: Exception) -> None:
    song = _song(studio)
    separator.trouble = trouble
    request = _split(studio, song.version_id)
    for _ in range(4):
        job = studio.work()
        assert job is not None and job.status == "queued"
    [take] = takes.get_request(*studio.where, request.id).takes
    assert take.state == "waiting" and take.stage
    separator.trouble = None
    studio.work_all()
    assert len(service.get_version(*studio.where, song.version_id).layers) == 4


def test_a_split_that_fails_says_why_and_leaves_nothing(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    separator.trouble = AudioToolRequestError("The separation model isn't set up.")
    request = _split(studio, song.version_id)
    studio.work_all()
    [take] = takes.get_request(*studio.where, request.id).takes
    assert (take.state, take.error_message) == ("failed", "The separation model isn't set up.")
    assert service.get_version(*studio.where, song.version_id).layers == []


def test_layers_can_be_removed_and_made_again(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    before = _space(studio)
    _split(studio, song.version_id)
    studio.work_all()
    assets = [layer.audio_asset_id for layer in service.get_version(*studio.where, song.version_id).layers]
    assert service.delete_layers(*studio.where, song.version_id).layers == []
    assert _space(studio) == before
    for asset in assets:
        with pytest.raises(FileNotFoundError):
            files.local_file(asset)
    _split(studio, song.version_id, "form-split-2")
    studio.work_all()
    assert len(service.get_version(*studio.where, song.version_id).layers) == 4


def test_the_layers_go_with_their_version_and_with_the_song(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    _split(studio, song.version_id)
    studio.work_all()
    mix = _mix(studio, song.version_id, LayerLevel(kind="drums", gain=1.5))
    first = [layer.audio_asset_id for layer in service.get_version(*studio.where, song.version_id).layers]
    service.delete_version(*studio.where, song.version_id)
    _split(studio, mix.id, "form-split-2")
    studio.work_all()
    second = [layer.audio_asset_id for layer in service.get_version(*studio.where, mix.id).layers]
    assert len(second) == 4
    service.update_song(*studio.where, mix.song_id, {"binned": True})
    service.delete_song(*studio.where, mix.song_id)
    for asset in (*first, *second):
        with pytest.raises(FileNotFoundError):
            files.local_file(asset)
    assert _space(studio) == 0


def test_a_version_deleted_during_its_split_gets_no_layers(studio: Any, separator: Separator) -> None:
    song = _song(studio)
    redo = takes.submit(*studio.where, RedoPart(form_key="form-redo", operation="redo", start=480_000, end=960_000,
                                                source_version_id=song.version_id))
    studio.work_all()
    takes.keep(*studio.where, redo.id, 1)

    def delete() -> None:
        if separator.asked[-1][0] == "demucs":
            service.delete_version(*studio.where, song.version_id)

    separator.before = delete
    split = _split(studio, song.version_id)
    studio.work_all()
    assert [model for model, _ in separator.asked] == ["roformer", "demucs"]
    with studio.database.transaction() as connection:
        layers = connection.execute("SELECT count(*) FROM omnix_music_layers WHERE workspace_id = %s",
                                    (studio.context.workspace_id,)).fetchone()[0]
        assets = [row[0] for row in connection.execute(
            "SELECT id FROM omnix_assets WHERE workspace_id = %s AND metadata->>'title' = 'Vocals'",
            (studio.context.workspace_id,)).fetchall()]
    assert layers == 0 and len(assets) == 1
    with pytest.raises(FileNotFoundError):
        files.local_file(assets[0])
    assert [take.state for take in takes.get_request(*studio.where, split.id).takes] == ["cancelled"]
