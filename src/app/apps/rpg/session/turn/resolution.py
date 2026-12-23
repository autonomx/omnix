"""Steps 3-4 for every mechanic on the pipeline: the planned action's resolution by its own rule.

Each rule answers with a ``Resolution``: its changes, the facts the narrator is told, the in-game minutes it took,
whether it was refused, and the survival profile its turn presses on the hero's needs with. ``resolve_turn``
returns ``None`` when the rule has nothing to say for this campaign (a world without an economy section has no
trade on the pipeline), and the older path answers.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Callable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import ActCommitted, CheckResolved, ItemRemoved, StateChange, TimeAdvanced, TurnCounted
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ability_use, held_abilities
from app.apps.rpg.rules.checks import check
from app.apps.rpg.rules.crime import visiting
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.fighters import blow_price
from app.apps.rpg.rules.intrigue import hiding
from app.apps.rpg.rules.interactions.items import (
    best_of_its_name,
    drop_item,
    equip_item,
    give_item,
    in_a_fight,
    inventory_items,
    pick_up,
    unequip_item,
    use_item,
)
from app.apps.rpg.rules.party.join import join, leave
from app.apps.rpg.rules.party.orders import POWER, can_use_now, order
from app.apps.rpg.rules.powers import contract, noticed, paying, wards
from app.apps.rpg.rules.player.requests import accept_quest, manage_quest, practise, status
from app.apps.rpg.rules.rest import rest
from app.apps.rpg.rules.waiting import wait_for
from app.apps.rpg.session.turn.fighting import asks_first, fought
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
    # What the hero might say next to them, as the rules offered it (rules/dialogue/replies.py): the Story menu's first.
    replies: tuple[str, ...] = ()
    map_event: dict[str, Any] | None = None  # a grid move: the map's change, committed in the turn's unit of work
    action_result: dict[str, Any] | None = None  # a structured action's own answer (the tactical route's fields)
    # An ordinary action's time, which the campaign's time pace scales (settings.md); a time the action names (a
    # night's sleep, waiting until evening, a lost fight's hours) is not, nor the road's, which travel paces itself.
    paced: bool = False
    # The minutes at the start of the turn's time whose effect on the hero's body the turn said itself (a journey, a
    # wait, a sleep: needs.md); the body step runs only the rest (a fight met on arrival, its hours unconscious).
    stepped: int = 0
    # The cards that answer the game's question, when the turn asked one (a journey asked first: needs.md).
    choices: tuple[Any, ...] = ()
    # The hero's rolls, as their dice show them (rules/dice.py, dice.md): presentation only, never stored.
    rolls: tuple[dict[str, Any], ...] = ()


DEALING_MINUTES = 10  # borrowing, renting, stocking a stall: a short while (world-economy.md)


def next_turn(document: Mapping[str, Any]) -> TurnCounted:
    """The turn being played: the one after those the campaign has counted."""
    return TurnCounted(turn_count=_sections.turn_count_of(document) + 1)


def timed_changes(document: Mapping[str, Any], changes: list[StateChange], minutes: int) -> list[StateChange]:
    """A turn's changes as the pipeline commits them: the turn counted, then the time it took (in whole ticks,
    rounded up), then the rule's own changes."""
    ticks = -(-minutes // MINUTES_PER_TICK)
    return [next_turn(document), *([TimeAdvanced(ticks=ticks, minutes=minutes)] if minutes else []), *changes]


ABILITY_MINUTES = 5  # an ability used with no fight on: a few minutes


def _used_out_of_fight(session: Mapping[str, Any], used: ability_use.Outcome, turn_key: str) -> Resolution:
    """An ability used with no fight on, the hero's or a companion's: a few minutes, and what whoever saw it does."""
    if used.refused:
        return Resolution([next_turn(session)], used.lines, refused=True, told=False)
    changes, lines, more = seen_at_it(session, used, turn_key)
    minutes = ABILITY_MINUTES + more
    return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, paced=True, needs="standard_turn")


def seen_at_it(session: Mapping[str, Any], used: Any, turn_key: str, *, who: Any = None) -> tuple[list[StateChange], list[str], int]:
    """A power's changes and lines with what comes of it, and the minutes that takes: ``used`` is an ability's outcome or a
    working's end, ``who`` those there to notice where that isn't whoever is there now."""
    changes, lines = list(used.changes), list(used.lines)
    # Whoever owns the place and whoever saw it: a trail, and a law against such powers (powers.md, 9). Whoever saw it
    # open a lock may act on it too, as on a pick (crime-and-law.md, 9).
    after, _ = reduce(dict(session), changes)
    seen = noticed.after(_d(_sections.simulation_state_of(after)), used.used, who=who)
    changes, lines = [*changes, *seen.changes], [*lines, *seen.lines]
    guards = list(dict.fromkeys(_s(npc) for by in (used.arrest, seen.arrest) for npc in _l(by.get("npc_ids"))))
    arrest = {"law_id": _s(used.arrest.get("law_id") or seen.arrest.get("law_id")), "npc_ids": guards} if guards else {}
    reacted = _crime_reaction(session, changes, arrest=arrest, attacker=used.attacker or seen.attacker, turn_key=turn_key)
    if reacted is None:
        return changes, lines, 0
    return [*changes, *reacted[0]], [*lines, *reacted[1]], reacted[2]


