"""What a card, a speaker's line and the narrator are told of belief (belief-and-culture.md, sections 4 and 14).

A person's creed by name and their devotion in words, never the numbers; the creed's tenets reach a model only as the
creed's description, never as leanings; a creed's ``secret`` is never told to any model or shown.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

from . import creeds as C
from . import cultures as U
from . import days as D
from . import world as W

DEVOTION_WORDS = {"lax": "keeps it loosely", "observant": "observant", "devout": "devout", "zealous": "zealous"}
# the hero's standing with the person's creed where they are (section 7.4), as the card and the model are told it
STANDING_WORDS = {"revered": "their faith reveres the hero", "welcome": "their faith welcomes the hero",
                  "doubted": "their faith doubts the hero", "shunned": "their faith shuns the hero",
                  "anathema": "their faith has declared the hero anathema"}
HOSPITALITY_WORDS = {"guest_right": "keeps guest-right: a guest under its roofs is sacred",
                     "wary": "is wary of guests", "ordinary": ""}


def _standing(simulation: Mapping[str, Any], npc_id: str, creed_id: str) -> str:
    from app.apps.rpg.foundation.state.kinship import today
    from app.apps.rpg.rules.word.reputation import person_settlement

    from .standing import standing

    return standing(simulation, creed_id, person_settlement(simulation, npc_id), today(simulation))


def _place(simulation: Mapping[str, Any], location: str) -> str:
    return _s(_d(_d(_sections.world_model_of(simulation).get("locations")).get(location)).get("name")) or location


def _leaders(simulation: Mapping[str, Any], creed_id: str) -> list[str]:
    """Who leads the creed's rites, by name (by id, at most two)."""
    from app.apps.rpg.foundation.state import kinship as K

    led = [person for person in sorted(K.people(simulation))
           if C.is_officiant(simulation, person, creed_id) and K.alive(simulation, person)]
    return [name for name in (_s(K.people(simulation)[person].get("name")) for person in led[:2]) if name]


def _rites(simulation: Mapping[str, Any], creed_id: str) -> dict[str, str]:
    """What any of its faithful could tell of the creed's rites: where and when the next service is and who leads it,
    and who initiates; nothing of a rite nobody is there to lead."""
    row = W.creed(simulation, creed_id)
    rites, leaders = _l(row.get("rites")), " or ".join(_leaders(simulation, creed_id))
    if not leaders:
        return {}
    told = {}
    places = W.observance_places(simulation, creed_id)
    if "service" in rites and places:
        now = int(_d(_sections.environment_of(simulation)).get("absolute_minutes") or 0)
        today, minute = divmod(now, D.MINUTES_PER_DAY)
        start, end = W.service_hours(simulation, creed_id)
        day, name = D.next_service(simulation, creed_id, today if minute < end * 60 else today + 1)
        if day >= 0:
            ahead = day - today
            when = "today" if not ahead else "tomorrow" if ahead == 1 else f"in {ahead} days"
            where = next((place["location"] for place in places if place.get("primary") is True), places[0]["location"])
            told["creed_service"] = (f"the next is {when}{f' ({name})' if name else ''}, from {start}:00 to {end}:00, at "
                                     f"{_place(simulation, where)}; {leaders} leads it")
    if "initiation" in rites:
        told["creed_initiation"] = f"whoever would take it up asks {leaders}"
    return told


def person_belief(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """``{"creed", "creed_about", "devotion", "culture", "standing", "creed_service", "creed_initiation"}`` in the world's words for a person who holds a creed or
    belongs to a culture; {} otherwise (and always in a world with neither)."""
    if not W.any_belief(simulation):
        return {}
    creed_id, devotion = C.belief_of(simulation, npc_id)
    row = W.creed(simulation, creed_id)
    culture = W.culture(simulation, U.culture_of(simulation, npc_id))
    told = {"creed": _s(row.get("name")), "creed_about": _s(row.get("description")),
            "devotion": DEVOTION_WORDS.get(devotion, "") if creed_id else "",
            "culture": _s(culture.get("name")),
            "standing": STANDING_WORDS.get(_standing(simulation, npc_id, creed_id), "") if creed_id else "",
            **(_rites(simulation, creed_id) if creed_id else {})}
    return {key: value for key, value in told.items() if value}


def place_customs(simulation: Mapping[str, Any], place: str) -> dict[str, str]:
    """The local culture's name and hospitality in words where ``place`` is ({} where none)."""
    culture = W.culture(simulation, U.local_culture(simulation, place))
    if not culture:
        return {}
    told = {"local_culture": _s(culture.get("name")),
            "hospitality": HOSPITALITY_WORDS.get(_s(culture.get("hospitality")), "")}
    return {key: value for key, value in told.items() if value}


__all__ = ["DEVOTION_WORDS", "HOSPITALITY_WORDS", "STANDING_WORDS", "person_belief", "place_customs"]
