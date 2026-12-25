"""One leg of a journey: the hours, the fuel, the nights, who comes along and what is met."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    LocationChanged, PresenceChanged, StateChange, TimeAdvanced, TurnCounted,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.player.progression import DISCOVERY_XP
from app.apps.rpg.rules.nature.roads import GROUND_WAYS, SLOW, slow as slow_roads
from app.apps.rpg.rules.quest.arrival import arrival_changes
from app.apps.rpg.session.turn.world_tick import clock_minute
from app.apps.rpg.world.map_wayside import STEPS, wayside_id, wayside_spot
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import place_name as _place_name

from .travel_means import (
    _assignment, _fill_here, _means, _route, _took, Choice, DEFAULT, marching_minutes, MINUTES_PER_TICK,
    TravelResolution, walk, Walked,
)


def _listed(assignment: Any, rows: list[str]) -> str:
    names = [assignment.names.get(row, row).casefold() for row in rows]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _leg(document: Mapping[str, Any], counted: TurnCounted | None, current: str, target: str, *, turn_key: str,
         segment: str, gone: int = 0, edge: Any = None, choice: Choice = DEFAULT,
         door: tuple[str, str] | None = None, stop_at: int | None = None) -> TravelResolution:
    """One road, from ``current`` to the neighbouring ``target``: the waterskin filled where water is free, the road
    walked (``walk``: meals, camps), and its changes (the turn counted, when ``counted`` is given) and what the hero
    sees there; or, when the body can go no further, a stop on the road (``stopped``, at the ``wayside_id`` spot as
    far along as the hero came). From a spot on the road, the rest of the way to one of its ends. ``gone``: the
    minutes the turn's earlier roads took (the clock moves only at the turn's world tick). ``door``, on the journey's
    last road: how the hero said they go in, and where they end if whoever keeps the place turns them away."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.assignment import HERO, assign
    from app.apps.rpg.rules.intrigue.doors import at_the_door
    from app.apps.rpg.rules.ways import indoors

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    name = _s(_d(locations.get(target)).get("name")) or target
    # Rides wait at a building's or a site's door and rejoin when the party moves on from there (section 5).
    inside = indoors(world, current) or indoors(world, target)
    rejoined = [] if inside else _rejoined(simulation, current)
    if rejoined:
        document = reduce(dict(document), rejoined)[0]
        simulation = _d(_sections.simulation_state_of(document))
    assignment = (assign(simulation, walk=True, rows=[]) if inside else _assignment(simulation, current, choice))
    let_in_lines: list[str] = []
    spot = wayside_spot(current)
    # the road walked, as its far end (``start_end``) and the share of it behind the hero (``start``)
    start_end, start = current, 0.0
    if spot is not None:
        start_end = spot.ends[1] if target == spot.ends[0] else spot.ends[0]
        start = spot.along if start_end == spot.ends[0] else 1 - spot.along
    now = clock_minute(document) + gone  # who is there when the hero arrives, the day gone on by the road's time
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.ways import edge_minutes

    # The road taken (travel-modes.md, section 5): the edge's own route, timed by the one formula at the minute the
    # hero sets out: the time pace, the road's sky (its own region, else its destination's: Q-296) through its ground
    # and going, and the slowest carrier held.
    route = _route(world, start_end, target,
                   edge.route_id if edge is not None else spot.route if spot is not None else "")
    route_id = edge.route_id if edge is not None else _route_id(route)
    under = weather.Under(place=target, region=weather.road_region(simulation, route, target),
                          sheltered=assignment.sheltered(HERO))
    means = _means(simulation, assignment)
    way = _way_for(edge, means) if edge is not None else _walking_way(route)
    crossing = bool(choice.cross) and choice.cross == route_id
    road, going = edge_minutes(simulation, route, target, now, way=way, means_k=means.pace_on(way),
                               protects=means.protects, events=choice.events, crossing=crossing)
    left = slow_roads(simulation, now, events=choice.events).get(route_id, "") if way in GROUND_WAYS else ""
    paced = _calm_minutes(simulation, route, means.pace_on(way)) * (SLOW if crossing or left else 1)
    filled = _fill_here(document, current)
    # a spot's share of the road is its share of the road's march (``along`` is measured so, where the hero stops)
    march = marching_minutes(road) if spot is None else max(1, round(marching_minutes(road) * (1 - start)))
    driven = _drive(reduce(dict(document), filled)[0] if filled else document, assignment, choice, route=route,
                    edge=edge, way=way, start=start, march=march, now=now, turn_key=turn_key, segment=segment,
                    under=under, road=(start_end, target), route_id=route_id, current=current, goal=name,
                    stop_at=stop_at)
    walked = driven.walked
    minutes = walked.minutes
    body = [*rejoined, *filled, *walked.changes, *_nights(assignment, walked, driven.dropped)]
    ride_lines = [*([assignment.speaks()] if assignment.used else []), *driven.lines]
    passing = TimeAdvanced(ticks=max(1, math.ceil(minutes / MINUTES_PER_TICK)), minutes=minutes)
    if driven.halted:  # a ride ran dry and no one is left to go on with another: the journey stops there
        here = wayside_id(start_end, target, driven.along, route_id)
        names = sorted((start_end, target))
        first, second = (_s(_d(locations.get(end)).get("name")) or end for end in names)
        changes = [*([counted] if counted is not None else []), *body,
                   LocationChanged(location_id=here, location_name=f"The road between {first} and {second}"),
                   PresenceChanged(location_id=here, present_npc_ids=()), passing]
        return TravelResolution(changes, [*ride_lines, *_road_lines(walked.camps, walked.used)], minutes=minutes, destination=here,
                                target=target, critical_at=walked.critical_at, ride_lines=ride_lines, halted=True)
    if walked.stopped or walked.ill:
        return _stopped(document, counted, body, passing, walked, current, (start_end, target), driven.along, name,
                        route_id)
    if walked.died:
        return TravelResolution([*([counted] if counted is not None else []), *body, passing],
                                [f"On the road to {name} you have nothing left to eat or drink."], minutes=minutes,
                                died=walked.died, target=target, critical_at=walked.critical_at)
    simulation = _d(_sections.simulation_state_of(reduce(dict(document), body)[0]))  # the hero as they arrive
    if door is not None and (looked := at_the_door(simulation, target, entering=door[0], minute=now + minutes,
                                                   since=now)) is not None:
        if not looked.opened:  # before anything an arrival gives (stealth-and-intrigue.md, 4)
            return _turned_away(simulation, looked, [*([counted] if counted is not None else []), *body], passing,
                                target, door[1], now + minutes, walked, ride_lines)
        body = [*body, *looked.changes]
        let_in_lines = looked.lines
        simulation = _d(_sections.simulation_state_of(reduce(dict(document), body)[0]))
    present = routines.present_at(simulation, target, now + minutes, since=now)
    first_visit = target not in routines.visited(simulation)  # a first visit to a named place earns experience
    quests, quest_lines = arrival_changes(simulation, target, discovery_xp=DISCOVERY_XP if first_visit else 0)
    changes: list[StateChange] = [
        *([counted] if counted is not None else []),
        *body,
        LocationChanged(location_id=target, location_name=name),
        PresenceChanged(location_id=target, present_npc_ids=tuple(present)),
        passing,
        *quests,
    ]
    waiting, wait_lines = _wait_at_door(simulation, start_end, target)
    changes += waiting
    ride_lines += wait_lines
    changes += _fill_here(reduce(dict(document), changes)[0], target)
    caught = _rain_on_the_road(reduce(dict(document), changes)[0], under, now, minutes)
    changes += caught
    from app.apps.rpg.rules.economy.laws import hero_customs

    customs, customs_lines = hero_customs(simulation, start_end, target,  # a region's border (world-economy.md, 12)
                                          turn_key=f"{turn_key}:{segment}")
    changes += customs
    # The place's own description reaches the narrator with the scene (runtime_state.current_scene).
    verb = _verb(assignment)
    lines = [f"You {verb} to {name}; the road takes {_took(minutes)}.", *ride_lines]
    if left and not crossing:
        lines.append(f"What the {'flood' if left.startswith('flood') else 'fire'} left on the road makes it slow going: "
                     "it takes twice as long as usual.")
    lines += _going_lines(going, paced, road)
    lines += ["You catch the rain in your waterskin on the way."] if caught else []
    lines += _road_lines(walked.camps, walked.used)
    lines += [*customs_lines, *let_in_lines]
    lines += routines.who_is_here(simulation, present, now + minutes, since=now, hero_at=target)
    from app.apps.rpg.rules.population import crowd_line

    from app.apps.rpg.rules.politics.told import soldiers_here

    lines += [*crowd_line(simulation, target, now + minutes), *soldiers_here(simulation, target)]
    return TravelResolution(changes, [*lines, *quest_lines], minutes=minutes, destination=target,
                            quest_lines=quest_lines, target=target, critical_at=walked.critical_at,
                            ride_lines=ride_lines, verb=verb, camps=walked.camps, used=dict(walked.used), toll_lines=customs_lines)


