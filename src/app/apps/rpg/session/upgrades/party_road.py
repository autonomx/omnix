"""Version 33 (docs/rpg/design/party.md, step 3): the party on the road.

The party's size becomes the campaign's ``party_size`` setting: a ``party_state.max_size`` other than the default 3
moves into the settings (held to the setting's 2 to 5), and ``max_size`` is dropped. Every member stays active: no
member row gains ``waiting_at``, which only an order to wait sets.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

SIZES = (2, 5)  # the setting's least and most


def upgrade_party_road(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    player = _sections.player_state_of(simulation)
    party = _sections.party_state_of(player) if isinstance(player, dict) else None
    if not isinstance(party, dict) or "max_size" not in party:
        return document
    try:
        size = int(party.pop("max_size"))
    except (TypeError, ValueError):
        size = 3
    if size != 3:
        rules = _sections.campaign_rules_of(simulation)
        rules = rules if isinstance(rules, dict) else {}
        settings = rules.get("settings") if isinstance(rules.get("settings"), dict) else {}
        settings.setdefault("party_size", str(min(max(size, SIZES[0]), SIZES[1])))
        rules["settings"] = settings
        simulation["campaign_rules"] = rules
    return document


__all__ = ["SIZES", "upgrade_party_road"]
