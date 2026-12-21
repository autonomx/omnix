"""Version 66 (docs/rpg/design/npc-lives.md, section 10): the ``aspirations`` part, empty. Nobody's aspiration has been
acted on or told, no trade learned and no lesson agreed; nothing is said to have happened before.

Deterministic and idempotent: a simulation that has the part is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

ASPIRATIONS = "aspirations"


def upgrade_aspirations(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(ASPIRATIONS), dict):
        simulation[ASPIRATIONS] = {}
    return document


__all__ = ["ASPIRATIONS", "upgrade_aspirations"]
