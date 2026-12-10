"""A fight, as the turn pipeline plays it (RQ-2.6; docs/rpg/design/combat.md): one pure rule, from the campaign
to the changes.

Evolution roadmap EV-2: a creature's weakness, used (the reading names it), stuns it, hurts it more or breaks its nerve;
what it resists blunts a weapon of that material; a boss fights in phases, each entered below a share of its health;
a fight marked ``no_escape`` cannot be broken away from; a boss the hero leaves keeps part of its wounds (it regains its
``recovers`` share); one of the party may guard another and take the blows aimed at them; and a companion ordered to
guard or flank fights so.

``fight`` reads the campaign (never writes it) and returns what one turn of a fight does: the combat section as the
turn leaves it, the party's health and wounds, and at the end what the fight earned (the creatures' experience and
drops, from the world's bestiary) or cost (the setback of a lost fight, stakes.md). The blows are seeded, so the same
campaign and command fight the same way.
"""
from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CombatAdvanced,
    CompanionHpChanged,
    ConditionsChanged,
    EcologyAdvanced,
    HpChanged,
    ItemAdded,
    GuardSet,
    PurseChanged,
    PhaseEntered,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import rolls, routines
from app.apps.rpg.rules import loot
from app.apps.rpg.rules.ranks import AFFIXES, GROUP_FACTOR, encounter_experience, flee_share, rank_of
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition, instantiate_campaign_creature
from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange
from app.apps.rpg.rules.combat.runtime_core import (
    build_initiative_order,
    combat_seed,
    current_actor_id,
    default_target_for_actor,
    deterministic_roll,
    living_actor_ids,
    living_enemy_ids,
    living_party_ids,
    participant,
)
from app.apps.rpg.rules.combat.runtime_turns import next_turn
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat.stakes import (
    BATTERED,
    DEFEAT_HP_SHARE,
    WOUND_RESTS,
    WOUNDED,
    WOUNDED_PENALTY,
    WOUNDING_SHARE,
    battered,
    setback,
)
from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats
from app.apps.rpg.rules.survival import attribute_modifier
from app.apps.rpg.foundation.state import access as _sections

SOURCE = "rpg_turn_pipeline_fight_v1"
MINUTES_PER_TURN = 1
GUARD_BONUS = 2  # defending: added to the hero's defence until their next turn
# A creature acting as its kind does (encounters.md): one that flees when hurt tries once, below this share of its
# health; one that calls allies does so once, below this share, and is answered on a seeded even chance.
FLEE_SHARE, CALL_SHARE, CALL_CHANCE = 0.30, 0.50, 50
SCAVENGER_FLEE_SHARE = 0.5  # a scavenger tries to flee below half its health (enemies.md, 3)
HUNTING_ODDS = 3  # a hunting creature acts first in the first round on a seeded 1 in 3
# Attacking someone: how far they, and everyone who sees it, trust the hero less (combat.md).
ATTACKED_REGARD, WITNESS_REGARD = -40, -15
ALLY = "ally"  # the side of those who fight beside the hero for a turn of the road (encounters.md): never the party
FOUGHT_BESIDE_REGARD = 2  # a fight won together: each companion still standing trusts the hero more
# pass: the hero's turn went on something else (a potion); ability: one of the hero's, its effect given;
# confront: a foe comes at the hero (the road's danger), and the fight stands at the hero's turn;
# sneak, parley: before blows are traded, slipping past or talking it down (encounters.md)
# pay: a hostile band's toll paid before blows are traded (encounters.md, Q-90).
Action = Literal["attack", "flee", "defend", "ability", "pass", "confront", "sneak", "parley", "pay"]
PARLEY_DIFFICULTY = "hard"  # talking a foe down (persuading or intimidating it) is hard (encounters.md)

# A person's fighting numbers by what they do (the world rates its creatures, not its people): combat.md.
_PERSON_NUMBERS = {
    "fighter": {"level": 3, "hp": 22, "defense": 13, "armor": 1, "damage_min": 2, "damage_max": 6,
                "accuracy_bonus": 3, "initiative_bonus": 1},
    "hardy": {"level": 2, "hp": 16, "defense": 11, "armor": 0, "damage_min": 1, "damage_max": 4,
              "accuracy_bonus": 1, "initiative_bonus": 1},
    "townsfolk": {"level": 1, "hp": 10, "defense": 10, "armor": 0, "damage_min": 1, "damage_max": 3,
                  "accuracy_bonus": 0, "initiative_bonus": 0},
}
_FIGHTER_WORDS = {"guard", "soldier", "captain", "knight", "warrior", "mercenary", "sellsword", "watch", "sergeant",
                  "champion", "veteran", "hunter", "ranger", "scout", "bandit", "thug", "enforcer", "duelist",
                  "general", "commander", "warlord", "protector", "gatewarden", "warden", "paladin", "templar"}
_HARDY_WORDS = {"smith", "blacksmith", "porter", "miner", "sailor", "dockhand", "farmer", "woodcutter", "innkeeper",
                "bouncer", "tracker", "guide", "keeper", "sentry"}
# The skill a weapon is fought with: the hero's tree's weapon skill whose words its name has (ability-trees.md).
_WEAPON_SLOTS = frozenset({"weapon", "main hand", "mainhand", "right hand", "primary", "two hands"})
BLOW_PRACTICE = 5  # a blow landed is practice in the weapon's skill; a turn on guard, in defense (ability-trees.md)


@dataclass(frozen=True)
class FightTurn:
    changes: list[StateChange]
    lines: list[str]  # what the narrator is told: the blows in order, and how the fight stands
    refused: bool = False
    minutes: int = MINUTES_PER_TURN
    ended: str = ""  # victory, defeat, fled, or "" while the fight goes on
    report: dict[str, Any] = field(default_factory=dict)  # the turn's blows, as the play screen and logs read them


# -- the party as the fight sees it -------------------------------------------------------------------------------------
def _player(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.player_state_of(simulation))


def _hero_hp(simulation: Mapping[str, Any]) -> tuple[int, int]:
    player = _player(simulation)
    pool = _d(_d(player.get("resources")).get("hp"))
    maximum = int(pool.get("max") or player.get("max_hp") or 20)
    return int(raw_current if (raw_current := pool.get("current")) is not None else player.get("hp") or maximum), maximum


def _companions(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_sections.party_state_of(_player(simulation))).get("companions")) if _s(_d(row).get("npc_id"))]


def _conditions(simulation: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Each party member's lingering conditions, as stored (copies the fight may add to)."""
    party = {"player": [_d(row) for row in _l(_player(simulation).get("conditions")) if _d(row)]}
    for companion in _companions(simulation):
        party[_s(companion.get("npc_id"))] = [_d(row) for row in _l(companion.get("conditions")) if _d(row)]
    return deepcopy(party)


def _numbers(simulation: Mapping[str, Any], combat: Mapping[str, Any], actor_id: str) -> dict[str, int]:
    row = participant(dict(combat), actor_id)
    if _s(row.get("side")) in {"enemy", ALLY}:  # a foe, or one fighting beside the hero (a caravan's guard): its row's
        hindered = int(_d(row.get("hindered")).get("accuracy") or 0)  # an ability's hindrance, while it lasts
        return {"damage_min": max(1, int(row.get("damage_min") or 1)), "damage_max": max(1, int(row.get("damage_max") or 3)),
                "accuracy_bonus": int(row.get("accuracy_bonus") or 0) - hindered, "encumbrance_penalty": 0}
    stats = _d(project_equipment_stats(dict(simulation), actor_id=actor_id).get("stats"))
    numbers = {"damage_min": max(1, int(stats.get("damage_min") or 1)), "damage_max": max(1, int(stats.get("damage_max") or 2)),
               "accuracy_bonus": int(stats.get("accuracy_bonus") or 0),
               "encumbrance_penalty": int(stats.get("encumbrance_penalty") or 0)}
    if actor_id == "player":  # the hero's level, attributes and weapon's skill count, not their gear alone (progression.md)
        strength = _modifier(simulation, "strength")
        trained = _skill_effects(simulation, _weapon_skill(simulation))
        harder = max(0, strength) + trained.get("damage", 0)
        numbers.update(accuracy_bonus=rolls.total(_hero_accuracy_terms(simulation, stats)),
                       damage_min=numbers["damage_min"] + harder, damage_max=numbers["damage_max"] + harder,
                       critical=trained.get("critical", 0))
    elif _s(row.get("side")) == "party":  # a companion fights as their calling does (combat.md), and with their gear
        calling = _calling_numbers(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(actor_id)))
        numbers.update(accuracy_bonus=numbers["accuracy_bonus"] + calling["accuracy_bonus"],
                       damage_min=max(numbers["damage_min"], calling["damage_min"]),
                       damage_max=max(numbers["damage_max"], calling["damage_max"]))
    return numbers


