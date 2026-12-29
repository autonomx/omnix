"""On the road: the journey and its doors, what waits where it ends, and the hero's choices about who they meet."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines, wayside as W
from app.apps.rpg.rules.combat.fight import Opening, open_fight
from app.apps.rpg.rules.combat.meetings import hunted_here
from app.apps.rpg.rules.crime import hunters
from app.apps.rpg.rules.crime.trespass import entry
from app.apps.rpg.rules.exploration import hazard_dice, room_encounter, room_hazard
from app.apps.rpg.rules.family.feuds import avenger_met
from app.apps.rpg.rules.party import scouting
from app.apps.rpg.rules.passage import trip_of
from app.apps.rpg.rules.pressures import road_encounter
from app.apps.rpg.session.turn.acts.law import trespassed, went_to
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.cut_short import meet_spotted, spotted_ahead, struck_down, turning_back
from app.apps.rpg.session.turn.local_map import prepare_arrival
from app.apps.rpg.session.turn.resolved import came_to, done_in, MINUTES_PER_TICK, next_turn, refuse, Resolution
from app.apps.rpg.session.turn.travel import resolve_travel
from app.apps.rpg.session.turn.travel_cards import entry_cards
from app.apps.rpg.session.turn.world_tick import clock_minute

ON_TO_IT = "You go on, and meet what waits on the road."


def travel(play: Play) -> Resolution:
    planned, session = play.planned, play.session
    if spotted_ahead(session) and not turning_back(session, planned.target_id):
        # on from where a scout spotted something: it is met first; turning back leaves it behind (party.md, 3)
        return meet_spotted(session, ON_TO_IT)
    if planned.trip_act and not planned.target_id:  # the passage held: where it goes
        planned = planned.model_copy(update={"target_id": _s(trip_of(play.simulation).get("to"))})
    goal = went_to(planned)
    door = entry(play.simulation, goal, entering=planned.entering)  # crime-and-law.md, 6
    if door is not None:  # locked, or asked first where the hero may not be
        return refuse(session, door.lines, choices=entry_cards(goal, door.name) if door.ask else ())
    went = resolve_travel(planned, session)
    # A shop shut by the time the road gets there (crime-and-law.md, 6).
    door = None if went.refused else entry(play.simulation, goal, entering=planned.entering,
                                           arrives=clock_minute(session) + int(went.minutes or 0))
    if door is not None:
        return refuse(session, door.lines, choices=entry_cards(goal, door.name) if door.ask else ())
    prepare_arrival(_s(_d(session.get("manifest")).get("session_id")), session, planned.target_id)  # EV-7
    return trespassed(session, journey(session, went), planned)


def wayside(play: Play) -> Resolution:
    """The hero's choice about the encounter on the road (rules/wayside.py, encounters.md)."""
    planned, session = play.planned, play.session
    if planned.reason in ("go_on", "go_around") and spotted_ahead(session):
        if planned.reason == "go_on":
            return meet_spotted(session, ON_TO_IT)
        around, said, minutes = scouting.go_around(play.simulation)
        return done_in(session, minutes, around, said, needs="journey")
    acted = W.act(play.simulation, planned.reason, planned.target_id, turn_key=play.turn_key)
    return came_to(session, acted, needs="standard_turn", paced=not acted.fought, told=not acted.open_turn,
                   action_result={"kind": "check", **acted.record} if acted.record else None)


