"""Steps 3-4 for every mechanic on the pipeline: the planned action's resolution by its own rule.

Each rule answers with a ``Resolution``: its changes, the facts the narrator is told, the in-game minutes it took,
whether it was refused, and the survival profile its turn presses on the hero's needs with. ``resolve_turn``
returns ``None`` when the rule has nothing to say for this campaign (a world without an economy section has no
trade on the pipeline), and the older path answers.
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import CheckResolved, StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.checks import check
from app.apps.rpg.rules.crime import visiting
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.ways_out import busy_said, how_it_stands
from app.apps.rpg.rules.intrigue import hiding
from app.apps.rpg.rules.interactions.items import (
    best_of_its_name,
    drop_item,
    each_of,
    equip_item,
    give_item,
    in_a_fight,
    inventory_items,
    pick_up,
    unequip_item,
    use_item,
)
from app.apps.rpg.rules.party.join import join, leave
from app.apps.rpg.rules.party.orders import POWER, can_use_now
from app.apps.rpg.rules.player.requests import accept_quest, manage_quest, practise, status
from app.apps.rpg.rules.rest import rest
from app.apps.rpg.rules.waiting import A_WHILE, wait_for, wait_minutes
from app.apps.rpg.session.turn.companion_orders import ordered
from app.apps.rpg.session.turn.fighting import asks_first, fought
from app.apps.rpg.session.turn.nature_stop import cut_to, held_off
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolvers import outcome_lines, resolve
from app.apps.rpg.session.turn.trade import ABSENT, resolve_trade
from app.apps.rpg.session.turn.travel import resolve_travel
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.contracts import called as _called
from .resolution_acts import (
    _ability, _crime_reaction, _expected_within, _minor_refusal, _used_out_of_fight, _wards_saw as _wards_saw, DEALING_MINUTES, law_around, let_go,
    MINUTES_PER_TICK, next_turn, Resolution, seen_at_it as seen_at_it, spent_in_a_fight, thrown_at, timed_changes,
    trespassed, went_to,
)
from app.apps.rpg.session.turn.cut_short import (
    CAMP_NIGHT_SHARE as CAMP_NIGHT_SHARE, STAGE_WORDS as STAGE_WORDS, _camp_attacked, _cut_short,
    _fell, _lived, _meet_spotted, _night_cut_short, _spotted, _stage_said as _stage_said,
    _turning_back, _woken as _woken,
)


def journey(session: Mapping[str, Any], travel: Any, *, told: bool = True,
            action_result: dict[str, Any] | None = None) -> Resolution:
    """A travel rule's journey as the turn's resolution (typed or chosen on the map). The road stepped the hero's body
    itself (needs.md). A death of hunger or thirst on the road is the setback, with no road encounter met; else what
    bars the way where the hero arrives (``met_on_the_road``). A refusal may ask first, with its cards."""
    if travel.refused:
        return Resolution(travel.changes, travel.lines, refused=True, told=False, choices=travel.choices)
    if travel.died:
        return replace(_fell(session, travel.changes, travel.lines, travel.died, travel.minutes, told=told),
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


def _threat_answered(session: Mapping[str, Any], simulation: Mapping[str, Any], target: str,
                     changes: Sequence[StateChange], *, turn_key: str
                     ) -> tuple[list[StateChange], list[str], int] | None:
    """How a person answers an intimidate that failed outright (``rules/dialogue/threats.py``), on the campaign as
    the check leaves it; None when the check sets nothing off."""
    from app.apps.rpg.rules.dialogue import threats

    resolved = next((change for change in changes if isinstance(change, CheckResolved)), None)
    if resolved is None or not threats.sets_off(simulation, target, kind=resolved.kind, band=resolved.band):
        return None
    after, _ = reduce(dict(session), list(changes))
    return threats.answer_threat(_d(_sections.simulation_state_of(after)), target, turn_key=turn_key)


def met_on_the_road(session: Mapping[str, Any], travel: Any
                    ) -> tuple[list[StateChange], list[str], int, tuple[dict[str, Any], ...]]:
    """A journey's changes and lines, and what bars the way where the hero arrives: on a dangerous road, a place where
    no one lives may hold one of the pressure's creatures (rules/pressures.py; encounters.md). The third value is the
    minutes the fight met there took (0 when none was); the last the hero's rolls there, as their dice show them (a
    room's hazard, initiative in the fight: dice.md)."""
    from app.apps.rpg.rules.pressures import road_encounter

    arrived, _ = reduce(dict(session), travel.changes)
    arrived_at = _d(_sections.simulation_state_of(arrived))
    turn_key = str(next_turn(session).turn_count)
    from app.apps.rpg.rules.exploration import hazard_dice, room_encounter, room_hazard

    # A site's room's hazard is met as the hero comes in (EV-10).
    rolls = (*travel.rolls, *hazard_dice(arrived_at, turn_key=turn_key))
    hazard, hazard_lines = room_hazard(arrived_at, turn_key=turn_key)
    if hazard:
        arrived, _ = reduce(arrived, hazard)
        arrived_at = _d(_sections.simulation_state_of(arrived))
    changes, lines = [*travel.changes, *hazard], [*travel.lines, *hazard_lines]
    from app.apps.rpg.rules import routines, wayside
    from app.apps.rpg.rules.party import scouting

    # In a site's room, the encounter that stands in it first (EV-10, enemies.md 15: only it clears the room); else,
    # on a dangerous road, the pressure's encounter.
    room = room_encounter(arrived_at)
    road = {} if room else road_encounter(arrived_at, turn_key=turn_key)
    encounter = room or road
    if not encounter:  # bounty hunters on the hero's trail come for them first (crime-and-law.md, 11)
        from app.apps.rpg.rules.crime import hunters

        hunted = hunters.due(arrived_at, turn_key=turn_key)
        if hunted:
            left, left_lines = wayside.passed(arrived_at)
            opened, said, minutes = hunters.met(arrived_at, hunted, turn_key=turn_key)
            return [*changes, *left, *opened], [*lines, *left_lines, *said], minutes, rolls
    if not encounter:  # an avenger of a feud the hero is blamed for, met once where no one lives (family.md, 5)
        from app.apps.rpg.rules.family.feuds import avenger_met

        avenged = avenger_met(arrived_at, turn_key=turn_key)
        if avenged:
            return [*changes, *avenged[0]], [*lines, *avenged[1]], avenged[2], rolls
    # The road's creature, as a scout sees it and the hero meets it on going on (composed then, for the place).
    road_foe = _s(_d(next(iter(_l(road.get("members"))), {})).get("definition_id"))
    card = None if encounter else wayside.due(arrived_at, turn_key=turn_key)
    # A member scouting ahead may see the road's creature or the wayside encounter first: it waits (party.md, 3).
    drawn = card if card is not None and not card.get("nature") else None  # what a flood brings is met on arriving
    seen = (scouting.spot(arrived_at, foe=road_foe, card=drawn, minutes=travel.minutes, turn_key=turn_key,
                          came_from=routines.hero_location(_d(_sections.simulation_state_of(session))))
            if road_foe or drawn is not None else None)
    if seen is not None:
        return [*changes, *seen[0]], [*lines, *seen[1]], 0, rolls
    met = fight(arrived_at, action="confront", encounter=encounter, turn_key=turn_key) if encounter else None
    if met is None:
        # Else, where no one lives, the region's wayside encounter the roll draws (encounters.md, Q-86 to Q-90).
        card = card if card is not None or not encounter else wayside.due(arrived_at, turn_key=turn_key)
        if card is None:
            return changes, lines, 0, rolls
        left, left_lines = wayside.passed(arrived_at)  # the one walked away from ends before this one opens
        opened, said, minutes = wayside.open_encounter(arrived_at, card, turn_key=turn_key,
                                                       toward=_s(getattr(travel, "target", "")))
        return [*changes, *left, *opened], [*lines, *left_lines, *said], minutes, rolls
    return [*changes, *met.changes], [*lines, *met.lines], met.minutes, (*rolls, *(met.report.get("rolls") or ()))


