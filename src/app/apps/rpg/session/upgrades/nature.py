"""Version 78 (docs/rpg/design/living-nature.md, sections 6 and 10): the ``nature`` part, empty. A running campaign
keeps its own copy of the world's creatures, so none of them starts to move by it.

Deterministic and idempotent.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

NATURE = "nature"


def upgrade_nature(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(NATURE), dict):
        simulation[NATURE] = {}
    return document


__all__ = ["NATURE", "upgrade_nature"]