def journey(session: Mapping[str, Any], travel: Any, *, told: bool = True,
            action_result: dict[str, Any] | None = None) -> Resolution:
    """A travel rule's journey as the turn's resolution (typed or chosen on the map). The road stepped the hero's body
    itself (needs.md). A death of hunger or thirst on the road is the setback, with no road encounter met; else what
    bars the way where the hero arrives (``met_on_the_road``). A refusal may ask first, with its cards."""
    if travel.refused:
        return Resolution(travel.changes, travel.lines, refused=True, told=False, choices=travel.choices)
    if travel.died:
        return replace(struck_down(session, travel.changes, travel.lines, travel.died, travel.minutes, told=told),
                       action_result=action_result)
    # stopped on the road (too far gone or too ill to go on), or refused at a door: nothing bars the way there
    if travel.stopped or travel.ill or travel.turned_away:
        return Resolution(travel.changes, travel.lines, minutes=travel.minutes, needs="journey", told=told,
                          stepped=travel.minutes, action_result=action_result,
                          choices=travel.choices if travel.turned_away else ())
    changes, lines, fought, rolls = met_on_the_road(session, travel)
    if fought:  # a fight met on arrival takes its own time, a lost one its hours unconscious: the body step runs them
        changes = [*changes, TimeAdvanced(ticks=-(-fought // MINUTES_PER_TICK), minutes=fought)]
    # The road's minutes are stepped; what is left is the fight met on arrival, awake (and a lost one's hours asleep).
    return Resolution(changes, lines, minutes=travel.minutes + fought, needs="journey", told=told,
                      stepped=travel.minutes, action_result=action_result, rolls=rolls)


def met_on_the_road(session: Mapping[str, Any], travel: Any
                    ) -> tuple[list[StateChange], list[str], int, tuple[dict[str, Any], ...]]:
    """A journey's changes and lines, and what bars the way where the hero arrives: on a dangerous road, a place where
    no one lives may hold one of the pressure's creatures (rules/pressures.py; encounters.md). The third value is the
    minutes the fight met there took (0 when none was); the last the hero's rolls there, as their dice show them (a
    room's hazard, initiative in the fight: dice.md)."""
    arrived, _ = reduce(dict(session), travel.changes)
    arrived_at = _d(_sections.simulation_state_of(arrived))
    turn_key = str(next_turn(session).turn_count)
    # A site's room's hazard is met as the hero comes in (EV-10).
    rolls = (*travel.rolls, *hazard_dice(arrived_at, turn_key=turn_key))
    hazard, hazard_lines = room_hazard(arrived_at, turn_key=turn_key)
    if hazard:
        arrived, _ = reduce(arrived, hazard)
        arrived_at = _d(_sections.simulation_state_of(arrived))
    changes, lines = [*travel.changes, *hazard], [*travel.lines, *hazard_lines]
    # In a site's room, the encounter that stands in it first (EV-10, enemies.md 15: only it clears the room); else,
    # on a dangerous road, the pressure's encounter.
    room = room_encounter(arrived_at)
    road = {} if room else road_encounter(arrived_at, turn_key=turn_key)
    encounter = room or road
    if not encounter:  # bounty hunters on the hero's trail come for them first (crime-and-law.md, 11)
        hunted = hunters.due(arrived_at, turn_key=turn_key)
        if hunted:
            left, left_lines = W.passed(arrived_at)
            opened, said, minutes = hunters.met(arrived_at, hunted, turn_key=turn_key)
            return [*changes, *left, *opened], [*lines, *left_lines, *said], minutes, rolls
    if not encounter:  # an avenger of a feud the hero is blamed for, met once where no one lives (family.md, 5)
        avenged = avenger_met(arrived_at, turn_key=turn_key)
        if avenged:
            return [*changes, *avenged[0]], [*lines, *avenged[1]], avenged[2], rolls
    # The road's creature, as a scout sees it and the hero meets it on going on (composed then, for the place).
    road_foe = _s(_d(next(iter(_l(road.get("members"))), {})).get("definition_id"))
    card = None if encounter else W.due(arrived_at, turn_key=turn_key)
    # A member scouting ahead may see the road's creature or the wayside encounter first: it waits (party.md, 3).
    drawn = card if card is not None and not card.get("nature") else None  # what a flood brings is met on arriving
    seen = (scouting.spot(arrived_at, foe=road_foe, card=drawn, minutes=travel.minutes, turn_key=turn_key,
                          came_from=routines.hero_location(_d(_sections.simulation_state_of(session))))
            if road_foe or drawn is not None else None)
    if seen is not None:
        return [*changes, *seen[0]], [*lines, *seen[1]], 0, rolls
    met = open_fight(arrived_at, Opening(encounter=encounter), turn_key=turn_key) if encounter else None
    if met is None:
        # Else, where no one lives, the region's wayside encounter the roll draws (encounters.md, Q-86 to Q-90).
        card = card if card is not None or not encounter else W.due(arrived_at, turn_key=turn_key)
        if card is None:
            return changes, [*lines, *hunted_here(arrived_at)], 0, rolls
        left, left_lines = W.passed(arrived_at)  # the one walked away from ends before this one opens
        opened, said, minutes = W.open_encounter(arrived_at, card, turn_key=turn_key,
                                                       toward=_s(getattr(travel, "target", "")))
        return [*changes, *left, *opened], [*lines, *left_lines, *said], minutes, rolls
    return [*changes, *met.changes], [*lines, *met.lines], met.minutes, (*rolls, *(met.report.get("rolls") or ()))


__all__ = ["journey", "met_on_the_road", "travel", "wayside"]
