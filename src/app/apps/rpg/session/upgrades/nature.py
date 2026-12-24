"""Version 80 (docs/rpg/design/living-nature.md, sections 6 and 10): the ``nature`` part, empty, and the new check
``handle`` in what an ability held or readied helps, where it helps every other check. A running campaign keeps its own
copy of the world's creatures, so none of them starts to move by it.

Deterministic and idempotent.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections

NATURE = "nature"
HANDLE = "handle"
# Every check there was before this version: a list that holds them all was "any check".
BEFORE = frozenset({"climb", "deceive", "haggle", "intimidate", "medicine", "notice", "persuade", "pick_lock", "recall_lore",
                    "search", "sneak", "steal"})


def upgrade_nature(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get(NATURE), dict):
        simulation[NATURE] = {}
    held = _d(_d(_sections.player_state_of(_d(simulation))).get("held_abilities"))
    for row in (held.get("sustained"), *_d(held.get("readied")).values()):
        helps = _d(row).get("helps")
        if isinstance(helps, dict) and HANDLE not in helps and BEFORE <= set(helps):
            helps[HANDLE] = min(helps[kind] for kind in BEFORE)
    return document


__all__ = ["NATURE", "upgrade_nature"]
