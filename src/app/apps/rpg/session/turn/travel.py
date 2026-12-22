"""Travel on the pipeline (RQ-2.1): the road from here to a neighbouring place, how long it takes, who is there, and
the quests it advances; or why the hero cannot go. A place further off is one journey, one turn (evolution roadmap
EV-7): the hero goes by the shortest way open now, at most ``MOST_ROADS`` roads, and each place on the way is passed
as any other is arrived at (its people, its quests). The journey stops short where something calls for the hero: a
quest's place reached, or what bars the way on a dangerous road.

A published world's routes and places are its world model's; a campaign without one (the starter town until
RQ-2.8) takes the older path, since the command grammar has no places to read for it.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    LocationChanged,
    PresenceChanged,
    StateChange,
    TimeAdvanced,
    TurnCounted,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.player.progression import DISCOVERY_XP
from app.apps.rpg.rules.quest.arrival import arrival_changes
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.world_tick import clock_minute
from app.apps.rpg.world.map_wayside import STEPS, wayside_id, wayside_spot
from app.apps.rpg.world.travel_graph import REQUIRES, closed_line, road_open, travel_graph_for_state
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_TICK = 10
MOST_ROADS = 4  # the roads one turn's journey takes before the hero stops to look around
DEFAULT_ROAD_MINUTES = 30  # a road the world gives no time for


@dataclass(frozen=True)
class TravelResolution:
    changes: list[StateChange]
    lines: list[str]
    refused: bool = False
    minutes: int = 0
    destination: str = ""
    quest_lines: list[str] = field(default_factory=list)
    died: str = ""  # the hero died of hunger or thirst on the road (needs.md): no arrival, the setback is the outcome
    choices: tuple[Any, ...] = ()  # asked first (needs.md): the cards (``Suggestion``) that answer
    target: str = ""  # the journey's goal
    short_of: str = ""  # asked first: the need the pack will not see through (hunger or thirst)
    stock: dict[str, int] = field(default_factory=dict)  # asked first: what to buy here for it (rations, waterskins, copper)
    critical_at: dict[str, int] = field(default_factory=dict)  # minutes in, when a need first turned critical
    stopped: bool = False  # the hero could go no further and stopped on the road (``destination`` the wayside spot)
    ride_lines: list[str] = field(default_factory=list)  # who rode or drove what, rides waiting at doors (section 13)
    verb: str = "travel"  # how the hero went: "ride", "drive" or "travel" (on foot, or carried)
    halted: bool = False  # the journey ends short at ``destination`` (a ride ran dry with no one left to go on)
    ill: bool = False  # stopped at ``destination`` where a grave illness begins (disease-and-medicine.md, section 3)


# -- the body on the road (docs/rpg/design/needs.md, Q-76) ---------------------------------------------------------
CAMP_AFTER = 16 * 60  # the hero camps once this long awake
STOP = 4 * 60  # a march is walked in stops of at most this long, eating and drinking between them
LAST_PUSH = 4 * 60  # with no more road than this left, the hero pushes on rather than camping
MOST_STOPS = 400  # a guard: the longest road walked is a few weeks of stops


@dataclass(frozen=True)
class Walked:
    changes: list[StateChange] = field(default_factory=list)
    minutes: int = 0
    camps: int = 0
    died: str = ""
    used: dict[str, int] = field(default_factory=dict)
    critical_at: dict[str, int] = field(default_factory=dict)  # minutes in, when a need first turned critical
    stopped: bool = False  # the body could go no further (a journey never kills, owner 2026-12-08)
    marched: int = 0  # the minutes of road walked
    camp_at: tuple[int, ...] = ()  # the minute each camp began (the night ledger: travel-modes.md, section 9)
    ill: bool = False  # the march stopped where a grave illness begins (disease-and-medicine.md, section 3)


def marching_minutes(road_minutes: int) -> int:
    """A road's own walking (needs.md): of each day in its time, the 16 hours that are not the night; a part day is
    walked to at most 16 hours, so a longer road never walks less."""
    from app.apps.rpg.rules.rest import NIGHT_MINUTES

    days, part = divmod(max(0, road_minutes), 1440)
    return max(1, days * (1440 - NIGHT_MINUTES) + min(part, 1440 - NIGHT_MINUTES)) if road_minutes else 0


def walk(document: Mapping[str, Any], *, march: int, now: int, turn_key: str, segment: str,
         under: Any = None, activity: str = "road", member_activities: Mapping[str, str] | None = None,
         sleep: str = "camp", aboard: bool = False, stop_at: int | None = None) -> Walked:
    """``march`` minutes of road from ``now``: in stops of at most four hours, eating and drinking from the pack
    before each so no need ends one past warning, and camping a night once the hero has been awake sixteen hours
    while more than four hours of road remain. Stops where the body can go no further (``survival.elapse``'s
    "road": before health would start to drain, or a minute short of death once it drains): never in a death. The
    sky over ``under`` (``weather.Under``: the road's region) reaches each hour and each camp. On the move the hero's
    body is at ``activity`` (``road`` walking or riding, ``awake`` driving or carried) and each member's at theirs
    (``member_activities``: travel-modes.md, section 7). Carried by a line, a night is slept aboard (``sleep``:
    ``room`` in a berth, ``camp`` without one), ``aboard`` under the line's roof when it has one. ``stop_at``: the
    minute the march is stopped at, short of its end (``ill``), needs on or off."""
    from app.apps.rpg.foundation.safe_values import copy_state
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import survival
    from app.apps.rpg.rules.rest import NIGHT_MINUTES, night

    doc: dict[str, Any] = copy_state(dict(document))  # one copy, its own: each stop is reduced into it in place
    changes: list[StateChange] = []
    used: dict[str, int] = {}
    critical: dict[str, int] = {}
    ran = camps = 0
    camp_at: list[int] = []
    left = march
    step = 0
    while left > 0 and step < MOST_STOPS:
        sim = _d(_sections.simulation_state_of(doc))
        body = survival.body_of(sim)
        till = left if stop_at is None else max(0, stop_at - now - ran)  # the minutes left before the stop
        if till <= 0 or (body.get("enabled") is False and till < left):
            return Walked(changes, ran + till, camps, "", used, critical, marched=march - left + till,
                          camp_at=tuple(camp_at), ill=True)
        if body.get("enabled") is False:  # needs off: the road is only its time
            return Walked(changes, ran + left, camps, "", used, critical, marched=march, camp_at=tuple(camp_at))
        awake = body["awake_minutes"]
        spent = survival.going_without(sim) > 0 and body["fatigue"] >= survival.SURVIVAL_MAX  # Q-80: sleeps
        camp = spent or (awake >= CAMP_AFTER and left > LAST_PUSH)
        minutes = NIGHT_MINUTES if camp else min(STOP, left, *([max(60, CAMP_AFTER - awake)] if left > LAST_PUSH else []))
        night_cut = camp and stop_at is not None and till < minutes
        minutes = minutes if stop_at is None else min(minutes, till)
        doing = "asleep" if camp else activity
        sky = under if not camp or under is None or aboard else replace(under, sheltered=False)  # a camp: the open
        key = f"{turn_key}:{segment}:{step}"
        fed, ate = survival.provisions(sim, minutes=minutes, activity=doing, now=now + ran, roll_key=key,
                                       member_activities=member_activities)
        doc, _ = reduce(doc, fed, owned=True)
        for name, count in ate.items():
            used[name] = used.get(name, 0) + count
        lived = survival.elapse(_d(_sections.simulation_state_of(doc)), now=now + ran, minutes=minutes,
                                activity=doing, turn_key=turn_key, segment=f"{segment}:{step}", stop_at="road",
                                under=sky, member_activities=member_activities)
        doc, _ = reduce(doc, lived.changes, owned=True)
        rested: list[StateChange] = []
        if camp and not lived.died:  # a camp cut short gives its share of the night
            share = max(1, lived.minutes * 100 // NIGHT_MINUTES) if lived.stopped or night_cut else 100
            rested = night(_d(_sections.simulation_state_of(doc)), kind=sleep, share_of_night=share, under=sky,
                           minute=now + ran).changes
            doc, _ = reduce(doc, rested, owned=True)
            camps += 1
            camp_at.append(now + ran)
        changes += [*fed, *lived.changes, *rested]
        took = lived.minutes if lived.stopped or lived.died else minutes
        ran += took
        if not camp:
            left -= took
        step += 1
        for need, value in survival.body_of(_d(_sections.simulation_state_of(doc))).items():
            if need in survival.WITHOUT and int(value) >= survival.NEED_CRITICAL_AT:
                critical.setdefault(need, ran)
        if lived.died or lived.stopped:
            return Walked(changes, ran, camps, lived.died, used, critical, stopped=bool(lived.stopped),
                          marched=march - left, camp_at=tuple(camp_at))
    return Walked(changes, ran + max(0, left), camps, "", used, critical, marched=march, camp_at=tuple(camp_at))


def _fill_here(document: Mapping[str, Any], location_id: str) -> list[StateChange]:
    from app.apps.rpg.rules import survival

    simulation = _d(_sections.simulation_state_of(document))
    return survival.filled(simulation) if survival.fills_freely(simulation, location_id) else []


def _route(world_model: Mapping[str, Any], origin: str, target: str, route_id: str = "") -> dict[str, Any]:
    """The world's route ``route_id`` (travel-modes.md, section 5), else the first between two places ({} when the
    world names none)."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of

    rows = [_d(route) for route in _l(world_model.get("routes"))]
    if route_id:
        found = next((row for row in rows if route_id_of(row) == route_id), None)
        if found is not None:
            return found
    return next((row for row in rows if {_s(row.get("from")), _s(row.get("to"))} == {origin, target}), {})


