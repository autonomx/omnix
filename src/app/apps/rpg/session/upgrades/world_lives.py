"""Version 55 (docs/rpg/design/living-world.md, section 11): ``family.lives``, empty.

The world's people's own lives keep their season cursors and the world's terms there. An upgraded campaign starts
with none: no word, tie, person or age changes, and no event is made for the past. Its World lives setting reads Off
(the setting's default) until the player turns it on; a new game starts it On.

Deterministic and idempotent: a family section that has the key is left alone; a document with no family section is
left alone (version 51's upgrade makes one).
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

KEY = "lives"


def upgrade_world_lives(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    family = _sections.family_of(simulation) if isinstance(simulation, dict) else None
    if isinstance(family, dict) and not isinstance(family.get(KEY), dict):
        family[KEY] = {}
    return document


__all__ = ["KEY", "upgrade_world_lives"]