def _ability(planned: PlannedAction, session: Mapping[str, Any], simulation: Mapping[str, Any]) -> Resolution | None:
    """One of the hero's abilities in a fight, or aimed at a foe to open one (combat.md); out of a fight, one that is
    no blow is paid for and its heal heals, and the story tells the rest (``ability_use.out_of_fight``)."""
    ability = ability_use.find(session, planned.target_id)
    if ability is None:
        return None
    effect = ability_use.in_fight(ability)
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    against = effect.strikes or effect.aimed
    if not fighting and against and not planned.second_target_id:
        return Resolution([next_turn(session)], [f"{_s(ability.get('name'))} needs a foe to aim at."], refused=True,
                          told=False)
    if not fighting and not against:
        turn_key = str(next_turn(session).turn_count)
        if contract.working_of(ability)[0]:  # hours of it (powers.md, 10)
            from app.apps.rpg.session.turn.working import worked

            return worked(session, ability, planned.second_target_id, turn_key=turn_key)
        return _used_out_of_fight(session, ability_use.out_of_fight(session, ability, target=planned.second_target_id,
                                                                    turn_key=turn_key), turn_key)
    refusal = ability_use.not_ready(session, ability) or (ability_use.gives_nothing(session, ability) if fighting else "")
    if refusal:
        return Resolution([next_turn(session)], [refusal], refused=True, told=False)
    spent = ability_use.spend(session, ability, turn_key=str(next_turn(session).turn_count))
    paid, _ = reduce(dict(session), spent)
    gives = ability_use.restored(paid, ability)
    if gives is not None:
        spent = [*spent, gives]
        paid, _ = reduce(paid, [gives])
    begun = [*paying.told(spent), *([ability_use.restored_words(gives, _d(_d(session.get("state")).get("ability_tree")))] if gives else []),
             *([ability_use.STORY_ONLY] if held_abilities.uses(ability).story else []), *held_abilities.told(spent)]
    done = fought(session, "ability", after=paid, spent=spent, said=begun, target_ref=planned.second_target_id,
                  ability=effect, ability_name=_s(ability.get("name")), cost=ability_use.price(ability, blow_price(simulation)),
                  to=_square(planned.slots.square))
    if done is None:  # aimed at something that cannot be fought
        return Resolution([next_turn(session)], [f"There is nothing here to aim {_s(ability.get('name'))} at."],
                          refused=True, told=False)
    return done[1]


def _square(said: str) -> tuple[int, int] | None:
    """The square a card's burst is centred on (``ReadingSlots.square``)."""
    column, _, row = said.partition(",")
    return (int(column), int(row)) if row else None


def spent_in_a_fight(session: Mapping[str, Any], outcome: Any, *, use: Mapping[str, Any] | None = None) -> Resolution:
    """Something from the pack in a fight, paid for in points (action-points.md, 3): a thing used (``use``, the item) at
    its own price, else a weapon, a shield or a piece of gear taken in hand, put on or off."""
    from app.apps.rpg.rules.combat import offers, points

    if not outcome.changes:  # what is in hand already: nothing changes, and nothing is paid
        return Resolution([next_turn(session)], outcome.lines, refused=True, told=False)
    simulation = _d(_sections.simulation_state_of(session))
    after, _ = reduce(dict(session), outcome.changes)
    limit, name = offers.item_limit(use) if use is not None else (0, "")
    done = fought(session, "pass", after=after, spent=outcome.changes, said=outcome.lines, a_turn=limit, thing=name,
                  cost=offers.item_price(simulation, use) if use is not None else points.TAKE_IN_HAND)
    assert done is not None  # a fight is on: there is no target to be unknown
    return done[1]


def thrown_at(session: Mapping[str, Any], item_id: str, target_ref: str = "") -> Resolution | None:
    """Something carried, thrown at a foe (ammunition.md, 8): a bomb, which is gone; or the thrown weapon in hand, whose
    blow from afar it is. ``None`` for what isn't thrown, and for no fight and no one aimed at."""
    from app.apps.rpg.rules.combat import offers, shots
    from app.apps.rpg.rules.combat.distance import hero_weapon
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of
    from app.apps.rpg.rules.interactions.items import bomb_of

    simulation = _d(_sections.simulation_state_of(session))
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    item = next((row for row in inventory_items(simulation) if _s(row.get("item_id")) == item_id), {})
    harm = bomb_of(simulation, item_id)
    if harm is None and not (item and shots.is_thrown(item)) or not (fighting or target_ref):
        return None
    name = _s(item.get("name")) or item_id
    if harm is None:
        if _s(hero_weapon(simulation).get("item_id")) != item_id:
            return Resolution([next_turn(session)], [f"Take your {name} in hand first."], refused=True, told=False)
        done = fought(session, "attack", target_ref=target_ref)
    else:
        spent = [ItemRemoved(item_id=item_id, quantity=1, definition_id=definition_id_of(item))]
        after, _ = reduce(dict(session), spent)
        done = fought(session, "throw", after=after, spent=spent, target_ref=target_ref, thing=name, harm=harm,
                      cost=offers.item_price(simulation, item), a_turn=offers.item_limit(item)[0])
    if done is None:
        return Resolution([next_turn(session)], [f"There is no one like that here to throw your {name} at."],
                          refused=True, told=False)
    return done[1]


