"""Two foes of one name, told apart (improvements-after-vesper-9.md, 5): "the first Collector", "the second". Pure.

Every line of a fight, the storyteller and the fight's cards name a fighter the same way. Nothing is stored: a fighter
that is down or gone stays among the participants, so the others keep their place for as long as the fight goes on."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh",
            "twelfth")


def _called(row: Mapping[str, Any]) -> tuple[str, str]:
    return _s(row.get("side")), " ".join(_s(row.get("name")).casefold().split())


def which_one(combat: Mapping[str, Any], actor_id: str) -> str:
    """"first", "second" and so on for a fighter who shares side and name with another in this fight; else ``""``. One
    called into the fight later has the longer or later id, and so the later number."""
    fighters = _d(combat.get("participants"))
    mine = _called(_d(fighters.get(actor_id)))
    if actor_id == "player" or not mine[1]:
        return ""
    alike = sorted((one for one, row in fighters.items() if one != "player" and _called(_d(row)) == mine),
                   key=lambda one: (len(one), one))
    if len(alike) < 2:
        return ""
    at = alike.index(actor_id)
    return ORDINALS[at] if at < len(ORDINALS) else f"{at + 1}th"


def told_apart(combat: Mapping[str, Any], actor_id: str) -> str:
    """A fighter's name, with which one of that name it is: "the second Collector"."""
    name, which = _s(_d(_d(combat.get("participants")).get(actor_id)).get("name")), which_one(combat, actor_id)
    if not which:
        return name
    bare = name[4:] if name.casefold().startswith("the ") else name
    return f"the {which} {bare}"


__all__ = ["ORDINALS", "told_apart", "which_one"]
