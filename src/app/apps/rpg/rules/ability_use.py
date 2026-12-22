"""The hero's abilities, used (RQ-2.6 part 2; docs/rpg/design/combat.md): pure, from the campaign to the changes.

An ability is the hero's own (``state.ability_tree``), used once it is unlocked (``state.ability_state``), ready
(its cooldown, counted in the hero's turns, is over), paid for (its stamina or the world's power, less what the
hero's ranks in its skill take off) and, when it needs an augment, with that augment installed (ability-trees.md).
In a fight its effect operations say what it does there: a blow made sharper and harder (``resource_delta`` on the target's health, with an
attack check's bonus), a heal of the hero, or a target hindered (a negative check on an enemy, for its turns); which
check names count on what is ``tree.EFFECT_CHECKS``. Out
of a fight it is paid for and begins its cooldown the same way, and its heal heals. Help for a check is readied, or held
for a while (``rules/held_abilities.py``); an ability none of whose effects a rule keeps is the story's to tell, and
costs nothing. The hotbar holds the hero's active abilities, one to a slot (1 to 10).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import AbilityUsed, HotbarChanged, HpChanged, ResourcesChanged, StateChange
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.combat import points, quickened
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.survival import boost_gained

DAMAGE_PER_BONUS = 4  # an ability's health damage is on the hero's 100-point scale: every 4 is +1 to the blow


@dataclass(frozen=True)
class FightEffect:
    """What an ability does in a fight."""

    strikes: bool = False
    damage_bonus: int = 0
    accuracy_bonus: int = 0
    heal: int = 0
    hinder: int = 0  # taken from the target's blows
    hinder_turns: int = 0
    reveals: str = ""  # a clue it lays bare of the target ("weakness": the bestiary learns it, enemies.md 13b)
    reach: str = ""  # "melee" or "ranged"; "" fights at the reach of the weapon in hand (combat.md, part 3)
    squares: int = 0  # how far its author says it goes on the map; 0 for one that names no number
    a_turn: int = 1  # how often a turn holds it (action-points.md, 3)
    restores: bool = False  # stamina or power given back (``restored``)
    quickens: int = 0  # points more in each of the hero's next turns (action-points.md, 2)
    powered: bool = False  # paid from the power pool: nothing leaves the weapon for it (ammunition.md, 4)


def known(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's unlocked abilities, as their tree defines them."""
    state = _d(document.get("state"))
    unlocked = {_s(ability_id) for ability_id in _l(_d(state.get("ability_state")).get("unlocked"))}
    return [_d(row) for row in _l(_d(state.get("ability_tree")).get("abilities"))
            if _s(_d(row).get("ability_id")) in unlocked and _s(_d(row).get("name"))]


def find(document: Mapping[str, Any], ref: str) -> dict[str, Any] | None:
    """An unlocked ability by id, hotbar slot, or its name in the player's words."""
    abilities = known(document)
    wanted = _s(ref).strip()
    slot = _s(_d(_d(document.get("state")).get("hotbar")).get(wanted))
    for row in abilities:
        if _s(row.get("ability_id")) in {wanted, slot}:
            return row
    words = re.findall(r"[a-z]+", wanted.casefold())
    named = [row for row in abilities if all(word in words for word in re.findall(r"[a-z]+", _s(row.get("name")).casefold()))]
    return max(named, key=lambda row: len(_s(row.get("name"))), default=None)


PRACTICE_PER_USE = 5  # using an ability is practice in the skill it hangs off (ability-trees.md)


