"""What foraging finds on ground a wildfire has burnt (docs/rpg/design/living-nature.md, 4.3). Pure.

A step poorer from the day it burns until 60 days after the fire ended, then a step richer for 90 days: new growth.
Foraging for food and the trades' gathering of what grows (professions.md, 8) both read it here.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections, nature_book
from app.apps.rpg.rules.nature.course import DAY, events_of, taken_at
from app.apps.rpg.rules.nature.land import WILDFIRE

POORER_DAYS, RICHER_DAYS = 60, 90  # after the day the fire ended
STEP = 2  # a step of the forage's difficulty, as the season's (``weather.FORAGE_SHIFT``)
GROWS = frozenset({"timber", "medicine"})  # the goods of a ground that a fire takes, and that come again


def growth(simulation: Mapping[str, Any], place: str, minute: int) -> str:
    """"poorer" or "richer" for ground that burns or has burnt, "" for any other."""
    if any(event["kind"] == WILDFIRE and place in {row["place_id"] for row in taken_at(event, minute)}
           for event in events_of(simulation)):
        return "poorer"
    ended = _d(_d(_sections.nature_of(simulation)).get(nature_book.BURNT)).get(place)
    if ended is None:
        return ""
    since = minute // DAY - int(ended)
    return "poorer" if since < POORER_DAYS else "richer" if since < POORER_DAYS + RICHER_DAYS else ""


def forage(simulation: Mapping[str, Any], place: str, minute: int) -> int:
    """What it adds to a forage's difficulty."""
    return {"poorer": STEP, "richer": -STEP}.get(growth(simulation, place, minute), 0)


def forage_line(simulation: Mapping[str, Any], place: str, minute: int) -> str:
    """The same for the page: "" where nothing burnt."""
    return {"poorer": f"Foraging is harder (+{STEP}): this ground is burnt.",
            "richer": f"Foraging is easier (-{STEP}): new growth stands where the ground burnt.",
            }.get(growth(simulation, place, minute), "")


__all__ = ["GROWS", "POORER_DAYS", "RICHER_DAYS", "STEP", "forage", "forage_line", "growth"]
