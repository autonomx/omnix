"""Version 58 (docs/rpg/design/action-points.md, section 7): the hero's turns played, beside the commands counted.

``state.played_turns`` starts at the number ``turn_count`` has, so every cooldown, the last peak and the last event stand
where they were. Deterministic and idempotent: a document that counts them is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections


def upgrade_played_turns(document: dict[str, Any]) -> dict[str, Any]:
    state = document.get("state")
    if isinstance(state, dict) and not isinstance(state.get("played_turns"), int):
        state["played_turns"] = _sections.turn_count_of(document)
    return document


__all__ = ["upgrade_played_turns"]
