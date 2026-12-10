"""Version 31 (docs/rpg/design/party.md, step 1): joining for real.

Every member a campaign already has becomes a ``companion`` (no wage, joined for no quest, at minute 0), as a launch's
members and those who joined at a word did. A member row's own ``trust`` (a launch's) seeds the person's relation row
when that row holds no trust of its own, and is dropped: the bond has one store, the relation row (party.md, 2).
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

MEMBER_DEFAULTS = {"kind": "companion", "wage": 0, "joined_for": "", "joined_at": 0}


def upgrade_party_joining(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    player = _sections.player_state_of(simulation)
    party = _sections.party_state_of(player) if isinstance(player, dict) else None
    if not isinstance(party, dict) or not isinstance(party.get("companions"), list):
        return document
    relations = simulation.get("relationship_state")
    if not isinstance(relations, dict):
        relations = None
    rows = []
    for row in party["companions"]:
        if not isinstance(row, dict):
            rows.append(row)
            continue
        member = {**{key: value for key, value in MEMBER_DEFAULTS.items() if key not in row}, **row}
        trust = member.pop("trust", None)
        npc_id = str(member.get("npc_id") or "")
        if isinstance(trust, int) and not isinstance(trust, bool) and npc_id:
            if relations is None:
                relations = simulation["relationship_state"] = {}
            relation = relations.get(npc_id)
            relation = dict(relation) if isinstance(relation, dict) else {}
            if not isinstance(relation.get("trust"), int):
                relations[npc_id] = {**relation, "trust": trust}
        rows.append(member)
    party["companions"] = rows
    return document


__all__ = ["MEMBER_DEFAULTS", "upgrade_party_joining"]
