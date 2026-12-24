"""The play sections ``texts`` and ``old_stories`` (docs/rpg/design/finds-and-old-stories.md, sections 3.1, 4.1 and 6):
a world's written words, kept apart from everything that carries them, and what happened long ago in its places, in the
pieces it is found by. What they say of the world's people, places and things is ``find_checks``'s to judge."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.apps.rpg.rules.finds import FORMS

from .play_sections_people import _Section

Id = Annotated[str, Field(min_length=1, max_length=200)]
MOST_WORDS = 600  # what fits one page of the screen, and one quotation in a prompt
MOST_REGARD = 15


class WrittenText(_Section):
    """The words of a thing or an inscription, and what the screen draws them on."""

    form: Literal[*FORMS] = "letter"
    text: str = Field(min_length=1, max_length=MOST_WORDS)


class PieceSource(_Section):
    """Where a piece is found: the same names as a clue's sources (deep-quests.md, 4)."""

    kind: Literal["spot", "place", "inscription", "thing", "person"]
    id: Id
    way: Literal["", "notice"] = ""
    fact: str = Field(default="", max_length=120)
    line: str = Field(default="", max_length=400)

    @model_validator(mode="after")
    def _holds(self) -> "PieceSource":
        if bool(self.fact) != (self.kind == "person"):
            raise ValueError("a person gives a piece by the fact they let the hero know, and nothing else has one")
        if self.way and self.kind != "place":
            raise ValueError("only a place has a way")
        return self


class StoryPiece(_Section):
    id: Id
    sources: tuple[PieceSource, ...] = Field(min_length=1, max_length=6)
    log: str = Field(min_length=1, max_length=240)
    line: str = Field(default="", max_length=400)


_COMES = {"tell": (("npc", "line"), ("regard", "fact", "memory")), "knows": (("entry",), ()), "fact": (("fact",), ()),
          "recognized": (("thing", "name", "description"), ())}


class ComesOf(_Section):
    """One thing that comes of a story known (section 6)."""

    kind: Literal["tell", "knows", "fact", "recognized"]
    npc: str = Field(default="", max_length=200)
    entry: str = Field(default="", max_length=200)
    fact: str = Field(default="", max_length=120)
    thing: str = Field(default="", max_length=200)
    name: str = Field(default="", max_length=120)
    line: str = Field(default="", max_length=400)
    description: str = Field(default="", max_length=400)
    memory: str = Field(default="", max_length=240)
    regard: int = Field(default=0, ge=-MOST_REGARD, le=MOST_REGARD)

    @model_validator(mode="after")
    def _holds(self) -> "ComesOf":
        needs, may = _COMES[self.kind]
        missing = [key for key in needs if not getattr(self, key)]
        if missing:
            raise ValueError(f"{self.kind} needs its {' and '.join(missing)}")
        extra = [key for key in ("npc", "entry", "fact", "thing", "name", "line", "description", "memory", "regard")
                 if getattr(self, key) and key not in (*needs, *may)]
        if extra:
            raise ValueError(f"{self.kind} has no {' and no '.join(extra)}")
        return self


class OldStory(_Section):
    id: Id
    name: str = Field(min_length=1, max_length=120)
    truth: str = Field(min_length=1, max_length=600)
    about: tuple[Id, ...] = Field(default=(), max_length=6)
    pieces: tuple[StoryPiece, ...] = Field(min_length=2, max_length=5)
    enough: tuple[tuple[Id, ...], ...] = Field(min_length=1, max_length=6)
    told: str = Field(min_length=1, max_length=900)
    comes_of_it: tuple[ComesOf, ...] = Field(default=(), max_length=3)


__all__ = ["ComesOf", "MOST_WORDS", "OldStory", "PieceSource", "StoryPiece", "WrittenText"]
