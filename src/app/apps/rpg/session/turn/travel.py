"""Travel on the pipeline (RQ-2.1): the road from here to a neighbouring place, how long it takes, who is there, and
the quests it advances; or why the hero cannot go. A place further off is one journey, one turn (evolution roadmap
EV-7): the hero goes by the shortest way open now, at most ``MOST_ROADS`` roads, and each place on the way is passed
as any other is arrived at (its people, its quests). The journey stops short where something calls for the hero: a
quest's place reached, or what bars the way on a dangerous road.

A published world's routes and places are its world model's; a campaign without one (the starter town until
RQ-2.8) takes the older path, since the command grammar has no places to read for it.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import ExperienceGained, StateChange, TurnCounted
from app.apps.rpg.rules.nature.course import Ahead, events_of
from app.apps.rpg.rules.ways import CLOSED_BY, road_open
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel_closed import crossed, crossing, crossing_cards, look
from app.apps.rpg.session.turn.world_tick import clock_minute
from app.apps.rpg.world.travel_graph import travel_graph_for_state
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import place_name as _place_name
from app.apps.rpg.rules.unfound import is_hidden, open_places
from .travel_leg import _brought_round, _going_lines as _going_lines, _leg, _listed, _nights as _nights, _road_lines
from .travel_means import (
    A_SHORT_WAY, _assignment, _camps, clock_minute_of, _closed_on_the_way, _first_road as _first_road, _means, _next_edge, _party_rides,
    _routes_line,
    _starts, _took, _way as _way, CAMP_AFTER as CAMP_AFTER, Choice, choice_of, DEFAULT, LAST_PUSH as LAST_PUSH,
    marching_minutes, means_action, MOST_ROADS, STOP as STOP, TravelResolution, walk as walk, Walked as Walked,
)
from app.apps.rpg.foundation.state.settlements import settlement_of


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
    if planned.trip_act in {"go_on", "rejoin"} and planned.target_id and not planned.line_id:
        from app.apps.rpg.rules.passage import trip_of

        if not trip_of(_d(_sections.simulation_state_of(document))):  # "I keep on to the station", with no passage
            planned = planned.model_copy(update={"trip_act": "", "means": ""})  # held: the road, by their own means
    if planned.means == "line" or planned.trip_act:  # hired passage (travel-modes.md, section 10)
        return resolve_line(planned, document)
    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    locations = _d(world.get("locations"))
    counted = TurnCounted(turn_count=_sections.turn_count_of(document) + 1)
    graph = travel_graph_for_state(simulation)
    current = _s(_d(_sections.player_state_of(simulation)).get("location_id")) or _s(world.get("start_location_id"))
    target = planned.target_id
    name = "" if is_hidden(world, target) else _s(_d(locations.get(target)).get("name")) or target
    if not name:  # a place nobody has found is no more than any other word
        return TravelResolution([counted], ["You know of no such place."], refused=True)
    if target == current:
        return TravelResolution([counted], [f"You are already in {name}. " + _routes_line(graph, simulation, current)],
                                refused=True)
    from app.apps.rpg.session.turn.travel_search import Found, Memo, edge_time, routes_by_id, soonest

    # The floods and fires of the journey's own days, as the turn's tick will keep them (living-nature.md, 4.2), and
    # what the hero sees of the roads where they stand.
    ahead = Ahead(document)
    document, learnt, _ = look(document, ahead, current, clock_minute(document))
    simulation = _d(_sections.simulation_state_of(document))
    memo = Memo()  # edge times, once each within the turn (travel-modes.md, section 5)
    choice, why = choice_of(planned, simulation, current)
    assignment = _assignment(simulation, current, choice)
    why = why or assignment.refused
    if why:  # a named ride the party does not have, or one the hero cannot operate (section 6)
        return TravelResolution([counted], [why], refused=True, choices=tuple(_fill_cards(simulation, assignment)))
    if assignment.left and not (choice.leave or choice.walk):  # a ride is never left silently (section 6)
        return _leave_first(simulation, counted, assignment, name, target, choice)
    camps, awake = _camps(simulation)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=clock_minute(document), awake=awake,
                    means=_means(simulation, assignment), memo=memo, camps=camps)
    through = (crossing(graph, simulation, current, target, planned.cross, clock_minute(document))
               if planned.cross else None)
    if through is not None:  # a closed road got through all the same, the only one to anywhere (4.4)
        choice = replace(choice, cross=through.route_id)
        takes, _ = edge_time(simulation, through, clock_minute(document), _means(simulation, assignment), memo,
                             routes_by_id(simulation))
        found = Found((through,), 2 * takes, awake + 2 * takes, (2 * takes,))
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
            refused=True, choices=crossing_cards(graph, simulation, current, clock_minute(document)))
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

    def gone(choice: Choice, ahead: Ahead | None) -> TravelResolution:
        if len(found.edges) > 1:
            went = _journey(document, graph, counted, current, target, memo=memo, choice=choice,
                            entering=planned.entering, stop_at=planned.stop_at, ahead=ahead)
        else:
            went = _leg(document, counted, current, target, turn_key=str(counted.turn_count), segment="road0",
                        edge=found.edges[0], choice=choice, door=(planned.entering, current), stop_at=planned.stop_at)
        first = [*leaving, *(learnt if ahead is not None else ())]
        return replace(went, changes=[went.changes[0], *first, *went.changes[1:]],
                       lines=[*left_lines, *went.lines]) if first and not went.refused else went

    went = gone(choice, ahead)
    if through is not None and went.minutes and not went.refused and not went.died:
        went = _got_through(document, went, road_open(through, simulation, clock_minute(document)))
    if went.stopped and not went.minutes:  # the body can go not a step further: nothing to ask
        stuff = "water" if _short_need(document) == "thirst" else "food"
        return TravelResolution([counted], [f"You can go no further as you are: you need {stuff} first."],
                                refused=True)
    if planned.confirmed:
        return went
    # What is asked beforehand is reckoned from what the hero knows: a flood they haven't heard of is met on the road,
    # never told of by the question (living-nature.md, 4.3).
    unforeseen = events_of(simulation) or ahead.new(clock_minute(document) + went.minutes)
    foreseen = gone(replace(choice, events="known"), None) if unforeseen else went
    asked = _asked_first(document, foreseen, name, offer_stock=offer_stock, planned=planned)
    return went if asked is foreseen else asked


def _got_through(document: Mapping[str, Any], went: TravelResolution, why: str) -> TravelResolution:
    """A closed road gone into: its check, and what a failure costs (4.4), once for each time the hero sets out on it.
    One who stops part of the way has paid it, and may go on to either end."""
    from app.apps.rpg.foundation.state.reducer import reduce

    there = _d(_sections.simulation_state_of(reduce(dict(document), went.changes)[0]))
    changes, lines, rolls = crossed(there, why.removeprefix(CLOSED_BY), turn_key=str(_sections.turn_count_of(document) + 1),
                                    across=not (went.stopped or went.ill or went.halted))
    return replace(went, changes=[*went.changes, *changes], lines=[*went.lines, *lines],
                   rolls=(*went.rolls, *rolls))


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
    if not rows or not target or target == current or is_hidden(_d(_sections.world_model_of(simulation)), target):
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


def way_told(document: Mapping[str, Any], target: str) -> str:
    """Where a place elsewhere lies, for a hero who asks: how long the soonest way takes by the party's own means "if
    nothing stops you", and the first place on it. "" when ``target`` is no place of the world, or is where they are."""
    from app.apps.rpg.session.turn.travel_search import soonest

    simulation = _d(_sections.simulation_state_of(document))
    places = open_places(_d(_sections.world_model_of(simulation)))
    current = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    if not _d(places.get(target)) or target == current:
        return ""
    graph, minute, goal = travel_graph_for_state(simulation), clock_minute_of(simulation), _place_name(simulation, target)
    camps, awake = _camps(simulation)
    assignment = _assignment(simulation, current)
    found = soonest(graph, simulation, _starts(graph, current), target, minute=minute, awake=awake,
                    means=_means(simulation, assignment), camps=camps)
    goal = goal[:1].upper() + goal[1:]
    if found is None or not found.edges:
        return _closed_on_the_way(graph, simulation, current, target, minute) or f"No road you know leads from here to {_place_name(simulation, target)}."
    first = found.edges[0].to_location
    by = "" if first == target else f", by way of {_place_name(simulation, first)} first"
    return f"{goal} is about {_took(found.arrival)} from here{by}."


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
    return TravelResolution([counted], [f"The {name} runs dry about {_took(at)} along the way; from there you would "
                                        f"go on without it."], refused=True,
                            choices=(*_fill_card(simulation, name), go), target=target)


