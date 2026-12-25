"""What follows at once when a building's condition changes (docs/rpg/design/building-and-places.md, sections 4.1 and
6.3): the work open on it is given up or needs more, and of one that can't be used any more the hero and their
companions get out into the open, and the days of everyone else who was in it are turned. Pure: asked on the campaign
the change is in already.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.state.changes import (
    LocationChanged,
    PlaceConditionChanged,
    PresenceChanged,
    StateChange,
)
from app.apps.rpg.foundation.state.places_book import OUT_OF_USE, RUINED
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import building_of, condition_of, out_of_use, place_name


def aftermath(simulation: Mapping[str, Any], applied: Iterable[Any], minute: int,
              *, hero_at: str | None = None) -> tuple[list[StateChange], list[str]]:
    """``hero_at``: where the hero is, ``""`` on the road; ``None`` for where the campaign has them."""
    changed = [change for change in applied if isinstance(change, PlaceConditionChanged)]
    if not changed:
        return [], []
    from app.apps.rpg.rules.places.works import answered

    changes, lines = answered(simulation, changed, minute // C.DAY)
    hit = {change.place_id for change in changed
           if change.condition in OUT_OF_USE and out_of_use(simulation, change.place_id)}
    if not hit:
        return changes, lines
    at = routines.hero_location(simulation) if hero_at is None else hero_at
    burnt = at if at in hit else building_of(simulation, at) if at else ""
    ground = C.open_ground(simulation, settlement_at(simulation, at)) if burnt in hit else ""
    if ground and ground != at and at == routines.hero_location(simulation):
        from app.apps.rpg.rules.crime.trespass import leaving

        name = place_name(simulation, ground)
        fell = "falls in" if condition_of(simulation, burnt) == RUINED else "is closed up"
        lines.append(f"{place_name(simulation, burnt)} {fell}, and you get out into {name}.")
        changes += leaving(simulation, ground)
        changes.append(LocationChanged(location_id=ground, location_name=name))
        changes.append(PresenceChanged(location_id=ground, present_npc_ids=tuple(
            routines.present_at(simulation, ground, minute, since=minute - C.DAY))))
        at = ground
    return [*changes, *C.turned_out(simulation, hit, minute, hero_at=at or "")], lines


__all__ = ["aftermath"]
