"""Taking a line is one turn (docs/rpg/design/travel-modes.md, section 10; Q-325, Q-326).

Boarding chooses a line and its destination stop; code checks the party fits, its goods and rides fit, the purse covers
the fare (reckoned once over the whole journey), and the next departure is within ``LONGEST_WAIT`` (asked first when
it is over an hour off). The ride is stepped in one turn: the wait, then each leg edge by edge, each edge's actual
time by the one formula (``ways.edge_minutes``, the line's pace, the time pace not applied) at the minute the line sets
out on it, each stop's dwell, the body carried (``awake``, asleep in a berth or as at a camp at night), customs at every
border crossed. The turn ends at the destination, at a day line's night stop (``overnight``), at a stop before a
leg a season has closed (``held``), or where the trip's hold-up stops it (``interrupted``). The trip goes on from what
it stored: "Go on", "Rejoin", or given up for its refund. A cab comes where it is called and takes the quickest way on
its way within its range; its trip opens and closes in the turn.

Stops passed are passed: a ride stops for no quest or wayside roll on its way.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    LocationChanged,
    MarketGoodsMoved,
    PresenceChanged,
    PurseChanged,
    RideMoved,
    StateChange,
    TimeAdvanced,
    TripClosed,
    TripMoved,
    TripOpened,
    TurnCounted,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import lines as _lines
from app.apps.rpg.rules import passage, routines
from app.apps.rpg.rules.nature import animals
from app.apps.rpg.rules.nature.course import Ahead
from app.apps.rpg.rules.nature.known import told_closed
from app.apps.rpg.rules.nature.roads import GROUND_WAYS, closed as closed_roads
from app.apps.rpg.rules.ways import CLOSED_BY, K
from app.apps.rpg.rules.wording import sentence
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel_closed import with_events
from app.apps.rpg.session.turn.world_tick import clock_minute

ASK_WAIT_OVER = 60  # a wait for the departure longer than this is asked first


def _place(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place)).get("name")) or place


def _sim(document: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.simulation_state_of(document))


def _here(simulation: Mapping[str, Any]) -> str:
    return _s(_d(_sections.player_state_of(simulation)).get("location_id"))


def _clock(minute: int) -> str:
    return f"{minute % 1440 // 60}:{minute % 60:02d}"


def _date(simulation: Mapping[str, Any], minute: int) -> str:
    from app.apps.rpg.rules.environment.calendar import derive_calendar_state
    from app.apps.rpg.rules.weather import environment

    return _s(_d(derive_calendar_state(minute, _d(environment(simulation).get("calendar")))).get("date_label"))


def _refused(counted: TurnCounted, line: str, changes: Sequence[StateChange] = ()) -> Any:
    from app.apps.rpg.session.turn.travel import TravelResolution

    return TravelResolution([counted, *changes], [line], refused=True)


def _heads(simulation: Mapping[str, Any]) -> list[str]:
    """Who rides: the hero, then the members with them in the party's order."""
    from app.apps.rpg.rules.assignment import HERO

    return [HERO, *routines.with_hero(simulation)]


ROLE_WORDS = {"coach": ("coach", "stagecoach", "stage", "bus"), "caravan": ("caravan", "convoy"),
              "boat": ("boat", "ferry", "barge", "riverboat"), "ship": ("ship", "voyage", "sail"),
              "rail": ("train", "rail", "maglev", "tram", "metro", "subway"),
              "air": ("flight", "airship", "plane", "shuttle"), "cab": ("cab", "taxi", "autocab")}


def _gates(simulation: Mapping[str, Any], here: str, to: str, *, line: Mapping[str, Any] | None = None,
           trip: Mapping[str, Any] | None = None, stops: Sequence[str] = ()) -> str:
    """The stop a quarantine shuts to a line (disease-and-medicine.md, section 7): the one it leaves, the one it goes
    to, or a night stop between; "" when none, or when the ride never leaves its own settlement. A line goes by a
    quarantined stop on its way without a night there."""
    from app.apps.rpg.rules.politics.effective import quarantined
    from app.apps.rpg.rules.word.travel import settlement_of

    shut = quarantined(simulation)
    world = _d(_sections.world_model_of(simulation))
    if not shut or settlement_of(world, here) == settlement_of(world, to):
        return ""
    nights = [_s(call.get("stop")) for call in (_service_calls(line, trip) if line and trip else [])
              if _s(call.get("stop")) in stops
              and int(call.get("leave") or 0) - int(call.get("arrive") or 0) > _lines.DWELL]
    return next((stop for stop in (here, to, *nights) if settlement_of(world, stop) in shut), "")


def line_named(planned: PlannedAction, simulation: Mapping[str, Any], current: str) -> tuple[dict[str, Any], str]:
    """The line the line's words name (``slots.by``, section 11), as the action's means fields; or why none can
    take the hero there. ({}, "") when the words name no line: passage is never bought unasked (Q-331)."""
    words = _s(planned.slots.by).casefold()
    if not words or planned.means or planned.trip_act:
        return {}, ""
    target = planned.target_id
    rows = _lines.lines_of(simulation)
    named = [line for line in rows if _s(line.get("name")).casefold() and (
        _s(line.get("name")).casefold() in words or words.strip() in _s(line.get("name")).casefold())]
    if not named:
        roles = [role for role, said in ROLE_WORDS.items() if any(word in words for word in said)]
        named = [line for line in rows if line.get("role") in roles]
        if not named:
            return {}, ""
    for line in named:
        if line.get("service") == "on_demand":
            return {"means": "line", "line_id": line["id"], "stop_id": target, "trip_act": "call"}, ""
        if _lines.serves(line, current, target):
            return {"means": "line", "line_id": line["id"], "stop_id": target, "trip_act": "board"}, ""
    return {}, f"{_s(named[0].get('name'))} does not go from here to {_place(simulation, target)}."


