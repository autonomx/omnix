"""Version 36 (docs/rpg/design/party.md, step 5): the party's voice.

``party_state`` gains ``pair_regard``: for each pair of members travelling with the hero, what their leanings make of
each other (``pairs.baseline``); a pair already there keeps its value. No ultimatum is open.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.party_book import active_members


def upgrade_party_voice(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.party.pairs import baseline, key

    simulation = _sections.simulation_state_of(document)
    player = _sections.player_state_of(simulation) if isinstance(simulation, dict) else None
    party = _sections.party_state_of(player) if isinstance(player, dict) else None
    if not isinstance(party, dict):
        return document
    members = sorted(str(row.get("npc_id") or "") for row in active_members(simulation))
    pairs = dict(party.get("pair_regard") or {})
    for first, second in combinations([npc_id for npc_id in members if npc_id], 2):
        pairs.setdefault(key(first, second), baseline(simulation, first, second))
    if pairs:
        party["pair_regard"] = pairs
    return document


__all__ = ["upgrade_party_voice"]
