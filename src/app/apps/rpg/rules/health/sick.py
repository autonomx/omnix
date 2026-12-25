"""The world's people while ill (disease-and-medicine.md, section 7, "The sick keep to their beds"). Pure.

Three readers, each asked its own question, all of the day as it began (Q-746): ``laid_up`` (sick or grave: no meeting,
lesson, match or move), ``off_work`` (laid up, unless the settlement can't do without them and they are only sick: in
bed, their counter closed, no care given), ``unwell`` (waiting too: nobody asks them into an undertaking). The party's
own illnesses are not here but on them (``effects``).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.health_book import PEOPLE
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.illness_kits import DAY
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.party_book import all_members

ILL_IN_BED = "ill in bed"
_WORST = (C.GRAVE, C.SICK, C.WAITING)
FOOD, LODGING, MEDICINE = "food", "lodging", "medicine"  # the counters a settlement can't do without


def townspeople(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """Each settlement's living residents, less everyone in the party, wherever they are (section 7)."""
    from app.apps.rpg.rules.undertakings.people import residents

    party = {_s(row.get("npc_id")) for row in all_members(simulation)}
    found = {place: [npc for npc in people if npc not in party] for place, people in residents(simulation).items()}
    return {place: people for place, people in found.items() if people}


def stages(simulation: Mapping[str, Any], day: int) -> dict[str, str]:
    """Each of the world's living people who is ill as ``day`` begins, and the worst stage any of it is at."""
    kept = _d(_d(_sections.health_of(simulation)).get(PEOPLE))
    if not kept:
        return {}
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    found: dict[str, str] = {}
    for npc, rows in kept.items():
        at = {C.stage(course, day * DAY) for course in C.courses(rows) if int(course.get("caught") or 0) <= day * DAY}
        worst = next((stage for stage in _WORST if stage in at), "")
        if worst and _d(people.get(npc)).get("dead") is not True:
            found[npc] = worst
    return found


def unwell(simulation: Mapping[str, Any], day: int) -> set[str]:
    """Those carrying an illness, whether it shows or not: who begins no undertaking and is asked into none."""
    return set(stages(simulation, day))


def laid_up(simulation: Mapping[str, Any], day: int) -> set[str]:
    """Those sick or gravely ill as the day begins."""
    return {npc for npc, stage in stages(simulation, day).items() if stage != C.WAITING}


def off_work(simulation: Mapping[str, Any], day: int) -> set[str]:
    """Those laid up who keep to their beds: all but one only ``sick`` whose work nobody else there does."""
    ill = {npc: stage for npc, stage in stages(simulation, day).items() if stage != C.WAITING}
    if not ill:
        return set()
    needed = _Needed(simulation)
    return {npc for npc, stage in ill.items() if stage == C.GRAVE or not needed.essential(npc)}


class _Needed:
    """Whom a settlement can't do without: its only townsperson to heal, mend or officiate, or to keep a food, lodging
    or medicine counter. Each part is read only when somebody ill does such work."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.simulation = simulation
        self._people: dict[str, list[str]] | None = None
        self._counters: dict[str, set[str]] | None = None

    def people(self) -> dict[str, list[str]]:
        if self._people is None:
            self._people = townspeople(self.simulation)
        return self._people

    def counters(self) -> dict[str, set[str]]:
        if self._counters is None:
            self._counters = counters(self.simulation)
        return self._counters

    def essential(self, npc: str) -> bool:
        from app.apps.rpg.rules.occupation import needed_work
        from app.apps.rpg.rules.word.reputation import person_settlement

        work, kept = needed_work(self.simulation, npc), self.counters().get(npc, set())
        if not work and not kept:
            return False
        others = [other for other in self.people().get(person_settlement(self.simulation, npc), ()) if other != npc]
        if kept - set().union(*(self.counters().get(other, set()) for other in others)):
            return True
        return bool(work) and bool(work - set().union(*(needed_work(self.simulation, other) for other in others)))


def counters(simulation: Mapping[str, Any]) -> dict[str, set[str]]:
    """What each of the world's people sells that a settlement can't do without: food, a bed, medicine. A keeper who
    moved away left it to whoever they handed it to, or to nobody."""
    from app.apps.rpg.rules.economy.market_trade import economy_of
    from app.apps.rpg.rules.homes import living
    from app.apps.rpg.rules.occupation import handed

    world = _d(_sections.world_model_of(simulation))
    people, offers = _d(world.get("npcs")), _d(world.get("offers"))
    goods = _d(economy_of(world).get("goods"))
    moved = living(simulation)
    found: dict[str, set[str]] = {}
    for provider in _d(world.get("providers")):
        if provider not in people:
            continue
        kinds: set[str] = set()
        for offer in map(_d, _l(offers.get(provider))):
            group = _s(_d(goods.get(_s(offer.get("market_good")))).get("group"))
            kind = _s(offer.get("service_kind"))
            kinds |= {FOOD} if kind == "meal" or group == FOOD else {LODGING} if kind == LODGING else (
                {MEDICINE} if group == MEDICINE else set())
        keeper = handed(simulation, provider) or ("" if provider in moved else provider)
        if kinds and keeper:
            found.setdefault(keeper, set()).update(kinds)
    return found


def bed_of(simulation: Mapping[str, Any], npc_id: str, schedule: Sequence[Any] = ()) -> str:
    """Where someone ill lies: their home where that is a place of the world, else the place the world bases them; for
    one who has moved town, their work in the new one, else its first place."""
    from app.apps.rpg.rules.homes import moved_to
    from app.apps.rpg.rules.occupation import work_of
    from app.apps.rpg.rules.unfound import was_found
    from app.apps.rpg.rules.word.travel import places_of

    world = _d(_sections.world_model_of(simulation))
    locations, person = _d(world.get("locations")), _d(_d(world.get("npcs")).get(npc_id))
    town = moved_to(simulation, npc_id)
    if town:
        work = work_of(simulation, npc_id)
        if work is not None and work.place and settlement_of(world, work.place) == town:
            return work.place
        return next((place for place in places_of(world, town) if not was_found(_d(locations.get(place)))), "")
    slept = next((_s(_d(step).get("location_id")) for step in schedule if _s(_d(step).get("state")) == "asleep"), "")
    for place in (slept, _s(person.get("home_id") or person.get("home")), _s(person.get("location_id"))):
        if place in locations:
            return place
    return ""


__all__ = ["ILL_IN_BED", "bed_of", "counters", "laid_up", "off_work", "stages", "townspeople", "unwell"]
