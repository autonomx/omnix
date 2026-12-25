"""What the people of the world have on their mind of its buildings (building-and-places.md, section 13): whoever
lives, works or worships at one that isn't whole speaks of it. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.foundation.state.place_condition import building_of, conditions, place_name

_BECAME = {"damaged": "damaged", "shut": "left unusable", "ruined": "destroyed"}
_BY = {"fire": " in a fire", "arson": " in a fire", "flood": " in the flood", "war": " in the fighting"}


def _theirs(simulation: Mapping[str, Any], npc_id: str, place_id: str) -> str:
    """What the place is to them: ``home``, ``work``, ``worship`` or ""."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.belief import world as BW
    from app.apps.rpg.rules.belief.creeds import creed_of
    from app.apps.rpg.rules import whose_place

    world = C.world_of(simulation)
    if npc_id in whose_place.sleepers(world, place_id):
        return "home"
    steps = [_d(step) for step in _l(routines.written_days(world).get(npc_id))]
    if npc_id in whose_place.workers(world, place_id) or any(_s(step.get("location_id")) == place_id for step in steps):
        return "work"
    creed = BW.creed_at(simulation, place_id)
    return "worship" if creed and creed == creed_of(simulation, npc_id) else ""


def on_mind(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, str]:
    """The one place on a person's mind and what they would say of it, with how its mending stands; ``("", "")`` for
    none. The worst first."""
    from app.apps.rpg.foundation.state.places_book import STEPS
    from app.apps.rpg.rules.places.works_told import stands

    hurt = conditions(simulation)
    for place_id in sorted(hurt, key=lambda place: (-STEPS.index(_s(hurt[place].get("condition"))), place)):
        what = _theirs(simulation, npc_id, place_id)
        if not what:
            continue
        held = C.told(simulation, place_id)
        name = place_name(simulation, place_id) or "the place"
        whose = {"home": f"their home, {name},", "work": f"{name}, where they work,",
                 "worship": f"{name}, where they worship,"}[what]
        days = held["days"]
        when = "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"
        return place_id, (f"{whose} was {_BECAME[held['condition']]}{_BY.get(held['cause'], '')} {when}, "
                          f"{stands(simulation, building_of(simulation, place_id) or place_id)}")
    return "", ""


__all__ = ["on_mind"]
