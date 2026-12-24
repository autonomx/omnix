"""A hero's growth tree (docs/rpg/design/ability-trees.md): a world's paths, skills and abilities, checked against
one vocabulary every genre shares, and what the hero's ranks and abilities do.

A world says in its own words what the engine needs (its skills, their ranks' effects, its abilities, its augments,
its pools' names, who installs and who retrains), and every piece maps to a role the rules understand: a skill is a
``weapon`` (with the words of the weapons it covers), ``defense``, a ``check`` (the kinds of checks it covers) or
``power`` (the world's second pool). A rank's effects come from ``RANK_EFFECTS``, an ability's operations from
``EFFECT_OPS``, and every number is held to a budget. The model proposes a tree; ``checked_tree`` decides.

Pure: nothing here reads a clock or a store. The power pool is stored as the hero's ``mana`` resource (its world
names it: RAM, Mana, Nerve).
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat import afflictions
from app.apps.rpg.rules.combat.points import ABILITY_LEAST, AUGMENT_MOST, PRICE_MOST, QUICKENED_MOST
from app.apps.rpg.rules.powers import contract

# -- the vocabulary ----------------------------------------------------------------------------------------------------
CAPABILITIES = ("combat", "recon", "influence", "technical", "survival", "knowledge", "support", "custom")
POWER_SOURCES = ("mundane", "martial", "magic", "technology", "psionic", "divine", "occult", "mutation", "mythic",
                 "social_power", "scrap", "custom")
DIMENSIONS = ("resources", "information", "relationships", "access", "environment", "position", "narrative", "economy",
              "world")
A_TURN_MOST = 3  # what an ability's ``a_turn`` may say: how often a turn holds it
KINDS = ("active", "passive", "narrative_trait")
PURPOSES = ("damage", "defense", "healing", "information_gathering", "mobility", "social_manipulation", "access_bypass",
            "crafting", "resource_generation", "control", "escape", "summoning", "world_influence",
            "quest_progression", "economic_advantage", "relationship_building", "survival", "utility")
EFFECT_OPS = ("resource_delta", "modify_next_check", "apply_status", "clear_status", "reveal_clue",
              "unlock_dialogue_option", "unlock_travel_option", "unlock_scene_affordance", "modify_relationship",
              "modify_reputation", "modify_faction_alert", "modify_price_modifier", "apply_scene_status", "create_hazard",
              "clear_hazard", "change_location_state", "add_world_rumor", "advance_quest_signal", "complete_objective",
              "grant_temp_affordance", "quicken")
# What a new tree may write (powers.md, 6; Q-761): the operations a rule keeps. A tree adopted before keeps the others,
# told only.
AUTHORED_OPS = ("resource_delta", "modify_next_check", "apply_status", "clear_status", "reveal_clue", "unlock_travel_option",
                "unlock_scene_affordance", "quicken")
COST_RESOURCES = ("stamina", "mana")  # an ability is paid in stamina or the world's power ("power" is read as mana)
SKILL_ROLES = ("weapon", "defense", "check", "power")
CHECK_KINDS = ("persuade", "intimidate", "deceive", "haggle", "sneak", "climb", "pick_lock", "recall_lore", "search",
               "notice", "steal", "medicine", "handle")
# A check kind a world's skills may not list, and the kind whose skill covers it (crime-and-law.md, 7, Q-257: stealing
# is under the stealth skill; handling beasts under the one that notices, living-nature.md, 5.2).
CHECK_COVERED_BY = {"steal": "sneak", "handle": "notice"}
# What an ability's ``modify_next_check`` counts on, by the name its author writes (edge-reactions-and-sustain.md, 4.2):
# the kinds of checks, or the blows below. An author's tree may hold no other name; one already installed plays on
# (``counts_on``).
FOE_BLOW, MELEE_BLOW, RANGED_BLOW = "foe_blow", "melee_blow", "ranged_blow"
EFFECT_CHECKS: dict[str, tuple[str, ...]] = {
    "enemy_attack": (FOE_BLOW,),  # the blows of the foe it is aimed at: its amount is negative, every other's positive
    "melee_attack": (MELEE_BLOW,), "ranged_attack": (RANGED_BLOW,), "attack": (MELEE_BLOW, RANGED_BLOW),
    **{kind: (kind,) for kind in CHECK_KINDS},
    "sneak": ("sneak", "steal"), "stealth": ("sneak", "steal"),  # as the stealth skill covers stealing (Q-257)
    "check": CHECK_KINDS,
}


def counts_on(check: str) -> tuple[str, ...]:
    """What ``modify_next_check`` on this name counts on at play. A tree installed before the names were a closed set
    keeps what its words did then: any ``enemy...`` the foe's blows, any other ``...attack...`` the hero's."""
    if check in EFFECT_CHECKS:
        return EFFECT_CHECKS[check]
    return (FOE_BLOW,) if check.startswith("enemy") else (MELEE_BLOW, RANGED_BLOW) if "attack" in check else ()


# A rank's effects: each amount within (least, most) at one rank, and the most all five ranks may add up to.
RANK_EFFECTS: dict[str, tuple[int, int, int]] = {
    "hit": (1, 2, 5),        # to hit with the skill's weapons
    "damage": (1, 2, 5),     # damage with them
    "critical": (1, 1, 2),   # the critical range widens by one (a natural 19 is a critical)
    "defense": (1, 2, 5),    # the hero's defense
    "check": (1, 2, 6),      # the skill's checks
    "pool": (2, 10, 30),     # the skill's pool's maximum (its ``pool``: stamina or power)
    "cost": (1, 5, 8),       # what the abilities that need the skill cost, less
    "cooldown": (1, 1, 2),   # their cooldown, shorter
    "action": (0, 0, 0),     # an action opened, in the world's words: told to the narrator, no number
}
EFFECT_WORDS = {"hit": "to hit", "damage": "damage", "critical": "critical range", "defense": "defense",
                "check": "to its checks", "pool": "maximum", "cost": "off its abilities' cost",
                "cooldown": "turn off its abilities' cooldown"}

RANK_MAX = 5
POINTS_PER_LEVEL = 2
POINT_COST = {"skill": 1, "ability": 2, "capstone": 3, "attribute": 1}
CAPSTONE_TIER = 4
TIER_LEVEL = {1: 1, 2: 3, 3: 6, 4: 9}  # the least level an ability of each tier may ask
TIER_OF_TWO_POINTS = 3  # the least tier whose ``quicken`` gives two points (action-points.md, 2)
TIER_RANK = {1: 1, 2: 2, 3: 3, 4: 4}  # the rank of its skill a tier asks, when it hangs off a skill
PATHS_ALLOWED = (3, 4)
SKILLS_PER_PATH = (2, 4)
ABILITIES_PER_PATH = (3, 14)
AUGMENTS_ALLOWED = (0, 6)
BASE_AUGMENT_CAPACITY = 3  # + the hero's constitution modifier, unless the world sets its own
RESPEC_PRICE = 20  # copper, x points refunded x the hero's level, unless the world sets its own
INSTALL_PRICE_SHARE = 2  # an install costs the augment's value / 2, unless the world sets its own price
PRACTICE_PER_RANK = 50  # practice for rank n + 1 fills at 50 x (n + 1)
ATTRIBUTES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")

_ID = re.compile(r"^[a-z][a-z0-9_]{1,47}$")


def practice_needed(rank: int) -> int:
    """Practice that unlocks the rank after ``rank``."""
    return PRACTICE_PER_RANK * (max(0, int(rank)) + 1)


def is_id(text: str) -> bool:
    return bool(_ID.match(text))


def slug(text: Any) -> str:
    """An id from a name: lower case, words joined by underscores."""
    return "_".join(re.findall(r"[a-z0-9]+", _s(text).casefold()))[:48]


# -- reading a tree ----------------------------------------------------------------------------------------------------
def skills(tree: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("skill_id")): _d(row) for row in _l(tree.get("skills")) if _s(_d(row).get("skill_id"))}


def abilities(tree: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("ability_id")): _d(row) for row in _l(tree.get("abilities"))
            if _s(_d(row).get("ability_id"))}


def paths(tree: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(tree.get("paths")) if _s(_d(row).get("path_id"))]


def augments(tree: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("augment_id")): _d(row) for row in _l(tree.get("augments"))
            if _s(_d(row).get("augment_id"))}


def is_growth_tree(tree: Any) -> bool:
    """Whether ``tree`` is a growth tree (version 2: paths, ranked skills), not the old generic catalog's."""
    return isinstance(tree, Mapping) and int(tree.get("version") or 0) >= 2 and bool(_l(tree.get("paths")))


