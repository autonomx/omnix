"""What a turn's first telling was asked for, carried out of the bridge (takes-inspector-pacing-settings.md, part 1).

The narration written after a turn's commit notes its request as it was sent, the profile the turn has at no style of
the player's, and the evidence it was given. ``session/narration_takes.py`` keeps them while the turn is the latest:
another take of the turn is written from them alone, never from the campaign as it stands later.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from app.apps.rpg.narration.narrative_engine import EvidenceRecord, PresentationProfile, TurnPresentationRequest


@dataclass(frozen=True)
class FirstTelling:
    request: TurnPresentationRequest
    default_profile: PresentationProfile
    evidence: tuple[EvidenceRecord, ...]


_NOTED: ContextVar[list[FirstTelling] | None] = ContextVar("RPG_FIRST_TELLING", default=None)


@contextmanager
def noting_first_telling() -> Iterator[list[FirstTelling]]:
    """The tellings generated in the block: one, or none for a turn whose words were already written."""
    noted: list[FirstTelling] = []
    token = _NOTED.set(noted)
    try:
        yield noted
    finally:
        _NOTED.reset(token)


def note_first_telling(telling: FirstTelling) -> None:
    noted = _NOTED.get()
    if noted is not None:
        noted.append(telling)


__all__ = ["FirstTelling", "note_first_telling", "noting_first_telling"]
