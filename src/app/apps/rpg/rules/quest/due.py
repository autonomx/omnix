"""When a quest's time runs out, and how the hero is told of it (docs/rpg/design/dynamic-quests.md, 5).

A quest's own deadline runs from when it was taken; a story's stage's from its chapter's start; each without the time a
flood or a fire kept the hero from it (living-nature.md, 4.4). Pure.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l

DAY = 24 * 60


def stage_hours(steps: Sequence[Any], stage: int) -> float | None:
    """How long after its chapter's start a story's stage must be done, None for one with no deadline.

    A stage whose hours are no more than an earlier stage's was written as the time for that stage alone, so they come
    after the earlier one's: 48, 24 and 12 hours are 48, 72 and 84 from the start (the Hollowmere playtest: a stage of
    12 hours, reached in the 21st, failed the act on the turn it was reached)."""
    if not 0 <= stage < len(steps):
        return None
    total = 0.0
    for step in map(_d, steps[:stage + 1]):
        hours = float(step.get("deadline_hours") or 0)
        total = hours if hours > total else total + hours
    return total if _d(steps[stage]).get("deadline_hours") else None


def due_at(quest: Mapping[str, Any]) -> int | None:
    """The minute a quest taken up fails at if its open step isn't done, None when nothing runs."""
    accepted = quest.get("accepted_at_minute")
    if accepted is None:
        return None
    ends = []
    if quest.get("deadline_hours"):
        ends.append(int(accepted) + int(quest.get("held_minutes") or 0) + int(float(quest["deadline_hours"]) * 60))
    hours = (stage_hours(_l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0))
             if quest.get("story") is True else None)
    if hours:
        started = int(quest.get("chapter_started_at_minute", accepted))
        ends.append(started + int(quest.get("chapter_held_minutes") or 0) + int(hours * 60))
    return min(ends, default=None)


def due_told(quest: Mapping[str, Any], now: int) -> str:
    """Until when the hero has for a quest's open step: "You have until 14:30 tomorrow." ("" when nothing runs)."""
    at = due_at(quest)
    if at is None or at <= now:
        return ""
    days = at // DAY - now // DAY
    day = "today" if days == 0 else "tomorrow" if days == 1 else f"on day {at // DAY + 1}"
    return f"You have until {at % DAY // 60:02d}:{at % 60:02d} {day}."


def time_given(quest: Mapping[str, Any]) -> str:
    """How long a quest gives for its open step, as it is taken on: "You have 2 days for it." ("" for no deadline)."""
    at = due_at({**quest, "accepted_at_minute": 0, "chapter_started_at_minute": 0})
    if not at:
        return ""
    hours = at // 60
    many, unit = (hours // 24, "day") if hours >= 24 and hours % 24 == 0 else (hours, "hour")
    return f"You have {many} {unit}{'' if many == 1 else 's'} for it."


__all__ = ["due_at", "due_told", "stage_hours", "time_given"]
