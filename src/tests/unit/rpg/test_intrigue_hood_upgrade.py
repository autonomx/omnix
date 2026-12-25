"""A running campaign gets the hood on the stalls that sell one, and its stalls keep all they had
(docs/rpg/design/stealth-and-intrigue.md, sections 4 and 16)."""
from __future__ import annotations

import copy

from app.apps.rpg.rules.economy.ammunition_trade import with_ammunition
from app.apps.rpg.rules.economy.staples import HOOD, with_stalls
from app.apps.rpg.session.upgrades.intrigue import upgrade_intrigue

SHOP, FARM = "loc:shop", "loc:farm"


def _running() -> dict:
    """Two settlements: a tailor sells a cloak in the first; the hero's bow gives every stall its arrows."""
    world = with_stalls({
        "locations": {place: {"location_id": place, "name": place, "land": {"settlement": place, "kind": "town"}}
                      for place in (SHOP, FARM)},
        "providers": {"npc:tailor": {"provider_id": "npc:tailor", "provider_name": "Tailor", "location_id": SHOP}},
        "offers": {"npc:tailor": [{"offer_id": "cloak", "label": "Wool cloak", "price": {"silver": 9}, "effects": {
            "items_added": [{"item_id": "item:cloak", "name": "Wool cloak", "type": "clothing", "slot": "cloak"}]}}]},
        "item_definitions": {},
    })
    world["offers"] = {provider: [row for row in rows if row.get("offer_key") != "hood"]
                       for provider, rows in world["offers"].items()}
    bow = {"item_id": "bow", "name": "Yew bow", "type": "weapon", "kind": "bow", "ammunition": "arrow", "quantity": 1}
    return {"simulation_state": {"world_model": with_ammunition(world, pack=[bow])}}


def _keys(document: dict, place: str) -> list[str]:
    return [row["offer_key"] for row in document["simulation_state"]["world_model"]["offers"][f"stall:{place}"]]


def test_the_hood_joins_the_stall_beside_a_seller_of_clothes_and_no_shots_are_lost() -> None:
    before = _running()
    shots = [key for key in _keys(before, SHOP) if key.startswith("ammo:")]
    assert shots
    after = upgrade_intrigue(copy.deepcopy(before))
    assert _keys(after, SHOP) == [*_keys(before, SHOP), "hood"]
    assert _keys(after, FARM) == _keys(before, FARM)  # nobody there sells clothes
    assert after["simulation_state"]["world_model"]["item_definitions"][HOOD]["covers"] is True
    assert upgrade_intrigue(copy.deepcopy(after)) == after
