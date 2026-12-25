"""Changes in the world's buildings: their condition, what the hero knows of it, and the works on them
(building-and-places.md, 14)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change

Condition = Literal["sound", "damaged", "shut", "ruined"]
Cause = Literal["fire", "flood", "war", "arson", "author", "pulled_down", "repair"]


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


class BuildingOpened(_Change):
    """A building work begins, with nothing in its account yet (section 6.3): ``row`` as ``economy/works.new_row``
    makes it, ``work_id`` the next number of its settlement."""

    type: Literal["building_opened"] = "building_opened"
    work_id: str = Field(min_length=1)
    row: dict[str, Any]


class BuildingGiven(_Change):
    """Somebody puts coin, goods or hours into a work. ``coin`` leaves the account of ``by``; the hero's leaves the
    purse by a ``PurseChanged`` of its own. ``goods`` their worth by group, ``stock`` the units; ``worth`` what the
    goods and the unpaid hours are remembered as; ``rest`` the part of a copper the work owes for paid hours."""

    type: Literal["building_given"] = "building_given"
    work_id: str = Field(min_length=1)
    by: str = Field(min_length=1)
    coin: int = Field(default=0, ge=0)
    goods: dict[str, int] = Field(default_factory=dict)
    stock: dict[str, int] = Field(default_factory=dict)
    hours: int = Field(default=0, ge=0)
    worth: int = Field(default=0, ge=0)
    rest: int | None = Field(default=None, ge=0)


class BuildingRevised(_Change):
    """A work's row as it stands from now on, its account as it was: its place got worse, or somebody else has it."""

    type: Literal["building_revised"] = "building_revised"
    work_id: str = Field(min_length=1)
    row: dict[str, Any]


class BuildingClosed(_Change):
    """A work given up outside the economy's day (section 6.3): ``sold`` what was over, ``{good, holder, units,
    coin}``; ``back`` what its payer has again, the hero by a ``PurseChanged`` after it; the rest is the households'.
    ``row`` is what stays of it."""

    type: Literal["building_closed"] = "building_closed"
    work_id: str = Field(min_length=1)
    row: dict[str, Any]
    sold: tuple[dict[str, Any], ...] = ()
    back: int = Field(default=0, ge=0)


class PlaceRaised(_Change):
    """A building put up in play stands (section 8.3): ``row`` as ``places/raising.row_of`` makes it, with its ground, its
    owner and ``built``; ``beside`` the place its road leads to; ``lot`` its number on the town's map, if it has one."""

    type: Literal["place_raised"] = "place_raised"
    place_id: str = Field(min_length=1)
    row: dict[str, Any]
    beside: str = Field(min_length=1)
    lot: int | None = Field(default=None, ge=0)
    work_id: str = ""


class PlaceCleared(_Change):
    """A raised building was taken down, and its lot is free again (section 6.1)."""

    type: Literal["place_cleared"] = "place_cleared"
    place_id: str = Field(min_length=1)
    day: int = Field(ge=0)