FREE_ACTION_MINUTES = 10
FREE_ACTION_TOLD = ("with what is here and what you carry, and a few minutes pass. Nothing that is neither here nor in "
                    "your pack comes to hand: no dish, drink or thing the scene does not hold. No wound is mended, "
                    "nothing changes hands and no one's mind is changed by it.")
FREE_ACTION_SAID = 200  # how much of the player's line the attempt is told by


def _wayside_struck(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether an attack on ``target_id`` joins others' fight on the road (rules/wayside.struck)."""
    from app.apps.rpg.rules import wayside

    return wayside.struck(simulation, target_id)


def free_action(session: Mapping[str, Any], said: str = "") -> Resolution:
    """What no rule of the game decides (a song, a gesture, a look at the sky): the attempt is told and takes its few
    minutes; the game keeps nothing of it (RQ-3.2). The narrator is told it as an attempt with what is here and what
    the hero carries: the 2026-12-06 playtest's "I sit and eat the broth you slid over", broth no one had, was told
    ("You do so") as a meal eaten, and "nothing comes of it that the world keeps" came back as "the world keeps no
    record of the moment". ``said``, the player's line, names what was tried: without it, a telling that said so (the
    hero bent over a companion's wound) was refused twice as unsupported, and the player read this line alone."""
    line = " ".join(said.replace('"', "'").split())
    line = line if len(line) <= FREE_ACTION_SAID else line[:FREE_ACTION_SAID].rsplit(" ", 1)[0] + "..."
    tried = f'You try it ("{line}"), {FREE_ACTION_TOLD}' if line else f"You try it, {FREE_ACTION_TOLD}"
    return Resolution(timed_changes(session, [next_turn(session)], FREE_ACTION_MINUTES),
                      [tried], minutes=FREE_ACTION_MINUTES, needs="standard_turn", paced=True)


def _not_here(session: Mapping[str, Any], simulation: Mapping[str, Any], npc_id: str) -> Resolution | None:
    """Someone the world knows, but not here: the game says so, and where their day has them; no time passes. None
    when ``npc_id`` is no person of the world, or is here."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    if not person or npc_id in present:
        return None
    from app.apps.rpg.rules.routines import clock, next_out, whereabouts

    name = _s(person.get("name")) or "They"
    from app.apps.rpg.rules.intrigue import captives

    if npc_id in captives.unknown_place(simulation):  # where they are isn't known, and isn't given away
        off = f"{name} is not here: they carried {_called(name)} off." if captives.missed(simulation, npc_id) else ""
        return Resolution([next_turn(session)], [off or f"{name} is not here."], refused=True, told=False)
    place_id = getattr(whereabouts(simulation, clock(simulation)).get(npc_id), "location_id", "")
    place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id)).get("name"))
    line = f"{name} is not here: at this hour, {_called(name)} is at {place}." if place else f"{name} is not here."
    if not place and (out := next_out(simulation, npc_id)) is not None:
        # "Where can I find Sabine Roux?" at supper time was told only that they aren't here: when they are out again.
        works = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(out[0])).get("name"))
        line = f"{name} is not here: at this hour, {_called(name)} is at home, and from {out[1]:02d}:00 at {works}."
    return Resolution([next_turn(session)], [line], refused=True, told=False)


def _in_plain_sight(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The answer to a search aimed at a person who is here, or "": "I look for Sefa" was ten minutes of poking about
    with Sefa beside the hero, and "I search Imre" went through their coat unasked with nobody minding."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    if not person or npc_id not in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")):
        return ""
    return (f"{_s(person.get('name')) or 'They'} is right here. You can look at them, talk to them, or try to take "
            "something from them unseen.")


# What the hero may still do in the cells, besides the law's own choices (crime-and-law.md, 10).
_IN_THE_CELLS = frozenset({"law", "status", "look", "clarify", "settings", "note_preference", "rewind", "hotbar",
                           "let_go", "grow", "talk", "act", "treat"})
# What the law's reach does not wait for (crime-and-law.md, 9): looking, asking how the hero stands, the game's own.
_THE_LAW_WAITS = frozenset({"status", "look", "clarify", "settings", "note_preference", "rewind", "hotbar", "let_go",
                             "grow"})


def _law_cards(simulation: Mapping[str, Any]) -> tuple[Any, ...]:
    from app.apps.rpg.rules.crime.dealings import choices
    from app.apps.rpg.session.turn.suggestions import card

    return tuple(card(name, f"I {name[0].lower()}{name[1:]}.", "law", law_id) for law_id, name in choices(simulation))


def resolve_turn(planned: PlannedAction, session: Mapping[str, Any], text: str) -> Resolution | None:
    """The planned action's resolution by its own rule, from the plan's ids and slots (EV-9: no rule reads the
    player's words; ``text`` is only the line a person answers). The law comes first (crime-and-law.md, 9 and 10):
    in the cells only their choices and the game's own are open, waiting and resting wait out the day; elsewhere a
    pending arrest or a wanted hero's stop opens before the action."""
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.session.turn.hidden import out_first

    simulation = _d(_sections.simulation_state_of(session))
    if cells.held(simulation):
        from app.apps.rpg.rules.crime.court import standing_for

        if planned.mechanic in {"wait", "rest"}:  # before the court, waiting is waiting for what it finds
            choice = "finding" if standing_for(simulation) else "wait_day"
            planned = PlannedAction(mechanic="law", target_id=f"law:{choice}", ticks=0, reason=choice)
        elif planned.mechanic not in _IN_THE_CELLS:
            return Resolution([next_turn(session)], [
                "You are before the court. Speak, or hear what it finds." if standing_for(simulation) else
                "You are in the cells. Wait out the day, serve the rest, or try to get out."], refused=True, told=False,
                              choices=_law_cards(simulation))
        return _resolve_turn(planned, session, text)
    from app.apps.rpg.session.turn import bed

    ill = bed.refusal(session, planned)
    if ill:  # too ill for it (disease-and-medicine.md, section 8)
        return Resolution([next_turn(session)], [ill], refused=True, told=False, choices=tuple(bed.cards(session) or ()))
    if planned.mechanic in _THE_LAW_WAITS:
        return _resolve_turn(planned, session, text)
    return held_off(planned, session, out_first(planned, session, lambda out: law_around(  # what can't be done unseen
        planned, out, lambda current: _resolve_turn(planned, current, text))))  # comes out of hiding first


def _treated(planned: PlannedAction, session: Mapping[str, Any]) -> Resolution:
    """One treatment, by the hero or a healer here (``rules/health/treat.py``). A refusal may still leave a note of who
    was turned away and why."""
    from app.apps.rpg.rules.health import healers, treat

    simulation = _d(_sections.simulation_state_of(session))
    patient, healer = planned.target_id, planned.second_target_id
    here = treat.here(simulation)
    for someone in (patient, healer):
        away = _not_here(session, simulation, someone) if someone and someone not in here else None
        if away is not None:
            return away
    if patient and not healer and healers.is_healer(simulation, patient) and not treat.wanted(simulation, patient):
        patient, healer = "", patient  # "have the healer see to my arm", read as aimed at the healer
    done = treat.treat(simulation, planned.reason, patient=patient, healer=healer, ailment=planned.slots.ailment,
                       turn_key=str(next_turn(session).turn_count))
    if done.refused:
        return Resolution([next_turn(session), *done.changes], list(done.lines), refused=True, told=False)
    return Resolution(timed_changes(session, list(done.changes), done.minutes), list(done.lines), minutes=done.minutes,
                      needs="standard_turn", paced=True, rolls=done.rolls,
                      action_result={"kind": "check", **done.record} if done.record else None)


def _look_closer(planned: PlannedAction, session: Mapping[str, Any]) -> Resolution | None:
    """A look or a search aimed at a spot here or at a thing with a clue in it (deep-quests.md, 2): a look at a spot is
    a search of it, with its roll; a thing is looked at closely, with none. None for every other look and check."""
    from app.apps.rpg.rules.quest import searching, spots

    if planned.mechanic == "check" and planned.reason not in {"search", "notice"}:
        return None
    simulation = _d(_sections.simulation_state_of(session))
    if spots.spot_here(simulation, planned.target_id):
        if planned.mechanic == "look" or planned.reason == "notice":
            return _resolve_turn(planned.model_copy(update={"mechanic": "check", "reason": "search", "ticks": 1}),
                                 session, "")
        return None
    found = searching.look_closely(simulation, planned.target_id)
    if found is None:
        return None
    changes, lines = found
    return Resolution(timed_changes(session, changes, MINUTES_PER_TICK), lines, minutes=MINUTES_PER_TICK,
                      needs="standard_turn", action_result={"kind": "look", "target_id": planned.target_id}, paced=True)


def _resolve_turn(planned: PlannedAction, session: Mapping[str, Any], text: str) -> Resolution | None:
    mechanic = planned.mechanic
    slots = planned.slots
    refusal = _minor_refusal(planned, session)
    if refusal is not None:
        return refusal
    if mechanic == "act":
        return free_action(session, text)
    if mechanic == "look" and not planned.target_id and planned.reason == "model_reading":
        from app.apps.rpg.rules.quest.progress import check_asked

        # "I watch the lockers: who comes and goes", where a quest asks for just that: its watch, not a look around.
        if check_asked(_d(_sections.simulation_state_of(session)), "notice"):
            planned = planned.model_copy(update={"mechanic": "check", "ticks": 1, "reason": "notice"})
            mechanic = planned.mechanic
    if mechanic in {"look", "check"} and planned.target_id and (closer := _look_closer(planned, session)) is not None:
        return closer
    if mechanic in {"look", "wait", "clarify"}:
        if planned.reason == "asks_who_mends":
            from app.apps.rpg.rules.ride_acts import menders_told

            return Resolution([next_turn(session)], [menders_told(_d(_sections.simulation_state_of(session)))],
                              refused=True, told=False)
        if mechanic == "look" and planned.target_id:  # a person looked at must be here (N1: one away failed the turn)
            away = _not_here(session, _d(_sections.simulation_state_of(session)), planned.target_id)
            if away is not None:
                return away
            if planned.reason == "asks_the_way":
                from app.apps.rpg.session.turn.travel import way_told

                if way := way_told(session, planned.target_id):
                    return Resolution([next_turn(session)], [way], refused=True, told=False)
            from app.apps.rpg.rules.combat.meetings import not_seen_here

            unseen = not_seen_here(_d(_sections.simulation_state_of(session)), planned.target_id)
            if unseen:  # a creature looked for where none is: the game says where it keeps; no time passes
                return Resolution([next_turn(session)], [unseen], refused=True, told=False)
        named = mechanic == "wait" and bool(slots.wait_minutes or slots.until_hour is not None or slots.tomorrow)
        lived = None
        expected = 0
        if mechanic == "wait":  # as long as the reading says: until evening, for three hours; else a while
            from app.apps.rpg.session.turn.world_tick import clock_minute

            minutes = wait_for(slots.wait_minutes, slots.until_hour, clock_minute(session) % 1440,
                               tomorrow=slots.tomorrow)
            if not named:  # "I wait until nightfall" was read as a wait with no time in it, and lasted half an hour
                minutes = wait_minutes(text, clock_minute(session) % 1440)
                named = minutes != A_WHILE
            expected = _expected_within(session, minutes)  # what the hero means to be at (undertakings.md, 11)
            if planned.stop_at is not None:  # a grave illness begins inside it (disease-and-medicine.md, 3)
                minutes, named, expected = planned.stop_at - clock_minute(session), True, 0
            if expected:
                minutes, named = expected, True
            flooded = cut_to(session, minutes)  # a flood or a fire comes here first (living-nature.md, 4.4)
            if flooded:
                minutes, named, expected = flooded.minutes, True, 0
            if named:  # a named wait stops where a need reaches a new stage (needs.md)
                lived = _lived(session, minutes, "awake", stop_at="stage", segment="wait")
                minutes = max(MINUTES_PER_TICK, lived.minutes) if lived.stopped or lived.died else minutes
                if lived.stopped or lived.died:  # a need cut it first: that is the line
                    expected, flooded = 0, None
            planned = planned.model_copy(update={"ticks": max(1, math.ceil(minutes / 10))})
        changes = resolve(planned, session)
        document, _ = reduce(dict(session), changes)  # what is seen, from where the hero then stands
        # Waiting is the game's own line, with no model call (F3: deterministic turns make none); looking is told.
        said = outcome_lines(planned, document)
        if mechanic == "wait" and (expected or flooded):
            said = [*said, f"You stop waiting: {flooded.why if flooded else 'it is nearly time'}."]
        waited = Resolution(changes, said, minutes=planned.ticks * MINUTES_PER_TICK,
                            needs=None if mechanic == "clarify" else "wait", told=mechanic == "look", paced=not named)
        return _cut_short(session, waited, lived, "You stop waiting") if lived is not None else waited
    if mechanic == "travel" and _spotted(session) and not _turning_back(session, planned.target_id):
        # on from where a scout spotted something: it is met first; turning back leaves it behind (party.md, 3)
        return _meet_spotted(session, "You go on, and meet what waits on the road.")
    if mechanic == "travel" and planned.trip_act and not planned.target_id:  # the passage held: where it goes
        from app.apps.rpg.rules.passage import trip_of

        planned = planned.model_copy(update={"target_id": _s(trip_of(_d(_sections.simulation_state_of(session))).get("to"))})
    if mechanic == "travel":
        from app.apps.rpg.rules.crime.trespass import entry
        from app.apps.rpg.session.turn.local_map import prepare_arrival
        from app.apps.rpg.session.turn.travel_cards import entry_cards
        from app.apps.rpg.session.turn.world_tick import clock_minute

        goal = went_to(planned)
        door = entry(_d(_sections.simulation_state_of(session)), goal, entering=planned.entering)  # crime-and-law.md, 6
        if door is not None:  # locked, or asked first where the hero may not be
            return Resolution([next_turn(session)], door.lines, refused=True, told=False,
                              choices=entry_cards(goal, door.name) if door.ask else ())
        travel = resolve_travel(planned, session)
        door = None if travel.refused else entry(  # a shop shut by the time the road gets there (crime-and-law.md, 6)
            _d(_sections.simulation_state_of(session)), goal, entering=planned.entering,
            arrives=clock_minute(session) + int(travel.minutes or 0))
        if door is not None:
            return Resolution([next_turn(session)], door.lines, refused=True, told=False,
                              choices=entry_cards(goal, door.name) if door.ask else ())
        prepare_arrival(_s(_d(session.get("manifest")).get("session_id")), session, planned.target_id)  # EV-7
        return trespassed(session, journey(session, travel), planned)
    if mechanic == "trade" and planned.for_journey:  # stocking up for the road, then asked about it again (needs.md)
        from app.apps.rpg.session.turn.travel import stock_up

        bought, said, refused = stock_up(session, planned.for_journey)
        if refused:
            return Resolution([next_turn(session)], said, refused=True, told=False)
        stocked, _ = reduce(dict(session), bought)
        again = resolve_travel(PlannedAction(mechanic="travel", target_id=planned.for_journey), stocked)
        if again.refused and again.choices:
            said, choices = [*said, *again.lines], again.choices
        else:
            from app.apps.rpg.session.turn.suggestions import card

            goal = _s(_d(_d(_d(_sections.world_model_of(_d(_sections.simulation_state_of(session)))).get("locations"))
                         .get(planned.for_journey)).get("name")) or planned.for_journey
            choices = (card(f"Go to {goal}", f"go to {goal}", "move", planned.for_journey),)
        return Resolution(timed_changes(session, bought, MINUTES_PER_TICK), said, minutes=MINUTES_PER_TICK,
                          told=False, choices=choices, paced=True)  # a trade: its minutes raise no need
    if mechanic == "law":  # paying, turning oneself in, the cells' choices (crime-and-law.md, 9, 10)
        from app.apps.rpg.rules.crime.dealings import deal

        turn_key = str(next_turn(session).turn_count)
        dealt = deal(_d(_sections.simulation_state_of(session)), planned.target_id, turn_key=turn_key)
        if dealt.refused:
            return Resolution([next_turn(session)], dealt.lines, refused=True, told=False)
        came = _crime_reaction(session, dealt.changes, arrest=dealt.arrest, attacker=dealt.attacker, turn_key=turn_key) or ([], [], 0)
        minutes = dealt.minutes + came[2]
        return Resolution(timed_changes(session, [*dealt.changes, *came[0]], minutes), [*dealt.lines, *came[1]], minutes=minutes,
                          needs=None if planned.reason in {"wait_day", "serve", "appear"} else "standard_turn",
                          rolls=dealt.rolls)
    if mechanic == "broker":  # a broker of paid work: its board, joining, taking, reporting (guilds-and-fixers.md, 8)
        from app.apps.rpg.rules.brokers.dealings import MINUTES, deal
        from app.apps.rpg.session.turn.suggestions import card

        dealt = deal(session, planned.target_id)
        if dealt.refused:
            return Resolution([next_turn(session)], dealt.lines, refused=True, told=False)
        minutes = MINUTES.get(planned.reason, 10)
        cards: tuple[Any, ...] = ()
        if planned.reason == "board":  # what can be taken there, as cards
            from app.apps.rpg.rules.brokers.dealings import choices

            broker_id = planned.target_id.removeprefix("broker:board:")
            cards = tuple(card(name, f"I {name[0].lower()}{name[1:]}.", "broker", request)
                          for request, name in choices(_d(_sections.simulation_state_of(session)))
                          if request.startswith(f"broker:take:{broker_id}|"))[:8]
        return Resolution(timed_changes(session, dealt.changes, minutes), dealt.lines, minutes=minutes,
                          needs="standard_turn", choices=cards, paced=True)
    if mechanic == "politics":  # petitions, favours, bribes, backing (politics.md, 18)
        from app.apps.rpg.rules.crime.law import today
        from app.apps.rpg.rules.politics.acts import act

        simulation = _d(_sections.simulation_state_of(session))
        acted = act(simulation, planned.target_id, turn_key=str(next_turn(session).turn_count), day=today(simulation))
        if acted.refused:
            return Resolution([next_turn(session)], acted.lines, refused=True, told=False)
        return Resolution(timed_changes(session, acted.changes, acted.minutes), acted.lines, minutes=acted.minutes,
                          rolls=acted.rolls)
    if mechanic == "word":  # claim, boast, deny, a tale, carrying word, a crier (news-and-reputation.md, 9)
        from app.apps.rpg.rules.word.tales import act as word_act

        simulation = _d(_sections.simulation_state_of(session))
        told = word_act(simulation, planned.target_id, turn_key=str(next_turn(session).turn_count))
        if told.refused:
            return Resolution([next_turn(session)], told.lines, refused=True, told=False)
        return Resolution(timed_changes(session, told.changes, told.minutes), told.lines, minutes=told.minutes,
                          rolls=told.rolls)
    if mechanic == "undertaking":  # a hand in what someone is up to, read from typed words (undertakings.md, 9)
        from app.apps.rpg.rules.undertakings import figures as UF
        from app.apps.rpg.rules.undertakings.moves import chosen

        made = chosen(_d(_sections.simulation_state_of(session)), planned.target_id,
                      turn_key=f"turn:{next_turn(session).turn_count}", money=slots.money, days=slots.quantity)
        if made.refused:
            return Resolution([next_turn(session)], made.lines, refused=True, told=False)
        minutes = UF.MOVE_MINUTES.get(planned.reason, 10)
        return Resolution(timed_changes(session, made.changes, minutes), made.lines, minutes=minutes, rolls=made.rolls)
    if mechanic == "settle":  # a deep quest's question settled, let lie or followed (deep-quests.md, 2 and 4)
        from app.apps.rpg.rules.quest.matters import act as matter_act
        from app.apps.rpg.session.turn.suggestions import card

        closed = matter_act(_d(_sections.simulation_state_of(session)), planned.target_id, turn_key=str(next_turn(session).turn_count),
                            confirmed=planned.confirmed)
        if closed.refused or not closed.changes:
            sure = card(f"Yes: {closed.asks}", f"yes, {closed.asks}", "settle", planned.target_id) if closed.asks else None
            asked = (sure.model_copy(update={"action": {**sure.action, "confirm_supplies": True}}),) if sure else ()
            return Resolution([next_turn(session)], closed.lines, refused=True, told=False, choices=asked)
        settled = planned.reason == "settle"  # an ending is told; a question let lie or taken up is the log's own line
        return Resolution(timed_changes(session, closed.changes, closed.minutes), closed.lines, minutes=closed.minutes,
                          told=settled, rolls=closed.rolls,
                          action_result={"kind": "settle", "move": planned.reason, "detail": " ".join(closed.lines)})
    if mechanic == "treat":  # care for the hurt and ill (disease-and-medicine.md, 5 and 6)
        return _treated(planned, session)
    if mechanic == "rite":  # an act of faith (belief-and-culture.md, 6)
        from app.apps.rpg.rules.belief.acts import act as rite_act
        from app.apps.rpg.session.turn.suggestions import card

        kept = rite_act(_d(_sections.simulation_state_of(session)), planned.target_id, money=slots.money)
        if kept.refused:
            return Resolution([next_turn(session)], kept.lines, refused=True, told=False)
        offered = tuple(card(label, command, "rite", target) for label, command, target in kept.cards)
        return Resolution(timed_changes(session, kept.changes, kept.minutes), kept.lines, minutes=kept.minutes,
                          choices=offered)
    if mechanic == "stealth":  # a guise, hiding, following (stealth-and-intrigue.md, 4, 10, 11)
        from app.apps.rpg.session.turn.hidden import stealth

        return stealth(session, planned)
    if mechanic == "trade" and planned.reason == "pay":  # paying what a person asks (real-people.md, 2)
        from app.apps.rpg.rules.crime.hush import HUSH_PREFIX, pay_hush
        from app.apps.rpg.rules.economy.asked_coin import pay_ask

        paid = (pay_hush(_d(_sections.simulation_state_of(session)), planned.target_id)
                if planned.target_id.startswith(HUSH_PREFIX)  # a witness's price for keeping quiet (crime-and-law.md, 7)
                else pay_ask(_d(_sections.simulation_state_of(session)), planned.target_id))
        if paid.refused:
            return Resolution([next_turn(session)], paid.lines, refused=True, told=False)
        return Resolution(timed_changes(session, paid.changes, paid.minutes), paid.lines, minutes=paid.minutes,
                          paced=True)
    if mechanic == "trade":
        from app.apps.rpg.rules.economy.trade import eaten_here

        if planned.reason != "sell" and (said := eaten_here(_d(_sections.simulation_state_of(session)),
                                                            planned.target_id, text)):
            return Resolution([next_turn(session)], [said], refused=True, told=False)
        trade = resolve_trade(session, planned.target_id, planned.second_target_id, selling=planned.reason == "sell",
                              quantity=slots.quantity, bundles=slots.bundles, eaters=slots.topics, given=slots.swap,
                              given_quantity=slots.swap_quantity)
        if trade is None:
            return None
        if trade.kind == ABSENT:  # said by the game alone: told, a seller elsewhere was painted at the hero's side
            return Resolution(trade.changes, trade.lines, refused=True, told=False)
        return Resolution(trade.changes, trade.lines, minutes=trade.minutes, refused=trade.refused, paced=True)
    simulation = _d(_sections.simulation_state_of(session))
    if mechanic == "fight" and planned.reason in {"busy", "nothing_to_use", "sizing_up"}:
        said = ("You carry nothing like that to use. The fight goes on: strike, break away, or use something you carry."
                if planned.reason == "nothing_to_use" else how_it_stands(simulation) if planned.reason == "sizing_up"
                else busy_said(_d(_sections.combat_state_of(simulation))))
        return Resolution([next_turn(session)], [said], refused=True, told=False)
    if mechanic == "fight" and planned.reason == "attack" and _wayside_struck(simulation, planned.target_id):
        planned = planned.model_copy(update={"mechanic": "wayside", "reason": "strike"})  # joins others' fight
        mechanic = "wayside"
    if mechanic == "fight":
        moved = slots.fight_move if planned.reason == "attack" else ""  # closing, charging, falling back (combat.md, 3)
        done = fought(session, moved or {"flee": "flee", "defend": "defend", "end_turn": "end_turn", "sneak": "sneak",
                                         "persuade": "parley", "intimidate": "parley", "deceive": "parley", "pay": "pay",
                                         "go_quietly": "go_quietly", "bribe": "bribe", "handle": "handle",
                                         "ask_hearing": "ask_hearing"}.get(planned.reason, "attack"),
                      target_ref=planned.target_id, parley=planned.reason if planned.reason in {"intimidate", "deceive"} else "persuade",
                      weakness=slots.weakness, blows=(slots.quantity or 0) if planned.reason == "attack" else 0,
                      confirmed=planned.leaving)
        if done is None:
            return None  # not a creature the world knows: the older path
        turn, resolved = done
        if turn.asks:  # foes would strike as the hero goes: asked first (edge-reactions-and-sustain.md, 3.5)
            from app.apps.rpg.session.turn.suggestions import card

            if planned.reason == "handle":  # another beast is being won: this ends that (living-nature.md, 5.2)
                from app.apps.rpg.session.turn.animals import instead

                return replace(resolved, choices=(instead(simulation, turn.asks),))
            go_on = card("Go anyway", text or "I go anyway.", "attack", planned.target_id, fight_move=moved,
                         weakness=slots.weakness)
            return replace(resolved, choices=asks_first(session, turn, go_on))
        return resolved
    if mechanic == "let_go":
        return let_go(session, planned.target_id)
    if mechanic == "spare":  # those who yielded let go in words (conduct-and-character.md, 3); no target: all of them
        from app.apps.rpg.rules.combat.yielded import spare, spare_all

        done = spare(simulation, planned.target_id) if planned.target_id else spare_all(simulation)
        if done is None:
            return Resolution([next_turn(session)], ["No one here is yours to let go."], refused=True, told=False)
        changes, lines, minutes = done
        return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, paced=True, needs="standard_turn",
                          action_result={"kind": "spare", "target_id": planned.target_id, "detail": " ".join(lines)})
    if mechanic == "ability":
        return _ability(planned, session, simulation, text)
    if mechanic == "wayside":  # the hero's choice about the encounter on the road (rules/wayside.py, encounters.md)
        from app.apps.rpg.rules import wayside

        if _spotted(session) and planned.reason == "go_on":
            return _meet_spotted(session, "You go on, and meet what waits on the road.")
        if _spotted(session) and planned.reason == "go_around":
            from app.apps.rpg.rules.party.scouting import go_around

            around, said, minutes = go_around(simulation)
            return Resolution(timed_changes(session, around, minutes), said, minutes=minutes, needs="journey")
        acted = wayside.act(simulation, planned.reason, planned.target_id, turn_key=str(next_turn(session).turn_count))
        if acted.refused:
            return Resolution([next_turn(session)], acted.lines, refused=True, told=False)
        return Resolution(timed_changes(session, acted.changes, acted.minutes), acted.lines, minutes=acted.minutes,
                          needs="standard_turn", action_result={"kind": "check", **acted.record} if acted.record
                          else None, paced=not acted.fought, rolls=acted.rolls, told=not acted.open_turn)
    if mechanic == "grow":
        if not slots.choice and int(_d(_sections.player_state_of(simulation)).get("unspent_points") or 0) <= 0:
            return None  # nothing named and no points waiting: "learn to swim" is an attempt, told as one
        grown = progression.spend_times(session, slots.choice, slots.quantity)
        return Resolution([next_turn(session), *grown.changes], grown.lines, refused=grown.refused, told=False,
                          action_result={"kind": "growth", **grown.detail})
    if mechanic in ("growth_service", "learn_power"):  # an augment, or a respec, from someone here (ability-trees.md);
        from app.apps.rpg.rules.player.services import resolve as serve  # a power they teach (powers.md, section 9)
        from app.apps.rpg.rules.powers.learning import learn

        served = (learn(session, slots.choice) if mechanic == "learn_power"
                  else serve(session, slots.choice, asked=planned.second_target_id))
        if served.refused:
            return Resolution([next_turn(session)], served.lines, refused=True, told=False,
                              action_result={"kind": mechanic, **served.detail})
        return Resolution(timed_changes(session, served.changes, served.minutes), served.lines, minutes=served.minutes,
                          needs="standard_turn", action_result={"kind": mechanic, **served.detail})
    if mechanic == "check" and planned.reason == "pick_lock" and planned.target_id:
        from app.apps.rpg.rules.crime.locks import lock_of, pick

        if lock_of(simulation, planned.target_id):  # a door or a strongbox: a break-in (crime-and-law.md, 6)
            turn_key = str(next_turn(session).turn_count)
            picked = pick(simulation, planned.target_id, turn_key=turn_key)
            if picked.refused:
                return Resolution([next_turn(session)], picked.lines, refused=True, told=False)
            changes, lines, minutes = list(picked.changes), list(picked.lines), picked.minutes
            reacted = _crime_reaction(session, changes, arrest=picked.arrest, attacker=picked.attacker,
                                      turn_key=turn_key)
            if reacted is not None:
                changes, lines, minutes = [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]
            return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes,
                              needs="standard_turn", action_result={"kind": "check", **picked.record}, paced=True,
                              rolls=picked.rolls)
    if mechanic == "check" and slots.claim:  # what the hero claims to be, where code has a use for it
        from app.apps.rpg.session.turn.claiming import claimed

        told = claimed(session, simulation, planned.target_id, slots, text)
        if told is not None:
            return told
        mechanic = "talk"  # a claim without a use is only talk (stealth-and-intrigue.md, 6)
    if mechanic == "explore" and planned.reason not in {"forecast", "hunt"}:
        from app.apps.rpg.rules.quest.progress import check_asked

        if check_asked(simulation, "search"):  # a quest's search of this place, read as a search of the area
            planned = planned.model_copy(update={"mechanic": "check", "target_id": "", "ticks": 1, "reason": "search"})
            mechanic = planned.mechanic
    if mechanic == "quest" and slots.step and not slots.quest_action:
        from app.apps.rpg.rules.quest.progress import told_to

        giver = told_to(simulation, planned.target_id, slots.step)
        if giver in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")):  # said to them: a talk
            planned = planned.model_copy(update={"mechanic": "talk", "target_id": giver})
            mechanic = planned.mechanic
    if mechanic == "check" and planned.reason in {"persuade", "intimidate", "deceive"} and planned.target_id:
        from app.apps.rpg.rules.brokers.dealings import vouching_asked

        # "Would you vouch for me?": who can is a rule, not a roll, so they are spoken with (guilds-and-fixers.md, 6).
        if vouching_asked(simulation, planned.target_id, slots.topics):
            planned = planned.model_copy(update={"mechanic": "talk"})
            mechanic = planned.mechanic
    if mechanic == "check" and planned.reason == "search" and planned.target_id:
        from app.apps.rpg.rules.combat.aftermath import beaten_here

        # Its body: what it carried is the hero's already. Someone standing here is neither lost nor a box.
        if told := beaten_here(simulation, planned.target_id) or _in_plain_sight(simulation, planned.target_id):
            return Resolution([next_turn(session)], [told], refused=True, told=False)
    if mechanic == "check":
        target = planned.target_id
        if planned.reason == "haggle" and not target:  # haggling, unnamed: with the one who sells here
            from app.apps.rpg.rules.economy.trade import sellers_here

            sellers = sellers_here(simulation)
            target = _s(sellers[0].get("provider_id")) if len(sellers) == 1 else ""
        remembered = planned.reason == "recall_lore"  # what the hero knows of someone: they need not be here, or listen
        away = _not_here(session, simulation, target) if target and not remembered else None
        if away is not None:  # persuading, intimidating, deceiving someone away: they are told where they are
            return away
        from app.apps.rpg.rules.dialogue.disposition import aim, conversation_ended

        # A conversation ended for the day: no further check on them outside a fight (real-people.md, 4).
        fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
        if target and not fighting and not remembered and conversation_ended(simulation, target):
            return Resolution([next_turn(session)], ["They won't hear another word from you today."], refused=True,
                              told=False)
        # Aimed at what the person asks of the hero, when it is (real-people.md, 2): at that ask's difficulty.
        aimed = aim(simulation, planned.reason, target, step=slots.step, topics=slots.topics)
        if aimed.question:  # two subjects named: the hero is asked which, and nothing is resolved
            return Resolution([next_turn(session)], [aimed.question], refused=True, told=False)
        from app.apps.rpg.rules.intrigue.gate import joins, only_knows

        if joins(simulation, aimed.subject) and (stranger := only_knows(simulation, target)):
            return Resolution([next_turn(session)], [stranger], refused=True, told=False)  # stealth-and-intrigue.md, 7
        if planned.reason == "sneak" and not target and hiding.worth_hiding(simulation):
            return _resolve_turn(PlannedAction(mechanic="stealth", target_id=hiding.HIDE), session, text)
        turn_key = str(next_turn(session).turn_count)
        from app.apps.rpg.rules.quest.progress import asked_here

        # The quest the try is for, when the line says and that quest asks for it here: its step alone is done by it.
        quest = next((topic for topic in slots.topics
                      if planned.reason in asked_here(simulation).get(topic, ("", ()))[1]), "")
        tried = check(simulation, planned.reason, target, turn_key=turn_key,
                      difficulty=aimed.difficulty, ask_id=aimed.ask_id, subject=aimed.subject or quest,
                      about=aimed.about, second_chance=True, quick_work=True)
        changes, lines, minutes = list(tried.changes), list(tried.lines), tried.minutes
        if planned.reason == "sneak":  # hiding where the hero may not be sets the visit's band (crime-and-law.md, 6)
            from app.apps.rpg.rules.crime.trespass import sneaked

            changes += sneaked(simulation, tried.band)
        from app.apps.rpg.rules.wayside import talked_down

        parted, told = talked_down(simulation, planned.reason, target, tried.band)  # others' fight, ended by words
        changes, lines = [*changes, *parted], [*lines, *told]
        answered = _threat_answered(session, simulation, target, tried.changes, turn_key=turn_key)
        if answered is not None:  # a threat that went wrong turns on the hero (real-people.md, 4, Q-137)
            changes, lines, minutes = [*changes, *answered[0]], [*lines, *answered[1]], minutes + answered[2]
        return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes,
                          needs="standard_turn", action_result={"kind": "check", **tried.record}, paced=True,
                          rolls=tried.rolls)
    if mechanic == "steal":  # a pocket or a stall (rules/crime/steal.py; crime-and-law.md, 6 and 7)
        from app.apps.rpg.rules.crime.steal import steal

        turn_key = str(next_turn(session).turn_count)
        tried = steal(simulation, planned.target_id, turn_key=turn_key)
        if tried.refused:
            return Resolution([next_turn(session)], tried.lines, refused=True, told=False)
        changes, lines, minutes = list(tried.changes), list(tried.lines), tried.minutes
        reacted = _crime_reaction(session, changes, arrest=tried.arrest, attacker=tried.attacker, turn_key=turn_key)
        if reacted is not None:  # the watch steps in, or the victim goes for the hero, in this resolution
            changes, lines, minutes = [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]
        return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, needs="standard_turn",
                          paced=True, rolls=tried.rolls)
    if mechanic in {"talk", "give"} and (kept := visiting.refused(simulation, planned, slots)):
        return Resolution([next_turn(session)], [kept], refused=True, told=False)
    if mechanic == "animal":  # a beast won with food, or the hero's own (living-nature.md, 5)
        from app.apps.rpg.session.turn.animals import tending

        return tending(session, planned)
    if mechanic == "burn":  # a building set on fire (building-and-places.md, 4.2)
        from app.apps.rpg.session.turn.building import burning

        return burning(session, planned)
    if mechanic == "give":
        from app.apps.rpg.session.turn.crafts import handed_over

        planned, asked = handed_over(session, planned)
        if asked is not None:
            return asked
        given = give_item(simulation, planned.target_id, planned.second_target_id, quantity=slots.quantity,
                          everything=slots.everything)
        return Resolution(timed_changes(session, given.changes, given.minutes), given.lines, minutes=given.minutes,
                          refused=given.refused, told=not given.refused)
    if mechanic in {"use_item", "drop", "take", "equip", "unequip"}:
        counted: dict[str, Any] = {"quantity": slots.quantity, "everything": slots.everything}
        if mechanic == "use_item":
            threw = thrown_at(session, planned.target_id, planned.second_target_id)
            if threw is not None:
                return threw
        if planned.reason == "in_fight" and (waits := in_a_fight(simulation, mechanic.removesuffix("_item"), planned.target_id)):
            return Resolution([next_turn(session)], [waits], refused=True, told=False)
        turn_key = str(next_turn(session).turn_count)  # a seeded chance of sickness from spoiled food (needs.md)
        outcome = (use_item(simulation, planned.target_id, turn_key=turn_key, on=planned.second_target_id or "") if mechanic == "use_item"
                   else each_of(drop_item, simulation, planned.target_id, slots.also, **counted) if mechanic == "drop"
                   else each_of(pick_up, simulation, planned.target_id, slots.also, **counted) if mechanic == "take"
                   else equip_item(simulation, best_of_its_name(simulation, planned.target_id)) if mechanic == "equip"
                   else unequip_item(simulation, planned.target_id))
        if mechanic == "take" and outcome.refused and planned.reason != "in_fight":
            from app.apps.rpg.rules.crime.steal import owned_floor_thing
            from app.apps.rpg.session.turn.suggestions import card

            owned = owned_floor_thing(simulation, planned.target_id)
            if owned:  # someone else's: taking it is a theft, asked first (crime-and-law.md, 6)
                name = _s(owned.get("name")) or planned.target_id
                return Resolution([next_turn(session)], [*outcome.lines, "Take it anyway?"], refused=True, told=False,
                                  choices=(card("Take it anyway", f"take the {name} anyway", "steal",
                                                planned.target_id),))
        if planned.reason == "in_fight" and not outcome.refused:
            item = next((row for row in inventory_items(simulation) if _s(row.get("item_id")) == planned.target_id), {})
            return spent_in_a_fight(session, outcome, use=item if mechanic == "use_item" else None)
        return Resolution(timed_changes(session, outcome.changes, outcome.minutes), outcome.lines, minutes=outcome.minutes,
                          refused=outcome.refused, told=not outcome.refused, rolls=outcome.rolls,
                          action_result={"kind": "check", **outcome.record} if outcome.record else None)
    if mechanic in {"quest", "practice", "status", "party", "order", "romance", "kin"}:
        if mechanic in {"party", "romance", "kin"} and _d(_sections.combat_state_of(simulation)).get("active") is True:
            # who travels with the hero, and what is between them, waits for the fight's end (a member gone mid-fight
            # would fight on unseen, their wounds never written)
            return Resolution(timed_changes(session, [], 0), ["That can wait until the fight is over."],
                              refused=True, told=False)
        if mechanic == "kin":  # family.md, 6 to 8: a wedding, a marriage's end, a home, a child
            from app.apps.rpg.rules.family.acts import act as kin_act

            asked = kin_act(simulation, planned.target_id, planned.reason, second=planned.second_target_id)
        elif mechanic == "romance":  # party.md, 10: asking for more, or ending it
            from app.apps.rpg.rules.party.romance import ask, part

            asked = part(simulation, planned.target_id) if planned.reason == "romance_part" else ask(
                simulation, planned.target_id)
        elif mechanic == "quest":
            asked = (manage_quest(simulation, planned.target_id, slots.quest_action) if slots.quest_action
                     else accept_quest(simulation, planned.target_id))
        elif mechanic == "practice":
            asked = practise(simulation, planned.target_id)
        elif mechanic == "status":
            from app.apps.rpg.rules.ability_use import known
            from app.apps.rpg.rules.player.progression import points_buy

            asked = status(simulation, slots.status, offers=slots.topics, buys=points_buy(session),
                           abilities=[_s(row.get("name")) for row in known(session)])
        elif mechanic == "party":
            from app.apps.rpg.rules.party.pairs import answer

            asked = (leave(simulation, planned.target_id) if planned.reason == "party_leave"
                     else answer(simulation, planned.target_id, refuse=planned.reason == "ultimatum_refuse")
                     if planned.reason.startswith("ultimatum_")
                     else join(simulation, planned.target_id,
                               revision=int(_sections.state_revision_of(_sections.runtime_state_of(session)) or 0)))
        else:
            given = ordered(session, planned)
            if given is None:
                return None  # spoken to someone who takes no orders: it is talk, the older path's
            asked = given
            power = slots.order.removeprefix(POWER) if slots.order.startswith(POWER) else ""
            if power and can_use_now(simulation, planned.target_id):  # with no fight on, at once (powers.md, 8)
                from app.apps.rpg.rules.party.powers import use

                turn_key = str(next_turn(session).turn_count)
                return _used_out_of_fight(session, use(session, planned.target_id, power, target=planned.second_target_id,
                                                       turn_key=turn_key), turn_key)
        # Asking where one stands, giving an order, or tending the quest log, is said by the game; the rest is told
        # to the narrator.
        quiet = mechanic in {"status", "order"} or bool(slots.quest_action) or asked.refused
        return Resolution(timed_changes(session, asked.changes, asked.minutes), asked.lines, minutes=asked.minutes,
                          refused=asked.refused, needs=None if quiet else "standard_turn", told=not quiet)
    if mechanic == "talk":
        from app.apps.rpg.foundation.state.kinship import people, wordless
        from app.apps.rpg.rules.quest.progress import taken_on
        from app.apps.rpg.rules.wording import sentence
        from app.apps.rpg.session.turn.dialogue import resolve_dialogue, speaker_for

        if wordless(simulation, planned.target_id) and speaker_for(
                simulation, _d(_sections.runtime_state_of(session)), planned.target_id):
            babe = sentence(_s(_d(people(simulation).get(planned.target_id)).get("name")) or "the child")
            return Resolution(timed_changes(session, [], MINUTES_PER_TICK),
                              [f"{babe} is too young for words, and answers with sounds and looks alone."],
                              minutes=MINUTES_PER_TICK, needs="standard_turn")

        # Telling the one who offers a quest that they will do it takes it on, in the words the player chose; what they
        # then say is said to someone who has.
        spoken_to = speaker_for(simulation, _d(_sections.runtime_state_of(session)), planned.target_id)
        offered, heard, step = taken_on(simulation, spoken_to, slots.step), session, slots.step
        took = accept_quest(simulation, offered) if offered else None
        if took is not None and took.refused:
            step = ""
        elif took is not None:
            heard = reduce(dict(session), took.changes)[0]
        answer = resolve_dialogue(heard, planned.target_id, text, topics=slots.topics, step=step,
                                  manner=slots.manner, given_name=slots.given_name)
        if answer is None:
            return _not_here(session, simulation, planned.target_id)
        speech = ({"speaker_id": answer.speaker_id, "speaker": answer.speaker_name, "line": answer.line,
                   "scene": answer.scene, "written_by_model": answer.written_by_model, **({"also": dict(answer.also)} if answer.also else {})}
                  if answer.line else None)
        from app.apps.rpg.rules.quest.leads import note_lead

        if answer.refused:  # a name the hero can't give now (stealth-and-intrigue.md, 6): asked before anything is said
            return Resolution([next_turn(session)], answer.lines, refused=True, told=False)
        # What was said may start a game master's story (dynamic-quests.md, 1): judged by the rules, not the words.
        # A promise that takes on a quest they offered is that quest's, and starts no other.
        taking = [] if took is None or took.refused else took.changes
        lead = note_lead(simulation, answer.speaker_id, answer.changes, pledge=slots.pledge and not taking,
                         topics=slots.topics,
                         revision=int(_sections.state_revision_of(_sections.runtime_state_of(session)) or 0))
        return Resolution(timed_changes(session, [*taking, *answer.changes, *lead], MINUTES_PER_TICK),
                          [*(took.lines if took is not None else []), *answer.lines],
                          minutes=MINUTES_PER_TICK, needs="standard_turn", speech=speech, paced=True,
                          replies=answer.replies)
    if mechanic == "explore" and planned.reason == "forecast":  # reading the sky (rules/forecast.py): no model call
        from app.apps.rpg.rules.forecast import forecast

        read = forecast(simulation)
        if read.refused:
            return Resolution([next_turn(session)], read.lines, refused=True, told=False)
        return Resolution(timed_changes(session, read.changes, read.minutes), read.lines, minutes=read.minutes,
                          needs="standard_turn", paced=True, rolls=read.rolls)
    if mechanic == "explore" and planned.reason == "hunt":  # a hunt (rules/exploration.py, enemies.md 15): no model call
        from app.apps.rpg.rules.exploration import hunt

        turn = next_turn(session).turn_count
        hunted = hunt(simulation, planned.target_id, turn=turn)
        if hunted.refused:
            return Resolution([next_turn(session)], hunted.lines, refused=True, told=False)
        from app.apps.rpg.rules.ecology import compose_encounter
        from app.apps.rpg.rules.powers.finding import followed
        from app.apps.rpg.rules.routines import hero_location

        used_up = followed(simulation)  # the tracks a power read here (powers.md, 6)
        found = compose_encounter(simulation, place=hero_location(simulation), purpose="hunt", seed_key=str(turn),
                                  among=(hunted.found,)) if hunted.found else None
        met = fight(simulation, action="confront", encounter={**found, "hunted": True}, turn_key=str(turn)) if found else None
        if met is None or met.refused:
            return Resolution(timed_changes(session, used_up, hunted.minutes), hunted.lines, minutes=hunted.minutes,
                              needs="standard_turn", paced=True, rolls=hunted.rolls)
        return Resolution(timed_changes(session, [*used_up, *met.changes], hunted.minutes + met.minutes), [*hunted.lines, *met.lines],
                          minutes=hunted.minutes + met.minutes, needs="standard_turn",
                          rolls=(*hunted.rolls, *(met.report.get("rolls") or ())))
    if mechanic == "explore":  # a search for what is hidden here (rules/exploration.py, EV-10): no model call
        from app.apps.rpg.rules.exploration import explore

        searched = explore(session)
        return Resolution(timed_changes(session, searched.changes, searched.minutes), searched.lines,
                          minutes=searched.minutes, needs="standard_turn", told=bool(searched.changes), paced=True,
                          rolls=searched.rolls)
    if mechanic == "build" or mechanic == "work" and planned.target_id:  # a building (building-and-places.md, 6.6)
        from app.apps.rpg.session.turn.building import building

        return building(session, planned)
    if mechanic in {"craft", "game"}:  # an act of a trade (professions.md); a game or a contest (leisure.md)
        from app.apps.rpg.session.turn import crafts, leisure

        return (crafts if mechanic == "craft" else leisure).resolve(session, planned)
    if mechanic == "work":  # a livelihood (rules/economy/livelihood.py; world-economy.md)
        from app.apps.rpg.rules.economy import livelihood

        if planned.reason == "work_asked":
            return Resolution([next_turn(session)], livelihood.told(simulation), told=False)
        done = livelihood.work(simulation, slots.quantity, turn_key=str(next_turn(session).turn_count),
                               workplace=slots.choice.partition("workplace:")[2])
        if done.refused:
            return Resolution([next_turn(session)], done.lines, refused=True, told=False)
        return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                          needs="standard_turn", rolls=done.rolls)
    if mechanic == "own":  # property and business (rules/economy/property.py)
        from app.apps.rpg.session.turn.building import owning

        return owning(session, planned)
    if mechanic == "lend":  # credit (rules/economy/credit.py)
        from app.apps.rpg.rules.economy import credit

        if planned.target_id and (away := _not_here(session, simulation, planned.target_id)):
            return away  # lending to someone elsewhere: where they are, not "Lend to whom?"
        done = credit.act(simulation, slots.finance, target_id=planned.target_id or "", money=slots.money,
                          days=slots.quantity)
        if done.refused:
            return Resolution([next_turn(session)], done.lines, refused=True, told=False)
        minutes = max(done.minutes, DEALING_MINUTES)
        return Resolution(timed_changes(session, done.changes, minutes), done.lines, minutes=minutes,
                          needs="standard_turn")
    if mechanic == "ride":  # a ride parked, taken back, filled or kept hired longer (travel-modes.md, section 12)
        from app.apps.rpg.rules import ride_acts
        from app.apps.rpg.session.turn.world_tick import clock_minute

        done = ride_acts.act(simulation, planned.ride_act, planned.ride_id, days=planned.days,
                             now=clock_minute(session))
        if done.refused:
            return Resolution([next_turn(session)], done.lines, refused=True, told=False)
        return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                          needs="standard_turn")
    if mechanic == "provision":  # foraging, filling, boiling (rules/survival.py, needs.md)
        from app.apps.rpg.rules import survival
        from app.apps.rpg.session.turn.world_tick import clock_minute

        got = survival.provision(simulation, planned.reason, turn_key=str(next_turn(session).turn_count),
                                 now=clock_minute(session), good=slots.good)
        if got.refused:
            return Resolution([next_turn(session)], got.lines, refused=True, told=False)
        return Resolution(timed_changes(session, got.changes, got.minutes), got.lines, minutes=got.minutes,
                          needs="standard_turn", rolls=got.rolls)
    if mechanic == "rest":
        rested = rest(simulation, slots.rest, slots.until_hour, slots.wait_minutes)
        flooded = None if rested.refused else cut_to(session, rested.minutes)  # (living-nature.md, 4.4)
        if flooded and rested.kind == "while":
            rested = rest(simulation, "while", None, flooded.minutes)
        slept = Resolution(timed_changes(session, rested.changes, rested.minutes), rested.lines, minutes=rested.minutes,
                           refused=rested.refused, needs="rest" if rested.kind == "while" else "sleep",
                           told=not rested.refused)
        if rested.refused or rested.kind == "while":
            return slept
        return _camp_attacked(session, rested, flooded) or _night_cut_short(session, slept, rested, flooded)
    return None


__all__ = ["FREE_ACTION_MINUTES", "Resolution", "free_action", "met_on_the_road", "resolve_turn"]
