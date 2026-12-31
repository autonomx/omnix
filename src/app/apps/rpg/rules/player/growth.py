"""A hero's growth tree at the campaign's birth (docs/rpg/design/ability-trees.md): their world's tree, or the generic
one, and their path's free start.

The world's tree is its own (World Forge drafts it, ``genesis/worlds/progression_authoring.py``) and is copied into
the campaign when it is made, so a campaign's tree never changes under it. A world with none plays the generic tree:
plain words, no magic and no technology, its pools Stamina and Focus. The hero's chosen path gives its first skill at
rank 1 and its tier-1 abilities for free; a hero who starts above level 1 has that level's points to spend.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.player import tree as _tree

TREE_KEY = "progression_tree"  # world metadata: the world's adopted tree
HOTBAR_SLOTS = 6

# -- the generic tree ---------------------------------------------------------------------------------------------------
_WEAPON_RANKS = ([("hit", 1)], [("damage", 1)], [("hit", 1)], [("critical", 1)], [("hit", 1), ("damage", 1)])
_CHECK_RANKS = ([("check", 1)], [("check", 1)], [("check", 1)], [("check", 1)], [("check", 2)])
_DEFENSE_RANKS = ([("defense", 1)], [("pool", 5)], [("defense", 1)], [("defense", 1)], [("defense", 1), ("pool", 5)])
_POWER_RANKS = ([("pool", 5)], [("cost", 2)], [("pool", 5)], [("cooldown", 1)], [("pool", 10), ("cost", 2)])


def _ranks(pattern: tuple[list[tuple[str, int]], ...]) -> list[dict[str, Any]]:
    return [{"rank": index + 1, "effects": [{"effect": name, "amount": amount} for name, amount in row]}
            for index, row in enumerate(pattern)]


def _skill(skill_id: str, name: str, role: str, pattern: tuple[list[tuple[str, int]], ...], description: str,
           **extra: Any) -> dict[str, Any]:
    return {"skill_id": skill_id, "name": name, "role": role, "description": description, "ranks": _ranks(pattern),
            **extra}


def _ability(ability_id: str, name: str, path_id: str, tier: int, purpose: str, icon: str, description: str,
             ops: list[dict[str, Any]], *, cost: dict[str, int] | None = None, cooldown: int = 1,
             needs: tuple[str, int] | None = None, parents: tuple[str, ...] = (), kind: str = "active",
             hooks: tuple[str, ...] = ()) -> dict[str, Any]:
    """One ability of the generic tree, with everything it does in ``ops``."""
    return {"ability_id": ability_id, "name": name, "path_id": path_id, "tier": tier, "purpose": purpose, "icon": icon,
            "description": description, "kind": kind, "effect_ops": ops, "resource_cost": dict(cost or {}),
            "cooldown_turns": cooldown, "level_required": _tree.TIER_LEVEL[tier],
            "requires_skill": {"skill_id": needs[0], "rank": needs[1]} if needs else {},
            "prerequisites": list(parents), "hooks": list(hooks)}


def _perk(ability_id: str, name: str, path_id: str, tier: int, purpose: str, icon: str, description: str, keeps: str,
          skill_id: str) -> dict[str, Any]:
    """A passive one, which keeps a rule for the hero (``rules/perks.py``): no cost, no cooldown, nothing to use."""
    return {**_ability(ability_id, name, path_id, tier, purpose, icon, description, [], cooldown=0, kind="passive",
                       needs=(skill_id, _tree.TIER_RANK[tier])), "keeps": keeps}


def _hp(amount: int, target: str = "target") -> dict[str, Any]:
    return {"dimension": "resources", "op": "resource_delta", "target": target, "resource": "hp", "amount": amount}


def _next(check: str, amount: int, turns: int = 1, dimension: str = "position") -> dict[str, Any]:
    return {"dimension": dimension, "op": "modify_next_check", "check": check, "amount": amount, "duration_turns": turns}


def _clue(tag: str) -> dict[str, Any]:
    return {"dimension": "information", "op": "reveal_clue", "clue_tag": tag, "strength": 1}


_GENERIC_RAW: dict[str, Any] = {
    "tree_id": "generic_growth_tree",
    "power_source": "mundane",
    "pools": {"stamina": {"label": "Stamina"}, "power": {"label": "Focus"}},
    "paths": [
        {"path_id": "fighter", "name": "Fighter", "capability": "combat",
         "summary": "Steel, nerve and a guard that holds.", "skills": ["swordsmanship", "defense", "athletics"]},
        {"path_id": "scout", "name": "Scout", "capability": "recon",
         "summary": "Seen first, heard never, and a shot from far off.", "skills": ["archery", "stealth", "investigation"]},
        {"path_id": "talker", "name": "Talker", "capability": "influence",
         "summary": "Words that open doors, and words that close them.",
         "skills": ["persuasion", "intimidation", "deception"]},
        {"path_id": "scholar", "name": "Scholar", "capability": "knowledge",
         "summary": "A trained mind: what others miss, and how to mend it.", "skills": ["lore", "focus"]},
    ],
    "skills": [
        _skill("swordsmanship", "Blades", "weapon", _WEAPON_RANKS, "Swords, knives, axes and clubs: anything held close.",
               words=["sword", "sabre", "saber", "blade", "dagger", "knife", "axe", "mace", "club", "spear", "cutlass",
                      "rapier", "hammer", "machete", "katana", "staff", "halberd", "pike", "flail"]),
        _skill("defense", "Guard", "defense", _DEFENSE_RANKS, "Keeping a blow from landing, and the wind to keep going.",
               pool="stamina"),
        _skill("athletics", "Athletics", "check", _CHECK_RANKS, "Climbing, running, jumping, holding on.",
               checks=["climb"]),
        _skill("archery", "Marksmanship", "weapon", _WEAPON_RANKS, "Anything that strikes from a distance.",
               words=["bow", "longbow", "shortbow", "crossbow", "sling", "javelin", "pistol", "rifle", "gun",
                      "musket", "revolver", "carbine", "shotgun", "blaster", "smartgun"]),
        _skill("stealth", "Stealth", "check", _CHECK_RANKS, "Moving unseen, and opening what is locked.",
               checks=["sneak", "pick_lock"]),
        _skill("investigation", "Perception", "check", _CHECK_RANKS, "Searching, noticing, reading a scene.",
               checks=["search", "notice"]),
        _skill("persuasion", "Persuasion", "check", _CHECK_RANKS, "Asking well, and striking a fair bargain.",
               checks=["persuade", "haggle"]),
        _skill("intimidation", "Intimidation", "check", _CHECK_RANKS, "Making someone think twice.",
               checks=["intimidate"]),
        _skill("deception", "Deception", "check", _CHECK_RANKS, "A straight face over a crooked story.",
               checks=["deceive"]),
        _skill("lore", "Lore", "check", _CHECK_RANKS, "What the books, the old songs and the elders say.",
               checks=["recall_lore"]),
        _skill("focus", "Focus", "power", _POWER_RANKS, "A trained, steady mind, and the reserve to draw on.",
               pool="power"),
    ],
    "abilities": [
        _ability("guarded_strike", "Guarded Strike", "fighter", 1, "damage", "⚔",
                 "Strike hard without dropping your guard.", [_hp(-12)], cost={"stamina": 10}),
        _ability("second_wind", "Second Wind", "fighter", 1, "healing", "✚",
                 "Catch your breath mid-fight and shrug off a little hurt.",
                 [_hp(10, "self")], cost={"stamina": 8}, cooldown=3, needs=("defense", 1)),
        _ability("cleave", "Cleave", "fighter", 2, "damage", "⚔", "A heavy blow that follows through.",
                 [_hp(-18)], cost={"stamina": 14}, cooldown=2, needs=("swordsmanship", 2)),
        _ability("hold_the_line", "Hold the Line", "fighter", 2, "defense", "▲",
                 "Plant your feet: the next blows find you ready.", [_next("enemy_attack", -2, 2)],
                 cost={"stamina": 10}, cooldown=3, parents=("second_wind",)),
        _perk("in_one_breath", "In One Breath", "fighter", 2, "utility", "⇡",
              "Up and over before the others have found a foothold.", "quick_work", "athletics"),
        _ability("battle_rhythm", "Battle Rhythm", "fighter", 3, "damage", "⟡",
                 "Every swing sets up the next.", [_next("melee_attack", 3, 2), _hp(-12)],
                 cost={"stamina": 16}, cooldown=2, needs=("swordsmanship", 3)),
        _ability("unbroken", "Unbroken", "fighter", 4, "survival", "◆",
                 "When you should fall, you don't.", [_hp(30, "self"), _next("enemy_attack", -3, 2)],
                 cost={"stamina": 24}, cooldown=6, needs=("defense", 4)),
        _ability("aimed_shot", "Aimed Shot", "scout", 1, "damage", "✦",
                 "Take a breath, take aim, take the shot.", [_next("ranged_attack", 2), _hp(-10)],
                 cost={"stamina": 10}),
        _ability("slip_away", "Slip Away", "scout", 1, "escape", "☘", "Vanish into cover or the crowd.",
                 [_next("stealth", 2, 3)], cost={"stamina": 8}, cooldown=2, needs=("stealth", 1)),
        _ability("pinning_shot", "Pinning Shot", "scout", 2, "control", "↯",
                 "A shot that keeps a foe where it is.", [_next("enemy_attack", -2, 2), _hp(-8)],
                 cost={"stamina": 12}, cooldown=2, needs=("archery", 2)),
        _ability("ambush", "Ambush", "scout", 2, "damage", "⇥", "Strike from where they never looked.",
                 [_next("ranged_attack", 3), _hp(-16)], cost={"stamina": 14}, cooldown=3, parents=("slip_away",)),
        _perk("patient_hands", "Patient Hands", "scout", 2, "utility", "⟲",
              "A lock that held once has told you something.", "try_again", "stealth"),
        _ability("read_the_ground", "Read the Ground", "scout", 3, "information_gathering", "⌕",
                 "Tracks, scuffs, a door used more than the others.", [_next("search", 3, 2, "information"),
                                                                      _next("notice", 3, 2, "information")],
                 cost={"stamina": 6}, cooldown=2, needs=("investigation", 3)),
        _ability("deadeye", "Deadeye", "scout", 4, "damage", "◎", "The shot people tell stories about.",
                 [_next("ranged_attack", 5), _hp(-30)], cost={"stamina": 22}, cooldown=5, needs=("archery", 4)),
        _ability("call_in_a_favor", "Call in a Favor", "talker", 1, "relationship_building", "☯",
                 "Someone owes you; now is the time.", [_next("haggle", 2, 1, "relationships")],
                 cost={"stamina": 5}, cooldown=3),
        _ability("cutting_insight", "Cutting Insight", "talker", 1, "social_manipulation", "✧",
                 "Name the thing they did not want named.",
                 [_next("persuade", 2, 1, "relationships")],
                 cost={"stamina": 6}, cooldown=2, needs=("persuasion", 1)),
        _ability("veiled_threat", "Veiled Threat", "talker", 2, "control", "☗",
                 "Nothing said aloud; everything understood.", [_next("intimidate", 3, 1, "relationships")],
                 cost={"stamina": 8}, cooldown=2, needs=("intimidation", 2)),
        _ability("smooth_story", "Smooth Story", "talker", 2, "social_manipulation", "✎",
                 "A story with no seams in it.", [_next("deceive", 3, 1, "relationships")],
                 cost={"stamina": 8}, cooldown=2, parents=("cutting_insight",)),
        _perk("a_way_out", "A Way Out", "talker", 3, "escape", "⤺",
              "When a story starts to sink, you are already telling the next one.", "second_chance", "deception"),
        _ability("web_of_contacts", "Web of Contacts", "talker", 3, "information_gathering", "⌘",
                 "A friend of a friend knows exactly this.", [_next("recall_lore", 4, 1, "information"),
                                                               _next("haggle", 3, 1, "relationships")],
                 cost={"stamina": 10}, cooldown=4, parents=("call_in_a_favor",)),
        _ability("word_of_command", "Word of Command", "talker", 4, "social_manipulation", "♛",
                 "You speak, and a room listens.", [_next("persuade", 5, 2, "relationships"),
                                                    _next("intimidate", 5, 2, "relationships")],
                 cost={"stamina": 16}, cooldown=6, needs=("persuasion", 4)),
        _ability("read_the_room", "Read the Room", "scholar", 1, "information_gathering", "◇",
                 "Patterns, symbols, and who is nervous.", [_next("notice", 2, 1, "information")], cost={"mana": 5}),
        _ability("field_aid", "Field Aid", "scholar", 1, "healing", "✚", "Clean, bind and steady a wound.",
                 [_hp(14, "self")], cost={"mana": 8}, cooldown=2, needs=("focus", 1)),
        _ability("careful_plan", "Careful Plan", "scholar", 2, "utility", "☼",
                 "Think it through first: the next try goes better.", [_next("check", 3, 1, "narrative")],
                 cost={"mana": 8}, cooldown=2, parents=("read_the_room",)),
        _ability("steady_hands", "Steady Hands", "scholar", 2, "healing", "✚", "A practised hand that mends more.",
                 [_hp(20, "self")], cost={"mana": 12}, cooldown=3, needs=("focus", 2)),
        _perk("another_shelf", "Another Shelf", "scholar", 2, "information_gathering", "⟲",
              "If it isn't in one book, it is in the next.", "try_again", "lore"),
        _ability("know_their_weakness", "Know Their Weakness", "scholar", 3, "information_gathering", "⌕",
                 "You have read about this kind of foe.", [_clue("weakness"), _next("attack", 3, 2)],
                 cost={"mana": 12}, cooldown=3, needs=("lore", 3)),
        _ability("master_plan", "Master Plan", "scholar", 4, "utility", "✺",
                 "Every piece where you want it.", [_next("check", 5, 2, "narrative")],
                 cost={"mana": 20}, cooldown=6, needs=("focus", 4)),
    ],
    "augments": [],
    "respec": {"service": ["trainer", "mentor", "teacher", "master", "tutor", "sergeant", "captain", "elder"]},
}


def generic_tree() -> dict[str, Any]:
    """The tree a world without its own plays: plain words, no magic or technology (a fresh copy)."""
    tree, errors = _tree.checked_tree(_GENERIC_RAW, source="generic")
    if errors:  # pragma: no cover - a test holds the generic tree valid
        raise ValueError("generic tree invalid: " + "; ".join(errors))
    return tree


# -- the hero's start -----------------------------------------------------------------------------------------------------
def _is_path(row: Mapping[str, Any], wanted: str) -> bool:
    wanted = _s(wanted).casefold()
    return bool(wanted) and wanted in {_s(row.get("path_id")).casefold(), _s(row.get("name")).casefold()}


def has_path(tree: Mapping[str, Any], wanted: str) -> bool:
    """Whether ``wanted`` (a path's id or name) is one of the tree's paths."""
    return any(_is_path(row, wanted) for row in _tree.paths(tree))


def path_choices(tree: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The tree's paths as a new hero is offered them: id, name, summary, capability, and their skills' names."""
    skills = _tree.skills(tree)
    return [{"id": _s(row.get("path_id")), "name": _s(row.get("name")) or _s(row.get("path_id")),
             "summary": _s(row.get("summary")), "capability": _s(row.get("capability")),
             "skills": [_s(skills[_s(skill)].get("name")) for skill in _l(row.get("skills")) if _s(skill) in skills]}
            for row in _tree.paths(tree)]


def choose_path(tree: Mapping[str, Any], wanted: str = "", capability: str = "") -> dict[str, Any]:
    """The hero's path: the one named (id or name), else the first whose capability is the hero's, else the first."""
    rows = _tree.paths(tree)
    named = [row for row in rows if _is_path(row, wanted)]
    matched = [row for row in rows if capability and _s(row.get("capability")) == capability]
    return (named or matched or rows or [{}])[0]


def free_start(tree: Mapping[str, Any], path_id: str) -> tuple[dict[str, int], list[str]]:
    """What a path gives a new hero for free: rank 1 in its first skill, and its tier-1 abilities (those that need
    no parent and no augment)."""
    path = next((row for row in _tree.paths(tree) if _s(row.get("path_id")) == path_id), {})
    first = _s((_l(path.get("skills")) or [""])[0])
    ranks = {first: 1} if first else {}
    free = [ability_id for ability_id, row in _tree.abilities(tree).items()
            if _s(row.get("path_id")) == path_id and int(row.get("tier") or 1) == 1
            and not _s(row.get("requires_augment")) and not _l(row.get("prerequisites"))]
    return ranks, free


def hero_skill_rows(tree: Mapping[str, Any], ranks: Mapping[str, int],
                    practiced: Mapping[str, tuple[int, int]] | None = None) -> dict[str, dict[str, Any]]:
    """The hero's skills, every skill of the tree, each with its definition (the rules read a skill's effects from
    the hero's own row): ``ranks`` held, and the practice earned (ranks practised, practice toward the next)."""
    practiced = practiced or {}
    rows: dict[str, dict[str, Any]] = {}
    for skill_id, row in _tree.skills(tree).items():
        rank = int(ranks.get(skill_id, 0))
        earned, toward = practiced.get(skill_id, (rank, 0))
        earned = max(rank, int(earned))
        rows[skill_id] = {"name": _s(row.get("name")), "role": _s(row.get("role")), "level": rank,
                          "practiced": earned, "xp": int(toward) if earned < _tree.RANK_MAX else 0,
                          "xp_to_next": _tree.practice_needed(earned),
                          **{key: row[key] for key in ("words", "checks", "pool", "attribute") if key in row},
                          "ranks": [dict(item) for item in _l(row.get("ranks"))]}
    return rows


def seat_hero(tree: Mapping[str, Any], *, path_id: str, level: int = 1) -> dict[str, Any]:
    """A new hero on their path: their skills, abilities, hotbar, the points their starting level gives, and the
    record of what was free (a respec returns to it)."""
    ranks, free = free_start(tree, path_id)
    hotbar = {str(index + 1): ability_id for index, ability_id in enumerate(
        [ability_id for ability_id in free if _s(_tree.abilities(tree)[ability_id].get("kind")) == "active"][:HOTBAR_SLOTS])}
    return {
        "skills": hero_skill_rows(tree, ranks),
        "ability_state": {"unlocked": list(free), "ranks": {ability_id: 1 for ability_id in free}, "cooldowns": {},
                          "active_effects": [], "hotbar": hotbar},
        "hotbar": hotbar,
        "unspent_points": _tree.POINTS_PER_LEVEL * max(0, int(level) - 1),
        "growth": {"path_id": path_id, "free": {"skills": dict(ranks), "abilities": list(free)},
                   "bought": {"skills": {}, "abilities": [], "attributes": {}}, "augments": []},
    }


def free_pools(tree: Mapping[str, Any], ranks: Mapping[str, Any]) -> dict[str, int]:
    """What the free ranks of a path add to the hero's pools: {"stamina": n, "mana": n}, by the skills' pools."""
    skills = _tree.skills(tree)
    gains: dict[str, int] = {}
    for skill_id, rank in ranks.items():
        row = skills.get(_s(skill_id))
        amount = _tree.rank_effects(row, int(rank or 0)).get("pool", 0) if row else 0
        if row and amount:
            name = "mana" if _s(row.get("pool")) == "power" else "stamina"
            gains[name] = gains.get(name, 0) + amount
    return gains


def path_name(tree: Mapping[str, Any], path_id: str) -> str:
    return next((_s(row.get("name")) for row in _tree.paths(tree) if _s(row.get("path_id")) == path_id), "")


# -- the campaign at its birth ---------------------------------------------------------------------------------------------
def world_tree(world: Mapping[str, Any]) -> dict[str, Any] | None:
    """The world's adopted tree (its metadata), when it holds one a campaign can start on. A check name no rule reads
    is refused when a tree is adopted, not here: a world installed with one keeps its own tree."""
    stored = _d(_d(world.get("metadata")).get(TREE_KEY))
    if not _tree.is_growth_tree(stored) or _tree.playable_errors(stored):
        return None
    return dict(stored)


def seat_state(state: dict[str, Any], tree: Mapping[str, Any], *, path: str = "") -> dict[str, Any]:
    """A campaign's sheet (``state``, being made, not yet saved) on ``tree``: its tree, abilities, hotbar and class,
    and the hero's skills, points and growth record. The hero's path is ``path``, else the one the campaign was asked
    for, else the one their capability names."""
    player = _d(state.get("player"))
    identity = _d(state.get("character_identity"))
    metadata = _d(state.get("metadata"))
    chosen = choose_path(tree, path or _s(metadata.get("path")), _s(identity.get("primary_capability")))
    path_id = _s(chosen.get("path_id"))
    # Seated before (a new game seats the generic tree, then its world's): what that seat's free ranks gave the pools.
    before = _d(state.get("ability_tree"))
    freed = _d(_d(_d(player.get("growth")).get("free")).get("skills"))
    given = free_pools(before, freed) if _tree.is_growth_tree(before) else {}
    seated = seat_hero(tree, path_id=path_id, level=max(1, int(player.get("level") or 1)))
    state["ability_tree"] = dict(tree)
    state["ability_state"] = seated["ability_state"]
    state["hotbar"] = seated["hotbar"]
    name = path_name(tree, path_id)
    if name:
        identity["generated_class_name"] = name
        state["character_identity"] = identity
        player["class"] = name
        metadata["generated_class_name"] = name
    player.update(skills=seated["skills"], unspent_points=seated["unspent_points"], growth=seated["growth"])
    # The ranks the path gives free widen their pools as bought ones do (``progression._pool_gain``): a power skill's
    # "+5 mana maximum" at rank 1 is the hero's from the start.
    # The seat before's gain is taken back first, so seating again never counts a free rank twice.
    resources = _d(player.get("resources"))
    gains = free_pools(tree, seated["growth"]["free"]["skills"])
    for pool_name, amount in given.items():
        gains[pool_name] = gains.get(pool_name, 0) - amount
    for pool_name, gain in gains.items():
        pool = _d(resources.get(pool_name))
        if gain and pool:
            resources[pool_name] = {**pool, "max": max(0, int(pool.get("max") or 0) + gain),
                                    "current": max(0, int(pool.get("current") or 0) + gain)}
    if resources:
        player["resources"] = resources
    state["player"] = player
    metadata["path"] = path_id
    state["metadata"] = metadata
    return state


# -- who the hero is, from the creation's request -------------------------------------------------------------------------
_BUILDS = {  # a starting build's capability, when the request names none
    "balanced_adventurer": ("recon", ["survival", "combat"], "mundane"),
    "warrior": ("combat", ["survival", "influence"], "martial"),
    "ranger": ("recon", ["survival", "combat"], "martial"),
    "silver_tongue": ("influence", ["knowledge", "recon"], "social_power"),
}


def infer_character_identity(request_payload: Mapping[str, Any], build_id: str = "balanced_adventurer") -> dict[str, Any]:
    """The hero's identity from the creation's request: genre, tone, background, capabilities, power source. Their
    class is their path's name once the tree seats them (``seat_state``)."""
    primary, secondary, power = _BUILDS.get(build_id, _BUILDS["balanced_adventurer"])
    wanted = _s(request_payload.get("primary_capability"))
    primary = wanted if wanted in _tree.CAPABILITIES and wanted != "custom" else primary
    asked = [_s(value) for value in _l(request_payload.get("secondary_capabilities"))
             if _s(value) in _tree.CAPABILITIES and _s(value) not in {"custom", primary}]
    source = _s(request_payload.get("power_source"))
    genre = _s(request_payload.get("genre") or request_payload.get("campaign_template")).casefold().replace(" ", "_")
    return {"genre": genre or "classic_fantasy", "tone": _s(request_payload.get("tone")) or "heroic adventure",
            "background": _s(_d(request_payload.get("player")).get("background") or request_payload.get("background"))
            or "Wanderer",
            "primary_capability": primary,
            "secondary_capabilities": list(dict.fromkeys(asked or [item for item in secondary if item != primary]))[:3],
            "power_source": source if source in _tree.POWER_SOURCES else power,
            "generated_class_name": _s(request_payload.get("generated_class_name")),
            "generated_class_summary": _s(request_payload.get("generated_class_summary"))}


__all__ = ["HOTBAR_SLOTS", "TREE_KEY", "choose_path", "free_start", "generic_tree", "hero_skill_rows",
           "free_pools", "has_path", "infer_character_identity", "path_choices", "path_name", "seat_hero", "seat_state", "world_tree"]
