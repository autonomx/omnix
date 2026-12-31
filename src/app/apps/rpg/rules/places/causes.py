"""What damages the world's buildings by itself (docs/rpg/design/building-and-places.md, section 4): a town taken by
storm, a siege that goes on, a fire, and a flood or a wildfire that reaches a settlement (living-nature.md, 4.6). Pure:
worked out at the end of a midnight, in that order, a place hit once a day.

Every pick and every roll is seeded by the campaign, the cause's own id and the day. A spared place (``spared.py``) can
be picked like any other and is left ``damaged`` at worst.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from random import Random
from typing import Any, NamedTuple

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import (
    access as _sections, coin_book as _book, places_book as B, politics_book as S,
)
from app.apps.rpg.foundation.state.changes import PlaceConditionChanged
from app.apps.rpg.rules.meeting_places import anchor_of
from app.apps.rpg.rules.nature import land
from app.apps.rpg.rules.nature.course import events_of
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules.places.authored import size_of
from app.apps.rpg.rules.places.spared import spared
from app.apps.rpg.foundation.state.place_condition import building_of, condition_of, conditions
from app.apps.rpg.rules.word.travel import unit

FIRE, FLOOD, WAR = "fire", "flood", "war"
FIRE_STEPS_K, STORM_STEPS_K = (600, 300, 100), (500, 350, 150)  # one step, two, three
NATURE_STEPS_K = (800, 200)  # one that came over the fields, met by people who saw it come
STORM_HITS = {"town": 2, "district": 2, "city": 3}  # buildings broken by the size of the settlement; else one
SIEGE_EVERY = 10  # days of a siege between two buildings broken
BIG = frozenset({"town", "district", "city"})  # where a fire or a flood takes two


class Hit(NamedTuple):
    """One cause's day in a settlement: how many buildings, how hard, by whom, the building it starts with, and the
    worst it leaves one in."""
    key: str
    settlement: str
    cause: str
    count: int  # type: ignore[assignment]  # a field named as tuple's own method, which nothing asks of a Hit
    steps_k: tuple[int, ...]
    by: str = ""
    first: str = ""
    worst: str = B.RUINED


def _since(row: Mapping[str, Any]) -> int:
    value = row.get("since")
    return value if isinstance(value, int) and not isinstance(value, bool) else -1


def hits(simulation: Mapping[str, Any], day: int) -> list[Hit]:
    """What befalls buildings on ``day``: politics closed the day before it, the economy's day ran for it."""
    world, ended = C.world_of(simulation), day - 1
    found: list[Hit] = []
    for war_id, war in sorted(S.part(simulation, S.WARS).items()):
        for place, row in sorted(_d(_d(war).get("occupied")).items()):
            if _since(_d(row)) == ended and _d(row).get("how") == "stormed":
                town = unit(world, place)
                found.append(Hit(f"{war_id}:{place}", town, WAR, STORM_HITS.get(size_of(world, town), 1), STORM_STEPS_K,
                                 _s(_d(row).get("by"))))
    forces = S.part(simulation, S.FORCES)
    for siege_id, siege in sorted(S.part(simulation, S.SIEGES).items()):
        siege = _d(siege)
        days = ended - _since(siege)
        if days > 0 and days % SIEGE_EVERY == 0:
            by = _s(_d(forces.get(_s(siege.get("by")))).get("polity"))
            found.append(Hit(siege_id, unit(world, _s(siege.get("place"))), WAR, 1, (1000,), by))
    events = _d(_d(_sections.world_economy_of(simulation)).get(_book.EVENTS))
    for event_id, event in sorted(events.items()):
        event = _d(event)
        if _s(event.get("kind")) == FIRE and _s(event.get("scope")) == "settlement" and event.get("start") == day:
            town = _s(event.get("place"))
            found.append(Hit(event_id, town, FIRE, 2 if size_of(world, town) in BIG else 1, FIRE_STEPS_K,
                             first=_s(event.get("building"))))
    return found + _of_nature(simulation, day)