def _hero_accuracy_terms(simulation: Mapping[str, Any], stats: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's accuracy, term by term (``rules/rolls.py``): their gear, their level, the better of strength and
    dexterity (never below 0), and their weapon skill's ranks."""
    strength, dexterity = _modifier(simulation, "strength"), _modifier(simulation, "dexterity")
    skill = _weapon_skill(simulation)
    return [rolls.term("Weapon", int(stats.get("accuracy_bonus") or 0)),
            rolls.term("Level", (_level(simulation) - 1) // 3),
            rolls.term("Strength" if strength >= dexterity else "Dexterity", max(0, strength, dexterity)),
            rolls.term(skill.replace("_", " ").capitalize() if skill else "Skill",
                       _skill_effects(simulation, skill).get("hit", 0))]


def _skills(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_player(simulation).get("skills"))


def _skill_effects(simulation: Mapping[str, Any], skill: str) -> dict[str, int]:
    """What the hero's ranks in a skill give (ability-trees.md); nothing for no skill."""
    return growth_tree.hero_effects(_d(_skills(simulation).get(skill))) if skill else {}


def _weapon_skill(simulation: Mapping[str, Any]) -> str:
    """The skill the hero's weapon is fought with: their tree's weapon skill whose words its name has, else their best
    weapon skill (bare hands too, as ability-trees.md says), else none (a hero with no weapon skill)."""
    worn = [_d(item) for item in _l(project_equipment_stats(dict(simulation), actor_id="player").get("equipped_items"))
            if _s(_d(item).get("slot")).casefold().replace("_", " ") in _WEAPON_SLOTS]  # not a ring or gloves of focus
    words = {word for item in worn for word in re.findall(r"[a-z]+", _s(item.get("name")).casefold())}
    return growth_tree.weapon_skill(_skills(simulation), words)


def _calling_numbers(person: Mapping[str, Any]) -> dict[str, int]:
    """Someone's fighting numbers by what they do (a guard fights as a fighter, a guide as the hardy)."""
    words = set(_s(f"{person.get('role')} {person.get('name')}").casefold().replace("-", " ").split())
    return _PERSON_NUMBERS["fighter" if words & _FIGHTER_WORDS else "hardy" if words & _HARDY_WORDS else "townsfolk"]


def _level(simulation: Mapping[str, Any]) -> int:
    return max(1, int(_player(simulation).get("level") or 1))


def _modifier(simulation: Mapping[str, Any], attribute: str) -> int:
    """The hero's modifier as play reads it: worn points and effects included (needs.md)."""
    return attribute_modifier(simulation, attribute)


def _person(simulation: Mapping[str, Any], target_ref: str) -> tuple[str, dict[str, Any]]:
    """The person present the hero means to fight, by id or name: (id, their world record), or ("", {})."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    here = routines.present_now(simulation)[1]
    wanted = target_ref.casefold().removeprefix("the ").strip()
    for npc_id in here:
        name = _s(_d(people.get(npc_id)).get("name"))
        if npc_id in people and wanted and (wanted == npc_id.casefold() or (name and _names(wanted, name))):
            return npc_id, _d(people[npc_id])
    return "", {}


def _known_person(simulation: Mapping[str, Any], target_ref: str) -> str:
    """The name of the world's person ``target_ref`` means, by id or by name, wherever they are; "" when none."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    wanted = target_ref.casefold().removeprefix("the ").strip()
    if not wanted:
        return ""
    for npc_id, record in people.items():
        name = _s(_d(record).get("name"))
        if wanted == str(npc_id).casefold() or (name and _names(wanted, name)):
            return name or str(npc_id)
    return ""


def _names(text: str, name: str) -> bool:
    """Whether ``text`` names ``name`` as whole words ("Kit" is not in "the kitten")."""
    return re.search(rf"(?<![a-z0-9]){re.escape(name.casefold())}(?![a-z0-9])", text) is not None


def _person_foe(npc_id: str, person: Mapping[str, Any], *, rank: str = "", side: str = "enemy") -> dict[str, Any]:
    """A person in a fight, with the numbers of what they do, or of ``rank`` (a hostile band's, sized to the hero:
    encounters.md); on the foes' side, or beside the hero (``ALLY``)."""
    numbers = _PERSON_NUMBERS[rank] if rank in _PERSON_NUMBERS else _calling_numbers(person)
    rank = next(name for name, row in _PERSON_NUMBERS.items() if row is numbers)
    return {"actor_id": npc_id, "enemy_id": npc_id, "npc_id": npc_id, "definition_id": npc_id, "kind": "person",
            "name": _s(person.get("name")) or npc_id, "side": side, "max_hp": numbers["hp"], "tags": [rank],
            **numbers}


person_in_fight = _person_foe  # the wayside rule's strangers in a fight (rules/wayside.py)


def _stances(simulation: Mapping[str, Any], participants: dict[str, dict[str, Any]]) -> None:
    """A companion's standing order in a fight (EV-2): guarding the hero takes the blows aimed at them; flanking
    strikes truer."""
    for companion in _companions(simulation):
        row = participants.get(_s(companion.get("npc_id")))
        if not row:
            continue
        stance = _s(companion.get("stance"))
        row.pop("guards", None) if row.get("guards") == "player" and stance != "guard" else None
        if stance == "guard":
            row["guards"] = "player"
        row["flanking"] = stance == "flank"


def _start(simulation: Mapping[str, Any], enemy: dict[str, Any], *, turn_key: str, confronted: bool = False,
           left: Mapping[str, Any] | None = None, others: tuple[dict[str, Any], ...] = (),
           allies: tuple[dict[str, Any], ...] = (), toll: int = 0) -> dict[str, Any]:
    """A fight begins, in its initiative order; a foe that bars the hero's way (``confronted``) waits on them; a boss
    left in an earlier fight comes back as the hero left it, less what it regained (``left``, EV-2). A band comes
    whole (``others`` beside ``enemy``), with those fighting beside the hero (``allies``) and the coin it asks to let
    the hero pass (``toll``, Q-90)."""
    hp, max_hp = _hero_hp(simulation)
    armor = int(_d(project_equipment_stats(dict(simulation), actor_id="player").get("stats")).get("armor") or 0)
    participants: dict[str, dict[str, Any]] = {"player": {
        "actor_id": "player", "side": "party", "name": "You", "hp": hp, "max_hp": max_hp, "armor": armor,
        "defense": 10 + max(0, _modifier(simulation, "dexterity")) + _level(simulation) // 4
        + growth_tree.total_effect(_skills(simulation), "defense"),
        "initiative_bonus": 1 + max(0, _modifier(simulation, "dexterity")), "status": "active", "status_effects": []}}
    for companion in _companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        maximum = int(companion.get("max_hp") or 16)
        calling = _calling_numbers(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)))
        participants[npc_id] = {
            "actor_id": npc_id, "side": "party", "name": _s(companion.get("name")) or npc_id,
            "hp": int(raw_hp if (raw_hp := companion.get("hp")) is not None else maximum), "max_hp": maximum,
            "armor": calling["armor"], "defense": calling["defense"], "initiative_bonus": calling["initiative_bonus"],
            "status": "active", "status_effects": []}
        if participants[npc_id]["hp"] <= 0:
            participants[npc_id]["status"] = "defeated"  # a companion still down from before sits this one out
    participants[_s(enemy["actor_id"])] = {**enemy, "status_effects": []}
    for row in (*others, *allies):
        participants[_s(row["actor_id"])] = {**row, "status_effects": []}
    _stances(simulation, participants)
    encounter_id = f"enc:{_s(enemy.get('definition_id'))}:{turn_key}"
    order = build_initiative_order(encounter_id=encounter_id, participants=participants)
    # It strikes first in the first round: an ambusher, or a hunter on a seeded 1 in 3 (enemies.md, 3).
    hunting = _s(enemy.get("context")) == "hunting" and deterministic_roll(
        f"{encounter_id}|hunting", 1, HUNTING_ODDS) == 1
    if _s(enemy.get("behaviour")) == "ambushes" or "swift" in _l(enemy.get("affixes")) or hunting:
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != _s(enemy["actor_id"]))
    elif confronted:  # it has not struck: the hero chooses first (fight, break away, slip past, talk)
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != "player")
    return {"active": True, "encounter_id": encounter_id, "round": 1, "turn_index": 0,
            "current_actor_id": _s(_d(order[0]).get("actor_id")) if order else "player",
            "initiative_order": order, "participants": participants, "combat_log": [], "source": SOURCE,
            **({"left": dict(left)} if left else {}), **({"toll": toll} if toll > 0 else {})}


