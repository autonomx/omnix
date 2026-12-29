"""The world's people with each other, day by day (docs/rpg/design/social-life.md, section 11). Pure.

The scheduler (``session/turn/world_tick.py``) calls these in the day's turn-over, on both sides of undertakings'
part: ``ended`` first (what came of the day that ends, ties fading, private things forgotten), then undertakings' troubles and choosing, then
``begun`` (the new day's meetings). With People's social life off, nothing here moves.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.settings import social
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.social.meetings import plan
from app.apps.rpg.rules.social.telling import forgotten
from app.apps.rpg.rules.social.together import came_of_folded

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest


def ended(simulation: Mapping[str, Any], day: int, towns: Nearest | None = None) -> list[StateChange]:
    """At the turn-over into ``day``: what came of the day that ends (its meetings and chance encounters), then the
    ties that fade."""
    if not social(simulation):
        return []
    came, now = came_of_folded(simulation, day - 1, towns) if day > 0 else ([], simulation)
    # what fades is read after what came of the day (on its trial): a side renewed today doesn't
    return [*came, *ties.faded(now, day), *forgotten(now, day)]


def begun(simulation: Mapping[str, Any], day: int, towns: Nearest | None = None) -> list[StateChange]:
    """The new day's meetings, after undertakings have planned theirs (their steps rank above a meeting)."""
    return plan(simulation, day, towns)


__all__ = ["begun", "ended"]
