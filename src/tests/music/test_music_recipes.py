"""What the engine can't make is refused before anything is queued."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.platform.music.contracts import SAMPLE_RATE, MusicVersion
from app.platform.music.engines import ENGINES
from app.platform.music.inputs import CoverSong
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
