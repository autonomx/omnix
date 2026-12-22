"""Changes in the health of the world's people and towns: illnesses, care and outbreaks."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


class PersonFellSick(_Change):
    """One of the world's people caught an illness, its whole course rolled (disease-and-medicine.md, sections 3, 7)."""

    type: Literal["person_fell_sick"] = "person_fell_sick"
    npc_id: str = Field(min_length=1)
    course: dict[str, Any]


class PersonCourseChanged(_Change):
    """One condition row of one of the world's people, as care or time left it, or ``gone``; a mark may be new."""

    type: Literal["person_course_changed"] = "person_course_changed"
    npc_id: str = Field(min_length=1)
    row: dict[str, Any]
    gone: bool = False


class PersonRecovered(_Change):
    """One of the world's people is well again, and immune to that illness until ``immune_until``."""

    type: Literal["person_recovered"] = "person_recovered"
    npc_id: str = Field(min_length=1)
    illness: str = Field(min_length=1)
    caught: int
    immune_until: int = Field(ge=0)


class HealthNoted(_Change):
    """What a healer gave the hero on a day (their time, a bandage, a splint, a remedy by its name), or that they were
    ``busy`` with the sick or ``out`` of what was asked for, and who was there for it (sections 6 and 9)."""

    type: Literal["health_noted"] = "health_noted"
    healer_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    times: int = Field(default=0, ge=0)
    supply: str = ""
    note: Literal["", "busy", "out"] = ""
    minute: int = Field(default=0, ge=0)
    present: tuple[str, ...] = Field(default=(), max_length=8)


class TreatmentGiven(_Change):
    """Someone was treated: who, by whom (``player``, or a healer asked), what for, and whether it was the first care of
    that illness, given by the hero to one outside the party (``healed``, a deed told of: section 5). Writes nothing."""

    type: Literal["treatment_given"] = "treatment_given"
    patient: str = Field(min_length=1)
    by: str = Field(min_length=1)
    treatment: Literal["dress", "set", "nurse", "dose", "examine"]
    illness: str = ""
    caught: int = 0
    healed: bool = False
    minute: int = Field(default=0, ge=0)


class OutbreakBegan(_Change):
    """An illness broke out in a settlement: its record whole, its days rolled (section 7)."""

    type: Literal["outbreak_began"] = "outbreak_began"
    outbreak: dict[str, Any]


class OutbreakSpread(_Change):
    """An outbreak was carried to another settlement, which has or will have its own."""

    type: Literal["outbreak_spread"] = "outbreak_spread"
    outbreak_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)


class OutbreakExposed(_Change):
    """The hero's or a companion's exposure to an outbreak was rolled for a day."""

    type: Literal["outbreak_exposed"] = "outbreak_exposed"
    outbreak_id: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class OutbreakPeopled(_Change):
    """A settlement got its people in the middle of an outbreak: how many it has now, and how many of them count as
    have been taken as its cases, ``ill`` of them still so."""

    type: Literal["outbreak_peopled"] = "outbreak_peopled"
    outbreak_id: str = Field(min_length=1)
    basis: int = Field(ge=0)
    cases: int = Field(ge=0)
    ill: int = Field(default=0, ge=0)


class OutbreakEnded(_Change):
    """An outbreak is over."""

    type: Literal["outbreak_ended"] = "outbreak_ended"
    outbreak_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class HealthDayKept(_Change):
    """The health of the world's day at its close (section 7): each open outbreak's cases and how many are ill, the
    people whose rows moved (an empty list: none left), and the ended outbreaks forgotten."""

    type: Literal["health_day_kept"] = "health_day_kept"
    day: int = Field(ge=0)
    outbreaks: dict[str, dict[str, int]] = Field(default_factory=dict)
    people: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    forgotten: tuple[str, ...] = ()