def _routes_line(graph: Any, simulation: Mapping[str, Any], current: str) -> str:
    spot = wayside_spot(current)
    names = ([graph.location_name(end) for end in spot.ends] if spot is not None else
             [graph.location_name(edge.to_location) for edge in graph.outgoing(current)
              if not road_open(edge, simulation)])
    names = list(dict.fromkeys(names))
    return ("Available routes: " + ", ".join(names[:4])) if names else "No routes are currently available."


def _spot_edges(graph: Any, spot: Any) -> list[Any]:
    """The edges of the road a spot is on, toward either end that its route runs to (``one_way`` respected)."""
    edges = [edge for edge in graph.edges if {edge.from_location, edge.to_location} == set(spot.ends)]
    if spot.route:
        return [edge for edge in edges if edge.route_id == spot.route]
    first = next((edge.route_id for edge in edges), "")
    return [edge for edge in edges if edge.route_id == first]


def _starts(graph: Any, current: str) -> list[tuple[Any, str, int]]:
    """Where the search sets out from (``travel_search.soonest``): a place, or from a spot on a road, toward each
    end its route runs to, with the share of that road's march still to go (thousandths)."""
    spot = wayside_spot(current)
    if spot is None:
        return [(None, current, 0)]
    starts = []
    for edge in _spot_edges(graph, spot):
        left = spot.along if edge.to_location == spot.ends[0] else 1 - spot.along
        starts.append((edge, edge.to_location, max(1, round(left * 1000))))
    return starts


@dataclass(frozen=True)
class Choice:
    """How the hero means to go (travel-modes.md, sections 6 and 11): the ride they operate ("": their fastest), on
    foot (``walk``: every wagon and vehicle left where the party sets out), and ``leave``: the rides no one is left
    to operate are left there, the player's choice when asked."""
    ride_id: str = ""
    walk: bool = False
    leave: bool = False


DEFAULT = Choice()  # the party's default means: the hero's fastest ride, else on foot


WALK_WORDS = ("walk", "on foot", "by foot", "afoot", "hike")
RIDE_WORDS = ("ride", "riding", "saddle")
DRIVE_WORDS = ("drive", "driving")


def choice_of(planned: PlannedAction, simulation: Mapping[str, Any], current: str) -> tuple[Choice, str]:
    """The means of ``planned`` (section 11): the action's own (a card, the map), else the line's words
    (``slots.by``) matched to the party's rides by name and role; the reading's guess is not trusted. Unsaid, the
    party's default. A ride named that the party does not have is refused with the reason."""
    from app.apps.rpg.rules.assignment import named_row
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, travel_of

    leave = planned.ride_act == "leave"
    if planned.means == "walk":
        return Choice(walk=True, leave=leave), ""
    if planned.means == "own" or planned.ride_id:
        return Choice(ride_id=planned.ride_id, leave=leave), ""
    words = _s(planned.slots.by).casefold().strip()
    if not words:
        return Choice(leave=leave), ""
    if any(word in words for word in WALK_WORDS):
        return Choice(walk=True, leave=leave), ""
    rows = _party_rides(simulation, current)

    def names(row: Mapping[str, Any]) -> list[str]:
        ride = definition_of(simulation, ride_id_of(row))
        return [name.casefold() for name in (_s(row.get("name")), _s(ride.get("name")),
                                             ride_id_of(row).replace("_", " ")) if name]

    named = next((row for row in rows if any(name in words for name in names(row))), None)
    if named is not None:
        return Choice(ride_id=_s(named.get("item_id")), leave=leave), ""
    for role_words, roles in ((RIDE_WORDS, ("mount",)), (DRIVE_WORDS, ("wagon", "vehicle"))):
        if any(word in words for word in role_words):
            fitting = sorted((row for row in rows
                              if _s(definition_of(simulation, ride_id_of(row)).get("role")) in roles),
                             key=lambda row: (int(definition_of(simulation, ride_id_of(row)).get("pace") or 1000),
                                              _s(row.get("item_id"))))
            if fitting:
                return Choice(ride_id=_s(fitting[0].get("item_id")), leave=leave), ""
            return Choice(), "You have nothing with you to " + ("ride." if roles == ("mount",) else "drive.")
    known = next((ride for ride in _d(travel_of(simulation).get("rides")).values()
                  if _s(_d(ride).get("name")).casefold() and _s(_d(ride).get("name")).casefold() in words), None)
    if known is not None and not named_row(rows, _s(_d(known).get("id"))):
        return Choice(), f"You have no {_s(_d(known).get('name')).casefold()} with you."
    return Choice(leave=leave), ""  # words that name no ride of the world's: the default means


def _party_rides(simulation: Mapping[str, Any], current: str) -> list[dict[str, Any]]:
    """The rides this journey can take (sections 5 and 9): those with the party, and those waiting at the door the
    party went in by (inside, the outer place on the same ground; outside, here), which rejoin on the way out."""
    from app.apps.rpg.rules.rides import WAITING, place_of, ride_rows, rides_with_party
    from app.apps.rpg.rules.ways import indoors

    rows = list(rides_with_party(simulation))
    world = _d(_sections.world_model_of(simulation))
    inside = indoors(world, current)
    for row in ride_rows(simulation):
        kind, place = place_of(row)
        if kind != WAITING:
            continue
        if place == current or (inside and _same_ground(world, place, current)):
            rows.append(row)
    return sorted(rows, key=lambda row: _s(row.get("item_id")))


