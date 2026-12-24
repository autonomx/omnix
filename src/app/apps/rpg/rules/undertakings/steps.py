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

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import MemberChanged, StateChange, StepPlanned, StepTaken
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


def _window_holds(undertaking_id: str, row: Mapping[str, Any], minute: int, found: dict[str, Reserved]) -> None:
    """A window not yet settled holds its members at its place for its hours, and on the way there and back."""
    window = _d(row.get("window"))
    if not window or row.get("end"):
        return
    place, start, end = _s(window.get("at")), int(window.get("from") or 0), int(window.get("to") or 0)
    for member in map(_d, _l(row.get("members"))):
        npc = _s(member.get("npc_id"))
        if member.get("in") is False or npc in found:
            continue
        way = _d(_d(window.get("ways")).get(npc))
        there, back = int(way.get("there") or 0), int(way.get("back") or 0)
        if not start - there <= minute < end + back:
            continue
        on_road = (minute < start and there >= F.ON_THE_ROAD) or (minute >= end and back >= F.ON_THE_ROAD)
        found[npc] = Reserved("" if on_road else place, ON_THE_ROAD if on_road else INNOCENT[0], undertaking_id,
                              "window")


def reserved_at(simulation: Mapping[str, Any], minute: int) -> dict[str, Reserved]:
    """Who an undertaking's step or window holds at ``minute``, and where they are for it."""
    found: dict[str, Reserved] = {}
    for undertaking_id, row in live(simulation).items():
        _window_holds(undertaking_id, row, minute, found)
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
    _peace_holds(simulation, minute, found)
    return found


def _peace_holds(simulation: Mapping[str, Any], minute: int, found: dict[str, Reserved]) -> None:
    """The hour the hero named for two people at odds holds both, as a meeting does (life-stories-next.md, section
    4)."""
    from app.apps.rpg.rules.undertakings.peace import meetings_of

    for name, pair, meeting in meetings_of(simulation):
        leave, start, end, back = _span(meeting)
        if not leave <= minute < back:
            continue
        way = _d(meeting.get("way"))
        on_road = (minute < start and int(way.get("there") or 0) >= F.ON_THE_ROAD) or (
            minute >= end and int(way.get("back") or 0) >= F.ON_THE_ROAD)
        for npc in pair:
            found.setdefault(npc, Reserved("" if on_road else _s(meeting.get("at")),
                                           ON_THE_ROAD if on_road else INNOCENT[0], "", f"peace:{name}"))


def _taken_hours(simulation: Mapping[str, Any], npc_id: str, day: int) -> set[int]:
    """The hours of ``day`` another reservation already holds for ``npc_id``, a lesson's and the way to it among them."""
    from app.apps.rpg.rules.aspirations.lessons import hours_taken

    hours = hours_taken(simulation, npc_id, day)
    from app.apps.rpg.rules.undertakings.peace import meetings_of

    held = [step for row in live(simulation).values() for step in map(_d, _l(row.get("steps")))
            if npc_id in (_s(step.get("who")), _s(step.get("with"))) and _s(step.get("state")) == "planned"]
    for step in [*held, *(meeting for _, pair, meeting in meetings_of(simulation) if npc_id in pair)]:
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


@dataclass(frozen=True)
class _Free:
    """A person's free hours as planning reads them: the hours themselves, in the order tried (from the end of their
    work), and the hours their way may not fall in."""

    hours: frozenset[int]
    order: tuple[int, ...]
    unfree: frozenset[int]


def _free(simulation: Mapping[str, Any], npc_id: str) -> _Free:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.occupation import free_hours, work_of

    has_day = bool(routines.days_of(simulation).get(npc_id))
    free = set(free_hours(simulation, npc_id)) if has_day else {F.NO_SCHEDULE_HOUR}
    work = work_of(simulation, npc_id)
    ends = sorted(int(end) % 24 for _, end in (work.hours if work else ()))
    after = ends[-1] if ends else 0
    return _Free(frozenset(free), tuple(sorted(free, key=lambda hour: ((hour - after) % 24, hour))),
                 frozenset(set(range(24)) - free) if has_day else frozenset())  # no day: never kept from the way


def _ways(simulation: Mapping[str, Any], npc_id: str, place: str, hour: int, settlement: str, busy: set[int],
          unfree: frozenset[int]) -> dict[str, int] | None:
    """The way there and back for an hour at ``place``, or None when it is out of reach or falls in their work, a
    service or another step."""
    from app.apps.rpg.rules import meeting_places as M

    there = M.way(simulation, _place_at(simulation, npc_id, (hour - 1) % 24, settlement), place)
    back = M.way(simulation, place, _place_at(simulation, npc_id, (hour + 1) % 24, settlement))
    if there is None or back is None or there > F.MEETING_REACH or back > F.MEETING_REACH:
        return None
    if (there and (hour - 1) % 24 in busy | unfree) or (back and (hour + 1) % 24 in busy | unfree):
        return None
    return {"there": there, "back": back}


def _busy(simulation: Mapping[str, Any], npc_id: str, day: int) -> set[int]:
    return _taken_hours(simulation, npc_id, day) | _service_hours(simulation, npc_id, day)


def plan(simulation: Mapping[str, Any], npc_id: str, place: str, first_day: int, settlement: str
         ) -> dict[str, Any] | None:
    """When ``npc_id`` can be at ``place`` for an hour, from ``first_day`` on: ``{"from", "to", "way"}``, or None."""
    free = _free(simulation, npc_id)
    for day in range(first_day, first_day + PLAN_DAYS):
        busy = _busy(simulation, npc_id, day)
        for hour in free.order:
            if hour in busy:
                continue
            way = _ways(simulation, npc_id, place, hour, settlement, busy, free.unfree)
            if way is None:
                continue
            start = day * MINUTES_PER_DAY + hour * 60
            return {"from": start, "to": start + F.STEP_MINUTES, "way": way}
    return None


