"""What a turn comes to (``Resolution``), and the acts with a rule of their own: abilities, throws, trespass, the law about."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Callable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import ActCommitted, ItemRemoved, StateChange, TimeAdvanced, TurnCounted
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ability_use, held_abilities
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.fighters import blow_price
from app.apps.rpg.rules.interactions.items import inventory_items
from app.apps.rpg.rules.powers import contract, noticed, paying, wards
from app.apps.rpg.session.turn.fighting import asks_first, fought
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.foundation.state import access as _sections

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
    # Said to the player beside the story, by the game itself: not told to the narrator, nor written in the journal.
    notices: tuple[str, ...] = ()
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


def _ability(planned: PlannedAction, session: Mapping[str, Any], simulation: Mapping[str, Any],
             text: str = "") -> Resolution:
    """One of the hero's abilities in a fight, or aimed at a foe to open one (combat.md); out of a fight, one that is
    no blow is paid for and its heal heals, and the story tells the rest (``ability_use.out_of_fight``)."""
    ability = ability_use.find(session, planned.target_id)
    if ability is None:
        return Resolution([next_turn(session)], ["You know no ability like that."], refused=True, told=False)
    if ability_use.by_itself(ability):  # a perk, a trait: there is nothing to aim, to pay or to practise
        return Resolution([next_turn(session)], [ability_use.not_ready(session, ability)], refused=True, told=False)
    effect = ability_use.in_fight(ability)
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    against = effect.strikes or effect.aimed
    if not fighting and effect.only_leaves:  # whoever it is aimed at: it is for a fight's ground (fight-tactics.md, 12)
        return Resolution([next_turn(session)], [ability_use.gives_nothing(session, ability)], refused=True, told=False)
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
                  to=square_said(planned.slots.square), turned=planned.slots.turned, confirmed=planned.catching)
    if done is None:  # aimed at something that cannot be fought
        return Resolution([next_turn(session)], [f"There is nothing here to aim {_s(ability.get('name'))} at."],
                          refused=True, told=False)
    turn, resolved = done
    if turn.catching:  # one of their own stands in it: asked first (fight-tactics.md, 11)
        from app.apps.rpg.session.turn.suggestions import card

        go_on = card("Use it anyway", text or f"I use {_s(ability.get('name'))} anyway.", "ability", planned.target_id,
                     second_target_id=planned.second_target_id, square=planned.slots.square)
        return replace(resolved, choices=asks_first(session, turn, go_on))
    return resolved


def square_said(said: str) -> tuple[int, int] | None:
    """The square of the map a card or a click names (``ReadingSlots.square``)."""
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


def law_around(planned: PlannedAction, session: Mapping[str, Any],
               resolve: Callable[[Mapping[str, Any]], Resolution]) -> Resolution:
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
        return replace(resolved, changes=[*there, *resolved.changes], lines=[*said, *resolved.lines])
    first = reach.law_first(simulation, turn_key=str(next_turn(session).turn_count))
    if first is None:
        return _wards_saw(session, resolve(session))
    changes, lines, minutes = first
    if lines:  # the watch stops the hero: the action waits
        return Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, needs="standard_turn")
    resolved = _wards_saw(session, resolve(session))  # nothing came of it: the action goes on, the entry cleared
    return replace(resolved, changes=[*resolved.changes, *changes])


def _wards_saw(session: Mapping[str, Any], resolved: Resolution) -> Resolution:
    """A turn with what a ward that sees tells of the offences done under it (powers.md, 10), known at once."""
    acts = [change for change in resolved.changes if isinstance(change, ActCommitted)]
    if not acts:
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


def _expected_within(session: Mapping[str, Any], minutes: int) -> int:
    """The minutes until what the hero believes is on, that they are in or mean to be at, their own hearing, or a
    contest they are entered for, when it comes inside ``minutes`` from now, in whole ticks (at least one); else 0
    (undertakings.md, 11: it ends a wait)."""
    from app.apps.rpg.rules import contests
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.undertakings.played import expected_at
    from app.apps.rpg.session.turn.world_tick import clock_minute

    now = clock_minute(session)
    simulation = _d(_sections.simulation_state_of(session))
    expected = min((at for at in (expected_at(simulation, now), court.expected_at(simulation, now),
                                  contests.expected_at(simulation, now)) if at is not None), default=now + minutes)
    if expected >= now + minutes:
        return 0
    return max(MINUTES_PER_TICK, (expected - now) // MINUTES_PER_TICK * MINUTES_PER_TICK)
