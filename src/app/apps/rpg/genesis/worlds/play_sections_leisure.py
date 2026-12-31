"""The play section ``games`` (docs/rpg/design/leisure.md, sections 2.1 and 6): the games a world's people play. A
festival's ``contest`` names one of them (``belief.cultures[*].festivals[*]``, ``leisure_checks``)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from app.apps.rpg.rules.leisure import CHANCE, KINDS
from app.apps.rpg.rules.player.tree import ATTRIBUTES

from .play_sections_people import _Section

MOST_GAMES = 12
MOST_PLACES = 12


class WorldGame(_Section):
    """One game: how it is decided, what the hero brings to it, and where it is played if not everywhere."""

    id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9:_-]*$")
    name: str = Field(min_length=1, max_length=60)
    kind: Literal[*KINDS]  # type: ignore[valid-type]
    attribute: Literal[*ATTRIBUTES] | None = None  # type: ignore[valid-type]  # of the hero, in a game of skill or of the body
    weapon: str = Field(default="", max_length=40)  # the kind it is played with, as the bow in archery
    places: tuple[str, ...] = Field(default=(), max_length=MOST_PLACES)  # () for everywhere

    @model_validator(mode="after")
    def _of_its_kind(self) -> "WorldGame":
        if self.kind == CHANCE and (self.attribute or self.weapon):
            raise ValueError("a_game_of_chance_takes_no_attribute_and_no_weapon")
        if self.kind != CHANCE and self.attribute is None:
            raise ValueError("a_game_of_skill_or_of_the_body_needs_an_attribute")
        return self

    def kept(self) -> dict[str, Any]:
        """As the canon and a campaign's world hold it: what is left out isn't said."""
        return self.model_dump(mode="json", exclude_defaults=True)


__all__ = ["MOST_GAMES", "MOST_PLACES", "WorldGame"]
