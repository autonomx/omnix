"""Version 32 (docs/rpg/design/party.md, step 2): the bond.

Each member row gains its bond flags, unset: no warning given (``warned_at`` 0) and no offer made (``offer_made``
false). Each relation row gains its trust history, empty: the moves before this version were never kept. Leanings come
with profiles (the world's), not with the campaign.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.bond import tier

MEMBER_FLAGS = {"warned_at": 0, "offer_made": False}


def upgrade_party_bond(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    relations = simulation.get("relationship_state")
    if isinstance(relations, dict):
        for npc_id, row in list(relations.items()):
            if isinstance(row, dict) and "history" not in row:
                relations[npc_id] = {**row, "history": []}
    player = _sections.player_state_of(simulation)
    party = _sections.party_state_of(player) if isinstance(player, dict) else None
    if isinstance(party, dict) and isinstance(party.get("companions"), list):
        party["companions"] = [{**{key: value for key, value in MEMBER_FLAGS.items() if key not in row}, **row}
                               if isinstance(row, dict) else row for row in party["companions"]]
        _hide_member_numbers(document, party["companions"], relations if isinstance(relations, dict) else {})
    return document


def _hide_member_numbers(document: dict[str, Any], members: list[Any], relations: dict[str, Any]) -> None:
    state = document.get("state")
    if not isinstance(state, dict):
        return
    rows = state.get("relationships")
    if not isinstance(rows, list):
        return
    bonds: dict[str, int] = {}
    for row in members:
        if isinstance(row, dict) and row.get("name"):
            relation = relations.get(str(row.get("npc_id") or ""))
            try:
                bonds[str(row["name"])] = int((relation or {}).get("trust") or 0) if isinstance(relation, dict) else 0
            except (TypeError, ValueError):
                bonds[str(row["name"])] = 0
    state["relationships"] = [
        {"name": row["name"], "stance": tier(bonds[row["name"]]).capitalize(), "member": True}
        if isinstance(row, dict) and row.get("name") in bonds and not row.get("dead") else row for row in rows]


__all__ = ["MEMBER_FLAGS", "upgrade_party_bond"]
