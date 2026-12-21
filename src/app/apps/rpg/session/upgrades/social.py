"""Version 65 (docs/rpg/design/social-life.md, section 11): the ``social`` part, empty. Nobody's ties have moved yet,
no meeting is planned and nothing private has been heard; nothing is said to have happened before.

Deterministic and idempotent: a simulation that has the part is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

SOCIAL = "social"


def upgrade_social(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(SOCIAL), dict):
        simulation[SOCIAL] = {}
    return document


__all__ = ["SOCIAL", "upgrade_social"]
