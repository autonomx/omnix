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
from typing import Any, Literal, Mapping, Sequence

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CombatAdvanced,
    CompanionDied,
    CompanionHpChanged,
    CompanionOrdered,
    ConditionsChanged,
    EcologyAdvanced,
    HpChanged,
    GuardSet,
    PurseChanged,
    PhaseEntered,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import held_abilities, rolls, routines
from app.apps.rpg.rules.ranks import AFFIXES, flee_share, rank_of
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition, instantiate_campaign_creature
from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange
from app.apps.rpg.rules.combat.spoils import beaten, learned, seen, spoils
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
from app.apps.rpg.rules.survival import attribute_modifier, boost
from app.apps.rpg.rules.party.paths import hit_bonus
from app.apps.rpg.rules.combat.tactics import foe_target, guard_of, member_role, member_target
from app.apps.rpg.rules.combat import distance, lost_turns, nerve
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
Action = Literal["attack", "flee", "defend", "ability", "pass", "confront", "sneak", "parley", "pay", "close_in",
                 "charge", "fall_back", "go_quietly", "bribe"]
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
    """The members with the hero: one told to wait elsewhere is not in the fight (party.md, 3)."""
    from app.apps.rpg.rules.party.members import active_members

    return [row for row in active_members(simulation) if _s(row.get("npc_id"))]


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
                "accuracy_bonus": int(row.get("accuracy_bonus") or 0) - hindered, "armor_pierce": 0}
    stats = _d(project_equipment_stats(dict(simulation), actor_id=actor_id).get("stats"))
    # The weapon's row for the wearer's level, or bare hands (gear-and-items.md: no number added to a weapon).
    numbers = {"damage_min": max(1, int(stats.get("damage_min") or 1)), "damage_max": max(1, int(stats.get("damage_max") or 1)),
               "accuracy_bonus": int(stats.get("accuracy_bonus") or 0), "armor_pierce": int(stats.get("armor_pierce") or 0)}
    if actor_id == "player":  # the hero's level, attributes and weapon's skill count, not their gear alone (progression.md)
        harder = sum(amount for _, amount in hero_parts(simulation)["damage"])
        numbers.update(accuracy_bonus=rolls.total(_hero_accuracy_terms(simulation)),
                       damage_min=numbers["damage_min"] + harder, damage_max=numbers["damage_max"] + harder,
                       critical=_skill_effects(simulation, _weapon_skill(simulation)).get("critical", 0))
    elif _s(row.get("side")) == "party":  # a companion fights as their calling does (combat.md), and with their gear
        from app.apps.rpg.rules.party.members import member
        from app.apps.rpg.rules.survival import at_worst

        calling = _calling_numbers(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(actor_id)))
        row_of = member(simulation, actor_id) or {}
        worst = MEMBER_AT_WORST if at_worst(row_of) else 0  # party.md, 4
        levels = (max(1, int(row_of.get("level") or 1)) - 1) // MEMBER_HIT_EVERY  # party.md, 5: as the hero's
        levels += hit_bonus(row_of)  # and their path's hit picks
        numbers.update(accuracy_bonus=numbers["accuracy_bonus"] + calling["accuracy_bonus"] - worst + levels,
                       damage_min=max(numbers["damage_min"], calling["damage_min"]),
                       damage_max=max(numbers["damage_max"], calling["damage_max"]))
    return numbers


def _worn_armor(companion: Mapping[str, Any]) -> int:
    """The armour a member wears (party.md, 5), from their own things; reading it writes nothing."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

    inventory = _d(companion.get("inventory"))
    held = {_s(_d(item).get("item_id")): _d(item) for item in _l(inventory.get("items"))}
    return sum(int(_d(item_equipment(held[_s(item_id)], max(1, int(companion.get("level") or 1)))
                     .get("stats")).get("armor") or 0)
               for item_id in _d(inventory.get("equipment")).values() if _s(item_id) in held)


def _hero_accuracy_terms(simulation: Mapping[str, Any], held: tuple[int, str] = (0, "")) -> list[dict[str, Any]]:
    """The hero's accuracy, term by term (``rules/rolls.py``), as their sheet adds it up (``hero_parts``: what they
    wear, their level, the better of strength and dexterity, their weapon skill), and a running boost or
    what the ``held`` ability gives, whichever is more (never both, edge-reactions-and-sustain.md 4.4)."""
    labels = {"your level": "Level", "strength": "Strength", "dexterity": "Dexterity"}
    skill = _weapon_skill(simulation)
    terms = [rolls.term(labels.get(source) or (skill.replace("_", " ").capitalize() if source == "weapon skill"
                                                 and skill else source), amount)
             for source, amount in hero_parts(simulation)["accuracy"]]
    boosted = boost(simulation, "accuracy")
    if held[0] > boosted:
        return [*terms, rolls.term(held[1], held[0])]
    return [*terms, *([rolls.term("Boost", boosted)] if boosted else [])]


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


MEMBER_HP_PER_LEVEL = 2  # a member's health for each level past their calling's own (party.md, 5)
MEMBER_AT_WORST = 1  # a member with a need at its worst strikes this much less true (party.md, 4)
MEMBER_HIT_EVERY = 3  # a member strikes 1 truer for each this many levels above the first (party.md, 5)


def member_level(hero_level: int) -> int:
    """A member's level: one behind the hero's (party.md, 5), never below the first."""
    return max(1, int(hero_level or 1) - 1)


def member_health(person: Mapping[str, Any], level: int) -> int:
    """A member's most health (party.md, 4): their calling's, and 2 more for each level past the calling's own."""
    numbers = _calling_numbers(person)
    return numbers["hp"] + MEMBER_HP_PER_LEVEL * max(0, int(level or 1) - numbers["level"])


def _level(simulation: Mapping[str, Any]) -> int:
    return max(1, int(_player(simulation).get("level") or 1))


def _modifier(simulation: Mapping[str, Any], attribute: str) -> int:
    """The hero's modifier as play reads it: worn points and effects included (needs.md)."""
    return attribute_modifier(simulation, attribute)