def _of_nature(simulation: Mapping[str, Any], day: int) -> list[Hit]:
    """The floods and wildfires that reach a settlement on ``day``, a building fewer where one was spared (4.5)."""
    world = C.world_of(simulation)
    found: list[Hit] = []
    for event in events_of(simulation):
        for row in map(_d, _l(event.get("reached"))):
            town = unit(world, _s(row.get("settlement")))
            count = (2 if size_of(world, town) in BIG else 1) - bool(row.get("saved"))
            if row.get("day") == day and count > 0:
                found.append(Hit(f"{event['id']}:{town}", town, FLOOD if event.get("kind") == land.FLOOD else FIRE, count,
                                 NATURE_STEPS_K, worst=B.SHUT))
    return found


def _touched(simulation: Mapping[str, Any], day: int) -> set[str]:
    """The places an author's outcome or another change has reached today already."""
    came = B.rows(_sections.place_works_of(simulation), B.OUTCOMES)
    return ({place for place, row in conditions(simulation).items() if row.get("since") == day}
            | {key.partition("|")[0] for key, when in came.items() if when == day})


def candidates(simulation: Mapping[str, Any], settlement: str, day: int, but: Iterable[str] = ()) -> list[str]:
    """The settlement's buildings a cause can still harm, by id: standing, not ruined, not the settlement's own
    ground, and not a spared one that is damaged already."""
    kept = {*but, settlement, anchor_of(simulation, settlement)}
    out = []
    for place in C.buildings_of(simulation, settlement):
        now = condition_of(simulation, place)
        if (place in kept or building_of(simulation, place) or now in (B.RUINED, B.GONE)
                or now != B.SOUND and spared(simulation, place, day)):
            continue
        out.append(place)
    return out


def may_burn(simulation: Mapping[str, Any], settlement: str, place_id: str) -> bool:
    """Whether a fire the game master brings may start in a building: one there the hero has seen or heard of."""
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.routines import clock

    return (place_id in known_entries(simulation)
            and place_id in candidates(simulation, settlement, clock(simulation) // C.DAY + 1))


def _steps(rng: Random, chances_k: tuple[int, ...]) -> int:
    roll = rng.randrange(1000)
    for steps, chance in enumerate(chances_k, 1):
        if roll < chance:
            return steps
        roll -= chance
    return len(chances_k)


def with_condition(simulation: Mapping[str, Any], change: PlaceConditionChanged) -> dict[str, Any]:
    """The campaign as a change of a place's condition leaves it, for what is worked out after it in the same day."""
    return {**simulation, "place_works": B.apply(_sections.place_works_of(simulation) or {}, change)}


def harmed(simulation: Mapping[str, Any], place_id: str, steps: int, *, cause: str, day: int, by: str = "",
           worst: str = B.RUINED) -> PlaceConditionChanged | None:
    """The change of a place moved ``steps`` down, no further than ``worst``, or than ``damaged`` for a spared one; None
    for no change."""
    now = condition_of(simulation, place_id)
    if now not in B.STEPS:
        return None
    then = B.DAMAGED if spared(simulation, place_id, day) else B.stepped(now, steps)
    if B.STEPS.index(then) > B.STEPS.index(worst):
        then = worst
    if B.STEPS.index(then) <= B.STEPS.index(now):
        return None
    return PlaceConditionChanged(place_id=place_id, condition=then, cause=cause, by=by, day=day)  # type: ignore[arg-type]


def damage(simulation: Mapping[str, Any], day: int, *, mended: Iterable[str] = ()) -> list[PlaceConditionChanged]:
    """What war, sieges, fires and floods do to buildings on ``day``. ``mended``: those a work made whole today."""
    done: list[PlaceConditionChanged] = []
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2 ** 64
    struck = {*mended, *_touched(simulation, day)}
    for hit in hits(simulation, day):
        rng = rng_for(seed, day, "places_damage", stable_sub_index(hit.key))
        for turn in range(hit.count):
            free = candidates(simulation, hit.settlement, day, struck)
            if not free:
                break
            place = hit.first if not turn and hit.first in free else free[rng.randrange(len(free))]
            struck.add(place)
            change = harmed(simulation, place, _steps(rng, hit.steps_k), cause=hit.cause, day=day, by=hit.by,
                            worst=hit.worst)
            if change is not None:
                done.append(change)
                simulation = with_condition(simulation, change)
    return done


__all__ = ["FIRE", "FLOOD", "Hit", "SIEGE_EVERY", "WAR", "candidates", "damage", "harmed", "hits", "may_burn", "with_condition"]
