"""Version 34 (docs/rpg/design/party.md, step 4): members' growth.

Each member row gains ``level``, the hero's less one (``fight.member_level``), as a member joining now would have; a
row that has one keeps it. Their health stays as version 33 made it: their calling's, at that same level.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.fighters import member_level


def upgrade_party_growth(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    player = _sections.player_state_of(simulation) if isinstance(simulation, dict) else None
    party = _sections.party_state_of(player) if isinstance(player, dict) else None
    if not isinstance(player, dict) or not isinstance(party, dict):
        return document
    raw = str(player.get("level") or "")
    level = member_level(int(raw) if raw.isdigit() else 1)
    for row in party.get("companions") or ():
        if isinstance(row, dict) and not row.get("level"):
            row["level"] = level
    return document


__all__ = ["upgrade_party_growth"]
