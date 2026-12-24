"""Readers of the ``intrigue`` part (stealth-and-intrigue.md, section 16). Absent, each answers as before: no look is
worn and nobody is deceived. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B


def part_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.intrigue_of(simulation))


def worn(simulation: Mapping[str, Any]) -> str:
    """The id of the look worn now, or ""."""
    return _s(_d(part_of(simulation).get("worn")).get("id"))


def guise(simulation: Mapping[str, Any], look: str) -> dict[str, Any]:
    """A kept look's row, or {}."""
    return _d(_d(part_of(simulation).get("guises")).get(look))


def look_now(simulation: Mapping[str, Any]) -> str:
    """The look somebody new sees: the one worn, or ``face``."""
    return worn(simulation) or B.FACE


def words(simulation: Mapping[str, Any], look: str) -> str:
    """A look in words ("a hooded stranger", "a porter's coat"); "" for a bare face."""
    return _s(guise(simulation, look).get("look"))


def taken(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """Whom ``npc_id`` takes the hero for in some look, or {}."""
    return _d(_d(part_of(simulation).get("taken")).get(npc_id))


def looked(simulation: Mapping[str, Any], npc_id: str, look: str) -> dict[str, Any]:
    """What ``npc_id`` made of a look: ``{"day", "seen", "names", "told"}``, or {}."""
    return _d(_d(_d(part_of(simulation).get("looks")).get(look)).get(npc_id))


def held(simulation: Mapping[str, Any], npc_id: str) -> int:
    """How trust in the hero has moved, unshown, with somebody who has seen through a look (section 7)."""
    return int(_d(part_of(simulation).get("held")).get(npc_id) or 0)


def names_of(simulation: Mapping[str, Any], look: str, settlement: str = "") -> list[str]:
    """The names a look has gone by, the last used last; a bare face's are the settlement's own."""
    if look == B.FACE:
        return [_s(name) for name in _l(_d(part_of(simulation).get(B.FACE)).get(settlement))]
    return [_s(name) for name in _l(guise(simulation, look).get("names"))]


def here(simulation: Mapping[str, Any], place: str = "") -> str:
    """The settlement the hero is in; where there is none, the region, else the place itself (section 16)."""
    from app.apps.rpg.rules.crime.law import settlement_of, world_of
    from app.apps.rpg.rules.routines import hero_location

    world, place = world_of(simulation), place or hero_location(simulation)
    row = _d(_d(world.get("locations")).get(place))
    return settlement_of(world, place) or _s(row.get("region_id")) or place


def false_names(simulation: Mapping[str, Any]) -> set[str]:
    """Every false name in use anywhere: a look's and a bare face's."""
    part = part_of(simulation)
    kept = {_s(name) for row in _d(part.get("guises")).values() for name in _l(_d(row).get("names"))}
    return kept | {_s(name) for names in _d(part.get(B.FACE)).values() for name in _l(names)}