def _same_ground(world: Mapping[str, Any], outer: str, inner: str) -> bool:
    """Whether ``inner`` (a building or a site's room) lies on ``outer``'s ground: the same settlement, or the site."""
    places = _d(world.get("locations"))
    one, two = _d(places.get(outer)), _d(places.get(inner))
    settlement = _s(_d(one.get("land")).get("settlement"))
    return ((bool(settlement) and settlement == _s(_d(two.get("land")).get("settlement")))
            or (bool(_s(two.get("site_id"))) and _s(two.get("site_id")) in (outer, _s(one.get("site_id")))))


def _assignment(simulation: Mapping[str, Any], current: str, choice: Choice = DEFAULT) -> Any:
    from app.apps.rpg.rules.assignment import assign

    return assign(simulation, ride_id=choice.ride_id, walk=choice.walk, rows=_party_rides(simulation, current))


def _means(simulation: Mapping[str, Any], assignment: Any = None, current: str = "") -> Any:
    """The means the search moves the party by (travel-modes.md, sections 5 and 6): the ways every member's means can
    take, the slowest member's pace on each, and the party's footing; on foot into and out of buildings and sites'
    rooms, where the rides wait at the door."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.assignment import assign
    from app.apps.rpg.rules.ways import indoors
    from app.apps.rpg.session.turn.travel_search import Means

    if assignment is None:
        here = current or _s(_d(_sections.player_state_of(simulation)).get("location_id"))
        assignment = _assignment(simulation, here)
    hero = weather.protection(simulation)
    walking = assign(simulation, walk=True, rows=[])
    on_foot = Means(protects=walking.protects(hero), pace_on=walking.pace_on)
    if not assignment.used:
        return on_foot
    world = _d(_sections.world_model_of(simulation))
    doors = frozenset(place for place in _d(world.get("locations")) if indoors(world, place))
    return Means(ways=assignment.ways(), pace_on=assignment.pace_on, protects=assignment.protects(hero), doors=doors,
                 on_foot=on_foot)


def _camps(simulation: Mapping[str, Any]) -> tuple[bool, int]:
    from app.apps.rpg.rules import survival

    body = survival.body_of(simulation)
    return body.get("enabled") is not False, int(body.get("awake_minutes") or 0)


def _next_edge(graph: Any, simulation: Mapping[str, Any], current: str, target: str, minute: int,
               memo: Any = None, choice: Choice = DEFAULT) -> Any:
    """The next road on the soonest way from ``current`` to ``target`` (travel-modes.md, section 5), setting out at
    ``minute`` by the party's means; ``None`` when no way is open."""
    from app.apps.rpg.session.turn.travel_search import soonest

    if current == target:
        return None
    camps, awake = _camps(simulation)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=minute, awake=awake,
                    means=_means(simulation, _assignment(simulation, current, choice)), memo=memo, camps=camps)
    return found.edges[0] if found is not None and found.edges else None


def _first_road(graph: Any, simulation: Mapping[str, Any], current: str, target: str, minute: int | None = None) -> str:
    """The next place on the soonest way from ``current`` to ``target`` at ``minute`` (the clock's when None); ""
    when none."""
    edge = _next_edge(graph, simulation, current, target, clock_minute_of(simulation) if minute is None else minute)
    return edge.to_location if edge is not None else ""


def clock_minute_of(simulation: Mapping[str, Any]) -> int:
    clock = _d(_sections.environment_of(simulation)).get("absolute_minutes")
    return clock if isinstance(clock, int) and not isinstance(clock, bool) else 0


def _closed_on_the_way(graph: Any, simulation: Mapping[str, Any], current: str, target: str,
                       minute: int | None = None) -> str:
    """The line for the road that stops the way to ``target``: shut for the season (weather-and-seasons.md, 2.9) or
    needing a permit the hero does not hold (travel-modes.md, phase 3), the first such road on the way the seasons
    and permits alone block; "" when neither stands in the way."""
    starts = wayside_spot(current).ends if wayside_spot(current) is not None else (current,)
    for start in starts:
        way = _way(graph, simulation, start, target, minute, seasons=False, access=False)
        for here, there in zip([start, *(way or ())], way or ()):
            edges = [edge for edge in graph.outgoing(here) if edge.to_location == there]
            if edges and all(road_open(edge, simulation, minute) for edge in edges):
                whys = [road_open(edge, simulation, minute) for edge in edges]
                needs = next((why for why in whys if why.startswith(REQUIRES)), "")
                if needs and not any(why.startswith("closed:") for why in whys):
                    return _permit_line(simulation, needs.removeprefix(REQUIRES), graph.location_name(there))
                edge = next((edge for edge, why in zip(edges, whys) if why.startswith("closed:")), edges[0])
                return closed_line(edge, simulation, graph.location_name(there), minute)
    return ""


def _permit_line(simulation: Mapping[str, Any], need: str, name: str) -> str:
    """What the hero is told of a road that needs a permit they do not hold: its name and where it is sold."""
    from app.apps.rpg.rules.economy.staples import settlements
    from app.apps.rpg.rules.permits import permit_of

    permit = permit_of(simulation, need)
    if not permit:
        return f"The road to {name} needs leave you do not hold."
    world = _d(_sections.world_model_of(simulation))
    sold_in = _s(permit.get("sold_in"))
    office = settlements(world).get(sold_in, sold_in)  # a settlement that is not a place stands at its anchor
    town = _s(_d(_d(world.get("locations")).get(office)).get("name"))
    where = f" The permit office in {town} sells it." if town else ""
    return f"The road to {name} needs a permit you do not hold: {permit['name']}.{where}"


def _way(graph: Any, simulation: Mapping[str, Any], current: str, target: str, minute: int | None = None, *,
         seasons: bool = True, access: bool = True) -> list[str] | None:
    """The places on the way with the fewest roads from ``current`` to ``target`` by the roads open at ``minute``
    (``seasons`` False: the seasons' closures left out), to find the closure that blocks a way (``current`` left
    out, ``target`` last; [] when they are the same place); ``None`` when there is none."""
    previous: dict[str, str] = {current: ""}
    queue = deque([current])
    while queue:
        place = queue.popleft()
        if place == target:
            way = []
            while place != current:
                way.append(place)
                place = previous[place]
            return way[::-1]
        for edge in graph.outgoing(place):
            if edge.to_location not in previous and not road_open(edge, simulation, minute, seasons=seasons,
                                                                  access=access):
                previous[edge.to_location] = place
                queue.append(edge.to_location)
    return None


def resolve_travel(planned: PlannedAction, document: Mapping[str, Any], *, offer_stock: bool = True) -> TravelResolution:
    """The journey's changes and the facts the narrator is told, or a refusal (a counted turn; nothing else changes):
    asked first when the pack will not see it through, offering to stock up here when ``offer_stock`` and the
    provisions stall is here. A companion too ill to walk who waits here is taken along on the way to help
    (disease-and-medicine.md, section 8; ``session/turn/bed.py``)."""
    from app.apps.rpg.session.turn import bed

    bring, said = bed.brought(document, planned.target_id)
    if bring:
        from app.apps.rpg.foundation.state.reducer import reduce

        document = reduce(dict(document), bring)[0]
    went = _through_gates(planned, document, _resolve_travel(planned, document, offer_stock=offer_stock))
    if went.refused:
        return went
    if bring or said:  # taken along, or told that no way takes them too
        return replace(went, changes=[went.changes[0], *bring, *went.changes[1:]], lines=[*said, *went.lines])
    if went.died or went.destination != planned.target_id:
        return went
    along, said = bed.moved_along(document, went.destination, clock_minute(document) + int(went.minutes or 0))
    return replace(went, changes=[*went.changes, *along], lines=[*went.lines, *said]) if along else went


