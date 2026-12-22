"""Version 68 (docs/rpg/design/delayed-consequences.md, section 7): the ``later_facts`` part, empty. Nothing waits yet,
and the world's facts keep their rows as they are: one with no number counts as the oldest.

Deterministic and idempotent: a simulation that has the part is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

LATER_FACTS = "later_facts"


def upgrade_later_facts(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(LATER_FACTS), dict):
        simulation[LATER_FACTS] = {}
    return document


__all__ = ["LATER_FACTS", "upgrade_later_facts"]
