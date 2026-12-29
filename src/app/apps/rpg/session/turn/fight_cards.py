"""The cards of a fight (evolution roadmap EV-2, EV-9; docs/rpg/design/action-points.md, 4 and 8): what the hero could do
with the points of their turn, each with its price, and why one can't be paid for."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
from app.apps.rpg.rules import ability_use, routines
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import (
    afflictions, aims, companion_powers, distance, fight_perks, hero_acts, hero_turn, offers, shots, ways_out,
)
from app.apps.rpg.rules import settings
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.crime import arrest as arrests, law as crime_law
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.intrigue.tie import read_by
from app.apps.rpg.rules.party.orders import POWER
from app.apps.rpg.rules.powers import card as power_card
from app.apps.rpg.rules.wording import the, weakness_told
from app.apps.rpg.session.turn.animals import fight_card
from app.apps.rpg.session.turn.suggestions import card

MAX_MOVES, MAX_ABILITIES = 10, 3


def fight_cards(document: Mapping[str, Any], written: Sequence[Mapping[str, Any]] = ()) -> list[Suggestion]:
    """A fight's moves (EV-2): its foes to strike, or to close on, a known weakness to use, the turn to end, stepping
    clear and breaking away (never from a fight with no escape), the companions' common orders and powers, and the hero's
    abilities ready to use. ``written``: the hero's map as the turn under way leaves it (``fighting.ground_of``)."""
    simulation = _d(_sections.simulation_state_of(document))
    return [*_moves(document, simulation, written)[:MAX_MOVES], *_companions_powers(document, simulation, written), *_abilities(document, written)]