def _through_gates(planned: PlannedAction, document: Mapping[str, Any], went: TravelResolution) -> TravelResolution:
    """A journey by the party's own means into or out of a settlement under quarantine (disease-and-medicine.md,
    section 7, Q-533): asked about once, going in as going out, then made; leaving is an offence
    (``rules/crime/quarantine.py``), going in is none. The one journey a grave illness leaves is neither asked about
    nor an offence. A journey already asked about for the pack tells it with that, and one answer serves for both."""
    from app.apps.rpg.rules.crime.law import law_at
    from app.apps.rpg.rules.crime.quarantine import broke_out
    from app.apps.rpg.rules.politics.effective import quarantined
    from app.apps.rpg.rules.word.travel import settlement_of
    from app.apps.rpg.session.turn import bed
    from app.apps.rpg.session.turn.suggestions import card

    simulation = _d(_sections.simulation_state_of(document))
    shut = quarantined(simulation)
    asked = went.refused and any(_d(row.action).get("confirm_supplies") for row in went.choices)
    if not shut or (went.refused and not asked) or planned.means == "line" or planned.trip_act or any(
            change.type in {"trip_opened", "trip_moved"} for change in went.changes):  # a line has its own rule
        return went
    world = _d(_sections.world_model_of(simulation))
    here = settlement_of(world, _s(_d(_sections.player_state_of(simulation)).get("location_id")))
    there = settlement_of(world, planned.target_id if went.refused else went.destination or planned.target_id)
    leaving, entering = here != there and here in shut, here != there and there in shut
    if not (leaving or entering) or bed.to_help(document):
        return went
    if not went.refused and (planned.confirmed or planned.stop_at is not None):
        if not leaving:
            return went
        out = broke_out(simulation, turn_key=str(_sections.turn_count_of(document) + 1))
        return replace(went, changes=[went.changes[0], *out, *went.changes[1:]],
                       lines=["You leave a town under quarantine: that is an offence.", *went.lines] if out
                       else went.lines)
    lawful = bool(law_at(simulation))
    told = ("This town is under quarantine: no one may leave until the sickness here is over"
            + (", and going would be an offence." if lawful else ".")) if leaving else (
        "The town ahead is under quarantine: you may go in, but leaving before the sickness is over will be "
        "an offence.")
    if went.refused:
        return replace(went, lines=[told, *went.lines])
    goal = _place_name(simulation, planned.target_id)
    go = card(f"Go on to {goal} anyway", f"go to {goal} anyway", "move", planned.target_id)
    go = go.model_copy(update={"action": {**go.action, "confirm_supplies": True, **means_action(planned)}})
    counted = next(change for change in went.changes if isinstance(change, TurnCounted))
    return TravelResolution([counted], [told], refused=True, choices=(go,), target=planned.target_id)


def _resolve_travel(planned: PlannedAction, document: Mapping[str, Any], *, offer_stock: bool = True) -> TravelResolution:
    from app.apps.rpg.session.turn.passage_ride import line_named, resolve_line

    if not planned.means and planned.slots.by:  # the line's words name a line (travel-modes.md, section 11)
        here = _s(_d(_sections.player_state_of(_d(_sections.simulation_state_of(document)))).get("location_id"))
        fields, why = line_named(planned, _d(_sections.simulation_state_of(document)), here)
        if why:
            return TravelResolution([TurnCounted(turn_count=_sections.turn_count_of(document) + 1)], [why],
                                    refused=True)
        planned = planned.model_copy(update=fields) if fields else planned
    if planned.means == "line" or planned.trip_act:  # hired passage (travel-modes.md, section 10)
        return resolve_line(planned, document)
    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    counted = TurnCounted(turn_count=_sections.turn_count_of(document) + 1)
    graph = travel_graph_for_state(simulation)
    current = _s(_d(_sections.player_state_of(simulation)).get("location_id")) or _s(world.get("start_location_id"))
    target = planned.target_id
    name = _s(_d(locations.get(target)).get("name")) or target
    if target == current:
        return TravelResolution([counted], [f"You are already in {name}. " + _routes_line(graph, simulation, current)],
                                refused=True)
    from app.apps.rpg.session.turn.travel_search import Memo, soonest

    memo = Memo()  # edge times, once each within the turn (travel-modes.md, section 5)
    choice, why = choice_of(planned, simulation, current)
    assignment = _assignment(simulation, current, choice)
    why = why or assignment.refused
    if why:  # a named ride the party does not have, or one the hero cannot operate (section 6)
        return TravelResolution([counted], [why], refused=True)
    if assignment.left and not (choice.leave or choice.walk):  # a ride is never left silently (section 6)
        return _leave_first(simulation, counted, assignment, name, target, choice)
    camps, awake = _camps(simulation)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=clock_minute(document), awake=awake,
                    means=_means(simulation, assignment), memo=memo, camps=camps)
    if (found is None or not found.edges) and assignment.used and not choice.walk:
        on_foot = _assignment(simulation, current, Choice(walk=True))
        walked = soonest(graph, simulation, _starts(graph, current), target, minute=clock_minute(document),
                         awake=awake, means=_means(simulation, on_foot), memo=memo, camps=camps)
        if walked is not None and walked.edges:  # no way for the rides: leave them and walk, asked first
            return _walk_first(simulation, counted, assignment, name, target, walked.arrival)
    if found is None or not found.edges:
        closed = _closed_on_the_way(graph, simulation, current, target)
        return TravelResolution(
            [counted], [(closed or f"No road leads from here to {name}.") + " "
                        + _routes_line(graph, simulation, current)],
            refused=True)
    expiring = _expiring(simulation, assignment, clock_minute(document) + found.arrival)
    if expiring and not choice.leave:  # a hire that ends before the journey does (section 9)
        return _extend_first(simulation, counted, assignment, expiring, name, target, choice,
                             (clock_minute(document) + found.arrival) // 1440)
    if expiring:  # going without it: it stays here, and goes back to its seller when its day ends
        from app.apps.rpg.foundation.state.changes import RideMoved
        from app.apps.rpg.foundation.state.reducer import reduce

        sent = [RideMoved(item_id=row, place="parked", place_id=current) for row in expiring]
        document = reduce(dict(document), sent)[0]
        simulation = _d(_sections.simulation_state_of(document))
        assignment = _assignment(simulation, current, choice)
        found = soonest(graph, simulation, _starts(graph, current), target, minute=clock_minute(document),
                        awake=awake, means=_means(simulation, assignment), memo=memo, camps=camps)
        if found is None or not found.edges:
            return TravelResolution([counted], [f"Without the {_listed(assignment, expiring)} there is no way to "
                                                f"{name} from here."], refused=True)
    else:
        sent = []
    # An act played again up to a grave illness's minute was asked about when it was first played, as a whole.
    planned = planned if planned.stop_at is None else planned.model_copy(update={"confirmed": True})
    if not planned.confirmed:  # a tank that will run dry on the way is asked first (section 8)
        low = _fuel_first(simulation, counted, assignment, found, name, target, planned)
        if low is not None:
            return low
    leaving, left_lines = _left_behind(simulation, assignment, current)
    leaving = [*sent, *leaving]
    if sent:
        left_lines = [f"You leave the hired {_listed(assignment, expiring)} at "
                      f"{_place_name(simulation, current)}.", *left_lines]
    if leaving:
        from app.apps.rpg.foundation.state.reducer import reduce
        from app.apps.rpg.rules.economy.carrying import shortage

        after = reduce(dict(document), [change for change in leaving if change not in sent])[0]
        short = shortage(_d(_sections.simulation_state_of(after)), clock_minute(document) // 1440)
        if short > 0:  # goods must fit what stays with the party (section 6)
            return TravelResolution([counted], [
                f"Your goods need {short} bulk more than you can carry without the "
                f"{_listed(assignment, [change.item_id for change in leaving])}: sell, drop or leave some first."],
                refused=True)
        document = after
    if len(found.edges) > 1:
        went = _journey(document, graph, counted, current, target, memo=memo, choice=choice, stop_at=planned.stop_at)
    else:
        went = _leg(document, counted, current, target, turn_key=str(counted.turn_count), segment="road0",
                    edge=found.edges[0], choice=choice, stop_at=planned.stop_at)
    if leaving and not went.refused:
        went = replace(went, changes=[went.changes[0], *leaving, *went.changes[1:]],
                       lines=[*left_lines, *went.lines])
    if went.stopped and not went.minutes:  # the body can go not a step further: nothing to ask
        stuff = "water" if _short_need(document) == "thirst" else "food"
        return TravelResolution([counted], [f"You can go no further as you are: you need {stuff} first."],
                                refused=True)
    return went if planned.confirmed else _asked_first(document, went, name, offer_stock=offer_stock, planned=planned)


def means_action(planned: PlannedAction | None) -> dict[str, Any]:
    """The means fields of a travel action, for a card that goes on with the same means (section 11)."""
    if planned is None:
        return {}
    return {key: value for key, value in (("means", planned.means), ("ride_id", planned.ride_id),
                                          ("ride_act", planned.ride_act)) if value}


def travel_choices(document: Mapping[str, Any], target: str, *, group: str = "go", memo: Any = None) -> list[Any]:
    """The means to ``target`` as cards (travel-modes.md, sections 1 and 11), each with the formula's estimate "if
    nothing stops you": each ride the hero can operate (the fastest first: the default), then on foot. [] when the
    party has no ride to choose (the plain "Go to" card is the choice)."""
    from app.apps.rpg.rules.assignment import OPERATED_ROLES
    from app.apps.rpg.session.turn.suggestions import card
    from app.apps.rpg.session.turn.travel_search import Memo, soonest

    simulation = _d(_sections.simulation_state_of(document))
    current = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    rows = _party_rides(simulation, current)
    if not rows or not target or target == current:
        return []
    goal = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(target)).get("name")) or target
    graph = travel_graph_for_state(simulation)
    memo = memo if memo is not None else Memo()
    camps, awake = _camps(simulation)
    minute = clock_minute(document)

    def estimate(choice: Choice) -> int | None:
        assignment = _assignment(simulation, current, choice)
        if assignment.refused or assignment.left and not choice.walk:
            return None
        found = soonest(graph, simulation, _starts(graph, current), target, minute=minute, awake=awake,
                        means=_means(simulation, assignment), memo=memo, camps=camps)
        return found.arrival if found is not None and found.edges else None

    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    operable = sorted((row for row in rows if _s(definition_of(simulation, ride_id_of(row)).get("role"))
                       in OPERATED_ROLES),
                      key=lambda row: (int(definition_of(simulation, ride_id_of(row)).get("pace") or 1000),
                                       _s(row.get("item_id"))))
    cards = []
    for row in operable:
        took = estimate(Choice(ride_id=_s(row.get("item_id"))))
        if took is None:
            continue
        name = (_s(row.get("name")) or "ride").casefold()
        verb = "Ride" if _s(definition_of(simulation, ride_id_of(row)).get("role")) == "mount" else "Drive"
        made = card(f"{verb} your {name} to {goal} (about {_took(took)})", f"I {verb.lower()} my {name} to {goal}.",
                    "move", target, group=group)
        cards.append(made.model_copy(update={"action": {**made.action, "means": "own",
                                                        "ride_id": _s(row.get("item_id"))}}))
    walked = estimate(Choice(walk=True))
    if walked is not None:
        made = card(f"Walk to {goal} (about {_took(walked)})", f"I walk to {goal}.", "move", target, group=group)
        cards.append(made.model_copy(update={"action": {**made.action, "means": "walk"}}))
    return cards