def _initiative_dice(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's initiative roll in a fight just begun, as its die shows it (dice.md)."""
    row = next((_d(row) for row in _l(combat.get("initiative_order")) if _s(_d(row).get("actor_id")) == "player"), {})
    return [die("Initiative", int(row.get("roll") or 0), bonus=int(row.get("bonus") or 0))] if row.get("roll") else []


# -- the blows ----------------------------------------------------------------------------------------------------------
def _strike(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            actor_id: str, target_id: str, *, kind: str = "attack", disadvantage: bool = False,
            cover: int = 0, sharper: int = 0, harder: int = 0) -> dict[str, Any]:
    """One blow, applied to the combat section (and a heavy one's wound to ``conditions``); an ability's blow is
    ``sharper`` (to hit) and ``harder`` (its damage)."""
    guard = _guard_of(combat, target_id)
    if guard and kind in {"attack", "parting_blow"}:
        target_id = guard  # the guard takes the blow aimed at the one guarded
    numbers = _numbers(simulation, combat, actor_id)
    flank = FLANK_BONUS if participant(combat, actor_id).get("flanking") else 0
    numbers = {**numbers, "accuracy_bonus": numbers["accuracy_bonus"] + sharper + flank,
               "damage_min": numbers["damage_min"] + harder, "damage_max": numbers["damage_max"] + harder}
    target = participant(combat, target_id)
    roll = rolls.d20(combat_seed(combat, kind, actor_id, target_id),
                     disadvantage_seed=combat_seed(combat, kind, actor_id, target_id, 2) if disadvantage else "")
    body = [*rolls.condition_terms(conditions.get(actor_id, ())), *rolls.fatigue_terms(simulation, actor_id)]  # Q-80
    penalty = -rolls.total(body)
    terms = [*(_hero_accuracy_terms(simulation, rolls.hero_stats(simulation)) if actor_id == "player"
               else [rolls.term("Accuracy", numbers["accuracy_bonus"] - sharper - flank)]),
             rolls.term("Ability", sharper), rolls.term("Flanking", flank),
             *rolls.encumbrance_terms(numbers), *body]
    total = roll + rolls.total(terms)
    defense = int(target.get("defense") or 10) + max(0, cover) + (GUARD_BONUS if target.get("guarding") else 0)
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
        damage = max(1, rolled - max(0, int(target.get("armor") or 0)))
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
               in _l(target.get("resists")) else {})}
    if (hit and after > 0 and _s(target.get("side")) == "party"
            and damage > max(1, int(target.get("max_hp") or 20)) * WOUNDING_SHARE):
        rows = conditions.setdefault(target_id, [])
        if not any(row.get("kind") == WOUNDED for row in rows):
            rows.append({"kind": WOUNDED, "attack_penalty": WOUNDED_PENALTY, "healing_share": 0.5,
                         "rests_left": WOUND_RESTS, "until": "healed", "source": "heavy_blow", "actor_id": target_id})
        blow["wounded"] = True
    combat.setdefault("combat_log", []).append({"kind": kind, "round": int(combat.get("round") or 1), **blow})
    if actor_id == "player":  # the hero's blow as its dice show it (dice.md): the attack, and its damage when it lands
        shown = [die(f"Attack · {_s(target.get('name')) or 'the foe'}", roll, bonus=total - roll, against=defense,
                     against_label="Defense", result="critical" if critical else "hit" if hit else "miss", chosen=True,
                     terms=terms)]
        if hit:
            shown.append(die("Damage", rolled - (numbers["damage_max"] if critical else 0),
                             bonus=numbers["damage_max"] if critical else 0,
                             low=numbers["damage_min"], high=numbers["damage_max"]))
        blow = {**blow, "dice": shown}
    if after > 0 and _s(target.get("side")) == "enemy":
        _phase(simulation, combat, target_id)
    return blow


FLANK_BONUS = 2  # a companion ordered to flank strikes truer (EV-2)
WEAKNESS_DAMAGE = 4  # a weakness that hurts more: what it adds to the blow


def _guard_of(combat: Mapping[str, Any], target_id: str) -> str:
    """The party member standing guard over ``target_id``, when one stands (EV-2)."""
    return next((actor for actor in living_party_ids(dict(combat)) if actor != target_id
                 and _s(participant(dict(combat), actor).get("guards")) == target_id), "")


def weapon_material(simulation: Mapping[str, Any]) -> str:
    """What the hero's weapon is made of, as its author says (``equipment.material``), for what resists it."""
    player = _player(simulation)
    store = _d(_sections.inventory_state_of(player))
    worn = _s(_d(store.get("equipment")).get("main_hand"))
    item = next((_d(row) for row in _l(store.get("items")) if _s(_d(row).get("item_id")) == worn and worn), {})
    return _s(_d(item.get("equipment")).get("material") or _d(item.get("fields")).get("material")).casefold()


def _phase(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str) -> None:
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


def _weakness(combat: dict[str, Any], target_id: str, used: str) -> dict[str, Any] | None:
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


def _advance(combat: dict[str, Any]) -> None:
    combat.update(next_turn(combat))  # the turn order, the round, and start-of-turn conditions, on the section alone


def _flee_share(actor: Mapping[str, Any]) -> float | None:
    """Below what share of its health a creature tries to flee (enemies.md, 3 and 8), or ``None`` when it never
    does: what it is doing comes first (defending, never; scavenging, below half), then its behaviour."""
    context = _s(actor.get("context"))
    if context == "defending":
        return None
    if context == "scavenging":
        return SCAVENGER_FLEE_SHARE
    # Its rank moves only when it flees (young, normal, elder); an alpha, a champion or a boss never does.
    return flee_share(rank_of(actor)) if _s(actor.get("behaviour")) == "flees_when_hurt" else None


def _behaves(simulation: Mapping[str, Any], combat: dict[str, Any], actor_id: str) -> dict[str, Any] | None:
    """A creature acting as its kind does on its turn instead of striking (encounters.md): trying once to flee when
    badly hurt (the hero's own rule to break away), or calling an ally once; ``None`` when it simply fights."""
    actor = participant(combat, actor_id)
    behaviour = _s(actor.get("behaviour"))
    hp, most = int(actor.get("hp") or 0), max(1, int(actor.get("max_hp") or 1))
    entry: dict[str, Any] | None = None
    share = _flee_share(actor)
    if share is not None and hp < most * share and not actor.get("tried_to_flee"):
        actor["tried_to_flee"] = True
        roll = deterministic_roll(combat_seed(combat, "flee", actor_id), 1, 20)
        bar = 10 + 2 * max([int(participant(combat, ally).get("initiative_bonus") or 0)
                            for ally in living_party_ids(combat)] or [0])
        escaped = roll + int(actor.get("initiative_bonus") or 0) >= bar
        if escaped:
            actor["status"] = "fled"
        entry = {"kind": "foe_flee", "actor_id": actor_id, "roll": roll, "needed": bar, "escaped": escaped}
    elif ((behaviour == "calls_allies" or "rallying" in _l(actor.get("affixes")))
          and hp < most * CALL_SHARE and not actor.get("called")):
        actor["called"] = True
        entry = {"kind": "foe_call", "actor_id": actor_id,
                 "answered": deterministic_roll(combat_seed(combat, "call", actor_id), 1, 100) <= CALL_CHANCE}
        kin = sum(1 for row in _d(combat.get("participants")).values()
                  if _s(_d(row).get("definition_id")) == _s(actor.get("definition_id")))
        ally = instantiate_campaign_creature(simulation, _s(actor.get("definition_id")), instance_index=kin + 1)
        if entry["answered"] and ally is not None:
            ally_id = _s(ally["actor_id"])
            combat["participants"][ally_id] = {**ally, "called": True, "status_effects": []}  # the ally calls no one
            order = _l(combat.get("initiative_order"))
            order.insert(int(combat.get("turn_index") or 0) + 1, {"actor_id": ally_id, "initiative": 0, "roll": 0,
                                                                   "bonus": 0})
            combat["initiative_order"] = order
            entry["ally_id"] = ally_id
    if entry is not None:
        combat.setdefault("combat_log", []).append({"round": int(combat.get("round") or 1), **entry})
    return entry


