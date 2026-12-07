"""Version 20 (docs/rpg/design/ability-trees.md): the hero grows on a tree of paths and ranked skills, with points.

A campaign made before held the generic catalog's tree, a level's choice waiting (``level_choices_pending``) and
skills that rose with use. It is given the generic tree (no world had a tree of its own before version 20), on the
path its hero's capability names, with that path's free start; each waiting choice becomes two points, and the
abilities and ranks the old tree gave come back as points (two an ability past the two every hero started with, one
a rank past the path's free one), so the player chooses again once, for free. Each old skill's practice is kept up to
the rank it had, in the tree's skill that covers it, so those ranks can be bought again at once. The hero's level,
experience, attributes and health are kept.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.player import tree as _tree
from app.apps.rpg.rules.player.growth import choose_path, generic_tree, hero_skill_rows, path_name, seat_hero

# The old fixed skills, by the generic tree's skill that covers them now.
_OLD_SKILLS = {"swordsmanship": "swordsmanship", "archery": "archery", "firearms": "archery", "defense": "defense",
               "stealth": "stealth", "persuasion": "persuasion", "intimidation": "intimidation",
               "investigation": "investigation", "perception": "investigation", "athletics": "athletics",
               "magic": "focus", "hacking": "focus"}
_OLD_STARTING_ABILITIES = 2


def upgrade_growth_trees(document: dict[str, Any]) -> dict[str, Any]:
    state = document.get("state")
    if not isinstance(state, dict) or _tree.is_growth_tree(state.get("ability_tree")):
        return document
    simulation = _sections.simulation_state_of(document)
    hero = _sections.player_state_of(simulation) if isinstance(simulation, dict) else None
    sheet = state.get("player") if isinstance(state.get("player"), dict) else {}
    hero = hero if isinstance(hero, dict) else sheet
    tree = generic_tree()
    identity = _d(state.get("character_identity"))
    path_id = _s(choose_path(tree, "", _s(identity.get("primary_capability") or sheet.get("role"))).get("path_id"))
    seated = seat_hero(tree, path_id=path_id)
    free_ranks = seated["growth"]["free"]["skills"]

    old = _d(hero.get("skills")) or _d(sheet.get("skills"))
    practiced: dict[str, tuple[int, int]] = {}
    held = 0
    for old_id, row in old.items():
        rank = max(0, min(_tree.RANK_MAX, int(_d(row).get("level") or 0)))
        held += rank
        new_id = _OLD_SKILLS.get(str(old_id))
        if new_id is None:
            continue
        earned, toward = practiced.get(new_id, (0, 0))
        xp = int(_d(row).get("xp") or 0) if rank < _tree.RANK_MAX else 0
        if rank > earned or (rank == earned and xp > toward):
            practiced[new_id] = (rank, min(xp, _tree.practice_needed(rank) - 1))
    # Every old rank comes back as a point, but for those the path's free ranks already give.
    refunded_ranks = held - sum(min(rank, practiced.get(skill_id, (0, 0))[0]) for skill_id, rank in free_ranks.items())
    skills = hero_skill_rows(tree, free_ranks, practiced)

    unlocked = [item for item in _l(_d(state.get("ability_state")).get("unlocked")) if _s(item)]
    pending = int(hero.get("level_choices_pending") or sheet.get("level_choices_pending") or 0)
    points = (_tree.POINTS_PER_LEVEL * pending + _tree.POINT_COST["ability"] * max(0, len(unlocked) - _OLD_STARTING_ABILITIES)
              + refunded_ranks + int(hero.get("unspent_points") or 0))

    state["ability_tree"] = tree
    state["ability_state"] = {**seated["ability_state"],
                              "ready_at": {}}
    state["hotbar"] = seated["hotbar"]
    name = path_name(tree, path_id)
    for record in (hero, sheet):
        if not isinstance(record, dict) or not record:
            continue
        record.pop("level_choices_pending", None)
        record["skills"] = {key: dict(value) for key, value in skills.items()}
        record["unspent_points"] = points
        record["growth"] = {**seated["growth"], "free": dict(seated["growth"]["free"]),
                            "bought": {"skills": {}, "abilities": [], "attributes": {}}}
    if name:
        sheet["class"] = name
        identity["generated_class_name"] = name
        state["character_identity"] = identity
    metadata = _d(state.get("metadata"))
    metadata.update(path=path_id, **({"generated_class_name": name} if name else {}))
    state["metadata"] = metadata
    return document


__all__ = ["upgrade_growth_trees"]
