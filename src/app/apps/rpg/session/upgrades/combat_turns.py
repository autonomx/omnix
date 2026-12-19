"""Version 59 (edge-reactions-and-sustain.md, 6): an open fight's lost turn belongs to the fighter who owes it.

Deterministic and idempotent: an upgraded fight holds no old note, and is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections


def upgrade_combat_turns(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.combat.lost_turns import from_the_old_note

    simulation = _sections.simulation_state_of(document)
    combat = _sections.combat_state_of(simulation) if isinstance(simulation, dict) else None
    if isinstance(combat, dict):
        from_the_old_note(combat)
    return document


__all__ = ["upgrade_combat_turns"]
