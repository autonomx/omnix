"""What the hero can do and what they carry, used in a fight or out of one: an ability, a throw, a thing taken in hand."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ItemRemoved, StateChange
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import ability_use, held_abilities
from app.apps.rpg.rules.combat import offers, shots
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.distance import hero_weapon
from app.apps.rpg.rules.combat.fight import Command
from app.apps.rpg.rules.combat.fighters import blow_price, companions, person_here
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from app.apps.rpg.rules.interactions.items import bomb_of, inventory_items
from app.apps.rpg.rules.powers import contract, noticed, paying
from app.apps.rpg.session.turn.acts.law import crime_reaction
from app.apps.rpg.session.turn.fighting import asks_first, fought
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import done_in, next_turn, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card

ABILITY_MINUTES = 5  # an ability used with no fight on: a few minutes
_HARM_MEANT = re.compile(r"\b(?:attack|fight|strike|hit|hurt|harm|wound|kill|blast|burn|shock|stun|silence|break|punish|cripple|"
                         r"drop|against|anyway)(?:s|ing)?\b", re.IGNORECASE)


def use_ability(planned: PlannedAction, session: Mapping[str, Any], simulation: Mapping[str, Any],
             text: str = "") -> Resolution:
    """One of the hero's abilities in a fight, or aimed at a foe to open one (combat.md); out of a fight, one that is
    no blow is paid for and its heal heals, and the story tells the rest (``ability_use.out_of_fight``)."""
    ability = ability_use.find(session, planned.target_id)
    if ability is None:
        return refuse(session, ["You know no ability like that."])
    if ability_use.by_itself(ability):  # a perk, a trait: there is nothing to aim, to pay or to practise
        return refuse(session, [ability_use.not_ready(session, ability)])
    effect = ability_use.in_fight(ability)
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    against = effect.strikes or effect.aimed
    if not fighting and effect.only_leaves:  # whoever it is aimed at: it is for a fight's ground (fight-tactics.md, 12)
        return refuse(session, [ability_use.gives_nothing(session, ability)])
    if not fighting and against and not planned.second_target_id:
        return refuse(session, [f"{_s(ability.get('name'))} needs a foe to aim at."])
    if not fighting and against and (asked := _no_foe(planned, simulation, ability, text)):
        return refuse(session, asked[0], choices=asked[1])
    if not fighting and not against:
        turn_key = str(next_turn(session).turn_count)
        if contract.working_of(ability)[0]:  # hours of it (powers.md, 10)
            from app.apps.rpg.session.turn.working import worked

            return worked(session, ability, planned.second_target_id, turn_key=turn_key)
        return used_out_of_fight(session, ability_use.out_of_fight(session, ability, target=planned.second_target_id,
                                                                    turn_key=turn_key), turn_key)
    refusal = ability_use.not_ready(session, ability) or (ability_use.gives_nothing(session, ability) if fighting else "")
    if refusal:
        return refuse(session, [refusal])
    spent = ability_use.spend(session, ability, turn_key=str(next_turn(session).turn_count))
    paid, _ = reduce(dict(session), spent)
    gives = ability_use.restored(paid, ability)
    if gives is not None:
        spent = [*spent, gives]
        paid, _ = reduce(paid, [gives])
    begun = [*paying.told(spent), *([ability_use.restored_words(gives, _d(_d(session.get("state")).get("ability_tree")))] if gives else []),
             *([ability_use.STORY_ONLY] if held_abilities.uses(ability).story else []), *held_abilities.told(spent)]
    command = Command("ability", planned.second_target_id, said=tuple(begun), ability=effect,
                      ability_name=_s(ability.get("name")), cost=ability_use.price(ability, blow_price(simulation)),
                      to=square_said(planned.slots.square), turned=planned.slots.turned, confirmed=planned.catching)
    done = fought(session, command, after=paid, spent=spent)
    if done is None:  # aimed at something that cannot be fought
        return refuse(session, [f"There is nothing here to aim {_s(ability.get('name'))} at."])
    turn, resolved = done
    if turn.catching:  # one of their own stands in it: asked first (fight-tactics.md, 11)
        turn = replace(turn, catching=tuple(dict.fromkeys([*planned.catching, *turn.catching])))
        return replace(resolved, choices=asks_first(session, turn, _anyway(planned, ability, text)))
    return resolved


def _anyway(planned: PlannedAction, ability: Mapping[str, Any], text: str) -> Any:
    """The card that uses it after all."""
    return card("Use it anyway", text or f"I use {_s(ability.get('name'))} anyway.", "ability", planned.target_id,
                second_target_id=planned.second_target_id, square=planned.slots.square)


def _no_foe(planned: PlannedAction, simulation: Mapping[str, Any], ability: Mapping[str, Any], text: str
            ) -> tuple[list[str], tuple[Any, ...]] | None:
    """What is asked before a power that harms is used on somebody who is no foe, with the card that goes on; ``None``
    where the line says harm is meant, or the player was asked: "I use Rib-Song to steady Maren" opened a fight."""
    npc_id, person = person_here(simulation, planned.second_target_id)
    if not npc_id or npc_id in planned.catching or _HARM_MEANT.search(text) or npc_id in {
            _s(row.get("npc_id")) for row in companions(simulation)}:  # (a companion: the fight itself refuses)
        return None
    go_on = _anyway(planned, ability, text)
    go_on = go_on.model_copy(update={"action": {**go_on.action, "catching": [npc_id]}})
    return ([f"{_s(ability.get('name'))} does its target harm: used on {_s(person.get('name')) or npc_id}, "
             "it would start a fight."], (go_on,))


def used_out_of_fight(session: Mapping[str, Any], used: ability_use.Outcome, turn_key: str) -> Resolution:
    """An ability used with no fight on, the hero's or a companion's: a few minutes, and what whoever saw it does."""
    if used.refused:
        return refuse(session, used.lines)
    changes, lines, more = seen_at_it(session, used, turn_key)
    minutes = ABILITY_MINUTES + more
    return done_in(session, minutes, changes, lines, paced=True, needs="standard_turn")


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
    reacted = crime_reaction(session, changes, arrest=arrest, attacker=used.attacker or seen.attacker, turn_key=turn_key)
    if reacted is None:
        return changes, lines, 0
    return [*changes, *reacted[0]], [*lines, *reacted[1]], reacted[2]


def square_said(said: str) -> tuple[int, int] | None:
    """The square of the map a card or a click names (``ReadingSlots.square``)."""
    column, _, row = said.partition(",")
    return (int(column), int(row)) if row else None


def spent_in_a_fight(session: Mapping[str, Any], outcome: Any, *, use: Mapping[str, Any] | None = None) -> Resolution:
    """Something from the pack in a fight, paid for in points (action-points.md, 3): a thing used (``use``, the item) at
    its own price, else a weapon, a shield or a piece of gear taken in hand, put on or off."""
    if not outcome.changes:  # what is in hand already: nothing changes, and nothing is paid
        return refuse(session, outcome.lines)
    simulation = _d(_sections.simulation_state_of(session))
    after, _ = reduce(dict(session), outcome.changes)
    limit, name = offers.item_limit(use) if use is not None else (0, "")
    price = offers.item_price(simulation, use) if use is not None else points.TAKE_IN_HAND
    done = fought(session, Command("pass", said=tuple(outcome.lines), a_turn=limit, thing=name, cost=price), after=after,
                  spent=outcome.changes)
    assert done is not None  # a fight is on: there is no target to be unknown
    return done[1]


def thrown_at(session: Mapping[str, Any], item_id: str, target_ref: str = "") -> Resolution | None:
    """Something carried, thrown at a foe (ammunition.md, 8): a bomb, which is gone; or the thrown weapon in hand, whose
    blow from afar it is. ``None`` for what isn't thrown, and for no fight and no one aimed at."""
    simulation = _d(_sections.simulation_state_of(session))
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    item = next((row for row in inventory_items(simulation) if _s(row.get("item_id")) == item_id), {})
    harm = bomb_of(simulation, item_id)
    if harm is None and not (item and shots.is_thrown(item)) or not (fighting or target_ref):
        return None
    name = _s(item.get("name")) or item_id
    if harm is None:
        if _s(hero_weapon(simulation).get("item_id")) != item_id:
            return refuse(session, [f"Take your {name} in hand first."])
        done = fought(session, Command("attack", target_ref))
    else:
        spent = [ItemRemoved(item_id=item_id, quantity=1, definition_id=definition_id_of(item))]
        after, _ = reduce(dict(session), spent)
        done = fought(session, Command("throw", target_ref, thing=name, harm=harm, cost=offers.item_price(simulation, item),
                                       a_turn=offers.item_limit(item)[0]), after=after, spent=spent)
    if done is None:
        return refuse(session, [f"There is no one like that here to throw your {name} at."])
    return done[1]


def let_go(session: Mapping[str, Any], ref: str = "") -> Resolution:
    """What the hero holds, let go of (edge-reactions-and-sustain.md, 4.4): no turn and no time, in a fight or not."""
    changes, lines = held_abilities.let_go(_d(_sections.simulation_state_of(session)), ref)
    return Resolution(changes, lines, refused=not changes, told=False,
                      action_result={"kind": "let_go", "detail": " ".join(lines)})


__all__ = ["let_go", "seen_at_it", "spent_in_a_fight", "square_said", "thrown_at", "use_ability", "used_out_of_fight"]