def resolve_line(planned: PlannedAction, document: Mapping[str, Any]) -> Any:
    """A line taken, gone on with, rejoined, called or given up (section 12): the turn's ``TravelResolution``."""
    simulation = _sim(document)
    counted = TurnCounted(turn_count=_sections.turn_count_of(document) + 1)
    # Unsaid (a card or the map naming only the line): a cab is called, any other line boarded.
    act = planned.trip_act or ("call" if _s(_lines.line_of(simulation, planned.line_id).get("role")) == "cab"
                               else "board")
    if act == "call":
        return _call(planned, document, counted)
    if act == "board":
        return _asks_at_its_door(planned, simulation, counted, planned.stop_id or planned.target_id) \
            or _board(planned, document, counted)
    trip = passage.trip_of(simulation)
    if not trip:
        return _refused(counted, "You have no passage to go on with.")
    now = clock_minute(document)
    why = passage.stale(simulation, now)
    line = _lines.line_of(simulation, _s(trip.get("line_id")))
    name = _s(line.get("name")) or "The line"
    if why:  # the one staleness rule: refused, and the trip closed in this turn's changes
        closing, said = passage.closed(simulation, why)
        left = f"{name} left at {_clock(int(trip.get('next_departure') or now))}." if why == "missed" else ""
        return _refused(counted, " ".join(part for part in (left, *said) if part) or "Your passage is over.", closing)
    status = _s(trip.get("status"))
    if act == "give_up":
        if status != passage.HELD:
            return _refused(counted, f"{name} is not held: there is nothing to give up but your passage itself.")
        closing, said = passage.closed(simulation, "given_up")
        from app.apps.rpg.session.turn.travel import TravelResolution

        return TravelResolution([counted, *closing], said or ["You give up your passage."], destination=_here(simulation),
                                target=_here(simulation))
    if act == "rejoin":
        if status != passage.INTERRUPTED:
            return _refused(counted, f"{name} is not waiting for you on the road.")
        return _asks_at_its_door(planned, simulation, counted, _s(trip.get("to"))) or _rejoin(document, counted, trip, line)
    if status == passage.INTERRUPTED:
        return _refused(counted, f"Rejoin {name} where it stopped, or walk on.")
    return _asks_at_its_door(planned, simulation, counted, _s(trip.get("to"))) \
        or _go_on(planned, document, counted, trip, line)


def _asks_at_its_door(planned: PlannedAction, simulation: Mapping[str, Any], counted: TurnCounted, destination: str) -> Any:
    """What a line with stops of its own asks before it takes the hero to a place they may not be in: it takes nobody
    back, so a coat that would pass on foot isn't counted (stealth-and-intrigue.md, 4). None to go on."""
    from app.apps.rpg.rules.crime.trespass import entry
    from app.apps.rpg.session.turn.travel_cards import entry_cards

    door = entry(simulation, destination, entering=planned.entering, dressed=False)
    if door is None:
        return None
    ride = {"means": "line", "line_id": planned.line_id, "stop_id": destination, "trip_act": planned.trip_act or "board"}
    cards = tuple(one.model_copy(update={"action": {**one.action, **ride}}) for one in entry_cards(destination, door.name))
    return replace(_refused(counted, " ".join(door.lines)), choices=cards if door.ask else ())


# -- boarding -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Terms:
    """What boarding a scheduled line now would take: its departure, who and what goes aboard, and the fare."""

    direction: str
    departure: _lines.Departure
    legs: list[list[dict[str, Any]]]
    heads: list[str]
    aboard: list[str]
    left: list[str]
    price: int


