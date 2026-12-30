"""A member's companion path (party.md, 5): one pick at each of levels 3, 5, 7 and 9, and at every third level from 12
to 27, each a numbers row. Named once here, for the rules (``rules/party/paths.py``), the reducer and the party card. A member row keeps its picks as
``picks`` ([{"level": 3, "pick": "hit"}]) and ``choose_own`` once the player lets them choose; a row with neither has
taken none. A pick may be a power of the world's tree ("power:<ability id>"; powers.md, 8): its row is kept as the tree
wrote it, in ``powers``, and when each is theirs again outside a fight in ``power_uses``.
"""
from __future__ import annotations

from typing import Any, Mapping

# After 9 every third level (Q-1142); 27 is the last a member can reach, one behind a hero at the top level of 30.
PATH_LEVELS = (3, 5, 7, 9, 12, 15, 18, 21, 24, 27)
# +1 to hit, +2 most health, harder blows, +1 on the checks their calling helps with; equal choices go in this order
PICKS = ("hit", "health", "harder", "check")
HARDER_MOST = 3  # how many of a member's picks may be harder blows
PICK_HEALTH = 2
POWER_PICK = "power:"
POWERS_MOST = 2  # how many of a member's picks may be a power


def picks_taken(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The picks a member has taken, in the order taken: each a path level and one of ``PICKS``."""
    raw = row.get("picks")
    return [{"level": int(pick["level"]), "pick": str(pick["pick"])} for pick in raw or ()
            if isinstance(pick, dict) and isinstance(pick.get("level"), int)
            and (str(pick.get("pick")) in PICKS or str(pick.get("pick")).startswith(POWER_PICK))] \
        if isinstance(raw, list) else []


def picks_waiting(row: Mapping[str, Any]) -> list[int]:
    """The path levels a member has reached and not yet picked at, lowest first (a member joining late has every one
    they have earned waiting)."""
    level = row.get("level")
    level = level if isinstance(level, int) and level > 0 else 1
    taken = {pick["level"] for pick in picks_taken(row)}
    return [mark for mark in PATH_LEVELS if mark <= level and mark not in taken]


def pick_count(row: Mapping[str, Any], pick: str) -> int:
    return sum(1 for taken in picks_taken(row) if taken["pick"] == pick)


def powers_held(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The powers a member has picked, as the world's tree wrote them, in the order picked."""
    raw = row.get("powers")
    return [dict(power) for power in raw if isinstance(power, dict) and power.get("ability_id")] if isinstance(raw, list) else []


def power_back_at(row: Mapping[str, Any], ability_id: str) -> int:
    """The minute of the campaign a member's power is theirs again outside a fight; 0 when it hasn't been used."""
    uses = row.get("power_uses")
    used = uses.get(ability_id) if isinstance(uses, dict) else None
    at = used.get("back_at") if isinstance(used, dict) else None
    return at if isinstance(at, int) and not isinstance(at, bool) else 0


__all__ = ["HARDER_MOST", "PATH_LEVELS", "PICKS", "PICK_HEALTH", "POWERS_MOST", "POWER_PICK", "pick_count", "picks_taken", "picks_waiting",
           "power_back_at", "powers_held"]
