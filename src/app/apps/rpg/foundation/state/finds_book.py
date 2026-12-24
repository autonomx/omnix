"""The ``finds`` part (docs/rpg/design/finds-and-old-stories.md, section 7): what the hero read, and the old stories they
came upon. Absent until first used. Written through the reducer alone; what a change does to the part is here. Pure.

- ``read``: by text, the ``minute`` it was read first, where (``at``) and what it was read from (``name``);
- ``stories``: by story, its ``pieces`` (by piece, the minute it was found), ``at``, the place where the first of them was
  that was found in a place, ``known_at`` once enough of them are held, ``told`` (by person, the minute they were told)
  and ``opened``, the quest that came of it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from .changes_finds import PieceFound, StoryKnown, StoryTold, TextRead

READ, STORIES = "read", "stories"
PIECES, AT, KNOWN_AT, TOLD, OPENED = "pieces", "at", "known_at", "told", "opened"
FINDS_CHANGES = (TextRead, PieceFound, StoryKnown, StoryTold)


class FindsRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def apply(part: Mapping[str, Any] | None, change: Any, *, minute: int) -> dict[str, Any]:
    raw = _d(part)
    read, stories = dict(_d(raw.get(READ))), dict(_d(raw.get(STORIES)))
    if isinstance(change, TextRead):
        if change.text_id in read:
            raise FindsRefused(f"{change.text_id} was read already")
        read[change.text_id] = {"minute": minute, "at": change.place_id, "name": change.name}
        return {READ: read, STORIES: stories}
    story = dict(_d(stories.get(change.story_id)))
    if isinstance(change, PieceFound):
        pieces = dict(_d(story.get(PIECES)))
        if change.piece_id in pieces:
            raise FindsRefused(f"{change.piece_id} of {change.story_id} was found already")
        story[PIECES] = {**pieces, change.piece_id: minute}
        if change.place_id and not story.get(AT):
            story[AT] = change.place_id
    elif isinstance(change, StoryKnown):
        if KNOWN_AT in story:
            raise FindsRefused(f"{change.story_id} is known already")
        story = {**story, KNOWN_AT: minute, **({OPENED: change.opened} if change.opened else {})}
    else:
        told = dict(_d(story.get(TOLD)))
        if KNOWN_AT not in story:
            raise FindsRefused(f"{change.story_id} isn't known: nobody can be told of it")
        if change.npc_id in told:
            raise FindsRefused(f"{change.npc_id} was told of {change.story_id} already")
        story[TOLD] = {**told, change.npc_id: minute}
        if change.opened and not story.get(OPENED):
            story[OPENED] = change.opened
    stories[change.story_id] = story
    return {READ: read, STORIES: stories}


__all__ = ["AT", "FINDS_CHANGES", "FindsRefused", "KNOWN_AT", "OPENED", "PIECES", "READ", "STORIES", "TOLD", "apply"]