def _terms(simulation: Mapping[str, Any], line: Mapping[str, Any], current: str, destination: str, now: int
           ) -> _Terms | str:
    """The terms of boarding ``line`` at ``current`` for ``destination`` (section 10, steps 1 to 3), or why it can't be done."""
    from app.apps.rpg.rules.economy.carrying import load
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, rides_with_party
    from app.apps.rpg.rules.waiting import LONGEST_WAIT

    name, goal = _s(line.get("name")), _place(simulation, destination)
    direction = _lines.serves(line, current, destination)
    if not direction:
        return f"{name} does not go from here to {goal}."
    departure = _lines.next_departure(line, direction, current, destination, now)
    if departure is None:
        return f"{name} has no departure from here to {goal}."
    instance = {"instance": {"direction": direction, "departs": departure.departs}}
    stops, legs = _lines.journey(line, direction, current, destination)
    shut = _gates(simulation, current, destination, line=line, trip=instance, stops=stops[1:-1])
    if shut:
        return f"{_place(simulation, shut)} is under quarantine: {name} neither calls nor leaves there."
    if departure.leaves - now > LONGEST_WAIT:
        days = max(1, departure.leaves // 1440 - now // 1440)
        when = _date(simulation, departure.leaves)
        return (f"{name} leaves in {days} day{'s' if days != 1 else ''}"
                + (f", on {when}" if when else "") + f", at {_clock(departure.leaves)}.")
    heads = _heads(simulation)
    if len(heads) > int(line.get("capacity") or 0):
        return f"{name} takes {line.get('capacity')}; your party is {len(heads)}."
    # Rides aboard within its ride space, in the party's order; the rest stay at the stop (section 10, step 1).
    aboard: list[str] = []
    space = int(line.get("ride_space") or 0) if int(line.get("ride_fare_k", -1)) >= 0 else 0
    size = 0
    left: list[str] = []
    for row in rides_with_party(simulation):
        ride = definition_of(simulation, ride_id_of(row))
        bulk = int(ride.get("size") or 0)
        if size + bulk <= space:
            aboard.append(_s(row.get("item_id")))
            size += bulk
        else:
            left.append(_s(row.get("item_id")))
    cargo = int(line.get("cargo") or 0) * len(heads) + sum(
        int(definition_of(simulation, ride_id_of(row)).get("cargo") or 0)
        for row in rides_with_party(simulation) if _s(row.get("item_id")) in aboard)
    goods = load(simulation)
    if goods > cargo:  # goods fit what the line takes (section 6's rule)
        return f"Your goods are {goods} bulk; {name} takes {cargo}: sell, drop or leave some first."
    price = _lines.fare(line, _lines.walking_minutes(legs), len(heads), size)
    if purse(simulation) < price:
        return f"The fare to {goal} is {coins(price, simulation)}; you have {coins(purse(simulation), simulation)}."
    return _Terms(direction, departure, legs, heads, aboard, left, price)


def reached_by_line(simulation: Mapping[str, Any], origin: str, now: int) -> dict[str, int]:
    """The stops a scheduled line would take the party to as they are, fare and all, were they at ``origin`` at
    ``now``, each with the minute the soonest gets there (the one journey to help, disease-and-medicine.md, 8)."""
    found: dict[str, int] = {}
    for line in _lines.lines_of(simulation):
        for stop in [] if line.get("service") == "on_demand" else map(_s, _l(line.get("stops"))):
            terms = _terms(simulation, line, origin, stop, now)
            if not isinstance(terms, str):
                found[stop] = min(found.get(stop, terms.departure.arrives), terms.departure.arrives)
    return found


def _board(planned: PlannedAction, document: Mapping[str, Any], counted: TurnCounted) -> Any:
    from app.apps.rpg.rules.economy.trade import coins

    simulation = _sim(document)
    current = _here(simulation)
    line = _lines.line_of(simulation, planned.line_id)
    if not line:
        return _refused(counted, "There is no such line here.")
    name = _s(line.get("name"))
    if _s(line.get("service")) == "on_demand":
        return _call(planned, document, counted)
    destination = planned.stop_id or planned.target_id
    goal = _place(simulation, destination)
    now = clock_minute(document)
    terms = _terms(simulation, line, current, destination, now)
    if isinstance(terms, str):
        return _refused(counted, terms)
    direction, departure, legs, price = terms.direction, terms.departure, terms.legs, terms.price
    heads, aboard, left = terms.heads, terms.aboard, terms.left
    parking = [RideMoved(item_id=row, place="parked", place_id=current) for row in left]
    walking = _lines.walking_minutes(legs)
    left_names = [_s(_d(_row(simulation, row)).get("name")).casefold() for row in left]
    if departure.leaves - now > ASK_WAIT_OVER and not planned.confirmed:  # a long wait is asked first
        return _asked(simulation, counted, line, destination, departure, price, left_names)
    trip_id = f"{_lines.instance_key(_s(line['id']), departure)}|{counted.turn_count}"
    moving = sum(int(edge.get("published") or 1) for leg in legs for edge in leg)
    meal_cost = 0
    paying: list[StateChange] = [PurseChanged(delta_copper=-price, reason="passage",
                                              counterparty=_lines.holder_of(line))]
    if line.get("meals") is True:  # the line feeds its passengers: its holder pays its home's food holder
        from app.apps.rpg.rules.economy.carrying import food_holder
        from app.apps.rpg.rules.economy.pricing import staple_price

        meal_cost = min(price, _lines.meals_on(moving) * len(heads)
                        * staple_price(_d(_sections.world_model_of(simulation)), "meal"))
        holder = food_holder(simulation, _s(line.get("home")))
        if meal_cost and holder:
            paying.append(MarketGoodsMoved(transfers=[{"from": _lines.holder_of(line), "to": holder,
                                                       "amount": meal_cost, "why": "meals aboard"}]))
        else:
            meal_cost = 0
    berths = heads[:int(line.get("berths") or 0)]
    trip = {
        "trip_id": trip_id, "line_id": _s(line["id"]),
        "instance": {"direction": direction, "day": departure.day, "departs": departure.departs},
        "from": current, "to": destination, "at": {"stop": current}, "status": "riding", "delay_minutes": 0,
        "next_departure": departure.leaves, "heads": heads, "rides": aboard, "berths": berths,
        "event": passage.decided(simulation, line, legs, destination, trip_id),
        "paid": price, "meals_paid": meal_cost, "fare_minutes": walking, "fare_minutes_travelled": 0,
    }
    earlier, earlier_lines = passage.closed(simulation, "boarded_other") if passage.trip_of(simulation) else ([], [])
    opened: list[StateChange] = [*earlier, *parking, *paying, TripOpened(trip=trip)]
    said = [*earlier_lines, f"You pay {coins(price, simulation)} for passage to {goal} on {name}."]
    if left_names:
        said.append(f"Your {_joined(left_names)} stay{'s' if len(left_names) == 1 else ''} at "
                    f"{_place(simulation, current)}: {name} has no room for "
                    f"{'it' if len(left_names) == 1 else 'them'}.")
    left_beast, told = animals.left_at_stop(simulation, current)  # a large one stays at the stop (living-nature.md, 5.4)
    return _ride(document, counted, trip, line, [*opened, *left_beast], [*said, *told], leg=0, edge=0, share=0,
                 leaves=departure.leaves)


def _row(simulation: Mapping[str, Any], item_id: str) -> dict[str, Any]:
    items = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
    return next((_d(row) for row in items if _s(_d(row).get("item_id")) == item_id), {})


def _joined(names: Sequence[str]) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _asked(simulation: Mapping[str, Any], counted: TurnCounted, line: Mapping[str, Any], destination: str,
           departure: Any, price: int, left: Sequence[str]) -> Any:
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.session.turn.suggestions import card
    from app.apps.rpg.session.turn.travel import TravelResolution, _took

    goal = _place(simulation, destination)
    name = _s(line.get("name"))
    wait = departure.leaves - clock_minute({"simulation_state": simulation})
    made = card(f"Wait {_took(wait)} and take {name} ({coins(price, simulation)})", f"I take {name} to {goal}.",
                "move", destination, group="go")
    board = made.model_copy(update={"action": {**made.action, "means": "line", "line_id": _s(line.get("id")),
                                               "stop_id": destination, "trip_act": "board", "confirm_supplies": True}})
    told = [f"{name} leaves at {_clock(departure.leaves)}, {_took(wait)} from now."]
    if left:
        told.append(f"Your {_joined(left)} would stay here.")
    return TravelResolution([counted], told, refused=True, choices=(board,), target=destination)


# -- the ride -------------------------------------------------------------------------------------------------------
def _graph_edge(graph: Any, edge: Mapping[str, Any]) -> Any:
    return next((road for road in graph.outgoing(_s(edge.get("from")))
                 if road.route_id == _s(edge.get("route")) and road.to_location == _s(edge.get("to"))), None)


def _closed_ahead(simulation: Mapping[str, Any], graph: Any, line: Mapping[str, Any],
                  leg: Sequence[Mapping[str, Any]], minute: int) -> tuple[str, str]:
    """What closes the leg ahead and the road it closes, checked as a whole when the line is about to leave a stop: a
    season's closure at the minute the line would reach each edge (published times; section 10, step 8), a flood's or a
    fire's as the roads stand when it leaves; what closes behind it doesn't stop it (living-nature.md, 4.3)."""
    from app.apps.rpg.world.travel_graph import road_open

    ways = frozenset(_s(way) for way in _l(line.get("ways")))
    at = minute
    for edge in leg:
        road = _graph_edge(graph, edge)
        if road is not None:
            why = road_open(road, simulation, minute, ways=ways, access=False)  # a line holds its own leave
            if not why.startswith(CLOSED_BY):
                why = road_open(road, simulation, at, ways=ways, access=False, events="")
            if why.startswith(("closed:", CLOSED_BY)):
                return why, road.route_id
        at += int(edge.get("published") or 1)
    return "", ""


def _carried(document: dict[str, Any], minutes: int, now: int, *, turn_key: str, segment: str, line: Mapping[str, Any],
             trip: Mapping[str, Any], region: str, place: str) -> Any:
    """The body carried for ``minutes`` (section 7): awake aboard, asleep in a berth (a room's night) or as at a camp,
    out of the weather on a sheltered line."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.assignment import HERO
    from app.apps.rpg.session.turn.travel import walk

    members = {npc: "awake" for npc in routines.with_hero(_sim(document))}
    sleep = "room" if HERO in _l(trip.get("berths")) else "camp"
    under = weather.Under(place=place, region=region, sheltered=line.get("sheltered") is True)
    return walk(document, march=minutes, now=now, turn_key=turn_key, segment=segment, under=under, activity="awake",
                member_activities=members, sleep=sleep, aboard=True)


def _ride(document: Mapping[str, Any], counted: TurnCounted, trip: dict[str, Any], line: Mapping[str, Any],
          opened: list[StateChange], said: list[str], *, leg: int, edge: int, share: int, leaves: int,
          delay: int = 0, lived_until: int = 0) -> Any:
    """The trip stepped from its stored position (``leg``, ``edge``, ``share`` along it) leaving at ``leaves``: to its
    destination, a night stop, a held stop, or its hold-up. ``lived_until``: the body already stepped to that minute
    (a night slept at a night stop, among ``opened``)."""
    from app.apps.rpg.rules import wayside, weather
    from app.apps.rpg.rules.economy.laws import hero_customs
    from app.apps.rpg.rules.lines import routes_of
    from app.apps.rpg.rules.ways import edge_minutes, ways_of
    from app.apps.rpg.world.travel_graph import travel_graph_for_state

    start = clock_minute(document)
    ahead = Ahead(document)
    doc: dict[str, Any] = reduce(dict(document), opened)[0]
    changes: list[StateChange] = [counted, *opened]
    told = list(said)
    simulation = _sim(doc)
    graph = travel_graph_for_state(simulation)
    routes = routes_of(_d(_sections.world_model_of(simulation)))
    direction = _s(_d(trip.get("instance")).get("direction"))
    stops, legs = _lines.journey(line, direction, _s(trip.get("from")), _s(trip.get("to")))
    calls = {_s(_d(call).get("stop")): _d(call) for call in _service_calls(line, trip)}
    instance_start = int(_d(trip.get("instance")).get("day") or 0) * 1440 + int(
        _d(trip.get("instance")).get("departs") or 0)
    name = _s(line.get("name"))
    turn_key = str(counted.turn_count)
    at = start
    step = 0

    def body(minutes: int, region: str, place: str) -> Any:
        nonlocal doc, step, changes
        carried = _carried(doc, minutes, at, turn_key=turn_key, segment=f"line{step}", line=line, trip=trip,
                           region=region, place=place)
        step += 1
        doc = reduce(doc, carried.changes)[0]
        changes += carried.changes
        return carried

    if lived_until:
        at = lived_until
    if leaves > at:  # the wait for the departure, at the stop
        waited = body(leaves - at, weather.region_of(simulation, stops[leg]), stops[leg])
        if waited.died:
            return _died(changes, told, waited, leaves - start, trip)
        at = leaves
    travelled = int(trip.get("fare_minutes_travelled") or 0)
    passed: list[str] = []
    event = _d(trip.get("event"))
    for leg_index in range(leg, len(legs)):
        here = stops[leg_index]
        if edge == 0 and share == 0:
            shut = _gates(_sim(doc), here if leg_index == leg else _s(trip.get("from")), _s(trip.get("to")),
                          line=line, trip=trip, stops=stops[leg_index + 1:-1])
            if shut:  # a quarantine decreed since they boarded: held as by a season's closure
                held = {"status": passage.HELD, "at": {"stop": here}, "delay_minutes": max(0, delay),
                        "fare_minutes_travelled": travelled}
                changes += [TripMoved(trip_id=trip["trip_id"], fields=held)]
                told.append(f"{name} cannot go on from {_place(simulation, here)}: {_place(simulation, shut)} is under "
                            f"quarantine. It waits here; go on when that is over, or give up your passage.")
                return _ended(doc, changes, told, start, at, here, trip, passed, arrived=False)
            doc = with_events(doc, ahead, at)
            closed, road_id = _closed_ahead(_sim(doc), graph, line, legs[leg_index], at)
            if closed:  # held at this stop, the trip and its fare kept (section 10, step 8)
                held = {"status": passage.HELD, "at": {"stop": here}, "delay_minutes": max(0, delay),
                        "fare_minutes_travelled": travelled}
                learned, why = (told_closed(_sim(doc), closed.removeprefix(CLOSED_BY), road_id, at)
                                if closed.startswith(CLOSED_BY) else ([], "the way ahead is closed for the season"))
                doc = reduce(doc, learned)[0] if learned else doc
                changes += [TripMoved(trip_id=trip["trip_id"], fields=held), *learned]
                told.append(f"{name} cannot go on from {_place(simulation, here)}: {why}. It waits here; go on when it "
                            f"opens, or give up your passage.")
                return _ended(doc, changes, told, start, at, here, trip, passed, arrived=False)
        for edge_index in range(edge, len(legs[leg_index])):
            road = legs[leg_index][edge_index]
            route = routes.get(_s(road.get("route")), {})
            target = _s(road.get("to"))
            way = next((way for way in ways_of(route) if way in _l(line.get("ways"))), "")
            actual, _ = edge_minutes(_sim(doc), route, target, at, way=way, means_k=int(line.get("pace") or K),
                                     own=False)
            region = weather.road_region(_sim(doc), route, target)
            holdup = (_s(event.get("kind")) == "holdup" and "resolved_at" not in event
                      and int(event.get("leg", -1)) == leg_index and int(event.get("edge", -1)) == edge_index
                      and int(event.get("share") or 0) > share
                      and wayside.holdup_card(_sim(doc), _s(event.get("region"))) is not None)
            upto = int(event.get("share") or 0) if holdup else K
            minutes = max(1, (actual * (upto - share) + K // 2) // K)
            went = body(minutes, region, target)
            at += went.minutes
            if went.died:
                return _died(changes, told, went, at - start, trip)
            if holdup:  # stopped on the road where the hold-up waits (section 10, step 7)
                return _held_up(doc, changes, told, start, at, trip, line, road, upto, region, passed, travelled,
                                at - instance_start - _published_to(calls, legs, here, leg_index, edge_index, upto))
            share = 0
            travelled += int(road.get("walking") or 0)
            customs, customs_lines = hero_customs(_sim(doc), _s(road.get("from")), target,
                                                  turn_key=f"{turn_key}:line{leg_index}:{edge_index}")
            if customs:
                doc = reduce(doc, customs)[0]
                changes += customs
            told += customs_lines
        edge = 0
        stop = stops[leg_index + 1]
        call = calls.get(stop, {})
        delay = at - (instance_start + int(call.get("arrive") or 0))
        if stop == _s(trip.get("to")):
            return _arrived(doc, changes, told, start, at, trip, line, passed, travelled, delay)
        published_leave = instance_start + int(call.get("leave") or 0)
        if int(call.get("leave") or 0) - int(call.get("arrive") or 0) > _lines.DWELL:  # a day line's night stop
            fields = {"status": passage.OVERNIGHT, "at": {"stop": stop}, "delay_minutes": 0,
                      "next_departure": published_leave, "fare_minutes_travelled": travelled}
            changes.append(TripMoved(trip_id=trip["trip_id"], fields=fields))
            told.append(f"{name} stops for the night at {_place(simulation, stop)}; it goes on at "
                        f"{_clock(published_leave)}. Sleep here and go on with it then.")
            return _ended(doc, changes, told, start, at, stop, trip, passed, arrived=False)
        passed.append(_place(simulation, stop))
        dwell = max(0, published_leave + max(0, delay) - at)
        if dwell:
            went = body(dwell, weather.region_of(simulation, stop), stop)
            at += went.minutes
    return _arrived(doc, changes, told, start, at, trip, line, passed, travelled, delay)  # pragma: no cover


def _service_calls(line: Mapping[str, Any], trip: Mapping[str, Any]) -> list[dict[str, Any]]:
    instance = _d(trip.get("instance"))
    for row in map(_d, _l(line.get("services"))):
        if (_s(row.get("direction")) == _s(instance.get("direction"))
                and int(row.get("departs") or 0) == int(instance.get("departs") or 0)):
            return [_d(call) for call in _l(row.get("calls"))]
    return []


def _published_to(calls: Mapping[str, Mapping[str, Any]], legs: Sequence[Sequence[Mapping[str, Any]]], stop: str,
                  leg: int, edge: int, share: int) -> int:
    """The published minutes after the instance's start to a point ``share`` along ``edge`` of ``leg``."""
    minutes = int(_d(calls.get(stop)).get("leave") or 0)
    minutes += sum(int(road.get("published") or 1) for road in legs[leg][:edge])
    return minutes + int(legs[leg][edge].get("published") or 1) * share // K


def _died(changes: list[StateChange], told: list[str], went: Any, minutes: int, trip: Mapping[str, Any]) -> Any:
    from app.apps.rpg.session.turn.travel import TravelResolution

    passing = TimeAdvanced(ticks=max(1, math.ceil(minutes / 10)), minutes=minutes)
    return TravelResolution([*changes, TripClosed(trip_id=_s(trip.get("trip_id")), reason="defeated"), passing],
                            [*told, "On the way you have nothing left to eat or drink."], minutes=minutes,
                            died=went.died, target=_s(trip.get("to")), critical_at=went.critical_at)


def _ended(doc: dict[str, Any], changes: list[StateChange], told: list[str], start: int, at: int, place: str,
           trip: Mapping[str, Any], passed: list[str], *, arrived: bool) -> Any:
    """The turn ends at a stop short of the destination (a night stop, a held stop): the hero there, as on arrival."""
    from app.apps.rpg.session.turn.travel import TravelResolution, _took

    simulation = _sim(doc)
    minutes = at - start
    present = routines.present_at(simulation, place, at, since=start)
    moved = [] if _here(simulation) == place else [
        LocationChanged(location_id=place, location_name=_place(simulation, place)),
        PresenceChanged(location_id=place, present_npc_ids=tuple(present))]
    passing = TimeAdvanced(ticks=max(1, math.ceil(minutes / 10)), minutes=minutes)
    lines = [*(f"On the way it passes {_joined(passed)}." for _ in [0] if passed), *told,
             f"The ride takes {_took(minutes)}."]
    return TravelResolution([*changes, *moved, passing], lines, minutes=minutes, destination=place,
                            target=_s(trip.get("to")), verb="travel")


def _held_up(doc: dict[str, Any], changes: list[StateChange], told: list[str], start: int, at: int,
             trip: Mapping[str, Any], line: Mapping[str, Any], road: Mapping[str, Any], share: int, region: str,
             passed: list[str], travelled: int, delay: int) -> Any:
    from app.apps.rpg.rules import wayside
    from app.apps.rpg.session.turn.travel import TravelResolution, _took
    from app.apps.rpg.world.map_wayside import wayside_id

    simulation = _sim(doc)
    first, second = _s(road.get("from")), _s(road.get("to"))
    spot = wayside_id(first, second, share / K, _s(road.get("route")))
    names = sorted((first, second))
    minutes = at - start
    stopped: list[StateChange] = [
        LocationChanged(location_id=spot, location_name=f"The road between {_place(simulation, names[0])} and "
                                                        f"{_place(simulation, names[1])}"),
        PresenceChanged(location_id=spot, present_npc_ids=()),
        TimeAdvanced(ticks=max(1, math.ceil(minutes / 10)), minutes=minutes)]
    there = reduce(doc, stopped[:2])[0]
    legs_at = _d(trip.get("event"))
    fields = {"status": passage.INTERRUPTED, "delay_minutes": max(0, delay), "fare_minutes_travelled": travelled,
              "at": {"leg": int(legs_at.get("leg") or 0), "edge": int(legs_at.get("edge") or 0), "share": share,
                     "place": spot}}
    opened, said = wayside.open_holdup(_sim(there), line, {**trip, **fields}, region,
                                       turn_key=f"{trip.get('trip_id')}")
    lines = [*(f"On the way it passes {_joined(passed)}." for _ in [0] if passed), *told,
             f"{_took(minutes)} on, {_s(line.get('name'))} is stopped on the road.", *said]
    return TravelResolution([*changes, *stopped[:2], TripMoved(trip_id=_s(trip.get("trip_id")), fields=fields),
                             *opened, stopped[2]], lines, minutes=minutes, destination=spot,
                            target=_s(trip.get("to")), verb="travel")


def _arrived(doc: dict[str, Any], changes: list[StateChange], told: list[str], start: int, at: int,
             trip: Mapping[str, Any], line: Mapping[str, Any], passed: list[str], travelled: int, delay: int,
             door: tuple[str, str] | None = None) -> Any:
    """The arrival, as on foot (section 10, step 9): who is there, quests, a first visit's experience; the fellow
    passenger, if the trip had one, met there; the trip closed. ``door``, for a cab: how the hero said they go in, and
    where they end if whoever keeps the place turns their coat away (stealth-and-intrigue.md, 4)."""
    from app.apps.rpg.rules.crime.trespass import entry
    from app.apps.rpg.rules.intrigue.doors import at_the_door
    from app.apps.rpg.rules.player.progression import DISCOVERY_XP
    from app.apps.rpg.rules.quest.arrival import arrival_changes
    from app.apps.rpg.session.turn.travel import TravelResolution, _took
    from app.apps.rpg.session.turn.travel_cards import entry_cards

    target = _s(trip.get("to"))
    simulation = _sim(doc)
    minutes = at - start
    looked = at_the_door(simulation, target, entering=door[0], minute=at, since=start) if door is not None else None
    asks = entry(simulation, target, arrives=at, dressed=False) if looked is not None and looked.empty else None
    turned = looked is not None and not looked.opened
    cards = entry_cards(target, asks.name) if asks is not None and asks.ask else ()
    if looked is not None:
        doc = reduce(doc, looked.changes)[0]
        changes, told, simulation = [*changes, *looked.changes], [*told, *looked.lines], _sim(doc)
    if turned and door is not None:
        target = door[1]
    name = _place(simulation, target)
    present = routines.present_at(simulation, target, at, since=start)
    back = turned and target == _here(simulation)  # they never left it: a cab writes only where it lets them out
    first_visit = not back and target not in routines.visited(simulation)
    quests, quest_lines = ([], []) if back else arrival_changes(simulation, target,
                                                                discovery_xp=DISCOVERY_XP if first_visit else 0)
    moved: list[StateChange] = [*([] if back else [LocationChanged(location_id=target, location_name=name)]),
                                PresenceChanged(location_id=target, present_npc_ids=tuple(present))]
    there = reduce(doc, moved)[0]
    met: list[StateChange] = []
    met_lines: list[str] = []
    event = _d(trip.get("event"))
    if _s(event.get("kind")) == "traveller":  # met on arrival, getting off with the hero (section 10)
        from app.apps.rpg.rules import wayside

        card = next((card for card in wayside.usable(_sim(there), _s(event.get("region")))
                     if _s(card.get("kind")) == "traveller"), None)
        if card is not None:
            met, met_lines, _ = wayside.open_encounter(_sim(there), card, turn_key=_s(trip.get("trip_id")))
    closing = [TripMoved(trip_id=_s(trip.get("trip_id")), fields={"fare_minutes_travelled": travelled,
                                                                    "delay_minutes": max(0, delay)}),
               TripClosed(trip_id=_s(trip.get("trip_id")), reason="turned_away" if turned else "arrived")]
    passing = TimeAdvanced(ticks=max(1, math.ceil(minutes / 10)), minutes=minutes)
    from app.apps.rpg.rules.politics.told import soldiers_here
    from app.apps.rpg.rules.population import crowd_line

    lines = [f"You take {_s(line.get('name'))} to {name}; the ride takes {_took(minutes)}.",
             *(f"On the way it passes {_joined(passed)}." for _ in [0] if passed), *told, *met_lines,
             *routines.who_is_here(simulation, present, at, since=start, hero_at=target), *crowd_line(simulation, target, at),
             *soldiers_here(simulation, target), *quest_lines]
    return TravelResolution([*changes, *moved, *quests, *closing, *met, passing], lines, minutes=minutes,
                            destination=target, quest_lines=quest_lines, target=target, verb="travel", turned_away=turned,
                            choices=cards)


# -- going on -------------------------------------------------------------------------------------------------------
def _position(trip: Mapping[str, Any], line: Mapping[str, Any]) -> tuple[int, int, int]:
    """The trip's stored position: (leg, edge, share) on its journey."""
    at = _d(trip.get("at"))
    if "leg" in at:
        return int(at.get("leg") or 0), int(at.get("edge") or 0), int(at.get("share") or 0)
    stops, _ = _lines.journey(line, _s(_d(trip.get("instance")).get("direction")), _s(trip.get("from")),
                              _s(trip.get("to")))
    stop = _s(at.get("stop"))
    return (stops.index(stop) if stop in stops else 0), 0, 0


def _go_on(planned: PlannedAction, document: Mapping[str, Any], counted: TurnCounted, trip: Mapping[str, Any],
           line: Mapping[str, Any]) -> Any:
    """Going on from a night stop (the night slept, waking at the departure: section 10, step 6) or from a held stop
    once the way has opened (the first instance through that stop, the same trip)."""
    from app.apps.rpg.rules.waiting import LONGEST_WAIT

    now = clock_minute(document)
    name = _s(line.get("name"))
    leg, _, _ = _position(trip, line)
    stop = passage.where(trip)
    trip = dict(trip)
    if _s(trip.get("status")) == passage.HELD:
        direction = _s(_d(trip.get("instance")).get("direction"))
        departure = _lines.next_departure(line, direction, stop, _s(trip.get("to")), now)
        if departure is None or departure.leaves - now > LONGEST_WAIT:
            return _refused(counted, f"{name} does not leave here again soon.")
        instance = {"direction": direction, "day": departure.day, "departs": departure.departs}
        moved = [TripMoved(trip_id=_s(trip["trip_id"]), fields={"instance": instance, "status": "riding",
                                                                "next_departure": departure.leaves})]
        trip.update({"instance": instance, "status": "riding"})
        return _ride(document, counted, trip, line, moved, [], leg=leg, edge=0, share=0, leaves=departure.leaves)
    leaves = int(trip.get("next_departure") or now)
    slept, said = _night_until(document, leaves - now) if leaves - now > ASK_WAIT_OVER else ([], [])
    trip["status"] = "riding"
    return _ride(document, counted, trip, line,
                 [*slept, TripMoved(trip_id=_s(trip["trip_id"]), fields={"status": "riding"})], said, leg=leg, edge=0,
                 share=0, leaves=leaves, lived_until=leaves if slept else 0)


def _night_until(document: Mapping[str, Any], minutes: int) -> tuple[list[StateChange], list[str]]:
    """The night at a night stop, until the departure (section 10, step 6): in the room the hero holds here, else by
    the stop as at a camp; the body asleep through it. Its own time is not advanced here: the ride's wait covers it."""
    from app.apps.rpg.rules import rest, survival
    from app.apps.rpg.rules.rest import _room

    simulation = _sim(document)
    here = _here(simulation)
    room = _room(simulation, here)
    kind = "room" if room else "camp"
    lived = survival.elapse(simulation, now=clock_minute(document), minutes=minutes, activity="asleep",
                            turn_key=str(_sections.turn_count_of(document) + 1), segment="night_stop",
                            stop_at="road")
    rested = rest.night(_sim(reduce(dict(document), lived.changes)[0]), kind=kind)
    changes: list[StateChange] = [*lived.changes, *rested.changes]
    if room and _s(room.get("offer_id")):
        from app.apps.rpg.foundation.state.changes import ServiceUsed

        changes.append(ServiceUsed(offer_id=_s(room.get("offer_id"))))
    said = ["You sleep in your room until the departure." if room else "You sleep by the stop until the departure."]
    return changes, said


def _rejoin(document: Mapping[str, Any], counted: TurnCounted, trip: Mapping[str, Any], line: Mapping[str, Any]) -> Any:
    """Back aboard where the hold-up stopped it (section 10, step 7): a hold-up not yet chosen is stood aside from
    first (``wayside.holdup_left``), then the trip goes on from its stored position, its delay counted."""
    from app.apps.rpg.rules import wayside

    simulation = _sim(document)
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return _refused(counted, "You are in a fight: it must end before you can rejoin.")
    leg, edge, share = _position(trip, line)
    stops, _ = _lines.journey(line, _s(_d(trip.get("instance")).get("direction")), _s(trip.get("from")),
                              _s(trip.get("to")))
    last = _s(trip.get("to"))
    if leg >= len(stops) - 2 and _gates(simulation, _s(trip.get("from")), last) == last:
        return _refused(counted, f"{_s(line.get('name'))} goes no further: {_place(simulation, last)} is under "
                                 "quarantine.")
    settled, said = wayside.holdup_left(simulation, turn_key=str(counted.turn_count), now=clock_minute(document))
    moved = [*settled, TripMoved(trip_id=_s(trip.get("trip_id")), fields={"status": "riding"})]
    return _ride(document, counted, {**dict(trip), "status": "riding"}, line, moved, said, leg=leg, edge=edge,
                 share=share, leaves=clock_minute(document), delay=int(trip.get("delay_minutes") or 0))


# -- a cab ----------------------------------------------------------------------------------------------------------
def _cab_way(simulation: Mapping[str, Any], line: Mapping[str, Any], current: str, target: str, now: int, *,
             events: str = "known", shut: Collection[str] | None = None) -> Any:
    """The quickest way a cab of the line takes from ``current`` to ``target``, coming first, or None: round the roads
    the hero knows to be closed for a card, round ``shut`` when it comes."""
    from app.apps.rpg.session.turn.travel import _starts
    from app.apps.rpg.session.turn.travel_search import Means, Memo, soonest
    from app.apps.rpg.world.travel_graph import travel_graph_for_state

    called = int(line.get("called_minutes") or _lines.CALLED_MINUTES)
    pace = int(line.get("pace") or K)
    graph = travel_graph_for_state(simulation)
    means = Means(ways=frozenset(_s(way) for way in _l(line.get("ways"))), pace_on=lambda way: pace, own=False)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=now + called, awake=0, means=means,
                    memo=Memo(), camps=False, events=events, shut=shut)
    return found if found is not None and found.edges else None