@dataclass(frozen=True)
class _Driven:
    walked: Walked
    along: float  # the share of the whole road behind the party where it stopped
    lines: list[str] = field(default_factory=list)
    halted: bool = False
    dropped: tuple[tuple[str, int], ...] = ()  # each ride left on the way, and the camps it shared before it was left


def _fuel_used(simulation: Mapping[str, Any], assignment: Any, minutes: int) -> list[StateChange]:
    """Each powered ride operated for ``minutes`` burns its fuel (section 8)."""
    from app.apps.rpg.foundation.state.changes import RideFuelUsed
    from app.apps.rpg.rules.rides import burned, ride_rows

    rows = {_s(row.get("item_id")): row for row in ride_rows(simulation)}
    changes: list[StateChange] = []
    for row in assignment.operated:
        ride = assignment.figures.get(row) or {}
        if _s(ride.get("upkeep")) == "fuel" and row in rows and minutes > 0:
            units, used = burned(rows[row], ride, minutes)
            changes.append(RideFuelUsed(item_id=row, fuel_units=units, fuel_minutes_used=used))
    return changes


def _drive(document: Mapping[str, Any], assignment: Any, choice: Choice, *, route: Mapping[str, Any], edge: Any,
           way: str, start: float, march: int, now: int, turn_key: str, segment: str, under: Any,
           road: tuple[str, str], route_id: str, current: str, goal: str, stop_at: int | None = None) -> _Driven:
    """The road's ``march`` minutes by the party's means (sections 7 and 8): walked as ``walk`` does, each body at its
    own activity, and each powered ride burning fuel by the minutes it is operated. A tank that empties on the way, or
    a wagon or vehicle that breaks down (phase 3, Q-339), splits the road there: the ride is parked at the wayside
    spot at that share (passed, not arrived at; a broken one marked ``broken``), the assignment is made again without
    it, and the party goes on in the same turn, the rides still operated checked again for the rest of the road; with
    no one left to operate a ride that would be left, it stops there."""
    from app.apps.rpg.foundation.state.changes import RideMarked, RideMoved
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.assignment import HERO
    from app.apps.rpg.rules.rides import BROKEN, fuel_left, ride_rows
    from app.apps.rpg.rules.ways import edge_minutes

    pieces: list[Walked] = []
    lines: list[str] = []
    dropped: list[tuple[str, int]] = []
    doc, means_now, at, here_share, left_march, piece = document, assignment, now, start, march, segment
    while True:
        simulation = _d(_sections.simulation_state_of(doc))
        rows = {_s(row.get("item_id")): row for row in ride_rows(simulation)}
        dry = sorted((fuel_left(rows[row], means_now.figures.get(row) or {}), row) for row in means_now.operated
                     if row in rows and fuel_left(rows[row], means_now.figures.get(row) or {}) >= 0)
        stops = [(when, row, False) for when, row in dry]
        stops += [(when, row, True) for when, row in _breakdowns(means_now, left_march, turn_key=turn_key,
                                                                  segment=piece)]
        stop_in, stop_row, broke = min(stops) if stops else (left_march + 1, "", False)
        first_march = min(left_march, max(1, stop_in))
        walked = walk(doc, march=first_march, now=at, turn_key=turn_key, segment=piece, under=under,
                      activity=means_now.activity(HERO), member_activities=means_now.activities(), stop_at=stop_at)
        fuel = _fuel_used(simulation, means_now, walked.marched)
        if stop_in >= left_march or walked.stopped or walked.ill or walked.died or walked.marched < first_march:
            pieces.append(replace(walked, changes=[*walked.changes, *fuel]))
            return _Driven(_joined(pieces), here_share + (1 - here_share) * walked.marched / max(1, left_march), lines,
                           dropped=tuple(dropped))
        along = here_share + (1 - here_share) * first_march / max(1, left_march)
        spot = wayside_id(*road, along, route_id)
        name = means_now.names.get(stop_row, stop_row).casefold()
        parked = [RideMoved(item_id=stop_row, place="parked", place_id=spot),
                  *([RideMarked(item_id=stop_row, marks={BROKEN: True})] if broke else [])]
        pieces.append(replace(walked, changes=[*walked.changes, *fuel, *parked]))
        stopped = "breaks down" if broke else "runs dry"
        said = len(lines)
        mend = "Someone in a town who does repairs could mend it and have it brought in."
        lines += [f"The {name} {stopped} on the road to {goal}; you leave it there.",
                  *([mend] if broke and mend not in lines else [])]  # said once for a road's breakdowns
        doc = reduce(dict(doc), pieces[-1].changes)[0]
        on = _d(_sections.simulation_state_of(doc))
        again = _assignment(on, current, Choice(walk=choice.walk))
        if again.left:  # a ride no one is left to operate: the party stops at the spot, to be asked there
            lines.append(f"No one is left to drive the {_listed(again, list(again.left))}: you stop there.")
            return _Driven(_joined(pieces), along, lines, halted=True, dropped=tuple(dropped))
        dropped.append((stop_row, sum(len(done.camp_at) for done in pieces)))
        means = _means(on, again)
        way_on = _way_for(edge, means) if edge is not None else way
        at += walked.minutes
        minutes, _ = edge_minutes(on, route, road[1], at, way=way_on, means_k=means.pace_on(way_on),
                                  protects=means.protects, events=choice.events, crossing=choice.cross == route_id)
        lines[said] = f"The {name} {stopped} on the road to {goal}; you leave it there and " \
                      f"{'walk on' if not again.operated else 'go on'}."
        left_march = max(1, round(marching_minutes(minutes) * (1 - along)))
        under = replace(under, sheltered=again.sheltered(HERO))
        means_now, here_share, piece = again, along, f"{piece}:on"