def hero_parts(simulation: Mapping[str, Any]) -> dict[str, list[tuple[str, int]]]:
    """The hero's fighting numbers and where each comes from, as the fight adds them up (gear-and-items.md section 9):
    accuracy and what adds to the weapon's damage on each strike, and the defence, initiative and armour a fight
    starts with. A running boost is not among them: it counts while it runs (``survival.boost``). Parts that add
    nothing are left out."""
    from app.apps.rpg.rules.interactions.gear_properties import combat_of

    pieces = [_d(piece) for piece in _l(project_equipment_stats(dict(simulation), actor_id="player").get("equipped_items"))]

    def worn(key: str) -> list[tuple[str, int]]:
        return [(_s(piece.get("name")), int(_d(piece.get("stats")).get(key) or 0)
                 + int(combat_of(_d(piece.get("bonuses"))).get(key) or 0)) for piece in pieces]

    strength, dexterity = _modifier(simulation, "strength"), _modifier(simulation, "dexterity")
    trained = _skill_effects(simulation, _weapon_skill(simulation))
    level = _level(simulation)
    keener = ("strength", max(0, strength)) if strength >= dexterity else ("dexterity", max(0, dexterity))
    parts = {
        "accuracy": [*worn("accuracy_bonus"), ("your level", (level - 1) // 3), keener, ("weapon skill", trained.get("hit", 0))],
        "damage": [("strength", max(0, strength)), ("weapon skill", trained.get("damage", 0))],
        "defence": [("base", 10), ("dexterity", max(0, dexterity)), ("your level", level // 4),
                    ("skills", growth_tree.total_effect(_skills(simulation), "defense")), *worn("defense_bonus")],
        "initiative": [("base", 1), ("dexterity", max(0, dexterity)), *worn("initiative_bonus")],
        "armour": worn("armor"),
    }
    return {name: [(source, int(amount)) for source, amount in rows if amount] for name, rows in parts.items()}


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
            "name": _s(person.get("name")) or npc_id, "side": side, "max_hp": numbers["hp"],
            "tags": [rank, *(["ranged"] if distance.ranged_foe(person) else [])], **numbers}


person_in_fight = _person_foe  # the wayside rule's strangers in a fight (rules/wayside.py)


def _stances(simulation: Mapping[str, Any], participants: dict[str, dict[str, Any]]) -> None:
    """A companion's standing order in a fight (EV-2): guarding the hero, or the one of the party they were told to
    guard (party.md, 3), takes the blows aimed at them; flanking strikes truer; a foe named for their next blow is
    struck this turn (``strike_at``, one turn)."""
    for companion in _companions(simulation):
        row = participants.get(_s(companion.get("npc_id")))
        if not row:
            continue
        stance = _s(companion.get("stance"))
        if stance == "guard":
            ward = _s(companion.get("guards"))
            row["guards"] = ward if ward and ward in participants and ward != _s(companion.get("npc_id")) else "player"
            row["ordered_guard"] = True  # the order names the ward; their role does not move it (combat.md, part 1)
        elif row.pop("ordered_guard", None):
            row.pop("guards", None)
        row["flanking"] = stance == "flank"
        aimed = _s(companion.get("strike_at"))
        if aimed and _s(_d(participants.get(aimed)).get("side")) == "enemy" and int(_d(participants.get(aimed)).get("hp") or 0) > 0:
            row["strike_at"] = aimed
        else:
            row.pop("strike_at", None)


def _start(simulation: Mapping[str, Any], enemy: dict[str, Any], *, turn_key: str, confronted: bool = False,
           left: Mapping[str, Any] | None = None, others: tuple[dict[str, Any], ...] = (),
           allies: tuple[dict[str, Any], ...] = (), toll: int = 0, surprised: bool = False) -> dict[str, Any]:
    """A fight begins, in its initiative order; a foe that bars the hero's way (``confronted``) waits on them; a boss
    left in an earlier fight comes back as the hero left it, less what it regained (``left``, EV-2). A band comes
    whole (``others`` beside ``enemy``), with those fighting beside the hero (``allies``) and the coin it asks to let
    the hero pass (``toll``, Q-90)."""
    hp, max_hp = _hero_hp(simulation)
    parts = hero_parts(simulation)  # the same sums the hero's sheet shows (gear-and-items.md section 9)
    participants: dict[str, dict[str, Any]] = {"player": {
        "actor_id": "player", "side": "party", "name": "You", "hp": hp, "max_hp": max_hp,
        **{key: sum(amount for _, amount in parts[part])
           for key, part in (("armor", "armour"), ("defense", "defence"), ("initiative_bonus", "initiative"))},
        "status": "active", "status_effects": []}}
    for companion in _companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        maximum = int(companion.get("max_hp") or 16)
        calling = _calling_numbers(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)))
        participants[npc_id] = {
            "actor_id": npc_id, "side": "party", "name": _s(companion.get("name")) or npc_id,
            "hp": int(raw_hp if (raw_hp := companion.get("hp")) is not None else maximum), "max_hp": maximum,
            "armor": max(calling["armor"], _worn_armor(companion)),  # party.md, 5: what the hero handed them
            "defense": calling["defense"], "initiative_bonus": calling["initiative_bonus"],
            "status": "active", "status_effects": [], "member": True}
        if participants[npc_id]["hp"] <= 0:
            participants[npc_id]["status"] = "defeated"  # a companion still down from before sits this one out
    participants[_s(enemy["actor_id"])] = {**enemy, "status_effects": []}
    for row in (*others, *allies):
        participants[_s(row["actor_id"])] = {**row, "status_effects": []}
    _stances(simulation, participants)
    encounter_id = f"enc:{_s(enemy.get('definition_id'))}:{turn_key}"
    order = build_initiative_order(encounter_id=encounter_id, participants=participants)
    # It strikes first in the first round: an ambusher, a swift one, or a hunter on a seeded 1 in 3 (enemies.md, 3
    # and 8); one passing by never does, so the hero may let it pass. The party caught asleep (Q-184): the foes do.
    hunting = _s(enemy.get("context")) == "hunting" and deterministic_roll(
        f"{encounter_id}|hunting", 1, HUNTING_ODDS) == 1
    swift = "swift" in _l(enemy.get("affixes")) and _s(enemy.get("context")) != "passing"
    if surprised:
        order.sort(key=lambda row: _s(participants.get(_s(_d(row).get("actor_id")), {}).get("side")) != "enemy")
    elif _s(enemy.get("behaviour")) == "ambushes" or swift or hunting:
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != _s(enemy["actor_id"]))
    elif confronted:  # it has not struck: the hero chooses first (fight, break away, slip past, talk)
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != "player")
    return {"active": True, "encounter_id": encounter_id, "round": 1, "turn_index": 0,
            "current_actor_id": _s(_d(order[0]).get("actor_id")) if order else "player",
            "initiative_order": order, "participants": participants, "combat_log": [], "source": SOURCE,
            **({"left": dict(left)} if left else {}), **({"toll": toll} if toll > 0 else {})}