def _settle(combat: dict[str, Any]) -> str:
    """Whether the fight is over: '' while both sides stand; the foes gone without one falling is no victory."""
    if not living_enemy_ids(combat):
        if not any(_s(_d(row).get("side")) == "enemy" and int(_d(row).get("hp") or 0) <= 0
                   for row in _d(combat.get("participants")).values()):
            combat.update(active=False, ended_reason="enemy_fled")
            return "foe_fled"
        combat.update(active=False, ended_reason="enemy_side_defeated")
        return "victory"
    if not living_party_ids(combat):
        combat.update(active=False, ended_reason="party_side_defeated")
        return "defeat"
    return ""


def _until_hero(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]]) -> tuple[list[dict[str, Any]], str]:
    """Everyone whose turn comes before the hero's acts, each striking the first foe standing."""
    blows: list[dict[str, Any]] = []
    for _ in range(2 * max(1, len(_l(combat.get("initiative_order"))))):
        actor_id = current_actor_id(combat)
        if combat.get("active") is not True or not actor_id or actor_id == "player":
            return blows, ""
        actor = participant(combat, actor_id)
        stunned = _s(combat.pop("pending_skip_turn_actor_id", "")) == actor_id
        standing = _s(actor.get("status") or "active") == "active" and int(actor.get("hp") or 0) > 0
        target_id = _target_of(combat, actor_id)
        if standing and not stunned and target_id:
            acted = _behaves(simulation, combat, actor_id) if _s(actor.get("side")) == "enemy" else None
            blows.append(acted or _strike(simulation, combat, conditions, actor_id, target_id))
            ended = _settle(combat)
            if ended:
                return blows, ended
        hindered = _d(actor.get("hindered"))
        if hindered:  # an ability's hindrance wears off with the turns it lasts
            left = int(hindered.get("turns") or 0) - 1
            if left > 0:
                actor["hindered"] = {**hindered, "turns": left}
            else:
                actor.pop("hindered", None)
        _advance(combat)
    return blows, ""


def _target_of(combat: dict[str, Any], actor_id: str) -> str:
    """Whom an actor strikes: the first foe standing; a foe beside others turns every other one of them on those
    fighting beside the hero (a caravan's guards are struck too, not the hero alone)."""
    if _s(participant(combat, actor_id).get("side")) == "enemy":
        allies = living_actor_ids(combat, ALLY)
        foes = living_actor_ids(combat, "enemy")
        if allies and actor_id in foes and foes.index(actor_id) % 2 == 1:
            return allies[0]
    return default_target_for_actor(combat, actor_id)


def _party_as_it_stands(simulation: Mapping[str, Any], combat: dict[str, Any]) -> dict[str, Any]:
    """The party's health is the party's: what healed or hurt them between blows (a potion) holds in the fight."""
    hero = participant(combat, "player")
    if hero:
        hero["hp"] = min(int(hero.get("max_hp") or 0) or _hero_hp(simulation)[1], _hero_hp(simulation)[0])
    for companion in _companions(simulation):
        row = participant(combat, _s(companion.get("npc_id")))
        if row and companion.get("hp") is not None:
            row["hp"] = min(int(row.get("max_hp") or companion["hp"]), int(companion["hp"]))
    return combat


def _named(combat: Mapping[str, Any], target_ref: str) -> str:
    wanted = target_ref.casefold().removeprefix("the ").strip()
    for actor_id in living_enemy_ids(dict(combat)):
        row = participant(dict(combat), actor_id)
        name = _s(row.get("name")).casefold()
        if wanted and (name in wanted or wanted in name or wanted in {actor_id.casefold(), _s(row.get("definition_id")).casefold()}):
            return actor_id
    return ""


# -- the end ------------------------------------------------------------------------------------------------------------
def _spoils(simulation: Mapping[str, Any], combat: Mapping[str, Any]
            ) -> tuple[list[StateChange], list[str], dict[str, list[str]]]:
    """What a won fight earns: each fallen creature's experience, and its drops on their seeded chances; and the
    names of what each kind left (the bestiary's)."""
    # A person beaten yields: no experience or spoils for beating people (combat.md).
    fallen = [participant(dict(combat), actor_id) for actor_id, row in _d(combat.get("participants")).items()
              if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("kind")) != "person"
              and int(_d(row).get("hp") or 0) <= 0]  # one that got away earns nothing
    # Each creature's experience as the world rates it (or 25 a level), at its rank; the encounter pays as one,
    # capped, a champion's and a boss's own outside the cap (enemies.md, 9).
    amount = encounter_experience(fallen, _level(simulation))
    changes, lines = progression.gain(simulation, amount)  # the one curve, and the level's choice (progression.md)
    world = _d(_sections.world_model_of(simulation))
    items = {**{_s(_d(row).get("id")): _d(row) for row in _l(world.get("items")) if _s(_d(row).get("id"))},
             **{_s(key): {**_d(row), "id": _s(key)} for key, row in _d(world.get("item_definitions")).items()}}
    encounter = _s(combat.get("encounter_id"))
    dropped_by: list[tuple[str, int, str, str]] = []
    copper = 0
    for row in fallen:
        definition = campaign_creature_definition(simulation, _s(row.get("definition_id"))) or {}
        actor = _s(row.get("actor_id"))
        # What it leaves, by its kind and rank (enemies.md, 11), on seeded chances.
        found, coin = loot.dropped(_s(definition.get("definition_id")) or _s(row.get("definition_id")), definition,
                                   rank_of(row), lambda key, actor=actor: deterministic_roll(
                                       f"{encounter}|loot|{actor}|{key}", 1, 10_000) / 10_000)
        copper += coin
        dropped_by += [(item_id, quantity, _s(row.get("name")) or "the fallen", _s(row.get("definition_id")))
                       for item_id, quantity in found]
    drops: dict[str, list[str]] = {}
    for item_id, quantity, source, kind in dropped_by:
        item = _d(items.get(item_id))
        if not item:
            continue  # an author's drop the world no longer has
        name = _s(item.get("name")) or item_id
        drops.setdefault(kind, []).append(name)
        changes.append(ItemAdded(item_id=item_id, name=name, quantity=quantity,
                                 category=_s(item.get("type")) or "misc",
                                 fields={"description": _s(item.get("effect") or item.get("description")),
                                         "rarity": _s(item.get("rarity")), "source": "loot",
                                         **({"loot": _s(item["loot"])} if _s(item.get("loot")) else {}),
                                         **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})}))
        lines.append(f"You take {name}{f' x{quantity}' if quantity > 1 else ''} from {source}.")
    copper = round(copper * GROUP_FACTOR[min(len(fallen), len(GROUP_FACTOR) - 1)])  # one encounter's coin
    if copper > 0:
        changes.append(PurseChanged(delta_copper=copper, reason="loot"))
        from app.apps.rpg.rules.economy.trade import coins

        lines.append(f"You find {coins(copper)} on the fallen.")
    return changes, lines, drops


def _seen(simulation: Mapping[str, Any], enemy: Mapping[str, Any]) -> dict[str, Any]:
    """A creature met, as the bestiary notes it: its rank, and the region and ground it was met in."""
    from app.apps.rpg.rules import ecology

    here = routines.hero_location(simulation)
    region = ecology.region_of_place(simulation, ecology.site_of(simulation, here)) or ecology.region_of_place(
        simulation, here)
    terrain = ecology.terrain_of(simulation, here)
    return {"met": 1, "rank": rank_of(enemy), **({"region": region} if region else {}),
            **({"terrain": terrain} if terrain else {})}


def _creatures(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _d(combat.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("kind")) != "person"]


def _beaten(simulation: Mapping[str, Any], combat: Mapping[str, Any], drops: Mapping[str, list[str]]
            ) -> list[StateChange]:
    """A won fight in the bestiary (each kind beaten, and what it left), and a region's master fallen: gone, and its
    region calm (enemies.md, 10 and 13b)."""
    from app.apps.rpg.rules import ecology

    notes: dict[str, dict[str, Any]] = {}
    for row in _creatures(combat):
        if int(row.get("hp") or 0) <= 0:
            kind = _s(row.get("definition_id"))
            note = notes.setdefault(kind, {"beaten": 0, "drops": list(drops.get(kind, ()))})
            note["beaten"] += 1
    changes: list[StateChange] = [EcologyAdvanced(bestiary=notes)] if notes else []
    for definition_id in sorted(notes):
        region = ecology.master_region(simulation, definition_id)
        if region:
            changes.append(EcologyAdvanced(calm={
                "region": region, "master": definition_id,
                "until": routines.clock(simulation) + ecology.CALM_DAYS * routines.MINUTES_PER_DAY}))
    return changes


