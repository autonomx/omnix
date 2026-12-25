"""How many stories the hero may have under way at once, which of them count, and why another has no room
(dynamic-quests.md, 6; deep-quests.md, 2). One answer for the hero's own asking, a broker's job, a lead and a
director. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.reads import quest_id_of as _quest_id, quest_rows as _quests

MAX_ACTIVE_STORIES = 2  # story quests under way at once (dynamic-quests.md, 6); inactive ones do not count
STORY_LIMIT = (f"You already have {MAX_ACTIVE_STORIES} stories under way; set one aside or finish one first.")


def _limited(quest: Mapping[str, Any]) -> bool:
    """A story the limit holds back: not a story thread's act (main-story.md, 3), not a member's own (party.md, 7)."""
    return bool(quest.get("story")) and not isinstance(quest.get("arc"), Mapping) and not quest.get("personal_of")


def active_stories(quests: list[dict[str, Any]]) -> int:
    """Stories under way: active ones, and a player's own held quest, taken already (director-quests.md)."""
    # A story thread's act counts toward no limit of the stories' (main-story.md, 3).
    return sum(1 for row in quests if under_way(row) and not isinstance(row.get("arc"), Mapping))


def no_room(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Why a quest can't be under way now: too many stories are, each named (deep-quests.md, 2). "" when it can."""
    quests = _quests(simulation)
    if not _limited(quest) or active_stories(quests) < MAX_ACTIVE_STORIES:
        return ""
    names = [_s(row.get("title")) or _quest_id(row) for row in quests
             if under_way(row) and not isinstance(row.get("arc"), Mapping)]
    return f"{STORY_LIMIT} Under way: {', '.join(names)}."


def under_way(row: Mapping[str, Any]) -> bool:
    """A story counted against the stories under way: active, waiting for a chapter it will resume active from (its
    next chapter brings it back active), or a director's held one (it is taken already). A member's own story
    counts toward none (party.md, 7)."""
    status = _s(row.get("status"))
    return row.get("story") is True and not _s(row.get("personal_of")) and (
        status == "active"
        or status == "awaiting_chapter" and _s(row.get("resumes_as")) != "inactive"
        or status == "held" and _s(row.get("director")) == "player")


__all__ = ["MAX_ACTIVE_STORIES", "STORY_LIMIT", "active_stories", "no_room", "under_way"]
