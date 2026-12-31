"""Which music engine this computer uses, for the turn that lends it the card (``music_turns``).

The choice is the Music Studio's own. Music is built on voice, so voice doesn't read it from there: the
``MUSIC_ENGINE_CHOICE`` port says it, and music contributes it. Without the port there is no engine to load.
"""
from __future__ import annotations

from typing import Protocol

from app.runtime.ports import Port


class MusicEngineChoice(Protocol):
    def selected(self) -> str:
        """The id of the engine that makes this computer's songs."""


MUSIC_ENGINE_CHOICE: Port[MusicEngineChoice] = Port("voice.music_engine_choice", MusicEngineChoice, "at_most_one")

__all__ = ["MUSIC_ENGINE_CHOICE", "MusicEngineChoice"]
