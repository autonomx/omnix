"""Who stands in a fight, and the numbers they fight with (docs/rpg/design/combat.md): the hero and their party as the
campaign has them, a person by what they do, and the orders a companion fights under. Pure reads; the fight writes."""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import rolls, routines
from app.apps.rpg.rules.interactions import gear, gear_items
from app.apps.rpg.rules.interactions.gear_properties import combat_of, resists_of
from app.apps.rpg.rules.player import progression, tree as growth_tree
from app.apps.rpg.rules.fight_core import (
    participant,
)
from app.apps.rpg.rules.interactions.equipment_runtime import (
    item_equipment, project_equipment_stats, worn_pieces, worn_snapshots,
)
from app.apps.rpg.rules.survival import at_worst, attribute_modifier, boost
from app.apps.rpg.rules.party.paths import harder_picks, hit_bonus

from app.apps.rpg.rules.combat import distance, habits
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.member_path import powers_held
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.foundation.state.party_book import active_members, member


ALLY = "ally"  # the side of those who fight beside the hero for a turn of the road (encounters.md): never the party
# A person's fighting numbers by what they do (the world rates its creatures, not its people): combat.md.
PERSON_NUMBERS = {
    "fighter": {"level": 3, "hp": 22, "defense": 13, "armor": 1, "damage_min": 2, "damage_max": 6,
                "accuracy_bonus": 3, "initiative_bonus": 1},
    "hardy": {"level": 2, "hp": 16, "defense": 11, "armor": 0, "damage_min": 1, "damage_max": 4,
              "accuracy_bonus": 1, "initiative_bonus": 1},
    "townsfolk": {"level": 1, "hp": 10, "defense": 10, "armor": 0, "damage_min": 1, "damage_max": 3,
                  "accuracy_bonus": 0, "initiative_bonus": 0},
}
# What a member with no better weapon strikes with, in quarters of a common blade at their level (party.md, 5): someone
# of their calling carries something and has learned to use it. Their calling's numbers above stay the least.
BLADE_QUARTERS = {"fighter": 4, "hardy": 3, "townsfolk": 2}
# Whose the numbers of a companion's blow are (``blow_parts``).
BLOW_WEAPON, BLOW_TRAINING, BLOW_BOTH = "weapon", "training", "both"
_FIGHTER_WORDS = {"guard", "soldier", "captain", "knight", "warrior", "mercenary", "sellsword", "watch", "sergeant",
                  "champion", "veteran", "hunter", "ranger", "scout", "bandit", "thug", "enforcer", "duelist",
                  "general", "commander", "warlord", "protector", "gatewarden", "warden", "paladin", "templar"}
_HARDY_WORDS = {"smith", "blacksmith", "porter", "miner", "sailor", "dockhand", "farmer", "woodcutter", "innkeeper",
                "bouncer", "tracker", "guide", "keeper", "sentry"}
# The skill a weapon is fought with: the hero's tree's weapon skill whose words its name has (ability-trees.md).
_WEAPON_SLOTS = frozenset({"weapon", "main hand", "mainhand", "right hand", "primary", "two hands"})


def hero_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.player_state_of(simulation))


def hero_hp(simulation: Mapping[str, Any]) -> tuple[int, int]:
    player = hero_of(simulation)
    pool = _d(_d(player.get("resources")).get("hp"))
    maximum = int(pool.get("max") or player.get("max_hp") or 20)
    return int(raw_current if (raw_current := pool.get("current")) is not None else player.get("hp") or maximum), maximum


