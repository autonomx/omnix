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
from app.apps.rpg.foundation.state.changes import (
    AbilityUsed,
    CompanionHpChanged,
    DeviceUsed,
    HotbarChanged,
    HpChanged,
    ItemRemoved,
    ResourcesChanged,
    StateChange,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.combat import distance, quickened
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.outcome import SeenOutcome
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.powers import contract, finding, leavings, opening, paying, things
from app.apps.rpg.rules.powers.trail import Use
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.survival import boost_gained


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
    powered: bool = False  # it needs nothing of the weapon's: no shot leaves it (``powered``)
    power: contract.Power | None = None  # the power it is, with its own sums, kind of harm and shape (powers.md)
    clears: tuple[str, ...] = ()  # the conditions it ends on whoever it mends (powers.md, 6)
    aimed: bool = False  # a power for someone unwilling: once a turn, and rolled to hit
    mends_to: int = 0  # how many squares off, on the map, it mends one of the party (``mends_as_far_as``)
    leaves: leavings.Leaves | None = None  # what it puts on the ground (fight-tactics.md, 12)
    pushes: int = 0  # the squares it sends back whoever it hits

    @property
    def only_leaves(self) -> bool:
        """Whether it asks for a square and for nobody: what it leaves is all it does."""
        return self.leaves is not None and not (self.strikes or self.aimed or self.heal or self.hinder or self.quickens
                                                or self.restores or self.clears)


def known(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's unlocked abilities, as their tree defines them."""
    state = _d(document.get("state"))
    unlocked = {_s(ability_id) for ability_id in _l(_d(state.get("ability_state")).get("unlocked"))}
    return [_d(row) for row in _l(_d(state.get("ability_tree")).get("abilities"))
            if _s(_d(row).get("ability_id")) in unlocked and _s(_d(row).get("name"))]


NAMED_WORDS = r"[^\W_]+"


def by_itself(ability: Mapping[str, Any]) -> bool:
    """Whether the ability is never used: a perk, any other passive one, or a trait. One with no kind is active."""
    return (_s(ability.get("kind")) or "active") != "active"


def named_by_itself(document: Mapping[str, Any], line: str) -> str:
    """The id of the hero's own ability that works by itself and stands by name in ``line``, the longest name first;
    "" for none, or where the line names one they can use. Asked only of a line read as using an ability: the reader
    isn't shown these (perks-and-styles.md, 8)."""
    def spaced(text: str) -> str:
        return f" {' '.join(re.findall(NAMED_WORDS, text.casefold()))} "

    said = spaced(line)

    def stands(row: Mapping[str, Any]) -> bool:
        return spaced(_s(row.get("name"))) in said

    named = [row for row in known(document) if stands(row)]
    if any(not by_itself(row) for row in named):
        return ""
    return _s(max(named, key=lambda row: len(_s(row.get("name"))), default={}).get("ability_id"))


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


AS_POINTS_ALLOW = 99  # how often a turn holds a plain power: its points are the only limit (powers.md, 4)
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


def pools(document: Mapping[str, Any]) -> dict[str, Any]:
    return {**_d(_d(_d(document.get("state")).get("player")).get("resources")),
            **_d(_d(_sections.player_state_of(_d(_sections.simulation_state_of(document)))).get("resources"))}


def not_ready(document: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """Why the ability cannot be used now, in the game's words, or "" when it can. One that isn't active is never
    used: it works by itself, and using it would be practice for nothing (perks-and-styles.md, 4.3)."""
    name = _s(ability.get("name"))
    if by_itself(ability):
        return (f"{name} is part of who you are: there is nothing to use." if ability.get("kind") == "narrative_trait"
                else f"{name} works by itself when its moment comes.")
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
    simulation = _d(_sections.simulation_state_of(document))
    asked = _no_shot(simulation, ability) or paying.used_up(document, ability) or things.missing(simulation, ability)
    if asked:
        return asked
    resources = pools(document)
    tree = _d(_d(document.get("state")).get("ability_tree"))
    for resource, amount in costs(ability, document).items():
        have = int(_d(resources.get(resource)).get("current") or 0)
        if have < amount:
            health = paying.beyond(document, ability, amount - have) if resource == "mana" else None
            if health is not None and paying.survives(document, health):
                continue
            label = growth_tree.pool_label(tree, resource) if growth_tree.is_growth_tree(tree) else resource
            return f"{name} needs {amount} {label}; you have {have}" + (
                "." if health is None else ", and it would take more health than you have to make that up.")
    return ""


def _no_shot(simulation: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """Why an ability that strikes has nothing to strike with (ammunition.md, 4): one that shoots on its own account
    needs a weapon that shoots in hand, and any shot needs what that weapon takes. Nothing is needed for one paid from
    the power pool, nor where the campaign doesn't count."""
    from app.apps.rpg.rules.combat import shots
    from app.apps.rpg.rules import settings

    effect = in_fight(ability)
    if not effect.strikes or effect.powered or effect.reach == "melee" or not settings.ammunition_counted(simulation):
        return ""
    held = shots.in_hand(simulation, _d(_sections.combat_state_of(simulation)))
    if not held.shoots:
        return f"{_s(ability.get('name'))} needs a weapon that shoots in your hand." if effect.reach == "ranged" else ""
    return shots.refusal(held) if held.empty else ""


def _quickened(document: Mapping[str, Any], amount: int) -> list[StateChange]:
    """What an ability that quickens by ``amount`` begins: nothing when something as strong is running."""
    simulation = _d(_sections.simulation_state_of(document))
    return boost_gained(simulation, quickened.TARGET, amount, now=clock(simulation)) if amount else []


def health_owed(document: Mapping[str, Any], ability: Mapping[str, Any]) -> int:
    """The health a use of it would take now, where its source goes beyond the pool (powers.md, 9); 0 for none."""
    short = costs(ability, document).get("mana", 0) - int(_d(pools(document).get("mana")).get("current") or 0)
    return (paying.beyond(document, ability, short) or 0) if short > 0 else 0


def spend(document: Mapping[str, Any], ability: Mapping[str, Any], *, turn_key: str = "",
          supplies: int | None = None, teaches: bool = True) -> list[StateChange]:
    """Using it: its cost paid, with the things it takes and one of its uses (powers.md, 3), its cooldown begun (a
    sustained one's only as it ends), what it readies or holds begun, and practice in the skill it hangs off
    (ability-trees.md), none for one that costs nothing: the story's alone. ``supplies``: how many of the thing it
    takes, where a failed working keeps some (powers.md, 10). ``teaches``: a working repeated doesn't
    (perks-and-styles.md, 3.3)."""
    paid, health = costs(ability, document), health_owed(document, ability)
    simulation = _d(_sections.simulation_state_of(document))
    changes: list[StateChange] = [*(paying.paid_in_health(document, health) if health else ()), *things.payment(simulation, ability, supplies=supplies)]
    if health:  # all there is of the pool, and the rest is paid in health
        paid = {**paid, "mana": int(_d(pools(document).get("mana")).get("current") or 0)}
    if any(paid.values()):
        changes.append(ResourcesChanged(stamina=-paid.get("stamina", 0), mana=-paid.get("mana", 0),
                                        reason=_s(ability.get("ability_id"))))
    plain = ability.get("plain") is True  # used like a weapon's blow: ready again at once, and practice when it lands
    changes.append(AbilityUsed(ability_id=_s(ability.get("ability_id")), name=_s(ability.get("name")),
                               ready_at_turn=0 if plain or held_abilities.uses(ability).sustained
                               else _turn(document) + cooldown(ability, document) + 1,
                               **paying.one_use(document, ability, turn_key)))
    changes += held_abilities.started(simulation, ability,
                                      cooldown=cooldown(ability, document))
    changes += _quickened(document, in_fight(ability).quickens)
    skill_id = _skill_of(document, ability)[0]
    if teaches and skill_id and not plain and not held_abilities.story_only(ability):
        changes += progression.practice(simulation, skill_id, PRACTICE_PER_USE)[0]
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
                strikes, damage = True, damage + math.ceil(-amount / contract.DAMAGE_PER_BONUS)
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
    squares = authored if isinstance(authored, int) and not isinstance(authored, bool) and authored > 2 else 0
    power, pushes = contract.power_of(ability), leavings.pushes_of(ability)
    if power is None and pushes:  # a whole blow with what is in hand, by hand if its row says nothing (fight-tactics.md, 13)
        strikes, reach = contract.strikes(ability), reach or "melee"
    if power is not None:  # what carries it says whether it strikes, and its own range how far it goes (powers.md, 4)
        strikes, damage = power.strikes, power.bonus
        if power.own:
            reach, squares = "melee" if power.by_hand or power.shape == "around" else "ranged", power.squares
        else:
            reach, squares = "" if isinstance(authored, int) else reach, 0
    return FightEffect(strikes=strikes, damage_bonus=damage, accuracy_bonus=accuracy, heal=heal, hinder=hinder,
                       hinder_turns=turns, reveals=reveals, reach=reach,
                       squares=squares, power=power, aimed=contract.aimed_at_a_foe(ability),
                       a_turn=AS_POINTS_ALLOW if power and power.plain else max(1, int(ability.get("a_turn") or 1)),
                       quickens=quickens, clears=contract.clears(ability),
                       restores=restores, powered=powered(ability), mends_to=mends_as_far_as(ability),
                       leaves=power.leaves if power else None, pushes=pushes)


def mends_as_far_as(ability: Mapping[str, Any]) -> int:
    """How many squares an ability that mends goes on the map (fight-tactics.md, 8): the range it names; for a power
    that names none a power's own, and for anything else as far as a hand."""
    named, power = ability.get("range"), contract.power_of(ability)
    if isinstance(named, int) and not isinstance(named, bool) and named > 0:
        return named
    if power is not None:
        return power.squares or contract.REACH
    return contract.REACH if _s(named) == "ranged" else contract.BY_HAND


def powered(ability: Mapping[str, Any]) -> bool:
    """Whether nothing leaves a weapon for it: a power that no weapon carries (powers.md, 4), and of the abilities that
    are no powers, one paid from the power pool (ammunition.md, 4)."""
    if contract.is_power(ability):
        return _s(ability.get("carried_by")) != contract.WEAPON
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
    held = pools(document)
    for resource, amount in given.items():
        pool = _d(held.get(resource))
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
    lacks none; it only finds or opens, and a fight is on; it only ends what a fight lays on someone, and none is; it
    only leaves something on a fight's ground, and there is no fight or none with squares (fight-tactics.md, 12). ""
    when it does something."""
    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    combat = _d(_sections.combat_state_of(_d(_sections.simulation_state_of(document))))
    fighting = combat.get("active") is True
    leaves = leavings.leaves_of(ability) if contract.only_leaves(ability) else None
    if leaves is not None and leaves.summons:  # it needs a fight, and no squares; whether there is room is the turn's to ask
        from app.apps.rpg.rules.combat import summoning

        return (summoning.why_not(_d(_sections.simulation_state_of(document)), combat, "player", leaves, _s(ability.get("name")))
                if fighting else f"There is no fight to use {_s(ability.get('name'))} in.")
    if leaves is not None and not (fighting and distance.on_the_grid(combat)):
        name = _s(ability.get("name"))
        return f"There is no ground marked out in this fight for {name} to lie on." if fighting else f"There is no fight to use {name} in."
    if fighting and (waits := waits_for_peace(ability)):
        return waits
    if fighting and (contract.only_finds_or_opens(ability) or contract.working_of(ability)[0]):
        return f"There is no time for {_s(ability.get('name'))} in a fight."
    if (not fighting and ops and all(_s(op.get("op")) == "clear_status" for op in ops) and contract.clears(ability)
            and not any(map(growth_tree.clears, ops))):  # a wound or an illness is there to end with no fight on
        return f"There is nothing here for {_s(ability.get('name'))} to end."
    only = bool(ops) and all(_s(op.get("op")) == "resource_delta" and _s(op.get("resource")) in {"stamina", "mana"} for op in ops)
    return (f"You lack nothing {_s(ability.get('name'))} would give back." if only and restored(document, ability) is None
            else "")


@dataclass(frozen=True)
class Outcome(SeenOutcome):
    """A use, or a hotbar change: the changes, the game's lines, and whether it was refused (nothing changes);
    ``arrest`` and ``attacker``: what whoever saw it open a lock does about it (``rules/crime/locks.py``); ``used``: the
    power as the place's owner and its law take it (``rules/powers/noticed.py``)."""

    used: tuple[Use, ...] = ()


def as_used(simulation: Mapping[str, Any], user_id: str, power: contract.Power | None, *, found: bool = False, opened: str = "",
            turn_key: str = "") -> tuple[Use, ...]:
    """A power used outside a fight, as the place it did its work in takes it: the place it ``opened``, else where they
    stand."""
    if power is None:
        return ()
    from app.apps.rpg.rules.crime.steal import act_id_for
    from app.apps.rpg.rules.routines import hero_location

    return (Use(user_id, power, opened or hero_location(simulation), on_owner=found or bool(opened),
                act_id=act_id_for(turn_key, 0) if opened else ""),)


def _refused(line: str) -> Outcome:
    return Outcome([], [line], refused=True)


def _companion(simulation: Mapping[str, Any], target: str) -> dict[str, Any]:
    from app.apps.rpg.rules.combat.fighters import companions

    return next((_d(row) for row in companions(simulation) if target and _s(_d(row).get("npc_id")) == target), {})


def out_of_fight(document: Mapping[str, Any], ability: Mapping[str, Any], *, target: str = "",
                 turn_key: str = "") -> Outcome:
    """The ability used with no fight on: paid for and its cooldown begun; its heal heals the hero, or the companion it
    is for (``target``), up to their maximum health, and what it restores of the hero's own stamina or mana comes back
    (the pools keep their maximum). A power finds and opens by the rules that own those things (powers.md, 6). Refused,
    in the game's words, when it is not ready, not paid for, would give nothing back, or can't do what it is asked to;
    finding nothing is an answer, and costs its cooldown alone."""
    refusal = not_ready(document, ability) or gives_nothing(document, ability)
    if refusal:
        return _refused(refusal)
    name = _s(ability.get("name"))
    simulation = _d(_sections.simulation_state_of(document))
    effect, power = in_fight(ability), contract.power_of(ability)
    finds, opens = (power.finds, opening.opens(power)) if power else ((), False)
    mended = _companion(simulation, target) if effect.heal else {}
    if effect.heal and target not in {"", "player"} and not mended and not finds and not opens:
        return _refused(f"{name} mends only you and those who travel with you.")
    alone = power is not None and contract.only_finds_or_opens(ability)
    way, beyond = opening.choose(simulation, target, power) if opens and power else (opening.Opening(), "")
    if beyond and (alone and not finds or target):
        return _refused(beyond)
    found = finding.find(document, finds, target=target, turn_key=turn_key) if finds else finding.Found()
    if found.refused and alone and not way:
        return _refused(found.refused)
    if finds and found.nothing and alone and not way:  # an answer all the same: its pool comes back, not what it used up
        return Outcome([change for change in spend(document, {**ability, "resource_cost": {}}, turn_key=turn_key)
                        if isinstance(change, (AbilityUsed, ItemRemoved, DeviceUsed))],
                       [f"You use {name}.", *found.lines, *(["With nothing to find, it cost you nothing."] if costs(ability, document) else [])],
                       used=as_used(simulation, "player", power))
    eased, said, unneeded = _cleared(document, ability, _companion(simulation, target))
    if unneeded:
        return _refused(unneeded)
    spent = spend(document, ability, turn_key=turn_key)
    changes = [*spent, *found.changes, *eased]
    if mended:
        maximum, current = int(mended.get("max_hp") or 16), int(mended.get("hp") or 0)
    else:
        player = _d(_sections.player_state_of(simulation))
        pool = _d(_d(player.get("resources")).get("hp"))  # as the fight rule reads it
        maximum = int(pool.get("max") or player.get("max_hp") or 20)
        current = int(raw_current if (raw_current := pool.get("current")) is not None else player.get("hp") or maximum)
    healed = min(effect.heal, max(0, maximum - current))
    lines = [f"You use {name}."]
    if held_abilities.uses(ability).story:
        lines.append(STORY_ONLY)
    if healed:
        changes.append(CompanionHpChanged(npc_id=_s(mended.get("npc_id")), hp=current + healed) if mended
                       else HpChanged(delta=healed))
        lines[0] = f"You use {name}, and {healed} health comes back to {_s(mended.get('name')) or 'you'}."
    lines += [*said, *paying.told(spent), *([found.refused] if found.refused else found.lines)]
    opened = opening.use(simulation, way, power, turn_key=turn_key) if way and power else opening.Opened()
    changes += opened.changes
    lines += opened.lines
    gives = restored(reduce(dict(document), changes)[0], ability)
    if gives is not None:
        changes.append(gives)
        lines.append(restored_words(gives, _d(_d(document.get("state")).get("ability_tree"))))
    return Outcome(changes, [*lines, *held_abilities.told(changes)], arrest=opened.arrest, attacker=opened.attacker,
                   used=as_used(simulation, "player", power, found=bool(finds) and not found.refused and not found.nothing,
                                opened=way.place if way else "", turn_key=turn_key))


def _cleared(document: Mapping[str, Any], ability: Mapping[str, Any],
             companion: Mapping[str, Any]) -> tuple[list[StateChange], list[str], str]:
    """What the wounds and illnesses it takes off come to for the hero (disease-and-medicine.md, 8): the changes and
    lines, or why it is refused when ending things is all it does and there is nothing for it to act on. One used on a
    ``companion`` eases nobody: only the hero's own are eased by an ability."""
    from app.apps.rpg.rules.health.treat import eased_by

    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    named = list(dict.fromkeys(filter(None, map(growth_tree.clears, ops))))
    changes: list[StateChange] = []
    lines: list[str] = []
    refusal = f"{_s(ability.get('name'))} eases no one but you." if companion else ""
    for status in named if not companion else ():
        simulation = _d(_sections.simulation_state_of(reduce(dict(document), changes)[0] if changes else document))
        eased = eased_by(simulation, status)
        if eased.refused:
            refusal = refusal or " ".join(eased.lines)
        else:
            changes += eased.changes
            lines += eased.lines
    nothing = bool(named) and not changes and all(_s(op.get("op")) == "clear_status" for op in ops)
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
    return (effect.strikes or effect.aimed or effect.heal > 0 or effect.hinder > 0 or effect.quickens > 0 or effect.restores
            or bool(effect.clears) or effect.leaves is not None)


__all__ = ["FightEffect", "Outcome", "STORY_ONLY", "acts_in_a_fight", "cooldown", "costs", "find", "gives_nothing", "health_owed", "in_fight", "known",
           "mends_as_far_as", "needs_a_shooter", "not_ready",
           "out_of_fight", "pools", "powered", "price", "restored", "restored_words",
           "set_hotbar", "spend"]
