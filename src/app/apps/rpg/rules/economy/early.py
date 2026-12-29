"""A counter that shuts early for want of coin (docs/rpg/design/life-stories-next.md, section 2, "Something at stake";
Q-1017). Pure.

A shopkeeper could be short of coin for a year and lose nothing by it. So once someone who keeps a counter has been
short for ``SHORT_DAYS`` days, their counter shuts ``EARLIER`` hours sooner every day until the shortage is over,
though it is never open fewer than ``LEAST_OPEN`` hours. Nothing is kept of it: it is read from the open trouble each
time their day is (``routines.days_of``), so it ends the day the trouble does. The hours lost are hours of work, and
they spend them at home. From the first of them until the counter opens again nothing is sold there, though its keeper
may spend the evening or sleep in the same place. A bed the hero has paid for stays theirs (``rules/rest.py`` reads
what was paid, not who is there), and a counter never shuts for good.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.health.sick import off_work
from app.apps.rpg.rules.homes import moved_to
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.occupation import handed_from, jobs_of
from app.apps.rpg.rules.routines import HOME, step_at, steps_from_hours, usual_days

SHORT_DAYS = 30  # how long a keeper goes on as before
EARLIER = 2  # hours a day
LEAST_OPEN = 4  # hours a day it is open whatever happens


def _counter(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The place someone keeps a counter at now: the stall they opened, the counter handed on to them, or the one the
    world gave them unless they have moved away from it or taken other work; ``""`` for none."""
    from app.apps.rpg.rules.occupation import trades_from

    world = _d(_sections.world_model_of(simulation))
    job = _d(jobs_of(simulation).get(npc_id))
    if job:
        place = _s(job.get("where")) if _s(job.get("what")) == "stall" or handed_from(simulation, npc_id) else ""
    else:
        place = trades_from(world, npc_id)
    home = moved_to(simulation, npc_id)
    return "" if home and place and settlement_of(world, place) != home else place


def closing(simulation: Mapping[str, Any], days: Mapping[str, Sequence[Any]] | None = None, only: str = ""
            ) -> dict[str, dict[str, str]]:
    """Who shuts early today: ``{npc: {"place", "trouble"}}``, the counter's place and the shortage it is for. One whose
    day has no hour to spare isn't among them. ``days`` are ``routines.usual_days``, when the caller has them.
    With ``only``, that person's alone."""
    rows = [row for row in map(_d, _d(_d(_sections.undertakings_of(simulation)).get("troubles")).values())
            if row.get("state") == "open" and row.get("kind") == "short" and only in ("", _s(row.get("who")))]
    if not rows:
        return {}
    today, found = K.today(simulation), {}
    for row in sorted(rows, key=lambda one: _s(one.get("id"))):
        npc_id = _s(row.get("who"))
        if npc_id in found or today - int(row.get("since") or 0) < SHORT_DAYS or not K.alive(simulation, npc_id):
            continue
        place = _counter(simulation, npc_id)
        if not place:
            continue
        days = usual_days(simulation) if days is None else days
        if cut(days.get(npc_id) or [], place):
            found[npc_id] = {"place": place, "trouble": _s(row.get("id"))}
    return found


def _slots(schedule: Sequence[Any]) -> list[dict[str, Any]]:
    return [step_at(list(schedule), hour * 60) for hour in range(24)]


def _opened(slots: Sequence[Mapping[str, Any]], place: str) -> list[bool]:
    """Which hours a counter at ``place`` is kept: those its keeper works there, or, when their day marks none as work,
    all they are awake there. (A keeper often spends the evening, and sleeps, where their counter is.)"""
    there = [_s(slot.get("location_id")) == place and _s(slot.get("state")) != "asleep" for slot in slots]
    work = [here and _s(slot.get("kind")) == "work" for here, slot in zip(there, slots)]
    return work if any(work) else there


def _shut_for(opened: Sequence[bool], hour: int) -> int:
    """How many hours it is shut once ``hour`` is over."""
    return next((n for n in range(24) if opened[(hour + 1 + n) % 24]), 24)


