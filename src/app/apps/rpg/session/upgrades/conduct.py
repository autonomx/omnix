"""Version 68 (docs/rpg/design/conduct-and-character.md, section 8, Q-802): the ``conduct`` part. An old campaign starts
in the middle with an empty list, and counts from the day it was upgraded: its past deeds are only partly on the record,
and half a past would be a wrong one. Its two settings keep their defaults (``rules/settings.py``): *Your character*
Shown, *People can change* Off, since its people are already known to the player.

Deterministic and idempotent: a simulation that has the part is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

CONDUCT = "conduct"


def upgrade_conduct(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules import routines

    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(CONDUCT), dict):
        simulation[CONDUCT] = {"since": routines.clock(simulation) // routines.MINUTES_PER_DAY}
    return document


__all__ = ["CONDUCT", "upgrade_conduct"]
