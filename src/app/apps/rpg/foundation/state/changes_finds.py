"""Changes of reading and of old stories (docs/rpg/design/finds-and-old-stories.md, section 7): a text read, a piece found,
a story known and told, and a thing known for what it is. One turn may hold several, always in this order."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from .change_base import _Change


class TextRead(_Change):
    """The hero read a text for the first time: from which thing (its lasting key) or inscription, where, and what that
    was called, which heads it among the hero's papers when the thing itself is long gone."""

    type: Literal["text_read"] = "text_read"
    text_id: str = Field(min_length=1, max_length=200)
    name: str = Field(default="", max_length=200)
    source: str = Field(default="", max_length=200)
    place_id: str = Field(default="", max_length=200)


class PieceFound(_Change):
    """A piece of an old story came to the hero, by the first of its sources that did."""

    type: Literal["piece_found"] = "piece_found"
    story_id: str = Field(min_length=1, max_length=200)
    piece_id: str = Field(min_length=1, max_length=200)
    source: str = Field(default="", max_length=200)
    place_id: str = Field(default="", max_length=200)


class StoryKnown(_Change):
    """The hero holds enough of an old story to know what happened, for the first time. ``opened``: the quest its
    fact opens, for the journal."""

    type: Literal["story_known"] = "story_known"
    story_id: str = Field(min_length=1, max_length=200)
    opened: str = Field(default="", max_length=200)


class StoryTold(_Change):
    """The hero told somebody it matters to what became of it (section 5.1): once for each person a story names.
    ``opened``: the quest that the fact of telling them opens, for the journal."""

    type: Literal["story_told"] = "story_told"
    story_id: str = Field(min_length=1, max_length=200)
    npc_id: str = Field(min_length=1, max_length=200)
    opened: str = Field(default="", max_length=200)


class ThingRecognized(_Change):
    """A thing of a story is known for what it is: its name and its description, wherever it lies, and nothing else."""

    type: Literal["thing_recognized"] = "thing_recognized"
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=600)


__all__ = ["PieceFound", "StoryKnown", "StoryTold", "TextRead", "ThingRecognized"]