def standing_foes(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    combat = _d(_sections.combat_state_of(simulation))
    return [{"actor_id": actor, **_d(row)} for actor, row in _d(combat.get("participants")).items()
            if _s(_d(row).get("side")) == "enemy" and distance.in_the_fight(_d(row))
            and not distance.waiting(combat, actor)]


def _at(price: int, combat: Mapping[str, Any], label: str, command: str, family: str, target_id: str = "",
        *, uses: str = "", **more: Any) -> Suggestion:
    """A card with its price, what it ``uses`` up, and the fight's own words for why it can't be paid."""
    offered = card(label, command, family, target_id, **more)
    if not hero_turn.record(combat):
        return offered.model_copy(update={"uses": uses}) if uses else offered
    return offered.model_copy(update={"uses": uses, "price": price, "refused": hero_turn.refusal(combat, price)})


def _going(price: int, combat: Mapping[str, Any], label: str, command: str, family: str, target_id: str = "",
           **more: Any) -> Suggestion:
    """A card that takes the hero somewhere: refused while they are pinned (powers.md, 5)."""
    row = _at(price, combat, label, command, family, target_id, **more)
    pinned = afflictions.has(_d(_d(combat.get("participants")).get("player")), "pinned")
    return row.model_copy(update={"refused": hero_acts.PINNED}) if pinned else row


def _called(foe: Mapping[str, Any]) -> str:
    """A foe as a card names it: one of its kind with "the"; a person or a champion by their own name alone, as the
    fight's lines tell them (``exchange_lines.fighter_name``)."""
    own = _s(foe.get("kind")) == "person" or _s(foe.get("rank")) == "champion"
    return _s(foe.get("name")) if own else the(_s(foe.get("name")))


def _ways(document: Mapping[str, Any], simulation: Mapping[str, Any], combat: Mapping[str, Any],
          foes: list[dict[str, Any]], written: Sequence[Mapping[str, Any]], *, shoots: bool) -> list[Suggestion]:
    """Getting to a foe, when none is in reach: closing in, and charging. On the hero's map they go to the nearest one
    there is a way to, for what the walk takes of the points left; charged only when it is near enough."""
    from app.apps.rpg.session.turn.fighting import ground_of

    ground = ground_of(document, written) if distance.on_the_grid(combat) else None
    foe, price, charges = foes[0], fight_perks.step_price(simulation, combat, points.CLOSE_IN), not hero_turn.acted(combat) and not shoots
    if ground is not None:
        field, reach = ground[0], distance.melee_reach(distance.hero_weapon(simulation))
        ways = [(way, row) for row in foes if (way := field.approach(combat, _s(row.get("actor_id")), reach=reach)) is not None]
        if not ways:
            return []
        way, foe = min(ways, key=lambda found: found[0].cost)
        part = field.as_far_as(combat, way, hero_turn.left(combat) + fight_perks.free_steps(simulation, combat))
        if len(part.path) < 2:
            return []
        price, charges = fight_perks.step_price(simulation, combat, part.cost), charges and way.cost <= points.CHARGE_SQUARES
    name = _called(foe)
    offered = [_going(price, combat, f"Close in on {name}", f"I close in on {name}.", "attack", _ref(foe),
                      fight_move="close_in")]
    if charges:
        offered.append(_going(hero_turn.most(combat), combat, f"Charge {name}", f"I charge {name}.", "attack",
                              _ref(foe), fight_move="charge"))
    return offered


def _strikes(document: Mapping[str, Any], simulation: Mapping[str, Any], combat: Mapping[str, Any],
             foes: list[dict[str, Any]], written: Sequence[Mapping[str, Any]]) -> list[Suggestion]:
    """A blow at the first two foes, those in reach first; the rest of the turn at one of them; its weakness when the
    hero knows its kind; and the way to one who is out of reach."""
    (blow, shoots), left, held = offers.blow_now(simulation, combat), hero_turn.left(combat), shots.in_hand(simulation, combat)
    near = foes if shoots else [foe for foe in foes if distance.in_reach(combat, _s(foe.get("actor_id")))]

    def uses(foe: Mapping[str, Any]) -> str:  # a thrown weapon strikes by hand at one beside the hero
        by_hand = held.thrown and distance.in_reach(combat, _s(foe.get("actor_id")))
        return "" if by_hand or held.thrown and not settings.ammunition_counted(simulation) else shots.uses(held)

    offered = [_at(blow, combat, f"Attack {_called(foe)}", f"I attack {_called(foe)}.", "attack",
                   _ref(foe), uses=uses(foe)) for foe in near[:2]]
    if not shots.can_reload(held) and (held.unloaded or not near):
        offered.append(_at(shots.reload_price(simulation, held), combat, f"Reload your {held.name}",
                           f"I reload my {held.name}.", "attack", fight_move="reload"))
    if near and left >= 2 * blow and not (shoots and held.takes is not None and held.left < 2):
        offered.append(_at(blow * (left // blow), combat, f"Keep striking {_called(near[0])}",
                           f"I keep striking {_called(near[0])}.", "attack", _ref(near[0]),
                           fight_move="keep_striking"))
    known = _known_entries(simulation)
    for foe in near[:1]:  # its weakness, when the hero has met or heard of its kind; one a turn
        weak = next((_d(row) for row in _l(foe.get("vulnerabilities")) if _s(_d(row).get("trigger_tag"))), None)
        if weak and _s(foe.get("definition_id")) in known and not hero_turn.times(combat, "weakness"):
            name = weakness_told(weak, _s(weak.get("trigger_tag")))
            offered.append(_at(blow, combat, f"Use its weakness: {name}", f"I use {name} against {_called(foe)}.",
                               "attack", _ref(foe), weakness=_s(weak.get("trigger_tag"))))
    return [*offered, *_ways(document, simulation, combat, foes, written, shoots=held.shoots)] if foes and not near else offered


def _ref(foe: Mapping[str, Any]) -> str:
    return _s(foe.get("definition_id")) or _s(foe.get("actor_id"))


def _turn_over(combat: Mapping[str, Any]) -> Suggestion:
    """Ending the turn, and the defence that what is left of it gives: before anything is done, a whole turn held back."""
    held = points.unspent(hero_turn.left(combat), hero_turn.most(combat))
    gives = f" · +{held} defence" if held else ""
    return (card(f"End turn{gives}", "I end my turn.", "wait") if hero_turn.acted(combat)
            else card(f"Defend{gives}", "I defend myself.", "defend"))


def _moves(document: Mapping[str, Any], simulation: Mapping[str, Any],
           written: Sequence[Mapping[str, Any]]) -> list[Suggestion]:
    combat, foes = _d(_sections.combat_state_of(simulation)), standing_foes(simulation)
    whole, first = hero_turn.most(combat), not hero_turn.acted(combat)
    offered = [*_strikes(document, simulation, combat, foes, written), _turn_over(combat)]
    if first and any(distance.gets_to(combat, _s(foe.get("actor_id")), "player") for foe in foes):
        offered.append(_going(whole, combat, "Step clear", "I step clear of them.", "attack", fight_move="step_clear"))
    if first and not any(foe.get("no_escape") for foe in foes):
        offered.append(_going(whole, combat, "Break away", "I break away and flee.", "flee"))
    if first and _s(combat.get("law")):  # going quietly is open at any point, a bribe where one is to be had
        from app.apps.rpg.session.turn.stealth_cards import law_cards

        offered = law_cards(simulation, held=True) + offered
    if first and not ways_out.blooded(combat):
        offered = _before_blows(simulation, combat, foes, offered)
    for npc_id in routines.with_hero(simulation)[:1]:
        name = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or npc_id
        offered += [card(f"{name}: guard me", f"{name}, guard me.", "order", npc_id, order="guard"),
                    card(f"{name}: flank it", f"{name}, flank it.", "order", npc_id, order="flank"),
                    card(f"{name}: hang back", f"{name}, hang back.", "order", npc_id, order="back")]
    return offered


def _companions_powers(document: Mapping[str, Any], simulation: Mapping[str, Any],
                       written: Sequence[Mapping[str, Any]]) -> list[Suggestion]:
    """The powers the companions could be told to use now (powers.md, 8), on whom they would use each; one that lays
    something, where there is a place for it (fight-tactics.md, 12)."""
    from app.apps.rpg.session.turn.fighting import ground_of

    combat, offered = _d(_sections.combat_state_of(simulation)), []
    found = ground_of(document, written) if routines.with_hero(simulation) else None
    for npc_id in routines.with_hero(simulation):
        row = _d(_d(combat.get("participants")).get(npc_id))
        if int(row.get("hp") or 0) <= 0:
            continue
        name = _s(row.get("name")) or npc_id
        for use in companion_powers.left_to_them(simulation, combat, npc_id):
            ground = found[0] if found and use.lays else None  # they walk for the others: how far off isn't asked
            whom, power = companion_powers.on_whom(combat, npc_id, use, "", "", ground), _s(use.ability.get("name"))
            if whom:
                at = ("" if whom == npc_id else " before me" if use.barrier else " on me" if whom == "player"
                      else f" on {hero_acts.called(combat, whom)}")
                offered.append(card(f"{name}: use {power}{at}", f"{name}, use {power}{at}.", "order", npc_id,
                                    order=f"{POWER}{use.ability_id}", second_target_id=whom))
    return offered[:MAX_ABILITIES]


NAMED = ". They will write down who you are"  # what paying or going quietly in a disguise means (stealth-and-intrigue.md)


def _before_blows(simulation: Mapping[str, Any], combat: Mapping[str, Any], foes: list[dict[str, Any]],
                  offered: list[Suggestion]) -> list[Suggestion]:
    """Before blows: paying, slipping past, and for a foe that speaks, talking it down (encounters.md)."""
    law = _s(combat.get("law"))
    arrest = bool(law) and not combat.get("hunters")
    toll = int(combat.get("toll") or 0)
    if arrest:  # an arrest reads the live record: what is owed now, and whether the hero can pay it

        against = read_by(simulation, law)  # what it has against whoever it stopped
        toll = crime_law.legal_status(against, law).fine_due if toll else 0
        toll = toll if toll and arrests.can_pay(against, law, toll) else 0
    if toll and combat.get("fine") is True:  # the watch's fine (Q-137)
        offered.insert(0, card(f"Pay the fine ({coins(toll, simulation)}){NAMED if arrest and _s(combat.get('guise')) else ''}", "I pay the fine.", "wayside", wayside="pay"))
    elif toll:  # a band's toll, paid to pass (Q-90)
        offered.insert(0, card(f"Pay the toll ({coins(toll, simulation)})", "I pay the toll.", "wayside", wayside="pay"))

    if (handled := fight_card(simulation, combat)) is not None:  # a beast that means no harm (living-nature.md, 5.2)
        offered.insert(0, handled)
    if not arrest:  # the watch: no slipping past
        offered.append(card("Slip past", "I sneak past it.", "check", check="sneak"))
    if (foes and all(_s(foe.get("kind")) == "person" or foe.get("speaks") is True for foe in foes)
            and not (arrest and (combat.get("warned") or not arrests.talkable(against, law)))):  # small
        offered.append(card("Talk it down", "I try to talk it down.", "check", check="persuade"))
    return offered


def _known_entries(simulation: Mapping[str, Any]) -> set[str]:
    from app.apps.rpg.rules.hero_knowledge import known_entries

    return set(known_entries(simulation))


def _abilities(document: Mapping[str, Any], written: Sequence[Mapping[str, Any]] = ()) -> list[Suggestion]:
    """The hero's abilities ready to use (EV-2), at a foe within reach before one who isn't, by name when several stand,
    and at their price; a power aimed at foes where it would do the most, with whom it catches (powers.md, 4). One that only leaves something on the ground is
    aimed at nobody: the grid asks for its place, else it takes its own (fight-tactics.md, 12)."""
    from app.apps.rpg.session.turn.fighting import ground_of

    simulation = _d(_sections.simulation_state_of(document))
    combat, foes, prices = _d(_sections.combat_state_of(simulation)), standing_foes(simulation), offers.ability_prices(document)
    known = {_s(row.get("ability_id")): row for row in ability_use.known(document)}
    ground, offered = ground_of(document, written), []
    foe = next((row for row in foes if distance.in_reach(combat, _s(row.get("actor_id")))), foes[0] if foes else {})
    for ability_id, price in [(key, price) for key, price in prices.items() if key][:MAX_ABILITIES]:
        name, effect = _s(known[ability_id].get("name")), ability_use.in_fight(known[ability_id])
        ways = aims.ways_to_aim(simulation, effect, ground[0] if ground else None)
        uses = power_card.words(document, known[ability_id])
        on = f" on {_called(foe)}" if len(foes) > 1 and (effect.strikes or effect.aimed or effect.hinder) else ""
        offered += [_aimed(price, combat, ability_id, name, effect, aim, uses) for aim in ways] or [_at(
            price, combat, f"Use {name}{on}", f"I use {name}{on}.", "ability", ability_id, uses=uses,
            second_target_id=_ref(foe) if foe and not effect.only_leaves else "")]
    return offered


def _aimed(price: int, combat: Mapping[str, Any], ability_id: str, name: str, effect: FightEffect, aim: aims.Aim,
           uses: str) -> Suggestion:
    """A power's card: at whom, or over which square, whom it catches, and why it can't be let off."""
    assert effect.power is not None
    at = ("" if effect.power.shape == "around" else f" on {hero_acts.called(combat, aim.target)}" if aim.target
          else " between them")
    row = _at(price, combat, f"Use {name}{at}", f"I use {name}{at}.", "ability", ability_id, uses=uses, second_target_id=aim.target,
              square=",".join(map(str, aim.to)) if aim.to else "")
    return row.model_copy(update={"catches": aims.caught_words(combat, effect.power, aim.caught),
                                  "refused": aim.caught.refused or row.refused})


__all__ = ["fight_cards", "standing_foes"]