def let_go(session: Mapping[str, Any], ref: str = "") -> Resolution:
    """What the hero holds, let go of (edge-reactions-and-sustain.md, 4.4): no turn and no time, in a fight or not."""
    changes, lines = held_abilities.let_go(_d(_sections.simulation_state_of(session)), ref)
    return Resolution(changes, lines, refused=not changes, told=False,
                      action_result={"kind": "let_go", "detail": " ".join(lines)})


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
    if travel.stopped or travel.turned_away:  # too far gone to go on, or refused at a door: nothing bars the way there
        return Resolution(travel.changes, travel.lines, minutes=travel.minutes, needs="journey", told=told,
                          stepped=travel.minutes, action_result=action_result,
                          choices=travel.choices if travel.turned_away else ())
    changes, lines, fought, rolls = met_on_the_road(session, travel)
    if fought:  # a fight met on arrival takes its own time, a lost one its hours unconscious: the body step runs them
        changes = [*changes, TimeAdvanced(ticks=-(-fought // MINUTES_PER_TICK), minutes=fought)]
    # The road's minutes are stepped; what is left is the fight met on arrival, awake (and a lost one's hours asleep).
    return Resolution(changes, lines, minutes=travel.minutes + fought, needs="journey", told=told,
                      stepped=travel.minutes, action_result=action_result, rolls=rolls)


def went_to(planned: PlannedAction) -> str:
    """Where a journey goes: a hired passage to its stop, else the place chosen."""
    return planned.stop_id or planned.target_id


def trespassed(session: Mapping[str, Any], went: Resolution, planned: PlannedAction) -> Resolution:
    """A journey's resolution with what it does to a visit where the hero may not be (crime-and-law.md, 6): the one
    left ends; going in where they may not be is the act, noticed by whoever is there; a guard who saw it arrests."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import trespass
    from app.apps.rpg.rules.intrigue.doors import counts
    from app.apps.rpg.session.turn.hidden import arrive_hidden

    if went.refused:
        return went
    simulation = _d(_sections.simulation_state_of(session))
    goal = went_to(planned)
    # where the hero ends, not where they set out for: one turned away at an inner door is still on their visit
    ends = routines.hero_location(_d(_sections.simulation_state_of(reduce(dict(session), went.changes)[0])))
    left = trespass.leaving(simulation, ends if ends == routines.hero_location(simulation) else goal)
    changes = [*went.changes, *left]
    after, _ = reduce(dict(session), changes)
    arrived = _d(_sections.simulation_state_of(after))
    place = routines.hero_location(arrived)
    if place != goal or not trespass.trespassing(arrived, place):
        return arrive_hidden(session, replace(went, changes=changes) if left else went, planned, goal)
    turn_key = str(next_turn(session).turn_count)
    if not planned.entering and counts(arrived, place, minute=L.now(arrived) + went.minutes):
        # their dress got them in: whoever keeps the place has looked, on the road's last step
        dressed = trespass.guised(arrived, place, turn_key=turn_key)
        return replace(went, changes=[*changes, *dressed.changes])
    entered = trespass.entered(arrived, place, entering=planned.entering or "open", turn_key=turn_key)
    changes, lines = [*changes, *entered.changes], [*went.lines, *entered.lines]
    reacted = _crime_reaction(session, changes, arrest=entered.arrest, attacker="", turn_key=turn_key)
    minutes = went.minutes
    if reacted is not None:
        changes, lines, minutes = [*changes, *reacted[0]], [*lines, *reacted[1]], minutes + reacted[2]
    return replace(went, changes=changes, lines=lines, minutes=minutes, rolls=(*went.rolls, *entered.rolls))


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


def _crime_reaction(session: Mapping[str, Any], changes: Sequence[StateChange], *, arrest: Mapping[str, Any],
                    attacker: str, turn_key: str) -> tuple[list[StateChange], list[str], int] | None:
    """What an act's noticers open in its own resolution (crime-and-law.md, 9), on the campaign as the act leaves
    it: an arrest by the guards who saw it (restitution first, then the fine as the band's toll), or a fight the
    victim starts. None when neither opens."""
    if not arrest and not attacker:
        return None
    after, _ = reduce(dict(session), list(changes))
    simulation = _d(_sections.simulation_state_of(after))
    if arrest:
        from app.apps.rpg.rules.crime.arrest import open_arrest

        return open_arrest(simulation, _s(arrest.get("law_id")), [_s(npc) for npc in _l(arrest.get("npc_ids"))],
                           turn_key=turn_key)
    met = fight(simulation, action="confront", target_ref=attacker, turn_key=turn_key, started_by_them=True)
    if met is None or met.refused:
        return None
    return list(met.changes), list(met.lines), met.minutes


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
    rolls = hazard_dice(arrived_at, turn_key=turn_key)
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
    seen = (scouting.spot(arrived_at, foe=road_foe, card=card, minutes=travel.minutes, turn_key=turn_key,
                          came_from=routines.hero_location(_d(_sections.simulation_state_of(session))))
            if road_foe or card is not None else None)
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
FREE_ACTION_TOLD = ("You try it, with what is here and what you carry, and a few minutes pass. Nothing that is "
                    "neither here nor in your pack comes to hand: no dish, drink or thing the scene does not hold.")


def _wayside_struck(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether an attack on ``target_id`` joins others' fight on the road (rules/wayside.struck)."""
    from app.apps.rpg.rules import wayside

    return wayside.struck(simulation, target_id)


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
    from app.apps.rpg.rules.intrigue import captives

    if npc_id in captives.unknown_place(simulation):  # where they are isn't known, and isn't given away
        off = f"{name} is not here: they carried {_called(name)} off." if captives.missed(simulation, npc_id) else ""
        return Resolution([next_turn(session)], [off or f"{name} is not here."], refused=True, told=False)
    place_id = getattr(whereabouts(simulation, clock(simulation)).get(npc_id), "location_id", "")
    place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id)).get("name"))
    line = f"{name} is not here: at this hour, {_called(name)} is at {place}." if place else f"{name} is not here."
    return Resolution([next_turn(session)], [line], refused=True, told=False)


# What the hero may still do in the cells, besides the law's own choices (crime-and-law.md, 10).
_IN_THE_CELLS = frozenset({"law", "status", "look", "clarify", "settings", "note_preference", "rewind", "hotbar",
                           "let_go", "grow", "talk", "act"})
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
    if planned.mechanic in _THE_LAW_WAITS:
        return _resolve_turn(planned, session, text)
    return out_first(planned, session, lambda out: law_around(  # what can't be done unseen comes out of hiding first
        planned, out, lambda current: _resolve_turn(planned, current, text)))


def law_around(planned: PlannedAction, session: Mapping[str, Any],
               resolve: Callable[[Mapping[str, Any]], Resolution | None]) -> Resolution | None:
    """The law before an action out of the cells (crime-and-law.md, 6 and 9): asked to leave and still there, the one
    who asked reports it, and the action goes on, resolved on the state after the report (turning oneself in then
    confesses nothing it already identified); else a pending arrest or a wanted hero's stop opens first, and the
    action waits. Every way a turn is taken passes here (the world map's journeys too)."""
    from app.apps.rpg.rules.crime import reach
    from app.apps.rpg.rules.crime.trespass import still_there

    simulation = _d(_sections.simulation_state_of(session))
    there, said = still_there(simulation, turn=next_turn(session).turn_count,
                              going_to=planned.target_id if planned.mechanic == "travel" else "")
    if there:
        reported, _ = reduce(dict(session), there)
        resolved = _wards_saw(reported, resolve(reported))
        return replace(resolved, changes=[*there, *resolved.changes], lines=[*said, *resolved.lines]) \
            if resolved is not None else None
    first = reach.law_first(simulation, turn_key=str(next_turn(session).turn_count))
    if first is None:
        return _wards_saw(session, resolve(session))
    changes, lines, minutes = first
    if lines:  # the watch stops the hero: the action waits
        return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, needs="standard_turn")
    resolved = _wards_saw(session, resolve(session))  # nothing came of it: the action goes on, the entry cleared
    return replace(resolved, changes=[*resolved.changes, *changes]) if resolved is not None else None