def _joined(pieces: list[Walked]) -> Walked:
    """The walks of one road, split where rides were left, as one."""
    first, *rest = pieces
    changes, minutes, camps = list(first.changes), first.minutes, first.camps
    used, critical, marched, camp_at = dict(first.used), dict(first.critical_at), first.marched, list(first.camp_at)
    for done in rest:
        for key, count in done.used.items():
            used[key] = used.get(key, 0) + count
        for need, when in done.critical_at.items():
            critical.setdefault(need, minutes + when)
        changes += done.changes
        minutes, camps, marched = minutes + done.minutes, camps + done.camps, marched + done.marched
        camp_at += done.camp_at
    last = pieces[-1]
    return Walked(changes, minutes, camps, last.died, used, critical, stopped=last.stopped, marched=marched,
                  camp_at=tuple(camp_at), ill=last.ill)


def _breakdowns(assignment: Any, march: int, *, turn_key: str, segment: str) -> list[tuple[int, str]]:
    """The operated rides that break down on this road (phase 3, Q-339) and the minute each does: its ``breakdown``
    per mille for ten operated hours, for the road's ``march`` (roll ``breakdown|<item>|<turn>|<road>``, in
    millionths so a short road keeps its share), and where on the road by a second roll."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.rides import BREAKDOWN_HOURS

    found = []
    for row in sorted(assignment.operated):
        per_mille = int((assignment.figures.get(row) or {}).get("breakdown") or 0)
        chance = per_mille * march * 1000 // (BREAKDOWN_HOURS * 60)  # in millionths
        key = f"breakdown|{row}|{turn_key}|{segment}"
        if chance > 0 and deterministic_roll(key, 1, 1_000_000) <= chance:
            found.append((deterministic_roll(f"{key}|where", 1, max(1, march - 1)), row))
    return found


def _nights(assignment: Any, walked: Walked, dropped: Sequence[tuple[str, int]] = ()) -> list[StateChange]:
    """The night ledger (section 9): each ride with the party noted ``road`` for each night camped on the way; a ride
    left on the way (``dropped``: each and the camps before it was left) only for the nights it was still along."""
    from app.apps.rpg.foundation.state.changes import RideNightsNoted
    from app.apps.rpg.rules.economy.carrying import ROAD

    left = dict(dropped)
    changes: list[StateChange] = []
    for row in assignment.used:
        camps = walked.camp_at[:left[row]] if row in left else walked.camp_at
        if camps:
            changes.append(RideNightsNoted(item_id=row, nights={str(_night_day(minute)): ROAD for minute in camps}))
    return changes


def _night_day(minute: int) -> int:
    """The campaign day a night belongs to: the day it began on (a night begun before dawn, the day before)."""
    return (minute - 6 * 60) // 1440


def _verb(assignment: Any) -> str:
    """How the hero went (section 13): riding a mount, driving a wagon or vehicle, carried, or on foot: said, for a
    ninety-minute walk told only as "you travel" was narrated as a long ride."""
    from app.apps.rpg.rules.assignment import HERO

    seat = assignment.seat_of(HERO)
    if seat.how != "operate":
        return "travel" if seat.ride else "walk"
    return "ride" if assignment.role(seat.ride) == "mount" else "drive"


def _way_for(edge: Any, means: Any) -> str:
    """The way an edge is taken by ``means`` (the search's own choice: ``travel_search.edge_time``)."""
    from app.apps.rpg.rules.ways import WALKABLE

    means = means.at(edge)
    return next((way for way in (*WALKABLE, *edge.ways) if way in edge.ways and way in means.ways), edge.ways[0])


def _rejoined(simulation: Mapping[str, Any], current: str) -> list[StateChange]:
    """The rides waiting at ``current`` rejoin the party as it moves on from there (section 5), asking no money."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.rules.rides import WAITING, place_of, ride_rows

    return [RideMoved(item_id=_s(row.get("item_id")), place="with_party") for row in ride_rows(simulation)
            if place_of(row) == (WAITING, current)]


def _brought_round(simulation: Mapping[str, Any], done: Sequence[StateChange], inside: str, step: str) -> list[StateChange]:
    """The rides this journey left at a door, with the party again as it comes out of the building at ``step``: the
    Vesper playthrough's e-bike was left behind at the way in, on a ride that only went through."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.rules.rides import WAITING, place_of, ride_rows
    from app.apps.rpg.rules.ways import indoors

    world = _d(_sections.world_model_of(simulation))
    if not indoors(world, inside) or indoors(world, step):
        return []
    left = {(change.item_id, change.place_id) for change in done if isinstance(change, RideMoved) and change.place == WAITING}
    return [RideMoved(item_id=_s(row.get("item_id")), place="with_party") for row in ride_rows(simulation)
            if place_of(row)[0] == WAITING and (_s(row.get("item_id")), place_of(row)[1]) in left]


def _wait_at_door(simulation: Mapping[str, Any], outside: str, inside: str) -> tuple[list[StateChange], list[str]]:
    """Going into a building or a site's room from outside, the rides with the party wait at the door (section 5),
    without asking: their place ``waiting`` at the outer end."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.rules.rides import rides_with_party
    from app.apps.rpg.rules.ways import indoors

    world = _d(_sections.world_model_of(simulation))
    if not indoors(world, inside) or indoors(world, outside) or wayside_spot(outside) is not None:
        return [], []
    rows = rides_with_party(simulation)
    if not rows:
        return [], []
    names = [(_s(row.get("name")) or "ride").casefold() for row in rows]
    said = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    place = _s(_d(_d(world.get("locations")).get(outside)).get("name")) or outside
    return ([RideMoved(item_id=_s(row.get("item_id")), place="waiting", place_id=outside) for row in rows],
            [f"Your {said} wait{'s' if len(rows) == 1 else ''} at {place}."])


def _route_id(route: Mapping[str, Any]) -> str:
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    return route_id_of(route) if route else ""


def _walking_way(route: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.ways import walking_way

    return walking_way(route) or "road"


def _calm_minutes(simulation: Mapping[str, Any], route: Mapping[str, Any], means_k: int) -> int:
    """A road's minutes by the one formula with no weather: what the weather's line compares against."""
    from app.apps.rpg.rules.places.standing import road_minutes
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.ways import K, half_up, minutes_of

    base = road_minutes(simulation, _route_id(route), minutes_of(route)) if minutes_of(route) > 0 else 0
    return max(1, half_up(base * amount(simulation, "time_pace") * means_k, 100 * K)) if base else 0


def _turned_away(simulation: Mapping[str, Any], looked: Any, body: list[StateChange], passing: TimeAdvanced, target: str,
                 back: str, minute: int, walked: Walked, ride_lines: list[str]) -> TravelResolution:
    """Refused at the door they were dressed for (stealth-and-intrigue.md, 4): the road's time gone, the looks kept,
    the hero back at ``back``, and never at the place: it counts as no visit."""
    from app.apps.rpg.rules.crime.trespass import entry
    from app.apps.rpg.session.turn.travel_cards import entry_cards

    stored = routines.hero_location(simulation)
    present = () if wayside_spot(back) is not None else tuple(routines.present_at(simulation, back, minute))
    moved: list[StateChange] = [] if back == stored else [
        LocationChanged(location_id=back, location_name=_place_name(simulation, back))]
    asks = entry(simulation, target, arrives=minute, dressed=False) if looked.empty else None
    lines = [*looked.lines, *ride_lines, *_road_lines(walked.camps, walked.used)]
    return TravelResolution([*body, *looked.changes, *moved, PresenceChanged(location_id=back, present_npc_ids=present),
                             passing], lines, minutes=walked.minutes, destination=back, target=target, turned_away=True,
                            critical_at=walked.critical_at, ride_lines=ride_lines,
                            choices=entry_cards(target, asks.name) if asks is not None and asks.ask else ())


def _stopped(document: Mapping[str, Any], counted: TurnCounted | None, body: list[StateChange], passing: TimeAdvanced,
             walked: Walked, current: str, road: tuple[str, str], along: float, goal: str,
             route_id: str = "") -> TravelResolution:
    """A leg the body could go no further on (owner, 2026-12-08: a journey never kills): the hero stops ``along`` the
    ``road`` (its ends, from the one walked from), at its ``wayside_id`` spot, where no one is; a stop in the first
    fortieth of a road from a place is at that place (``wayside_id`` rounds to the nearest twentieth); one in its last
    is at the spot short of the end (the hero has not arrived)."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import survival

    here = (current if wayside_spot(current) is None and round(along * STEPS) <= 0
            else wayside_id(*road, along, route_id))
    moved: list[StateChange] = []
    if here != current:
        names = sorted(road)
        places = _d(_d(_sections.world_model_of(_d(_sections.simulation_state_of(document)))).get("locations"))
        first, second = (_s(_d(places.get(end)).get("name")) or end for end in names)
        moved = [LocationChanged(location_id=here, location_name=f"The road between {first} and {second}"),
                 PresenceChanged(location_id=here, present_npc_ids=())]
    changes = [*([counted] if counted is not None else []), *body, *moved, passing]
    if walked.ill and not walked.stopped:  # why is the illness's own line to say (rules/health/day.py)
        return TravelResolution(changes, [f"You set out for {goal}, and stop on the road, {_took(walked.minutes)} on.",
                                          *_road_lines(walked.camps, walked.used)], minutes=walked.minutes, destination=here,
                                target=road[1], critical_at=walked.critical_at, ill=True)
    stages = survival.stages(_d(_sections.simulation_state_of(reduce(dict(document), changes)[0])))
    need = max(stages, key=lambda key: (stages[key], key == "thirst"))
    state = {"hunger": "starving", "thirst": "parched"}[need]
    worse_off = {2: " and weakened", 3: " and weakened", 4: ", weakened and failing"}.get(stages[need], "")
    lines = [f"On the road to {goal} you can go no further, {state}{worse_off}: you stop where you are, "
             f"{_took(walked.minutes)} on."]
    lines += _road_lines(walked.camps, walked.used)
    return TravelResolution(changes, lines, minutes=walked.minutes, destination=here, target=road[1],
                            critical_at=walked.critical_at, stopped=True)


def _rain_on_the_road(document: Mapping[str, Any], under: Any, now: int, minutes: int) -> list[StateChange]:
    """A road with an hour or more of rain hard enough to catch fills the waterskin (weather-and-seasons.md, 2.3,
    Q-280); none with Settings → Weather Off."""
    from app.apps.rpg.rules import survival, weather

    simulation = _d(_sections.simulation_state_of(document))
    if (weather.scale(simulation) == "off" or not survival.waterskins(simulation)
            or weather.rain_minutes(simulation, under.region, now, now + minutes) < survival.CATCH_MINUTES):
        return []
    return survival.filled(simulation)


_GOING_WORDS = {"mud": "The mud slows you", "snow": "The snow slows you", "deep_snow": "The deep snow slows you",
                "storm": "The storm slows you", "blizzard": "The blizzard slows you"}


def _going_lines(going: Any, paced: int, road: int) -> list[str]:
    """What the weather did to the road, in words (weather-and-seasons.md, 2.3): its cause and the time it cost."""
    if going.none or road == paced:
        return []
    causes = [_GOING_WORDS[condition] for _axis, condition, _amount in going.counted if condition in _GOING_WORDS]
    said = " and ".join([causes[0], *(cause[0].lower() + cause[1:] for cause in causes[1:])]) if causes else "The weather slows you"
    return [f"{said}: the way takes {_took(road)}, not {_took(paced)}."]


def _road_lines(camps: int, used: Mapping[str, int]) -> list[str]:
    """What the road did, in words (needs.md): the nights camped, and what was eaten and drunk from the pack."""
    lines = []
    if camps:
        lines.append(f"You camp {camps} night{'s' if camps > 1 else ''} on the way.")
    if set(used) == {"waterskin"}:  # nothing was eaten: the narrator tells a meal where the line says one
        draughts = used["waterskin"]
        lines.append(f"You drink from your waterskin on the way ({draughts} draught{'s' if draughts > 1 else ''}).")
    elif used:
        lines.append("You eat and drink from your pack on the way: " + ", ".join(f"{name} x{count}" for name, count in used.items()) + ".")
    return lines
