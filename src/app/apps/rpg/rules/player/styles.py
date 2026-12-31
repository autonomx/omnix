"""Styles (docs/rpg/design/perks-and-styles.md, 5): lines of three or four abilities on one skill, each asking for the
one before it, that end in a mastery. A hero may learn from every style and holds one mastery in each skill.

A style isn't stored: it is read from what the hero has learned. Pure: how a tree writes its styles (``of_skill``), which
ability another mastery rules out (``closed``), what a tree may not write of them (``errors``), and the tree without them
(``without``)."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.player import tree as _tree

STYLES_PER_SKILL = (2, 3)
STEP_TIERS = {3: (2, 3, 4), 4: (1, 2, 3, 4)}  # the tiers of a line, by how many steps it has


@dataclass(frozen=True)
class Style:
    style_id: str
    name: str
    summary: str
    skill_id: str
    steps: tuple[Mapping[str, Any], ...]  # its abilities, lowest tier first


def _skill_of(ability: Mapping[str, Any]) -> str:
    return _s(_d(ability.get("requires_skill")).get("skill_id"))


def of_skill(tree: Mapping[str, Any], skill_id: str) -> list[Style]:
    """A skill's styles, in the order the world wrote them."""
    skill = _tree.skills(tree).get(skill_id, {})
    known = [row for row in _tree.abilities(tree).values() if _s(row.get("style")) and _skill_of(row) == skill_id]
    return [Style(_s(row.get("style_id")), _s(row.get("name")), _s(row.get("summary")), skill_id,
                  tuple(sorted((step for step in known if _s(step.get("style")) == _s(row.get("style_id"))),
                               key=lambda step: int(step.get("tier") or 1))))
            for row in map(_d, _l(skill.get("styles"))) if _s(row.get("style_id"))]


def closed(tree: Mapping[str, Any], ability: Mapping[str, Any], known: Iterable[str]) -> str:
    """The name of the style whose mastery rules this one out for a hero who knows ``known``; "" when none does.

    Not a need: no playing on would meet it, only retraining (5.2)."""
    if ability.get("mastery") is not True or _s(ability.get("ability_id")) in (had := set(known)):
        return ""
    skill_id, own = _skill_of(ability), _tree.abilities(tree)
    for ability_id in sorted(had):
        other = own.get(ability_id, {})
        if other.get("mastery") is True and _skill_of(other) == skill_id:
            named = {style.style_id: style.name for style in of_skill(tree, skill_id)}
            return named.get(_s(other.get("style"))) or _s(other.get("name")) or ability_id
    return ""


def closed_words(name: str) -> str:
    return f"You are a master of {name}. Retraining would open this."


# -- what a tree may not write -------------------------------------------------------------------------------------------
def _line_errors(where: str, style: Style) -> list[str]:
    """What is wrong with one style's line of abilities."""
    steps, found = style.steps, []
    wanted = STEP_TIERS.get(len(steps))
    if wanted is None:
        return [f"{where}: {len(steps)} abilities have it: a style is three or four"]
    if tuple(int(step.get("tier") or 1) for step in steps) != wanted:
        found.append(f"{where}: its {len(steps)} abilities are of tiers {', '.join(map(str, wanted))}, one of each")
    for before, step in zip((None, *steps), steps):
        asked = [_s(parent) for parent in _l(step.get("prerequisites"))]
        name = _s(step.get("ability_id"))
        if before is None and asked:
            found.append(f"{where}: its first ability, {name}, builds on none (no prerequisites)")
        elif before is not None and asked != [_s(before.get("ability_id"))]:
            found.append(f"{where}: {name} builds on the one before it, and only that (prerequisites: "
                         f"[{_s(before.get('ability_id'))}])")
        rank = _tree.TIER_RANK.get(int(step.get("tier") or 1), 1)
        if int(_d(step.get("requires_skill")).get("rank") or 0) < rank:
            found.append(f"{where}: {name} asks for rank {rank} in its skill")
    if len(steps) == 4 and _s(steps[0].get("kind")) != "active":
        found.append(f"{where}: a line of four opens with an active ability")
    if not any(_s(step.get("keeps")) for step in steps):
        found.append(f"{where}: at least one of its abilities is a perk (keeps)")
    if not any(_s(step.get("kind")) == "active" for step in steps):
        found.append(f"{where}: at least one of its abilities is active")
    if [step.get("mastery") is True for step in steps] != [False] * (len(steps) - 1) + [True]:
        found.append(f"{where}: exactly one ability has mastery: true, the last one, of tier {_tree.CAPSTONE_TIER}")
    return found


_TOLD = frozenset({"ability_id", "name", "icon", "description", "style", "prerequisites", "purpose", "hooks",
                   "influence_tags", "flavor_tags"})  # what an ability is called and told as, and not what it does


def _does(ability: Mapping[str, Any]) -> str:
    """What an ability does, to tell two apart: its perk's effect, or everything the rules read of it."""
    return _s(ability.get("keeps")) or repr(sorted((key, repr(value)) for key, value in ability.items() if key not in _TOLD))


def errors(tree: Mapping[str, Any]) -> list[str]:
    """What is wrong with a tree's styles, in words a writer can repair."""
    found: list[str] = []
    for skill_id, skill in _tree.skills(tree).items():
        rows = [_d(row) for row in _l(skill.get("styles"))]
        if not rows:
            continue
        where = f"skill {skill_id}"
        if not STYLES_PER_SKILL[0] <= len(rows) <= STYLES_PER_SKILL[1]:
            found.append(f"{where}: a skill has no styles, or {STYLES_PER_SKILL[0]} or {STYLES_PER_SKILL[1]}")
        ids = [_s(row.get("style_id")) for row in rows]
        if len(set(ids)) != len(ids) or not all(map(_tree.is_id, ids)):
            found.append(f"{where}: each style has a style_id of its own, in lower_snake_case")
        if not all(_s(row.get("name")) and _s(row.get("summary")) for row in rows):
            found.append(f"{where}: each style has a name and a summary")
        lines = of_skill(tree, skill_id)
        for style in lines:
            found += _line_errors(f"style {style.style_id} of {skill_id}", style)
        ends = [_does(style.steps[-1]) for style in lines if style.steps]
        if len(set(ends)) != len(ends):
            found.append(f"{where}: the masteries of its styles differ in what they do")
    for ability_id, ability in _tree.abilities(tree).items():
        style_id, of = _s(ability.get("style")), _skill_of(ability)
        if not style_id and ability.get("mastery") is True:
            found.append(f"ability {ability_id}: only the last ability of a style has mastery")
        if style_id and style_id not in {row.style_id for row in of_skill(tree, of)}:
            found.append(f"ability {ability_id}: style {style_id} is not one of the styles of "
                         + (f"its skill, {of}" if of else "a skill, and it asks for none (requires_skill)"))
    return found


def without(tree: Mapping[str, Any]) -> dict[str, Any]:
    """The tree with every trace of its styles left out: its abilities stay, as ordinary ones."""
    return {**tree,
            "skills": [{key: value for key, value in _d(row).items() if key != "styles"} for row in _l(tree.get("skills"))],
            "abilities": [{key: value for key, value in _d(row).items() if key not in ("style", "mastery")}
                          for row in _l(tree.get("abilities"))]}


__all__ = ["STYLES_PER_SKILL", "Style", "closed", "closed_words", "errors", "of_skill", "without"]