def _cab_kept_away(simulation: Mapping[str, Any], line: Mapping[str, Any], current: str, target: str, now: int,
                   shut: Mapping[str, str]) -> tuple[list[StateChange], str]:
    """What a cab that finds no way says of the closed road it would have taken; nothing when none is to blame."""
    way = _cab_way(simulation, line, current, target, now, events="", shut=())
    road = next((edge.route_id for edge in way.edges if edge.route_id in shut), "") if way is not None else ""
    return told_closed(simulation, shut[road], road, now) if road else ([], "")


def _call(planned: PlannedAction, document: Mapping[str, Any], counted: TurnCounted) -> Any:
    """A cab called where the hero stands (section 10): it comes in its ``called_minutes``, takes the quickest way on
    its way within its range, carries no event; its trip opens and closes in the turn."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.economy.carrying import load
    from app.apps.rpg.rules.economy.laws import hero_customs
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.rides import rides_with_party
    from app.apps.rpg.rules.ways import minutes_of
    from app.apps.rpg.session.turn.travel import _took
    from app.apps.rpg.session.turn.travel_search import routes_by_id

    simulation = _sim(document)
    current = _here(simulation)
    line = (_lines.line_of(simulation, planned.line_id) if planned.line_id
            else next((row for row in _lines.lines_of(simulation) if row.get("service") == "on_demand"), {}))
    if not line or line.get("service") != "on_demand":
        return _refused(counted, "There is no cab to call here.")
    name = _s(line.get("name"))
    target = planned.stop_id or planned.target_id
    goal = _place(simulation, target)
    if not target or target == current:
        return _refused(counted, f"Where should {name} take you?")
    shut = _gates(simulation, current, target)
    if shut:
        return _refused(counted, f"{_place(simulation, shut)} is under quarantine: {name} takes no one in or out.")
    heads = _heads(simulation)
    if len(heads) > int(line.get("capacity") or 0):
        return _refused(counted, f"{name} takes {line.get('capacity')}; your party is {len(heads)}.")
    goods = load(simulation)
    if goods > int(line.get("cargo") or 0) * len(heads):
        return _refused(counted, f"Your goods are {goods} bulk; {name} takes "
                                 f"{int(line.get('cargo') or 0) * len(heads)}.")
    now = clock_minute(document)
    called = int(line.get("called_minutes") or _lines.CALLED_MINUTES)
    pace = int(line.get("pace") or K)
    # Its driver knows the roads as they stand when it comes, the whole way at once (living-nature.md, 4.3).
    document = with_events(document, Ahead(document), now + called)
    simulation = _sim(document)
    shut_roads = closed_roads(simulation, now + called) if set(_l(line.get("ways"))) <= GROUND_WAYS else {}
    found = _cab_way(simulation, line, current, target, now, events="truth", shut=shut_roads)
    if found is None:
        learned, why = _cab_kept_away(simulation, line, current, target, now, shut_roads)
        return _refused(counted, f"{name} cannot take you to {goal} from here{': ' + why if why else ''}.", learned)
    if len(found.edges) > int(line.get("range") or 1):
        learned, why = _cab_kept_away(simulation, line, current, target, now, shut_roads)
        if why:  # the way round is further than it goes
            return _refused(counted, f"{name} cannot take you to {goal} from here: {why}.", learned)
        nearest = _place(simulation, _s(found.edges[int(line.get("range") or 1) - 1].to_location))
        return _refused(counted, sentence(f"{goal} is further than {name} goes; on the way there it goes as far as {nearest}."))
    routes = routes_by_id(simulation)
    walking = sum(minutes_of(routes.get(edge.route_id) or {"travel_time": f"{edge.minutes} minutes"})
                  for edge in found.edges)
    price = _lines.fare(line, walking, len(heads))
    if purse(simulation) < price:
        return _refused(counted, f"The fare to {goal} is {coins(price, simulation)}; you have "
                                 f"{coins(purse(simulation), simulation)}.")
    left = [_s(row.get("item_id")) for row in rides_with_party(simulation)]
    trip_id = f"{_s(line.get('id'))}|call|{now // 1440}|{now % 1440}|{counted.turn_count}"
    trip = {"trip_id": trip_id, "line_id": _s(line.get("id")), "instance": {"direction": "call"}, "from": current,
            "to": target, "at": {"stop": current}, "status": "riding", "delay_minutes": 0, "next_departure": now,
            "heads": heads, "rides": [], "berths": [], "event": {"kind": ""}, "paid": price, "meals_paid": 0,
            "fare_minutes": walking, "fare_minutes_travelled": walking}
    opened: list[StateChange] = [*(RideMoved(item_id=row, place="parked", place_id=current) for row in left),
                                 PurseChanged(delta_copper=-price, reason="passage",
                                              counterparty=_lines.holder_of(line)),
                                 TripOpened(trip=trip)]
    doc: dict[str, Any] = reduce(dict(document), opened)[0]
    changes: list[StateChange] = [counted, *opened]
    told = [f"You call {name}; it comes in {called} minutes."]
    at = now
    step = 0
    for minutes, edge in [(called, None), *[(0, edge) for edge in found.edges]]:
        if edge is not None:
            route = routes.get(edge.route_id) or {"travel_time": f"{edge.minutes} minutes"}
            from app.apps.rpg.rules.ways import edge_minutes

            way = next((way for way in edge.ways if way in _l(line.get("ways"))), edge.ways[0])
            minutes, _ = edge_minutes(_sim(doc), route, edge.to_location, at, way=way, means_k=pace, own=False)
            region = weather.road_region(_sim(doc), route, edge.to_location)
        else:
            region = weather.region_of(simulation, current)
        carried = _carried(doc, minutes, at, turn_key=str(counted.turn_count), segment=f"cab{step}", line=line,
                           trip=trip, region=region, place=edge.to_location if edge is not None else current)
        step += 1
        doc = reduce(doc, carried.changes)[0]
        changes += carried.changes
        at += carried.minutes
        if carried.died:
            return _died(changes, told, carried, at - now, trip)
        if edge is not None:
            customs, said = hero_customs(_sim(doc), edge.from_location, edge.to_location,
                                         turn_key=f"{counted.turn_count}:cab{step}")
            if customs:
                doc = reduce(doc, customs)[0]
                changes += customs
            told += said
    from app.apps.rpg.rules.intrigue.doors import turned_back_to

    back = turned_back_to(_sim(doc), [current, *(edge.to_location for edge in found.edges[:-1])])
    went = _arrived(doc, changes, told, now, at, trip, line, [], walking, 0, door=(planned.entering, back))
    lines = [line_ for line_ in went.lines if not line_.startswith("You take ")]
    lines.insert(0, f"{name} takes you to {goal}; with its coming, that is {_took(at - now)}.")
    if left:
        lines.append(f"Your {_joined([_s(_row(simulation, row).get('name')).casefold() for row in left])} "
                     f"stay{'s' if len(left) == 1 else ''} at {_place(simulation, current)}.")
    return replace(went, lines=lines)


# -- cards (section 11) ---------------------------------------------------------------------------------------------
MOST_LINE_CARDS = 6


def line_choices(document: Mapping[str, Any], exits: Sequence[str] = (), *, to: str = "") -> list[Any]:
    """The lines from where the hero stands as cards (section 11), beside walking and riding, never chosen for the
    hero (Q-331): each stop a scheduled line goes on to, with its next departure and fare; a cab to each road out.
    ``to``: only the cards to that place (a place chosen on the map)."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.session.turn.suggestions import card

    simulation = _sim(document)
    current = _here(simulation)
    now = clock_minute(document)
    heads = len(_heads(simulation))
    cards = []
    for line in _lines.lines_of(simulation):
        name = _s(line.get("name"))
        if line.get("service") == "on_demand":
            for place in exits:
                if _gates(simulation, current, place):
                    continue
                way = _cab_way(simulation, line, current, place, now)
                if way is None or len(way.edges) > int(line.get("range") or 1):
                    continue
                    continue
                made = card(f"Call {name} to {_place(simulation, place)}",
                            f"I call {name} to {_place(simulation, place)}.", "move", place, group="go")
                cards.append(made.model_copy(update={"action": {**made.action, "means": "line",
                                                                "line_id": line["id"], "stop_id": place,
                                                                "trip_act": "call"}}))
            continue
        for stop in [_s(stop) for stop in _l(line.get("stops")) if not to or _s(stop) == to]:
            direction = _lines.serves(line, current, stop)
            departure = _lines.next_departure(line, direction, current, stop, now) if direction else None
            if departure is None or _gates(simulation, current, stop):
                continue
            _, legs = _lines.journey(line, direction, current, stop)
            price = _lines.fare(line, _lines.walking_minutes(legs), heads)
            goal = _place(simulation, stop)
            made = card(f"Take {name} to {goal} (leaves {_clock(departure.leaves)}, {coins(price, simulation)})",
                        f"I take {name} to {goal}.", "move", stop, group="go")
            cards.append(made.model_copy(update={"action": {**made.action, "means": "line", "line_id": line["id"],
                                                            "stop_id": stop, "trip_act": "board"}}))
    return cards[:MOST_LINE_CARDS]