def _initiative_dice(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's initiative roll in a fight just begun, as its die shows it, its bonus term by term (dice.md)."""
    row = next((_d(row) for row in _l(combat.get("initiative_order")) if _s(_d(row).get("actor_id")) == "player"), {})
    terms = [rolls.term(source[:1].upper() + source[1:], amount) for source, amount in hero_parts(simulation)["initiative"]]
    return [die("Initiative", int(row.get("roll") or 0), bonus=int(row.get("bonus") or 0),
                terms=terms)] if row.get("roll") else []


# -- the blows ----------------------------------------------------------------------------------------------------------
def _strike(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            actor_id: str, target_id: str, *, kind: str = "attack", causes: Sequence[str] = (),
            cover: int = 0, sharper: int = 0, harder: int = 0, ranged: bool = False) -> dict[str, Any]:
    """One blow, applied to the combat section (and a heavy one's wound to ``conditions``); an ability's blow is
    ``sharper`` (to hit) and ``harder`` (its damage). A ``ranged`` blow by one engaged with a foe is less true
    (combat.md, part 3)."""
    guard = guard_of(combat, target_id)  # the one guard rule, either side (combat.md, part 1)
    if guard and kind in {"attack", "parting_blow"}:
        target_id = guard  # the guard takes the blow aimed at the one guarded
    numbers = _numbers(simulation, combat, actor_id)
    pressed = distance.ENGAGED_SHOT if ranged and distance.engaged_with(combat, actor_id) else 0
    numbers = {**numbers, "accuracy_bonus": numbers["accuracy_bonus"] + sharper + pressed,
               "damage_min": numbers["damage_min"] + harder, "damage_max": numbers["damage_max"] + harder}
    target = participant(combat, target_id)
    causes = _causes(combat, actor_id, target, kind=kind, given=causes)
    rolled_d20 = rolls.d20(combat_seed(combat, kind, actor_id, target_id), causes=causes)
    roll = rolled_d20.natural
    body = [*rolls.condition_terms(conditions.get(actor_id, ())), *rolls.fatigue_terms(simulation, actor_id)]  # Q-80
    penalty = -rolls.total(body)
    terms = [*(_hero_accuracy_terms(simulation, held_abilities.blow_help(simulation, combat, ranged=ranged))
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
        _phase(simulation, combat, target_id)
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


def _advance(combat: dict[str, Any], *, lost: bool = False) -> None:
    """The turn under way is over, taken or ``lost``: what ends with it ends, and the next in the order begins theirs."""
    actor_id = current_actor_id(combat)
    if not lost:
        lost_turns.taken(combat, actor_id)
    if actor_id == "player":
        lost_turns.hero_turn_resolved(combat)
        held_abilities.hero_turn_over(combat)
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
        roll = rolls.d20(combat_seed(combat, "flee", actor_id)).natural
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
    """Whether the fight is over: '' while both sides stand. No foe still fighting: a victory if one fell or
    yielded (combat.md, 2: experience only for the creatures down), else the foes fled."""
    if not living_enemy_ids(combat):
        foes = [_d(row) for row in _d(combat.get("participants")).values() if _s(_d(row).get("side")) == "enemy"]
        if not any(int(row.get("hp") or 0) <= 0 or _s(row.get("status")) == "yielded" for row in foes):
            combat.update(active=False, ended_reason="enemy_fled")
            return "foe_fled"
        combat.update(active=False, ended_reason="enemy_side_defeated")
        return "victory"
    if not living_party_ids(combat):
        combat.update(active=False, ended_reason="party_side_defeated")
        return "defeat"
    return ""


def _until_hero(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]]) -> tuple[list[dict[str, Any]], str]:
    """Everyone whose turn comes before the hero's acts, each striking the first foe standing. A turn the hero has
    lost (stunned) is lost here, as it comes up: the pass goes on to the hero's turn to act, however many join on the
    way, so the player is never asked for an action that would be thrown away."""
    blows: list[dict[str, Any]] = []
    while True:  # it ends: the hero's turn comes round, and no one loses two turns running
        actor_id = current_actor_id(combat)
        if combat.get("active") is not True or not actor_id:
            return blows, ""
        missed = lost_turns.lose(combat, actor_id)
        if actor_id == "player":
            if missed is None:
                return blows, ""
            held_abilities.lose_hold(combat, "stunned")
            blows.append(missed)
            _advance(combat, lost=True)
            continue
        actor = participant(combat, actor_id)
        stunned = missed is not None
        standing = _s(actor.get("status") or "active") == "active" and int(actor.get("hp") or 0) > 0
        role = _role(simulation, actor_id) if standing and _s(actor.get("side")) == "party" else ""
        if _s(actor.get("side")) == "party":  # a member by their role, after their orders (combat.md, part 1)
            actor.pop("guarding", None)
            target_id = member_target(combat, actor_id, role) if standing else ""
            if role == "keeps_back" and target_id and not distance.engaged(combat, actor_id, target_id):
                target_id = ""  # they strike only a foe beside them (combat.md, part 3)
        else:
            target_id = _target_of(combat, actor_id)
            if standing and target_id and _s(actor.get("aim")) != target_id:
                if _s(actor.get("side")) == "enemy" and (actor.get("aim") or target_id != "player"):
                    turned = {"kind": "target", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                              "target_id": target_id}  # "the wolves turn on Ines" (combat.md, the narrator)
                    combat.setdefault("combat_log", []).append(turned)
                    if not stunned:
                        blows.append(turned)
                actor["aim"] = target_id
        if standing and missed is not None:
            blows.append(missed)
        if standing and not stunned and actor.get("breaking"):  # its nerve broke: it tries to flee (combat.md, 2)
            blows.append(nerve.flee(combat, actor_id, unengaged=not distance.engaged_with(combat, actor_id)))
            blows.extend(nerve.tested(combat))
            ended = _settle(combat)
            if ended:
                return blows, ended
        elif standing and not stunned and target_id:
            acted = _behaves(simulation, combat, actor_id) if _s(actor.get("side")) == "enemy" else None
            shoots = role == "ranged" if role else _s(actor.get("side")) == "enemy" and distance.ranged_foe(actor)
            if acted is None and not shoots and not distance.engaged(combat, actor_id, target_id):
                # Reaching its target takes the turn; a foe leaves any other engagement (combat.md, part 3).
                blows.append(distance.engage(combat, actor_id, target_id, only=_s(actor.get("side")) == "enemy"))
            else:
                blows.append(acted or _strike(simulation, combat, conditions, actor_id, target_id, ranged=shoots))
                blows.extend(nerve.tested(combat))  # right after the blow, before the next one acts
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
        _advance(combat, lost=stunned)


def _target_of(combat: dict[str, Any], actor_id: str) -> str:
    """Whom an actor strikes: the first foe standing; a foe beside others turns every other one of them on those
    fighting beside the hero (a caravan's guards are struck too, not the hero alone)."""
    if _s(participant(combat, actor_id).get("side")) == "enemy":
        allies = living_actor_ids(combat, ALLY)
        foes = living_actor_ids(combat, "enemy")
        if allies and actor_id in foes and foes.index(actor_id) % 2 == 1:
            return allies[0]
        return foe_target(combat, actor_id)  # by its tactics, chosen at each of its turns (combat.md, part 1)
    aimed = _s(participant(combat, actor_id).get("strike_at"))
    if aimed and aimed in living_enemy_ids(combat):  # the foe the hero named for this one's blow (party.md, 3)
        return aimed
    return default_target_for_actor(combat, actor_id)


def _role(simulation: Mapping[str, Any], npc_id: str) -> str:
    """A member's role this turn (combat.md, part 1): from their calling and the weapon they hold. Holding a heal
    (support) waits for abilities on the companion path."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment
    from app.apps.rpg.rules.party.members import member

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    numbers = _calling_numbers(person)
    rank = next(name for name, row in _PERSON_NUMBERS.items() if row is numbers)
    inventory = _d(_d(member(simulation, npc_id)).get("inventory"))
    held = {_s(_d(item).get("item_id")): _d(item) for item in _l(inventory.get("items"))}
    weapon = held.get(_s(_d(inventory.get("equipment")).get("weapon")), {})
    tags = {*map(_s, _l(weapon.get("tags"))), *map(_s, _l(item_equipment(weapon).get("tags")))} if weapon else set()
    ranged = "ranged" in tags or bool(set(_s(weapon.get("name")).casefold().split()) & {"bow", "crossbow", "sling"})
    return member_role({**person, "role": person.get("role") or ""}, ranged=ranged, heals=False, numbers_rank=rank)


def _hero_shoots(simulation: Mapping[str, Any], ability: FightEffect | None = None) -> bool:
    """Whether the hero's blow is ranged (combat.md, part 3): an ability's own reach, else the weapon in hand's."""
    if ability is not None and ability.reach:
        return ability.reach == "ranged"
    return distance.ranged_item(distance.hero_weapon(simulation))


def _heros_default(combat: dict[str, Any], *, shoots: bool) -> str:
    """The foe the hero's blow goes to when they name none: one beside them for a melee blow, else the first."""
    beside = distance.engaged_with(combat, "player")
    return beside[0] if beside and not shoots else default_target_for_actor(combat, "player")


def _called(combat: Mapping[str, Any], actor_id: str) -> str:
    row = participant(dict(combat), actor_id)
    name = _s(row.get("name")) or "your foe"
    return name if _s(row.get("kind")) == "person" or name.casefold().startswith("the ") else f"the {name}"


def _out_of_reach(simulation: Mapping[str, Any], combat: dict[str, Any], *, action: str, target_ref: str,
                  shoots: bool, strikes: bool) -> str:
    """Why the hero's move can't be made as the fight stands (combat.md, part 3), in the game's words; "" when it
    can."""
    beside = distance.engaged_with(combat, "player")
    named = _named(combat, target_ref)
    if action == "fall_back":
        return "" if distance.parted(combat) else "No foe stands beside any of you: there is nothing to fall back from."
    if action == "close_in":
        target = named or next((foe for foe in living_enemy_ids(combat) if foe not in beside), "")
        if not target:
            return "You already stand beside every foe here: strike, or use something you carry."
        return f"You already stand beside {_called(combat, target)}: strike it." if target in beside else ""
    if action == "charge":
        return "You can't charge with a weapon that shoots: close in, or shoot." if shoots else ""
    if action not in {"attack", "ability"} or (action == "ability" and not strikes) or shoots:
        return ""
    if not named and not beside:
        return "No foe stands within your reach: close in on one, charge it, or use something you carry."
    if named and named not in beside:
        name = _called(combat, named)
        return f"{name[:1].upper()}{name[1:]} is not within your reach: close in on it, or charge it."
    return ""


def _party_as_it_stands(simulation: Mapping[str, Any], combat: dict[str, Any]) -> dict[str, Any]:
    """The party's health is the party's: what healed or hurt them between blows (a potion) holds in the fight. A
    member who left the party since the last blow (a deed they would not stand, their bond, heartbreak) is out of
    it: they fight no more, for the hero or anyone."""
    hero = participant(combat, "player")
    if hero:
        hero["hp"] = min(int(hero.get("max_hp") or 0) or _hero_hp(simulation)[1], _hero_hp(simulation)[0])
    travelling = {_s(row.get("npc_id")) for row in _companions(simulation)}
    for actor_id, row in _d(combat.get("participants")).items():
        if _d(row).get("member") is True and actor_id not in travelling and _s(_d(row).get("status")) == "active":
            row["status"] = "left"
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
def _carried(simulation: Mapping[str, Any]) -> int:
    """The hero's coin, in copper (the trade rule's reading of the purse)."""
    from app.apps.rpg.rules.economy.trade import purse

    return purse(simulation)


def _copper(purse: Any) -> int:
    purse = _d(purse)
    return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)