def companions(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The members with the hero: one told to wait elsewhere is not in the fight (party.md, 3)."""
    return [row for row in active_members(simulation) if _s(row.get("npc_id"))]


def conditions_of(simulation: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Each party member's lingering conditions, as stored (copies the fight may add to)."""
    party = {"player": [_d(row) for row in _l(hero_of(simulation).get("conditions")) if _d(row)]}
    for companion in companions(simulation):
        party[_s(companion.get("npc_id"))] = [_d(row) for row in _l(companion.get("conditions")) if _d(row)]
    return deepcopy(party)


def numbers_of(simulation: Mapping[str, Any], combat: Mapping[str, Any], actor_id: str) -> dict[str, int]:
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
        numbers.update(accuracy_bonus=rolls.total(hero_accuracy_terms(simulation)),
                       damage_min=numbers["damage_min"] + harder, damage_max=numbers["damage_max"] + harder,
                       critical=_skill_effects(simulation, weapon_skill(simulation)).get("critical", 0))
    elif _s(row.get("side")) == "party":  # a companion fights as their calling does (combat.md), and with their gear
        low, high = member_blow(simulation, actor_id, (numbers["damage_min"], numbers["damage_max"]))
        numbers.update(accuracy_bonus=numbers["accuracy_bonus"] + member_accuracy(simulation, actor_id),
                       damage_min=low, damage_max=high)
    return numbers


def member_blow(simulation: Mapping[str, Any], npc_id: str, weapon: tuple[int, int]) -> tuple[int, int]:
    """The least and the most a companion's blow of four points does with a ``weapon`` of these numbers (party.md, 5): the
    weapon's, or their calling's share of a common blade at their level where that is more, and what their harder-blow
    picks add, each a tenth of that blade's most and at least 1."""
    (low, high), _, harder = blow_parts(simulation, npc_id, weapon)
    return low + harder, high + harder


def blow_parts(simulation: Mapping[str, Any], npc_id: str, weapon: tuple[int, int]) -> tuple[tuple[int, int], str, int]:
    """What ``member_blow`` is made of: the numbers before their picks, whose those are (the weapon's, their training's,
    or the better of each), and what the picks add."""
    row = member(simulation, npc_id) or {}
    rank = calling_rank(world_view(simulation).person(npc_id).row)
    blade = common_blade(simulation, max(1, int(row.get("level") or 1)))
    harder = harder_picks(row) * max(1, blade[1] // 10)
    own = (PERSON_NUMBERS[rank]["damage_min"], PERSON_NUMBERS[rank]["damage_max"])
    trained = (max(own[0], blade[0] * BLADE_QUARTERS[rank] // 4), max(own[1], blade[1] * BLADE_QUARTERS[rank] // 4))
    low, high = max(weapon[0], trained[0]), max(weapon[1], trained[1])
    source = BLOW_WEAPON if (low, high) == tuple(weapon) else BLOW_TRAINING if (low, high) == trained else BLOW_BOTH
    return (low, high), source, harder


def _calling_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, int]:
    return calling_numbers(world_view(simulation).person(npc_id).row)


def member_accuracy(simulation: Mapping[str, Any], npc_id: str) -> int:
    """What a companion is rolled to hit with, whatever they hold: their calling's, their levels' as the hero's
    (party.md, 5), their path's hit picks, less one with a need at its worst (party.md, 4)."""
    return sum(amount for _, amount in member_accuracy_parts(simulation, npc_id))


def member_accuracy_parts(simulation: Mapping[str, Any], npc_id: str) -> list[tuple[str, int]]:
    """What ``member_accuracy`` is made of, each part that counts with its name."""
    row = member(simulation, npc_id) or {}
    parts = [("their calling", _calling_of(simulation, npc_id)["accuracy_bonus"]),
             ("their level", (max(1, int(row.get("level") or 1)) - 1) // MEMBER_HIT_EVERY),
             ("what they have learned", hit_bonus(row)), ("a need at its worst", -MEMBER_AT_WORST if at_worst(row) else 0)]
    return [part for part in parts if part[1]]


def common_blade(simulation: Mapping[str, Any], level: int) -> tuple[int, int]:
    """The least and the most a common blade of the hero's world rolls at a level: what a power with no weapon in it does
    a share of (powers.md, 4)."""
    blade = gear.numbers("blade", level, gear.position("common"), gear_items.band_of(simulation))
    return int(blade["damage_min"]), int(blade["damage_max"])


def member_power_dice(simulation: Mapping[str, Any], npc_id: str) -> tuple[int, int]:
    """A companion's own power's: a common blade's at their level, with nothing of what they hold (powers.md, 8)."""
    return common_blade(simulation, max(1, int((member(simulation, npc_id) or {}).get("level") or 1)))


def in_fight_size(row: Mapping[str, Any]) -> dict[str, Any]:
    """Someone as they join a fight against the party (action-points.md, 3): their health as large as foes are in a
    fight. Done once, as they are made from their definition, which stays as it is; before a boss's kept health is
    read, and never to those who fight beside the hero, nor where the road weighs up two sides."""
    return {**row, "hp": points.for_a_foe(int(row.get("hp") or 1)), "max_hp": points.for_a_foe(int(row.get("max_hp") or 1))}


def blow_price(simulation: Mapping[str, Any], actor_id: str = "player") -> int:
    """What a blow or a shot of the hero's or a companion's costs: their weapon's own, else its kind's; bare hands'
    for a hero with none, and four for a companion whose calling has none."""
    worn = next((snap for _, _, snap in worn_snapshots(simulation, actor_id) if _s(snap.get("kind")) in points.KIND_PRICES), None)
    if worn is None:
        return points.BARE_HANDS if actor_id == "player" else points.FULL
    return points.weapon_price(_s(worn.get("kind")), worn.get("points"))


def taking(simulation: Mapping[str, Any], actor_id: str) -> dict[str, Any]:
    """How one of the party stands to the kinds of harm (``rules/powers/harm``), as part of their row in a fight: halved
    by what they wear (professions.md, 5.3); the hero with augments a machine, to signal alone. {} for nothing."""
    halved = sorted({kind for piece in worn_pieces(simulation, actor_id) for kind in resists_of(_d(piece.get("bonuses")))})
    machine = actor_id == "player" and bool(progression.growth_of(hero_of(simulation))["augments"])
    harm = {**({"machine": True} if machine else {}), **({"resists": halved} if halved else {})}
    return {"harm": harm} if harm else {}


def rearmed(simulation: Mapping[str, Any], combat: dict[str, Any]) -> None:
    """What the hero has in hand has changed: their armour and defence in the fight, worked out again (Q-648)."""
    parts, hero = hero_parts(simulation), participant(combat, "player")
    hero.update({key: sum(amount for _, amount in parts[part]) for key, part in (("armor", "armour"), ("defense", "defence"))})
    hero.pop("harm", None)
    hero.update(taking(simulation, "player"))


def worn_armor(companion: Mapping[str, Any]) -> int:
    """The armour a member wears (party.md, 5), from their own things; reading it writes nothing."""
    inventory = _d(companion.get("inventory"))
    held = {_s(_d(item).get("item_id")): _d(item) for item in _l(inventory.get("items"))}
    return sum(int(_d(item_equipment(held[_s(item_id)], max(1, int(companion.get("level") or 1)))
                     .get("stats")).get("armor") or 0)
               for item_id in _d(inventory.get("equipment")).values() if _s(item_id) in held)


def hero_accuracy_terms(simulation: Mapping[str, Any], held: tuple[int, str] = (0, "")) -> list[dict[str, Any]]:
    """The hero's accuracy, term by term (``rules/rolls.py``), as their sheet adds it up (``hero_parts``: what they
    wear, their level, the better of strength and dexterity, their weapon skill), and a running boost or
    what the ``held`` ability gives, whichever is more (never both, edge-reactions-and-sustain.md 4.4)."""
    labels = {"your level": "Level", "strength": "Strength", "dexterity": "Dexterity"}
    skill = weapon_skill(simulation)
    terms = [rolls.term(labels.get(source) or (skill.replace("_", " ").capitalize() if source == "weapon skill"
                                                 and skill else source), amount)
             for source, amount in hero_parts(simulation)["accuracy"]]
    boosted = boost(simulation, "accuracy")
    if held[0] > boosted:
        return [*terms, rolls.term(held[1], held[0])]
    return [*terms, *([rolls.term("Boost", boosted)] if boosted else [])]


def power_terms(simulation: Mapping[str, Any], rolls_with: str, held: tuple[int, str] = (0, "")) -> list[dict[str, Any]]:
    """What the hero's own power is rolled to hit with (powers.md, 4): their level, the attribute its skill names when it
    helps, that skill's ranks, and a running boost or what the ``held`` ability gives, whichever is more. No weapon."""
    skill = _d(skills_of(simulation).get(rolls_with))
    attribute = _s(skill.get("attribute"))
    boosted = boost(simulation, "accuracy")
    terms = [rolls.term("Level", (_level(simulation) - 1) // 3),
             rolls.term(attribute.capitalize(), max(0, _modifier(simulation, attribute)) if attribute else 0),
             rolls.term(_s(skill.get("name")) or "Skill", growth_tree.hero_effects(skill).get("hit", 0)),
             rolls.term(held[1], held[0]) if held[0] > boosted else rolls.term("Boost", boosted)]
    return [row for row in terms if row["value"]]


def power_dice(simulation: Mapping[str, Any], rolls_with: str) -> tuple[int, int, int]:
    """The least and the most the hero's own power rolls, a common blade's of their world at their level, and what
    their attribute and skill add to it."""
    skill = _d(skills_of(simulation).get(rolls_with))
    attribute = _s(skill.get("attribute"))
    adds = max(0, _modifier(simulation, attribute)) if attribute else 0
    return *common_blade(simulation, _level(simulation)), adds + growth_tree.hero_effects(skill).get("damage", 0)


def skills_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(hero_of(simulation).get("skills"))


def _skill_effects(simulation: Mapping[str, Any], skill: str) -> dict[str, int]:
    """What the hero's ranks in a skill give (ability-trees.md); nothing for no skill."""
    return growth_tree.hero_effects(_d(skills_of(simulation).get(skill))) if skill else {}


def weapon_skill(simulation: Mapping[str, Any]) -> str:
    """The skill the hero's weapon is fought with: their tree's weapon skill whose words its name has, else their best
    weapon skill (bare hands too, as ability-trees.md says), else none (a hero with no weapon skill)."""
    worn = [_d(item) for item in _l(project_equipment_stats(dict(simulation), actor_id="player").get("equipped_items"))
            if _s(_d(item).get("slot")).casefold().replace("_", " ") in _WEAPON_SLOTS]  # not a ring or gloves of focus
    words = {word for item in worn for word in re.findall(r"[a-z]+", _s(item.get("name")).casefold())}
    return growth_tree.weapon_skill(skills_of(simulation), words)


def _member_weapon(member: Mapping[str, Any]) -> dict[str, Any]:
    inventory = _d(member.get("inventory"))
    held = {_s(_d(item).get("item_id")): _d(item) for item in _l(inventory.get("items"))}
    return held.get(_s(_d(inventory.get("equipment")).get("weapon")), {})


def member_shoots(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a member of the party holds a weapon that shoots."""
    return weapon_shoots(_member_weapon(_d(member(simulation, npc_id))))


def weapon_shoots(weapon: Mapping[str, Any]) -> bool:
    """Whether a companion holding it strikes from afar."""
    tags = {*map(_s, _l(weapon.get("tags"))), *map(_s, _l(item_equipment(weapon).get("tags")))} if weapon else set()
    return "ranged" in tags or bool(set(_s(weapon.get("name")).casefold().split()) & {"bow", "crossbow", "sling"})


def calling_rank(person: Mapping[str, Any]) -> str:
    """How someone fights by what they do: a guard as a fighter, a guide as the hardy, anyone else as townsfolk."""
    words = set(_s(f"{person.get('role')} {person.get('name')}").casefold().replace("-", " ").split())
    return "fighter" if words & _FIGHTER_WORDS else "hardy" if words & _HARDY_WORDS else "townsfolk"


def calling_numbers(person: Mapping[str, Any]) -> dict[str, int]:
    """Someone's fighting numbers by what they do."""
    return PERSON_NUMBERS[calling_rank(person)]


MEMBER_HP_PER_LEVEL = 2  # a member's health for each level past their calling's own (party.md, 5)
MEMBER_AT_WORST = 1  # a member with a need at its worst strikes this much less true (party.md, 4)
MEMBER_HIT_EVERY = 3  # a member strikes 1 truer for each this many levels above the first (party.md, 5)


def member_level(hero_level: int) -> int:
    """A member's level: one behind the hero's (party.md, 5), never below the first."""
    return max(1, int(hero_level or 1) - 1)


def member_health(person: Mapping[str, Any], level: int) -> int:
    """A member's most health (party.md, 4): their calling's, and 2 more for each level past the calling's own."""
    numbers = calling_numbers(person)
    return numbers["hp"] + MEMBER_HP_PER_LEVEL * max(0, int(level or 1) - numbers["level"])


def _level(simulation: Mapping[str, Any]) -> int:
    return max(1, int(hero_of(simulation).get("level") or 1))


def _modifier(simulation: Mapping[str, Any], attribute: str) -> int:
    """The hero's modifier as play reads it: worn points and effects included (needs.md)."""
    return attribute_modifier(simulation, attribute)


def hero_parts(simulation: Mapping[str, Any]) -> dict[str, list[tuple[str, int]]]:
    """The hero's fighting numbers and where each comes from, as the fight adds them up (gear-and-items.md section 9):
    accuracy and what adds to the weapon's damage on each strike, and the defence, initiative and armour a fight
    starts with. A running boost is not among them: it counts while it runs (``survival.boost``). Parts that add
    nothing are left out."""
    pieces = [_d(piece) for piece in _l(project_equipment_stats(dict(simulation), actor_id="player").get("equipped_items"))]

    def worn(key: str) -> list[tuple[str, int]]:
        return [(_s(piece.get("name")), int(_d(piece.get("stats")).get(key) or 0)
                 + int(combat_of(_d(piece.get("bonuses"))).get(key) or 0)) for piece in pieces]

    strength, dexterity = _modifier(simulation, "strength"), _modifier(simulation, "dexterity")
    trained = _skill_effects(simulation, weapon_skill(simulation))
    level = _level(simulation)
    keener = ("strength", max(0, strength)) if strength >= dexterity else ("dexterity", max(0, dexterity))
    parts = {
        "accuracy": [*worn("accuracy_bonus"), ("your level", (level - 1) // 3), keener, ("weapon skill", trained.get("hit", 0))],
        "damage": [("strength", max(0, strength)), ("weapon skill", trained.get("damage", 0))],
        "defence": [("base", 10), ("dexterity", max(0, dexterity)), ("your level", level // 4),
                    ("skills", growth_tree.total_effect(skills_of(simulation), "defense")), *worn("defense_bonus")],
        "initiative": [("base", 1), ("dexterity", max(0, dexterity)), *worn("initiative_bonus")],
        "armour": worn("armor"),
    }
    return {name: [(source, int(amount)) for source, amount in rows if amount] for name, rows in parts.items()}


def person_here(simulation: Mapping[str, Any], target_ref: str) -> tuple[str, dict[str, Any]]:
    """The person present the hero means to fight, by id or name: (id, their world record), or ("", {})."""
    people = people_of(simulation)
    here = routines.present_now(simulation)[1]
    wanted = target_ref.casefold().removeprefix("the ").strip()
    for npc_id in here:
        name = _s(_d(people.get(npc_id)).get("name"))
        if npc_id in people and wanted and (wanted == npc_id.casefold() or (name and _names(wanted, name))):
            return npc_id, _d(people[npc_id])
    return "", {}


def known_person(simulation: Mapping[str, Any], target_ref: str) -> str:
    """The name of the world's person ``target_ref`` means, by id or by name, wherever they are; "" when none."""
    people = people_of(simulation)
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


def person_foe(npc_id: str, person: Mapping[str, Any], *, rank: str = "", side: str = "enemy") -> dict[str, Any]:
    """A person in a fight, with the numbers of what they do, or of ``rank`` (a hostile band's, sized to the hero:
    encounters.md); on the foes' side, or beside the hero (``ALLY``)."""
    numbers = PERSON_NUMBERS[rank] if rank in PERSON_NUMBERS else calling_numbers(person)
    rank = next(name for name, row in PERSON_NUMBERS.items() if row is numbers)
    return {"actor_id": npc_id, "enemy_id": npc_id, "npc_id": npc_id, "definition_id": npc_id, "kind": "person",
            "name": _s(person.get("name")) or npc_id, "side": side, "max_hp": numbers["hp"],
            "tags": [rank, *(["ranged"] if distance.ranged_foe(person) else [])], **numbers,
            **habits.of_person(person, foe=side == "enemy"),
            **({"harm": dict(_d(person.get("harm")))} if _d(person.get("harm")) else {}),  # augments, say (powers.md, 4)
            **({"power_user": _s(person.get("power_user"))} if _s(person.get("power_user")) else {})}  # and 7



person_in_fight = person_foe  # the wayside rule's strangers in a fight (rules/wayside.py)


def stances(simulation: Mapping[str, Any], participants: dict[str, dict[str, Any]], *,
            encounter: str = "", on_grid: bool = False) -> None:
    """A companion's standing order in a fight (EV-2): guarding the hero, or the one of the party they were told to
    guard (party.md, 3), takes the blows aimed at them; flanking strikes truer; a foe named for their next blow is
    struck this turn (``strike_at``, one turn); one told to hang back is marked (``holds_back``), and a power they were told to use is used (``power_order``, one turn).
    Whether they have powers at all is marked, for what silences them.

    On the map (``on_grid``, in the fight ``encounter``; fight-tactics.md, 8) one told to flank goes round the foe
    named while that one stands (``goes_round`` is their id), else their own, and has no more by the order itself; one told to hold a square has it as their ``post``, but for the turn they are
    sent at a foe; one called back comes beside the hero, once; and an order to mend, kept until it is carried out,
    lifts the post and the guard."""
    for companion in companions(simulation):
        row = participants.get(_s(companion.get("npc_id")))
        if not row:
            continue
        stance, given = _s(companion.get("stance")), _d(companion.get("power_order"))
        if on_grid and given and _s(given.get("encounter")) not in {"", encounter}:
            given = {}  # an earlier fight's: nobody mends by it here
        mending = on_grid and bool(given) and power_mends(companion, _s(given.get("power")))
        if stance == "guard" and not mending:
            ward = _s(companion.get("guards"))
            row["guards"] = ward if ward and ward in participants and ward != _s(companion.get("npc_id")) else "player"
            row["ordered_guard"] = True  # the order names the ward; their role does not move it (combat.md, part 1)
        elif row.pop("ordered_guard", None) or stance == "back":
            row.pop("guards", None)
        row["flanking"] = stance == "flank" and not on_grid
        aimed = _s(companion.get("strike_at"))
        if aimed and _s(_d(participants.get(aimed)).get("side")) == "enemy" and int(_d(participants.get(aimed)).get("hp") or 0) > 0:
            row["strike_at"] = aimed
        else:
            row.pop("strike_at", None)
        held, called, flanks = _d(companion.get("hold_at")), _d(companion.get("comes")), _d(companion.get("flanks"))
        named = _s(flanks.get("foe")) if _s(flanks.get("encounter")) == encounter else ""
        named = named if distance.in_the_fight(_d(participants.get(named))) else ""
        post = held.get("cell") if on_grid and not mending and "strike_at" not in row and _s(held.get("encounter")) == encounter else None
        back = int(called.get("round") or 0) if on_grid and _s(called.get("encounter")) == encounter else 0
        reach = distance.melee_reach(_member_weapon(companion))  # a polearm's is two squares (section 9)
        for key, value in (("power_order", given), ("has_powers", bool(powers_held(companion))),
                           ("holds_back", stance == "back"),
                           ("reach", reach if reach > distance.REACH else 0),
                           ("goes_round", on_grid and stance == "flank" and (named or True)), ("post", list(post) if post else None),
                           ("comes_back", back if back != int(row.get("came") or 0) else 0)):
            if value:
                row[key] = value
            else:
                row.pop(key, None)


def power_mends(companion: Mapping[str, Any], ability_id: str) -> bool:
    """Whether a power of a member's is one that mends, and strikes nobody."""
    from app.apps.rpg.rules import ability_use

    ability = next((row for row in powers_held(companion) if _s(_d(row).get("ability_id")) == ability_id), None)
    effect = ability_use.in_fight(ability) if ability else None
    return effect is not None and not (effect.power is not None and (effect.strikes or effect.aimed)) and bool(
        effect.heal or effect.clears)


__all__ = [
    "ALLY", "BLOW_BOTH", "blow_parts", "BLOW_TRAINING", "BLOW_WEAPON", "calling_numbers", "calling_rank",
    "common_blade", "companions", "conditions_of", "hero_accuracy_terms", "hero_hp", "hero_of", "hero_parts",
    "known_person", "member_accuracy", "member_accuracy_parts", "MEMBER_AT_WORST", "member_blow", "member_health",
    "MEMBER_HIT_EVERY", "MEMBER_HP_PER_LEVEL", "member_level", "member_power_dice", "member_shoots", "numbers_of",
    "person_foe", "person_here", "person_in_fight", "PERSON_NUMBERS", "power_mends", "rearmed", "skills_of", "stances",
    "weapon_skill", "worn_armor",
]
