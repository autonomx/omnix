"""Who takes a companion left behind (docs/rpg/design/stealth-and-intrigue.md, section 15). Pure.

A companion down when the party fled is taken by the people it fled from: the watch and its hunters to the law's
jail until the next morning, the world's own people where they are, the road's captors to the nearest place of the
region where nobody lives. Beasts take nobody: there they wait, as before (party.md, 4).
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CaptiveTaken, CaptorsGone, StateChange
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.foundation.state.settlements import settlement_of

LET_GO_AT = 8 * 60  # the morning a law lets a helper go
_OUT_OF_IT = {"yielded", "fled", "left", "defeated"}


def _standing(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> list[str]:
    """The people the party fled from, on their feet."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return sorted({_s(row.get("npc_id")) for row in map(_d, _d(combat.get("participants")).values())
                   if row.get("side") == "enemy" and row.get("kind") == "person" and int(row.get("hp") or 0) > 0
                   and _s(row.get("status")) not in _OUT_OF_IT
                   and _d(people.get(_s(row.get("npc_id")))) and _d(people[_s(row.get("npc_id"))]).get("dead") is not True})


def lair(simulation: Mapping[str, Any], here: str) -> str:
    """Where the road's captors keep somebody: the region's nearest site by the minutes of the way (the lowest id
    among equals), else where the fight was."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.ecology import region_of_place, site_kind_of, site_of

    world = L.world_of(simulation)
    region = region_of_place(simulation, here)
    found: list[tuple[int, str]] = []
    for place_id in _d(world.get("locations")):
        if place_id == here or not region or region_of_place(simulation, place_id) != region:
            continue
        if site_of(simulation, place_id) != place_id or not site_kind_of(simulation, place_id):
            continue
        if settlement_of(world, place_id) or L.law_at(simulation, place_id):
            continue
        minutes = L.route_minutes(world, here, place_id)
        if minutes is not None:
            found.append((minutes, place_id))
    return min(found)[1] if found else here


def morning(now: int) -> int:
    """The next morning at eight, in minutes."""
    return (now // (24 * 60) + 1) * 24 * 60 + LET_GO_AT


def accomplice(npc_id: str, *, law_id: str, jail_id: str, now: int) -> CaptiveTaken:
    """One of the hero's a law holds until the next morning: nothing to pay, and not sought afterwards."""
    return CaptiveTaken(npc_id=npc_id, place_id=jail_id, by=law_id, since=now, why="accomplice", until=morning(now),
                        known=True)


def authored(world: Mapping[str, Any], minute: int) -> list[CaptiveTaken]:
    """Whom the world holds as a campaign opens, by a person's ``captive`` field: from here on these rows alone say who
    is held."""
    people, places = _d(world.get("npcs")), _d(world.get("locations"))
    found = []
    for npc_id, person in sorted(people.items()):
        field = _d(_d(person).get("captive"))
        if _s(field.get("at")) in places and _d(person).get("dead") is not True:
            found.append(CaptiveTaken(npc_id=npc_id, place_id=_s(field.get("at")), by=_s(field.get("by")), since=minute,
                                      why="authored", ransom=_price(field)))
    return found


def _price(row: Mapping[str, Any]) -> int:
    price = row.get("ransom")
    return price if isinstance(price, int) and not isinstance(price, bool) and price > 0 else 0


def cleared(simulation: Mapping[str, Any], npc_id: str, by: Iterable[str] = ()) -> list[StateChange]:
    """Before somebody is taken again: the road's captors they got away from last time leave the world with that row,
    but for those who hold somebody else and those who take them now (``by``)."""
    kept = captives.rows_kept(simulation)
    row = _d(kept.get(npc_id))
    if not row.get("over"):
        return []
    busy = {npc for one in kept.values() if not one.get("over") for npc in captives.captors(simulation, one)}
    return [CaptorsGone(npc_id=npc_id, gone=[npc for npc in captives.captors(simulation, row)
                                             if npc not in busy and npc not in set(by)])]


def by_fact(simulation: Mapping[str, Any], effect: Mapping[str, Any]) -> list[StateChange]:
    """Somebody a quest's fact has taken. Nothing for one who is dead or held already: whoever holds them keeps them, a
    law most of all."""
    from app.apps.rpg.rules.crime import law as L

    world = _d(_sections.world_model_of(simulation))
    npc_id, place = _s(effect.get("npc")), _s(effect.get("at"))
    person = _d(_d(world.get("npcs")).get(npc_id))
    if not person or person.get("dead") is True or place not in _d(world.get("locations")) \
            or npc_id in captives.held(simulation):
        return []
    return [*cleared(simulation, npc_id, [_s(effect.get("by"))]),
            CaptiveTaken(npc_id=npc_id, place_id=place, by=_s(effect.get("by")), since=L.now(simulation), why="fact",
                         ransom=_price(effect))]


def taken(simulation: Mapping[str, Any], combat: Mapping[str, Any], companion: Mapping[str, Any]
          ) -> tuple[list[StateChange], str]:
    """Who takes a companion left behind, and what is told of it; nothing when only beasts are left there."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules.crime import law as L

    npc_id = _s(companion.get("npc_id"))
    name = _s(companion.get("name")) or npc_id
    here, now = routines.hero_location(simulation), L.now(simulation)
    world = L.world_of(simulation)
    foes = _standing(simulation, combat)
    if not foes or npc_id in captives.held(simulation):
        return [], ""
    before = cleared(simulation, npc_id, foes)
    law_id = _s(combat.get("law"))
    if law_id:
        jail_id = L.jail_for(world, law_id, here)[0] if L.jails(world, law_id) else ""
        if not jail_id:
            return [], ""
        return ([*before, accomplice(npc_id, law_id=law_id, jail_id=jail_id, now=now)],
                f"{name} was taken to the cells, to be let go tomorrow morning at eight.")
    people = _d(world.get("npcs"))
    price = captives.ransom_for(simulation, int(companion.get("level") or 1))
    own = [npc for npc in foes if not people[npc].get("stranger") and people[npc].get("roams") is not True]
    if own:  # the world's own people, where they are
        groups = group_members(simulation)
        by = next((groups[npc] for npc in own if groups.get(npc)), own[0])
        return ([*before, CaptiveTaken(npc_id=npc_id, place_id=here, by=by, since=now, ransom=price, known=True)],
                f"{name} was left behind, alive: they hold them there.")
    place = lair(simulation, here)
    return ([*before, CaptiveTaken(npc_id=npc_id, place_id=place, by=foes[0], others=foes[1:3], since=now, ransom=price)],
            f"{name} was left behind, alive, and they carried them off.")


__all__ = ["LET_GO_AT", "accomplice", "authored", "by_fact", "cleared", "lair", "morning", "taken"]
