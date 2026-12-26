"""One blow (docs/rpg/design/combat.md): its dice, what gives it an edge, its damage, a boss's phase it opens, and a
foe's weakness. Each writes only the fight's own section, given to it by the fight."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import held_abilities, rolls
from app.apps.rpg.rules.combat.campaign_mechanics import one_like
from app.apps.rpg.rules.fight_core import (
    combat_seed,
    deterministic_roll,
    hurt,
    participant,
)
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat.stakes import WOUNDING_SHARE, wounded
from app.apps.rpg.rules.health import injuries
from app.apps.rpg.rules import illness_kits as kits
from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.survival import boost
from app.apps.rpg.rules.combat import afflictions, distance, fight_perks, foe_powers, habits, lost_turns
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fighters import blow_price, hero_accuracy_terms, in_fight_size, numbers_of
from app.apps.rpg.rules.powers import blow as power_blow, harm as harms

GUARDED = frozenset({"attack", "parting_blow", "early_blow", "reaction", "answer"})  # the blows a guard takes for another
DICE_LABELS = {"reaction": "As it leaves", "answer": "You strike back"}


def strike(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            actor_id: str, target_id: str, *, kind: str = "attack", causes: Sequence[str] = (),
            cover: int = 0, sharper: int = 0, once: int = 0, ranged: bool = False, price: int = 0,
            attack: Mapping[str, Any] | None = None, number: int = 1,
            power: power_blow.PowerBlow | None = None, settled: fight_perks.Taken | None = None,
            halved: bool = False) -> dict[str, Any]:
    """One blow, applied to the combat section (and a heavy one's wound to ``conditions``); an ability's blow is
    ``sharper`` (to hit), and ``once`` is what comes once a turn and adds to its damage. It does its ``price``'s share
    of the weapon's numbers (the weapon's own price when not given); a creature's numbers, or those of the ``attack``
    it names, are what that attack does, as written (action-points.md, 3 and 6). A ``ranged`` blow by one engaged with
    a foe is less true (combat.md, part 3), but for a shot made early at someone stepping away. ``number``: which blow
    of its turn it is, so a second at the same foe rolls its own dice. A ``power`` (powers.md, 4) carried by the weapon
    is this blow with what it adds; any other is struck with its own numbers and no weapon's, as ``kind`` "power", at
    whoever is given: who a guard steps in for was settled as it was aimed. ``settled``: who takes it, where that was
    settled before (a shot's cover is theirs); nobody looks again. ``halved``: half its damage at the very end, after
    armour and the campaign's own setting (perks-and-styles.md, 4.2)."""
    aimed_at = target_id
    taken = settled or (fight_perks.takes(simulation, combat, actor_id, target_id) if kind in GUARDED
                        else fight_perks.Taken(target_id))
    target_id, halved = taken.who, halved or taken.halved
    numbers = numbers_of(simulation, combat, actor_id)
    if attack:
        numbers.update({key: int(attack[key]) for key in ("damage_min", "damage_max") if attack.get(key) is not None})
        numbers["accuracy_bonus"] += int(attack.get("accuracy_bonus") or 0)
        numbers.pop("critical", None)  # a weapon skill's edge is no help to what does its own damage (a bomb)
    own = power if power is not None and power.power.own else None
    if own:
        numbers.update(damage_min=own.low + own.adds, damage_max=own.high + own.adds, accuracy_bonus=rolls.total(own.terms),
                       armor_pierce=0, critical=0)
    by_a_creature = _s(participant(combat, actor_id).get("side")) == "enemy"
    price = points.FULL if by_a_creature else price or blow_price(simulation, actor_id)
    pressed = distance.ENGAGED_SHOT if ranged and kind != "early_blow" and distance.engaged_with(combat, actor_id) else 0
    numbers = {**numbers, "accuracy_bonus": numbers["accuracy_bonus"] + sharper + pressed}
    target = participant(combat, target_id)
    causes = _causes(combat, actor_id, target, kind=kind, given=causes, ranged=ranged)
    # A blow of the hero's weapon alone: not a power, though the weapon carries it, nor a bomb (perks-and-styles.md, 4.2).
    own_weapon = actor_id == "player" and power is None and not attack
    fresh = fight_perks.fresh(simulation, combat, target_id) if own_weapon else None
    if fresh:
        causes = (*causes, "fresh_foe")
    nth = (number,) if number > 1 else ()

    def seed(what: str) -> str:
        if own:  # its own rolls: ``power:hit`` and ``power:damage`` (powers.md, 12)
            return combat_seed(combat, f"power:{what}", _s(_sections.rng_seed_of(simulation)), actor_id, own.power.ability_id,
                               target_id, *nth)
        named = kind if what == "hit" else "damage" if kind == "attack" else f"{kind}:damage"
        return combat_seed(combat, named, actor_id, target_id, *nth)

    rolled_d20 = rolls.d20(seed("hit"), causes=causes)
    roll = rolled_d20.natural
    held = conditions.get(actor_id, ())
    body = [*rolls.condition_terms(held, "attack", clock(simulation)), *_two_handed(simulation, actor_id, held),
            *rolls.fatigue_terms(simulation, actor_id)]  # Q-80
    penalty = -rolls.total(body)
    terms = [*(own.terms if own
               else hero_accuracy_terms(simulation, held_abilities.blow_help(simulation, combat, ranged=ranged))
               if actor_id == "player"
               else [rolls.term("Accuracy", numbers["accuracy_bonus"] - sharper - pressed)]),
             rolls.term("Ability", sharper), rolls.term("Engaged", pressed),
             rolls.term("Dimmed", afflictions.to_hit(participant(combat, actor_id))),
             *rolls.encumbrance_terms(numbers), *body]
    total = roll + rolls.total(terms)
    defense = (int(target.get("defense") or 10) + max(0, cover) + taken.braced + int(target.get("unspent") or 0)
               - (distance.CHARGE_DEFENCE if target.get("charging") else 0) + afflictions.defence(target))
    if target_id == "player":
        defense += boost(simulation, "defense")  # a running boost (gear-and-items.md section 8)
    # The hero's weapon skill may widen the critical range (ability-trees.md): a natural roll within it always hits,
    # and the blow adds its weapon's most.
    critical = bool(numbers.get("critical")) and roll >= 20 - int(numbers.get("critical") or 0)
    hit = total >= defense or critical
    before = int(target.get("hp") or 0)
    damage = 0
    material = weapon_material(simulation) if actor_id == "player" and not own else ""
    blunted = bool(material) and material in _l(target.get("resists"))  # what it resists blunts the blow
    harms_it = power is None or power.power.strikes  # one that nothing carries only leaves what is written on it
    if hit and harms_it:
        rolled = deterministic_roll(seed("damage"), numbers["damage_min"], numbers["damage_max"])
        most = numbers["damage_max"] if critical else 0
        # A crushing weapon's blow ignores some of the armour (gear-and-items.md, handling).
        pierce = int(numbers.get("armor_pierce") or 0)
        if power is not None:
            once = 0 if harms.stance(target, power.power.harm) == "untouched" else power.power.bonus + power.weakness
            damage = power_blow.damage(power, target, rolled=rolled + most, price=price, pierce=pierce, material=blunted)
        else:
            damage = points.damage(rolled=rolled + most, points=price, armour=harms.worn_away(target) - pierce, resisted=blunted,
                                   once=points.for_a_foe(once) if _s(target.get("side")) == "enemy" else once)
        once = points.for_a_foe(once) if _s(target.get("side")) == "enemy" else once
        if _s(target.get("side")) == "party":  # the campaign's damage taken (settings.md)
            from app.apps.rpg.rules.settings import percent_of

            damage = percent_of(simulation, "damage_taken", damage)
        damage = max(1, damage // 2) if halved and damage else damage
        if _s(target.get("side")) == "party" and kits.carried(simulation, participant(combat, actor_id)):
            target["bitten"] = kits.carried(simulation, participant(combat, actor_id))  # rolled once, at the fight's end
    after = max(0, before - damage)
    target["hp"] = after
    hurt(combat, target, before - after)
    if own_weapon:
        fight_perks.tried(combat, target_id)
    if after <= 0:
        target["status"] = "defeated"
    blow = {"actor_id": actor_id, "target_id": target_id, "hit": hit, "attack_roll": roll, "attack_total": total,
            "condition_penalty": penalty, "target_defense": defense, "damage_applied": damage,
            "target_hp_before": before, "target_hp_after": after, "defeated": after <= 0,
            **({"critical": True} if critical else {}), **({"cover": cover} if cover > 0 else {}),
            **({"braced": taken.braced} if taken.braced else {}),
            **_newly_flanked(combat, actor_id, target_id, causes), **({"guarded_by": taken.guard} if taken.guard and kind in GUARDED else {}),
            **({"stepped_between": aimed_at} if taken.perk else {}), **({"halved": True} if halved and damage else {}),
            **({"resisted": True, "material": material} if hit and blunted else {}),
            **(_power_record(simulation, combat, actor_id, target_id, power, hit=hit,
                             strong=hit and harms_it and (critical or total - defense >= harms.STRONG_HIT))
               if power is not None else {}), **rolls.edge_record(rolled_d20)}
    heavy = hit and after > 0 and damage > max(1, int(target.get("max_hp") or 20)) * WOUNDING_SHARE
    kept = fight_perks.keeps_hold(simulation, combat) if target_id == "player" and heavy else None
    if target_id == "player" and (heavy and not kept or after <= 0):  # what the hero holds, they hold no more (Q-630)
        held_abilities.lose_hold(combat, "heavy_blow" if heavy else "downed")
    acted = [*([taken.perk.acted("you took it instead")] if taken.perk else []),
             *([fresh.acted("a first blow at advantage")] if fresh else []),
             *([kept.acted("you keep what you hold")] if kept else [])]
    if acted:
        blow["perks"] = acted
    if heavy and _s(target.get("side")) == "party":
        rows = conditions.setdefault(target_id, [])
        if not any(injuries.open_wound(row) for row in rows):
            rows.append(wounded(target_id, source="heavy_blow", fight=_s(combat.get("encounter_id")),
                                at=clock(simulation)))
        if damage * 2 > int(target.get("max_hp") or 20):  # a crushing blow may leave more, at the fight's end
            target["crushed"] = True
        blow["wounded"] = True
    combat.setdefault("combat_log", []).append({"kind": kind, "round": int(combat.get("round") or 1), **blow,
                                                **({"bomb": True} if actor_id == "player" and attack else {})})
    if actor_id == "player":  # the hero's blow as its dice show it (dice.md): the attack, and its damage when it lands
        shown = [die(f"{DICE_LABELS.get(kind, 'Attack')} · {_s(target.get('name')) or 'the foe'}", roll, bonus=total - roll, against=defense,
                     against_label="Defense", result="critical" if critical else "hit" if hit else "miss", chosen=True,
                     terms=terms, rolled=rolled_d20, causes=causes)]
        if hit and harms_it:
            worth = points.share(rolled + most, price) - rolled - most
            shown.append(die("Damage, halved" if halved else "Damage", rolled, bonus=most + worth + once, low=numbers["damage_min"],
                             high=numbers["damage_max"], terms=[
                                 rolls.term("Critical", most), rolls.term(f"A blow of {price} points", worth),
                                 rolls.term("Once a turn", once)]))
        blow = {**blow, "dice": shown}
    if kind in {"reaction", "answer"}:
        blow[kind] = True
    foe_powers.struck(combat, target_id, blow)  # what it was preparing may be lost to this (powers.md, 7)
    if after > 0 and _s(target.get("side")) == "enemy" and phase_entered(simulation, combat, target_id):
        for row in _l(blow.get("conditions")):  # they landed first, and the phase took them with the rest (powers.md, 5)
            row["cleared"] = True
        if blow.get("mark") == "corroded":
            blow.pop("mark")
    return blow


def _power_record(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str, target_id: str,
                  used: power_blow.PowerBlow, *, hit: bool, strong: bool) -> dict[str, Any]:
    """What a record keeps of the power in a blow, and what it leaves on whoever still stands: the condition written on
    it with any hit, and what a strong one of its kind of harm adds; the same condition once."""
    target = participant(combat, target_id)
    power, stance = used.power, harms.stance(target, used.power.harm)
    stands = int(target.get("hp") or 0) > 0
    leaves = strong and bool(power.harm) and not power.plain and stands
    mark = power_blow.left_by(target, power.harm) if leaves else ""
    kinds = [power.condition, afflictions.by_strong_hit(power.harm, target) if leaves else ""] if hit and stands else []
    landed = [] if stance == "untouched" else [
        {"kind": kind, "result": afflictions.land(combat, target_id, kind, source_id=actor_id, strength=power.strength, aside=used.aside)}
        for kind in dict.fromkeys(kinds) if kind]
    if target_id == "player" and mark == "jolted":  # the shock breaks what the hero holds (powers.md, 4)
        held_abilities.lose_hold(combat, "shock")
    if target_id == "player" and any(row["kind"] == "silenced" and row["result"] == "landed" for row in landed):
        held_abilities.silenced(simulation, combat)
    return {"power": power.ability_id, "power_name": power.name, "carried_by": power.carrier,
            **({"harm": power.harm} if power.harm else {}),
            **({"harm_untouched": True} if stance == "untouched" else {"harm_resisted": True} if stance == "resisting" else {}),
            **({"aside": True} if used.aside else {}), **({"strong": True} if strong else {}), **({"mark": mark} if mark else {}),
            **({"conditions": landed} if landed else {})}


def _two_handed(simulation: Mapping[str, Any], actor_id: str, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What a weapon that needs both hands costs the hero further on a broken arm (Q-509: companions keep no hand)."""
    if actor_id != "player" or not any(row.get("kind") == injuries.BROKEN_ARM for row in rows):
        return []
    handling = _l(project_equipment_stats(dict(simulation), actor_id=actor_id).get("handling"))
    return [rolls.term("Two-handed, one arm broken", -injuries.TWO_HANDED)] if "two_handed" in handling else []


def _causes(combat: dict[str, Any], actor_id: str, target: Mapping[str, Any], *, kind: str,
            given: Sequence[str], ranged: bool = False) -> tuple[str, ...]:
    """What gives this blow an edge (``rolls.EDGES``; edge-reactions-and-sustain.md, 2.2): what the blow is
    (``given``), a companion ordered to flank in a text fight and on the map one who stands opposite another of their
    side (fight-tactics.md, 7: their turn's first blow by hand), a target reeling from its weakness, and, for the first
    attack the hero or a companion makes, having seen the foe first, which that attack spends."""
    causes: list[str] = list(given)
    if not distance.on_the_grid(combat):
        causes += ["flanking"] if participant(combat, actor_id).get("flanking") else []
    elif kind in {"attack", "power"} and not ranged and not participant(combat, actor_id).get("struck_by_hand"):
        participant(combat, actor_id)["struck_by_hand"] = True
        causes += ["flanking"] if distance.opposite(combat, actor_id, _s(target.get("actor_id"))) else []
    if lost_turns.reeling(target):
        causes.append("reeling")
    if target.get("stooping"):
        causes.append("stooping")
    if kind in {"attack", "power"} and _s(participant(combat, actor_id).get("side")) == "party" and combat.pop("party_saw_first", False):
        causes.append("saw_first")
    return tuple(causes)


def _newly_flanked(combat: dict[str, Any], actor_id: str, target_id: str, causes: Sequence[str]) -> dict[str, Any]:
    """With whom somebody has the one they strike between them, on the record as it begins (fight-tactics.md, 15)."""
    row = participant(combat, actor_id)
    if not distance.on_the_grid(combat) or "flanking" not in causes:
        return {}
    pair = [target_id, distance.across(combat, actor_id, target_id)]
    if _l(row.get("flanks")) == pair or _l(participant(combat, pair[1]).get("flanks")) == [target_id, actor_id]:
        return {}
    row["flanks"] = pair
    return {"flanked_with": pair[1]}


WEAKNESS_DAMAGE = 4  # a weakness that hurts more: what it adds to the blow


def weapon_material(simulation: Mapping[str, Any]) -> str:
    """What the hero's weapon is made of (its snapshot's ``material``, gear-and-items.md section 5; else as its author
    wrote it, ``equipment.material``), for what resists it."""
    item = distance.hero_weapon(simulation)
    return _s(_d(item.get("gear")).get("material") or _d(item.get("equipment")).get("material")
              or _d(item.get("fields")).get("material")).casefold()


def phase_entered(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str) -> bool:
    """A boss below a phase's share of its health enters it, once (EV-2): harder, an ally called, its weakness
    bare, and nothing left on it of what powers had put there (powers.md, 5). Whether it entered one."""
    actor = participant(combat, actor_id)
    hp, most = int(actor.get("hp") or 0), max(1, int(actor.get("max_hp") or 1))
    entered = int(actor.get("phase") or 0)
    for index, phase in enumerate(_l(actor.get("phases")), start=1):
        phase = _d(phase)
        if index <= entered or hp > most * float(phase.get("at") or 0):
            continue
        actor["phase"] = index
        actor["defense"] = int(actor.get("defense") or 10) + int(phase.get("defense_bonus") or 0)
        bonus = int(phase.get("damage_bonus") or 0)
        if points.attacks_of(actor):  # one that can strike more often has it on the first blow that lands
            actor["once_a_turn"] = int(actor.get("once_a_turn") or 0) + bonus
        else:
            actor["damage_min"] = max(0, int(actor.get("damage_min") or 1) + bonus)
            actor["damage_max"] = max(int(actor["damage_min"]), int(actor.get("damage_max") or 3) + bonus)
        if phase.get("exposes_weakness"):
            actor["exposed"] = True
        habits.takes_up(actor, moves=_s(phase.get("moves")), tactics=_s(phase.get("tactics")), pace=_s(phase.get("pace")))
        entry: dict[str, Any] = {"kind": "phase", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                                 "phase": index, "told": _s(phase.get("told"))}
        if phase.get("calls_ally"):
            kin = sum(1 for row in _d(combat.get("participants")).values()
                      if _s(_d(row).get("definition_id")) == _s(actor.get("definition_id")))
            ally = one_like(simulation, actor, kin + 1)
            if ally is not None:
                ally = habits.recalled(simulation, habits.fitted(foe_powers.joined(simulation, in_fight_size(ally)), later=True))
                ally_id = _s(ally["actor_id"])
                hp_share = max(1, int(ally.get("max_hp") or 1) // 3)  # a lesser echo of it
                combat["participants"][ally_id] = {**ally, "hp": hp_share, "max_hp": hp_share, "phases": [],
                                                   "called": True, "no_escape": False, "status_effects": []}
                order = _l(combat.get("initiative_order"))
                order.insert(int(combat.get("turn_index") or 0) + 1, {"actor_id": ally_id, "initiative": 0, "roll": 0,
                                                                       "bonus": 0})
                combat["initiative_order"] = order
                entry["ally_id"] = ally_id
        combat.setdefault("combat_log", []).append(entry)
    if int(actor.get("phase") or 0) == entered:
        return False
    afflictions.phase_opened(combat, actor_id)
    return True


def weakness_of(combat: dict[str, Any], target_id: str, used: str) -> dict[str, Any] | None:
    """The weakness of the foe ``used`` names (its tag or one of its names), when it has it and it lies bare (a boss
    whose phases expose it, only once they have)."""
    foe = participant(combat, target_id)
    if not used or not foe or _s(foe.get("side")) != "enemy":
        return None
    if any(_d(phase).get("exposes_weakness") for phase in _l(foe.get("phases"))) and not foe.get("exposed"):
        return None
    wanted = used.casefold().strip()
    return next((_d(row) for row in _l(foe.get("vulnerabilities"))
                 if wanted in {_s(_d(row).get("trigger_tag")).casefold(),
                               *(_s(alias).casefold() for alias in _l(_d(row).get("aliases")))}), None)


__all__ = ["GUARDED", "WEAKNESS_DAMAGE", "phase_entered", "strike", "weakness_of", "weapon_material"]
