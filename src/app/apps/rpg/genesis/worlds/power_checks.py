"""A world's tree held against the world itself (docs/rpg/design/powers.md, section 15): what its powers ask for exists
there. The tree's own contract is ``rules/powers/contract.py``'s; this reads the world's things, creeds, people, watches
and polities beside it. Pure.

``tree_findings`` refuses, in words a writer can repair: a draft goes back to the model with them, and no author adopts a
tree that has any. ``tree_notes`` refuses nothing: what an author should know of a published world and its tree.
"""
from __future__ import annotations

from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.interactions import gear, gear_items
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.powers import bond, contract, harm, learning, leavings

from .lore_sections import lore_rows, polity_rows
from .world_play_sections import WorldPlaySections

TREE_NOTES = ("play_section_unknown_source", "play_section_unknown_power", "play_section_nobody_teaches",
              "play_section_path_cannot_touch", "play_section_ability_summons_nobody",
              "play_section_ability_summons_a_summoner")  # they refuse nothing

# What the tree may ask for, as a model or an author is offered it.
TOOLS = tuple(name for name, kind in gear.KINDS.items() if kind.family == gear.TOOL)
SUPPLIES = tuple(name for name, kind in gear.KINDS.items() if kind.family == gear.USED_UP)


def _ids(canon: Mapping[str, Any], section: str) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("id")): _d(row) for row in lore_rows(canon, section) if _s(_d(row).get("id"))}


def creeds_of(canon: Mapping[str, Any]) -> dict[str, str]:
    """A world's creeds: id to name."""
    return {_s(row.get("id")): _s(row.get("name")) or _s(row.get("id")) for row in map(_d, _l(_d(canon.get("belief")).get("creeds")))
            if _s(row.get("id"))}


def summonable(canon: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The creatures a drafted power is offered to call (fight-tactics.md, 13): each kind of the world's, with its levels,
    but one there is only one of, one with phases, and one that calls others itself."""
    from app.apps.rpg.rules.creature_kinds import levels_of

    from .play_section_checks import called_by
    from .published_bestiary import bestiary_mechanics

    creatures = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1)).get("creatures", {})
    return [{"id": creature, "name": _s(row.get("name"))[:80], "levels": list(levels_of(row))}
            for creature, row in sorted(creatures.items())
            if not called_by(row) and not row.get("unique") and not row.get("phases")]


def tree_findings(canon: Mapping[str, Any], tree: Mapping[str, Any]) -> list[str]:
    """What a tree asks for that its world hasn't got: a tool, a supply or a device that is neither a kind of thing nor
    one of its things; a tool there is only one of; a device that holds no uses; a creed or a patron nobody knows; a
    creature it hasn't got, or one that calls others itself (fight-tactics.md, 12)."""
    items, people, creeds = _ids(canon, "items"), _ids(canon, "characters"), creeds_of(canon)
    world = {"gear_words": _d(canon.get("gear_words"))}
    errors: list[str] = []
    for ability_id, row in growth_tree.abilities(tree).items():
        where = f"ability {ability_id}"
        asked = {"tool": contract.tool_of(row), "supply": contract.supply_of(row)[0], "device": contract.device_of(row)}
        for what, named in asked.items():
            if not named or named in gear.KINDS:
                continue
            item = items.get(named)
            if item is None:
                errors.append(f"{where}: its {what} \"{named}\" is neither a kind of thing nor one of the world's items")
            elif what == "device" and not contract.number(item.get("device_uses")):
                errors.append(f"{where}: its device \"{named}\" holds no uses (device_uses on the item)")
            elif gear_items.derived(world, item).get("unique") is True:
                errors.append(f"{where}: its {what} \"{named}\" is one of a kind: a lost one could never be replaced")
        if (creed := bond.creed_of(row)) and creed not in creeds:
            errors.append(f"{where}: its creed \"{creed}\" is not one of the world's")
        if (patron := bond.patron_of(row)) and patron not in people:
            errors.append(f"{where}: its patron \"{patron}\" is not one of the world's people")
    for ability_id, creature, known in _summonings(canon, tree):
        errors.append(f"ability {ability_id}: the creature it calls, \"{creature}\", " + (
            "calls others by a power of its own: name one that doesn't" if known else "is not one of the world's: name one by its id"))
    return errors


def _summonings(canon: Mapping[str, Any], tree: Mapping[str, Any]) -> list[tuple[str, str, bool]]:
    """Each ability that calls a creature which can't come (fight-tactics.md, 12): the world hasn't got it, or, with the
    mark, it has and that one can call others itself."""
    from .play_section_checks import called_by
    from .published_bestiary import bestiary_mechanics

    calls = [(ability_id, leaves.creature) for ability_id, row in growth_tree.abilities(tree).items()
             if (leaves := leavings.leaves_of(row)) is not None and leaves.summons and leaves.creature]
    if not calls:
        return []
    creatures = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1)).get("creatures", {})
    return [(ability_id, creature, creature in creatures) for ability_id, creature in calls
            if creature not in creatures or called_by(creatures[creature])]


