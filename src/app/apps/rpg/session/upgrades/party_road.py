"""Version 33 (docs/rpg/design/party.md, step 3): the party on the road.

The party's size becomes the campaign's ``party_size`` setting: a ``party_state.max_size`` other than the default 3
moves into the settings (held to the setting's 2 to 5), and ``max_size`` is dropped. Every member stays active: no
member row gains ``waiting_at``, which only an order to wait sets. A member's health becomes their calling's (party.md,
4: it was 100 for everyone), keeping the same share of it, and one who had any keeps at least 1.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

SIZES = (2, 5)  # the setting's least and most


def _rescaled(document: dict[str, Any], simulation: dict[str, Any], player: dict[str, Any],
              party: dict[str, Any]) -> None:
    from app.apps.rpg.rules.combat.fighters import member_health, member_level

    world = _sections.world_model_of(simulation)
    people = world.get("npcs") if isinstance(world, dict) and isinstance(world.get("npcs"), dict) else {}
    level = member_level(int(player.get("level") or 1) if str(player.get("level") or "").isdigit() else 1)
    for row in party.get("companions") or ():
        if not isinstance(row, dict) or not row.get("npc_id"):
            continue
        record = people.get(row["npc_id"]) if isinstance(people.get(row["npc_id"]), dict) else {"role": row.get("role")}
        most = member_health(record, level)
        try:
            old_most, old = max(1, int(row.get("max_hp") or 100)), max(0, int(row.get("hp") or 0))
        except (TypeError, ValueError):
            old_most, old = 100, 100
        row["max_hp"] = most
        row["hp"] = min(most, max(1, round(old * most / old_most))) if old > 0 else 0
        shown = document.get("state") if isinstance(document.get("state"), dict) else {}
        for card in shown.get("party") or ():  # the play screen's party card shows the same numbers
            if isinstance(card, dict) and card.get("npc_id") == row["npc_id"]:
                card.update(hp=row["hp"], max_hp=most)


def upgrade_party_road(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    player = _sections.player_state_of(simulation)
    party = _sections.party_state_of(player) if isinstance(player, dict) else None
    if not isinstance(party, dict):
        return document
    _rescaled(document, simulation, player, party)
    if "max_size" not in party:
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
