"""How the hero goes: the roads from here, the means chosen, how long a day's marching is, and what stands in the way."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from app.apps.rpg.foundation.safe_values import copy_state, safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.reads import place_name
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival, weather
from app.apps.rpg.rules.assignment import assign, named_row
from app.apps.rpg.rules.economy.staples import settlements
from app.apps.rpg.rules.meals.feed import feed
from app.apps.rpg.rules.nature.known import road_line
from app.apps.rpg.rules.permits import permit_of
from app.apps.rpg.rules.powers import wards
from app.apps.rpg.rules.rest import NIGHT_MINUTES, night
from app.apps.rpg.rules.rides import WAITING, place_of, rides_with_party, travel_of
from app.apps.rpg.rules.ways import indoors
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel_search import Means, soonest
from app.apps.rpg.world.map_wayside import wayside_spot
from app.apps.rpg.world.travel_graph import CLOSED_BY, REQUIRES, WARDED, closed_line, road_open
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_TICK = 10
MOST_ROADS = 4  # the roads one turn's journey takes before the hero stops to look around ...
A_SHORT_WALK = 60  # the longest walk from a town's door that asks its counters before the pack
A_SHORT_WAY = 240  # ... unless the way so far is under four hours: a city's streets are many short roads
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
    verb: str = "travel"  # how the hero went: "ride", "drive", "walk" or "travel" (carried, or by a line)
    camps: int = 0  # the nights slept on the way
    used: dict[str, int] = field(default_factory=dict)  # what was eaten and drunk from the pack on it, by name
    toll_lines: list[str] = field(default_factory=list)  # what a border took of the hero's goods on it
    turned_away: bool = False  # refused at the door they were dressed for: the hero ends at ``destination``
    halted: bool = False  # the journey ends short at ``destination`` (a ride ran dry with no one left to go on)
    rolls: tuple[dict[str, Any], ...] = ()  # the dice of a closed road crossed (living-nature.md, 4.4)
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
    days, part = divmod(max(0, road_minutes), 1440)
    return max(1, days * (1440 - NIGHT_MINUTES) + min(part, 1440 - NIGHT_MINUTES)) if road_minutes else 0


def walk(document: Mapping[str, Any], *, march: int, now: int, turn_key: str, segment: str,
         under: Any = None, activity: str = "road", member_activities: Mapping[str, str] | None = None,
         sleep: str = "camp", aboard: bool = False, stop_at: int | None = None, setting_out: bool = False) -> Walked:
    """``march`` minutes of road from ``now``: in stops of at most four hours, eating and drinking from the pack
    before each so no need ends one past warning, and camping a night once the hero has been awake sixteen hours
    while more than four hours of road remain. Stops where the body can go no further (``survival.elapse``'s
    "road": before health would start to drain, or a minute short of death once it drains): never in a death. The
    sky over ``under`` (``weather.Under``: the road's region) reaches each hour and each camp. On the move the hero's
    body is at ``activity`` (``road`` walking or riding, ``awake`` driving or carried) and each member's at theirs
    (``member_activities``: travel-modes.md, section 7). Carried by a line, a night is slept aboard (``sleep``:
    ``room`` in a berth, ``camp`` without one), ``aboard`` under the line's roof when it has one. ``stop_at``: the
    minute the march is stopped at, short of its end (``ill``), needs on or off. ``setting_out``: where the hero stands
    is where it begins, so a walk of an hour at most from a town asks its counters first (after-hollowmere-plan.md, 3)."""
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
        had = feed(sim, minutes=minutes, activity=doing, now=now + ran, roll_key=key, road=True,
                   in_town=setting_out and not step and march <= A_SHORT_WALK, member_activities=member_activities)
        fed = had.changes
        doc, _ = reduce(doc, fed, owned=True)
        for name, count in had.used.items():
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
    """Where water is free, setting out: the waterskin filled, and the members with the hero drink their fill."""
    simulation = _d(_sections.simulation_state_of(document))
    if not survival.fills_freely(simulation, location_id):
        return []
    return [*survival.filled(simulation), *survival.members_drink(simulation)[0]]


def _route(world_model: Mapping[str, Any], origin: str, target: str, route_id: str = "") -> dict[str, Any]:
    """The world's route ``route_id`` (travel-modes.md, section 5), else the first between two places ({} when the
    world names none)."""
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
              if not road_open(edge, simulation, events="known")])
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
    to operate are left there, the player's choice when asked. ``events``: whether the roads a flood or a fire has left
    slow are taken as they are, or as the hero knows them (what is told beforehand); ``cross``: the closed road they
    get through all the same (living-nature.md, 4.4)."""
    ride_id: str = ""
    walk: bool = False
    leave: bool = False
    events: str = "truth"
    cross: str = ""


DEFAULT = Choice()  # the party's default means: the hero's fastest ride, else on foot


WALK_WORDS = ("walk", "on foot", "by foot", "afoot", "hike")
RIDE_WORDS = ("ride", "riding", "saddle")
DRIVE_WORDS = ("drive", "driving")


