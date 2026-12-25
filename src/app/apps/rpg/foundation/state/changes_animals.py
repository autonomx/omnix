"""The hero's animal: a beast being won with food, and the one they keep (living-nature.md, sections 5 and 6)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change

# How a try at winning a beast went, or how the attempt ended: a day won (``success``, or ``cost`` at another day's
# food), a day lost, and three ends: it turned on the hero, they struck it or its kind, or its week ran out.
Went = Literal["success", "cost", "failure", "turned", "struck", "gone"]


class BeastHandled(_Change):
    """A try at winning a beast with food, its day and how it went; or the end of the attempt (5.2)."""

    type: Literal["beast_handled"] = "beast_handled"
    creature: str = Field(min_length=1)
    name: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    went: Went
    level: int = Field(default=1, ge=1)
    rank: str = ""
    affixes: tuple[str, ...] = ()


class AnimalJoined(_Change):
    """An animal is the hero's from now on, won or bought: its row, whole (5.3). One at a time."""

    type: Literal["animal_joined"] = "animal_joined"
    animal: dict[str, Any]


class AnimalChanged(_Change):
    """What is given of the hero's animal is so from now on (5.3); what isn't given stays."""

    type: Literal["animal_changed"] = "animal_changed"
    animal_id: str = Field(min_length=1)
    name: str | None = Field(default=None, min_length=1, max_length=40)
    trust: int | None = Field(default=None, ge=0, le=100)
    hp: int | None = Field(default=None, ge=0)
    place: Literal["with", "waiting", "staying"] | None = None
    place_id: str | None = Field(default=None, min_length=1)
    state: Literal["well", "away"] | None = None
    away_until: int | None = Field(default=None, ge=0)
    guards: bool | None = None
    fed_day: int | None = Field(default=None, ge=0)
    fed_over: int | None = Field(default=None, ge=0)
    cared_day: int | None = Field(default=None, ge=0)
    apart: int | None = Field(default=None, ge=0)


class AnimalLeft(_Change):
    """The hero's animal is gone: it had no trust left in them, or they let it go (5.3)."""

    type: Literal["animal_left"] = "animal_left"
    animal_id: str = Field(min_length=1)
    reason: Literal["trust", "let_go"]
