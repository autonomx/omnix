"""Days let pass in one turn (docs/rpg/design/after-hollowmere-plan.md, section 2): that a stretch of them was lived, and
what has already stopped them."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .change_base import _Change

QUIET_EVERY = 7  # days: how often a quiet day, or a night at home, counts with one person while days pass


class DayStop(BaseModel):
    """A thing that has stopped the days: its kind and id, and how grave it was then (it stops them again only when it
    has grown worse)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: str = Field(min_length=1)
    id: str = Field(min_length=1)
    gravity: int = Field(default=0, ge=0)


class DayPassed(_Change):
    """The hero let time pass on ``day``: a stretch of days lived in one turn. ``whole`` when it was all of the day."""

    type: Literal["day_passed"] = "day_passed"
    day: int = Field(ge=0)
    whole: bool = False


class DaysStopped(_Change):
    """What has stopped the days and is still so, in place of what was kept: a thing no longer found is let go."""

    type: Literal["days_stopped"] = "days_stopped"
    stops: tuple[DayStop, ...] = ()
