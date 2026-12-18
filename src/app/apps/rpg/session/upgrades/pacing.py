"""Version 57 (docs/rpg/design/takes-inspector-pacing-settings.md, part 3): the story's pace in the ``direction`` section.

The run of idle turns starts at 0, whatever the campaign's last turns were, and no peak is kept: the first fight, quest
or story to end sets one. Deterministic and idempotent: a section that counts a run is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

KEY = "direction"


def upgrade_pacing(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        held = simulation.get(KEY)
        held = held if isinstance(held, dict) else {}
        if not isinstance(held.get("idle_run"), int):
            simulation[KEY] = {**held, "idle_run": 0}
    return document


__all__ = ["KEY", "upgrade_pacing"]