def _place_name(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place)).get("name")) or place


def _expiring(simulation: Mapping[str, Any], assignment: Any, arrival_minute: int) -> list[str]:
    """The hired rides going with the party whose hire ends before the projected arrival's day (section 9)."""
    from app.apps.rpg.rules.economy.carrying import HIRED_UNTIL, is_hired
    from app.apps.rpg.rules.rides import ride_rows

    day = arrival_minute // 1440
    rows = {_s(row.get("item_id")): row for row in ride_rows(simulation)}
    return [row for row in assignment.used if row in rows and is_hired(rows[row])
            and int(rows[row].get(HIRED_UNTIL) or 0) < day]


def _extend_first(simulation: Mapping[str, Any], counted: TurnCounted, assignment: Any, expiring: list[str],
                  goal: str, target: str, choice: Choice, arrival_day: int) -> TravelResolution:
    """Asked first (section 9): a hired ride would have to go back before the party arrives."""
    from app.apps.rpg.rules.economy.carrying import HIRED_UNTIL
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows
    from app.apps.rpg.session.turn.suggestions import card

    rows = {_s(row.get("item_id")): row for row in ride_rows(simulation)}
    first = expiring[0]
    days = max(1, arrival_day - int(rows[first].get(HIRED_UNTIL) or 0))
    price = int(definition_of(simulation, ride_id_of(rows[first])).get("hire") or 0) * days
    name = assignment.names.get(first, first).casefold()
    plural = "s" if days > 1 else ""
    extend = card(f"Hire it for {days} more day{plural} ({coins(price, simulation)})", f"hire the {name} for "
                  f"{days} more day{plural}", "ride", first, ride_act="extend", quantity=days)
    go = card(f"Go to {goal} without it", f"go to {goal} without the {name}", "move", target)
    go = go.model_copy(update={"action": {**go.action, "ride_act": "leave",
                                          **({"ride_id": choice.ride_id} if choice.ride_id not in expiring
                                             and choice.ride_id else {}),
                                          **({"means": "walk"} if choice.walk else {})}})
    return TravelResolution([counted], [f"The hired {name} must go back before you reach {goal}: hire it for "
                                        f"{days} more day{plural} ({coins(price, simulation)})?"],
                            refused=True, choices=(extend, go), target=target)


