"""What a card, a speaker's line and the narrator are told of belief (belief-and-culture.md, sections 4 and 14).

A person's creed by name and their devotion in words, never the numbers; the creed's tenets reach a model only as the
creed's description, never as leanings; a creed's ``secret`` is never told to any model or shown.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship as K
from app.apps.rpg.foundation.state.kinship import today
from app.apps.rpg.foundation.state.reads import place_name as _place

from . import creeds as C
from . import cultures as U
from . import days as D
from . import world as W
from app.apps.rpg.rules.belief.standing import standing
from app.apps.rpg.rules.secrets import meaning_words

DEVOTION_WORDS = {"lax": "keeps it loosely", "observant": "observant", "devout": "devout", "zealous": "zealous"}
# the hero's standing with the person's creed where they are (section 7.4), as the card and the model are told it
STANDING_WORDS = {"revered": "their faith reveres the hero", "welcome": "their faith welcomes the hero",
                  "doubted": "their faith doubts the hero", "shunned": "their faith shuns the hero",
                  "anathema": "their faith has declared the hero anathema"}
HOSPITALITY_WORDS = {"guest_right": "keeps guest-right: a guest under its roofs is sacred",
                     "wary": "is wary of guests", "ordinary": ""}


def _standing(simulation: Mapping[str, Any], npc_id: str, creed_id: str) -> str:
    from app.apps.rpg.rules.word.reputation import person_settlement

    return standing(simulation, creed_id, person_settlement(simulation, npc_id), today(simulation))


def _leaders(simulation: Mapping[str, Any], creed_id: str) -> list[str]:
    """Who leads the creed's rites, by name (by id, at most two)."""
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


_OF_FAITH = re.compile(r"\b(?:faiths?|creeds?|religio\w+|worship\w*|pray(?:s|ed|ers?|ing)?|gods?|goddess\w*|holy|church(?:es)?|"
                       r"(?:believes?|belief) in|beliefs?)\b", re.IGNORECASE)
_MOST_HERE, _FEW_HERE = 500, 100  # thousandths of a place's people


def _held_here(share: int) -> str:
    return ("most people here hold to it" if share >= _MOST_HERE
            else "a few people here hold to it" if share < _FEW_HERE else "many people here hold to it")


def faiths_known(simulation: Mapping[str, Any], text: str, speaker_id: str, place: str) -> tuple[dict[str, str], ...]:
    """What anybody of ``place`` can say of the world's faiths when ``text`` asks of one by its name, or of what people
    here believe (the Hollowmere playthrough: the baker of a market town said she knew nothing of the church whose bells
    she hears every day). The description is the world's open word on it; a creed's secret is never in it. The
    speaker's own faith is in who they are (``person_belief``)."""
    if not W.any_belief(simulation):
        return ()
    said = meaning_words(text)
    shares = dict(W.shares(simulation, place))
    own = C.belief_of(simulation, speaker_id)[0]
    named, known = [], W.creeds(simulation)
    for creed_id, row in sorted(known.items()):
        name = meaning_words(_s(row.get("name")))
        called = meaning_words(_s(row.get("followers_called")).split(",")[0])
        if (called and called <= said) or len(name & said) >= min(2, len(name) or 2):
            named.append(creed_id)
    if not named and _OF_FAITH.search(text):
        named = sorted(shares, key=lambda creed_id: (-shares[creed_id], creed_id))
    return tuple({"faith": _s(known[creed_id].get("name")), "is": _s(known[creed_id].get("description")),
                  **({"how_many_here": _held_here(shares[creed_id])} if creed_id in shares else {}),
                  **({"their_own": "the speaker holds to it"} if creed_id == own else {})}
                 for creed_id in named[:3])


def place_customs(simulation: Mapping[str, Any], place: str) -> dict[str, str]:
    """The local culture's name and hospitality in words where ``place`` is ({} where none)."""
    culture = W.culture(simulation, U.local_culture(simulation, place))
    if not culture:
        return {}
    told = {"local_culture": _s(culture.get("name")),
            "hospitality": HOSPITALITY_WORDS.get(_s(culture.get("hospitality")), "")}
    return {key: value for key, value in told.items() if value}


__all__ = ["DEVOTION_WORDS", "HOSPITALITY_WORDS", "STANDING_WORDS", "faiths_known", "person_belief", "place_customs"]
