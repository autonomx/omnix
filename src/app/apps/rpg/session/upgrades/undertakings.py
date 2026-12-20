"""Version 62 (docs/rpg/design/undertakings.md, section 14): the parts the world's own people's work and undertakings
are kept in, empty.

``jobs`` holds only work taken since the world was written, so an older campaign has none: everyone's work is still
what their day says (``rules/occupation.py``), guessed where their world marked nothing. A campaign keeps the world
revision it began with, so a world launched before its days were marked plays on with the guess.

Deterministic and idempotent: a simulation that has the parts is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

JOBS = "jobs"


def upgrade_undertakings(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(JOBS), dict):
        simulation[JOBS] = {}
    return document


__all__ = ["JOBS", "upgrade_undertakings"]