MORTAL_DIE = 10
SURVIVES_ON = {"win": 3, "flee": 6, "loss": 6}  # on a d10: a win kills 1 in 5, a flight or a loss 1 in 2 (Q-183)


def _come_round(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
                ended: str, rolls: list[dict[str, Any]]) -> tuple[list[str], list[StateChange]]:
    """The members down when a fight ends (party.md, 4). Where companions can die (Q-183), each first gets the seeded
    ``mortal_wound`` roll, shown as a die: one who fails it dies (``CompanionDied``), and one who lives through a
    flight was left behind and waits at the fight's place. The rest come round at 1 health, ``wounded`` after a win or
    a flight (carried off with the party) and battered after a loss (the defeat's own condition). None after a
    hardcore loss, which ends the campaign. Returns what is told and the deaths and waits, which go after the
    fight's own changes."""
    from app.apps.rpg.rules.party.orders import ORDERS
    from app.apps.rpg.rules.settings import companions_can_die

    if _d(combat.get("defeat")).get("hardcore"):
        return [], []
    lines: list[str] = []
    after: list[StateChange] = []
    mortal = companions_can_die(simulation)
    outcome = "loss" if ended == "defeat" else "flee" if ended == "fled" else "win"
    for companion in _companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        row = participant(combat, npc_id)
        if not row or int(row.get("hp") or 0) > 0:
            continue
        name = _s(companion.get("name")) or npc_id
        if mortal:
            roll = deterministic_roll(combat_seed(combat, "mortal_wound", npc_id), 1, MORTAL_DIE)
            lives = roll >= SURVIVES_ON[outcome]
            rolls.append(die(f"Mortal wound · {name}", roll, against=SURVIVES_ON[outcome], against_label="Lives on",
                             result="success" if lives else "failure", high=MORTAL_DIE))
            if not lives:
                after.append(CompanionDied(npc_id=npc_id, name=name))
                lines.append(f"{name} does not get up again.")
                continue
            if outcome == "flee":
                after.append(CompanionOrdered(npc_id=npc_id, order=ORDERS["stay"], stance="stay",
                                              waiting_at=routines.hero_location(simulation),
                                              since=routines.clock(simulation)))
                lines.append(f"{name} was left behind, alive, and waits here to be found.")
        row.update(hp=1)
        if ended != "defeat":
            rows = conditions.setdefault(npc_id, [])
            if not any(held.get("kind") == WOUNDED for held in rows):
                rows.append({"kind": WOUNDED, "attack_penalty": WOUNDED_PENALTY, "healing_share": 0.5,
                             "rests_left": WOUND_RESTS, "until": "healed", "source": "down", "actor_id": npc_id})
        lines.append(f"{name} comes round, {'battered' if ended == 'defeat' else 'wounded'}.")
    return lines, after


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


def _taken_in(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
              pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], int, list[str]]:
    """Beaten by the watch (crime-and-law.md, 9, Q-252): never the usual defeat, never dead, in hardcore too. The
    hero comes round battered in the cells, sentenced on what the fight's own ``pending`` charges add."""
    from app.apps.rpg.rules.crime.cells import jail

    hero = participant(combat, "player")
    max_hp = max(1, int(hero.get("max_hp") or 20))
    hp = max(1, int(max_hp * DEFEAT_HP_SHARE))
    hero.update(hp=hp, status="active")
    rows = conditions.setdefault("player", [])
    if not any(row.get("kind") == BATTERED for row in rows):
        rows.append(battered("player"))
    combat["defeat"] = {"hardcore": False, "taken_in": True, "hp": hp, "max_hp": max_hp, "battered": ["player"]}
    combat["revived"] = {"actor_id": "player", "hp": hp, "max_hp": max_hp}
    hunters = bool(combat.get("hunters"))
    changes, lines = jail(simulation, _s(combat.get("law")), went_quietly=False, pending=tuple(pending),
                          hunters=hunters)
    return changes, MINUTES_PER_TURN, [f"The {'hunters beat' if hunters else 'watch beats'} you down.", *lines]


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


