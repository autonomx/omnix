"""The way to a teacher in another town (docs/rpg/design/life-stories-next.md, section 3, "Looking further"). Pure.

Nobody moves home for a lesson: the pupil travels to it. The way there, the hour and the way home fit into one stretch
of the pupil's free hours, ``WAY_MOST`` minutes each way at most, and they are home by midnight. The way is the
shortest one open to walkers, each stretch of it asked (``word/travel.on_foot``); the hour is one both have free, an
evening one first.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, NamedTuple

from app.apps.rpg.foundation.state import access as _sections, settlements
from app.apps.rpg.rules import undertaking_figures as F

DAY = 1440
WAY_MOST = 120
EVENING = range(17, 22)


class Way(NamedTuple):
    place: str
    hour: int
    there: int
    back: int


def minutes(simulation: Mapping[str, Any], start: str, goal: str, minute: int | None = None, *, seasons: bool = True
            ) -> int | None:
    """The shortest walk between two places by the roads open at ``minute``; None when there is none. A place no road
    leaves from is ten minutes from the others of its settlement, as for a meeting (``meeting_places.way``)."""
    from app.apps.rpg.foundation.safe_values import safe_dict
    from app.apps.rpg.rules.word import travel as W

    if not start or not goal:
        return None
    if start == goal:
        return 0
    world = safe_dict(_sections.world_model_of(simulation))
    here, there = settlements.settlement_of(world, start), settlements.settlement_of(world, goal)
    reached = W.on_foot(simulation, {start}, minute, seasons=seasons)
    if goal in reached:
        return reached[goal]
    if here and here == there:
        return F.SAME_SETTLEMENT_WAY
    around = set(W.places_of(world, there)) if there else set()
    ways = [reached[place] + F.SAME_SETTLEMENT_WAY for place in around if place in reached]
    if not ways and here:
        reached = W.on_foot(simulation, set(W.places_of(world, here)), minute, seasons=seasons)
        ways = [reached[place] + F.SAME_SETTLEMENT_WAY * (1 if place == goal else 2)
                for place in around | {goal} if place in reached]
    return min(ways, default=None)


def stretch(hour: int, there: int, back: int) -> tuple[int, int]:
    """The minutes of the day from leaving for a lesson at ``hour`` to being home."""
    return hour * 60 - there, hour * 60 + 60 + back


def hours_of(hour: int, there: int, back: int) -> range:
    """The hours of the day that stretch touches."""
    leave, home = stretch(hour, there, back)
    return range(leave // 60, math.ceil(home / 60))


def lives_at(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.aspirations.nature import settlement_of
    from app.apps.rpg.rules.undertakings.kinds.talk import place_for

    return place_for(simulation, npc_id, settlement_of(simulation, npc_id))


def way_between(simulation: Mapping[str, Any], pupil: str, place: str, minute: int | None, *, seasons: bool = True
                ) -> tuple[int, int] | None:
    """The minutes there and back for a pupil, when neither is more than ``WAY_MOST``."""
    home = lives_at(simulation, pupil)
    there = minutes(simulation, home, place, minute, seasons=seasons)
    if there is None or there > WAY_MOST:
        return None
    back = minutes(simulation, place, home, minute, seasons=seasons)
    return None if back is None or back > WAY_MOST else (there, back)


def fits(simulation: Mapping[str, Any], teacher: str, pupil: str, day: int, *, seasons: bool = True) -> Way | None:
    """The hour a pupil from elsewhere can come to this teacher, and the way; None when there is none."""
    from app.apps.rpg.rules.occupation import free_hours

    place = lives_at(simulation, teacher)
    way = way_between(simulation, pupil, place, day * DAY + DAY // 2, seasons=seasons) if place else None
    if way is None:
        return None
    mine = set(free_hours(simulation, pupil))
    found = [hour for hour in sorted(free_hours(simulation, teacher))
             if stretch(hour, *way)[0] >= 0 and stretch(hour, *way)[1] <= DAY and set(hours_of(hour, *way)) <= mine]
    if not found:
        return None
    return Way(place, next((hour for hour in found if hour in EVENING), found[0]), *way)


__all__ = ["DAY", "EVENING", "WAY_MOST", "Way", "fits", "hours_of", "lives_at", "minutes", "stretch", "way_between"]
