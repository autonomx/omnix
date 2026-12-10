"""Version 37 (docs/rpg/design/party.md, step 8): romance.

Every person who has a relation row gains affection 0 and a romance at stage ``none``, with no cooldown and nothing
kept; a row that has them already keeps its own. ``romance`` and ``exclusive`` come with profiles (the world's), not
with the campaign. A campaign whose romance setting is Off carries the fields too, at their defaults.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.affection import romance_default


def upgrade_romance(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    relations = simulation.get("relationship_state") if isinstance(simulation, dict) else None
    if not isinstance(relations, dict):
        return document
    for npc_id, row in list(relations.items()):
        if isinstance(row, dict):
            relations[npc_id] = {**row, "affection": row.get("affection", 0),
                                 "romance": row["romance"] if isinstance(row.get("romance"), dict) else romance_default()}
    return document


__all__ = ["upgrade_romance"]