def _awake_at(simulation: Mapping[str, Any], places: list[str], minute: int) -> dict[str, int]:
    """How many are awake at each of ``places`` at ``minute``."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.scene import awake_at

    counts = {place: 0 for place in places}
    for npc, where in routines.whereabouts(simulation, minute).items():
        if where.location_id in counts and awake_at(simulation, npc, minute):
            counts[where.location_id] += 1
    return counts


def meetings(simulation: Mapping[str, Any], npc_id: str, other: str, places: list[str], first_day: int,
             settlement: str, *, theirs: str = "", opens: Callable[[str, int], bool] | None = None
             ) -> Iterator[dict[str, Any]]:
    """Each hour free for both, day by day and from the end of ``npc_id``'s work, with time to get there and back, at
    whichever of ``places`` in reach of both has fewest people awake then (ties by id): ``{"at", "from", "to",
    "way"}``. ``theirs`` is the other's settlement where it isn't the same, ``opens`` whether a place will do then."""
    one, two = _free(simulation, npc_id), _free(simulation, other)
    if not places:
        return
    for day in range(first_day, first_day + PLAN_DAYS):
        busy_one, busy_two = _busy(simulation, npc_id, day), _busy(simulation, other, day)
        for hour in one.order:
            if hour not in two.hours or hour in busy_one | busy_two:
                continue
            start = day * MINUTES_PER_DAY + hour * 60
            reached = {}
            for place in places:
                if opens is not None and not opens(place, start):
                    continue
                way = _ways(simulation, npc_id, place, hour, settlement, busy_one, one.unfree)
                back = _ways(simulation, other, place, hour, theirs or settlement, busy_two, two.unfree) if way else None
                if way is not None and back is not None:
                    reached[place] = {key: max(way[key], back[key]) for key in way}
            if reached:
                counts = _awake_at(simulation, list(reached), start + 30)
                place = min(reached, key=lambda place: (counts[place], place))
                yield {"at": place, "from": start, "to": start + F.STEP_MINUTES, "way": reached[place]}


def plan_meeting(simulation: Mapping[str, Any], npc_id: str, other: str, places: list[str], first_day: int,
                 settlement: str) -> dict[str, Any] | None:
    """The first of the hours the two have (``meetings``), or None."""
    return next(meetings(simulation, npc_id, other, places, first_day, settlement), None)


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


def _sellers(simulation: Mapping[str, Any], place: str, where: Mapping[str, Any], doers: set[str]) -> list[str]:
    """Who sells at ``place`` and is there: whoever sold a step its tool."""
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    return [npc for npc, here in sorted(where.items()) if npc in providers and npc not in doers
            and getattr(here, "location_id", "") == place][:1]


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
    from app.apps.rpg.rules.undertakings.settled_life import settled_lives

    undertaking = live(simulation).get(undertaking_id) or {}
    minute = int(step.get("to") or 0) - 1
    if _s(step.get("does")) == "recruit" and _s(step.get("with")) in settled_lives(simulation):
        return [StepTaken(undertaking_id=undertaking_id, step_id=_s(step.get("step")), state="failed", minute=minute)]
    where = routines.whereabouts(simulation, minute, since=min(since, minute))
    doers = [npc for npc in (_s(step.get("who")), _s(step.get("with"))) if npc]
    there = all(getattr(where.get(npc), "location_id", None) == _s(step.get("at")) for npc in doers)
    step_id = _s(step.get("step"))
    if there:
        seen = _noticed(simulation, undertaking_id, step, minute, where)
        if _s(step.get("does")) == "get_tool":  # whoever sold it them always knows of it (section 16)
            seen = sorted({*seen, *_sellers(simulation, _s(step.get("at")), where, set(doers))})
        hero_saw = routines.hero_location(simulation) == _s(step.get("at"))  # a sign, perhaps (section 8)
        done: list[StateChange] = [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="done",
                                             minute=minute, gave=gave(step, undertaking), seen_by=tuple(seen),
                                             hero_saw=hero_saw)]
        if hero_saw:
            from app.apps.rpg.rules.undertakings.finding import signs

            done += signs(simulation, undertaking_id, step, minute)
        if _s(step.get("does")) == "recruit" and _s(step.get("with")):
            done.append(MemberChanged(undertaking_id=undertaking_id, npc_id=_s(step.get("with")), role="partner",
                                      day=minute // MINUTES_PER_DAY))
        return done
    tries = int(step.get("tries") or 1)
    if tries >= 2:
        return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="failed", minute=minute)]
    settlement = _s(undertaking.get("settlement"))
    if _s(step.get("with")):
        again = plan_meeting(simulation, _s(step.get("who")), _s(step.get("with")), [_s(step.get("at"))],
                             minute // MINUTES_PER_DAY + 1, settlement)
    else:
        again = plan(simulation, _s(step.get("who")), _s(step.get("at")), minute // MINUTES_PER_DAY + 1, settlement)
    if again is None:
        return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="failed", minute=minute)]
    return [StepTaken(undertaking_id=undertaking_id, step_id=step_id, state="missed", minute=minute),
            StepPlanned(undertaking_id=undertaking_id, step={**dict(step), **again, "state": "planned",
                                                              "tries": tries + 1, "seen_by": [], "gave": {}})]


__all__ = ["HOURLY", "INNOCENT", "ON_THE_ROAD", "PLAN_DAYS", "Reserved", "due", "gave", "innocent", "live", "meetings",
           "plan", "plan_meeting", "reserved_at", "take"]