def _has_rooms(simulation: Mapping[str, Any], site_id: str) -> bool:
    """Whether a site has rooms of its own (a designed lair), rather than being met as one place."""
    entry = _d(_d(_d(_sections.lore_layer_of(simulation)).get("entries")).get(site_id))
    return bool(_l(_d(_d(entry.get("play")).get("site")).get("rooms")))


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
        lairs = _lairs(simulation, kind)
        if here in lairs and not _has_rooms(simulation, here):  # a lair that is a place: met there (section 10)
            return ""
        if ecology.site_of(simulation, here) in lairs or here in lairs:  # a lair of rooms: its last room's (above)
            return f"The {name} is not here. It waits deeper in its lair."
        return f"No {name} is here. It is met in its own lair, or where a quest sends you after it."
    if ecology.lives_at(simulation, definition, here):
        return ""
    if ecology.lives_at(simulation, definition, here, anytime=True):  # out only in its seasons or hours (2.10)
        from app.apps.rpg.foundation.core.seasons import SEASON_ORDER
        from app.apps.rpg.rules.environment.calendar import season_label
        from app.apps.rpg.rules.weather import environment, season_and_daylight

        seasons, _hours = ecology.active_of(definition)
        season, daylight = season_and_daylight(simulation, here)
        calendar = dict(environment(simulation).get("calendar") or {})
        when = ("in " + " and ".join(season_label(row, calendar).lower() for row in SEASON_ORDER if row in seasons)
                if seasons and season not in seasons else "by day" if daylight == "night" else "at night")
        return f"No {name} is about now. It comes out {when}."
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
    if float(enemy.get("recovers") if enemy.get("recovers") is not None else 1.0) >= 1.0:
        out["recovers"] = 0.5  # a boss regains half of what it lost when left, as an authored one does (section 10)
    if not _l(enemy.get("phases")):
        solitary = ecology.group_of(definition) == "solitary"
        out["phases"] = [{"at": 0.5, "defense_bonus": 2} if solitary else {"at": 0.5, "calls_ally": True}]
    if _s(definition.get("entrance")):
        out["entrance"] = _s(definition["entrance"])
    return out


def _named_encounter(simulation: Mapping[str, Any], enemy: Mapping[str, Any], *, turn_key: str) -> dict[str, Any]:
    """The encounter a creature the hero names comes in (enemies.md, 15): the room's own; else, where it lives in the
    wild and is no unique one, one composed then, seeded by the place and the turn, the named creature first; else
    a region's master in its lair that is a plain place, its lair's boss (section 10); else none (a quest's target,
    met alone, as it was)."""
    from app.apps.rpg.rules import ecology
    from app.apps.rpg.rules.exploration import room_encounter

    kind = _s(enemy.get("definition_id"))
    room = room_encounter(simulation)
    if _s(_d(next(iter(_l(room.get("members"))), {})).get("definition_id")) == kind:
        return room
    here = routines.hero_location(simulation)
    definition = _d(campaign_creature_definition(simulation, kind))
    if ecology.is_unique(definition) and here in _lairs(simulation, kind) and not _has_rooms(simulation, here):
        from app.apps.rpg.rules.exploration import master_ending

        return dict(master_ending(simulation, here, kind, definition)["encounter"])  # its lair's boss (section 10)
    if (not routines.is_wild(simulation) or ecology.is_unique(definition)
            or not ecology.lives_at(simulation, definition, here)):
        return {}
    return ecology.compose_encounter(simulation, place=here, purpose="attack", seed_key=turn_key, named=kind) or {}