def pool_label(tree: Mapping[str, Any], pool: str) -> str:
    """The world's name for a pool ("stamina" or "power"; the power pool is stored as mana)."""
    key = "power" if pool in {"power", "mana"} else pool
    return _s(_d(_d(tree.get("pools")).get(key)).get("label")) or ("Stamina" if key == "stamina" else "Power")


def is_capstone(ability: Mapping[str, Any]) -> bool:
    return int(ability.get("tier") or 1) >= CAPSTONE_TIER


def ability_cost(ability: Mapping[str, Any]) -> int:
    return POINT_COST["capstone" if is_capstone(ability) else "ability"]


def rank_effects(skill: Mapping[str, Any], rank: int) -> dict[str, int]:
    """What a skill's ranks up to ``rank`` add up to, by effect (``action`` counts the actions opened)."""
    totals: dict[str, int] = {}
    for row in _l(skill.get("ranks")):
        row = _d(row)
        if int(row.get("rank") or 0) > rank:
            continue
        for effect in map(_d, _l(row.get("effects"))):
            name = _s(effect.get("effect"))
            if name in RANK_EFFECTS:
                totals[name] = totals.get(name, 0) + (1 if name == "action" else int(effect.get("amount") or 0))
    return totals


def rank_summary(skill: Mapping[str, Any], rank: int, tree: Mapping[str, Any] | None = None) -> str:
    """One rank's effects in words: "+1 to hit, +2 damage"."""
    row = next((_d(item) for item in _l(skill.get("ranks")) if int(_d(item).get("rank") or 0) == rank), {})
    parts = []
    for effect in map(_d, _l(row.get("effects"))):
        name, amount = _s(effect.get("effect")), int(effect.get("amount") or 0)
        if name == "action":
            parts.append(_s(effect.get("text")) or "a new action")
        elif name == "critical":
            parts.append(f"a natural {20 - amount} is a critical" if amount == 1 else f"critical range +{amount}")
        elif name == "pool":
            label = pool_label(tree or {}, _s(skill.get("pool")) or "stamina")
            parts.append(f"+{amount} {label} maximum")
        elif name in EFFECT_WORDS:
            parts.append(f"+{amount} {EFFECT_WORDS[name]}" if name != "cooldown" else f"-{amount} {EFFECT_WORDS[name]}")
    return ", ".join(parts) or _s(row.get("summary"))


