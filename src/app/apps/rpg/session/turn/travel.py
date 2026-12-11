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
import re
from dataclasses import dataclass, field
from typing import Any, Mapping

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
from app.apps.rpg.world.travel_graph import closed_line, road_open, travel_graph_for_state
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


def marching_minutes(road_minutes: int) -> int:
    """A road's own walking (needs.md): of each day in its time, the 16 hours that are not the night; a part day is
    walked to at most 16 hours, so a longer road never walks less."""
    from app.apps.rpg.rules.rest import NIGHT_MINUTES

    days, part = divmod(max(0, road_minutes), 1440)
    return max(1, days * (1440 - NIGHT_MINUTES) + min(part, 1440 - NIGHT_MINUTES)) if road_minutes else 0


def walk(document: Mapping[str, Any], *, march: int, now: int, turn_key: str, segment: str,
         under: Any = None) -> Walked:
    """``march`` minutes of road from ``now``: in stops of at most four hours, eating and drinking from the pack
    before each so no need ends one past warning, and camping a night once the hero has been awake sixteen hours
    while more than four hours of road remain. Stops where the body can go no further (``survival.elapse``'s
    "road": before health would start to drain, or a minute short of death once it drains): never in a death. The
    sky over ``under`` (``weather.Under``: the road's region) reaches each hour and each camp."""
    from app.apps.rpg.foundation.safe_values import copy_state
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import survival
    from app.apps.rpg.rules.rest import NIGHT_MINUTES, night

    doc: dict[str, Any] = copy_state(dict(document))  # one copy, its own: each stop is reduced into it in place
    changes: list[StateChange] = []
    used: dict[str, int] = {}
    critical: dict[str, int] = {}
    ran = camps = 0
    left = march
    step = 0
    while left > 0 and step < MOST_STOPS:
        sim = _d(_sections.simulation_state_of(doc))
        body = survival.body_of(sim)
        if body.get("enabled") is False:  # needs off: the road is only its time
            return Walked(changes, ran + left, camps, "", used, critical, marched=march)
        awake = body["awake_minutes"]
        spent = survival.going_without(sim) > 0 and body["fatigue"] >= survival.SURVIVAL_MAX  # Q-80: sleeps
        camp = spent or (awake >= CAMP_AFTER and left > LAST_PUSH)
        minutes = NIGHT_MINUTES if camp else min(STOP, left, *([max(60, CAMP_AFTER - awake)] if left > LAST_PUSH else []))
        activity = "asleep" if camp else "road"
        key = f"{turn_key}:{segment}:{step}"
        fed, ate = survival.provisions(sim, minutes=minutes, activity=activity, now=now + ran, roll_key=key)
        doc, _ = reduce(doc, fed, owned=True)
        for name, count in ate.items():
            used[name] = used.get(name, 0) + count
        lived = survival.elapse(_d(_sections.simulation_state_of(doc)), now=now + ran, minutes=minutes,
                                activity=activity, turn_key=turn_key, segment=f"{segment}:{step}", stop_at="road",
                                under=under)
        doc, _ = reduce(doc, lived.changes, owned=True)
        rested: list[StateChange] = []
        if camp and not lived.died:  # a camp cut short gives its share of the night
            share = max(1, lived.minutes * 100 // minutes) if lived.stopped else 100
            rested = night(_d(_sections.simulation_state_of(doc)), kind="camp", share_of_night=share, under=under,
                           minute=now + ran).changes
            doc, _ = reduce(doc, rested, owned=True)
            camps += 1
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
                          marched=march - left)
    return Walked(changes, ran + max(0, left), camps, "", used, critical, marched=march)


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


def _means(simulation: Mapping[str, Any]) -> Any:
    """The means the search moves the party by (travel-modes.md, section 6): walking, at the pace of the slowest
    carrier held, with the hero's footing."""
    from app.apps.rpg.rules import weather
    from app.apps.rpg.rules.economy.carrying import pace_k
    from app.apps.rpg.session.turn.travel_search import Means

    pace = pace_k(simulation)
    return Means(pace_on=lambda way: pace, protects=weather.protection(simulation))


def _camps(simulation: Mapping[str, Any]) -> tuple[bool, int]:
    from app.apps.rpg.rules import survival

    body = survival.body_of(simulation)
    return body.get("enabled") is not False, int(body.get("awake_minutes") or 0)