def _wards_saw(session: Mapping[str, Any], resolved: Resolution | None) -> Resolution | None:
    """A turn with what a ward that sees tells of the offences done under it (powers.md, 10), known at once."""
    acts = [change for change in resolved.changes if isinstance(change, ActCommitted)] if resolved is not None else []
    if resolved is None or not acts:
        return resolved
    after, _ = reduce(dict(session), resolved.changes)
    told, lines = wards.reports(_d(_sections.simulation_state_of(after)), acts)
    return replace(resolved, changes=[*resolved.changes, *told], lines=[*resolved.lines, *lines]) if told else resolved


# The hero's acts no one may aim at a child or a youth (family.md, section 4, Q-387): an attack, a threat, a theft
# from them, taking them into the party, and romance. Refused here, with the reason, before any rule makes a change.
_NEVER_AT_A_MINOR = frozenset({"fight", "steal", "party", "romance", "ability"})


def _minor_refusal(planned: PlannedAction, session: Mapping[str, Any]) -> Resolution | None:
    from app.apps.rpg.foundation.state.kinship import band_of, people

    simulation = _d(_sections.simulation_state_of(session))
    target = _s(planned.target_id)
    aimed = planned.mechanic in _NEVER_AT_A_MINOR or (
        planned.mechanic == "check" and "intimidate" in _s(planned.reason))
    if not aimed or not target or target not in people(simulation):
        return None
    band = band_of(simulation, target)
    if band not in ("child", "youth"):
        return None
    name = _s(_d(people(simulation).get(target)).get("name")) or "They"
    young = "a child" if band == "child" else "too young"
    return Resolution([next_turn(session)], [f"{name} is {young}. That is not something you will do."],
                      refused=True, told=False)


