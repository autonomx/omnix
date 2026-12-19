"""One blow (docs/rpg/design/combat.md): its dice, what gives it an edge, its damage, a boss's phase it opens, and a
foe's weakness. Each writes only the fight's own section, given to it by the fight."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import held_abilities, rolls
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.combat.runtime_core import (
    combat_seed,
    deterministic_roll,
    participant,
)
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat.stakes import (
    WOUND_RESTS,
    WOUNDED,
    WOUNDED_PENALTY,
    WOUNDING_SHARE,
)
from app.apps.rpg.rules.survival import boost
from app.apps.rpg.rules.combat.tactics import guard_of
from app.apps.rpg.rules.combat import distance, lost_turns
from app.apps.rpg.rules.combat.fighters import hero_accuracy_terms, numbers_of


GUARD_BONUS = 2  # defending: added to the hero's defence until their next turn


def strike(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            actor_id: str, target_id: str, *, kind: str = "attack", causes: Sequence[str] = (),
            cover: int = 0, sharper: int = 0, harder: int = 0, ranged: bool = False) -> dict[str, Any]:
    """One blow, applied to the combat section (and a heavy one's wound to ``conditions``); an ability's blow is
    ``sharper`` (to hit) and ``harder`` (its damage). A ``ranged`` blow by one engaged with a foe is less true
    (combat.md, part 3)."""
    guard = guard_of(combat, target_id)  # the one guard rule, either side (combat.md, part 1)
    if guard and kind in {"attack", "parting_blow"}:
        target_id = guard  # the guard takes the blow aimed at the one guarded
    numbers = numbers_of(simulation, combat, actor_id)
    pressed = distance.ENGAGED_SHOT if ranged and distance.engaged_with(combat, actor_id) else 0
    numbers = {**numbers, "accuracy_bonus": numbers["accuracy_bonus"] + sharper + pressed,
               "damage_min": numbers["damage_min"] + harder, "damage_max": numbers["damage_max"] + harder}
    target = participant(combat, target_id)
    causes = _causes(combat, actor_id, target, kind=kind, given=causes)
    rolled_d20 = rolls.d20(combat_seed(combat, kind, actor_id, target_id), causes=causes)
    roll = rolled_d20.natural
    body = [*rolls.condition_terms(conditions.get(actor_id, ())), *rolls.fatigue_terms(simulation, actor_id)]  # Q-80
    penalty = -rolls.total(body)
    terms = [*(hero_accuracy_terms(simulation, held_abilities.blow_help(simulation, combat, ranged=ranged))
               if actor_id == "player"
               else [rolls.term("Accuracy", numbers["accuracy_bonus"] - sharper - pressed)]),
             rolls.term("Ability", sharper), rolls.term("Engaged", pressed),
             *rolls.encumbrance_terms(numbers), *body]
    total = roll + rolls.total(terms)
    defense = (int(target.get("defense") or 10) + max(0, cover) + (GUARD_BONUS if target.get("guarding") else 0)
               - (distance.CHARGE_DEFENCE if target.get("charging") else 0))
    if target_id == "player":
        defense += boost(simulation, "defense")  # a running boost (gear-and-items.md section 8)
    # The hero's weapon skill may widen the critical range (ability-trees.md): a natural roll within it always hits,
    # and the blow adds its weapon's most.
    critical = bool(numbers.get("critical")) and roll >= 20 - int(numbers.get("critical") or 0)
    hit = total >= defense or critical
    before = int(target.get("hp") or 0)
    damage = 0
    if hit:
        rolled = deterministic_roll(combat_seed(combat, "damage" if kind == "attack" else f"{kind}:damage", actor_id,
                                                target_id), numbers["damage_min"], numbers["damage_max"])
        rolled += numbers["damage_max"] if critical else 0
        # A crushing weapon's blow ignores some of the armour (gear-and-items.md, handling).
        damage = max(1, rolled - max(0, int(target.get("armor") or 0) - int(numbers.get("armor_pierce") or 0)))
        material = weapon_material(simulation) if actor_id == "player" else ""
        if material and material in _l(target.get("resists")):
            damage = max(1, damage // 2)  # what it resists blunts the blow
        if _s(target.get("side")) == "party":  # the campaign's damage taken (settings.md)
            from app.apps.rpg.rules.settings import percent_of

            damage = percent_of(simulation, "damage_taken", damage)
    after = max(0, before - damage)
    target["hp"] = after
    if after <= 0:
        target["status"] = "defeated"
    blow = {"actor_id": actor_id, "target_id": target_id, "hit": hit, "attack_roll": roll, "attack_total": total,
            "condition_penalty": penalty, "target_defense": defense, "damage_applied": damage,
            "target_hp_before": before, "target_hp_after": after, "defeated": after <= 0,
            **({"critical": True} if critical else {}),
            **({"guarded_by": guard} if guard and target_id == guard else {}),
            **({"resisted": True} if hit and actor_id == "player" and weapon_material(simulation)
               in _l(target.get("resists")) else {}), **rolls.edge_record(rolled_d20)}
    heavy = hit and after > 0 and damage > max(1, int(target.get("max_hp") or 20)) * WOUNDING_SHARE
    if target_id == "player" and (heavy or after <= 0):  # what the hero holds, they hold no more (Q-630)
        held_abilities.lose_hold(combat, "heavy_blow" if heavy else "downed")
    if heavy and _s(target.get("side")) == "party":
        rows = conditions.setdefault(target_id, [])
        if not any(row.get("kind") == WOUNDED for row in rows):
            rows.append({"kind": WOUNDED, "attack_penalty": WOUNDED_PENALTY, "healing_share": 0.5,
                         "rests_left": WOUND_RESTS, "until": "healed", "source": "heavy_blow", "actor_id": target_id})
        blow["wounded"] = True
    combat.setdefault("combat_log", []).append({"kind": kind, "round": int(combat.get("round") or 1), **blow})
    if actor_id == "player":  # the hero's blow as its dice show it (dice.md): the attack, and its damage when it lands
        shown = [die(f"Attack · {_s(target.get('name')) or 'the foe'}", roll, bonus=total - roll, against=defense,
                     against_label="Defense", result="critical" if critical else "hit" if hit else "miss", chosen=True,
                     terms=terms, rolled=rolled_d20, causes=causes)]
        if hit:
            shown.append(die("Damage", rolled - (numbers["damage_max"] if critical else 0),
                             bonus=numbers["damage_max"] if critical else 0,
                             low=numbers["damage_min"], high=numbers["damage_max"]))
        blow = {**blow, "dice": shown}
    if after > 0 and _s(target.get("side")) == "enemy":
        phase_entered(simulation, combat, target_id)
    return blow


def _causes(combat: dict[str, Any], actor_id: str, target: Mapping[str, Any], *, kind: str,
            given: Sequence[str]) -> tuple[str, ...]:
    """What gives this blow an edge (``rolls.EDGES``; edge-reactions-and-sustain.md, 2.2): what the blow is
    (``given``), a companion ordered to flank, a target reeling from its weakness, and, for the first attack the hero or a companion makes, having
    seen the foe first, which that attack spends."""
    causes = [*given, *(["flanking"] if participant(combat, actor_id).get("flanking") else [])]
    if lost_turns.reeling(target):
        causes.append("reeling")
    if kind == "attack" and _s(participant(combat, actor_id).get("side")) == "party" and combat.pop("party_saw_first", False):
        causes.append("saw_first")
    return tuple(causes)


WEAKNESS_DAMAGE = 4  # a weakness that hurts more: what it adds to the blow


def weapon_material(simulation: Mapping[str, Any]) -> str:
    """What the hero's weapon is made of (its snapshot's ``material``, gear-and-items.md section 5; else as its author
    wrote it, ``equipment.material``), for what resists it."""
    item = distance.hero_weapon(simulation)
    return _s(_d(item.get("gear")).get("material") or _d(item.get("equipment")).get("material")
              or _d(item.get("fields")).get("material")).casefold()


def phase_entered(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str) -> None:
    """A boss below a phase's share of its health enters it, once (EV-2): harder, an ally called, its weakness
    bare."""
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
        actor["damage_min"] = max(0, int(actor.get("damage_min") or 1) + bonus)
        actor["damage_max"] = max(int(actor["damage_min"]), int(actor.get("damage_max") or 3) + bonus)
        if phase.get("exposes_weakness"):
            actor["exposed"] = True
        entry: dict[str, Any] = {"kind": "phase", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                                 "phase": index, "told": _s(phase.get("told"))}
        if phase.get("calls_ally"):
            kin = sum(1 for row in _d(combat.get("participants")).values()
                      if _s(_d(row).get("definition_id")) == _s(actor.get("definition_id")))
            ally = instantiate_campaign_creature(simulation, _s(actor.get("definition_id")), instance_index=kin + 1)
            if ally is not None:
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


__all__ = ["GUARD_BONUS", "WEAKNESS_DAMAGE", "phase_entered", "strike", "weakness_of", "weapon_material"]
