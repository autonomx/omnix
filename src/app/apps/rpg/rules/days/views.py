"""The hero's place at an hour of a day that hasn't come yet (docs/rpg/design/after-hollowmere-plan.md, section 2).

A day is lived from midnight to midnight, and its state is that of the hour it starts at, when the market is shut and
everybody has gone home. What is bought, let and paid by day is looked at as the place is by day: the same campaign with
the clock and who is there as they are at that hour. A view is only read. What it brings is applied to the campaign
itself. Pure.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.rest_hours import WAKE_MINUTE

DAY = 24 * 60
NOON, MORNING, EVENING, NIGHT = 12 * 60, 9 * 60, 18 * 60, 22 * 60
A_MOMENT = 10  # minutes before the end of the hours looked at


def at(simulation: Mapping[str, Any], minute: int) -> dict[str, Any]:
    """The simulation as it is where the hero stands at ``minute``."""
    now = routines.clock(simulation)
    if minute == now:
        return dict(simulation)
    here = routines.hero_location(simulation)
    return {**simulation,
            "environment": {**_d(_sections.environment_of(simulation)), "absolute_minutes": minute},
            "present_npc_state": {**_d(_sections.present_npc_state_of(simulation)),
                                  "present_npc_ids": routines.present_at(simulation, here, minute, since=now)}}


def hours(start: int, end: int) -> list[int]:
    """The hours at which the waking part of ``start`` to ``end`` is looked at: as it starts when that is by day, else
    about noon; then the morning, noon and the evening, where they fall within it."""
    midnight = start - start % DAY
    first = start if WAKE_MINUTE < start - midnight < EVENING else min(max(start, midnight + NOON), max(start, end - A_MOMENT))
    others = (midnight + hour for hour in (MORNING, NOON, EVENING))
    return [first, *(minute for minute in others if start <= minute < end and minute != first)]


def by_day(simulation: Mapping[str, Any], start: int, end: int) -> list[dict[str, Any]]:
    """The place at each of those hours, the first the one the day's meals are read at."""
    return [at(simulation, minute) for minute in hours(start, end)]


__all__ = ["DAY", "NIGHT", "at", "by_day", "hours"]
