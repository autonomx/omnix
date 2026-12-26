"""What the engine can't make is refused before anything is queued."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.platform.music.contracts import SAMPLE_RATE, MusicVersion
from app.platform.music.engines import ENGINES
from app.platform.music.inputs import CoverSong, RedoPart
from app.platform.music.recipes import check
from app.platform.music.splice import EditError


def test_a_cover_is_as_long_as_its_original_so_that_must_fit_the_engine() -> None:
    info = ENGINES["fake"]
    cover = CoverSong(operation="cover", form_key="form-key-1", source_version_id="v", style="slow waltz", lyrics="La la")
    song = MusicVersion(
        id="v", song_id="s", number=1, kind="upload", created_at=datetime(2026, 12, 25, tzinfo=timezone.utc),
        length_samples=info.longest_seconds * SAMPLE_RATE,
    )
    check(cover, song, info)
    with pytest.raises(EditError, match="at most"):
        check(cover, song.model_copy(update={"length_samples": song.length_samples + 1}), info)


def test_a_sung_cover_needs_words() -> None:
    """Without them the engine sang nothing at all, and the song was still called sung."""
    asked = {"operation": "cover", "form_key": "form-key-1", "source_version_id": "v", "style": "slow waltz"}
    with pytest.raises(ValidationError, match="Write the lyrics"):
        CoverSong.model_validate(asked)
    assert CoverSong.model_validate({**asked, "instrumental": True}).instrumental


def test_an_engine_with_notes_changes_only_its_own_songs_and_not_their_first_moment() -> None:
    info = ENGINES["fake"].model_copy(update={"edits_its_own": True, "redo_from_seconds": 1.0})
    own = MusicVersion(id="v", song_id="s", number=1, kind="create", created_at=datetime(2026, 12, 26, tzinfo=timezone.utc),
                       length_samples=60 * SAMPLE_RATE, engine={"id": "fake"})
    redo = RedoPart(operation="redo", form_key="form-key-1", source_version_id="v", start=SAMPLE_RATE, end=9 * SAMPLE_RATE)
    check(redo, own, info)
    with pytest.raises(EditError, match="very beginning"):
        check(redo.model_copy(update={"start": SAMPLE_RATE - 1}), own, info)
    # A trim, a mix and an upload have no engine; another engine's song has another.
    for engine in ({}, {"id": "ace-step-1.5-turbo"}):
        with pytest.raises(EditError, match="only change songs it made itself"):
            check(redo, own.model_copy(update={"engine": engine}), info)
    check(redo.model_copy(update={"start": 0}), own.model_copy(update={"engine": {}}), ENGINES["fake"])
