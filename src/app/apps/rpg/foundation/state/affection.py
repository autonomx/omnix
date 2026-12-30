"""Affection and a romance with the hero, as a relation row keeps them (docs/rpg/design/party.md, 10).

Beside the row's trust and apart from it: ``affection`` (0 to 100) and ``romance``, its stage, the day it was reached
(``since``), the day an ended romance may start again (``until``), the stage whose camp scene was last had
(``scene``), the day a quiet day let pass last counted (``quiet_day``), its last moves (``history``) and what the day's gains have counted so far (``today``). Shared by the reducer, the romance upgrade and the rules that read them.
"""
from __future__ import annotations

from typing import Any, Mapping

STAGES = ("none", "interested", "courting", "together", "committed")  # lowest first
AFFECTION_MOST = 100
QUIET_DAY = "quiet_day"  # the source of affection a whole day let pass together is (after-hollowmere-plan.md, 2)
ROMANCE_KEPT = 20  # a romance's moves kept on the row, newest last
# A romance's stage as a member's card and the narrator say it: words, never the number (party.md, 10).
STAGE_WORDS = {"interested": "Drawn to you", "courting": "Courting you", "together": "Together with you",
               "committed": "Bound to you by a vow"}


def romance_default() -> dict[str, Any]:
    """A relation row's romance before anything happened: no stage, no cooldown, nothing kept."""
    return {"stage": "none", "since": 0, "until": 0, "history": []}


def affection_held(row: Mapping[str, Any] | None) -> int:
    value = row.get("affection") if isinstance(row, Mapping) else 0
    return max(0, min(AFFECTION_MOST, int(value))) if isinstance(value, int) and not isinstance(value, bool) else 0


def romance_held(row: Mapping[str, Any] | None) -> dict[str, Any]:
    """The row's romance with every key there: its own values, the defaults for the rest."""
    held = row.get("romance") if isinstance(row, Mapping) else None
    held = held if isinstance(held, Mapping) else {}
    romance = {**romance_default(),
               **{key: value for key, value in held.items() if key in {"since", "until", "today", "scene", "quiet_day"}}}
    stage = held.get("stage")
    romance["stage"] = stage if stage in STAGES else "none"
    romance["history"] = [dict(row) for row in held.get("history") or () if isinstance(row, Mapping)]
    return romance


def gained_today(row: Mapping[str, Any] | None, day: int) -> tuple[int, frozenset[str]]:
    """What the day's affection gains came to, and the sources already counted today (a loss counts its source)."""
    today = romance_held(row).get("today")
    if not isinstance(today, Mapping) or today.get("day") != day:
        return 0, frozenset()
    return int(today.get("gained") or 0), frozenset(str(source) for source in today.get("sources") or ())


__all__ = ["AFFECTION_MOST", "QUIET_DAY", "ROMANCE_KEPT", "STAGES", "STAGE_WORDS", "affection_held", "gained_today", "romance_default",
           "romance_held"]
