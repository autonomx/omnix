"""Version 73 (docs/rpg/design/fight-tactics.md, 3 and 13): squares for everybody in a fight on the map.

An open fight whose foes stand on squares says so itself (``on_grid``), and what each row kept of the hero's reach
(``in_reach``) goes: it is read from the squares now. Nobody is given a square here, since an upgrade has no map; whoever
has none, the companions first of all, gets one as the hero's next command begins.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections


def upgrade_fight_squares(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    combat = _sections.combat_state_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(combat, dict):
        return document
    people = combat.get("participants")
    rows = [row for row in (people.values() if isinstance(people, dict) else ()) if isinstance(row, dict)]
    for row in rows:
        row.pop("in_reach", None)
    if combat.get("active") is True and not combat.get("off_grid") and any(isinstance(row.get("cell"), list) for row in rows):
        combat["on_grid"] = True
    return document


__all__ = ["upgrade_fight_squares"]
