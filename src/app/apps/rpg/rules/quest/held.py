"""A quest's time while a flood or a wildfire alone keeps the hero from it (docs/rpg/design/living-nature.md, 4.4).

The step a quest is at is **held** at a minute when it has ways open to this hero and each of them needs a place that is
cut off: one the hero could come to if it weren't for the roads the events have closed, and can't come to because of
them. The minutes of a turn in which it was held are taken off both of a quest's clocks (``QuestTimeHeld``): its own
deadline, which runs from when it was taken up, and its chapter's, from the chapter's start. It is asked by the truth,
from where the hero is when the turn ends; the journal's line (``held_line``) asks also what the hero knows. Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import QuestTimeHeld, StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.nature import land, roads
from app.apps.rpg.rules.nature.course import HEIGHT, events_of
from app.apps.rpg.rules.nature.known import believed, said

_RUNNING = frozenset({"active", "inactive"})  # the statuses a quest's time runs in (quest/progress.py)


@dataclass(frozen=True)
class _Road:
    """A road one way, as the hero could take it at a minute if there were no flood or fire: over the ground, where an
    event can close it, or not (a boat, the air)."""

    to: str
    route_id: str
    ground: bool


def _line_ways(simulation: Mapping[str, Any]) -> tuple[dict[str, set[str]], set[str]]:
    """The ways the world's lines run each route by, and those its cabs take anywhere."""
    from app.apps.rpg.rules.lines import lines_of

    by_route: dict[str, set[str]] = {}
    anywhere: set[str] = set()
    for line in lines_of(simulation):
        ways = {_s(way) for way in _l(line.get("ways"))}
        if not _l(line.get("legs")):
            anywhere |= ways
        for leg in _l(line.get("legs")):
            for edge in map(_d, _l(leg)):
                by_route.setdefault(_s(edge.get("route")) or _s(edge.get("route_id")), set()).update(ways)
    return by_route, anywhere


def _net(simulation: Mapping[str, Any], minute: int) -> dict[str, list[_Road]]:
    """Every road the hero can take at a minute, events left out, by the place it leaves from."""
    from app.apps.rpg.rules.ways import WALKING, road_open
    from app.apps.rpg.rules.word.travel import route_edges

    lines, anywhere = _line_ways(simulation)
    out: dict[str, list[_Road]] = {}
    for edge in route_edges(_d(_sections.world_model_of(simulation))):
        means = WALKING | lines.get(edge.route_id, set()) | anywhere
        if road_open(edge, simulation, minute, ways=frozenset(means), events=roads.LEFT_OUT):
            continue
        out.setdefault(edge.from_location, []).append(
            _Road(edge.to_location, edge.route_id, not set(edge.ways) & means - roads.GROUND_WAYS))
    return out


def _reached(net: Mapping[str, list[_Road]], starts: Iterable[str], shut: Iterable[str]) -> set[str]:
    closed = set(shut)
    reached = set(starts)
    ahead = list(reached)
    while ahead:
        for road in net.get(ahead.pop(), ()):
            if road.to not in reached and not (road.ground and road.route_id in closed):
                reached.add(road.to)
                ahead.append(road.to)
    return reached


def _stands_at(simulation: Mapping[str, Any], place: str) -> set[str]:
    """The places on the world's roads by which one is at ``place``: its own, its site's, its settlement's; for a spot
    on a road, both the road's ends."""
    from app.apps.rpg.rules.ecology import site_of

    spot = wayside_spot(place)
    if spot is not None:
        return set(spot.ends)
    return {place, site_of(simulation, place), land.settlement(simulation, place)} - {""}


# -- what a step needs ------------------------------------------------------------------------------------------------
def _person(condition: Mapping[str, Any]) -> str:
    """Whom a condition has the hero come to; "" for one that names nobody."""
    from app.apps.rpg.rules.quest.progress import ANYONE

    if any(condition.get(kind) for kind in ("give", "guise", "check")):
        return _s(condition.get("target"))
    named = _s(condition.get("talk") or condition.get("freed") or condition.get("companion")
               or condition.get("deliver_person"))
    return "" if named == ANYONE else named


def _places(simulation: Mapping[str, Any], quest: Mapping[str, Any], condition: Mapping[str, Any],
            people: Mapping[str, Any]) -> list[str]:
    """The places a condition can be met at, one of them enough; [] for one that needs none, or that holds already."""
    from app.apps.rpg.rules.intrigue.captives import unknown_place
    from app.apps.rpg.rules.quest.progress import _holds

    counts = {key: int(value) for key, value in _d(_d(quest.get("progress")).get("counts")).items()}
    if _holds(condition, simulation, (), counts):
        return []
    known = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    if condition.get("reach"):
        return [_s(condition["reach"])]
    if condition.get("defeat"):
        return [_s(place) for place in _l(quest.get("locations")) if _s(place) in known]
    who = _person(condition)
    if condition.get("check") and who in known:
        return [who]
    if not who or who in unknown_place(simulation):
        return []
    at = people.get(who)
    return [at.location_id] if at is not None and at.location_id else []


