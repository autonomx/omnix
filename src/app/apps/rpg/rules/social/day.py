"""The world's people with each other, day by day (docs/rpg/design/social-life.md, section 11). Pure.

The scheduler (``session/turn/world_tick.py``) calls these in the day's turn-over, on both sides of undertakings'
part: ``ended`` first (what came of the day that ends: ties fading), then undertakings' troubles and choosing, then
``begun`` (the new day's meetings, step 2). With People's social life off, nothing here moves.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.social import ties


def ended(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    from app.apps.rpg.rules.settings import social

    if not social(simulation):
        return []
    return ties.faded(simulation, day)


__all__ = ["ended"]
