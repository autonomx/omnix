"""A member's companion path (party.md, 5): one pick at each of levels 3, 5, 7 and 9, each a numbers row. Named once
here, for the rules (``rules/party/paths.py``), the reducer and the party card. A member row keeps its picks as
``picks`` ([{"level": 3, "pick": "hit"}]) and ``choose_own`` once the player lets them choose; a row with neither has
taken none.
"""
from __future__ import annotations

from typing import Any, Mapping

PATH_LEVELS = (3, 5, 7, 9)
PICKS = ("hit", "health", "check")  # +1 to hit, +2 most health, +1 on the checks their calling helps with
PICK_HEALTH = 2


def picks_taken(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The picks a member has taken, in the order taken: each a path level and one of ``PICKS``."""
    raw = row.get("picks")
    return [{"level": int(pick["level"]), "pick": str(pick["pick"])} for pick in raw or ()
            if isinstance(pick, dict) and str(pick.get("pick")) in PICKS and isinstance(pick.get("level"), int)] \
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


__all__ = ["PATH_LEVELS", "PICKS", "PICK_HEALTH", "pick_count", "picks_taken", "picks_waiting"]