def _resolve_turn(planned: PlannedAction, session: Mapping[str, Any], text: str) -> Resolution | None:
    mechanic = planned.mechanic
    slots = planned.slots
    refusal = _minor_refusal(planned, session)
    if refusal is not None:
        return refusal
    if mechanic == "act":
        return free_action(session)
    if mechanic in {"look", "wait", "clarify"}:
        if mechanic == "look" and planned.target_id:  # a person looked at must be here (N1: one away failed the turn)
            away = _not_here(session, _d(_sections.simulation_state_of(session)), planned.target_id)
            if away is not None:
                return away
        named = mechanic == "wait" and bool(slots.wait_minutes or slots.until_hour is not None or slots.tomorrow)
        lived = None
        expected = 0
        if mechanic == "wait":  # as long as the reading says: until evening, for three hours; else a while
            from app.apps.rpg.session.turn.world_tick import clock_minute

            minutes = wait_for(slots.wait_minutes, slots.until_hour, clock_minute(session) % 1440,
                               tomorrow=slots.tomorrow)
            expected = _expected_within(session, minutes)  # what the hero means to be at (undertakings.md, 11)
            if expected:
                minutes, named = expected, True
            if named:  # a named wait stops where a need reaches a new stage (needs.md)
                lived = _lived(session, minutes, "awake", stop_at="stage", segment="wait")
                minutes = max(MINUTES_PER_TICK, lived.minutes) if lived.stopped or lived.died else minutes
                expected = 0 if lived.stopped or lived.died else expected  # a need cut it first: that is the line
            planned = planned.model_copy(update={"ticks": max(1, math.ceil(minutes / 10))})
        changes = resolve(planned, session)
        document, _ = reduce(dict(session), changes)  # what is seen, from where the hero then stands
        # Waiting is the game's own line, with no model call (F3: deterministic turns make none); looking is told.
        said = [*outcome_lines(planned, document), *(["You stop waiting: it is nearly time."] if expected else [])] \
            if mechanic == "wait" else outcome_lines(planned, document)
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
                      turn_key=f"turn:{next_turn(session).turn_count}")
        if made.refused:
            return Resolution([next_turn(session)], made.lines, refused=True, told=False)
        minutes = UF.MOVE_MINUTES.get(planned.reason, 10)
        return Resolution(timed_changes(session, made.changes, minutes), made.lines, minutes=minutes, rolls=made.rolls)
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
        from app.apps.rpg.rules.economy.trade import pay_ask

        paid = (pay_hush(_d(_sections.simulation_state_of(session)), planned.target_id)
                if planned.target_id.startswith(HUSH_PREFIX)  # a witness's price for keeping quiet (crime-and-law.md, 7)
                else pay_ask(_d(_sections.simulation_state_of(session)), planned.target_id))
        if paid.refused:
            return Resolution([next_turn(session)], paid.lines, refused=True, told=False)
        return Resolution(timed_changes(session, paid.changes, paid.minutes), paid.lines, minutes=paid.minutes,
                          paced=True)
    if mechanic == "trade":
        trade = resolve_trade(session, planned.target_id, planned.second_target_id, selling=planned.reason == "sell",
                              quantity=slots.quantity, bundles=slots.bundles)
        if trade is None:
            return None
        return Resolution(trade.changes, trade.lines, minutes=trade.minutes, refused=trade.refused, paced=True)
    simulation = _d(_sections.simulation_state_of(session))
    if mechanic == "fight" and planned.reason in {"busy", "nothing_to_use"}:
        said = ("You carry nothing like that to use. The fight goes on: strike, break away, or use something you carry."
                if planned.reason == "nothing_to_use" else "You are in a fight: strike, break away, or use something you carry.")
        return Resolution([next_turn(session)], [said], refused=True, told=False)
    if mechanic == "fight" and planned.reason == "attack" and _wayside_struck(simulation, planned.target_id):
        planned = planned.model_copy(update={"mechanic": "wayside", "reason": "strike"})  # joins others' fight
        mechanic = "wayside"
    if mechanic == "fight":
        moved = slots.fight_move if planned.reason == "attack" else ""  # closing, charging, falling back (combat.md, 3)
        done = fought(session, moved or {"flee": "flee", "defend": "defend", "end_turn": "end_turn", "sneak": "sneak",
                                         "persuade": "parley", "intimidate": "parley", "pay": "pay",
                                         "go_quietly": "go_quietly", "bribe": "bribe",
                                         "ask_hearing": "ask_hearing"}.get(planned.reason, "attack"),
                      target_ref=planned.target_id, parley="intimidate" if planned.reason == "intimidate" else "persuade",
                      weakness=slots.weakness, confirmed=planned.leaving)
        if done is None:
            return None  # not a creature the world knows: the older path
        turn, resolved = done
        if turn.asks:  # foes would strike as the hero goes: asked first (edge-reactions-and-sustain.md, 3.5)
            from app.apps.rpg.session.turn.suggestions import card

            go_on = card("Go anyway", text or "I go anyway.", "attack", planned.target_id, fight_move=moved,
                         weakness=slots.weakness)
            return replace(resolved, choices=asks_first(session, turn, go_on))
        return resolved
    if mechanic == "let_go":
        return let_go(session, planned.target_id)
    if mechanic == "ability":
        return _ability(planned, session, simulation)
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
        grown = progression.spend(session, slots.choice)
        return Resolution([next_turn(session), *grown.changes], grown.lines, refused=grown.refused, told=False,
                          action_result={"kind": "growth", **grown.detail})
    if mechanic in ("growth_service", "learn_power"):  # an augment, or a respec, from someone here (ability-trees.md);
        from app.apps.rpg.rules.player.services import resolve as serve  # a power they teach (powers.md, section 9)
        from app.apps.rpg.rules.powers.learning import learn

        served = (learn if mechanic == "learn_power" else serve)(session, slots.choice)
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
    if mechanic == "check":
        target = planned.target_id
        if planned.reason == "haggle" and not target:  # haggling, unnamed: with the one who sells here
            from app.apps.rpg.rules.economy.trade import sellers_here

            sellers = sellers_here(simulation)
            target = _s(sellers[0].get("provider_id")) if len(sellers) == 1 else ""
        away = _not_here(session, simulation, target) if target else None
        if away is not None:  # persuading, intimidating, deceiving someone away: they are told where they are
            return away
        from app.apps.rpg.rules.dialogue.disposition import aim, conversation_ended

        # A conversation ended for the day: no further check on them outside a fight (real-people.md, 4).
        fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
        if target and not fighting and conversation_ended(simulation, target):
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
        tried = check(simulation, planned.reason, target, turn_key=turn_key,
                      difficulty=aimed.difficulty, ask_id=aimed.ask_id, subject=aimed.subject)
        changes, lines, minutes = list(tried.changes), list(tried.lines), tried.minutes
        if planned.reason == "sneak":  # hiding where the hero may not be sets the visit's band (crime-and-law.md, 6)
            from app.apps.rpg.rules.crime.trespass import sneaked

            changes += sneaked(simulation, tried.band)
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
    if mechanic == "give":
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
        outcome = (use_item(simulation, planned.target_id, turn_key=turn_key) if mechanic == "use_item"
                   else drop_item(simulation, planned.target_id, **counted) if mechanic == "drop"
                   else pick_up(simulation, planned.target_id, **counted) if mechanic == "take"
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
                          refused=outcome.refused, told=not outcome.refused)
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
            asked = status(simulation, slots.status)
        elif mechanic == "party":
            from app.apps.rpg.rules.party.pairs import answer

            asked = (leave(simulation, planned.target_id) if planned.reason == "party_leave"
                     else answer(simulation, planned.target_id, refuse=planned.reason == "ultimatum_refuse")
                     if planned.reason.startswith("ultimatum_")
                     else join(simulation, planned.target_id,
                               revision=int(_sections.state_revision_of(_sections.runtime_state_of(session)) or 0)))
        else:
            ordered = order(simulation, planned.target_id, slots.order, target=planned.second_target_id)
            if ordered is None:
                return None  # spoken to someone who takes no orders: it is talk, the older path's
            asked = ordered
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
        from app.apps.rpg.session.turn.dialogue import resolve_dialogue

        answer = resolve_dialogue(session, planned.target_id, text, topics=slots.topics, step=slots.step,
                                  manner=slots.manner, given_name=slots.given_name)
        if answer is None:
            return _not_here(session, simulation, planned.target_id)
        speech = ({"speaker_id": answer.speaker_id, "speaker": answer.speaker_name, "line": answer.line,
                   "scene": answer.scene, **({"also": dict(answer.also)} if answer.also else {})}
                  if answer.line else None)
        from app.apps.rpg.rules.quest.leads import note_lead

        if answer.refused:  # a name the hero can't give now (stealth-and-intrigue.md, 6): asked before anything is said
            return Resolution([next_turn(session)], answer.lines, refused=True, told=False)
        # What was said may start a game master's story (dynamic-quests.md, 1): judged by the rules, not the words.
        lead = note_lead(simulation, answer.speaker_id, answer.changes, pledge=slots.pledge, topics=slots.topics,
                         revision=int(_sections.state_revision_of(_sections.runtime_state_of(session)) or 0))
        return Resolution(timed_changes(session, [*answer.changes, *lead], MINUTES_PER_TICK), answer.lines,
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
        met = fight(simulation, action="confront", encounter=found, turn_key=str(turn)) if found else None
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
    if mechanic in {"work", "craft"}:  # a livelihood (rules/economy/livelihood.py, crafting.py; world-economy.md)
        from app.apps.rpg.rules.economy import crafting, livelihood

        turn = str(next_turn(session).turn_count)
        done = (livelihood.work(simulation, slots.quantity, turn_key=turn) if mechanic == "work"
                else crafting.craft(simulation, planned.target_id, turn_key=turn))
        if done.refused:
            return Resolution([next_turn(session)], done.lines, refused=True, told=False)
        return Resolution(timed_changes(session, done.changes, done.minutes), done.lines, minutes=done.minutes,
                          needs="standard_turn", rolls=done.rolls)
    if mechanic in {"lend", "own"}:  # credit, property and business (rules/economy/credit.py, property.py)
        from app.apps.rpg.rules.economy import credit, property as holdings

        done = (credit.act(simulation, slots.finance, target_id=planned.target_id or "", money=slots.money,
                           days=slots.quantity) if mechanic == "lend"
                else holdings.act(simulation, slots.holding, target_id=planned.target_id or "", money=slots.money,
                                  quantity=slots.quantity, everything=slots.everything))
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
                                 now=clock_minute(session))
        if got.refused:
            return Resolution([next_turn(session)], got.lines, refused=True, told=False)
        return Resolution(timed_changes(session, got.changes, got.minutes), got.lines, minutes=got.minutes,
                          needs="standard_turn", rolls=got.rolls)
    if mechanic == "rest":
        rested = rest(simulation, slots.rest)
        slept = Resolution(timed_changes(session, rested.changes, rested.minutes), rested.lines, minutes=rested.minutes,
                           refused=rested.refused, needs="rest" if rested.kind == "while" else "sleep",
                           told=not rested.refused)
        if rested.refused or rested.kind == "while":
            return slept
        return _camp_attacked(session, rested) or _night_cut_short(session, slept, rested)
    return None


