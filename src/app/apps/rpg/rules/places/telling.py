"""What the narrator is told of the world's buildings, for the place the hero is in (building-and-places.md, 13). Pure.

The condition with since when and why, the open work and how far it is, and the last thing to have changed in the
settlement; never who set a fire, which only the crime record tells."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, places_book as B
from app.apps.rpg.rules.places import condition as C, works_told
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import building_of, conditions, place_name, row_of

_WHY = {"fire": "a fire", "arson": "a fire", "flood": "the flood", "war": "the fighting", "author": "", "repair": "",
        "pulled_down": "it was pulled down"}


def _since(days: int) -> str:
    return "today" if days <= 0 else "since yesterday" if days == 1 else f"for {days} days"


def telling(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Of the place the hero is in, ``condition`` (what it is, the line, since when, why) when it isn't sound and
    ``work`` when one is open there; and ``nearby``, what they have just seen of the settlement. {} for nothing."""
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    held, work, near = C.told(simulation, here), works_told.told(simulation, here), _nearby(simulation, here)
    why = _WHY.get(held["cause"], "") if held else ""
    return {**({"condition": {"is": held["condition"], "looks": held["line"], "since": _since(held["days"]),
                              **({"why": why} if why else {})}} if held else {}),
            **({"work": work} if work else {}), **({"nearby": near} if near else {})}


def _nearby(simulation: Mapping[str, Any], here: str) -> str:
    """The most recent change to another building of the settlement that the hero saw for the first time this turn."""
    from app.apps.rpg.rules.routines import clock

    known = B.rows(_sections.place_works_of(simulation), B.HERO_KNOWS)
    town = settlement_at(simulation, here) if known else ""
    now = clock(simulation) if town else 0
    hurt = conditions(simulation)
    new = [(hurt[place].get("since") or 0, place) for place, row in known.items()
           if town and place in hurt and place not in (here, building_of(simulation, here))
           and _d(row).get("minute") == now and _d(row).get("condition") == hurt[place].get("condition")
           and settlement_at(simulation, place) == town]
    if not new:
        return ""
    place = max(new)[1]
    name = place_name(simulation, place) or "a building here"
    return f"{name}: {C.line_of(simulation, place)} ({_since(C.told(simulation, place)['days'])})"


def place_read(simulation: Mapping[str, Any], place_id: str, row: Any, keys: tuple[str, ...] = ("name", "description")
               ) -> dict[str, Any]:
    """A place as the game master reads it: its row's own words, its description with how it stands now."""
    row = _d(row)
    read = {key: row.get(key) for key in keys}
    if row.get("description") is not None or row_of(simulation, place_id):
        read["description"] = C.described(simulation, place_id, _s(row.get("description")))
    return read


def known_to(simulation: Mapping[str, Any], npc_id: str, place_id: str, description: str) -> str:
    """A place's description as a person of the world can tell it to the hero: how it stands where they live and work,
    else as the hero has it already."""
    from app.apps.rpg.rules.places.known import described
    from app.apps.rpg.rules.word.reputation import person_settlement

    near = settlement_at(simulation, place_id)
    if near and near == person_settlement(simulation, npc_id):
        return C.described(simulation, place_id, description)
    return described(simulation, place_id, description)


__all__ = ["known_to", "place_read", "telling"]
