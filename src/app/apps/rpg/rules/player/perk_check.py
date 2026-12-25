"""What a growth tree may not write of perks (docs/rpg/design/perks-and-styles.md, 4.5): asked when a tree is adopted,
never of one a campaign already plays, whose odd entries are shown as the story's only (``works``).

Pure. The list itself, and what a perk does, are ``rules/perks.py``'s."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.player import tree as _tree

TOP = _tree.CAPSTONE_TIER
# What each perk of the checks can act on, by the rules that ask for a check (4.2): care of the sick is health's own
# rule, which lets neither of the first two act. Any other kind has a plain check, where both do.
NEVER = {"second_chance": frozenset({"medicine"}), "quick_work": frozenset({"medicine"})}


def wrong(tree: Mapping[str, Any], ability: Mapping[str, Any]) -> list[str]:
    """What is wrong with one ability as a perk, on its own; [] for one that is none, or a good one."""
    where, keeps = f"ability {_s(ability.get('ability_id'))}", _s(ability.get("keeps"))
    stronger, tier = ability.get("stronger") is True, int(ability.get("tier") or 1)
    if not keeps:
        return [f"{where}: stronger goes with keeps"] if stronger else []
    kept = perks.KEEPS.get(keeps)
    if kept is None:
        return [f"{where}: keeps must be one of {', '.join(perks.KEEPS)}"]
    errors = []
    if _s(ability.get("kind")) != "passive":
        errors.append(f"{where}: only a passive ability has keeps")
    if tier < kept.tier:
        errors.append(f"{where}: {keeps} is of tier {kept.tier} or higher")
    if stronger and not kept.stronger:
        errors.append(f"{where}: {keeps} has no stronger form")
    elif stronger and tier < TOP:
        errors.append(f"{where}: the stronger form of {keeps} is of tier {TOP}")
    elif not stronger and tier >= TOP and kept.stronger:
        errors.append(f"{where}: at tier {TOP}, {keeps} is written in its stronger form (stronger: true)")
    if _l(ability.get("effect_ops")) or any(_d(ability.get("resource_cost")).values()) or ability.get("cooldown_turns"):
        errors.append(f"{where}: a perk has no effect_ops, no cost and no cooldown: what it keeps is all it does")
    needs = _d(ability.get("requires_skill"))
    skill = _tree.skills(tree).get(_s(needs.get("skill_id")))
    if not skill:
        return [*errors, f"{where}: a perk hangs on a skill of its path (requires_skill)"]
    if (int(needs.get("rank") or 0)) < _tree.TIER_RANK.get(tier, 1):
        errors.append(f"{where}: a perk of tier {tier} needs rank {_tree.TIER_RANK.get(tier, 1)} in its skill")
    return [*errors, *_through(skill, keeps, where)]


def _through(skill: Mapping[str, Any], keeps: str, where: str) -> list[str]:
    """What is wrong with this effect on this skill: it works through the skill, or not at all."""
    role, name, needs = _s(skill.get("role")), _s(skill.get("name")) or _s(skill.get("skill_id")), perks.KEEPS[keeps].needs
    if needs == perks.CHECK:
        checks = {_s(kind) for kind in _l(skill.get("checks"))}
        if role != "check" or not checks:
            return [f"{where}: {keeps} hangs on a skill for checks, and {name} is none"]
        if checks <= NEVER.get(keeps, frozenset()):
            return [f"{where}: {keeps} would never act on what {name} covers ({', '.join(sorted(checks))})"]
        return []
    if needs == perks.HELD and role == "defense":
        return []
    if role != "weapon":
        return [f"{where}: {keeps} hangs on a weapon skill" + (" or a defense skill" if needs == perks.HELD else "")
                + f", and {name} is none"]
    if needs == perks.HAND_BLOW and not perks.by_hand(_l(skill.get("words"))):
        return [f"{where}: {keeps} needs a weapon that strikes by hand, and {name} has none"]
    return []


def works(tree: Mapping[str, Any], ability: Mapping[str, Any]) -> bool:
    """Whether the ability is a perk a rule keeps: anything else is only told."""
    return bool(_s(ability.get("keeps"))) and not wrong(tree, ability)


def before(known: Mapping[str, Mapping[str, Any]], ability: Mapping[str, Any]) -> set[str]:
    """Every ability that has to be had before this one."""
    found: set[str] = set()
    waiting = [_s(parent) for parent in _l(ability.get("prerequisites"))]
    while waiting:
        parent = waiting.pop()
        if parent in known and parent not in found:
            found.add(parent)
            waiting += [_s(row) for row in _l(known[parent].get("prerequisites"))]
    return found


def errors(tree: Mapping[str, Any]) -> list[str]:
    """What is wrong with a tree's perks, in words a writer can repair."""
    known = _tree.abilities(tree)
    found = [error for row in known.values() for error in wrong(tree, row)]
    kept: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for row in known.values():
        if _s(row.get("keeps")):
            kept.setdefault((_s(_d(row.get("requires_skill")).get("skill_id")), _s(row.get("keeps"))), []).append(row)
    for (skill_id, keeps), rows in kept.items():
        if len(rows) < 2:
            continue
        plain = [row for row in rows if row.get("stronger") is not True]
        strong = [row for row in rows if row.get("stronger") is True]
        if len(plain) != 1 or len(strong) != 1 or _s(plain[0].get("ability_id")) not in before(known, strong[0]):
            found.append(f"skill {skill_id}: {keeps} twice does nothing more, unless the second is its stronger form and "
                         "builds on the first (prerequisites)")
    for path in _tree.paths(tree):
        rows = [row for row in known.values() if _s(row.get("path_id")) == _s(path.get("path_id"))]
        many = sum(1 for row in rows if _s(row.get("keeps")))
        if many * 2 > len(rows):
            found.append(f"path {_s(path.get('path_id'))}: {many} of its {len(rows)} abilities are perks: at most half, "
                         "so that the hero has things to do")
    return found


__all__ = ["NEVER", "before", "errors", "works", "wrong"]