def _learned(simulation: Mapping[str, Any], combat: Mapping[str, Any], log_start: int,
             report: Mapping[str, Any]) -> list[StateChange]:
    """What the hero's blows this turn taught of a kind (enemies.md, 13b): a weakness struck, a material resisted.
    A boss's phase laying its weakness bare teaches nothing by itself."""
    notes: dict[str, dict[str, Any]] = {}
    material = weapon_material(simulation)
    for entry in map(_d, _l(combat.get("combat_log"))[log_start:]):
        target = participant(dict(combat), _s(entry.get("target_id")))
        kind = _s(target.get("definition_id"))
        if not kind or _s(entry.get("actor_id")) != "player" or _s(target.get("side")) != "enemy":
            continue
        if _s(entry.get("kind")) == "weakness" and _s(entry.get("weakness")):
            notes.setdefault(kind, {})["learned"] = _s(entry["weakness"])
        if entry.get("resisted") is True and material:
            notes.setdefault(kind, {})["resisted"] = [material]
    target = participant(dict(combat), _s(report.get("target_id")))
    if _s(report.get("weakness_struck")) and _s(target.get("definition_id")):  # a weakness that felled it, too
        notes.setdefault(_s(target["definition_id"]), {})["learned"] = _s(report["weakness_struck"])
    return [EcologyAdvanced(bestiary=notes)] if notes else []


def _carried(simulation: Mapping[str, Any]) -> int:
    """The hero's coin, in copper (the trade rule's reading of the purse)."""
    from app.apps.rpg.rules.economy.trade import purse

    return purse(simulation)


def _copper(purse: Any) -> int:
    purse = _d(purse)
    return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)


def _defeat(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            ) -> tuple[list[StateChange], int]:
    """A lost fight (stakes.md): the shared setback (``stakes.setback``) the hero wakes to, or in hardcore the end.
    The hero's health and the party's battered state go through the fight's own record, as its blows do."""
    foes = tuple(_s(_d(row).get("name")) for row in _d(combat.get("participants")).values()
                 if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("name")))
    fell = setback(simulation, now=routines.clock(simulation), reason="defeated", defeated_by=foes)
    if fell.record.get("hardcore"):
        combat["defeat"] = {"hardcore": True, "ended": True, "defeated_by": list(foes[:1])}
        return fell.changes, 0
    hero = participant(combat, "player")
    max_hp = max(1, int(hero.get("max_hp") or 20))
    hp = max(1, int(max_hp * DEFEAT_HP_SHARE))
    hero.update(hp=hp, status="active")
    battered_ids: list[str] = []
    for actor_id, rows in conditions.items():
        if not any(row.get("kind") == BATTERED for row in rows):
            rows.append(battered(actor_id))
        battered_ids.append(actor_id)
    combat["defeat"] = {**{key: fell.record[key] for key in ("defeated_by", "coin_lost_copper", "item_lost", "woke_at",
                                                              "woke_at_name", "hours")},
                        "hardcore": False, "hp": hp, "max_hp": max_hp, "battered": battered_ids}
    combat["revived"] = {"actor_id": "player", "hp": hp, "max_hp": max_hp}
    return fell.changes, fell.minutes


def _passing(combat: Mapping[str, Any]) -> bool:
    """Whether every foe is passing by and no blow has been traded: the hero may go on (enemies.md, 3)."""
    foes = living_enemy_ids(combat)
    return bool(foes) and not _blooded(combat) and all(
        _s(participant(dict(combat), foe).get("context")) == "passing" for foe in foes)


def _blooded(combat: Mapping[str, Any]) -> bool:
    """Whether blows have been traded."""
    return any(_s(_d(row).get("kind")) in {"attack", "parting_blow"} for row in _l(combat.get("combat_log")))


def _speaks(row: Mapping[str, Any]) -> bool:
    return _s(row.get("kind")) == "person" or row.get("speaks") is True


def _avoid(simulation: Mapping[str, Any], combat: dict[str, Any], *, kind: str, turn_key: str
           ) -> tuple[list[StateChange], list[str], str, tuple[dict[str, Any], ...]] | None:
    """Slipping past (a sneak against the foes' best defence, less 2) or talking them down (persuading or
    intimidating, hard): the check's changes and lines, how the encounter ends ("" when it goes on) and the check's
    die; ``None`` when a foe will not be talked to."""
    from app.apps.rpg.rules.checks import DIFFICULTIES, check

    foes = [participant(combat, actor_id) for actor_id in living_enemy_ids(combat)]
    # Scavengers are driven off by intimidating, at moderate difficulty, with no speech (enemies.md, 3).
    scavengers = kind == "intimidate" and bool(foes) and all(_s(row.get("context")) == "scavenging" for row in foes)
    if kind != "sneak" and not scavengers and not all(_speaks(row) for row in foes):
        return None
    lead = foes[0]
    target = _s(lead.get("npc_id")) if _s(lead.get("kind")) == "person" else _s(lead.get("definition_id"))
    difficulty = (max(DIFFICULTIES["trivial"], max(int(row.get("defense") or 10) for row in foes) - 2)
                  if kind == "sneak" else DIFFICULTIES["moderate"] if scavengers else DIFFICULTIES[PARLEY_DIFFICULTY])
    tried = check(simulation, kind, target, turn_key=turn_key, difficulty=difficulty)
    if tried.band == "failure":
        return tried.changes, tried.lines, "", tried.rolls
    ended = "evaded" if kind == "sneak" else "talked_down"
    combat.update(active=False, ended_reason=ended)
    return tried.changes, tried.lines, ended, tried.rolls


# -- the turn -----------------------------------------------------------------------------------------------------------
def _defeats(step: Any) -> list[str]:
    """The creatures a quest step names to defeat, however its conditions nest."""
    if isinstance(step, Mapping):
        return [_s(step["defeat"])] if step.get("defeat") else [ref for value in step.values() for ref in _defeats(value)]
    if isinstance(step, (list, tuple)):
        return [ref for value in step for ref in _defeats(value)]
    return []


def _sent_here(simulation: Mapping[str, Any], kind: str, here: str) -> bool:
    """Whether a quest the hero has taken sends them here to defeat the creature (an inn's cellar rats)."""
    for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        quest = _d(quest)
        if quest.get("status") not in {"active", "inactive"} or here not in {_s(place) for place in _l(quest.get("locations"))}:
            continue
        if any(_s(_d(campaign_creature_definition(simulation, ref)).get("definition_id")) == kind
               for ref in _defeats(quest.get("steps"))):
            return True
    return False


def _lairs(simulation: Mapping[str, Any], kind: str) -> set[str]:
    """The lairs the world names for a region's master (enemies.md, 10)."""
    return {_s(_d(row.get("master")).get("lair")) for row in map(_d, _d(_d(_sections.world_model_of(simulation))
                                                                       .get("region_play")).values())
            if _s(_d(row.get("master")).get("creature")) == kind and _s(_d(row.get("master")).get("lair"))}


def _placed(simulation: Mapping[str, Any], kind: str) -> bool:
    """Whether a unique creature has its places: a lair, or a quest's step to defeat it (enemies.md, 8)."""
    if _lairs(simulation, kind):
        return True
    quests = [*_l(_d(_sections.quest_state_of(simulation)).get("quests")),
              *_d(_d(_sections.world_model_of(simulation)).get("quests")).values()]
    return any(_s(_d(campaign_creature_definition(simulation, ref)).get("definition_id")) == kind
               for quest in quests for ref in _defeats(_d(quest).get("steps")))


def _not_met_here(simulation: Mapping[str, Any], enemy: Mapping[str, Any]) -> str:
    """Why the creature can't be met where the hero is (enemies.md, 2; encounters.md), or "" when it can: where a
    quest the hero has taken sends them to defeat it; else only where no one lives, and where it lives (a unique one
    that has its places, a lair or a quest's step, only there)."""
    from app.apps.rpg.rules import ecology

    here = routines.hero_location(simulation)
    kind = _s(enemy.get("definition_id"))
    definition = _d(campaign_creature_definition(simulation, kind)) or dict(enemy)
    name = _s(enemy.get("name")) or kind
    from app.apps.rpg.rules.exploration import room_foe

    if ecology.master_beaten(simulation, kind):  # a region's master, once beaten, is gone for the campaign
        return f"The {name} is gone: it fell, and its land is quieter for it."
    if _sent_here(simulation, kind, here) or room_foe(simulation) == kind:  # a quest's, or the room's own encounter
        return ""
    if not routines.is_wild(simulation):
        return f"No {name} is here. The world's creatures keep to the wild, where no one lives."
    if ecology.is_unique(definition) and _placed(simulation, kind):
        return "" if ecology.site_of(simulation, here) in _lairs(simulation, kind) else (
            f"No {name} is here. It is met in its own lair, or where a quest sends you after it.")
    if ecology.lives_at(simulation, definition, here):
        return ""
    where = ecology.keeps_to(simulation, definition)
    return f"No {name} is here. It keeps to {where}." if where else f"No {name} is here."