def _fill_card(simulation: Mapping[str, Any], name: str) -> list[Any]:
    """The card that fills a ride's tank where its fuel is sold here ([] where it is not)."""
    from app.apps.rpg.rules.economy.trade import offers_of, sellers_here
    from app.apps.rpg.session.turn.suggestions import card

    return [card(f"Fill the {name}'s tank here", f"fill the {name}'s tank", "buy", _s(offer.get("offer_id")),
                 second_target_id=_s(provider.get("provider_id")))
            for provider in sellers_here(simulation) for offer in offers_of(simulation, provider)
            if _s(offer.get("service_kind")) == "tank_fuel"][:1]


def _fill_cards(simulation: Mapping[str, Any], assignment: Any) -> list[Any]:
    """The same for a ride that cannot set out because its tank is empty: the first of them."""
    return [found for row in sorted(assignment.empties)[:1]
            for found in _fill_card(simulation, _s(assignment.names.get(row)).casefold() or "ride")]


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
    dry = {"hunger": "hungry", "thirst": "thirsty"}[need]
    short = (f"You are {dry} already, with too little {stuff} for the way" if before[need]
             else f"You have too little {stuff} with you" if went.minutes < 1440  # an hour's walk has no "first day"
             else f"Your {stuff} will run out on the {when} day")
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
    from app.apps.rpg.rules.economy_figures import is_stall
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


