"""An undertaking's steps: when and where they are planned, the reservations ``whereabouts`` reads, and what became of
each at its minute (docs/rpg/design/undertakings.md, sections 3 and 11). Pure.

**A step is a reservation**, one more rule in ``routines.whereabouts``: below the scene with the hero, above a creed's
service and the daily round. It covers the way there, the hour and the way back; on a way of ``ON_THE_ROAD`` minutes or
more they are on the road, at no place. What it shows is an innocent activity from a short closed list (``INNOCENT``),
never what they are doing; the real one stays in the step.

**Planning** puts a step in the first free waking hour after their work (``occupation.free_hours``; 18:00 for someone
with no day), outside an observant person's services and their other reservations, at a place within
``MEETING_REACH`` of where they come from and go next. If nothing fits, the next day is tried, up to a week.

**Taking** asks ``whereabouts`` where the person was at the step's last minute, with ``since`` the piece's start. What
ranks above a reservation wins, and the undertaking pays: the step is ``missed``, planned once more, and the second
miss fails it. A step that took place is ``done``; who was there and awake noticed, ``NOTICED_IN`` in 100 each.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, StepPlanned, StepTaken
from app.apps.rpg.rules.undertakings import figures as F

MINUTES_PER_DAY = 1440
PLAN_DAYS = 7  # how far ahead a step is looked for
INNOCENT = ("out and about", "seeing to something")  # what a reservation shows (section 14)
ON_THE_ROAD = "on the road"
HOURLY = ("recruit", "look_over", "get_tool", "get_paper", "find_place", "ask_about", "bring_thing")
SETTLED = ("done", "failed", "spoiled")


@dataclass(frozen=True)
class Reserved:
    location_id: str
    activity: str
    undertaking_id: str
    step_id: str


def live(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in
            sorted(_d(_d(_sections.undertakings_of(simulation)).get("live")).items())}


def innocent(step: Mapping[str, Any]) -> str:
    return INNOCENT[stable_sub_index(f"{_s(step.get('step'))}:{_s(step.get('does'))}") % len(INNOCENT)]


def _span(step: Mapping[str, Any]) -> tuple[int, int, int, int]:
    way = _d(step.get("way"))
    start, end = int(step.get("from") or 0), int(step.get("to") or 0)
    return start - int(way.get("there") or 0), start, end, end + int(way.get("back") or 0)


def reserved_at(simulation: Mapping[str, Any], minute: int) -> dict[str, Reserved]:
    """Who an undertaking's step holds at ``minute``, and where they are for it."""
    found: dict[str, Reserved] = {}
    for undertaking_id, row in live(simulation).items():
        for step in map(_d, _l(row.get("steps"))):
            if _s(step.get("state")) not in ("planned",) or _s(step.get("does")) not in HOURLY:
                continue
            leave, start, end, back = _span(step)
            if not leave <= minute < back:
                continue
            way = _d(step.get("way"))
            if minute < start:
                place = "" if int(way.get("there") or 0) >= F.ON_THE_ROAD else _s(step.get("at"))
            elif minute >= end:
                place = "" if int(way.get("back") or 0) >= F.ON_THE_ROAD else _s(step.get("at"))
            else:
                place = _s(step.get("at"))
            activity = innocent(step) if place else ON_THE_ROAD
            for npc in (_s(step.get("who")), _s(step.get("with"))):
                if npc and npc not in found:
                    found[npc] = Reserved(place, activity, undertaking_id, _s(step.get("step")))
    return found


