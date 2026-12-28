"""Having a song sung in another voice, on PostgreSQL with stand-ins for the audio service and the singer."""
from __future__ import annotations

import os
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from app.gpu.lock import GpuTaken
from app.platform.music import audio, exports, files, service, takes
from app.platform.music.engines import NOT_FOR_TEACHING
from app.platform.music.inputs import (
    VOICE_WORDING,
    ChangeSinger,
    CreateSong,
    LayerLevel,
    MixSong,
    SplitLayers,
)
from app.platform.music.service import transaction
from app.platform.music.splice import EditError, to_float
from app.platform.music.voices import PERSONS_VOICE, of_a_person
from app.platform.voice.contracts import AudioServiceUnavailable

from .test_music_layers_postgres import Separator, separator

__all__ = ["separator"]

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def _song(studio: Any, name: str = "song-one", **values: Any) -> Any:
    request = takes.submit(*studio.where, CreateSong(form_key=f"form-{name}", style="folk", length_seconds=30, language="en",
                                                     title=name, **{"lyrics": "[Verse 1]\nRain on the harbour", **values}))
    studio.work_all()
    return service.get_version(*studio.where, takes.keep(*studio.where, request.id, 1).version_id)


def _as_upload(studio: Any, version_id: str) -> None:
    """The version as if its owner had uploaded it."""
    with transaction(studio.where[0]) as repository:
        repository.connection.execute("UPDATE omnix_music_versions SET kind = 'upload' WHERE id = %s", (version_id,))


def _change(studio: Any, song: str, singer: str, key: str = "form-sing-1", **values: Any) -> Any:
    return takes.submit(*studio.where, ChangeSinger(form_key=key, operation="singer", source_version_id=song,
                                                    singer_version_id=singer, **values))


def _take(studio: Any, request: Any) -> Any:
    return takes.get_request(*studio.where, request.id).takes[0]


def _made(studio: Any, request: Any) -> Any:
    """The version of the take, once its owner kept it."""
    return service.get_version(*studio.where, takes.keep(*studio.where, request.id, 1).version_id)


def _sound(asset_id: str) -> np.ndarray:
    return to_float(audio.read(files.local_file(asset_id)))


def test_whose_voice_it_is() -> None:
    marked, plain = ("singer", {PERSONS_VOICE: {}}), ("singer", {})
    assert not of_a_person([("redo", {}), ("create", {})])
    assert of_a_person([("mix", {}), ("cover", {}), ("upload", {})])
    assert not of_a_person([("trim", {}), plain, ("upload", {})]), "a made voice took the place of the person's"
    assert of_a_person([("trim", {}), marked, ("create", {})])