def tree_notes(canon: Mapping[str, Any], sections: WorldPlaySections, tree: Mapping[str, Any]) -> list[str]:
    """A watch that forbids, or a polity that distrusts, a source the tree doesn't have (the law then bars nothing); a
    teacher or a writing of a power it doesn't have, or one that has no finding; a power that has to be found and that
    nobody teaches or sells a writing of (play sells a plain one at the nearest stall); a path that fights by its powers
    alone, none of which can touch a machine or an undead the world has; a power that calls a creature the world no
    longer has, or one that now calls others (fight-tactics.md, 13)."""
    sources, abilities = set(contract.sources(tree)), growth_tree.abilities(tree)
    found = [f"play_section_unknown_source:watch:{row.location_id}" for row in sections.watch if set(row.forbids) - sources]
    found += [f"play_section_unknown_source:polity:{_s(row.get('id'))}" for row in polity_rows(canon)
              if _s(_d(row.get("polity")).get("distrusts")) and _s(_d(row.get("polity")).get("distrusts")) not in sources]
    people, items = _ids(canon, "characters"), _ids(canon, "items")
    sold = {offer.item_id for provider in sections.providers for offer in provider.sells}
    wanted, ways = {row["ability_id"] for row in learning.rows_of(tree)}, set[str]()
    for section, rows in (("people", people), ("items", items)):
        for row_id, row in rows.items():
            held = set(learning.taught({"teaches_powers": written(row.get("teaches_powers"))}))
            found += [f"play_section_unknown_power:{section}:{row_id}"] if held - set(abilities) else []
            ways |= held if section == "people" or row_id in sold else set()
    found += [f"play_section_nobody_teaches:progression:{ability_id}" for ability_id in sorted(wanted - ways)]
    found += [f"play_section_ability_summons_{'a_summoner' if known else 'nobody'}:progression:{ability_id}"
              for ability_id, _, known in _summonings(canon, tree)]
    return [*found, *_untouched(canon, tree)]


def written(value: Any) -> list[Any]:
    """``teaches_powers`` as an author may write it: one power, or a list of them, each an id or a row with its terms."""
    return [value] if isinstance(value, (str, Mapping)) else _l(value)


def _untouched(canon: Mapping[str, Any], tree: Mapping[str, Any]) -> list[str]:
    from app.apps.rpg.rules.creature_kinds import kind_of

    from .published_bestiary import lore_choices

    # What it is by its author's word, else by World Forge's, else by its name and traits, as a launch has it.
    creatures = [{**row, "kind": row.get("kind") or lore_choices(row).get("kind"), "tags": _l(row.get("traits"))}
                 for row in _ids(canon, "bestiary").values()]
    skills = {_s(row.get("skill_id")): row for row in map(_d, _l(tree.get("skills")))}
    foes = [{**row, "creature_kind": kind} for row in creatures
            if (kind := kind_of(row)) in {"construct", "undead"}]
    found: list[str] = []
    for path in growth_tree.paths(tree):
        if any(_s(_d(skills.get(_s(skill))).get("role")) == "weapon" for skill in _l(path.get("skills"))):
            continue
        powers = [contract.power_of(row) for row in growth_tree.abilities(tree).values() if row.get("path_id") == path["path_id"]]
        kinds = {power.harm for power in powers if power and power.strikes and power.harm}
        if kinds and any(all(harm.stance(foe, kind) == "untouched" for kind in kinds) for foe in foes):
            found.append(f"play_section_path_cannot_touch:progression:{path['path_id']}")
    return found


__all__ = ["SUPPLIES", "TOOLS", "TREE_NOTES", "creeds_of", "summonable", "tree_findings", "tree_notes", "written"]
