"""Gear handed to a member (docs/rpg/design/party.md, section 5): a weapon, armour and one trinket leave the pack for
the member's own slots and stay the hero's; what the hero lent comes back when taken back or when the member leaves,
and their own things stay theirs. The fight reads the armour they wear."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import CompanionEquipped, CompanionGearReturned, CompanionLeft
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.combat.fight import _worn_armor
from app.apps.rpg.rules.interactions.items import hand_to_member, member_slot, take_back
from tests.unit.rpg.test_party_growth import _dace, _with_dace
from tests.unit.rpg.test_wayside_encounters import _sim

SWORD = {"item_id": "item:iron_sword", "name": "Iron Sword", "qty": 1, "category": "weapon"}
MAIL = {"item_id": "item:chain_mail", "name": "Chain Mail", "qty": 2, "category": "armor",
        "equipment": {"slot": "body", "stats": {"armor": 3}},
        "gear": {"definition_id": "def:chain_mail", "kind": "medium_armour", "slot": "body",  # its snapshot (v43)
                 "table": [{"from": 1, "to": 20, "stats": {"armor": 3}}]}}
BREAD = {"item_id": "item:bread", "name": "Bread", "qty": 1, "category": "food"}
AMULET = {"item_id": "item:amulet", "name": "Bone Amulet", "qty": 1, "category": "trinket"}


def _armed() -> dict:
    document = _with_dace(level=3)
    _sim(document)["player_state"]["inventory_state"] = {
        "items": [dict(SWORD), dict(MAIL), dict(BREAD), dict(AMULET)], "equipment": {"main_hand": "item:iron_sword"}}
    return document


def _pack(document: dict) -> dict[str, int]:
    return {row["item_id"]: row["qty"] for row in _sim(document)["player_state"]["inventory_state"]["items"]}


def test_a_member_wears_a_weapon_armour_and_a_trinket_and_nothing_else() -> None:
    simulation = _sim(_armed())
    assert [member_slot(simulation, item) for item in (SWORD, MAIL, BREAD, AMULET)] == [
        "weapon", "armour", "", "trinket"]
    refused = hand_to_member(simulation, "item:bread", "npc:dace")
    assert refused.refused and refused.lines == ["Dace can take a weapon, armour or a trinket from you, not the Bread."]
    assert hand_to_member(simulation, "item:iron_sword", "npc:nobody").refused


def test_handing_over_moves_one_from_the_pack_marked_the_heros_and_the_hero_stops_wielding_it() -> None:
    document = _armed()
    handed = hand_to_member(_sim(document), "item:iron_sword", "npc:dace")
    assert handed.changes == [CompanionEquipped(npc_id="npc:dace", item_id="item:iron_sword", slot="weapon")]
    assert handed.lines == ["You hand Dace the Iron Sword."]
    after = reduce(document, handed.changes)[0]
    assert "item:iron_sword" not in _pack(after)
    assert _sim(after)["player_state"]["inventory_state"]["equipment"] == {}  # no longer the hero's to wield
    inventory = _dace(after)["inventory"]
    assert inventory["equipment"] == {"weapon": "item:iron_sword"}
    assert inventory["items"][0]["owner"] == "hero" and inventory["items"][0]["qty"] == 1
    assert after["state"]["party"][0]["gear"] == [{"slot": "weapon", "name": "Iron Sword", "lent": True}]


def test_one_of_a_stack_goes_and_what_the_slot_held_comes_back_if_it_was_the_heros() -> None:
    document = reduce(_armed(), [CompanionEquipped(npc_id="npc:dace", item_id="item:chain_mail", slot="armour")])[0]
    assert _pack(document)["item:chain_mail"] == 1
    _dace(document)["inventory"]["items"].append({"item_id": "item:old_coat", "name": "Old Coat", "qty": 1})
    swapped = reduce(document, [CompanionGearReturned(npc_id="npc:dace", slot="armour")])[0]
    assert _pack(swapped)["item:chain_mail"] == 2  # back on its stack
    assert _dace(swapped)["inventory"]["items"] == [{"item_id": "item:old_coat", "name": "Old Coat", "qty": 1}]


def test_their_own_things_stay_theirs_when_the_hero_hands_over_another_or_asks_for_them() -> None:
    document = _armed()
    _dace(document)["inventory"] = {"items": [{"item_id": "item:club", "name": "Club", "qty": 1}],
                                    "equipment": {"weapon": "item:club"}}
    handed = hand_to_member(_sim(document), "item:iron_sword", "npc:dace")
    assert handed.lines == ["You hand Dace the Iron Sword. Dace puts away their Club."]
    after = reduce(document, handed.changes)[0]
    assert "item:club" not in _pack(after)
    assert {row["item_id"] for row in _dace(after)["inventory"]["items"]} == {"item:club", "item:iron_sword"}
    refused = take_back(_sim(document), "Club", "npc:dace")
    assert refused.refused and refused.lines == ["The Club is Dace's own."]
    back = take_back(_sim(after), "iron sword", "npc:dace")
    assert back.changes == [CompanionGearReturned(npc_id="npc:dace", slot="weapon")]
    assert back.lines == ["Dace gives you back the Iron Sword."]


def test_a_member_leaving_gives_back_what_the_hero_lent() -> None:
    document = reduce(_armed(), [CompanionEquipped(npc_id="npc:dace", item_id="item:amulet", slot="trinket")])[0]
    assert "item:amulet" not in _pack(document)
    gone = reduce(document, [CompanionLeft(npc_id="npc:dace")])[0]
    assert _pack(gone)["item:amulet"] == 1
    assert "owner" not in next(row for row in _sim(gone)["player_state"]["inventory_state"]["items"]
                               if row["item_id"] == "item:amulet")


def test_the_fight_reads_the_armour_a_member_wears() -> None:
    document = reduce(_armed(), [CompanionEquipped(npc_id="npc:dace", item_id="item:chain_mail", slot="armour")])[0]
    assert _worn_armor(_dace(document)) == 3
    assert _worn_armor({}) == 0


def test_a_member_who_put_away_one_of_their_own_is_not_handed_another() -> None:
    document = _armed()
    _dace(document)["inventory"] = {"items": [{"item_id": "item:iron_sword", "name": "Iron Sword", "qty": 1},
                                              {"item_id": "item:club", "name": "Club", "qty": 1}],
                                    "equipment": {"weapon": "item:club"}}
    refused = hand_to_member(_sim(document), "item:iron_sword", "npc:dace")
    assert refused.refused and refused.changes == [] and refused.lines == ["Dace has their own Iron Sword already."]
