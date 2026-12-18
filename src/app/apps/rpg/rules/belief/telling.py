"""What a card, a speaker's line and the narrator are told of belief (belief-and-culture.md, sections 4 and 14).

A person's creed by name and their devotion in words, never the numbers; the creed's tenets reach a model only as the
creed's description, never as leanings; a creed's ``secret`` is never told to any model or shown.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s

from . import creeds as C
from . import cultures as U
from . import world as W

DEVOTION_WORDS = {"lax": "keeps it loosely", "observant": "observant", "devout": "devout", "zealous": "zealous"}
HOSPITALITY_WORDS = {"guest_right": "keeps guest-right: a guest under its roofs is sacred",
                     "wary": "is wary of guests", "ordinary": ""}


def person_belief(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """``{"creed", "creed_about", "devotion", "culture"}`` in the world's words for a person who holds a creed or
    belongs to a culture; {} otherwise (and always in a world with neither)."""
    if not W.any_belief(simulation):
        return {}
    creed_id, devotion = C.belief_of(simulation, npc_id)
    row = W.creed(simulation, creed_id)
    culture = W.culture(simulation, U.culture_of(simulation, npc_id))
    told = {"creed": _s(row.get("name")), "creed_about": _s(row.get("description")),
            "devotion": DEVOTION_WORDS.get(devotion, "") if creed_id else "",
            "culture": _s(culture.get("name"))}
    return {key: value for key, value in told.items() if value}


def place_customs(simulation: Mapping[str, Any], place: str) -> dict[str, str]:
    """The local culture's name and hospitality in words where ``place`` is ({} where none)."""
    culture = W.culture(simulation, U.local_culture(simulation, place))
    if not culture:
        return {}
    told = {"local_culture": _s(culture.get("name")),
            "hospitality": HOSPITALITY_WORDS.get(_s(culture.get("hospitality")), "")}
    return {key: value for key, value in told.items() if value}


__all__ = ["DEVOTION_WORDS", "HOSPITALITY_WORDS", "person_belief", "place_customs"]
