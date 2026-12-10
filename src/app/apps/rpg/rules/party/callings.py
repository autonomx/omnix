"""A member's calling, and what it lets them do for the party (party.md, 3). Pure.

A calling is read from a person's role in words, by a closed table (``CALLINGS``): a scout, a guide, a guard, a
merchant or a scholar, or none. Help on checks reads it (``help_terms``), as scouting ahead and keeping watch do.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.bond import AT_EASE, at_least
from app.apps.rpg.rules import rolls

# calling: the words of a role that name it
CALLINGS: dict[str, frozenset[str]] = {
    "scout": frozenset({"scout", "ranger", "hunter", "tracker", "pathfinder", "outrider"}),
    "guide": frozenset({"guide", "wayfinder", "pilot", "navigator"}),
    "guard": frozenset({"guard", "soldier", "mercenary", "sellsword", "knight", "warrior", "bodyguard", "watchman",
                        "sentry", "warden"}),
    "merchant": frozenset({"merchant", "trader", "pedlar", "peddler", "fixer", "broker", "quartermaster"}),
    "scholar": frozenset({"scholar", "sage", "archivist", "librarian", "historian", "loremaster", "researcher"}),
}
# calling: the checks it helps on (party.md, 3: the first table)
HELPS: dict[str, frozenset[str]] = {
    "scout": frozenset({"notice", "search", "sneak"}),
    "guide": frozenset({"recall_lore"}),
    "guard": frozenset({"intimidate"}),
    "merchant": frozenset({"haggle"}),
    "scholar": frozenset({"recall_lore"}),
}
SCOUT_SEARCH = 1  # a member scouting ahead adds this to the hero's search (party.md, 3)


def calling(row: Mapping[str, Any]) -> str:
    """The calling a member's (or anyone's) role names, or ""; the first in ``CALLINGS``' order that fits."""
    words = set(re.findall(r"[a-z]+", _s(row.get("role")).casefold()))
    return next((name for name, named in CALLINGS.items() if words & named), "")


def help_terms(simulation: Mapping[str, Any], kind: str, target_id: str = "") -> list[dict[str, Any]]:
    """What the members with the hero add to a check (party.md, 3): +1 for one whose calling fits it and whose bond
    is at least at ease, +2 for two or more, named on the dice by who helps; and a member scouting ahead adds to a
    search. Never the check's own target."""
    from app.apps.rpg.rules.party.members import active_members, bond

    helping = [row for row in active_members(simulation)
               if _s(row.get("npc_id")) != target_id and kind in HELPS.get(calling(row), frozenset())
               and at_least(bond(simulation, _s(row.get("npc_id"))), AT_EASE)]
    terms = []
    if helping:
        names = [_s(row.get("name")) or _s(row.get("npc_id")) for row in helping]
        terms.append(rolls.term(" and ".join(names[:2]) + (" and others" if len(names) > 2 else ""),
                                1 if len(helping) == 1 else 2))
    scouting = [row for row in active_members(simulation) if _s(row.get("stance")) == "scout"]
    if kind == "search" and scouting:
        terms.append(rolls.term(f"Scouting ({_s(scouting[0].get('name')) or 'a companion'})", SCOUT_SEARCH))
    return terms


__all__ = ["CALLINGS", "HELPS", "SCOUT_SEARCH", "calling", "help_terms"]
