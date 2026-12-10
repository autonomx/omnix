"""How much the storyteller writes (docs/rpg/design/storytelling.md, 2): Brief, Vivid or Immersive.

The play screen keeps the player's choice and names it on each turn (``X-Omnix-Rpg-Narration-Style``); the turn runs
in its scope, and the narration written after the commit inherits it (a copied context). It is presentation only: it
sets the narrator's word budget and the length a person's answer is asked for, never what the rules decide, and it is
not stored in the campaign.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal, cast

from app.apps.rpg.narration.narrative_engine.authority import PresentationProfile

NarrationStyle = Literal["brief", "vivid", "immersive"]
STYLES: tuple[NarrationStyle, ...] = ("brief", "vivid", "immersive")
DEFAULT_STYLE: NarrationStyle = "vivid"  # the narrator's own defaults, as before the setting

_STYLE: ContextVar[NarrationStyle] = ContextVar("RPG_NARRATION_STYLE", default=DEFAULT_STYLE)

# A person's answer at each style: what the prompt asks for, and the tokens it may take.
DIALOGUE_LENGTHS: dict[NarrationStyle, tuple[str, int]] = {
    "brief": ("one or two short sentences of speech (under 35 words) with a short gesture before or between them "
              "(under 15 words)", 200),
    "vivid": ("one to three sentences of speech (under 70 words), with what they do before, between or after them "
              "(under 40 words)", 300),
    "immersive": ("two to five sentences of speech (under 130 words), with what they do and how the room answers "
                  "around them before, between and after them (under 90 words)", 500),
}


def narration_style(value: object) -> NarrationStyle:
    """The style a client named, or the default for anything else."""
    named = str(value or "").strip().casefold()
    return cast(NarrationStyle, named) if named in STYLES else DEFAULT_STYLE


@contextmanager
def narration_style_scope(value: object) -> Iterator[NarrationStyle]:
    style = narration_style(value)
    token = _STYLE.set(style)
    try:
        yield style
    finally:
        _STYLE.reset(token)


def current_narration_style() -> NarrationStyle:
    return _STYLE.get()


def styled_profile(default: PresentationProfile) -> PresentationProfile:
    """The narrator's profile for this turn's style: Brief the fast one, Immersive the cinematic one, Vivid the
    mode's own default (an important turn still deepens, ``profiles.adaptive_profile``)."""
    style = _STYLE.get()
    if style == "brief":
        return PresentationProfile.FAST
    if style == "immersive":
        return PresentationProfile.CINEMATIC
    return default


__all__ = ["DEFAULT_STYLE", "DIALOGUE_LENGTHS", "STYLES", "NarrationStyle", "current_narration_style",
           "narration_style", "narration_style_scope", "styled_profile"]