def cut(schedule: Sequence[Any], place: str) -> list[int]:
    """The hours of the day (0 to 23) a counter at ``place`` is shut that its keeper's day would have it open, the last
    first: the ones before it shuts for the longest time, which is its night."""
    opened = _opened(_slots(schedule), place)
    count = min(EARLIER, sum(opened) - LEAST_OPEN)
    if count <= 0:
        return []
    last = max((hour for hour in range(24) if opened[hour]), key=lambda hour: (_shut_for(opened, hour), hour))
    return [hour for hour in ((last - n) % 24 for n in range(24)) if opened[hour]][:count]


def night(schedule: Sequence[Any], place: str) -> tuple[int, int] | None:
    """When a counter that shuts early shuts, and when it opens again; ``None`` when it has no hour to spare. A keeper's
    rest by day is no part of it: they sell then as they always did."""
    gone = cut(schedule, place)
    if not gone:
        return None
    return gone[-1], (gone[0] + 1 + _shut_for(_opened(_slots(schedule), place), gone[0])) % 24


def shortened(schedule: Sequence[Any], place: str) -> list[Any]:
    """A keeper's day with those hours at home, but for an hour of duty, which isn't given up for a shut counter."""
    gone = cut(schedule, place)
    if not gone:
        return list(schedule)
    home = {"location_id": HOME, "activity": "at home", "state": "awake", "kind": "home"}
    slots = [dict(home) if hour in gone and _s(slot.get("kind")) != "duty" else slot
             for hour, slot in enumerate(_slots(schedule))]
    return [step for step in steps_from_hours(slots) if _s(step.get("location_id"))]  # an hour the day says nothing of stays so


def shut_now(simulation: Mapping[str, Any]) -> dict[str, int]:
    """Who has shut their counter for the night, among those who shut early, and the hour each opens it again. Nothing
    is sold there until then, whoever is about."""
    from app.apps.rpg.rules.routines import clock

    rows = closing(simulation)
    days = usual_days(simulation) if rows else {}
    hour, found = clock(simulation) // 60 % 24, {}
    for npc_id, row in rows.items():
        shuts, opens = night(days.get(npc_id) or [], row["place"]) or (0, 0)
        if (hour - shuts) % 24 < ((opens - shuts) % 24 or 24):
            found[npc_id] = opens
    return found


def kept_from_it(simulation: Mapping[str, Any], keeper: str) -> bool:
    """Whether a keeper is ill in bed or held, so that their day doesn't say when they are at the counter next."""
    return keeper in captives.held(simulation) or keeper in off_work(simulation, K.today(simulation))


def told(simulation: Mapping[str, Any], who: str, place: str = "") -> str:
    """What somebody hears who would trade at a counter that has shut early, and when it opens again: the counter that
    is ``who``'s, or that they keep for another, at ``place`` when one is given. ``""`` when it isn't shut for this, or
    is closed for something else, or its keeper is ill or held, so that nobody can say when it opens."""
    from app.apps.rpg.rules.consequences import closed_providers
    from app.apps.rpg.rules.occupation import handed

    shut = shut_now(simulation)
    if not shut or not who:
        return ""
    world = _d(_sections.world_model_of(simulation))
    for provider_id, provider in _d(world.get("providers")).items():
        keeper = handed(simulation, provider_id) or provider_id
        if keeper not in shut or who not in (provider_id, keeper) or (
                place and _s(_d(provider).get("location_id")) != place):
            continue
        if provider_id in closed_providers(simulation) or kept_from_it(simulation, keeper):
            return ""
        name = _s(_d(_d(world.get("npcs")).get(keeper)).get("name")) or _s(_d(provider).get("provider_name"))
        return f"{name} shuts early these days, and sells nothing now: they open again at {shut[keeper]:02d}:00."
    return ""


__all__ = ["EARLIER", "LEAST_OPEN", "SHORT_DAYS", "closing", "cut", "kept_from_it", "night", "shortened", "shut_now", "told"]