def _fuel_first(simulation: Mapping[str, Any], counted: TurnCounted, assignment: Any, found: Any, goal: str,
                target: str, planned: PlannedAction) -> TravelResolution | None:
    """Asked first (section 8): a powered ride whose tank will run dry before the journey's end, with what going on
    means and where to fill up here."""
    from app.apps.rpg.rules.economy.trade import offers_of, sellers_here
    from app.apps.rpg.rules.rides import fuel_left, ride_rows
    from app.apps.rpg.session.turn.suggestions import card

    operated = sum(marching_minutes(minutes) for minutes in found.minutes)
    rows = {_s(row.get("item_id")): row for row in ride_rows(simulation)}
    short = [(fuel_left(rows[row], assignment.figures.get(row) or {}), row) for row in assignment.operated
             if row in rows and 0 <= fuel_left(rows[row], assignment.figures.get(row) or {}) < operated]
    if not short:
        return None
    at, row = min(short)
    name = assignment.names.get(row, row).casefold()
    go = card(f"Go on to {goal} anyway", f"go to {goal} anyway", "move", target)
    go = go.model_copy(update={"action": {**go.action, "confirm_supplies": True, **means_action(planned)}})
    cards = [go]
    tank = next(((provider, offer) for provider in sellers_here(simulation) for offer in offers_of(simulation, provider)
                 if _s(offer.get("service_kind")) == "tank_fuel"), None)
    if tank is not None:
        fill = card(f"Fill the {name}'s tank here", f"fill the {name}'s tank", "buy",
                    _s(tank[1].get("offer_id")), second_target_id=_s(tank[0].get("provider_id")))
        cards.insert(0, fill)
    return TravelResolution([counted], [f"The {name} runs dry about {_took(at)} along the way; from there you would "
                                        f"go on without it."], refused=True, choices=tuple(cards), target=target)


def _listed(assignment: Any, rows: list[str]) -> str:
    names = [assignment.names.get(row, row).casefold() for row in rows]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _left_behind(simulation: Mapping[str, Any], assignment: Any, current: str) -> tuple[list[StateChange], list[str]]:
    """The rides left where the party sets out, by the player's choice (section 6): parked here, with a line; none
    from inside (they wait at the door already) or from a spot on a road."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.rules.rides import WITH_PARTY, place_of, rides_with_party
    from app.apps.rpg.rules.ways import indoors

    world = _d(_sections.world_model_of(simulation))
    with_party = {_s(row.get("item_id")) for row in rides_with_party(simulation) if place_of(row)[0] == WITH_PARTY}
    rows = [row for row in assignment.left if row in with_party]
    if not rows or indoors(world, current):
        return [], []
    place = _s(_d(_d(world.get("locations")).get(current)).get("name")) or current
    return ([RideMoved(item_id=row, place="parked", place_id=current) for row in rows],
            [f"You leave the {_listed(assignment, rows)} at {place}."])


def _leave_first(simulation: Mapping[str, Any], counted: TurnCounted, assignment: Any, goal: str, target: str,
                 choice: Choice) -> TravelResolution:
    """Asked first (section 6): a wagon or vehicle no one is left to operate would be left here."""
    from app.apps.rpg.session.turn.suggestions import card

    left = _listed(assignment, list(assignment.left))
    verb = "drive" if any(assignment.role(row) in ("wagon", "vehicle") for row in assignment.left) else "lead"
    leave = card(f"Leave the {left} here and go to {goal}", f"go to {goal}, leaving the {left}", "move", target)
    leave = leave.model_copy(update={"action": {**leave.action, "ride_act": "leave",
                                                **({"ride_id": choice.ride_id} if choice.ride_id else {})}})
    cards = [leave]
    first = assignment.left[0]
    if assignment.role(first) in ("wagon", "vehicle"):
        drive = card(f"Drive the {assignment.names.get(first, first).casefold()} to {goal}",
                     f"drive the {assignment.names.get(first, first).casefold()} to {goal}", "move", target)
        cards.append(drive.model_copy(update={"action": {**drive.action, "means": "own", "ride_id": first}}))
    return TravelResolution([counted], [f"No one is left to {verb} the {left}: leave it here?"], refused=True,
                            choices=tuple(cards), target=target)


def _walk_first(simulation: Mapping[str, Any], counted: TurnCounted, assignment: Any, goal: str, target: str,
                arrival: int) -> TravelResolution:
    """Asked first (section 6): the way is no road for the party's rides; on foot it goes."""
    from app.apps.rpg.session.turn.suggestions import card

    current = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(current)).get("name")) or current
    stay = [row for row in assignment.used if assignment.role(row) in ("wagon", "vehicle")]
    rides = _listed(assignment, stay or list(assignment.used))
    walk_card = card(f"Walk to {goal}", f"walk to {goal}", "move", target)
    walk_card = walk_card.model_copy(update={"action": {**walk_card.action, "means": "walk"}})
    said = (f"The way to {goal} is no road for the {rides}. Leave {'it' if len(stay) == 1 else 'them'} at {place} "
            f"and walk ({_took(arrival)})?" if stay else
            f"The way to {goal} is no road for the {rides}: lead {'it' if len(assignment.used) == 1 else 'them'} "
            f"and walk ({_took(arrival)})?")
    return TravelResolution([counted], [said], refused=True, choices=(walk_card,), target=target)


def _short_need(document: Mapping[str, Any]) -> str:
    """The need going without has gone furthest on (thirst at a tie)."""
    from app.apps.rpg.rules import survival

    stages = survival.stages(_d(_sections.simulation_state_of(document)))
    return max(stages, key=lambda need: (stages[need], need == "thirst"))


def _asked_first(document: Mapping[str, Any], went: TravelResolution, goal: str, *,
                 offer_stock: bool = True, planned: PlannedAction | None = None) -> TravelResolution:
    """Asking first (needs.md): a journey the pack will not see through (a need critical by its end, or death on the
    way), with going without's effects on, is refused once with what would happen and the cards that answer."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import survival
    from app.apps.rpg.session.turn.suggestions import card

    simulation = _d(_sections.simulation_state_of(document))
    if went.refused or survival.going_without(simulation) <= 0:
        return went
    before = survival.stages(simulation)
    after = survival.stages(_d(_sections.simulation_state_of(reduce(dict(document), went.changes)[0])))
    worse = {need: stage for need, stage in after.items() if stage > before[need] and stage > 0}
    if not worse and not went.died and not went.stopped:
        return went
    ranked = after if went.stopped else worse  # a stop: the need that stopped the road has gone furthest
    need = (("thirst" if went.died == "parched" else "hunger") if went.died
            else max(ranked, key=lambda key: (ranked[key], key == "thirst")))
    stuff = "water" if need == "thirst" else "food"
    day = went.critical_at.get(need, 0) // 1440
    when = DAYS[day] if day < len(DAYS) else f"day {day + 1}"
    short = (f"Your {stuff} will run out on the {when} day" if before[need] == 0
             else f"You have no {stuff} to mend it")
    state = {"hunger": "starving", "thirst": "parched"}[need]
    worse_off = {2: " and weakened", 3: " and weakened", 4: ", weakened and failing"}.get(after[need], "")
    if went.died:
        told = f"{short}; you would not live to reach {goal}."
    elif went.stopped:
        told = f"{short}; you would have to stop on the road, {state}{worse_off}, before you reach {goal}."
    else:
        told = f"{short}; you would arrive {state}{worse_off}."
    counted = next(change for change in went.changes if isinstance(change, TurnCounted))
    go = card(f"Go on to {goal} anyway", f"go to {goal} anyway", "move", went.target)
    go = go.model_copy(update={"action": {**go.action, "confirm_supplies": True, **means_action(planned)}})
    cards, stock = [go], {}
    if offer_stock:
        stock = shortfall(document, went.target, planned)
        if not _affordable(document, stock):  # nothing of it the purse runs to: only going on, or staying
            stock = {}
        if stock.get("ration") or stock.get("waterskin"):
            bought = ", ".join(f"{count} {name}{'s' if count > 1 else ''}"
                               for name, count in (("ration", stock["ration"]), ("waterskin", stock["waterskin"]))
                               if count)
            from app.apps.rpg.rules.economy.trade import coins

            buy = card(f"Buy what the road needs: {bought}, {coins(stock['copper'], simulation)}",
                       f"buy what the road to {goal} needs", "buy")
            cards.insert(0, buy.model_copy(update={"action": {**buy.action, "for_journey": went.target}}))
    return TravelResolution([counted], [told], refused=True, choices=tuple(cards), target=went.target,
                            critical_at=went.critical_at, short_of=need, stock=stock)


STOCK_MOST = 10  # the most rations, and waterskins, stocked up for one journey (MOST_AT_ONCE)


def _staples_here(simulation: Mapping[str, Any]) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    """The provisions stall's ration and waterskin offers where the hero stands, by staple."""
    from app.apps.rpg.rules.economy.staples import is_stall
    from app.apps.rpg.rules.economy.trade import offers_of, sellers_here

    found: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for provider in sellers_here(simulation):
        if is_stall(_s(provider.get("provider_id"))):
            for offer in offers_of(simulation, provider):
                if _s(offer.get("offer_key")) in {"ration", "waterskin"}:
                    found[_s(offer.get("offer_key"))] = (provider, offer)
    return found


