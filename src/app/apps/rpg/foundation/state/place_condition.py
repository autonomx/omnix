"""How a place is (building-and-changing-places.md, section 3): sound, damaged, shut, in ruins or taken down, read
from the ``place_works`` section. ``rules/places/condition.py`` has what follows from it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, places_book as B
from app.apps.rpg.foundation.state.reads import world_of


def _locations(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(world_of(simulation).get("locations"))


def _part(simulation: Mapping[str, Any]) -> Any:
    return _sections.place_works_of(simulation)


def conditions(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The rows of every place that isn't sound, by id."""
    return {_s(place): _d(row) for place, row in sorted(B.rows(_part(simulation), B.CONDITIONS).items())}


def any_hurt(simulation: Mapping[str, Any]) -> bool:
    """Whether any place at all isn't sound: with none, nothing here is asked further."""
    return bool(B.rows(_part(simulation), B.CONDITIONS))


def building_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """The building a room or venue is in, "" for a place in none."""
    return _s(_d(_locations(simulation).get(place_id)).get("site_id"))


def condition_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """How a place is: ``sound``, ``damaged``, ``shut``, ``ruined``, or ``cleared`` for one taken down."""
    part = _part(simulation)
    if not part or not place_id:
        return B.SOUND
    own = B.condition_in(part, place_id)
    if own == B.GONE or not B.rows(part, B.CONDITIONS):
        return own
    parent = building_of(simulation, place_id)
    return B.worse(own, B.condition_in(part, parent)) if parent else own


def row_of(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """The row that says how a place is: its own, or its building's when that is the worse; {} for a sound one."""
    rows = B.rows(_part(simulation), B.CONDITIONS)
    if not rows:
        return {}
    own, parent = _d(rows.get(place_id)), _d(rows.get(building_of(simulation, place_id)))
    if not own or not parent:
        return own or parent
    condition = _s(own.get("condition"))
    return own if B.worse(condition, _s(parent.get("condition"))) == condition else parent


def out_of_use(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is shut or ruined."""
    return bool(place_id) and condition_of(simulation, place_id) in B.OUT_OF_USE


def ruined(simulation: Mapping[str, Any], place_id: str) -> bool:
    return bool(place_id) and condition_of(simulation, place_id) == B.RUINED


def place_name(simulation: Mapping[str, Any], place_id: str) -> str:
    """A place's name, a cleared one's too: what an old journal line or a memory still calls it."""
    name = _s(_d(_locations(simulation).get(place_id)).get("name"))
    return name or _s(_d(B.rows(_part(simulation), B.CLEARED).get(place_id)).get("name"))


__all__ = ["any_hurt", "building_of", "condition_of", "conditions", "out_of_use", "place_name", "row_of",
           "ruined"]