# -- the hero's skills, as the rules read them -------------------------------------------------------------------------
def hero_rank(row: Mapping[str, Any]) -> int:
    return max(0, min(RANK_MAX, int(row.get("level") or 0)))


def hero_effects(row: Mapping[str, Any]) -> dict[str, int]:
    """What one of the hero's skills does at their rank."""
    return rank_effects(row, hero_rank(row))


def weapon_skill(skills_held: Mapping[str, Any], weapon_words: set[str]) -> str:
    """The hero's skill for the weapon whose name has ``weapon_words``: the ``weapon`` skill whose words match it,
    else their best ``weapon`` skill, else none ("")."""
    weapons = [(skill_id, _d(row)) for skill_id, row in skills_held.items() if _s(_d(row).get("role")) == "weapon"]
    matched = [(skill_id, row) for skill_id, row in weapons
               if weapon_words & {_s(word).casefold() for word in _l(row.get("words"))}]
    pool = sorted(matched or weapons, key=lambda pair: pair[0])  # the highest rank; on a tie, the first by id
    best = max(pool, key=lambda pair: hero_rank(pair[1]), default=None)
    return best[0] if best else ""


def check_skill(skills_held: Mapping[str, Any], kind: str) -> str:
    """The hero's skill for a kind of check: the best-ranked ``check`` skill that covers it, else none ("")."""
    covering = [(skill_id, _d(row)) for skill_id, row in skills_held.items()
                if _s(_d(row).get("role")) == "check" and kind in {_s(item) for item in _l(_d(row).get("checks"))}]
    if not covering and kind in CHECK_COVERED_BY:
        return check_skill(skills_held, CHECK_COVERED_BY[kind])
    best = max(sorted(covering, key=lambda pair: pair[0]), key=lambda pair: hero_rank(pair[1]), default=None)
    return best[0] if best else ""


def total_effect(skills_held: Mapping[str, Any], effect: str) -> int:
    """An effect summed over all the hero's skills (defense, say, whatever skill gives it)."""
    return sum(hero_effects(_d(row)).get(effect, 0) for row in skills_held.values())