def shortfall(document: Mapping[str, Any], target: str, planned: PlannedAction | None = None) -> dict[str, int]:
    """What the road to ``target`` lacks (needs.md, stocking up): the fewest waterskins, then rations, from the stall
    here that keep it from being asked first, at most ``STOCK_MOST`` of each, and their price in copper; {} when the
    stall is not here."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.economy.trade import bought_items, copper, full_skins, price_of

    simulation = _d(_sections.simulation_state_of(document))
    staples = _staples_here(simulation)
    if not staples:
        return {}
    need = {"ration": 0, "waterskin": 0}
    trial: Mapping[str, Any] = document
    plan = (planned.model_copy(update={"confirmed": False, "target_id": target}) if planned is not None
            else PlannedAction(mechanic="travel", target_id=target))
    for _ in range(2 * STOCK_MOST):
        went = resolve_travel(plan, trial, offer_stock=False)
        if not (went.refused and went.choices):
            break
        key = "waterskin" if went.short_of == "thirst" else "ration"
        if key not in staples or need[key] >= STOCK_MOST:
            break
        need[key] += 1
        offer = _d(_l(_d(staples[key][1].get("effects")).get("items_added"))[0])
        # As buying it would make it (``trade.bought_items``), so what the trial carries is what the hero would.
        added: list[StateChange] = bought_items(_d(_sections.simulation_state_of(trial)), offer,
                                                label=_s(offer.get("name")), count=1,
                                                offer_copper=copper(_d(staples[key][1].get("price"))))
        if key == "waterskin":
            added += full_skins(_d(_sections.simulation_state_of(trial)), 1)
        trial, _ = reduce(trial, added, owned=trial is not document)  # the first reduce makes the trial's own copy
    price = sum(price_of(simulation, *staples[key])[0] * count for key, count in need.items() if count)
    return {**need, "copper": price}


def _affordable(document: Mapping[str, Any], stock: Mapping[str, int]) -> bool:
    """Whether the purse buys at least one of what the road lacks: else stocking up is not offered (it would only be
    refused)."""
    from app.apps.rpg.rules.economy.trade import price_of, purse

    simulation = _d(_sections.simulation_state_of(document))
    staples = _staples_here(simulation)
    prices = [price_of(simulation, *staples[key])[0] for key in ("ration", "waterskin") if stock.get(key) and key in staples]
    return bool(prices) and min(prices) <= purse(simulation)


def stock_up(document: Mapping[str, Any], target: str) -> tuple[list[StateChange], list[str], bool]:
    """Buying what the road to ``target`` needs from the stall here, as far as the purse goes, in one turn (needs.md):
    the purchases' changes and lines, and whether nothing could be bought."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.economy.trade import buy

    simulation = _d(_sections.simulation_state_of(document))
    staples = _staples_here(simulation)
    stock = shortfall(document, target)
    if not staples or not (stock.get("ration") or stock.get("waterskin")):
        return [], ["The road ahead needs nothing more than you carry." if staples
                    else "No one here sells provisions for the road."], True
    changes: list[StateChange] = []
    lines: list[str] = []
    bought = dict(document)
    for key in ("waterskin", "ration"):
        if not stock.get(key):
            continue
        provider, offer = staples[key]
        outcome = buy(_d(_sections.simulation_state_of(bought)), _s(offer.get("offer_id")),
                      _s(provider.get("provider_id")), stock[key])
        if outcome is None:
            continue
        lines += outcome.lines
        if not outcome.refused:
            changes += outcome.changes
            bought, _ = reduce(bought, outcome.changes)
    return changes, lines, not changes


DAYS = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh")


