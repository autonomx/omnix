"""Writing down what is sung in an upload, on PostgreSQL with a fake separator and fake speech recognition."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from app.gpu.lock import GpuTaken
from app.platform.music import audio, heard, layer_jobs, service, takes, words_jobs
from app.platform.music.contracts import SAMPLE_RATE, MusicVersion
from app.platform.music.inputs import CreateSong
from app.platform.voice.contracts import SpeechRecognitionOff, TranscriptDocument

from .test_music_layers_postgres import Separator
from .test_music_takes_postgres import _upload

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def document(*words: tuple[str, float, float], language: str = "en") -> TranscriptDocument:
    return TranscriptDocument.model_validate({"language": language, "segments": [{
        "id": 0, "speaker": "", "start": words[0][1], "end": words[-1][2], "text": " ".join(word for word, *_ in words),
        "words": [{"word": word, "start": start, "end": end} for word, start, end in words]}] if words else []})


class Speech:
    """Speech recognition that hears what it is told to."""

    def __init__(self) -> None:
        self.running, self.asked = True, list[tuple[str, str]]()
        self.trouble: Exception | None = None
        self.document = document(("Rain", 1.0, 1.4), ("on", 1.4, 1.6), ("the", 1.6, 1.8), ("harbour", 1.8, 2.5),
                                 ("lights", 3.5, 4.0), ("in", 4.0, 4.2), ("the", 4.2, 4.4), ("bay", 4.4, 5.0))

    def read(self, sound: bytes, filename: str, *, language: str = "") -> Any:
        assert sound
        self.asked.append((filename, language))
        if self.trouble is not None:
            raise self.trouble
        return self.document


@pytest.fixture
def speech(monkeypatch: pytest.MonkeyPatch) -> Speech:
    made = Speech()
    monkeypatch.setattr(heard, "speech_recognition_running", lambda: made.running)
    monkeypatch.setattr(words_jobs, "transcribe_if_running", made.read)
    return made


@pytest.fixture
def separator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Separator:
    made = Separator(tmp_path)
    monkeypatch.setattr(layer_jobs, "client_factory", lambda: made)
    return made


@pytest.fixture
def upload(studio: Any, tmp_path: Path, separator: Separator) -> MusicVersion:
    request = _upload(studio, tmp_path)
    studio.work_all()
    version_id = takes.get_request(*studio.where, request.id).takes[0].version_id
    return service.get_version(*studio.where, version_id)


def test_the_words_are_read_from_the_voice_and_can_be_corrected(
    studio: Any, upload: MusicVersion, separator: Separator, speech: Speech,
) -> None:
    before = heard.heard_in(*studio.where, upload.id)
    assert (before.words, before.words_state, before.can_change_words) == ("", "", True)
    with pytest.raises(service.MusicConflict, match="Read them first"):
        heard.words_to_learn_from(*studio.where, upload.id)
    assert heard.start_words(*studio.where, upload.id).words_state == "waiting"
    assert heard.start_words(*studio.where, upload.id).words_state == "waiting"
    assert studio.work_all() == 1, "asked for twice, it is one job"
    assert separator.asked == [("roformer", ("vocals",))] and speech.asked == [("voice.flac", upload.language)]
    after = heard.heard_in(*studio.where, upload.id)
    assert (after.words, after.words_state) == ("Rain on the harbour\nlights in the bay", "")
    version = service.get_version(*studio.where, upload.id)
    assert not version.instrumental and version.language == (upload.language or "en")
    assert [(line.start_sample, line.time_source) for line in version.lyrics] == [
        (SAMPLE_RATE, "suggested"), (round(3.5 * SAMPLE_RATE), "suggested")]
    # Kept apart from the song: nothing of the separation is left in it.
    assert version.layers == [] and version.audio_asset_id == upload.audio_asset_id
    service.change_version(*studio.where, upload.id, service.VersionChange(lyrics="Rain on the harbour wall"))
    assert heard.words_to_learn_from(*studio.where, upload.id) == "Rain on the harbour wall"


def test_speech_recognition_is_never_started_for_it(studio: Any, upload: MusicVersion, speech: Speech) -> None:
    speech.running = False
    with pytest.raises(service.MusicConflict, match="Start it from the Omnix launcher") as refused:
        heard.start_words(*studio.where, upload.id)
    assert refused.value.code == "music_speech_off" and studio.work_all() == 0
    # Stopped between the asking and the work.
    speech.running, speech.trouble = True, SpeechRecognitionOff("gone")
    heard.start_words(*studio.where, upload.id)
    studio.work_all()
    failed = heard.heard_in(*studio.where, upload.id)
    assert (failed.words_state, failed.words_message) == ("failed", heard.SPEECH_OFF)
    assert heard.stop_words(*studio.where, upload.id).words_state == ""


def test_what_the_owner_writes_or_gives_up_wins(studio: Any, upload: MusicVersion, speech: Speech) -> None:
    heard.start_words(*studio.where, upload.id)
    service.change_version(*studio.where, upload.id, service.VersionChange(lyrics="My own words"))
    studio.work_all()
    assert heard.heard_in(*studio.where, upload.id).words == "My own words" and speech.asked == []
    heard.start_words(*studio.where, upload.id)
    assert heard.stop_words(*studio.where, upload.id).words_state == ""
    assert studio.work_all() == 0 and heard.heard_in(*studio.where, upload.id).words == "My own words"
    speech.document = document()
    heard.start_words(*studio.where, upload.id)
    studio.work_all()
    silent = heard.heard_in(*studio.where, upload.id)
    assert silent.words == "My own words" and "No words were heard" in silent.words_message


def test_it_waits_for_the_graphics_card(studio: Any, upload: MusicVersion, speech: Speech) -> None:
    speech.trouble = GpuTaken("a song is being made")
    heard.start_words(*studio.where, upload.id)
    studio.work()
    assert heard.heard_in(*studio.where, upload.id).words_state == "waiting"
    speech.trouble = None
    studio.work_all()
    assert heard.heard_in(*studio.where, upload.id).words


def test_a_made_song_keeps_the_words_it_was_made_with(studio: Any, speech: Speech) -> None:
    request = takes.submit(*studio.where, CreateSong(form_key="form-made", style="folk", instrumental=True), count=1)
    studio.work_all()
    version = takes.keep(*studio.where, request.id, 1).detail.versions[0]
    with pytest.raises(service.MusicConflict, match="made with"):
        heard.start_words(*studio.where, version.id)
    with pytest.raises(service.MusicNotFound):
        heard.start_words(*studio.where, "version:none")


def test_a_stored_voice_is_not_separated_again(
    studio: Any, upload: MusicVersion, separator: Separator, speech: Speech, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.platform.music.repository.PostgresMusicRepository.layers",
                        lambda *_args: [{"kind": "vocals", "audio_asset_id": upload.audio_asset_id}])
    with audio_folder(studio) as folder:
        path = words_jobs._voice(*studio.where, {"id": upload.id, "audio_asset_id": "none"}, folder)
    assert separator.asked == [] and len(audio.read(path)) == upload.length_samples


def audio_folder(_studio: Any) -> Any:
    from app.platform.music import files

    return files.work_folder()
