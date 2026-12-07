"""Steps 3-4 for every mechanic on the pipeline: the planned action's resolution by its own rule.

Each rule answers with a ``Resolution``: its changes, the facts the narrator is told, the in-game minutes it took,
whether it was refused, and the survival profile its turn presses on the hero's needs with. ``resolve_turn``
returns ``None`` when the rule has nothing to say for this campaign (a world without an economy section has no
trade on the pipeline), and the older path answers.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TimeAdvanced, TurnCounted
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.checks import check
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.interactions.items import drop_item, equip_item, give_item, pick_up, unequip_item, use_item
from app.apps.rpg.rules.player.requests import accept_quest, join, leave, manage_quest, order, practise, status
from app.apps.rpg.rules.rest import rest
from app.apps.rpg.rules.waiting import wait_for
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolvers import outcome_lines, resolve
from app.apps.rpg.session.turn.trade import resolve_trade
from app.apps.rpg.session.turn.travel import resolve_travel
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.contracts import called as _called

MINUTES_PER_TICK = 10  # docs/rpg/design/time.md


@dataclass(frozen=True)
class Resolution:
    changes: list[StateChange]
    lines: list[str]
    minutes: int = 0
    refused: bool = False
    needs: str | None = None  # the survival profile of the turn, or none
    told: bool = True  # told to the narrator; else the lines are the game's own, with no model call
    speech: dict[str, str] | None = None  # a person's spoken line, already written: speaker_id, speaker, line
    map_event: dict[str, Any] | None = None  # a grid move: the map's change, committed in the turn's unit of work
    action_result: dict[str, Any] | None = None  # a structured action's own answer (the tactical route's fields)
    # An ordinary action's time, which the campaign's time pace scales (settings.md); a time the action names (a
    # night's sleep, waiting until evening, a lost fight's hours) is not, nor the road's, which travel paces itself.
    paced: bool = False


def next_turn(document: Mapping[str, Any]) -> TurnCounted:
    """The turn being played: the one after those the campaign has counted."""
    return TurnCounted(turn_count=_sections.turn_count_of(document) + 1)


def timed_changes(document: Mapping[str, Any], changes: list[StateChange], minutes: int) -> list[StateChange]:
    """A turn's changes as the pipeline commits them: the turn counted, then the time it took (in whole ticks,
    rounded up), then the rule's own changes."""
    ticks = -(-minutes // MINUTES_PER_TICK)
    return [next_turn(document), *([TimeAdvanced(ticks=ticks, minutes=minutes)] if minutes else []), *changes]


ABILITY_MINUTES = 5  # an ability used with no fight on: a few minutes


def _ability(planned: PlannedAction, session: Mapping[str, Any], simulation: Mapping[str, Any]) -> Resolution | None:
    """One of the hero's abilities in a fight, or aimed at a foe to open one (combat.md); out of a fight, one that is
    no blow is paid for and its heal heals, and the story tells the rest (``ability_use.out_of_fight``)."""
    ability = ability_use.find(session, planned.target_id)
    if ability is None:
        return None
    effect = ability_use.in_fight(ability)
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    if not fighting and effect.strikes and not planned.second_target_id:
        return Resolution([next_turn(session)], [f"{_s(ability.get('name'))} needs a foe to aim at."], refused=True,
                          told=False)
    if not fighting and not effect.strikes:
        used = ability_use.out_of_fight(session, ability)
        if used.refused:
            return Resolution([next_turn(session)], used.lines, refused=True, told=False)
        return Resolution(timed_changes(session, used.changes, ABILITY_MINUTES), used.lines, minutes=ABILITY_MINUTES,
                          paced=True,
                          needs="standard_turn")
    refusal = ability_use.not_ready(session, ability)
    if refusal:
        return Resolution([next_turn(session)], [refusal], refused=True, told=False)
    spent = ability_use.spend(session, ability)
    paid, _ = reduce(dict(session), spent)
    turn = fight(_d(_sections.simulation_state_of(paid)), action="ability", target_ref=planned.second_target_id,
                 turn_key=str(next_turn(session).turn_count), ability=effect, ability_name=_s(ability.get("name")))
    if turn is None:  # aimed at something that cannot be fought
        return Resolution([next_turn(session)], [f"There is nothing here to aim {_s(ability.get('name'))} at."],
                          refused=True, told=False)
    if turn.refused:
        return Resolution([next_turn(session)], turn.lines, refused=True, told=False)
    return Resolution(timed_changes(session, [*spent, *turn.changes], turn.minutes), turn.lines, minutes=turn.minutes,
                      needs="standard_turn")


def met_on_the_road(session: Mapping[str, Any], travel: Any) -> tuple[list[StateChange], list[str]]:
    """A journey's changes and lines, and what bars the way where the hero arrives: on a dangerous road, a place where
    no one lives may hold one of the pressure's creatures (rules/pressures.py; encounters.md)."""
    from app.apps.rpg.rules.pressures import road_encounter

    arrived, _ = reduce(dict(session), travel.changes)
    arrived_at = _d(_sections.simulation_state_of(arrived))
    turn_key = str(next_turn(session).turn_count)
    from app.apps.rpg.rules.exploration import room_foe, room_hazard

    # A site's room's hazard is met as the hero comes in (EV-10).
    hazard, hazard_lines = room_hazard(arrived_at, turn_key=turn_key)
    if hazard:
        arrived, _ = reduce(arrived, hazard)
        arrived_at = _d(_sections.simulation_state_of(arrived))
    changes, lines = [*travel.changes, *hazard], [*travel.lines, *hazard_lines]
    # On a dangerous road, the pressure's creature; in a site's room, the encounter that stands in it (EV-10).
    foe = road_encounter(arrived_at, turn_key=turn_key) or room_foe(arrived_at)
    met = fight(arrived_at, action="confront", target_ref=foe, turn_key=turn_key) if foe else None
    if met is None:
        return changes, lines
    return [*changes, *met.changes], [*lines, *met.lines]


FREE_ACTION_MINUTES = 10
FREE_ACTION_TOLD = ("You try it, with what is here and what you carry, and a few minutes pass. Nothing that is "
                    "neither here nor in your pack comes to hand: no dish, drink or thing the scene does not hold.")


def free_action(session: Mapping[str, Any]) -> Resolution:
    """What no rule of the game decides (a song, a gesture, a look at the sky): the attempt is told and takes its few
    minutes; the game keeps nothing of it (RQ-3.2). The narrator is told it as an attempt with what is here and what
    the hero carries: the 2026-12-06 playtest's "I sit and eat the broth you slid over", broth no one had, was told
    ("You do so") as a meal eaten, and "nothing comes of it that the world keeps" came back as "the world keeps no
    record of the moment"."""
    return Resolution(timed_changes(session, [next_turn(session)], FREE_ACTION_MINUTES),
                      [FREE_ACTION_TOLD], minutes=FREE_ACTION_MINUTES, needs="standard_turn", paced=True)




def _not_here(session: Mapping[str, Any], simulation: Mapping[str, Any], npc_id: str) -> Resolution | None:
    """Someone the world knows, but not here: the game says so, and where their day has them; no time passes. None
    when ``npc_id`` is no person of the world, or is here."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    if not person or npc_id in present:
        return None
    from app.apps.rpg.rules.routines import clock, whereabouts

    name = _s(person.get("name")) or "They"
    place_id = getattr(whereabouts(simulation, clock(simulation)).get(npc_id), "location_id", "")
    place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id)).get("name"))
    line = f"{name} is not here: at this hour, {_called(name)} is at {place}." if place else f"{name} is not here."
    return Resolution([next_turn(session)], [line], refused=True, told=False)


def resolve_turn(planned: PlannedAction, session: Mapping[str, Any], text: str) -> Resolution | None:
    """The planned action's resolution by its own rule, from the plan's ids and slots (EV-9: no rule reads the
    player's words; ``text`` is only the line a person answers)."""
    mechanic = planned.mechanic
    slots = planned.slots
    if mechanic == "act":
        return free_action(session)
    if mechanic in {"look", "wait", "clarify"}:
        if mechanic == "look" and planned.target_id:  # a person looked at must be here (N1: one away failed the turn)
            away = _not_here(session, _d(_sections.simulation_state_of(session)), planned.target_id)
            if away is not None:
                return away
        named = mechanic == "wait" and bool(slots.wait_minutes or slots.until_hour is not None or slots.tomorrow)
        if mechanic == "wait":  # as long as the reading says: until evening, for three hours; else a while
            from app.apps.rpg.session.turn.world_tick import clock_minute

            minutes = wait_for(slots.wait_minutes, slots.until_hour, clock_minute(session) % 1440,
                               tomorrow=slots.tomorrow)
            planned = planned.model_copy(update={"ticks": max(1, math.ceil(minutes / 10))})
        changes = resolve(planned, session)
        document, _ = reduce(dict(session), changes)  # what is seen, from where the hero then stands
        # Waiting is the game's own line, with no model call (F3: deterministic turns make none); looking is told.
        return Resolution(changes, outcome_lines(planned, document), minutes=planned.ticks * MINUTES_PER_TICK,
                          needs=None if mechanic == "clarify" else "wait", told=mechanic == "look", paced=not named)
    if mechanic == "travel":
        from app.apps.rpg.session.turn.local_map import prepare_arrival

        prepare_arrival(_s(_d(session.get("manifest")).get("session_id")), session, planned.target_id)  # EV-7
        travel = resolve_travel(planned, session)
        changes, lines = (travel.changes, travel.lines) if travel.refused else met_on_the_road(session, travel)
        return Resolution(changes, lines, minutes=travel.minutes, refused=travel.refused,
                          needs=None if travel.refused else "travel", told=not travel.refused)
    if mechanic == "trade":
        trade = resolve_trade(session, planned.target_id, planned.second_target_id, selling=planned.reason == "sell",
                              quantity=slots.quantity)
        if trade is None:
            return None
        return Resolution(trade.changes, trade.lines, minutes=trade.minutes, refused=trade.refused, paced=True)
    simulation = _d(_sections.simulation_state_of(session))
    if mechanic == "fight" and planned.reason in {"busy", "nothing_to_use"}:
        said = ("You carry nothing like that to use. The fight goes on: strike, break away, or use something you carry."
                if planned.reason == "nothing_to_use" else "You are in a fight: strike, break away, or use something you carry.")
        return Resolution([next_turn(session)], [said], refused=True, told=False)
    if mechanic == "fight":
        turn = fight(simulation, action={"flee": "flee", "defend": "defend", "sneak": "sneak", "persuade": "parley",  # type: ignore[arg-type]
                                         "intimidate": "parley"}.get(planned.reason, "attack"),
                     target_ref=planned.target_id, turn_key=str(next_turn(session).turn_count),
                     parley="intimidate" if planned.reason == "intimidate" else "persuade", weakness=slots.weakness)
        if turn is None:
            return None  # not a creature the world knows: the older path
        return Resolution(timed_changes(session, turn.changes, turn.minutes), turn.lines, minutes=turn.minutes,
                          refused=turn.refused, needs=None if turn.refused else "standard_turn",
                          told=not turn.refused)
    if mechanic == "ability":
        return _ability(planned, session, simulation)
    if mechanic == "grow":
        if not slots.choice and int(_d(_sections.player_state_of(simulation)).get("unspent_points") or 0) <= 0:
            return None  # nothing named and no points waiting: "learn to swim" is an attempt, told as one
        grown = progression.spend(session, slots.choice)
        return Resolution([next_turn(session), *grown.changes], grown.lines, refused=grown.refused, told=False,
                          action_result={"kind": "growth", **grown.detail})
    if mechanic == "growth_service":  # an augment, or a respec, from someone here (ability-trees.md)
        from app.apps.rpg.rules.player.services import resolve as serve

        served = serve(session, slots.choice)
        if served.refused:
            return Resolution([next_turn(session)], served.lines, refused=True, told=False,
                              action_result={"kind": "growth_service", **served.detail})
        return Resolution(timed_changes(session, served.changes, served.minutes), served.lines, minutes=served.minutes,
                          needs="standard_turn", action_result={"kind": "growth_service", **served.detail})
    if mechanic == "check":
        target = planned.target_id
        if planned.reason == "haggle" and not target:  # haggling, unnamed: with the one who sells here
            from app.apps.rpg.rules.economy.trade import sellers_here

            sellers = sellers_here(simulation)
            target = _s(sellers[0].get("provider_id")) if len(sellers) == 1 else ""
        away = _not_here(session, simulation, target) if target else None
        if away is not None:  # persuading, intimidating, deceiving someone away: they are told where they are
            return away
        tried = check(simulation, planned.reason, target, turn_key=str(next_turn(session).turn_count))
        return Resolution(timed_changes(session, tried.changes, tried.minutes), tried.lines, minutes=tried.minutes,
                          needs="standard_turn", action_result={"kind": "check", **tried.record}, paced=True)
    if mechanic == "give":
        given = give_item(simulation, planned.target_id, planned.second_target_id, quantity=slots.quantity,
                          everything=slots.everything)
        return Resolution(timed_changes(session, given.changes, given.minutes), given.lines, minutes=given.minutes,
                          refused=given.refused, told=not given.refused)
    if mechanic in {"use_item", "drop", "take", "equip", "unequip"}:
        counted: dict[str, Any] = {"quantity": slots.quantity, "everything": slots.everything}
        outcome = (use_item(simulation, planned.target_id) if mechanic == "use_item"
                   else drop_item(simulation, planned.target_id, **counted) if mechanic == "drop"
                   else pick_up(simulation, planned.target_id, **counted) if mechanic == "take"
                   else equip_item(simulation, planned.target_id) if mechanic == "equip"
                   else unequip_item(simulation, planned.target_id))
        if planned.reason == "in_fight" and not outcome.refused:
            # The hero's turn spent on it; then everyone whose turn comes before the hero's next acts.
            used, _ = reduce(dict(session), outcome.changes)
            turn = fight(_d(_sections.simulation_state_of(used)), action="pass", turn_key=str(next_turn(session).turn_count))
            if turn is not None:
                return Resolution(timed_changes(session, [*outcome.changes, *turn.changes], turn.minutes),
                                  [*outcome.lines, *turn.lines], minutes=turn.minutes, needs="standard_turn")
        return Resolution(timed_changes(session, outcome.changes, outcome.minutes), outcome.lines, minutes=outcome.minutes,
                          refused=outcome.refused, told=not outcome.refused)
    if mechanic in {"quest", "practice", "status", "party", "order"}:
        if mechanic == "quest":
            asked = (manage_quest(simulation, planned.target_id, slots.quest_action) if slots.quest_action
                     else accept_quest(simulation, planned.target_id))
        elif mechanic == "practice":
            asked = practise(simulation, planned.target_id)
        elif mechanic == "status":
            asked = status(simulation, slots.status)
        elif mechanic == "party":
            asked = leave(simulation, planned.target_id) if planned.reason == "party_leave" else join(simulation, planned.target_id)
        else:
            ordered = order(simulation, planned.target_id, slots.order)
            if ordered is None:
                return None  # spoken to someone who takes no orders: it is talk, the older path's
            asked = ordered
        # Asking where one stands, giving an order, or tending the quest log, is said by the game; the rest is told
        # to the narrator.
        quiet = mechanic in {"status", "order"} or bool(slots.quest_action) or asked.refused
        return Resolution(timed_changes(session, asked.changes, asked.minutes), asked.lines, minutes=asked.minutes,
                          refused=asked.refused, needs=None if quiet else "standard_turn", told=not quiet)
    if mechanic == "talk":
        from app.apps.rpg.session.turn.dialogue import resolve_dialogue

        answer = resolve_dialogue(session, planned.target_id, text, topics=slots.topics, step=slots.step)
        if answer is None:
            return _not_here(session, simulation, planned.target_id)
        speech = ({"speaker_id": answer.speaker_id, "speaker": answer.speaker_name, "line": answer.line,
                   "action": answer.action} if answer.line else None)
        from app.apps.rpg.rules.quest.leads import note_lead

        # What was said may start a game master's story (dynamic-quests.md, 1): judged by the rules, not the words.
        lead = note_lead(simulation, answer.speaker_id, answer.changes, pledge=slots.pledge, topics=slots.topics,
                         revision=int(_sections.state_revision_of(_sections.runtime_state_of(session)) or 0))
        return Resolution(timed_changes(session, [*answer.changes, *lead], MINUTES_PER_TICK), answer.lines,
                          minutes=MINUTES_PER_TICK, needs="standard_turn", speech=speech, paced=True)
    if mechanic == "explore":  # a search for what is hidden here (rules/exploration.py, EV-10): no model call
        from app.apps.rpg.rules.exploration import explore

        searched = explore(session)
        return Resolution(timed_changes(session, searched.changes, searched.minutes), searched.lines,
                          minutes=searched.minutes, needs="standard_turn", told=bool(searched.changes), paced=True)
    if mechanic == "rest":
        rested = rest(simulation, slots.rest)
        return Resolution(timed_changes(session, rested.changes, rested.minutes), rested.lines, minutes=rested.minutes,
                          refused=rested.refused, needs="rest" if rested.kind == "while" else "sleep",
                          told=not rested.refused)
    return None


__all__ = ["FREE_ACTION_MINUTES", "Resolution", "free_action", "met_on_the_road", "resolve_turn"]