def _journey(document: Mapping[str, Any], graph: Any, counted: TurnCounted, current: str,
             target: str, *, memo: Any = None, choice: Choice = DEFAULT, stop_at: int | None = None
             ) -> TravelResolution:
    """The way to a place further off, one turn: road by road, stopping where a quest's place is reached or the road
    is barred (a dangerous road's creature where the hero would pass), after ``MOST_ROADS`` roads, or at ``stop_at``."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.exploration import room_waits
    from app.apps.rpg.rules.pressures import road_encounter
    from app.apps.rpg.rules.wayside import due as wayside_due

    goal = _s(_d(_d(_d(_sections.world_model_of(_d(_sections.simulation_state_of(document)))).get("locations"))
                 .get(target)).get("name")) or target
    changes: list[StateChange] = [counted]
    quest_lines: list[str] = []
    seen: list[str] = []  # who is where the journey ends
    from app.apps.rpg.rules import survival

    minutes, here, travelled, passed = 0, current, dict(document), ""
    ride_lines: list[str] = []  # each said once: who rides what, rides waiting at a door
    told = ""
    critical: dict[str, int] = {}
    setting_out = clock_minute(document)
    for index in range(MOST_ROADS):
        # each road again at the minute the hero reaches it: a pass shut for the season stops the way (2.9)
        on = _d(_sections.simulation_state_of(travelled))
        if index and stop_at is not None and setting_out + minutes >= stop_at:  # a grave illness begins here
            return TravelResolution(changes, [f"You set out for {goal} and stop at {passed}, {_took(minutes)} on.",
                                              *ride_lines, *seen, *quest_lines], minutes=minutes, destination=here,
                                    quest_lines=quest_lines, target=target, critical_at=critical,
                                    ride_lines=ride_lines, ill=True)
        road = _next_edge(graph, on, here, target, setting_out + minutes, memo, choice)
        step = road.to_location if road is not None else ""
        if not step:
            closed = _closed_on_the_way(graph, on, here, target, setting_out + minutes)
            if index and closed:
                told = f"You set out for {goal} and stop at {passed}, {_took(minutes)} on. {closed}"
            break
        leg = _leg(travelled, None, here, step, turn_key=str(counted.turn_count), segment=f"road{index}",
                   gone=minutes, edge=road, choice=choice, stop_at=stop_at)
        if index:  # unasked, a later road that reaches a new stage (death too) waits for the hero's word
            was = survival.stages(_d(_sections.simulation_state_of(travelled)))
            now = survival.stages(_d(_sections.simulation_state_of(reduce(dict(travelled), leg.changes)[0])))
            if leg.died or leg.stopped or any(now[need] > was[need] for need in now):
                told = (f"You set out for {goal} and stop at {passed}, {_took(minutes)} on: the road on would be "
                        "too hard on you as you are.")
                break
        if leg.died:
            changes += leg.changes
            minutes += leg.minutes
            return TravelResolution(changes, [*leg.lines, *quest_lines], minutes=minutes, destination="",
                                    quest_lines=quest_lines, died=leg.died, target=target,
                                    critical_at={need: at + minutes - leg.minutes for need, at in leg.critical_at.items()})
        for need, at in leg.critical_at.items():
            critical.setdefault(need, minutes + at)
        if leg.stopped or leg.halted or leg.ill:
            return TravelResolution([*changes, *leg.changes], [*leg.lines, *quest_lines], minutes=minutes + leg.minutes,
                                    destination=leg.destination, quest_lines=quest_lines, target=target,
                                    critical_at=critical, stopped=leg.stopped, halted=leg.halted, ill=leg.ill,
                                    ride_lines=[*ride_lines, *leg.ride_lines])
        changes += leg.changes
        quest_lines += leg.quest_lines
        ride_lines += [line for line in leg.ride_lines if line not in ride_lines]
        minutes += leg.minutes
        seen = [line for line in leg.lines if line.startswith("Here: ")]
        travelled, _ = reduce(dict(travelled), leg.changes)
        here = step
        arrived = _d(_sections.simulation_state_of(travelled))
        passed = _s(_d(_d(_d(_sections.world_model_of(arrived)).get("locations")).get(step)).get("name")) or step
        if step == target:
            told = f"You {leg.verb} to {goal}; the way takes {_took(minutes)}."
            break
        quested = any(change.type.startswith("quest_") for change in leg.changes)  # a quest's place reached
        # ... or a site's room that holds its encounter or hazard: rooms are met one by one (EV-10); or the region's
        # wayside encounter the roll draws there (encounters.md, Q-86 to Q-90).
        if (quested or road_encounter(arrived, turn_key=str(counted.turn_count)) or room_waits(arrived)
                or wayside_due(arrived, turn_key=str(counted.turn_count)) is not None):
            told = f"You set out for {goal} and stop at {passed}, {_took(minutes)} on."
            break
    if not told:
        told = f"You set out for {goal}; after {_took(minutes)} on the road you are at {passed}."
    return TravelResolution(changes, [told, *ride_lines, *seen, *quest_lines], minutes=minutes, destination=here,
                            quest_lines=quest_lines, target=target, critical_at=critical, ride_lines=ride_lines)


def _leg(document: Mapping[str, Any], counted: TurnCounted | None, current: str, target: str, *, turn_key: str,
         segment: str, gone: int = 0, edge: Any = None, choice: Choice = DEFAULT,
         stop_at: int | None = None) -> TravelResolution:
    """One road, from ``current`` to the neighbouring ``target``: the waterskin filled where water is free, the road
    walked (``walk``: meals, camps), and its changes (the turn counted, when ``counted`` is given) and what the hero
    sees there; or, when the body can go no further, a stop on the road (``stopped``, at the ``wayside_id`` spot as
    far along as the hero came). From a spot on the road, the rest of the way to one of its ends. ``gone``: the
    minutes the turn's earlier roads took (the clock moves only at the turn's world tick)."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.assignment import HERO, assign
    from app.apps.rpg.rules.ways import indoors

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    name = _s(_d(locations.get(target)).get("name")) or target
    # Rides wait at a building's or a site's door and rejoin when the party moves on from there (section 5).
    door = indoors(world, current) or indoors(world, target)
    rejoined = [] if door else _rejoined(simulation, current)
    if rejoined:
        document = reduce(dict(document), rejoined)[0]
        simulation = _d(_sections.simulation_state_of(document))
    assignment = (assign(simulation, walk=True, rows=[]) if door else _assignment(simulation, current, choice))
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
    road, going = edge_minutes(simulation, route, target, now, way=way, means_k=means.pace_on(way),
                               protects=means.protects)
    paced = _calm_minutes(simulation, route, means.pace_on(way))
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
        return TravelResolution(changes, [*ride_lines, *_road_lines(walked)], minutes=minutes, destination=here,
                                target=target, critical_at=walked.critical_at, ride_lines=ride_lines, halted=True)
    if walked.stopped or walked.ill:
        return _stopped(document, counted, body, passing, walked, current, (start_end, target), driven.along, name,
                        route_id)
    if walked.died:
        return TravelResolution([*([counted] if counted is not None else []), *body, passing],
                                [f"On the road to {name} you have nothing left to eat or drink."], minutes=minutes,
                                died=walked.died, target=target, critical_at=walked.critical_at)
    simulation = _d(_sections.simulation_state_of(reduce(dict(document), body)[0]))  # the hero as they arrive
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
    here = routines.described(simulation, present, now + minutes, since=now, hero_at=target)
    # The place's own description reaches the narrator with the scene (runtime_state.current_scene).
    verb = _verb(assignment)
    lines = [f"You {verb} to {name}; the road takes {_took(minutes)}.", *ride_lines]
    lines += _going_lines(going, paced, road)
    lines += ["You catch the rain in your waterskin on the way."] if caught else []
    lines += _road_lines(walked)
    lines += customs_lines
    if here:
        lines.append(f"Here: {', '.join(here)}.")
    from app.apps.rpg.rules.population import crowd_line

    lines += crowd_line(simulation, target, now + minutes)
    return TravelResolution(changes, [*lines, *quest_lines], minutes=minutes, destination=target,
                            quest_lines=quest_lines, target=target, critical_at=walked.critical_at,
                            ride_lines=ride_lines, verb=verb)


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
                                  protects=means.protects)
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
    """How the hero went (section 13): riding a mount, driving a wagon or vehicle, else travelling."""
    from app.apps.rpg.rules.assignment import HERO

    seat = assignment.seat_of(HERO)
    if seat.how != "operate":
        return "travel"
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
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.ways import K, half_up, minutes_of

    base = minutes_of(route)
    return max(1, half_up(base * amount(simulation, "time_pace") * means_k, 100 * K)) if base else 0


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
                                          *_road_lines(walked)], minutes=walked.minutes, destination=here,
                                target=road[1], critical_at=walked.critical_at, ill=True)
    stages = survival.stages(_d(_sections.simulation_state_of(reduce(dict(document), changes)[0])))
    need = max(stages, key=lambda key: (stages[key], key == "thirst"))
    state = {"hunger": "starving", "thirst": "parched"}[need]
    worse_off = {2: " and weakened", 3: " and weakened", 4: ", weakened and failing"}.get(stages[need], "")
    lines = [f"On the road to {goal} you can go no further, {state}{worse_off}: you stop where you are, "
             f"{_took(walked.minutes)} on."]
    lines += _road_lines(walked)
    return TravelResolution(changes, lines, minutes=walked.minutes, destination=here, target=road[1],
                            critical_at=walked.critical_at, stopped=True)


def _took(minutes: int) -> str:
    """A road's time as the narrator is told it: minutes under ten hours, then hours, then days and hours."""
    if minutes < 600:
        return f"{minutes} minutes"
    days, hours = divmod(round(minutes / 60), 24)
    if not days:
        return f"{hours} hours"
    return f"{days} day{'s' if days > 1 else ''}" + (f" and {hours} hour{'s' if hours > 1 else ''}" if hours else "")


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


def _road_lines(walked: Walked) -> list[str]:
    """What the road did, in words (needs.md): the nights camped, and what was eaten and drunk from the pack."""
    lines = []
    if walked.camps:
        lines.append(f"You camp {walked.camps} night{'s' if walked.camps > 1 else ''} on the way.")
    if walked.used:
        lines.append("From your pack: " + ", ".join(f"{name} x{count}" for name, count in walked.used.items()) + ".")
    return lines


__all__ = ["TravelResolution", "resolve_travel"]
