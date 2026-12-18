"""The Narration setting (docs/rpg/design/storytelling.md, 2): Brief, Vivid or Immersive sets how much the storyteller
writes, and nothing else."""
from __future__ import annotations

import contextvars

import pytest

from app.apps.rpg.narration.narration_style import current_narration_style, narration_style_scope, styled_profile
from app.apps.rpg.narration.narrative_engine.authority import PresentationProfile
from app.apps.rpg.session.narrative_engine_bridge import _profiles

FAST, IMMERSIVE, CINEMATIC = PresentationProfile.FAST, PresentationProfile.IMMERSIVE, PresentationProfile.CINEMATIC


@pytest.mark.parametrize(("style", "dialogue", "scene"), [
    (None, FAST, IMMERSIVE),  # no setting: each mode's own default, as before
    ("vivid", FAST, IMMERSIVE),
    ("brief", FAST, FAST),
    ("immersive", CINEMATIC, CINEMATIC),
    ("novel-length", FAST, IMMERSIVE),  # an unknown name is the default
])
def test_the_style_picks_the_narrators_profile(style, dialogue, scene) -> None:
    with narration_style_scope(style):
        assert styled_profile(FAST) is dialogue and styled_profile(IMMERSIVE) is scene
        assert _profiles({}, IMMERSIVE) == (scene, IMMERSIVE)  # styled, and what another take is styled from
        assert _profiles({"presentation_profile": "fast"}, IMMERSIVE) == (FAST, FAST)  # a profile the turn names stands


def test_the_narration_after_the_commit_keeps_the_turns_style() -> None:
    with narration_style_scope("immersive"):
        copied = contextvars.copy_context()  # as the turn route hands the narration to its thread
    assert current_narration_style() == "vivid"
    assert copied.run(current_narration_style) == "immersive"