def _expected_within(session: Mapping[str, Any], minutes: int) -> int:
    """The minutes until what the hero believes is on, that they are in or mean to be at, or their own hearing, when
    it comes inside ``minutes`` from now, in whole ticks (at least one); else 0 (undertakings.md, 11: it ends a wait)."""
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.undertakings.played import expected_at
    from app.apps.rpg.session.turn.world_tick import clock_minute

    now = clock_minute(session)
    simulation = _d(_sections.simulation_state_of(session))
    expected = min((at for at in (expected_at(simulation, now), court.expected_at(simulation, now)) if at is not None),
                   default=now + minutes)
    if expected >= now + minutes:
        return 0
    return max(MINUTES_PER_TICK, (expected - now) // MINUTES_PER_TICK * MINUTES_PER_TICK)


def _lived(session: Mapping[str, Any], minutes: int, activity: str, *, stop_at: str, segment: str) -> Any:
    """``minutes`` of the turn's time on the hero's body, from the turn's start, stopping as ``stop_at`` says."""
    from app.apps.rpg.rules import survival
    from app.apps.rpg.session.turn.world_tick import clock_minute

    return survival.elapse(_d(_sections.simulation_state_of(session)), now=clock_minute(session), minutes=minutes,
                           activity=activity, turn_key=str(next_turn(session).turn_count), segment=segment,
                           stop_at=stop_at)


STAGE_WORDS = {1: "{state}", 2: "{state} and weakened", 3: "{state} and weakened", 4: "{state} and failing"}


def _stage_said(before: Mapping[str, int], after: Mapping[str, int]) -> str:
    """The new stage a need reached, in words: "starving", "parched and weakened", ..."""
    need = max((need for need in after if after[need] > before.get(need, 0)), key=lambda key: after[key], default="")
    if not need:
        return ""
    state = {"hunger": "starving", "thirst": "parched"}[need]
    return STAGE_WORDS.get(after[need], "{state}").format(state=state)


def _cut_short(session: Mapping[str, Any], turn: Resolution, lived: Any, said: str) -> Resolution:
    """A wait the body stepped (``lived``): its changes with the turn's, stopped early with why, or a death's setback."""
    from app.apps.rpg.rules import survival

    if lived.died:
        return _fell(session, [*turn.changes, *lived.changes], turn.lines, lived.died, turn.minutes, told=turn.told)
    lines = list(turn.lines)
    if lived.stopped:
        before = survival.stages(_d(_sections.simulation_state_of(session)))
        after = survival.stages(_d(_sections.simulation_state_of(reduce(dict(session), lived.changes)[0])))
        lines.append(f"{said}: you are {_stage_said(before, after) or 'weaker'}.")
    # the turn's ten-minute ticks may round the wait up: the body step lives the minutes past what was stepped
    return replace(turn, changes=[*turn.changes, *lived.changes], lines=lines, stepped=min(turn.minutes, lived.minutes))


def _spotted(session: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.party.scouting import spotted

    return bool(spotted(_d(_sections.simulation_state_of(session))))


def _turning_back(session: Mapping[str, Any], target: str) -> bool:
    """Whether a journey from where something was spotted goes back where the hero set out from (party.md, 3)."""
    from app.apps.rpg.rules.party.scouting import spotted

    return bool(target) and target == _s(spotted(_d(_sections.simulation_state_of(session))).get("came_from"))


def _meet_spotted(session: Mapping[str, Any], said: str) -> Resolution:
    """What a scout spotted, met: it starts where the hero is (rules/party/scouting.meet)."""
    from app.apps.rpg.rules.party.scouting import meet

    met, lines, minutes = meet(_d(_sections.simulation_state_of(session)), turn_key=str(next_turn(session).turn_count))
    return Resolution(timed_changes(session, met, minutes), [said, *lines], minutes=minutes, needs="standard_turn")


CAMP_NIGHT_SHARE = 50  # percent of the night slept before a camp is come upon (Q-184)


def _camp_attacked(session: Mapping[str, Any], rested: Any) -> Resolution | None:
    """A camp in the wild come upon in the night (Q-184, party.md, 3): after half the night, a hostile band of the
    region (``wayside.camp_due``) comes at it. A member keeping watch may see it coming (``callings.watch_notices``):
    then the party is up and ready, the hero choosing first; else it falls on them asleep and strikes first. The
    half night gives its share of the rest, without a full rest's effects. ``None`` when nothing comes, or the body
    would wake the hero first (the night's own cut)."""
    from app.apps.rpg.rules import wayside
    from app.apps.rpg.rules.party.callings import watch_notices
    from app.apps.rpg.rules.rest import night

    simulation = _d(_sections.simulation_state_of(session))
    turn_key = str(next_turn(session).turn_count)
    card = wayside.camp_due(simulation, turn_key=turn_key) if rested.kind == "camp" else None
    if card is None:
        return None
    half = max(MINUTES_PER_TICK, rested.minutes * CAMP_NIGHT_SHARE // 100)
    lived = _lived(session, half, "asleep", stop_at="drain", segment="camp")
    if lived.stopped or lived.died:
        return None
    cut = night(simulation, kind="camp", share_of_night=CAMP_NIGHT_SHARE)
    slept = timed_changes(session, [*cut.changes, *lived.changes], half)
    woke, _ = reduce(dict(session), slept)
    watcher, noticed = watch_notices(simulation, turn_key=turn_key)
    opened, said, fought = wayside.open_encounter(_d(_sections.simulation_state_of(woke)), card, turn_key=turn_key,
                                                  camp=True, surprised=not noticed, seen_first=noticed)
    first = (f"In the night {watcher} sees them coming and wakes you: you are up and ready." if noticed
             else "In the night they fall on your camp while you sleep.")
    later = [TimeAdvanced(ticks=-(-fought // MINUTES_PER_TICK), minutes=fought)] if fought else []
    return Resolution([*slept, *opened, *later], [first, *said], minutes=half + fought, needs="standard_turn",
                      stepped=half + fought)


def _night_cut_short(session: Mapping[str, Any], slept: Resolution, rested: Any) -> Resolution:
    """A night's sleep stops when health would start to drain from going without, or at death (needs.md): the hours
    slept give their share of the night's rest, without a full rest's effects. Slept through, the night's body
    changes are the ones this check worked out (the rest only reads the survival record), so no second step runs."""
    from app.apps.rpg.foundation.state.changes import RestTaken, ServiceUsed
    from app.apps.rpg.rules import survival
    from app.apps.rpg.rules.rest import night

    woken = _expected_within(session, rested.minutes)  # up in time for what they mean to be at (undertakings, 11)
    lived = _lived(session, woken or rested.minutes, "asleep", stop_at="drain", segment="sleep")
    if woken and not lived.stopped and not lived.died:
        return _woken(session, slept, rested, lived)
    if not lived.stopped and not lived.died:
        return replace(slept, changes=[*slept.changes, *lived.changes], stepped=rested.minutes)
    if lived.died:
        return _fell(session, [next_turn(session), *lived.changes], [], lived.died, lived.minutes, told=True)
    share = max(1, lived.minutes * 100 // max(1, rested.minutes))
    kept = [change for change in rested.changes if isinstance(change, (ServiceUsed, RestTaken))]
    simulation = _d(_sections.simulation_state_of(session))
    cut = night(simulation, kind=rested.kind, share_of_night=share)
    before = survival.stages(simulation)
    after = survival.stages(_d(_sections.simulation_state_of(reduce(dict(session), lived.changes)[0])))
    hours = max(1, round(lived.minutes / 60))
    line = f"You wake after {hours} hour{'s' if hours != 1 else ''}: you are {_stage_said(before, after) or 'weaker'}."
    return replace(slept, changes=timed_changes(session, [*kept, *cut.changes, *lived.changes], lived.minutes),
                   lines=[line], minutes=lived.minutes, stepped=lived.minutes)


def _woken(session: Mapping[str, Any], slept: Resolution, rested: Any, lived: Any) -> Resolution:
    """A sleep cut short to be up in time for what the hero means to be at: the hours slept give their share of the
    night's rest, as a sleep cut short by need does."""
    from app.apps.rpg.foundation.state.changes import RestTaken, ServiceUsed
    from app.apps.rpg.rules.rest import night

    share = max(1, lived.minutes * 100 // max(1, rested.minutes))
    kept = [change for change in rested.changes if isinstance(change, (ServiceUsed, RestTaken))]
    cut = night(_d(_sections.simulation_state_of(session)), kind=rested.kind, share_of_night=share)
    hours = round(lived.minutes / 60)
    slept_for = f"{hours} hour{'s' if hours != 1 else ''}" if hours else "a short sleep"
    line = f"You wake after {slept_for}, in time for what you mean to be at."
    return replace(slept, changes=timed_changes(session, [*kept, *cut.changes, *lived.changes], lived.minutes),
                   lines=[line], minutes=lived.minutes, stepped=lived.minutes)


def _fell(session: Mapping[str, Any], changes: list[StateChange], lines: list[str], died: str, minutes: int, *,
          told: bool) -> Resolution:
    """A death of hunger or thirst in the turn's time (Q-78): the turn's changes so far, then the setback, its hours
    added to the turn's."""
    from app.apps.rpg.rules.combat.stakes import setback_turn
    from app.apps.rpg.session.turn.world_tick import clock_minute

    if not any(isinstance(change, TimeAdvanced) for change in changes) and minutes:
        changes = [*changes, TimeAdvanced(ticks=-(-minutes // MINUTES_PER_TICK), minutes=minutes)]
    fallen, _ = reduce(dict(session), changes)
    fell = setback_turn(fallen, reason=died, now=clock_minute(fallen), turn_key=str(next_turn(session).turn_count))
    later = [TimeAdvanced(ticks=-(-fell.minutes // MINUTES_PER_TICK), minutes=fell.minutes)] if fell.minutes else []
    return Resolution([*changes, *fell.changes, *later], [*lines, *fell.lines], minutes=minutes + fell.minutes,
                      needs=None, told=told, stepped=minutes + fell.minutes)


__all__ = ["FREE_ACTION_MINUTES", "Resolution", "free_action", "met_on_the_road", "resolve_turn"]
