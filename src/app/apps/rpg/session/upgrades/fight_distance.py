"""Version 35 (docs/rpg/design/combat.md, "Planned: combat depth", part 3): distance in a fight.

Each foe of an open fight gains ``engaged``, the party members it stands beside: every one of them still standing,
which is what a fight meant before distance. A foe that has one keeps it.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections


def upgrade_fight_distance(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.combat.distance import everyone_engaged

    simulation = _sections.simulation_state_of(document)
    combat = _sections.combat_state_of(simulation) if isinstance(simulation, dict) else None
    if isinstance(combat, dict) and combat.get("active") is True:
        everyone_engaged(combat)
    return document


__all__ = ["upgrade_fight_distance"]
