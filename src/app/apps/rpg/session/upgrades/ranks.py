"""Version 41 (docs/rpg/design/enemies.md, step 4): ranks, affixes and the record of the world's creatures.

The creatures of a fight in progress are ``normal``, with no affixes; their numbers are unchanged. The campaign gets
an empty ``ecology`` section (no champion met yet, no champion's name used). Definitions name no family, rank or
champions' names until an author writes them.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections


def upgrade_ranks(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    participants = _d(_sections.combat_state_of(simulation)).get("participants")
    for row in (participants.values() if isinstance(participants, dict) else ()):
        if isinstance(row, dict) and _s(row.get("side")) == "enemy" and _s(row.get("kind")) != "person":
            row.setdefault("rank", "normal")
            row.setdefault("affixes", [])
    if not isinstance(simulation.get("ecology"), dict):
        simulation["ecology"] = {}
    return document


__all__ = ["upgrade_ranks"]
