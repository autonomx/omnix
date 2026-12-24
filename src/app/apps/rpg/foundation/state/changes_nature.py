"""Changes in the land: the signs the hero was shown, and what floods and wildfires do (living-nature.md, section 6)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


class NatureSignTold(_Change):
    """A region's sign of creatures on the move was shown to the hero on a day: one a day for each region (3.6)."""

    type: Literal["nature_sign_told"] = "nature_sign_told"
    region_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class NatureEventBegan(_Change):
    """A flood or a wildfire begins in a region: its record whole, its course worked out (4.2)."""

    type: Literal["nature_event_began"] = "nature_event_began"
    event: dict[str, Any]


class NatureEventKnown(_Change):
    """What the hero knows of an event now: ``{stage, minute, how, places, roads}``, whole (4.4)."""

    type: Literal["nature_event_known"] = "nature_event_known"
    event_id: str = Field(min_length=1)
    known: dict[str, Any]


class NatureEventChanged(_Change):
    """An event's record changed by what the hero met or did about it, whole; what they know of it stays as it is (4.5)."""

    type: Literal["nature_event_changed"] = "nature_event_changed"
    event_id: str = Field(min_length=1)
    event: dict[str, Any]


class NatureEventForgotten(_Change):
    """An event long over is dropped, and with it its region's quiet time (4.2)."""

    type: Literal["nature_event_forgotten"] = "nature_event_forgotten"
    event_id: str = Field(min_length=1)


class GroundBurnt(_Change):
    """A wildfire's places are burnt ground from the day it ended; marks from before ``forget_before`` go (4.3).
    ``known``: the hero has seen or heard that they are."""

    type: Literal["ground_burnt"] = "ground_burnt"
    day: int = Field(ge=0)
    places: tuple[str, ...] = Field(min_length=1)
    forget_before: int = 0
    known: bool = False
