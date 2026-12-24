"""Version 74 (docs/rpg/design/building-and-places.md, section 14): the ``place_works`` part, empty. Every building of
an older campaign is sound, and nothing was built or taken down.

Deterministic and idempotent: a simulation that has the part is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

PLACE_WORKS = "place_works"


def upgrade_place_works(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(PLACE_WORKS), dict):
        simulation[PLACE_WORKS] = {}
    return document


__all__ = ["PLACE_WORKS", "upgrade_place_works"]