def _next_edge(graph: Any, simulation: Mapping[str, Any], current: str, target: str, minute: int,
               memo: Any = None) -> Any:
    """The next road on the soonest way from ``current`` to ``target`` (travel-modes.md, section 5), setting out at
    ``minute``; ``None`` when no way is open."""
    from app.apps.rpg.session.turn.travel_search import soonest

    if current == target:
        return None
    camps, awake = _camps(simulation)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=minute, awake=awake,
                    means=_means(simulation), memo=memo, camps=camps)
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
    """The line for the road shut for the season that stops the way to ``target`` (weather-and-seasons.md, 2.9): the
    first such road on the way the seasons alone block; "" when nothing seasonal stands in the way."""
    starts = wayside_spot(current).ends if wayside_spot(current) is not None else (current,)
    for start in starts:
        way = _way(graph, simulation, start, target, minute, seasons=False)
        for here, there in zip([start, *(way or ())], way or ()):
            edges = [edge for edge in graph.outgoing(here) if edge.to_location == there]
            if edges and all(road_open(edge, simulation, minute) for edge in edges):
                edge = next((edge for edge in edges if road_open(edge, simulation, minute).startswith("closed:")),
                            edges[0])
                return closed_line(edge, simulation, graph.location_name(there), minute)
    return ""


def _way(graph: Any, simulation: Mapping[str, Any], current: str, target: str, minute: int | None = None, *,
         seasons: bool = True) -> list[str] | None:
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
            if edge.to_location not in previous and not road_open(edge, simulation, minute, seasons=seasons):
                previous[edge.to_location] = place
                queue.append(edge.to_location)
    return None


def resolve_travel(planned: PlannedAction, document: Mapping[str, Any], *, offer_stock: bool = True) -> TravelResolution:
    """The journey's changes and the facts the narrator is told, or a refusal (a counted turn; nothing else changes):
    asked first when the pack will not see it through, offering to stock up here when ``offer_stock`` and the
    provisions stall is here."""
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
    camps, awake = _camps(simulation)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=clock_minute(document), awake=awake,
                    means=_means(simulation), memo=memo, camps=camps)
    if found is None or not found.edges:
        closed = _closed_on_the_way(graph, simulation, current, target)
        return TravelResolution(
            [counted], [(closed or f"No road leads from here to {name}.") + " "
                        + _routes_line(graph, simulation, current)],
            refused=True)
    if len(found.edges) > 1:
        went = _journey(document, graph, counted, current, target, memo=memo)
    else:
        went = _leg(document, counted, current, target, turn_key=str(counted.turn_count), segment="road0",
                    edge=found.edges[0])
    if went.stopped and not went.minutes:  # the body can go not a step further: nothing to ask
        stuff = "water" if _short_need(document) == "thirst" else "food"
        return TravelResolution([counted], [f"You can go no further as you are: you need {stuff} first."],
                                refused=True)
    return went if planned.confirmed else _asked_first(document, went, name, offer_stock=offer_stock)


def _short_need(document: Mapping[str, Any]) -> str:
    """The need going without has gone furthest on (thirst at a tie)."""
    from app.apps.rpg.rules import survival

    stages = survival.stages(_d(_sections.simulation_state_of(document)))
    return max(stages, key=lambda need: (stages[need], need == "thirst"))


def _asked_first(document: Mapping[str, Any], went: TravelResolution, goal: str, *,
                 offer_stock: bool = True) -> TravelResolution:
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
    go = go.model_copy(update={"action": {**go.action, "confirm_supplies": True}})
    cards, stock = [go], {}
    if offer_stock:
        stock = shortfall(document, went.target)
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