_FELT = {"hunger": "hungry", "thirst": "thirsty", "fatigue": "tired"}  # how a need that stops a journey is told


def _in_one(lines: Sequence[str], changes: Sequence[StateChange]) -> list[str]:
    """The journey's lines with the experience of its several roads said once: four places found are one gain."""
    gained = [change.amount for change in changes if isinstance(change, ExperienceGained)]
    each = {f"You gain {amount} experience." for amount in gained}
    kept = [line for line in lines if line not in each]
    return [*kept, f"You gain {sum(gained)} experience."] if len(gained) > 1 and len(kept) < len(lines) else list(lines)


def _journey(document: Mapping[str, Any], graph: Any, counted: TurnCounted, current: str,
             target: str, *, memo: Any = None, choice: Choice = DEFAULT, entering: str = "",
             stop_at: int | None = None, ahead: Ahead | None = None) -> TravelResolution:
    """The way to a place further off, one turn: road by road, stopping where a quest's place is reached or the road
    is barred (a dangerous road's creature where the hero would pass), after ``MOST_ROADS`` roads (more
    where they are short: ``A_SHORT_WAY``), or at ``stop_at``. ``ahead``: the floods and fires of its days; at each
    place the hero sees what they did to its roads, and goes round or stops there (living-nature.md, 4.3). None: the
    journey as the hero foresees it."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.exploration import room_waits
    from app.apps.rpg.rules.intrigue.doors import turned_back_to
    from app.apps.rpg.rules.pressures import road_encounter
    from app.apps.rpg.rules.wayside import due as wayside_due
    from app.apps.rpg.session.turn.travel_search import Memo

    goal = _s(_d(_d(_d(_sections.world_model_of(_d(_sections.simulation_state_of(document)))).get("locations"))
                 .get(target)).get("name")) or target
    changes: list[StateChange] = [counted]
    quest_lines: list[str] = []
    seen: list[str] = []  # who is where the journey ends
    from app.apps.rpg.rules import survival

    minutes, here, travelled, passed = 0, current, dict(document), ""
    ride_lines: list[str] = []  # each said once: who rides what, rides waiting at a door
    door_lines: list[str] = []  # the last of them that says a ride waits
    told = ""
    met: list[str] = []  # what the hero finds of a flood or a fire at a place they pass
    ways_out: tuple[Any, ...] = ()  # shut in where the journey stops: the closed roads they could get through
    critical: dict[str, int] = {}
    camps, tolls = 0, list[str]()
    used: dict[str, int] = {}  # eaten and drunk from the pack
    setting_out = clock_minute(document)
    way = [current]  # the places behind the hero, for one turned away at the last door (stealth-and-intrigue.md, 4)
    for index in range(3 * MOST_ROADS):
        if index >= MOST_ROADS and minutes >= A_SHORT_WAY:
            break
        # each road again at the minute the hero reaches it: a pass shut for the season stops the way (2.9)
        on = _d(_sections.simulation_state_of(travelled))
        if index and stop_at is not None and setting_out + minutes >= stop_at:  # a grave illness begins here
            return TravelResolution(changes, [f"You set out for {goal} and stop at {passed}, {_took(minutes)} on.",
                                              *ride_lines, *seen, *quest_lines], minutes=minutes, destination=here,
                                    quest_lines=quest_lines, target=target, critical_at=critical,
                                    ride_lines=ride_lines, ill=True)
        if index and ahead is not None:
            travelled, learnt, news = look(travelled, ahead, here, setting_out + minutes)
            changes += learnt
            met += [f"At {in_sentence(passed)}, {line[:1].lower()}{line[1:]}" for line in news]
            memo = Memo() if learnt else memo
            on = _d(_sections.simulation_state_of(travelled))
        road = _next_edge(graph, on, here, target, setting_out + minutes, memo, choice)
        step = road.to_location if road is not None else ""
        if not step:
            closed = _closed_on_the_way(graph, on, here, target, setting_out + minutes)
            if index and closed:
                told = f"You set out for {goal} and stop at {passed}, {_took(minutes)} on. {closed}"
                met = [line for line in met if not line.endswith(closed[1:])]
                ways_out = crossing_cards(graph, on, here, setting_out + minutes)
            break
        leg = _leg(travelled, None, here, step, turn_key=str(counted.turn_count), segment=f"road{index}",
                   gone=minutes, edge=road, choice=choice, stop_at=stop_at,
                   door=(entering, turned_back_to(on, way)) if step == target else None)
        if index:  # unasked, a later road that reaches a new stage (death too) waits for the hero's word
            was = survival.stages(_d(_sections.simulation_state_of(travelled)))
            now = survival.stages(_d(_sections.simulation_state_of(reduce(dict(travelled), leg.changes)[0])))
            worse = [_FELT.get(need, "") for need in now if now[need] > was[need]]
            if leg.died or leg.stopped or worse:
                felt = " and ".join(word for word in worse if word)
                told = (f"You set out for {goal} and stop at {passed}, {_took(minutes)} on: the road on would be "
                        f"too hard on you{f', {felt}' if felt else ''} as you are.")
                break
        if leg.died:
            changes += leg.changes
            minutes += leg.minutes
            return TravelResolution(changes, [*leg.lines, *quest_lines], minutes=minutes, destination="",
                                    quest_lines=quest_lines, died=leg.died, target=target,
                                    critical_at={need: at + minutes - leg.minutes for need, at in leg.critical_at.items()})
        for need, at in leg.critical_at.items():
            critical.setdefault(need, minutes + at)
        if leg.stopped or leg.halted or leg.ill or leg.turned_away:
            return TravelResolution([*changes, *leg.changes], [*_road_lines(camps, used), *tolls, *leg.lines, *quest_lines], minutes=minutes + leg.minutes,
                                    destination=leg.destination, quest_lines=quest_lines, target=target,
                                    critical_at=critical, stopped=leg.stopped, halted=leg.halted, ill=leg.ill,
                                    turned_away=leg.turned_away, choices=leg.choices,
                                    ride_lines=[*ride_lines, *leg.ride_lines])
        changes += leg.changes
        quest_lines += leg.quest_lines
        ride_lines += [line for line in leg.ride_lines if line not in ride_lines]
        minutes += leg.minutes
        camps += leg.camps
        tolls += leg.toll_lines
        for eaten, count in leg.used.items():
            used[eaten] = used.get(eaten, 0) + count
        seen = [line for line in leg.lines if line.startswith(("Here: ", "With you: "))]
        travelled, _ = reduce(dict(travelled), leg.changes)
        # A building only passed through on the way strands no ride at its far door: it is brought round.
        if round_to := _brought_round(_d(_sections.simulation_state_of(travelled)), changes, here, step):
            changes += round_to
            travelled, _ = reduce(dict(travelled), round_to)
            ride_lines = [line for line in ride_lines if line not in door_lines]
            door_lines = []
        elif any(isinstance(change, RideMoved) and change.place == "waiting" for change in leg.changes):
            door_lines = leg.ride_lines[-1:]  # the line ``_wait_at_door`` says
        here = step
        way.append(step)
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
            told = (f"You set out for {goal} and stop at {passed}, {_took(minutes)} on. "
                    f"{goal[:1].upper() + goal[1:]} is still ahead.")
            break
    if not told:
        # the turn's roads are used up: the hero is not there, and is told so (the Vesper playthrough: standing on the
        # Dead Mile, the next line looked around the station it had set out for)
        told = (f"You set out for {goal}; after {_took(minutes)} on the way you are at {passed}, and stop to look "
                f"around. {goal} is still ahead, further along the way.")
    return TravelResolution(changes, [told, *met, *ride_lines, *_road_lines(camps, used), *tolls, *seen, *_in_one(quest_lines, changes)],
                            minutes=minutes, destination=here, choices=ways_out,
                            quest_lines=quest_lines, target=target, critical_at=critical, ride_lines=ride_lines)


__all__ = ["TravelResolution", "resolve_travel"]