def test_only_the_voice_is_another(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    request = _change(studio, song.id, singer.id, shift="octave_down")
    assert len(request.takes) == 1 and request.song_title == "song-one"
    studio.work_all()
    assert separator.asked == [("roformer", ("vocals",))] * 2
    [(_key, voice, other, shift)] = studio.engine.sung
    assert shift == "octave_down" and voice and other
    take = _take(studio, request)
    assert take.state == "ready", take.error_message
    # It is heard before it is kept.
    assert take.version_id is None and service.get_song(*studio.where, song.song_id).song.current_version_id == song.id
    made = _made(studio, request)
    assert service.get_song(*studio.where, made.song_id).song.current_version_id == made.id
    assert (made.kind, made.parent_version_id, made.length_samples) == ("singer", song.id, song.length_samples)
    assert made.lyrics == song.lyrics and made.style == song.style
    # The voice is 0.4 of the song, and the stand-in sings it half as loud.
    assert np.allclose(_sound(made.audio_asset_id), _sound(song.audio_asset_id) * 0.8, atol=4)
    assert (made.engine["singer"], made.engine["singer_title"]) == (singer.id, "song-two")
    assert PERSONS_VOICE not in made.engine
    with pytest.raises(service.MusicConflict):
        takes.more_takes(*studio.where, request.id, 1)


def test_an_uploaded_voice_needs_its_owners_agreement_every_time(studio: Any, separator: Separator) -> None:
    song, theirs, third = _song(studio), _song(studio, "song-two"), _song(studio, "song-three")
    _as_upload(studio, theirs.id)
    assert takes.voice_in(*studio.where, theirs.id).of_a_person and not takes.voice_in(*studio.where, song.id).of_a_person
    with pytest.raises(service.MusicConflict) as refused:
        _change(studio, song.id, theirs.id)
    assert refused.value.code == "music_voice_not_confirmed"
    request = _change(studio, song.id, theirs.id, voice_confirmed=True)
    studio.work_all()
    made = _made(studio, request)
    said = made.engine[PERSONS_VOICE]
    assert said["wording"] == VOICE_WORDING and said["confirmed_by"] == studio.where[1].user_id
    # The voice is still theirs in the song that was made with it.
    with pytest.raises(service.MusicConflict) as again:
        _change(studio, third.id, made.id, "form-sing-2")
    assert again.value.code == "music_voice_not_confirmed"
    # The song that had a person's voice and now has a made one is nobody's.
    request = _change(studio, theirs.id, third.id, "form-sing-3")
    studio.work_all()
    freed = _made(studio, request)
    assert PERSONS_VOICE not in freed.engine
    assert _change(studio, song.id, freed.id, "form-sing-4").takes


def test_what_cannot_be_asked_for(studio: Any, separator: Separator) -> None:
    song, tune = _song(studio), _song(studio, "song-two", lyrics="", instrumental=True)
    with pytest.raises(ValidationError):
        ChangeSinger(form_key="form-sing-1", operation="singer", source_version_id=song.id,
                     singer_version_id=song.id)
    with pytest.raises(EditError, match="Nobody sings"):
        _change(studio, tune.id, song.id)
    with pytest.raises(service.MusicConflict, match="Nobody sings"):
        _change(studio, song.id, tune.id)
    with pytest.raises(service.MusicConflict, match="isn't there any more"):
        _change(studio, song.id, "nothing")
    service.update_song(*studio.where, tune.song_id, {"binned": True})
    with pytest.raises(service.MusicConflict, match="trash"):
        _change(studio, song.id, tune.id)
    assert not separator.asked and not studio.engine.sung


def test_voices_that_are_already_apart_are_used(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    for number, version in enumerate((song, singer)):
        takes.submit(*studio.where, SplitLayers(form_key=f"form-split-{number}", operation="layers",
                                                source_version_id=version.id))
    studio.work_all()
    asked = len(separator.asked)
    request = _change(studio, song.id, singer.id)
    studio.work_all()
    assert _take(studio, request).state == "ready" and len(separator.asked) == asked


def test_it_waits_before_the_voices_are_taken_out(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    request = _change(studio, song.id, singer.id)
    studio.engine.singer_waits = "Changing the singer needs 2.6 GB more."
    studio.work()
    take = _take(studio, request)
    assert (take.state, take.stage) == ("waiting", studio.engine.singer_waits) and not separator.asked
    studio.engine.singer_waits = ""
    for trouble in (GpuTaken(), AudioServiceUnavailable("The audio service is off.")):
        separator.trouble = trouble
        studio.work()
        assert _take(studio, request).state == "waiting"
    separator.trouble = None
    studio.work_all()
    assert _take(studio, request).state == "ready"


def test_what_the_singer_cannot_do_is_said(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    studio.engine.no_singer = "Install the singer in Models."
    request = _change(studio, song.id, singer.id)
    studio.work_all()
    assert _take(studio, request).error_message == "Install the singer in Models." and not separator.asked
    studio.engine.no_singer = ""
    studio.engine.fail_with = ("singer_too_short", "There is too little singing.")
    request = _change(studio, song.id, singer.id, "form-sing-2")
    studio.work_all()
    take = _take(studio, request)
    assert (take.state, take.error_message) == ("failed", "There is too little singing.")


def test_a_cancelled_one_leaves_nothing(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    request = _change(studio, song.id, singer.id)
    separator.before = lambda: takes.drop_take(*studio.where, request.id, 1)
    studio.work_all()
    assert not studio.engine.sung and len(separator.asked) == 1
    assert [each.id for each in takes.list_requests(*studio.where) if each.operation == "singer" and each.takes
            and each.takes[0].state == "ready"] == []
    assert service.get_song(*studio.where, song.song_id).song.current_version_id == song.id


def test_the_singers_licence_goes_with_the_voice(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    with transaction(studio.where[0]) as repository:
        repository.connection.execute("UPDATE omnix_music_versions SET engine = engine || %s::jsonb WHERE id = %s",
                                      (f'{{"{NOT_FOR_TEACHING}": "flash"}}', singer.id))
    request = _change(studio, song.id, singer.id)
    studio.work_all()
    made = _made(studio, request)
    assert made.engine[NOT_FOR_TEACHING] == "flash"


def test_a_changed_song_can_be_mixed_and_counts_as_made_by_ai(studio: Any, separator: Separator) -> None:
    song, singer = _song(studio), _song(studio, "song-two")
    request = _change(studio, song.id, singer.id)
    studio.work_all()
    made = takes.keep(*studio.where, request.id, 1).version_id
    takes.submit(*studio.where, SplitLayers(form_key="form-split-1", operation="layers", source_version_id=made))
    studio.work_all()
    mix = takes.submit(*studio.where, MixSong(form_key="form-mix-1", operation="mix", source_version_id=made,
                                              levels=[LayerLevel(kind="vocals", gain=0)]))
    studio.work_all()
    assert _take(studio, mix).state == "ready"
    assert "singer" in exports._MADE_BY_AI
