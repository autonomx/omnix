"""Changes in the world's buildings: their condition, and what the hero knows of it (building-and-places.md, 14)."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from .change_base import _Change

Condition = Literal["sound", "damaged", "shut", "ruined"]
Cause = Literal["fire", "war", "arson", "author", "pulled_down", "repair"]


class PlaceConditionChanged(_Change):
    """A building was damaged, shut, ruined or made whole (building-and-places.md, 3). ``by`` who did it, when somebody
    did; ``line`` an author's own sentence; ``outcome`` which of the author's outcomes it was (``authored.outcome_key``)."""

    type: Literal["place_condition_changed"] = "place_condition_changed"
    place_id: str = Field(min_length=1)
    condition: Condition
    cause: Cause
    by: str = ""
    day: int = Field(ge=0)
    line: str = Field(default="", max_length=300)
    outcome: str = ""


class PlaceConditionKnown(_Change):
    """What the hero now knows of these buildings and since which minute it is true, the rows that go because they saw
    the place whole, and the minute they last left a settlement or a lone building (section 3.5)."""

    type: Literal["place_condition_known"] = "place_condition_known"
    places: dict[str, dict[str, str | int]] = Field(default_factory=dict)
    seen_sound: tuple[str, ...] = ()
    left: dict[str, int] = Field(default_factory=dict)