def _step(quest: Mapping[str, Any]) -> dict[str, Any]:
    """The step a quest's time runs on; {} for one that has none, or whose time can't run out."""
    steps = [_d(step) for step in _l(quest.get("steps"))]
    stage = int(_d(quest.get("progress")).get("stage") or 0)
    if quest.get("status") not in _RUNNING or stage >= len(steps) or quest.get("accepted_at_minute") is None:
        return {}
    dated = quest.get("deadline_hours") or (quest.get("story") is True
                                            and any(step.get("deadline_hours") for step in steps))
    return steps[stage] if dated else {}


def _needed(simulation: Mapping[str, Any], quest: Mapping[str, Any], people: Mapping[str, Any]
            ) -> list[list[set[str]]]:
    """For each way of a quest's step open to this hero, each thing it needs as the places it can be done at. [] when
    some way needs no place, since nothing can hold that step."""
    from app.apps.rpg.rules.quest.progress import hero_ways

    step = _step(quest)
    out = []
    for _, conditions, _told in hero_ways(simulation, step) if step else ():
        needs = [set().union(*(_stands_at(simulation, place) for place in at)) for condition in conditions
                 if (at := _places(simulation, quest, condition, people))]
        if not needs:
            return []
        out.append(needs)
    return out


def _held(ways: list[list[set[str]]], free: set[str], reached: set[str]) -> bool:
    """Whether each way needs something that can be come to without the events' closures and can't be with them."""
    return bool(ways) and all(any(places & free and not places & reached for places in way) for way in ways)


# -- the turn's minutes ------------------------------------------------------------------------------------------------
def _dated(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [quest for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))) if _step(quest)]


def _segments(simulation: Mapping[str, Any], since: int, now: int) -> list[tuple[int, int]]:
    """The turn's time cut where an event closes or opens roads, and only its pieces with a road closed."""
    turns = {since, now}
    for event in events_of(simulation):
        for row in _l(event.get("taken")):
            if _l(row.get("roads")):
                turns |= {minute for minute in (int(row["from"]), int(event["after_from"])) if since < minute < now}
    cuts = sorted(turns)
    return [(start, end) for start, end in zip(cuts, cuts[1:], strict=False) if roads.closed(simulation, start)]


def time_held(simulation: Mapping[str, Any], *, since: int) -> list[StateChange]:
    """What the turn's minutes, from ``since`` to now, take off the clocks of the quests a flood or a fire held."""
    now = routines.clock(simulation)
    pieces = _segments(simulation, since, now) if since < now and events_of(simulation) else []
    quests = _dated(simulation) if pieces else []
    if not quests:
        return []
    here = _stands_at(simulation, routines.hero_location(simulation))
    people = routines.whereabouts(simulation, now)
    needed = [(quest, ways) for quest in quests if (ways := _needed(simulation, quest, people))]
    held = [[0, 0] for _ in needed]
    for start, end in pieces if needed else ():
        net = _net(simulation, start)
        free, reached = _reached(net, here, ()), _reached(net, here, roads.closed(simulation, start))
        for sums, (quest, ways) in zip(held, needed, strict=True):
            if _held(ways, free, reached):
                accepted = int(quest["accepted_at_minute"])
                sums[0] += max(0, end - max(start, accepted))
                sums[1] += max(0, end - max(start, int(quest.get("chapter_started_at_minute", accepted))))
    return [QuestTimeHeld(quest_id=_s(quest.get("quest_id") or quest.get("id")), minutes=whole, chapter_minutes=chapter)
            for (quest, _), (whole, chapter) in zip(needed, held, strict=True) if whole or chapter]


# -- the journal's line ------------------------------------------------------------------------------------------------
def held_line(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Why a quest's time doesn't run, as its journal says it; "" while it runs, and for a closure the hero knows
    nothing of."""
    now = routines.clock(simulation)
    known = roads.closed(simulation, now, events=roads.KNOWN)
    if not known or not _step(quest) or not roads.closed(simulation, now):
        return ""
    ways = _needed(simulation, quest, routines.whereabouts(simulation, now))
    if not ways:
        return ""
    here, net = _stands_at(simulation, routines.hero_location(simulation)), _net(simulation, now)
    free = _reached(net, here, ())
    if not _held(ways, free, _reached(net, here, roads.closed(simulation, now))):
        return ""
    told = [event for event in believed(simulation, now) if event.stage == HEIGHT and event.event_id in known.values()]
    if not told or not _held(ways, free, _reached(net, here, known)):
        return ""
    alone = [event for event in told if _held(ways, free, _reached(
        net, here, [road for road, event_id in known.items() if event_id == event.event_id]))]
    event = (alone or told)[0]
    place = next((place for place, stands in event.places.items() if stands == HEIGHT), event.origin)
    return f"Its time doesn't run while {said(simulation, event.kind, HEIGHT, place)}."


__all__ = ["held_line", "time_held"]
