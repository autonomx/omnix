"""What the narrator is told of the world's buildings, for the place the hero is in (building-and-places.md, 13). Pure.

The condition with since when and why; never who set a fire, which only the crime record tells."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.places import condition as C

_WHY = {"fire": "a fire", "arson": "a fire", "war": "the fighting", "author": "", "repair": "",
        "pulled_down": "it was pulled down"}


def _since(days: int) -> str:
    return "today" if days <= 0 else "since yesterday" if days == 1 else f"for {days} days"


def telling(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """``condition`` (what it is, the line, since when, why) of the place the hero is in; {} when it is sound."""
    from app.apps.rpg.rules.routines import hero_location

    held = C.told(simulation, hero_location(simulation))
    if not held:
        return {}
    why = _WHY.get(held["cause"], "")
    return {"condition": {"is": held["condition"], "looks": held["line"], "since": _since(held["days"]),
                          **({"why": why} if why else {})}}


def place_read(simulation: Mapping[str, Any], place_id: str, row: Any, keys: tuple[str, ...] = ("name", "description")
               ) -> dict[str, Any]:
    """A place as the game master reads it: its row's own words, its description with how it stands now."""
    row = _d(row)
    read = {key: row.get(key) for key in keys}
    if row.get("description") is not None or C.row_of(simulation, place_id):
        read["description"] = C.described(simulation, place_id, _s(row.get("description")))
    return read


def known_to(simulation: Mapping[str, Any], npc_id: str, place_id: str, description: str) -> str:
    """A place's description as a person of the world can tell it to the hero: how it stands where they live and work,
    else as the hero has it already."""
    from app.apps.rpg.rules.places.known import described
    from app.apps.rpg.rules.word.reputation import person_settlement

    near = C.settlement_of(simulation, place_id)
    if near and near == person_settlement(simulation, npc_id):
        return C.described(simulation, place_id, description)
    return described(simulation, place_id, description)


__all__ = ["known_to", "place_read", "telling"]
