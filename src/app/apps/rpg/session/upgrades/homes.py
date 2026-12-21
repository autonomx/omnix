"""Version 67 (docs/rpg/design/lives-that-change.md, section 3; undertakings.md, Q-720): the ``homes`` part, empty.
Nobody has moved and nobody holds goods of their own; nothing is said to have happened before.

Deterministic and idempotent: a simulation that has the part is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

HOMES = "homes"


def upgrade_homes(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(HOMES), dict):
        simulation[HOMES] = {}
    return document


__all__ = ["HOMES", "upgrade_homes"]
