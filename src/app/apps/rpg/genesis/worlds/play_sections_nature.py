"""What a world says of its living nature (living-nature.md, 9), as its play sections hold it."""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER
from app.apps.rpg.rules.ecology import SiteKind, Terrain

from .play_sections_people import _Section

Season = Literal[SEASON_ORDER]  # type: ignore[valid-type]


class SeasonalGrounds(_Section):
    """Where a creature goes in some seasons (living-nature.md, 3.1): what it names stands in place of the creature's
    own, what it leaves out stays."""

    seasons: tuple[Season, ...] = Field(min_length=1, max_length=len(SEASON_ORDER))
    terrains: tuple[Terrain, ...] = ()
    site_kinds: tuple[SiteKind, ...] = ()
    regions: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _somewhere(self) -> "SeasonalGrounds":
        if not (self.terrains or self.site_kinds or self.regions):
            raise ValueError("creature_grounds_name_nowhere")
        return self


__all__ = ["Season", "SeasonalGrounds"]
