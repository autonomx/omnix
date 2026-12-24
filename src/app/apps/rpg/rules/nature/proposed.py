"""The game master's flood or wildfire (docs/rpg/design/living-nature.md, 4.5). Pure.

It may propose one for a region about the hero whose weather would let one begin tomorrow; the campaign's setting, the
quiet time between two and how many there may be at once hold for it as for the season's own. It says where and nothing
more: the course is worked out as any other's (``rules/nature/course.py``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state.changes import NatureEventBegan, StateChange
from app.apps.rpg.rules.nature import land
from app.apps.rpg.rules.nature.course import DAY, SETTING, burnt_on, can_begin, events_of, has_room, worked_out

GAME_MASTER = "game_master"


def _may(simulation: Mapping[str, Any], kind: str, region: str, day: int) -> bool:
    return (has_room(events_of(simulation), region, day * DAY) and bool(land.ground(simulation, kind, region))
            and can_begin(simulation, kind, region, day * DAY) > 0)


def regions_for(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """The regions about the hero where a flood or a wildfire could begin tomorrow, by kind; {} for none."""
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.weather import hero_place, now, region_of

    if amount(simulation, SETTING) <= 0:
        return {}
    day = now(simulation) // DAY + 1
    about = [region for region in land.regions_about(simulation, region_of(simulation, hero_place(simulation))) if region]
    found = {kind: [region for region in about if _may(simulation, kind, region, day)] for kind in land.KINDS}
    return {kind: regions for kind, regions in found.items() if regions}


def proposed(simulation: Mapping[str, Any], *, kind: str, region: str) -> tuple[list[StateChange], str]:
    """The event that begins tomorrow, or why it can't."""
    from app.apps.rpg.rules.weather import now

    if region not in regions_for(simulation).get(kind, ()):
        return [], f"no {kind} can begin there tomorrow"
    event = worked_out(simulation, kind, region, now(simulation) // DAY + 1, source=GAME_MASTER,
                       burnt=burnt_on(simulation, events_of(simulation)))
    return ([NatureEventBegan(event=event)], "") if event is not None else ([], f"no ground for a {kind} there")


def proposed_since(simulation: Mapping[str, Any], day: int) -> bool:
    """Whether one of the game master's began on ``day`` or later."""
    return any(event.get("source") == GAME_MASTER and int(event.get("day") or 0) >= day for event in events_of(simulation))


__all__ = ["GAME_MASTER", "proposed", "proposed_since", "regions_for"]