def _taken_hours(simulation: Mapping[str, Any], npc_id: str, day: int) -> set[int]:
    """The hours of ``day`` another reservation already holds for ``npc_id``."""
    hours: set[int] = set()
    for row in live(simulation).values():
        for step in map(_d, _l(row.get("steps"))):
            if npc_id not in (_s(step.get("who")), _s(step.get("with"))) or _s(step.get("state")) != "planned":
                continue
            leave, _, _, back = _span(step)
            for minute in range(leave - leave % 60, back, 60):
                if minute // MINUTES_PER_DAY == day:
                    hours.add((minute % MINUTES_PER_DAY) // 60)
    return hours


def _service_hours(simulation: Mapping[str, Any], npc_id: str, day: int) -> set[int]:
    from app.apps.rpg.rules.belief import days as _days

    hours = set()
    for hour in range(24):
        minute = day * MINUTES_PER_DAY + hour * 60 + 30
        services = _days.services_now(simulation, minute)
        if services and _days.at_service(simulation, npc_id, services):
            hours.add(hour)
    return hours


def _place_at(simulation: Mapping[str, Any], npc_id: str, hour: int, settlement: str) -> str:
    """Where their day has them at ``hour``, as the ways count it."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules import routines

    schedule = routines.days_of(simulation).get(npc_id) or []
    place = _s(routines.step_at(schedule, hour * 60 + 30).get("location_id"))
    if not place:
        place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("location_id"))
    return M.point(simulation, place, settlement)


def plan(simulation: Mapping[str, Any], npc_id: str, place: str, first_day: int, settlement: str
         ) -> dict[str, Any] | None:
    """When ``npc_id`` can be at ``place`` for an hour, from ``first_day`` on: ``{"from", "to", "way"}``, or None."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.occupation import free_hours, work_of

    has_day = bool(routines.days_of(simulation).get(npc_id))
    free = set(free_hours(simulation, npc_id)) if has_day else {F.NO_SCHEDULE_HOUR}
    work = work_of(simulation, npc_id)
    ends = sorted(int(end) % 24 for _, end in (work.hours if work else ()))
    after = ends[-1] if ends else 0
    order = sorted(free, key=lambda hour: ((hour - after) % 24, hour))
    unfree = set(range(24)) - free if has_day else set()  # someone with no day is never kept from the way
    for day in range(first_day, first_day + PLAN_DAYS):
        busy = _taken_hours(simulation, npc_id, day) | _service_hours(simulation, npc_id, day)
        for hour in order:
            if hour in busy:
                continue
            there = M.way(simulation, _place_at(simulation, npc_id, (hour - 1) % 24, settlement), place)
            back = M.way(simulation, place, _place_at(simulation, npc_id, (hour + 1) % 24, settlement))
            if there is None or back is None or there > F.MEETING_REACH or back > F.MEETING_REACH:
                continue
            if (there and (hour - 1) % 24 in busy | unfree) or (back and (hour + 1) % 24 in busy | unfree):
                continue  # the way there or back would fall in their work, a service or another step
            start = day * MINUTES_PER_DAY + hour * 60
            return {"from": start, "to": start + F.STEP_MINUTES, "way": {"there": there, "back": back}}
    return None


def _noticed(simulation: Mapping[str, Any], undertaking_id: str, step: Mapping[str, Any], minute: int,
             where: Mapping[str, Any]) -> list[str]:
    """Who of those at the step's place at its minute, awake, noticed (seeded by the undertaking, the step and the
    person). The hero isn't one of them: what the hero sees is section 8's."""
    from app.apps.rpg.rules.crime.notice import asleep

    world = _d(_sections.world_model_of(simulation))
    place = _s(step.get("at"))
    doers = {_s(step.get("who")), _s(step.get("with"))}
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    seen = []
    for npc, here in sorted(where.items()):
        if npc in doers or getattr(here, "location_id", "") != place or asleep(world, npc, minute):
            continue
        rng = rng_for(seed, minute // MINUTES_PER_DAY, "undertakings:noticed",
                      stable_sub_index(f"{undertaking_id}:{_s(step.get('step'))}:{npc}"))
        if rng.randrange(100) < F.NOTICED_IN:
            seen.append(npc)
    return seen


def gave(step: Mapping[str, Any], undertaking: Mapping[str, Any]) -> dict[str, Any]:
    """What a step that took place gives, typed (section 3)."""
    does = _s(step.get("does"))
    aim = _d(undertaking.get("aim"))
    if does == "find_place":
        return {"finding": "pitch", "id": _s(step.get("at"))}
    if does == "get_tool":
        return {"finding": "goods" if _s(undertaking.get("kind")) == "venture" else "tool",
                "id": _s(aim.get("trade"))}
    if does == "look_over":
        return {"finding": "hours", "id": _s(aim.get("place"))}
    if does == "recruit":
        return {"finding": "person", "id": _s(step.get("with"))}
    return {}


def due(simulation: Mapping[str, Any], before: int, after: int) -> list[tuple[str, dict[str, Any]]]:
    """The planned hourly steps whose last minute falls in ``(before, after]``, by minute, then id."""
    found = []
    for undertaking_id, row in live(simulation).items():
        for step in map(_d, _l(row.get("steps"))):
            end = int(step.get("to") or 0)
            if _s(step.get("state")) == "planned" and _s(step.get("does")) in HOURLY and before < end <= after:
                found.append((end, undertaking_id, step))
    return [(undertaking_id, step) for _, undertaking_id, step in sorted(found, key=lambda item: (item[0], item[1],
                                                                                                  _s(item[2].get("step"))))]


def take(simulation: Mapping[str, Any], undertaking_id: str, step: Mapping[str, Any], *, since: int
         ) -> list[StateChange]:
    """What became of a step at its last minute: done where they were there for it, else missed and planned once more,
    and failed on the second miss."""
    from app.apps.rpg.rules import routines

    undertaking = live(simulation).get(undertaking_id) or {}
    minute = int(step.get("to") or 0) - 1
    where = routines.whereabouts(simulation, minute, since=min(since, minute))
    doers = [npc for npc in (_s(step.get("who")), _s(step.get("with"))) if npc]
    there = all(getattr(where.get(npc), "location_id", None) == _s(step.get("at")) for npc in doers)
    step_id = _s(step.get("step"))
    if there:
        return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="done", minute=minute,
                          gave=gave(step, undertaking), seen_by=tuple(_noticed(simulation, undertaking_id, step,
                                                                                minute, where)))]
    tries = int(step.get("tries") or 1)
    if tries >= 2:
        return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="failed", minute=minute)]
    settlement = _s(undertaking.get("settlement"))
    again = plan(simulation, _s(step.get("who")), _s(step.get("at")), minute // MINUTES_PER_DAY + 1, settlement)
    if again is None:
        return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="failed", minute=minute)]
    return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="missed", minute=minute),
            StepPlanned(undertaking_id=undertaking_id, step={**dict(step), **again, "state": "planned",
                                                              "tries": tries + 1, "seen_by": [], "gave": {}})]


__all__ = ["HOURLY", "INNOCENT", "ON_THE_ROAD", "PLAN_DAYS", "Reserved", "due", "gave", "innocent", "live", "plan",
           "reserved_at", "take"]