def fight(simulation: Mapping[str, Any], *, action: Action, target_ref: str = "", turn_key: str = "",
          cover: int = 0, ability: FightEffect | None = None, ability_name: str = "",
          parley: Literal["persuade", "intimidate"] = "persuade", weakness: str = "",
          band: tuple[dict[str, Any], ...] = (), allies: tuple[dict[str, Any], ...] = (),
          toll: int = 0, started_by_them: bool = False, fine: bool = False, surprised: bool = False,
          seen_first: bool = False, on_grid: bool = False,
          encounter: Mapping[str, Any] | None = None, law: str = "", hunters: str = "") -> FightTurn | None:
    """One turn of a fight; ``None`` when the target is neither a creature the world knows nor a person present
    (the older path's).

    ``cover`` is what the target's cover adds to its defence against the hero's blow (the grid's, combat.md);
    ``parley`` is how the hero talks a foe down; ``weakness`` the foe's weakness the hero's attack uses (EV-2); a
    ``defend`` aimed at one of the party (``target_ref``) guards them. A wayside encounter's fight (encounters.md)
    starts with its ``band`` of foes (their rows, as ``person_in_fight`` makes them), those who fight beside the
    hero (``allies``) and the ``toll`` the band asks; ``pay`` pays it before blows are traded.

    A threat that went wrong (real-people.md, 4, Q-137) opens a fight two ways: a person who attacks, confronting the
    hero (``started_by_them``: none of the cost of the hero attacking them, which is the hero's alone), and the place's
    watch, called as a band whose toll is a ``fine`` (paid as a fine, and said so). An arrest (crime-and-law.md, 9) is
    such a band of a ``law``: its fine is paid through the law (``rules/crime/arrest.paid``), the watch is talked down
    only from offences of severity 2 or less, and breaking away or fighting it is ``resisting``, one charge a fight.

    An ``encounter`` a rule composed (a road's, a room's, a hunt's: enemies.md 15) starts the fight with its creature
    and what it is doing, or its people; a creature the hero names comes in the encounter composed for it.

    Distance (combat.md, part 3): a party that saw the foe first (``seen_first``) starts with no one engaged; the
    hero may ``close_in`` on a foe, ``charge`` it, or ``fall_back`` with the party; a melee blow at a foe not beside
    the hero is refused and takes no turn, except on the local map's grid (``on_grid``), which measures reach itself."""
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
    if fighting and action == "pay" and _s(existing.get("law")):  # an arrest's fines (crime-and-law.md, 9)
        from app.apps.rpg.rules.crime.arrest import can_pay

        from app.apps.rpg.rules.crime.law import legal_status

        owed = legal_status(simulation, _s(existing.get("law"))).fine_due  # the live record: all that pay settles
        if not can_pay(simulation, _s(existing.get("law")), owed):
            from app.apps.rpg.rules.economy.trade import coins

            return FightTurn([], [f"The fines come to {coins(owed, simulation)}, more than you can pay here."],
                             refused=True, minutes=0)
    elif fighting and action == "pay" and _carried(simulation) < int(existing.get("toll") or 0):
        from app.apps.rpg.rules.economy.trade import coins

        return FightTurn([], [f"They want {coins(int(existing['toll']), simulation)}, and you carry "
                              f"{coins(_carried(simulation), simulation)}."],
                         refused=True, minutes=0)
    if not fighting and action == "pay":
        return FightTurn([], ["No one here asks a toll."], refused=True, minutes=0)
    if action in {"go_quietly", "bribe"} and not (fighting and _s(existing.get("law"))):
        return FightTurn([], ["There is no arrest here."], refused=True, minutes=0)
    if not fighting and encounter and _l(encounter.get("people")):  # a site's last room's keeper (enemies.md, 4)
        here = routines.hero_location(simulation)
        band = tuple(person_in_fight(f"{here}:keeper-{index + 1}", {"name": _s(_d(row).get("name"))},
                                     rank=_s(_d(row).get("rank"))) for index, row in enumerate(_l(encounter["people"])))
    if not fighting and action == "fall_back":
        return FightTurn([], ["There is no fight to fall back from."], refused=True, minutes=0)
    if not fighting and action in {"close_in", "charge"}:
        action = "attack"  # going for a foe not yet fought opens the fight on it
    shoots = _hero_shoots(simulation, ability if action == "ability" else None)
    if not fighting and band:  # a wayside encounter's band, with those beside the hero (encounters.md)
        room_of = _s(_d(encounter).get("room"))  # a room's own keepers (rules/exploration.rooms_cleared)
        combat = _start(simulation, dict(band[0]), turn_key=turn_key, confronted=action == "confront" and not surprised,
                        others=tuple(dict(row) for row in band[1:]), allies=tuple(dict(row) for row in allies),
                        toll=toll, left=_d(existing.get("left")), surprised=surprised)
        distance.begin(combat, seen_first=seen_first)
        if (fine and toll > 0) or (law and not hunters):
            combat["fine"] = True  # the watch's fine, not a band's toll (a talked-down arrest's half too)
        if law:
            combat["law"] = law  # an arrest: its fine is paid through the law (crime-and-law.md, 9)
        if law and not hunters:  # whether the watch will hear the hero out (small offences), and take their coin
            from app.apps.rpg.rules.crime.arrest import can_pay, talkable

            combat["talkable"] = talkable(simulation, law)
            combat["payable"] = toll > 0 and can_pay(simulation, law, toll)
        if law and hunters:
            combat["hunters"] = hunters  # bounty hunters for the law's open record (crime-and-law.md, 11)
        if room_of:
            combat["room"] = room_of
        report["reason"] = "combat_started"
    elif not fighting:
        if action in {"flee", "defend", "sneak", "parley"}:
            return FightTurn([], [f"There is no fight to {'flee from' if action == 'flee' else 'guard against'}."],
                             refused=True, minutes=0)
        if action == "attack":  # someone who yielded, named after the fight: finished, as asked (Q-182)
            from app.apps.rpg.rules.combat.yielded import finish, yielded

            gave_up = _person(simulation, target_ref)[0]
            if gave_up and gave_up in yielded(simulation):
                changes, lines, minutes = finish(simulation, gave_up, turn_key=turn_key)
                return FightTurn(changes, lines, minutes=minutes, report={"reason": "finished"})
        room_of = _s(_d(encounter).get("room"))  # a room's own encounter (rules/exploration.rooms_cleared)
        enemy = _encounter_foe(simulation, encounter) if encounter else instantiate_campaign_creature(simulation, target_ref)
        refusal = _not_met_here(simulation, enemy) if enemy is not None and not encounter else ""
        if refusal:  # a wolf is met in the forest, not in the guild hall nor on the town's road
            return FightTurn([], [refusal], refused=True, minutes=0)
        if enemy is not None and not encounter:
            named = _named_encounter(simulation, enemy, turn_key=turn_key)
            enemy = (_encounter_foe(simulation, named) if named else None) or enemy
            room_of = _s(_d(named).get("room"))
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
        distance.begin(combat, seen_first=seen_first,
                       opened_on=_s(enemy["actor_id"]) if action in {"attack", "ability"} and not shoots else "")
        if room_of:
            combat["room"] = room_of
        report["reason"] = "combat_started"
        if _s(enemy.get("side")) == "enemy" and _s(enemy.get("kind")) != "person":  # the bestiary (enemies.md, 13b)
            recorded.append(EcologyAdvanced(bestiary={_s(enemy.get("definition_id")): seen(simulation, enemy)}))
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
    rolls: list[dict[str, Any]] = [] if fighting else _initiative_dice(simulation, combat)
    held_abilities.enter(simulation, combat, used=ability_name if action == "ability" else "")
    earlier, ended = _until_hero(simulation, combat, conditions)
    report["earlier_turns"] = earlier
    participant(combat, "player").pop("guarding", None)  # a raised guard lasts until the hero's next turn
    participant(combat, "player").pop("charging", None)  # and so does a charge's opening
    if fighting and not ended and not on_grid:
        out_of_reach = _out_of_reach(simulation, combat, action=action, target_ref=target_ref, shoots=shoots,
                                     strikes=ability is not None and ability.strikes)
        if out_of_reach:  # a blow the hero can't land is refused, and takes no turn (combat.md, part 3)
            return FightTurn([], [out_of_reach], refused=True, minutes=0)
    tried: list[StateChange] = []
    tried_lines: list[str] = []
    paid: list[StateChange] = []
    if action == "confront":
        report["reason"] = "combat_confronted"  # the hero's turn is next: fight, break away, slip past, talk
    elif not ended and action == "pay":  # the band's toll paid: it lets the hero pass (Q-90)
        toll = int(combat.get("toll") or 0)
        short = False
        if _s(combat.get("law")):  # an arrest: the fines paid through the law (crime-and-law.md, 9)
            from app.apps.rpg.rules.crime.arrest import paid as paid_fines

            settled, said = paid_fines(simulation, _s(combat.get("law")))
            paid.extend(settled)
            tried_lines.extend(said)
            from app.apps.rpg.rules.crime.arrest import due_after

            short = due_after(simulation, _s(combat.get("law")), settled) > 0  # the goods fetched less than owed
        elif combat.get("fine") is True:  # the watch's fine (Q-137)
            from app.apps.rpg.foundation.state.coin_book import treasury_of
            from app.apps.rpg.rules.economy.market_trade import market_here, payee

            here = market_here(simulation)  # the watch's town keeps the fine (world-economy.md, 4)
            paid.append(PurseChanged(delta_copper=-toll, reason="fine",
                                     counterparty=payee(simulation, treasury_of(here) if here else "", "sink:fine")))
            from app.apps.rpg.rules.economy.trade import coins

            tried_lines.append(f"You pay the fine of {coins(toll, simulation)}, and the watch lets you go.")
        else:
            from app.apps.rpg.rules.economy.trade import coins

            paid.append(PurseChanged(delta_copper=-toll, reason="toll", counterparty="sink:toll"))  # no treasury yet
            tried_lines.append(f"You pay the toll of {coins(toll, simulation)}, and they let you pass.")
        if short:  # the goods fetched less than the fines: the arrest stands at what is left (crime-and-law.md, 9)
            from app.apps.rpg.rules.crime.arrest import due_after

            combat["toll"] = due_after(simulation, _s(combat.get("law")), paid)
            tried_lines.append("The watch still wants the rest: pay it, or go quietly.")
            report["reason"] = "combat_paid_part"
        else:
            if _s(combat.get("law")):  # the record paid off: the evidence chest comes back too
                from app.apps.rpg.rules.crime.dealings import chest_back

                chest, told = chest_back(simulation, _s(combat.get("law")), paid)
                paid.extend(chest)
                tried_lines.extend(told)
            combat.update(active=False, ended_reason="paid_toll")
            report["reason"] = "combat_paid_toll"
            ended = "paid"
    elif not ended and action == "go_quietly":  # the cells (crime-and-law.md, 10)
        from app.apps.rpg.rules.crime.cells import jail

        went, said = jail(simulation, _s(combat.get("law")), went_quietly=True, hunters=bool(combat.get("hunters")))
        if not went:  # a law with no cells to take the hero to (only an authored world's): nothing to go quietly to
            return FightTurn([], ["There are no cells to take you to. Pay, talk, break away, or fight."],
                             refused=True, minutes=0)
        tried, tried_lines = [*tried, *went], [*tried_lines, *said]
        combat.update(active=False, ended_reason="went_quietly")
        report["reason"] = "combat_went_quietly"
        ended = "went_quietly"
    elif not ended and action == "bribe" and combat.get("hunters"):  # the hunters paid off (crime-and-law.md, 11)
        from app.apps.rpg.rules.crime.hunters import bribe as bribe_hunters

        offered_hunters = bribe_hunters(simulation, _s(combat.get("law")))
        if offered_hunters.refused:
            return FightTurn([], offered_hunters.lines, refused=True, minutes=0)
        tried, tried_lines = [*tried, *offered_hunters.changes], [*tried_lines, *offered_hunters.lines]
        combat.update(active=False, ended_reason="bribed")
        report["reason"] = "combat_bribed"
        ended = "bribed"
    elif not ended and action == "bribe":  # one offence dropped, or bribery added (crime-and-law.md, 9)
        from app.apps.rpg.rules.crime.arrest import due_after
        from app.apps.rpg.rules.crime.bribe import bribe

        law_id = _s(combat.get("law"))
        band_ids = [_s(participant(combat, foe).get("npc_id")) for foe in living_enemy_ids(combat)]
        offered = bribe(simulation, law_id, [npc for npc in band_ids if npc], turn_key=turn_key)
        if offered.refused:
            return FightTurn([], offered.lines, refused=True, minutes=0)
        tried, tried_lines = [*tried, *offered.changes], [*tried_lines, *offered.lines]
        due = due_after(simulation, law_id, offered.changes)
        if due <= 0:
            from app.apps.rpg.rules.crime.dealings import chest_back

            chest, told = chest_back(simulation, law_id, list(offered.changes))
            combat.update(active=False, ended_reason="bribed")
            tried, tried_lines = [*tried, *chest], [*tried_lines, "With nothing more owed, the watch lets you go.", *told]
            report["reason"] = "combat_bribed"
            ended = "bribed"
        else:
            combat["toll"] = due
            report["reason"] = "combat_bribe_offered"
            _advance(combat)
    elif (not ended and action == "sneak" and _s(combat.get("law")) and not combat.get("hunters")
          and not _passing(combat)):  # the watch has the hero: no slipping past an arrest (crime-and-law.md, 9)
        return FightTurn([], ["The watch has its eye on you: there's no slipping past. Pay, go quietly, talk, break "
                              "away, or fight."], refused=True, minutes=0)
    elif not ended and action in {"sneak", "parley"} and not _passing(combat):  # a passing creature is let pass, below
        if action == "parley" and _s(combat.get("law")) and not combat.get("hunters"):  # the watch: small offences
            from app.apps.rpg.rules.crime.arrest import talkable

            if not talkable(simulation, _s(combat.get("law"))):
                return FightTurn([], ["The watch won't be talked out of this. Pay, break away, or fight."],
                                 refused=True, minutes=0)
            if combat.get("warned"):  # one warning an arrest: then half the fine, paid now or the cells
                return FightTurn([], ["You've had your warning. Pay the fine, or go quietly."], refused=True,
                                 minutes=0)
        avoided = _avoid(simulation, combat, kind="sneak" if action == "sneak" else parley, turn_key=turn_key)
        if avoided is None:
            foe = _s(participant(combat, living_enemy_ids(combat)[0]).get("name")) or "your foe"
            return FightTurn([], [f"The {foe} will not be talked to."], refused=True, minutes=0)
        tried, tried_lines, ended, checked = avoided
        warning = ended == "talked_down" and bool(_s(combat.get("law"))) and not combat.get("hunters")
        if warning:  # a warning and half the fines, paid now or the cells: the arrest stands (crime-and-law.md, 9)
            from app.apps.rpg.rules.crime.arrest import due_after, talked_down

            warned, said = talked_down(simulation, _s(combat.get("law")))
            tried, tried_lines = [*tried, *warned], [*tried_lines, *said]
            combat.pop("ended_reason", None)
            combat.update(active=True, warned=True, toll=due_after(simulation, _s(combat.get("law")), warned))
            ended = ""
        rolls.extend(checked)
        report["reason"] = "combat_warned" if warning else f"combat_{ended or action + '_failed'}"
        if not ended and not warning:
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
    elif not ended and action == "close_in":
        beside = distance.engaged_with(combat, "player")
        target_id = _named(combat, target_ref) or next((foe for foe in living_enemy_ids(combat) if foe not in beside), "")
        report.update(reason="combat_closed_in", moved=[distance.engage(combat, "player", target_id)])
        _advance(combat)
    elif not ended and action == "fall_back":  # the party together; each foe beside one strikes as they go
        for foe_id, member_id in distance.parted(combat):
            if int(participant(combat, member_id).get("hp") or 0) > 0:
                report["parting_blows"].append({**_strike(simulation, combat, conditions, foe_id, member_id,
                                                          kind="parting_blow", causes=("parting_blow",)), "parting_blow": True})
        report.update(reason="combat_fell_back", moved=[distance.fall_back(combat)])
        report["hero_after"] = nerve.tested(combat)
        ended = _settle(combat)
        if not ended:
            _advance(combat)
    elif not ended and action == "ability":
        effect = ability or FightEffect()
        target_id = _named(combat, target_ref) or _heros_default(combat, shoots=shoots)
        report.update(ability=ability_name, opening=report.get("reason") == "combat_started")
        combat.setdefault("combat_log", []).append({"kind": "ability", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player", "ability": ability_name})
        if effect.heal:
            hero = participant(combat, "player")
            before = int(hero.get("hp") or 0)
            hero["hp"] = min(int(hero.get("max_hp") or before), before + effect.heal)
            report["healed"] = int(hero["hp"]) - before
        if effect.hinder and target_id:
            participant(combat, target_id)["hindered"] = {"accuracy": effect.hinder, "turns": effect.hinder_turns}
            report["hindered_id"] = target_id
        if effect.strikes and target_id:
            if on_grid and not shoots and not distance.engaged(combat, "player", target_id):
                distance.engage(combat, "player", target_id)  # on the grid, in reach is beside
            report.update(_strike(simulation, combat, conditions, "player", target_id, cover=cover,
                                  sharper=effect.accuracy_bonus, harder=effect.damage_bonus, ranged=shoots))
            rolls.extend(report.pop("dice", ()))
        foe = participant(combat, target_id) if target_id else {}
        weak = [_s(_d(row).get("trigger_tag")) for row in _l(foe.get("vulnerabilities")) if _s(_d(row).get("trigger_tag"))]
        if effect.reveals == "weakness" and weak and _s(foe.get("side")) == "enemy":  # the clue ability (13b)
            tried_lines.append(f"You know this kind of foe: its weakness is {weak[0]}.")
            recorded.append(EcologyAdvanced(bestiary={_s(foe.get("definition_id")): {"learned": weak[0]}}))
        report["reason"] = "combat_ability"
        report["hero_after"] = nerve.tested(combat)
        ended = _settle(combat)
        if not ended:
            _advance(combat)
    elif not ended and action in {"attack", "charge"}:
        target_id = _named(combat, target_ref) or _heros_default(combat, shoots=shoots and action != "charge")
        charged = action == "charge" and not distance.engaged(combat, "player", target_id)
        if charged:  # closing and striking in one: harder, and open to a blow until the hero's next turn
            report["moved"] = [{**distance.engage(combat, "player", target_id), "charge": True}]
            participant(combat, "player")["charging"] = True
        elif on_grid and not shoots and not distance.engaged(combat, "player", target_id):
            distance.engage(combat, "player", target_id)  # on the grid, in reach is beside
        used = _weakness(combat, target_id, weakness)
        weak_effect = _s(used.get("effect")) or "stun" if used else ""
        blow = _strike(simulation, combat, conditions, "player", target_id, cover=cover,
                       harder=(WEAKNESS_DAMAGE if weak_effect == "damage" else 0)
                       + (distance.CHARGE_DAMAGE if charged else 0), ranged=shoots and not charged)
        if used and blow["hit"]:
            report["weakness_struck"] = _s(used.get("trigger_tag"))  # learned, whether or not it fell (13b)
        if used and blow["hit"] and int(participant(combat, target_id).get("hp") or 0) > 0:
            struck = participant(combat, target_id)
            if weak_effect == "morale" and not struck.get("boss"):
                struck["status"] = "fled"  # its nerve breaks: it flees the field
            elif not lost_turns.reel(combat, target_id) and weak_effect == "stun":
                weak_effect = "held"  # it lost a turn to it and has taken none since: not again (Q-638)
            combat.setdefault("combat_log", []).append({"kind": "weakness", "round": int(combat.get("round") or 1),
                                                        "actor_id": "player", "target_id": target_id,
                                                        "weakness": _s(used.get("trigger_tag")), "effect": weak_effect})
            report["weakness"] = {"name": _s(struck.get("name")), "effect": weak_effect,
                                  "weakness": weakness or _s(used.get("trigger_tag"))}
        report.update(blow, reason=report.get("reason") or ("combat_defeat_resolved" if blow["defeated"]
                                                            else "combat_attack_resolved"))
        rolls.extend(report.pop("dice", ()))
        report["hero_after"] = nerve.tested(combat)  # the blow may have tested the foes' nerve (combat.md, 2)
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
        roll = roll_d20(combat_seed(combat, "flee", "player")).natural  # (``rolls`` is this turn's dice here)
        beside = distance.parted(combat)
        terms = [{"label": "Initiative", "value": int(hero.get("initiative_bonus") or 0)},
                 {"label": "No foe beside you", "value": 0 if beside else distance.UNENGAGED_BREAK}]
        total = roll + sum(row["value"] for row in terms)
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
                         result="success" if escaped else "failure", chosen=True, terms=terms))
        if escaped:
            for foe_id, member_id in [] if unpursued else beside:
                if int(participant(combat, "player").get("hp") or 0) <= 0:
                    break
                if int(participant(combat, member_id).get("hp") or 0) <= 0:
                    continue
                report["parting_blows"].append({**_strike(simulation, combat, conditions, foe_id, member_id,
                                                          kind="parting_blow", causes=("parting_blow",)), "parting_blow": True})
            ended = _settle(combat) if not living_party_ids(combat) else "fled"
            if ended == "fled":
                combat.update(active=False, ended_reason="party_fled")
                _left(combat, foe_ids)
        else:
            _advance(combat)
    if not ended:
        later, ended = _until_hero(simulation, combat, conditions)
        report["other_turns"] = later
    from app.apps.rpg.rules.crime.acts import fight_offences

    recorded.extend(fight_offences(simulation, combat, action=action, report=report, turn_key=turn_key,
                                   started_by_them=started_by_them, fighting=fighting))
    changes: list[StateChange] = []
    minutes = MINUTES_PER_TURN
    won: list[str] = []
    after: list[StateChange] = []
    taken_lines: list[str] = []
    if ended == "victory":  # a boss beaten is left no longer
        left = _d(combat.get("left"))
        for row in _d(combat.get("participants")).values():
            left.pop(_s(_d(row).get("definition_id")), None)
            left.pop(_s(_d(row).get("left_key")), None)
        combat["left"] = left
        after, won, drops = spoils(simulation, combat)
        recorded.extend(beaten(simulation, combat, drops))
        # Fought beside them and won (the playtest: a whole campaign together, and Liora's regard moved only when a
        # quest ended).
        after = [*after, *(RegardChanged(npc_id=_s(row.get("npc_id")), name=_s(row.get("name")) or _s(row.get("npc_id")),
                                         delta=FOUGHT_BESIDE_REGARD, reason="fought_beside")
                           for row in _companions(simulation)
                           if int(participant(combat, _s(row.get("npc_id"))).get("hp") or 0) > 0)]
    elif ended == "defeat" and _s(combat.get("law")):  # beaten by the watch: the cells, never dead (Q-252)
        after, minutes, taken_lines = _taken_in(simulation, combat, conditions, recorded)
    elif ended == "defeat":
        after, minutes = _defeat(simulation, combat, conditions)
        minutes = minutes or MINUTES_PER_TURN
    recorded.extend(learned(simulation, combat, log_start, report))
    came_round, mortal = _come_round(simulation, combat, conditions, ended, rolls) if ended else ([], [])
    let_slip = held_abilities.leave(simulation, combat, over=combat.get("active") is not True)
    changes.append(CombatAdvanced(combat_state=combat))
    changes.extend(let_slip)  # the ability the hero held, when this turn of the fight ended it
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
        if _s(companion.get("strike_at")):  # a foe named for their next blow: one turn, now spent (party.md, 3)
            row.pop("strike_at", None) if row else None
            changes.append(CompanionOrdered(npc_id=npc_id, order="strike at", stance="strike"))
    conditions_before = _conditions(simulation)
    changes.extend(ConditionsChanged(actor_id=actor_id, conditions=tuple(rows))
                   for actor_id, rows in conditions.items() if rows != conditions_before.get(actor_id, []))
    changes.extend(after)
    changes.extend(mortal)  # after the members' health: one who died leaves the party last
    changes.extend(regard)
    changes.extend(paid)
    changes.extend(tried)
    practised, practice_lines = _practice(simulation, "attack" if action == "charge" else action, report)
    changes.extend(practised)
    report["combat_state"] = combat
    for entry in map(_d, _l(combat.get("combat_log"))[log_start:]):  # each nerve test, as its die shows it (dice.md)
        if entry.get("kind") == "nerve":
            rolls.append(die(f"Nerve · {_s(participant(combat, _s(entry.get('actor_id'))).get('name')) or 'a foe'}",
                             int(entry.get("roll") or 0), bonus=int(entry.get("bonus") or 0),
                             against=int(entry.get("needed") or 0), against_label="Needed",
                             result="success" if entry.get("held") else "failure"))
    report["rolls"] = rolls
    if action == "pass" and report.get("reason") is None:
        report["reason"] = "combat_turn_passed"
    lines = [*tried_lines, *describe_combat_exchange(report, _sections.world_model_of(simulation)), *held_abilities.told(let_slip), *came_round, *won, *practice_lines, *taken_lines]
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


_WEAKNESS_TOLD = {"stun": "reels", "held": "is ready for it this time", "damage": "is hurt deeply", "morale": "loses its nerve"}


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


__all__ = ["ATTACKED_REGARD", "FOUGHT_BESIDE_REGARD", "FightTurn", "GUARD_BONUS", "MINUTES_PER_TURN",
           "WEAKNESS_DAMAGE", "WITNESS_REGARD", "fight", "hero_parts"]
