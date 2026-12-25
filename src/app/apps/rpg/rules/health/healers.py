"""Who heals (disease-and-medicine.md, section 6): one reading for every rule that asks it, and what counts as a
healer's place."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

# The words of a healer's work, by their beginnings: a job's name, a place's, a service's.
WORDS = re.compile(r"\b(heal(er|ing)|physician|doctor|surgeon|surgery|apothecar|herbal|midwi(fe|ves)|leech|ripperdoc|"
                   r"infirmar|hospitals?\b|clinic|medical|(medic|nurse)s?\b)", re.IGNORECASE)


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def healer_place(place: Mapping[str, Any]) -> bool:
    """Whether a place is for healing: a service it gives says so, or its own name does."""
    return any(WORDS.search(_s(service).replace("_", " ")) for service in _l(place.get("services"))) \
        or bool(WORDS.search(_s(place.get("name"))))


def is_healer(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether someone heals: what the author says (``heals``), else what their work is called (somebody
    who has learned the trade and works at it is called by it, ``trades.of_job``), else working at a healer's place."""
    from app.apps.rpg.rules.occupation import role_of, work_of

    world = _world(simulation)
    said = _d(_d(world.get("npcs")).get(npc_id)).get("heals")
    if isinstance(said, bool):
        return said
    if WORDS.search(role_of(simulation, npc_id)):
        return True
    work = work_of(simulation, npc_id)
    if work is None or work.guessed or not work.place:
        return False
    return healer_place(_d(_d(world.get("locations")).get(work.place)))


def healers_in(simulation: Mapping[str, Any], settlement: str, now: int | None = None) -> list[str]:
    """Those of a settlement who heal and could be asked now: living, in it, not held, hiding or ill in bed; nobody of the hero's
    party, whose own healer is the hero's to ask anywhere."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.consequences import moved_people
    from app.apps.rpg.rules.crime.others import HELD, HIDING
    from app.apps.rpg.rules.health.sick import ILL_IN_BED
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _world(simulation)
    people = _d(world.get("npcs"))
    party = {*routines.with_hero(simulation), *routines.waiting(simulation)}
    found = [npc for npc, row in people.items()
             if npc not in party and _d(row).get("dead") is not True and is_healer(simulation, npc)]
    if not found:
        return []
    moved = moved_people(simulation)
    at = routines.whereabouts(simulation, routines.clock(simulation) if now is None else now)
    here: list[str] = []
    for npc in sorted(found):
        where = at.get(npc)
        if where is None or where.activity in {HELD, HIDING, ILL_IN_BED} or (npc in moved and not moved[npc][0]):
            continue
        # at a made person's home, which is no place: in the settlement they live in
        place = where.location_id or _s(_d(people.get(npc)).get("location_id"))
        if place and settlement_of(world, place) == settlement:
            here.append(npc)
    return here


def places_in(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """A settlement's places of healing: those for it, and where a healer of it works."""
    from app.apps.rpg.rules.occupation import work_of
    from app.apps.rpg.rules.unfound import was_found
    from app.apps.rpg.rules.word.travel import places_of

    world = _world(simulation)
    places = places_of(world, settlement)
    locations = _d(world.get("locations"))
    found = {place for place in places if healer_place(_d(locations.get(place))) and not was_found(_d(locations.get(place)))}
    for npc in healers_in(simulation, settlement):
        work = work_of(simulation, npc)
        if work is not None and work.place in places:
            found.add(work.place)
    return sorted(found)


def known_places(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The settlements the hero knows to have a healer, and where: a healer they have met or heard of, or a place of
    healing they have been to or heard of."""
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.occupation import work_of
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _world(simulation)
    people, locations = _d(world.get("npcs")), _d(world.get("locations"))
    found: dict[str, str] = {}
    for entry in sorted(known_entries(simulation)):
        place = ""
        if entry in locations and healer_place(_d(locations[entry])):
            place = entry
        elif entry in people and _d(people[entry]).get("dead") is not True and is_healer(simulation, entry):
            work = work_of(simulation, entry)
            place = (work.place if work is not None else "") or _s(_d(people[entry]).get("location_id"))
        settlement = settlement_of(world, place) if place else ""
        if settlement:
            found.setdefault(settlement, place)
    return found


__all__ = ["WORDS", "healer_place", "healers_in", "is_healer", "known_places", "places_in"]