def shortfall(document: Mapping[str, Any], target: str) -> dict[str, int]:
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
    plan = PlannedAction(mechanic="travel", target_id=target)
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
             target: str, *, memo: Any = None) -> TravelResolution:
    """The way to a place further off, one turn: road by road, stopping where a quest's place is reached or the road
    is barred (a dangerous road's creature where the hero would pass), or after ``MOST_ROADS`` roads."""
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
    told = ""
    critical: dict[str, int] = {}
    setting_out = clock_minute(document)
    for index in range(MOST_ROADS):
        # each road again at the minute the hero reaches it: a pass shut for the season stops the way (2.9)
        on = _d(_sections.simulation_state_of(travelled))
        road = _next_edge(graph, on, here, target, setting_out + minutes, memo)
        step = road.to_location if road is not None else ""
        if not step:
            closed = _closed_on_the_way(graph, on, here, target, setting_out + minutes)
            if index and closed:
                told = f"You set out for {goal} and stop at {passed}, {_took(minutes)} on. {closed}"
            break
        leg = _leg(travelled, None, here, step, turn_key=str(counted.turn_count), segment=f"road{index}",
                   gone=minutes, edge=road)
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
        if leg.stopped:
            return TravelResolution([*changes, *leg.changes], [*leg.lines, *quest_lines], minutes=minutes + leg.minutes,
                                    destination=leg.destination, quest_lines=quest_lines, target=target,
                                    critical_at=critical, stopped=True)
        changes += leg.changes
        quest_lines += leg.quest_lines
        minutes += leg.minutes
        seen = [line for line in leg.lines if line.startswith("Here: ")]
        travelled, _ = reduce(dict(travelled), leg.changes)
        here = step
        arrived = _d(_sections.simulation_state_of(travelled))
        passed = _s(_d(_d(_d(_sections.world_model_of(arrived)).get("locations")).get(step)).get("name")) or step
        if step == target:
            told = f"You travel to {goal}; the way takes {_took(minutes)}."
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
    return TravelResolution(changes, [told, *seen, *quest_lines], minutes=minutes, destination=here,
                            quest_lines=quest_lines, target=target, critical_at=critical)


def _leg(document: Mapping[str, Any], counted: TurnCounted | None, current: str, target: str, *, turn_key: str,
         segment: str, gone: int = 0, edge: Any = None) -> TravelResolution:
    """One road, from ``current`` to the neighbouring ``target``: the waterskin filled where water is free, the road
    walked (``walk``: meals, camps), and its changes (the turn counted, when ``counted`` is given) and what the hero
    sees there; or, when the body can go no further, a stop on the road (``stopped``, at the ``wayside_id`` spot as
    far along as the hero came). From a spot on the road, the rest of the way to one of its ends. ``gone``: the
    minutes the turn's earlier roads took (the clock moves only at the turn's world tick)."""
    from app.apps.rpg.foundation.state.reducer import reduce

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    name = _s(_d(locations.get(target)).get("name")) or target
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
    under = weather.Under(place=target, region=weather.road_region(simulation, route, target))
    means = _means(simulation)
    way = _walking_way(route)
    road, going = edge_minutes(simulation, route, target, now, way=way, means_k=means.pace_on(way),
                               protects=means.protects)
    paced = _calm_minutes(simulation, route, means.pace_on(way))
    filled = _fill_here(document, current)
    # a spot's share of the road is its share of the road's march (``along`` is measured so, where the hero stops)
    march = marching_minutes(road) if spot is None else max(1, round(marching_minutes(road) * (1 - start)))
    walked = walk(reduce(dict(document), filled)[0] if filled else document, march=march, now=now,
                  turn_key=turn_key, segment=segment, under=under)
    minutes = walked.minutes
    body = [*filled, *walked.changes]
    passing = TimeAdvanced(ticks=max(1, math.ceil(minutes / MINUTES_PER_TICK)), minutes=minutes)
    if walked.stopped:
        along = start + (1 - start) * walked.marched / max(1, march)
        return _stopped(document, counted, body, passing, walked, current, (start_end, target), along, name,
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
    changes += _fill_here(reduce(dict(document), changes)[0], target)
    caught = _rain_on_the_road(reduce(dict(document), changes)[0], under, now, minutes)
    changes += caught
    from app.apps.rpg.rules.economy.laws import hero_customs

    customs, customs_lines = hero_customs(simulation, start_end, target,  # a region's border (world-economy.md, 12)
                                          turn_key=f"{turn_key}:{segment}")
    changes += customs
    here = routines.described(simulation, present, now + minutes, since=now, hero_at=target)
    # The place's own description reaches the narrator with the scene (runtime_state.current_scene).
    lines = [f"You travel to {name}; the road takes {_took(minutes)}."]
    lines += _going_lines(going, paced, road)
    lines += ["You catch the rain in your waterskin on the way."] if caught else []
    lines += _road_lines(walked)
    lines += customs_lines
    if here:
        lines.append(f"Here: {', '.join(here)}.")
    from app.apps.rpg.rules.population import crowd_line

    lines += crowd_line(simulation, target, now + minutes)
    return TravelResolution(changes, [*lines, *quest_lines], minutes=minutes, destination=target,
                            quest_lines=quest_lines, target=target, critical_at=walked.critical_at)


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