# -- the check ---------------------------------------------------------------------------------------------------------
def _number(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _words(value: Any) -> list[str]:
    """Lower-case words from a list, or from one string of them separated by commas: asked for "the words for who
    retrains a hero", a model answers "Oath-Warden" as often as ["oath-warden"]."""
    items = value.split(",") if isinstance(value, str) else _l(value)
    return [word for word in (_s(item).casefold().strip() for item in items) if word]


def _check_skill_row(row: Mapping[str, Any], errors: list[str], has_power: bool) -> None:
    skill_id, role = _s(row.get("skill_id")), _s(row.get("role"))
    where = f"skill {skill_id or '?'}"
    if not _ID.match(skill_id):
        errors.append(f"{where}: skill_id must be lower_snake_case")
    if not _s(row.get("name")):
        errors.append(f"{where}: missing name")
    if role not in SKILL_ROLES:
        errors.append(f"{where}: role must be one of {', '.join(SKILL_ROLES)}")
    if role == "weapon" and not _words(row.get("words")):
        errors.append(f"{where}: a weapon skill lists the weapon words it covers, under words")
    if role == "check":
        checks = [_s(item) for item in _l(row.get("checks"))]
        if not checks or any(kind not in CHECK_KINDS for kind in checks):
            errors.append(f"{where}: a check skill lists checks from {', '.join(CHECK_KINDS)}")
    ranks = [_d(item) for item in _l(row.get("ranks"))]
    if role == "power" and not has_power and _s(row.get("pool")) in {"", "power"} and any(
            _s(_d(effect).get("effect")) == "pool" for rank in ranks for effect in _l(rank.get("effects"))):
        errors.append(f"{where}: its ranks enlarge the world's power pool, and the world has none")
    if row.get("attribute") is not None and (role != "power" or _s(row.get("attribute")) not in ATTRIBUTES):
        errors.append(f"{where}: attribute is a power skill's, one of {', '.join(ATTRIBUTES)}")
    if sorted(_number(item.get("rank")) or 0 for item in ranks) != list(range(1, RANK_MAX + 1)):
        errors.append(f"{where}: ranks 1 to {RANK_MAX}, each once")
    totals: dict[str, int] = {}
    for rank_row in ranks:
        effects = [_d(item) for item in _l(rank_row.get("effects"))]
        if not 1 <= len(effects) <= 2:
            errors.append(f"{where} rank {rank_row.get('rank')}: one or two effects")
        for effect in effects:
            name, amount = _s(effect.get("effect")), _number(effect.get("amount"))
            if name not in RANK_EFFECTS:
                errors.append(f"{where} rank {rank_row.get('rank')}: effect must be one of {', '.join(RANK_EFFECTS)}")
                continue
            least, most, _ = RANK_EFFECTS[name]
            if name == "action":
                if not _s(effect.get("text")):
                    errors.append(f"{where} rank {rank_row.get('rank')}: an action says what it opens (text)")
                continue
            if amount is None or not least <= amount <= most:
                errors.append(f"{where} rank {rank_row.get('rank')}: {name} amount from {least} to {most}")
                continue
            if name in {"hit", "damage"} and role not in {"weapon", "power"}:
                errors.append(f"{where}: {name} is a weapon or a power skill's effect")
            if name == "critical" and role != "weapon":
                errors.append(f"{where}: critical is a weapon skill's effect")
            if name == "check" and role != "check":
                errors.append(f"{where}: check is a check skill's effect")
            if name == "pool" and _s(row.get("pool")) not in {"stamina", "power"}:
                errors.append(f"{where}: a pool effect needs the skill's own pool, under pool (stamina or power)")
            totals[name] = totals.get(name, 0) + amount
    for name, total in totals.items():
        if total > RANK_EFFECTS[name][2]:
            errors.append(f"{where}: {name} adds up to {total} over five ranks, more than {RANK_EFFECTS[name][2]}")


def _effect_budget(tier: int) -> dict[str, int]:
    return {"hp": 10 + 6 * tier, "check": 1 + tier, "restore": 8 + 6 * tier, "cost": 10 + 8 * tier,
            "quicken": 1 if tier < TIER_OF_TWO_POINTS else QUICKENED_MOST}


def _check_ability_row(row: Mapping[str, Any], tree_skills: Mapping[str, Mapping[str, Any]],
                       path_skills: Mapping[str, set[str]], known: Mapping[str, Mapping[str, Any]],
                       augment_ids: set[str], errors: list[str]) -> None:
    ability_id = _s(row.get("ability_id"))
    where = f"ability {ability_id or '?'}"
    if not _ID.match(ability_id):
        errors.append(f"{where}: ability_id must be lower_snake_case")
    for field in ("name", "description"):
        if not _s(row.get(field)):
            errors.append(f"{where}: missing {field}")
    kind, tier, level = _s(row.get("kind")) or "active", _number(row.get("tier")), _number(row.get("level_required"))
    path_id = _s(row.get("path_id"))
    if kind not in KINDS:
        errors.append(f"{where}: kind must be one of {', '.join(KINDS)}")
    if path_id not in path_skills:
        errors.append(f"{where}: path_id must name one of the tree's paths")
    if tier is None or tier not in TIER_LEVEL:
        errors.append(f"{where}: tier 1 to {CAPSTONE_TIER}")
        return
    if level is None or level < TIER_LEVEL[tier] or level > 30:
        errors.append(f"{where}: a tier {tier} ability needs level_required of at least {TIER_LEVEL[tier]}")
    if _s(row.get("purpose")) not in PURPOSES:
        errors.append(f"{where}: purpose must be one of {', '.join(PURPOSES)}")
    needs = _d(row.get("requires_skill"))
    skill_id, rank = _s(needs.get("skill_id")), _number(needs.get("rank"))
    parents = [_s(item) for item in _l(row.get("prerequisites"))]
    if needs:
        if skill_id not in tree_skills:
            errors.append(f"{where}: requires_skill names a skill the tree does not have")
        elif path_id in path_skills and skill_id not in path_skills[path_id]:
            errors.append(f"{where}: requires_skill must be a skill of its own path")
        if rank is None or not 1 <= rank <= RANK_MAX:
            errors.append(f"{where}: requires_skill rank 1 to {RANK_MAX}")
    for parent in parents:
        if parent == ability_id or parent not in known:
            errors.append(f"{where}: prerequisite {parent} is not another ability of the tree")
        elif _s(known[parent].get("path_id")) != path_id:
            errors.append(f"{where}: prerequisite {parent} is on another path")
        elif (_number(known[parent].get("tier")) or 1) >= tier:
            errors.append(f"{where}: prerequisite {parent} must be of a lower tier")
    anchored_rank = rank or 0
    if tier == CAPSTONE_TIER and anchored_rank < TIER_RANK[CAPSTONE_TIER]:
        errors.append(f"{where}: a capstone needs rank {TIER_RANK[CAPSTONE_TIER]} in a skill of its path")
    elif 1 < tier < CAPSTONE_TIER and anchored_rank < TIER_RANK[tier] and not parents:
        errors.append(f"{where}: a tier {tier} ability needs rank {TIER_RANK[tier]} in a skill or a lower-tier parent")
    augment = _s(row.get("requires_augment"))
    if augment and augment not in augment_ids:
        errors.append(f"{where}: requires_augment names an augment the tree does not have")
    budget = _effect_budget(tier)
    ops = [_d(item) for item in _l(row.get("effect_ops"))]
    struck = contract.is_power(row) and contract.strikes(row)  # its blow is its effect, whatever else is written on it
    placed = row.get("leaves") or row.get("pushes")  # so is what it puts on the ground, and its push (fight-tactics.md, 13)
    if kind == "active" and not ops and not struck and not placed and not contract.working_of(row)[0]:
        errors.append(f"{where}: an active ability has effect_ops")
    if kind != "active" and placed:
        errors.append(f"{where}: only an active ability leaves something or pushes")
    if kind != "active" and not ops and not _s(row.get("keeps")) and not (
            _l(row.get("hooks")) or _l(row.get("influence_tags"))):
        errors.append(f"{where}: a passive ability or trait has keeps, hooks or influence_tags")
    for op in ops:
        name, amount = _s(op.get("op")), _number(op.get("amount"))
        if name not in EFFECT_OPS:
            errors.append(f"{where}: op must be one of {', '.join(EFFECT_OPS)}")
        if _s(op.get("dimension")) not in DIMENSIONS:
            errors.append(f"{where}: an op's dimension must be one of {', '.join(DIMENSIONS)}")
        if name == "resource_delta":
            resource = _s(op.get("resource"))
            if resource not in {"hp", "stamina", "mana"}:
                errors.append(f"{where}: resource_delta's resource is hp, stamina or power")
            limit = budget["hp"] if resource == "hp" and _s(op.get("target")) in {"target", "enemy"} else budget["restore"]
            plain_blow = struck and amount == 0 and resource == "hp"
            if not plain_blow and (amount is None or amount == 0 or abs(amount) > limit):
                errors.append(f"{where}: a tier {tier} resource_delta amount is from 1 to {limit} (signed)")
        if name == "modify_next_check" and (amount is None or abs(amount) > budget["check"] or amount == 0):
            errors.append(f"{where}: a tier {tier} modify_next_check amount is from 1 to {budget['check']} (signed)")
        if name == "quicken" and not 1 <= (amount or 0) <= budget["quicken"]:
            errors.append(f"{where}: a tier {tier} quicken amount is {budget['quicken'] if budget['quicken'] == 1 else '1 or 2'}")
        duration = op.get("duration_turns")
        if duration is not None and (_number(duration) is None or not 1 <= duration <= 6):
            errors.append(f"{where}: duration_turns from 1 to 6")
    cost = _d(row.get("resource_cost"))
    for resource, amount in cost.items():
        if resource not in COST_RESOURCES:
            errors.append(f"{where}: resource_cost is paid in stamina or power")
        elif _number(amount) is None or not 0 <= amount <= budget["cost"]:
            errors.append(f"{where}: a tier {tier} cost is from 0 to {budget['cost']}")
    if row.get("points") is not None and not ABILITY_LEAST <= (_number(row.get("points")) or 0) <= PRICE_MOST:
        errors.append(f"{where}: points from {ABILITY_LEAST} to {PRICE_MOST}")
    if row.get("a_turn") is not None and not 1 <= (_number(row.get("a_turn")) or 0) <= A_TURN_MOST:
        errors.append(f"{where}: a_turn from 1 to {A_TURN_MOST}")
    cooldown = _number(row.get("cooldown_turns"))
    if cooldown is None or not 0 <= cooldown <= 6:
        errors.append(f"{where}: cooldown_turns from 0 to 6")


def effect_check_errors(tree: Mapping[str, Any]) -> list[str]:
    """What an author may not write because no rule would keep it: effects on a passive ability, and in
    ``modify_next_check`` a name no rule reads or an amount that works against the hero. A world installed with one plays on (``playable_errors``): the effect is only told."""
    errors: list[str] = []
    for row in abilities(tree).values():
        if _s(row.get("kind")) not in ("", "active") and _l(row.get("effect_ops")):
            errors.append(f"ability {row.get('ability_id')}: only an active ability has effect_ops; no rule applies a "
                          "passive one's (give it keeps, hooks or influence_tags, or make it active)")
        errors += [f"ability {row.get('ability_id')}: no rule keeps {name}: op must be one of {', '.join(AUTHORED_OPS)}"
                   for name in dict.fromkeys(_s(_d(op).get("op")) for op in _l(row.get("effect_ops"))) if name in EFFECT_OPS
                   and name not in AUTHORED_OPS]
        for op in (_d(item) for item in _l(row.get("effect_ops")) if _s(_d(item).get("op")) == "modify_next_check"):
            where, name, amount = f"ability {row.get('ability_id')}", _s(op.get("check")), _number(op.get("amount"))
            if name not in EFFECT_CHECKS:
                errors.append(f"{where}: modify_next_check's check must be one of {', '.join(EFFECT_CHECKS)}")
            elif amount and (amount < 0) != (FOE_BLOW in EFFECT_CHECKS[name]):
                errors.append(f"{where}: a modify_next_check amount on {name} is "
                              + ("negative (it hinders the foe)" if amount > 0 else "positive (it helps the hero)"))
        for op in (_d(item) for item in _l(row.get("effect_ops")) if _s(_d(item).get("op")) == "clear_status"):
            if _s(op.get("status")) and not clears(op) and not contract.clears({"effect_ops": [op]}):
                errors.append(f"ability {row.get('ability_id')}: clear_status's status must be one of "
                              + ", ".join((*afflictions.KINDS, *clearable())))
    return errors


def clearable() -> tuple[str, ...]:
    """What an ability's ``clear_status`` may name besides a fight's conditions (``contract.clears``) for a rule to keep
    it (disease-and-medicine.md, 8, Q-504): an open wound, or a kind of illness."""
    from app.apps.rpg.rules.health.kits import KITS

    return ("wounded", *KITS)


def clears(op: Mapping[str, Any]) -> str:
    """The wound or illness a ``clear_status`` effect acts on by a rule, or "" for anything else."""
    status = _s(op.get("status"))
    return status if _s(op.get("op")) == "clear_status" and status in clearable() else ""


strikes = contract.strikes


def price_errors(tree: Mapping[str, Any]) -> list[str]:
    """The abilities that strike and name no price in points: whoever writes a new one says what it costs
    (action-points.md, 3). Asked of a tree as it is drafted, never of one adopted before."""
    return [f"ability {row.get('ability_id')}: it strikes, so it names its points ({ABILITY_LEAST} to {PRICE_MOST}): what "
            "using it costs in a fight" for row in abilities(tree).values()
            if strikes(row) and row.get("points") is None and row.get("plain") is not True]  # a plain power's is fixed


def validate_tree(tree: Mapping[str, Any]) -> list[str]:
    """What is wrong with a tree an author wants to adopt, in words a writer can repair; empty when it is valid."""
    from app.apps.rpg.rules.player import perk_check, styles  # they read this module's tiers and ranks

    return [*playable_errors(tree), *effect_check_errors(tree), *contract.effect_errors(tree),
            *contract.one_kind_errors(tree), *perk_check.errors(tree), *styles.errors(tree)]


def playable_errors(tree: Mapping[str, Any]) -> list[str]:
    """What keeps a growth tree from being played at all; empty when a campaign can start on it."""
    errors: list[str] = []
    pools = _d(tree.get("pools"))
    if not _s(_d(pools.get("stamina")).get("label")):
        errors.append("pools: stamina needs the world's label")
    has_power = bool(_s(_d(pools.get("power")).get("label")))
    path_rows = paths(tree)
    if not PATHS_ALLOWED[0] <= len(path_rows) <= PATHS_ALLOWED[1]:
        errors.append(f"paths: {PATHS_ALLOWED[0]} to {PATHS_ALLOWED[1]} paths")
    tree_skills, known = skills(tree), abilities(tree)
    if len(tree_skills) != len(_l(tree.get("skills"))):
        errors.append("skills: each skill_id once")
    if len(known) != len(_l(tree.get("abilities"))):
        errors.append("abilities: each ability_id once")
    path_skills: dict[str, set[str]] = {}
    owner: dict[str, str] = {}
    for row in path_rows:
        path_id = _s(row.get("path_id"))
        listed = [_s(item) for item in _l(row.get("skills"))]
        if not _ID.match(path_id):
            errors.append(f"path {path_id}: path_id must be lower_snake_case")
        if path_id in path_skills:
            errors.append(f"path {path_id}: each path_id once")
        if not _s(row.get("name")):
            errors.append(f"path {path_id}: missing name")
        if _s(row.get("capability")) not in CAPABILITIES:
            errors.append(f"path {path_id}: capability must be one of {', '.join(CAPABILITIES)}")
        if not SKILLS_PER_PATH[0] <= len(listed) <= SKILLS_PER_PATH[1]:
            errors.append(f"path {path_id}: {SKILLS_PER_PATH[0]} to {SKILLS_PER_PATH[1]} skills")
        for skill_id in listed:
            if skill_id not in tree_skills:
                errors.append(f"path {path_id}: skill {skill_id} is not in the tree's skills")
            elif skill_id in owner:
                errors.append(f"skill {skill_id}: on two paths ({owner[skill_id]}, {path_id})")
            owner.setdefault(skill_id, path_id)
        path_skills[path_id] = set(listed)
        count = sum(1 for ability in known.values() if _s(ability.get("path_id")) == path_id)
        if not ABILITIES_PER_PATH[0] <= count <= ABILITIES_PER_PATH[1]:
            errors.append(f"path {path_id}: {ABILITIES_PER_PATH[0]} to {ABILITIES_PER_PATH[1]} abilities")
        if not any(_number(ability.get("tier")) == 1 and not _s(ability.get("requires_augment"))
                   and not _l(ability.get("prerequisites"))
                   and (_number(_d(ability.get("requires_skill")).get("rank")) or 0) <= 1
                   for ability in known.values() if _s(ability.get("path_id")) == path_id):
            errors.append(f"path {path_id}: at least one tier 1 ability a new hero of the path can start with")
    for skill_id in tree_skills:
        if skill_id not in owner:
            errors.append(f"skill {skill_id}: on no path")
    for row in tree_skills.values():
        _check_skill_row(row, errors, has_power)
    augment_rows = augments(tree)
    if not AUGMENTS_ALLOWED[0] <= len(augment_rows) <= AUGMENTS_ALLOWED[1]:
        errors.append(f"augments: at most {AUGMENTS_ALLOWED[1]}")
    for augment_id, row in augment_rows.items():
        if not _ID.match(augment_id) or not _s(row.get("name")):
            errors.append(f"augment {augment_id}: a lower_snake_case augment_id and a name")
        value = _number(row.get("value"))
        if value is None or not 1 <= value <= 100_000:
            errors.append(f"augment {augment_id}: value in copper from 1 to 100000")
        if row.get("points") is not None and row.get("points") != AUGMENT_MOST:
            errors.append(f"augment {augment_id}: points is {AUGMENT_MOST} (a point more in every turn of a fight), or left out")
    if augment_rows and not _words(_d(tree.get("augment_rules")).get("installer")):
        errors.append("augment_rules: installer lists the words for who installs augments (a role)")
    if not _words(_d(tree.get("respec")).get("service")):
        errors.append("respec: service lists the words for who retrains a hero (a role)")
    for row in known.values():
        _check_ability_row(row, tree_skills, path_skills, known, set(augment_rows), errors)
        cost = _d(row.get("resource_cost"))
        if "mana" in cost and not has_power:
            errors.append(f"ability {row.get('ability_id')}: costs power, and the world has no power pool")
    return errors + contract.power_errors(tree)


def normalized_tree(raw: Mapping[str, Any], *, source: str, power_source: str = "mundane") -> dict[str, Any]:
    """A proposed tree in the stored shape: ids made ids, an ability's defaults filled (its dimensions from its
    operations, its capability its path's), "power" read as the stored mana. Checked by ``validate_tree``."""
    raw = _d(raw)
    path_rows = [_d(row) for row in _l(raw.get("paths"))]
    capability = {_s(row.get("path_id")): _s(row.get("capability")) for row in path_rows}
    source_of_power = _s(raw.get("power_source")) or power_source
    if source_of_power not in POWER_SOURCES:
        source_of_power = "custom"
    tree_abilities = []
    for row in map(_d, _l(raw.get("abilities"))):
        ops = [{**_d(op), **({"resource": "mana"} if _s(_d(op).get("resource")) == "power" else {})}
               for op in _l(row.get("effect_ops"))]
        cost = {("mana" if key == "power" else _s(key)): value for key, value in _d(row.get("resource_cost")).items()}
        tier = _number(row.get("tier")) or 1
        ability = {
            "ability_id": _s(row.get("ability_id")), "name": _s(row.get("name")), "icon": _s(row.get("icon")) or "✦",
            "description": _s(row.get("description")), "kind": _s(row.get("kind")) or "active",
            "path_id": _s(row.get("path_id")), "tier": tier,
            "capability": capability.get(_s(row.get("path_id"))) or "custom", "power_source": source_of_power,
            "purpose": _s(row.get("purpose")),
            "dimensions": sorted({_s(op.get("dimension")) for op in ops if _s(op.get("dimension"))}) or ["narrative"],
            "level_required": _number(row.get("level_required")) or TIER_LEVEL.get(tier, 1),
            "rank": 1, "max_rank": 1, "resource_cost": cost,
            "cooldown_turns": _number(row.get("cooldown_turns")) if row.get("cooldown_turns") is not None else 0,
            "prerequisites": [_s(item) for item in _l(row.get("prerequisites")) if _s(item)],
            "requires_skill": ({"skill_id": _s(_d(row.get("requires_skill")).get("skill_id")),
                                "rank": _d(row.get("requires_skill")).get("rank")}
                               if _d(row.get("requires_skill")) else {}),
            "requires_augment": _s(row.get("requires_augment")),
            # A perk: which effect a rule keeps, and in which form (perks-and-styles.md, 4.1).
            **({"keeps": _s(row.get("keeps"))} if _s(row.get("keeps")) else {}),
            **({"stronger": True} if row.get("stronger") else {}),
            # A step of one of its skill's styles, and the mastery that ends one (perks-and-styles.md, 5.4).
            **({"style": _s(row.get("style"))} if _s(row.get("style")) else {}),
            **({"mastery": True} if row.get("mastery") else {}),
            **{key: row[key] for key in ("points", "a_turn", *contract.ABILITY_FIELDS) if row.get(key) not in (None, "", {}, [])
               and (key != "range" or contract.is_power(row) or row.get("pushes"))},  # any other goes as far as its weapon
            "targeting": {}, "effect_ops": ops, "hooks": [_s(item) for item in _l(row.get("hooks")) if _s(item)],
            "influence_tags": [_s(item) for item in _l(row.get("influence_tags")) if _s(item)], "flavor_tags": [],
        }
        tree_abilities.append(ability)
    tree_skills = []
    for row in map(_d, _l(raw.get("skills"))):
        skill = {"skill_id": _s(row.get("skill_id")), "name": _s(row.get("name")), "role": _s(row.get("role")),
                 "description": _s(row.get("description")),
                 "ranks": [{"rank": _d(item).get("rank"),
                            "effects": [{key: value for key, value in _d(effect).items()
                                         if key in {"effect", "amount", "text"}} for effect in _l(_d(item).get("effects"))]}
                           for item in _l(row.get("ranks"))]}
        if skill["role"] == "weapon":
            skill["words"] = _words(row.get("words"))
        if skill["role"] == "check":
            skill["checks"] = [_s(item) for item in _l(row.get("checks"))]
        if _s(row.get("pool")) in {"stamina", "power"} or skill["role"] == "power":
            skill["pool"] = _s(row.get("pool")) or "power"
        if _s(row.get("attribute")):
            skill["attribute"] = _s(row.get("attribute")).casefold()
        if _l(row.get("styles")):
            skill["styles"] = [{key: _s(_d(item).get(key)) for key in ("style_id", "name", "summary")}
                               for item in _l(row.get("styles"))]
        tree_skills.append(skill)
    pools = _d(raw.get("pools"))
    power = _s(_d(pools.get("power")).get("label"))
    return {
        "tree_id": slug(raw.get("tree_id")) or "growth_tree", "version": 2, "source": source,
        "power_source": source_of_power,
        "pools": {"stamina": {"label": _s(_d(pools.get("stamina")).get("label")) or "Stamina"},
                  **({"power": {"label": power}} if power else {})},
        # The world's powers and its kinds of harm, when it has any (docs/rpg/design/powers.md, section 3).
        **({"powers": [{"source": _s(row.get("source")), "name": _s(row.get("name")),
                        **({"harm_kinds": _words(row.get("harm_kinds"))} if _l(row.get("harm_kinds")) else {}),
                        **{key: row[key] for key in contract.SOURCE_FIELDS if row.get(key) not in (None, "", [])}}
                       for row in map(_d, _l(raw.get("powers")))]}
           if _l(raw.get("powers")) else {}),
        **({"harm_kinds": [{"kind": _s(row.get("kind")), "name": _s(row.get("name"))}
                           for row in map(_d, _l(raw.get("harm_kinds")))]} if _l(raw.get("harm_kinds")) else {}),
        "paths": [{"path_id": _s(row.get("path_id")), "name": _s(row.get("name")), "summary": _s(row.get("summary")),
                   "capability": _s(row.get("capability")), "skills": [_s(item) for item in _l(row.get("skills"))]}
                  for row in path_rows],
        "skills": tree_skills, "abilities": tree_abilities,
        "augments": [{"augment_id": _s(_d(row).get("augment_id")), "name": _s(_d(row).get("name")),
                      "description": _s(_d(row).get("description")), "value": _d(row).get("value"),
                      **({"points": _d(row)["points"]} if _d(row).get("points") else {})}
                     for row in _l(raw.get("augments"))],
        "augment_rules": {key: value for key, value in {
            "item_kind": _s(_d(raw.get("augment_rules")).get("item_kind")),
            "installer": _words(_d(raw.get("augment_rules")).get("installer")),
            "capacity": _number(_d(raw.get("augment_rules")).get("capacity")),
            "install_price": _number(_d(raw.get("augment_rules")).get("install_price"))}.items() if value},
        "respec": {key: value for key, value in {
            "service": _words(_d(raw.get("respec")).get("service")),
            "price_per_point_level": _number(_d(raw.get("respec")).get("price_per_point_level"))}.items() if value},
    }


def checked_tree(raw: Mapping[str, Any], *, source: str, power_source: str = "mundane"
                 ) -> tuple[dict[str, Any], list[str]]:
    """A proposed tree in the stored shape, and what is wrong with it (empty: it may be adopted)."""
    tree = normalized_tree(raw, source=source, power_source=power_source)
    return tree, [*validate_tree(tree), *contract.later_fields(_d(raw))]


__all__ = [
    "ABILITIES_PER_PATH", "ATTRIBUTES", "BASE_AUGMENT_CAPACITY", "CAPABILITIES", "CAPSTONE_TIER", "CHECK_COVERED_BY", "CHECK_KINDS",
    "AUTHORED_OPS", "COST_RESOURCES", "DIMENSIONS", "EFFECT_CHECKS", "EFFECT_OPS", "FOE_BLOW", "INSTALL_PRICE_SHARE", "KINDS", "MELEE_BLOW", "PATHS_ALLOWED",
    "POINTS_PER_LEVEL", "RANGED_BLOW",
    "POINT_COST", "POWER_SOURCES", "PURPOSES", "RANK_EFFECTS", "RANK_MAX", "RESPEC_PRICE", "SKILLS_PER_PATH",
    "SKILL_ROLES", "TIER_LEVEL", "TIER_RANK", "abilities", "ability_cost", "augments", "check_skill", "checked_tree", "counts_on",
    "effect_check_errors",
    "hero_effects", "hero_rank", "is_capstone", "is_growth_tree", "is_id", "normalized_tree", "paths", "playable_errors", "pool_label",
    "practice_needed", "price_errors", "rank_effects", "rank_summary", "skills", "slug", "strikes", "total_effect", "validate_tree",
    "weapon_skill",
]
