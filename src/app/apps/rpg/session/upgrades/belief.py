"""Version 56 (docs/rpg/design/belief-and-culture.md, section 15): the ``belief`` section, empty.

The hero holds no creed, keeps no rites and holds no sanctuary; no bloc is marked ``devout`` (absent is not devout);
nothing about the world's people's belief is stored, since it is derived. A campaign keeps the world revision it began
with, so a campaign begun before its world had creeds plays on without them. Its Customs and faith setting reads Light
(the setting's default) until the player changes it; a new game starts at Usual.

Deterministic and idempotent: a simulation that has the section is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

KEY = "belief"


def upgrade_belief(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(KEY), dict):
        simulation[KEY] = {}
    return document


__all__ = ["KEY", "upgrade_belief"]
