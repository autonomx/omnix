"""Who is in the party (party.md): the member rows, read in one place, and the party's size limit.

Pure reads of the campaign. ``all_members`` is every row; the size limit is ``party_state.max_size`` (the one
source, read by the joining rule and the reducer alike).
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.foundation.state import access as _sections

DEFAULT_SIZE = 3  # members besides the hero (party.md, section 3)
FRIEND = 40  # the bond a member is a friend at (party.md, 2)


def _party(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))


def all_members(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every member row, in the order they joined."""
    return [_d(row) for row in _l(_party(simulation).get("companions"))]


def member(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any] | None:
    return next((row for row in all_members(simulation) if row.get("npc_id") == npc_id), None)


def limit(simulation: Mapping[str, Any]) -> int:
    """How many members the party holds besides the hero."""
    return int(_party(simulation).get("max_size") or DEFAULT_SIZE)


def person(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's world record with their campaign index row over it."""
    world = _d(_sections.world_model_of(simulation))
    return {**_d(_d(world.get("npcs")).get(npc_id)), **_d(_d(_sections.npc_index_of(simulation)).get(npc_id))}


__all__ = ["DEFAULT_SIZE", "FRIEND", "all_members", "limit", "member", "person"]
