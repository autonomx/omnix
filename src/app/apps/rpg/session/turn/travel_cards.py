"""The cards a journey offers at a door the hero may not go through (crime-and-law.md, section 6)."""
from __future__ import annotations

from typing import Any


def entry_cards(place_id: str, name: str) -> tuple[Any, ...]:
    """Asked first at a door the hero may not go through: go in anyway, or sneak in."""
    from app.apps.rpg.session.turn.suggestions import card

    go = card("Go in anyway", f"go into {name} anyway", "move", place_id)
    sneak = card("Sneak in", f"sneak into {name}", "move", place_id)
    return (go.model_copy(update={"action": {**go.action, "enter": "open"}}),
            sneak.model_copy(update={"action": {**sneak.action, "enter": "sneak"}}))


__all__ = ["entry_cards"]