def trip_choices(document: Mapping[str, Any]) -> list[Any]:
    """The open trip's cards (its ticket): sleep and go on at a night stop; go on or give it up at a held stop; rejoin
    it where its hold-up stopped it. None for a trip gone stale."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.rest import _room
    from app.apps.rpg.session.turn.suggestions import card

    simulation = _sim(document)
    trip = passage.trip_of(simulation)
    if not trip or passage.stale(simulation, clock_minute(document)):
        return []
    line = _lines.line_of(simulation, _s(trip.get("line_id")))
    name = _s(line.get("name")) or "the line"
    target = _s(trip.get("to"))

    def made(label: str, command: str, act: str) -> Any:
        row = card(label, command, "move", target, group="go")
        return row.model_copy(update={"action": {**row.action, "means": "line", "line_id": _s(trip.get("line_id")),
                                                 "stop_id": target, "trip_act": act}})

    status = _s(trip.get("status"))
    if status == passage.OVERNIGHT:
        where = "in your room" if _room(simulation, _here(simulation)) else "by the stop"
        return [made(f"Sleep {where} and go on with {name} at {_clock(int(trip.get('next_departure') or 0))}",
                     f"I sleep and go on with {name}.", "go_on")]
    if status == passage.HELD:
        return [made(f"Go on with {name}", f"I go on with {name}.", "go_on"),
                made(f"Give up your passage ({coins(passage.refund(trip), simulation)} back)",
                     f"I give up my passage on {name}.", "give_up")]
    if status == passage.INTERRUPTED:
        return [made(f"Rejoin {name}", f"I rejoin {name}.", "rejoin")]
    return []


__all__ = ["ROLE_WORDS", "line_choices", "line_named", "resolve_line", "trip_choices"]