def _skill_of(document: Mapping[str, Any], ability: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """The hero's skill the ability hangs off (its ``requires_skill``), and that skill's row; ("", {}) for none."""
    skill_id = _s(_d(ability.get("requires_skill")).get("skill_id"))
    player = _d(_sections.player_state_of(_d(_sections.simulation_state_of(document))))
    return (skill_id, _d(_d(player.get("skills")).get(skill_id))) if skill_id else ("", {})


def costs(ability: Mapping[str, Any], document: Mapping[str, Any] | None = None) -> dict[str, int]:
    """What the ability costs: its stamina or power, less what the hero's ranks in its skill take off; nothing for one
    that is the story's alone (Q-631)."""
    if held_abilities.story_only(ability):
        return {}
    off = growth_tree.hero_effects(_skill_of(document, ability)[1]).get("cost", 0) if document is not None else 0
    paid = {name: max(0, int(amount) - off) for name, amount in _d(ability.get("resource_cost")).items()
            if name in {"stamina", "mana"} and int(amount or 0) > 0}
    return {name: amount for name, amount in paid.items() if amount > 0}


def cooldown(ability: Mapping[str, Any], document: Mapping[str, Any]) -> int:
    if held_abilities.story_only(ability):
        return 0
    off = growth_tree.hero_effects(_skill_of(document, ability)[1]).get("cooldown", 0)
    return max(0, int(ability.get("cooldown_turns") or 0) - off)


def _augment_missing(document: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """The augment the ability needs that the hero does not have installed (its name), or ""."""
    augment = _s(ability.get("requires_augment"))
    if not augment:
        return ""
    player = _d(_sections.player_state_of(_d(_sections.simulation_state_of(document))))
    if augment in {_s(item) for item in _l(_d(player.get("growth")).get("augments"))}:
        return ""
    tree = _d(_d(document.get("state")).get("ability_tree"))
    return _s(_d(growth_tree.augments(tree).get(augment)).get("name")) or augment


def _turn(document: Mapping[str, Any]) -> int:
    return _sections.played_turns_of(document) + 1  # the turn being played (action-points.md, 7)


def _pools(document: Mapping[str, Any]) -> dict[str, Any]:
    return {**_d(_d(_d(document.get("state")).get("player")).get("resources")),
            **_d(_d(_sections.player_state_of(_d(_sections.simulation_state_of(document)))).get("resources"))}


def not_ready(document: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """Why the ability cannot be used now, in the game's words, or "" when it can."""
    name = _s(ability.get("name"))
    if _s(held_abilities.sustained(_d(_sections.simulation_state_of(document))).get("ability_id")) == _s(ability.get("ability_id")):
        return f"You are holding {name} already."
    ready_at = int(_d(_d(_d(document.get("state")).get("ability_state")).get("ready_at")).get(_s(ability.get("ability_id"))) or 0)
    if ready_at > _turn(document):
        left = ready_at - _turn(document)
        return f"{name} is not ready yet ({left} more turn{'s' if left != 1 else ''})."
    quickens = in_fight(ability).quickens
    if quickens and all(_s(_d(op).get("op")) == "quicken" for op in _l(ability.get("effect_ops"))) and not _quickened(document, quickens):
        return f"Something as strong already quickens you: {name} would add nothing."
    missing = _augment_missing(document, ability)
    if missing:
        return f"{name} needs your {missing} installed."
    shot = _no_shot(_d(_sections.simulation_state_of(document)), ability)
    if shot:
        return shot
    resources = _pools(document)
    tree = _d(_d(document.get("state")).get("ability_tree"))
    for resource, amount in costs(ability, document).items():
        have = int(_d(resources.get(resource)).get("current") or 0)
        if have < amount:
            label = growth_tree.pool_label(tree, resource) if growth_tree.is_growth_tree(tree) else resource
            return f"{name} needs {amount} {label}; you have {have}."
    return ""


def _no_shot(simulation: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """Why an ability that strikes has nothing to strike with (ammunition.md, 4): one that shoots on its own account
    needs a weapon that shoots in hand, and any shot needs what that weapon takes. Nothing is needed for one paid from
    the power pool, nor where the campaign doesn't count."""
    from app.apps.rpg.rules.combat import shots

    effect = in_fight(ability)
    if not effect.strikes or effect.powered or effect.reach == "melee" or not shots.counted(simulation):
        return ""
    held = shots.in_hand(simulation, _d(_sections.combat_state_of(simulation)))
    if not held.shoots:
        return f"{_s(ability.get('name'))} needs a weapon that shoots in your hand." if effect.reach == "ranged" else ""
    return shots.refusal(held) if held.empty else ""


def _quickened(document: Mapping[str, Any], amount: int) -> list[StateChange]:
    """What an ability that quickens by ``amount`` begins: nothing when something as strong is running."""
    simulation = _d(_sections.simulation_state_of(document))
    return boost_gained(simulation, quickened.TARGET, amount, now=clock(simulation)) if amount else []


def spend(document: Mapping[str, Any], ability: Mapping[str, Any]) -> list[StateChange]:
    """Using it: its cost paid, its cooldown begun (a sustained one's only as it ends), what it readies or holds begun,
    and practice in the skill it hangs off (ability-trees.md), none for one that costs nothing: the story's alone."""
    paid = costs(ability, document)
    changes: list[StateChange] = []
    if paid:
        changes.append(ResourcesChanged(stamina=-paid.get("stamina", 0), mana=-paid.get("mana", 0),
                                        reason=_s(ability.get("ability_id"))))
    changes.append(AbilityUsed(ability_id=_s(ability.get("ability_id")), name=_s(ability.get("name")),
                               ready_at_turn=0 if held_abilities.uses(ability).sustained
                               else _turn(document) + cooldown(ability, document) + 1))
    changes += held_abilities.started(_d(_sections.simulation_state_of(document)), ability,
                                      cooldown=cooldown(ability, document))
    changes += _quickened(document, in_fight(ability).quickens)
    skill_id = _skill_of(document, ability)[0]
    if skill_id and not held_abilities.story_only(ability):
        changes += progression.practice(_d(_sections.simulation_state_of(document)), skill_id, PRACTICE_PER_USE)[0]
    return changes


def in_fight(ability: Mapping[str, Any]) -> FightEffect:
    """What the ability's effect operations do in a fight. Its help to blows sharpens its own blow; a sustained one's is
    held instead, and counts on that blow as on the next (``held_abilities.blow_help``)."""
    restores = False
    holds = bool(held_abilities.uses(ability).sustained)
    strikes, damage, accuracy, heal, hinder, turns, quickens, reveals = False, 0, 0, 0, 0, 0, 0, ""
    authored = ability.get("range")  # an author's range wins (combat.md, part 3)
    reach = (_s(authored) if _s(authored) in {"melee", "ranged"}
             else ("melee" if authored <= 2 else "ranged") if isinstance(authored, int) and not isinstance(authored, bool)
             else "")
    for op in map(_d, _l(ability.get("effect_ops"))):
        kind, amount, check = _s(op.get("op")), int(op.get("amount") or 0), _s(op.get("check"))
        if not reach and check in {"melee_attack", "ranged_attack"}:
            reach = check.removesuffix("_attack")
        if kind == "reveal_clue":
            reveals = reveals or _s(op.get("clue_tag"))
        if kind == "resource_delta" and _s(op.get("resource")) == "hp":
            if _s(op.get("target")) in {"target", "enemy"} and amount < 0:
                strikes, damage = True, damage + math.ceil(-amount / DAMAGE_PER_BONUS)
            elif amount > 0:
                heal += amount
        restores = restores or (kind == "resource_delta" and amount > 0 and _s(op.get("target")) == "self"
                                and _s(op.get("resource")) in {"stamina", "mana"})
        quickens = max(quickens, amount if kind == "quicken" else 0)
        counts_on = growth_tree.counts_on(check) if kind == "modify_next_check" else ()
        if amount > 0 and {growth_tree.MELEE_BLOW, growth_tree.RANGED_BLOW}.intersection(counts_on):
            accuracy += 0 if holds else amount
        elif amount < 0 and growth_tree.FOE_BLOW in counts_on:
            hinder, turns = hinder - amount, max(turns, int(op.get("duration_turns") or 1))
    return FightEffect(strikes=strikes, damage_bonus=damage, accuracy_bonus=accuracy, heal=heal, hinder=hinder,
                       hinder_turns=turns, reveals=reveals, reach=reach,
                       squares=authored if isinstance(authored, int) and not isinstance(authored, bool) and authored > 2 else 0,
                       a_turn=max(1, int(ability.get("a_turn") or 1)), quickens=quickens,
                       restores=restores, powered=powered(ability))


def powered(ability: Mapping[str, Any]) -> bool:
    """Paid for from the power pool: nothing leaves a weapon for it (ammunition.md, 4)."""
    return int(_d(ability.get("resource_cost")).get("mana") or 0) > 0


def needs_a_shooter(ability: Mapping[str, Any]) -> bool:
    """Whether it strikes from afar with the hero's own weapon, and so needs one that shoots in hand."""
    effect = in_fight(ability)
    return effect.strikes and effect.reach == "ranged" and not powered(ability)


def price(ability: Mapping[str, Any], weapon: int) -> int:
    """What using it in a fight costs in points (action-points.md, 3), with a ``weapon`` whose blow costs so many."""
    return points.ability_price(ability.get("points"), strikes=in_fight(ability).strikes, weapon=weapon,
                                powered=powered(ability))


# Said of an ability with an effect no rule keeps (Q-631): the narrator may show it, and claims no result of it.
STORY_ONLY = "What else it shows is for the story to tell: by itself it finds nothing, opens nothing and wins no one over."


def restored(document: Mapping[str, Any], ability: Mapping[str, Any]) -> ResourcesChanged | None:
    """The stamina or power it gives the hero back, in a fight as outside one (edge-reactions-and-sustain.md, 4.5a),
    after its cost is paid: the pools keep their maximum."""
    given = {"stamina": 0, "mana": 0}
    for op in map(_d, _l(ability.get("effect_ops"))):
        resource, amount = _s(op.get("resource")), int(op.get("amount") or 0)
        if _s(op.get("op")) == "resource_delta" and _s(op.get("target")) == "self" and resource in given and amount > 0:
            given[resource] += amount
    pools = _pools(document)
    for resource, amount in given.items():
        pool = _d(pools.get(resource))
        if amount and pool.get("max") is not None:
            given[resource] = max(0, min(amount, int(pool.get("max") or 0) - int(pool.get("current") or 0)))
    return ResourcesChanged(**given, reason=f"{_s(ability.get('ability_id'))}:restored") if any(given.values()) else None


def restored_words(change: ResourcesChanged, tree: Mapping[str, Any]) -> str:
    names = [(amount, growth_tree.pool_label(tree, pool) if growth_tree.is_growth_tree(tree) else pool)
             for pool, amount in (("stamina", change.stamina), ("mana", change.mana)) if amount]
    # Mid-sentence, so a pool's name is written small; an acronym keeps its capitals.
    return " and ".join(f"{amount} {name if name.isupper() else name.lower()}" for amount, name in names) + " comes back to you."


def gives_nothing(document: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """Why using it would do nothing at all, in a fight or out of one: it only gives back stamina or power, and the hero
    lacks none. "" when it does something."""
    if _d(_sections.combat_state_of(_d(_sections.simulation_state_of(document)))).get("active") is True and (
            waits := waits_for_peace(ability)):
        return waits
    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    only = bool(ops) and all(_s(op.get("op")) == "resource_delta" and _s(op.get("resource")) in {"stamina", "mana"} for op in ops)
    return (f"You lack nothing {_s(ability.get('name'))} would give back." if only and restored(document, ability) is None
            else "")


@dataclass(frozen=True)
class Outcome:
    """A use, or a hotbar change: the changes, the game's lines, and whether it was refused (nothing changes)."""

    changes: list[StateChange]
    lines: list[str]
    refused: bool = False


def out_of_fight(document: Mapping[str, Any], ability: Mapping[str, Any]) -> Outcome:
    """The ability used with no fight on: paid for and its cooldown begun; its heal heals the hero, up to their
    maximum health, and what it restores of their own stamina or mana comes back (the pools keep their maximum).
    Refused, in the game's words, when it is not ready, not paid for or would give nothing back."""
    refusal = not_ready(document, ability) or gives_nothing(document, ability)
    if refusal:
        return Outcome([], [refusal], refused=True)
    name = _s(ability.get("name"))
    eased, said, refusal = _cleared(document, ability)
    if refusal:
        return Outcome([], [refusal], refused=True)
    changes = [*spend(document, ability), *eased]
    player = _d(_sections.player_state_of(_d(_sections.simulation_state_of(document))))
    pool = _d(_d(player.get("resources")).get("hp"))  # as the fight rule reads it
    maximum = int(pool.get("max") or player.get("max_hp") or 20)
    current = int(raw_current if (raw_current := pool.get("current")) is not None else player.get("hp") or maximum)
    healed = min(in_fight(ability).heal, max(0, maximum - current))
    lines = [f"You use {name}."]
    if held_abilities.uses(ability).story:
        lines.append(STORY_ONLY)
    if healed:
        changes.append(HpChanged(delta=healed))
        lines[0] = f"You use {name}, and {healed} health comes back to you."
    gives = restored(reduce(dict(document), changes)[0], ability)
    if gives is not None:
        changes.append(gives)
        lines.append(restored_words(gives, _d(_d(document.get("state")).get("ability_tree"))))
    return Outcome(changes, [*lines, *said, *held_abilities.told(changes)])


def _cleared(document: Mapping[str, Any], ability: Mapping[str, Any]) -> tuple[list[StateChange], list[str], str]:
    """What the wounds and illnesses it takes off come to for the hero (disease-and-medicine.md, 8): the changes and
    lines, or why it is refused when that is all it does and there is nothing for it to act on."""
    from app.apps.rpg.rules.health.treat import eased_by

    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    named = list(dict.fromkeys(filter(None, map(growth_tree.clears, ops))))
    changes: list[StateChange] = []
    lines: list[str] = []
    refusal = ""
    for status in named:
        simulation = _d(_sections.simulation_state_of(reduce(dict(document), changes)[0] if changes else document))
        eased = eased_by(simulation, status)
        if eased.refused:
            refusal = refusal or " ".join(eased.lines)
        else:
            changes += eased.changes
            lines += eased.lines
    nothing = bool(named) and not changes and all(growth_tree.clears(op) for op in ops)
    return changes, lines, refusal if nothing else ""


def waits_for_peace(ability: Mapping[str, Any]) -> str:
    """Why it can't be used in a fight: all it does is close a wound or ease an illness, which is no work for one."""
    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    return (f"There is no time for {_s(ability.get('name'))} in a fight." if ops and all(map(growth_tree.clears, ops)) else "")


def set_hotbar(document: Mapping[str, Any], slot: str, ability_ref: str = "") -> Outcome:
    """A hotbar slot given one of the hero's active abilities (by id or name), or cleared when none is named."""
    slot = _s(slot).strip()
    if slot not in {str(number) for number in range(1, 11)}:
        return Outcome([], ["The hotbar has slots 1 to 10."], refused=True)
    if not _s(ability_ref).strip():
        return Outcome([HotbarChanged(slot=slot)], [f"Hotbar slot {slot} is empty now."])
    ability = find(document, ability_ref)
    if ability is None:
        return Outcome([], ["You do not know that ability."], refused=True)
    if _s(ability.get("kind") or "active") != "active":
        return Outcome([], [f"{_s(ability.get('name'))} is always with you: there is nothing to put on the hotbar."],
                       refused=True)
    return Outcome([HotbarChanged(slot=slot, ability_id=_s(ability.get("ability_id")))],
                   [f"{_s(ability.get('name'))} is on hotbar slot {slot}."])


def acts_in_a_fight(ability: Mapping[str, Any]) -> bool:
    effect = in_fight(ability)
    return effect.strikes or effect.heal > 0 or effect.hinder > 0 or effect.quickens > 0 or effect.restores


__all__ = ["FightEffect", "Outcome", "STORY_ONLY", "acts_in_a_fight", "cooldown", "costs", "find", "gives_nothing", "in_fight", "known",
           "needs_a_shooter", "not_ready",
           "out_of_fight", "powered", "price", "restored", "restored_words",
           "set_hotbar", "spend"]