def _encounter_foe(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> dict[str, Any] | None:
    """An encounter's creature as it joins the fight (enemies.md, 5): its first, with what it is doing. Groups wait
    for combat depth (Q-190): until then every encounter is met as its first creature alone."""
    members = _l(encounter.get("members"))
    if not members:
        return None
    first = _d(members[0])
    # Met at its level and rank, with code's numbers for them; a room built before keeps its creature as written.
    legacy = encounter.get("legacy") is True
    level = None if legacy else int(first.get("level") or 0) or None
    affixes = tuple(_s(affix) for affix in _l(first.get("affixes")) if _s(affix) in AFFIXES)
    enemy = instantiate_campaign_creature(simulation, _s(first.get("definition_id")), level=level,
                                          rank="" if legacy else rank_of(first), affixes=affixes,
                                          name=_s(first.get("name")))
    if enemy is None:
        return None
    if "warded" in affixes and (material := weapon_material(simulation)):  # it resists the hero's weapon
        enemy["resists"] = sorted({*enemy.get("resists", ()), material})
    if _s(enemy.get("rank")) == "boss":
        enemy.update(_as_a_boss(simulation, enemy))
    context = _s(encounter.get("context"))
    return {**enemy, **({"context": context} if context else {}),
            **({"name_listed": True} if first.get("name_listed") is True else {})}


def _as_a_boss(simulation: Mapping[str, Any], enemy: Mapping[str, Any]) -> dict[str, Any]:
    """What a creature raised to a boss has (enemies.md, 10): one phase from code when it has none (below half its
    health it calls one of its kind, or, alone by habit, its defence rises by 2), its entrance line, and its wounds
    kept where it stands when it is left."""
    from app.apps.rpg.rules import ecology

    definition = _d(campaign_creature_definition(simulation, _s(enemy.get("definition_id"))))
    out: dict[str, Any] = {"left_key": f"at:{routines.hero_location(simulation)}"}
    if not _l(enemy.get("phases")):
        solitary = ecology.group_of(definition) == "solitary"
        out["phases"] = [{"at": 0.5, "defense_bonus": 2} if solitary else {"at": 0.5, "calls_ally": True}]
    if _s(definition.get("entrance")):
        out["entrance"] = _s(definition["entrance"])
    return out


def _named_encounter(simulation: Mapping[str, Any], enemy: Mapping[str, Any], *, turn_key: str) -> dict[str, Any]:
    """The encounter a creature the hero names comes in (enemies.md, 15): the room's own; else, where it lives in the
    wild and is no unique one, one composed then, seeded by the place and the turn, the named creature first; else
    none (a quest's target, a lair's master: met alone, as they were)."""
    from app.apps.rpg.rules import ecology
    from app.apps.rpg.rules.exploration import room_encounter

    kind = _s(enemy.get("definition_id"))
    room = room_encounter(simulation)
    if _s(_d(next(iter(_l(room.get("members"))), {})).get("definition_id")) == kind:
        return room
    here = routines.hero_location(simulation)
    definition = _d(campaign_creature_definition(simulation, kind))
    if (not routines.is_wild(simulation) or ecology.is_unique(definition)
            or not ecology.lives_at(simulation, definition, here)):
        return {}
    return ecology.compose_encounter(simulation, place=here, purpose="attack", seed_key=turn_key, named=kind) or {}


def fight(simulation: Mapping[str, Any], *, action: Action, target_ref: str = "", turn_key: str = "",
          cover: int = 0, ability: FightEffect | None = None, ability_name: str = "",
          parley: Literal["persuade", "intimidate"] = "persuade", weakness: str = "",
          band: tuple[dict[str, Any], ...] = (), allies: tuple[dict[str, Any], ...] = (),
          toll: int = 0, started_by_them: bool = False, fine: bool = False,
          encounter: Mapping[str, Any] | None = None) -> FightTurn | None:
    """One turn of a fight; ``None`` when the target is neither a creature the world knows nor a person present
    (the older path's).

    ``cover`` is what the target's cover adds to its defence against the hero's blow (the grid's, combat.md);
    ``parley`` is how the hero talks a foe down; ``weakness`` the foe's weakness the hero's attack uses (EV-2); a
    ``defend`` aimed at one of the party (``target_ref``) guards them. A wayside encounter's fight (encounters.md)
    starts with its ``band`` of foes (their rows, as ``person_in_fight`` makes them), those who fight beside the
    hero (``allies``) and the ``toll`` the band asks; ``pay`` pays it before blows are traded.

    A threat that went wrong (real-people.md, 4, Q-137) opens a fight two ways: a person who attacks, confronting the
    hero (``started_by_them``: none of the cost of the hero attacking them, which is the hero's alone), and the place's
    watch, called as a band whose toll is a ``fine`` (paid as a fine, and said so).

    An ``encounter`` a rule composed (a road's, a room's, a hunt's: enemies.md 15) starts the fight with its creature
    and what it is doing, or its people; a creature the hero names comes in the encounter composed for it."""
    existing = _d(_sections.combat_state_of(simulation))
    fighting = existing.get("active") is True
    conditions = _conditions(simulation)
    report: dict[str, Any] = {"earlier_turns": [], "other_turns": [], "parting_blows": [], "foe_ids": []}
    regard: list[StateChange] = []
    guards: list[StateChange] = []
    recorded: list[StateChange] = []  # the record of the world's creatures (a champion met)
    log_start = len(_l(existing.get("combat_log"))) if fighting else 0
    if fighting and action in {"sneak", "parley", "pay"} and _blooded(existing):
        return FightTurn([], ["Blows have been traded: there is no slipping away or talking now. Strike, break away, "
                              "or use something you carry."], refused=True, minutes=0)
    if fighting and action == "pay" and int(existing.get("toll") or 0) <= 0:
        return FightTurn([], ["No one here asks a toll or a fine. Strike, break away, or use something you carry."],
                         refused=True, minutes=0)
    if fighting and action == "pay" and _carried(simulation) < int(existing.get("toll") or 0):
        return FightTurn([], [f"They want {int(existing['toll'])} copper, and you carry {_carried(simulation)}."],
                         refused=True, minutes=0)
    if not fighting and action == "pay":
        return FightTurn([], ["No one here asks a toll."], refused=True, minutes=0)
    if not fighting and encounter and _l(encounter.get("people")):  # a site's last room's keeper (enemies.md, 4)
        here = routines.hero_location(simulation)
        band = tuple(person_in_fight(f"{here}:keeper-{index + 1}", {"name": _s(_d(row).get("name"))},
                                     rank=_s(_d(row).get("rank"))) for index, row in enumerate(_l(encounter["people"])))
    if not fighting and band:  # a wayside encounter's band, with those beside the hero (encounters.md)
        combat = _start(simulation, dict(band[0]), turn_key=turn_key, confronted=action == "confront",
                        others=tuple(dict(row) for row in band[1:]), allies=tuple(dict(row) for row in allies),
                        toll=toll, left=_d(existing.get("left")))
        if fine and toll > 0:
            combat["fine"] = True  # the watch's fine, not a band's toll
        report["reason"] = "combat_started"
    elif not fighting:
        if action in {"flee", "defend", "sneak", "parley"}:
            return FightTurn([], [f"There is no fight to {'flee from' if action == 'flee' else 'guard against'}."],
                             refused=True, minutes=0)
        enemy = _encounter_foe(simulation, encounter) if encounter else instantiate_campaign_creature(simulation, target_ref)
        refusal = _not_met_here(simulation, enemy) if enemy is not None and not encounter else ""
        if refusal:  # a wolf is met in the forest, not in the guild hall nor on the town's road
            return FightTurn([], [refusal], refused=True, minutes=0)
        if enemy is not None and not encounter:
            named = _named_encounter(simulation, enemy, turn_key=turn_key)
            enemy = (_encounter_foe(simulation, named) if named else None) or enemy
        if enemy is None:
            npc_id, person = _person(simulation, target_ref)
            if not npc_id:
                absent = _known_person(simulation, target_ref)
                if absent:  # someone the world knows, elsewhere at this hour: no blow, and no time passes
                    return FightTurn([], [f"{absent} is not here."], refused=True, minutes=0)
                return None
            name = _s(person.get("name")) or npc_id
            if npc_id in {_s(row.get("npc_id")) for row in _companions(simulation)}:
                return FightTurn([], [f"You will not turn on {name}."], refused=True, minutes=0)
            enemy = _person_foe(npc_id, person)
            people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
            regard = [] if started_by_them else [RegardChanged(npc_id=npc_id, name=name, delta=ATTACKED_REGARD, reason="attacked")]
            regard += [RegardChanged(npc_id=other, name=_s(_d(people.get(other)).get("name")) or other,
                                     delta=WITNESS_REGARD, reason="saw_an_attack")
                       for other in routines.present_now(simulation)[1]
                       if not started_by_them and other != npc_id and other in people and other not in {
                           _s(row.get("npc_id")) for row in _companions(simulation)}]
        listed = enemy.pop("name_listed", False) is True
        left = _d(existing.get("left"))
        # A boss's wounds are kept where it stands; an older record, by its kind, is still read for it.
        kept = left.get(_s(enemy.get("left_key")), left.get(_s(enemy.get("definition_id"))))
        if kept is not None:  # a boss left in an earlier fight: as the hero left it, less what it regained
            enemy = {**enemy, "hp": max(1, min(int(enemy.get("max_hp") or 1), int(kept)))}
        combat = _start(simulation, enemy, turn_key=turn_key, confronted=action == "confront", left=left)
        report["reason"] = "combat_started"
        if _s(enemy.get("side")) == "enemy" and _s(enemy.get("kind")) != "person":  # the bestiary (enemies.md, 13b)
            recorded.append(EcologyAdvanced(bestiary={_s(enemy.get("definition_id")): _seen(simulation, enemy)}))
        if _s(enemy.get("rank")) == "champion":  # the record of the champion met, and its name used (enemies.md, 8)
            recorded.append(EcologyAdvanced(
                last_champion={"definition_id": _s(enemy.get("definition_id")), "name": _s(enemy.get("name")),
                               "encounter_id": _s(combat.get("encounter_id"))},
                definition_id=_s(enemy.get("definition_id")) if listed else "",
                name_used=_s(enemy.get("name")) if listed else ""))
    else:
        combat = _party_as_it_stands(simulation, deepcopy(existing))
        _stances(simulation, _d(combat.get("participants")))
    # The hero's rolls this turn, as their dice show them (dice.md): initiative when the fight begins, then the action's.
    rolls: list[dict[str, Any]] = [] if fighting else _initiative_dice(combat)
    earlier, ended = _until_hero(simulation, combat, conditions)
    report["earlier_turns"] = earlier
    participant(combat, "player").pop("guarding", None)  # a raised guard lasts until the hero's next turn
    tried: list[StateChange] = []
    tried_lines: list[str] = []
    paid: list[StateChange] = []
    if action == "confront":
        report["reason"] = "combat_confronted"  # the hero's turn is next: fight, break away, slip past, talk
    elif not ended and action == "pay":  # the band's toll paid: it lets the hero pass (Q-90)
        toll = int(combat.get("toll") or 0)
        if combat.get("fine") is True:  # the watch's fine (Q-137)
            paid.append(PurseChanged(delta_copper=-toll, reason="fine"))
            from app.apps.rpg.rules.economy.trade import coins

            tried_lines.append(f"You pay the fine of {coins(toll)}, and the watch lets you go.")
        else:
            paid.append(PurseChanged(delta_copper=-toll, reason="toll"))
            tried_lines.append(f"You pay the toll of {toll} copper, and they let you pass.")
        combat.update(active=False, ended_reason="paid_toll")
        report["reason"] = "combat_paid_toll"
        ended = "paid"
    elif not ended and action in {"sneak", "parley"}:
        avoided = _avoid(simulation, combat, kind="sneak" if action == "sneak" else parley, turn_key=turn_key)
        if avoided is None:
            foe = _s(participant(combat, living_enemy_ids(combat)[0]).get("name")) or "your foe"
            return FightTurn([], [f"The {foe} will not be talked to."], refused=True, minutes=0)
        tried, tried_lines, ended, checked = avoided
        rolls.extend(checked)
        report["reason"] = f"combat_{ended or action + '_failed'}"
        if not ended:
            _advance(combat)  # the try was the hero's turn
    elif not ended and action == "pass":
        _advance(combat)
    elif not ended and action == "defend":
        ward = _named_ally(simulation, combat, target_ref)
        if ward:  # guarding another of the party: the hero takes the blows aimed at them (EV-2)
            participant(combat, "player")["guards"] = ward
            report.update(reason="combat_guarded", guarded_id=ward)
            guards.append(GuardSet(guard_id="player", guarded_id=ward))
        else:
            participant(combat, "player").pop("guards", None)
            participant(combat, "player")["guarding"] = True
            report["reason"] = "combat_defended"
        _advance(combat)
    elif not ended and action == "ability":
        effect = ability or FightEffect()
        target_id = _named(combat, target_ref) or default_target_for_actor(combat, "player")
        report.update(ability=ability_name, opening=report.get("reason") == "combat_started")
        if effect.heal:
            hero = participant(combat, "player")
            before = int(hero.get("hp") or 0)
            hero["hp"] = min(int(hero.get("max_hp") or before), before + effect.heal)
            report["healed"] = int(hero["hp"]) - before
        if effect.hinder and target_id:
            participant(combat, target_id)["hindered"] = {"accuracy": effect.hinder, "turns": effect.hinder_turns}
            report["hindered_id"] = target_id
        if effect.strikes and target_id:
            report.update(_strike(simulation, combat, conditions, "player", target_id, cover=cover,
                                  sharper=effect.accuracy_bonus, harder=effect.damage_bonus))
            rolls.extend(report.pop("dice", ()))
        foe = participant(combat, target_id) if target_id else {}
        weak = [_s(_d(row).get("trigger_tag")) for row in _l(foe.get("vulnerabilities")) if _s(_d(row).get("trigger_tag"))]
        if effect.reveals == "weakness" and weak and _s(foe.get("side")) == "enemy":  # the clue ability (13b)
            tried_lines.append(f"You know this kind of foe: its weakness is {weak[0]}.")
            recorded.append(EcologyAdvanced(bestiary={_s(foe.get("definition_id")): {"learned": weak[0]}}))
        report["reason"] = "combat_ability"
        ended = _settle(combat)
        if not ended:
            _advance(combat)
    elif not ended and action == "attack":
        target_id = _named(combat, target_ref) or default_target_for_actor(combat, "player")
        used = _weakness(combat, target_id, weakness)
        weak_effect = _s(used.get("effect")) or "stun" if used else ""
        blow = _strike(simulation, combat, conditions, "player", target_id, cover=cover,
                       harder=WEAKNESS_DAMAGE if weak_effect == "damage" else 0)
        if used and blow["hit"]:
            report["weakness_struck"] = _s(used.get("trigger_tag"))  # learned, whether or not it fell (13b)
        if used and blow["hit"] and int(participant(combat, target_id).get("hp") or 0) > 0:
            struck = participant(combat, target_id)
            if weak_effect == "morale" and not struck.get("boss"):
                struck["status"] = "fled"  # its nerve breaks: it flees the field
            else:
                combat["pending_skip_turn_actor_id"] = target_id  # it reels, and loses its next turn
            combat.setdefault("combat_log", []).append({"kind": "weakness", "round": int(combat.get("round") or 1),
                                                        "actor_id": "player", "target_id": target_id,
                                                        "weakness": _s(used.get("trigger_tag")), "effect": weak_effect})
            report["weakness"] = {"name": _s(struck.get("name")), "effect": weak_effect,
                                  "weakness": weakness or _s(used.get("trigger_tag"))}
        report.update(blow, reason=report.get("reason") or ("combat_defeat_resolved" if blow["defeated"]
                                                            else "combat_attack_resolved"))
        rolls.extend(report.pop("dice", ()))
        ended = _settle(combat)
        if not ended:
            _advance(combat)
    elif not ended and any(participant(combat, foe).get("no_escape") for foe in living_enemy_ids(combat)):
        # A fight with no escape (EV-2: a finale): breaking away is refused, and no time passes.
        barring = next(participant(combat, foe) for foe in living_enemy_ids(combat) if participant(combat, foe).get("no_escape"))
        return FightTurn([], [f"There is no breaking away from the {_s(barring.get('name')) or 'foe'}: this fight ends with "
                              "one of you. Strike, guard, or use something you carry."], refused=True, minutes=0)
    elif not ended and _passing(combat):  # passing by: before any blow the hero goes on, with no roll (enemies.md, 3)
        foe_ids = living_enemy_ids(combat)
        combat.setdefault("combat_log", []).append({"kind": "let_pass", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player"})
        combat.update(active=False, ended_reason="let_pass")
        report.update(reason="combat_let_pass", foe_ids=foe_ids)
        ended = "let_pass"
    elif not ended:  # breaking away (combat.md)
        hero = participant(combat, "player")
        foe_ids = living_enemy_ids(combat)
        roll = deterministic_roll(combat_seed(combat, "flee", "player"), 1, 20)
        total = roll + int(hero.get("initiative_bonus") or 0)
        bar = 10 + 2 * max([int(participant(combat, foe).get("initiative_bonus") or 0) for foe in foe_ids] or [0])
        # Guardians never leave their post: from them the hero walks away, unpursued (encounters.md).
        unpursued = bool(foe_ids) and all(_s(participant(combat, foe).get("behaviour")) == "guards"
                                          or _s(participant(combat, foe).get("context")) == "defending" for foe in foe_ids)
        escaped = unpursued or total >= bar
        combat.setdefault("combat_log", []).append({"kind": "flee", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player", "roll": roll, "total": total,
                                                    "needed": bar, "escaped": escaped})
        report.update(reason="combat_fled" if escaped else "combat_flee_failed", escaped=escaped, foe_ids=foe_ids)
        rolls.append(die("Break away", roll, bonus=total - roll, against=bar, against_label="Needed",
                         result="success" if escaped else "failure", chosen=True))
        if escaped:
            for foe_id in [] if unpursued else foe_ids:
                if int(participant(combat, "player").get("hp") or 0) <= 0:
                    break
                report["parting_blows"].append({**_strike(simulation, combat, conditions, foe_id, "player",
                                                          kind="parting_blow", disadvantage=True), "parting_blow": True})
            ended = _settle(combat) if not living_party_ids(combat) else "fled"
            if ended == "fled":
                combat.update(active=False, ended_reason="party_fled")
                _left(combat, foe_ids)
        else:
            _advance(combat)
    if not ended:
        later, ended = _until_hero(simulation, combat, conditions)
        report["other_turns"] = later
    changes: list[StateChange] = []
    minutes = MINUTES_PER_TURN
    spoils: list[str] = []
    after: list[StateChange] = []
    if ended == "victory":  # a boss beaten is left no longer
        left = _d(combat.get("left"))
        for row in _d(combat.get("participants")).values():
            left.pop(_s(_d(row).get("definition_id")), None)
            left.pop(_s(_d(row).get("left_key")), None)
        combat["left"] = left
        after, spoils, drops = _spoils(simulation, combat)
        recorded.extend(_beaten(simulation, combat, drops))
        # Fought beside them and won (the playtest: a whole campaign together, and Liora's regard moved only when a
        # quest ended).
        after = [*after, *(RegardChanged(npc_id=_s(row.get("npc_id")), name=_s(row.get("name")) or _s(row.get("npc_id")),
                                         delta=FOUGHT_BESIDE_REGARD, reason="fought_beside")
                           for row in _companions(simulation)
                           if int(participant(combat, _s(row.get("npc_id"))).get("hp") or 0) > 0)]
    elif ended == "defeat":
        after, minutes = _defeat(simulation, combat, conditions)
        minutes = minutes or MINUTES_PER_TURN
    recorded.extend(_learned(simulation, combat, log_start, report))
    changes.append(CombatAdvanced(combat_state=combat))
    changes.extend(guards)
    changes.extend(recorded)
    changes.extend(PhaseEntered(actor_id=_s(row.get("actor_id")), phase=int(row.get("phase") or 1),
                                told=_s(row.get("told")))
                   for row in _l(combat.get("combat_log"))[log_start:] if _d(row).get("kind") == "phase")
    start_hp, _ = _hero_hp(simulation)
    hero_hp = int(participant(combat, "player").get("hp") or 0)
    if hero_hp != start_hp:
        changes.append(HpChanged(delta=hero_hp - start_hp))
    for companion in _companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        row = participant(combat, npc_id)
        if row and int(row.get("hp") or 0) != int(raw_hp if (raw_hp := companion.get("hp")) is not None else row.get("max_hp") or 0):
            changes.append(CompanionHpChanged(npc_id=npc_id, hp=max(0, int(row.get("hp") or 0))))
    conditions_before = _conditions(simulation)
    changes.extend(ConditionsChanged(actor_id=actor_id, conditions=tuple(rows))
                   for actor_id, rows in conditions.items() if rows != conditions_before.get(actor_id, []))
    changes.extend(after)
    changes.extend(regard)
    changes.extend(paid)
    changes.extend(tried)
    practised, practice_lines = _practice(simulation, action, report)
    changes.extend(practised)
    report["combat_state"] = combat
    report["rolls"] = rolls
    if action == "pass" and report.get("reason") is None:
        report["reason"] = "combat_turn_passed"
    lines = [*tried_lines, *describe_combat_exchange(report), *spoils, *practice_lines]
    if report.get("weakness"):  # its weakness, used: told before the rest of the exchange
        used = report["weakness"]
        lines.insert(len(tried_lines), f"The {used['name']} {_WEAKNESS_TOLD[used['effect']]}: {used['weakness']} is its "
                                       "weakness.")
    if report.get("guarded_id"):
        lines.insert(len(tried_lines), f"You stand guard over {_s(participant(combat, report['guarded_id']).get('name'))}.")
    lines += [f"The {_s(participant(combat, _s(_d(row).get('actor_id'))).get('name'))} changes: {_s(_d(row).get('told'))}"
              if _s(_d(row).get("told")) else
              f"The {_s(participant(combat, _s(_d(row).get('actor_id'))).get('name'))} fights on, more fiercely."
              for row in _l(combat.get("combat_log"))[log_start:] if _d(row).get("kind") == "phase"]
    return FightTurn(changes, lines, minutes=minutes, ended=ended, report=report)


_WEAKNESS_TOLD = {"stun": "reels", "damage": "is hurt deeply", "morale": "loses its nerve"}


def _practice(simulation: Mapping[str, Any], action: str, report: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The turn's practice (ability-trees.md, Q-44): a blow the hero landed with their weapon, in its skill; a turn on
    guard, in each defense skill they have."""
    if action == "attack" and report.get("hit") and _s(report.get("actor_id")) == "player":
        skill = _weapon_skill(simulation)
        return progression.practice(simulation, skill, BLOW_PRACTICE) if skill else ([], [])
    if action == "defend":
        changes: list[StateChange] = []
        lines: list[str] = []
        for skill_id, row in sorted(_skills(simulation).items()):
            if _s(_d(row).get("role")) == "defense":
                gained, said = progression.practice(simulation, skill_id, BLOW_PRACTICE)
                changes, lines = [*changes, *gained], [*lines, *said]
        return changes, lines
    return [], []


def _named_ally(simulation: Mapping[str, Any], combat: Mapping[str, Any], target_ref: str) -> str:
    """The companion in the fight ``target_ref`` names (by id or name); "" for none."""
    wanted = target_ref.casefold().strip()
    if not wanted:
        return ""
    return next((actor for actor in living_party_ids(dict(combat)) if actor != "player"
                 and wanted in {actor.casefold(), _s(participant(dict(combat), actor).get("name")).casefold()}), "")


def _left(combat: dict[str, Any], foe_ids: list[str]) -> None:
    """A foe the hero broke away from that does not regain all it lost (a boss) is kept as it was left, less what it
    regains (EV-2)."""
    left = _d(combat.get("left"))
    for foe_id in foe_ids:
        foe = participant(combat, foe_id)
        share = float(raw_recovers if (raw_recovers := foe.get("recovers")) is not None else 1.0)
        if share >= 1.0:
            continue
        hp, most = int(foe.get("hp") or 0), int(foe.get("max_hp") or 0)
        left[_s(foe.get("left_key")) or _s(foe.get("definition_id"))] = min(most, hp + round(share * (most - hp)))
    if left:
        combat["left"] = left


__all__ = ["ATTACKED_REGARD", "FLANK_BONUS", "FOUGHT_BESIDE_REGARD", "FightTurn", "GUARD_BONUS", "MINUTES_PER_TURN",
           "WEAKNESS_DAMAGE", "WITNESS_REGARD", "fight"]