def choice_of(planned: PlannedAction, simulation: Mapping[str, Any], current: str) -> tuple[Choice, str]:
    """The means of ``planned`` (section 11): the action's own (a card, the map), else the line's words
    (``slots.by``) matched to the party's rides by name and role; the reading's guess is not trusted. Unsaid, the
    party's default. A ride named that the party does not have is refused with the reason."""
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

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
            return Choice(), "You have nothing with you to " + ("ride." if roles == ("mount",) else "drive.") + _left_at(simulation, roles)
    known = next((ride for ride in _d(travel_of(simulation).get("rides")).values()
                  if _s(_d(ride).get("name")).casefold() and _s(_d(ride).get("name")).casefold() in words), None)
    if known is not None and not named_row(rows, _s(_d(known).get("id"))):
        return Choice(), f"You have no {_s(_d(known).get('name')).casefold()} with you."
    return Choice(leave=leave), ""  # words that name no ride of the world's: the default means


def _left_at(simulation: Mapping[str, Any], roles: tuple[str, ...]) -> str:
    """Where the hero's own rides of these roles stand, when none is with them (" Your riding horse waits at ...")."""
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, ride_rows

    left = [f"your {(_s(row.get('name')) or 'ride').casefold()} is at {place_name(simulation, place_of(row)[1])}"
            for row in ride_rows(simulation) if place_of(row)[1] and row.get("stolen") is not True
            and _s(definition_of(simulation, ride_id_of(row)).get("role")) in roles]
    told = "; ".join(left)
    return f" {told[0].upper()}{told[1:]}." if told else ""


def _party_rides(simulation: Mapping[str, Any], current: str) -> list[dict[str, Any]]:
    """The rides this journey can take (sections 5 and 9): those with the party, and those waiting at the door the
    party went in by (inside, the outer place on the same ground; outside, here), which rejoin on the way out."""
    from app.apps.rpg.rules.rides import ride_rows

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
    return assign(simulation, ride_id=choice.ride_id, walk=choice.walk, rows=_party_rides(simulation, current))


def _means(simulation: Mapping[str, Any], assignment: Any = None, current: str = "") -> Any:
    """The means the search moves the party by (travel-modes.md, sections 5 and 6): the ways every member's means can
    take, the slowest member's pace on each, and the party's footing; on foot into and out of buildings and sites'
    rooms, where the rides wait at the door."""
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
    body = survival.body_of(simulation)
    return body.get("enabled") is not False, int(body.get("awake_minutes") or 0)


def _next_edge(graph: Any, simulation: Mapping[str, Any], current: str, target: str, minute: int,
               memo: Any = None, choice: Choice = DEFAULT) -> Any:
    """The next road on the soonest way from ``current`` to ``target`` (travel-modes.md, section 5), setting out at
    ``minute`` by the party's means; ``None`` when no way is open."""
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
    """The line for the road that stops the way to ``target``: shut for the season (weather-and-seasons.md, 2.9), by a
    flood or a fire the hero knows of (living-nature.md, 4.3),
    needing a permit the hero does not hold (travel-modes.md, phase 3) or barred by a ward (powers.md, section 10), the
    first such road on the way these alone block; "" when none stands in the way."""
    spot = wayside_spot(current)
    starts: tuple[str, ...] = spot.ends if spot is not None else (current,)
    for start in starts:
        way = _way(graph, simulation, start, target, minute, seasons=False, access=False)
        for here, there in zip([start, *(way or ())], way or ()):
            edges = [edge for edge in graph.outgoing(here) if edge.to_location == there]
            whys = [road_open(edge, simulation, minute, events="known") for edge in edges]
            if edges and all(whys):
                warded = next((why for why in whys if why.startswith(WARDED)), "")
                if warded and not any(why.startswith("closed:") for why in whys):
                    ward = wards.find(simulation, warded.removeprefix(WARDED))
                    return wards.bar_line(simulation, ward) if ward is not None else ""
                needs = next((why for why in whys if why.startswith(REQUIRES)), "")
                if needs and not any(why.startswith("closed:") for why in whys):
                    return _permit_line(simulation, needs.removeprefix(REQUIRES), graph.location_name(there))
                by = next(((edge, why) for edge, why in zip(edges, whys) if why.startswith(CLOSED_BY)), None)
                if by is not None:
                    routes = _l(_d(_sections.world_model_of(simulation)).get("routes"))
                    route = next((_d(row) for row in routes if route_id_of(_d(row)) == by[0].route_id), {})
                    return road_line(simulation, by[1].removeprefix(CLOSED_BY), route,
                                     clock_minute_of(simulation) if minute is None else minute, here=current)
                edge = next((edge for edge, why in zip(edges, whys) if why.startswith("closed:")), edges[0])
                return closed_line(edge, simulation, graph.location_name(there), minute)
    return ""


def _permit_line(simulation: Mapping[str, Any], need: str, name: str) -> str:
    """What the hero is told of a road that needs a permit they do not hold: its name and where it is sold."""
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


def means_action(planned: PlannedAction | None) -> dict[str, Any]:
    """The means fields of a travel action, for a card that goes on with the same means (section 11)."""
    if planned is None:
        return {}
    return {key: value for key, value in (("means", planned.means), ("ride_id", planned.ride_id), ("cross", planned.cross),
                                          ("ride_act", planned.ride_act)) if value}


def _took(minutes: int) -> str:
    """A road's time as the narrator is told it: minutes under ten hours, then hours, then days and hours."""
    if minutes < 600:
        return f"{minutes} minutes"
    days, hours = divmod(round(minutes / 60), 24)
    if not days:
        return f"{hours} hours"
    return f"{days} day{'s' if days > 1 else ''}" + (f" and {hours} hour{'s' if hours > 1 else ''}" if hours else "")
