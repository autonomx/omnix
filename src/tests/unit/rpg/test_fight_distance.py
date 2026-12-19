"""Distance in a fight (docs/rpg/design/combat.md, combat depth part 3): engagement foe by party member, a melee
blow only at a foe beside the hero (refused without a turn otherwise), closing in, charging and falling back, a
ranged blow less true while engaged, the scouted party starting clear, and the version 35 upgrade."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules.ability_use import in_fight
from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.fighters import person_in_fight
from app.apps.rpg.session.upgrades.fight_distance import upgrade_fight_distance
from tests.support.rpg_fights import whole_turn

TROLL = {"definition_id": "creature:troll", "name": "Troll", "level": 3, "hp": 400, "defense": 45, "damage_min": 1,
         "damage_max": 1, "accuracy_bonus": 0, "behaviour": "fearless"}
BOW = {"item_id": "item:bow", "name": "Hunting Bow", "definition_id": "def:hunting_bow", "tags": ["weapon", "ranged"],
       "equipment": {"slot": "main_hand", "stats": {"damage_min": 1, "damage_max": 6, "accuracy_bonus": 1, "range": 4}}}
# what a bow shoots, carried (ammunition.md): one for a fight or two
ARROWS = {"item_id": "ammo:arrow", "name": "Arrows", "quantity": 20, "definition_id": "ammo:arrow",
          "gear": {"definition_id": "ammo:arrow", "kind": "ammunition", "ammunition": "arrow"}}
SPEAR = {"item_id": "item:spear", "name": "Ash Spear", "equipment": {"slot": "main_hand", "stats": {
    "damage_min": 1, "damage_max": 6, "range": 2}}, "gear": {"definition_id": "def:ash_spear", "kind": "polearm",
    "slot": "main_hand", "table": [{"from": 1, "to": 20, "stats": {"damage_min": 1, "damage_max": 6}}]}}


def _document(*, items: tuple[dict[str, Any], ...] = (), wielding: str = "") -> dict[str, Any]:
    return {
        "state": {"turn_count": 3, "player": {"xp": {"current": 0, "max": 100}, "level": 1}},
        "manifest": {}, "runtime_state": {},
        "simulation_state": {
            "location_id": "loc:road", "campaign_rules": {},
            "campaign_mechanics": {"creatures": {"creature:troll": TROLL}},
            "world_model": {"start_location_id": "loc:road",
                            "locations": {"loc:road": {"name": "The Road", "present_npcs": []}}},
            "player_state": {"location_id": "loc:road", "hp": 50, "level": 1, "xp": 0, "xp_to_next": 100,
                             "resources": {"hp": {"current": 50, "max": 50}},
                             "inventory_state": {"items": [deepcopy(item) for item in items],
                                                 "equipment": {"main_hand": wielding} if wielding else {},
                                                 "currency": {"gold": 1, "silver": 0, "copper": 0}}},
        },
    }


def _turn(document: dict[str, Any], key: str, **kwargs: Any):
    turn = fight(document["simulation_state"], turn_key=key, **kwargs)
    assert turn is not None
    if not turn.refused:
        document, _ = reduce(document, turn.changes)
    return document, turn


def _combat(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]["combat_state"]


def test_a_party_that_saw_the_foe_first_starts_clear_and_a_sword_cannot_reach_it_without_a_turn() -> None:
    document, met = _turn(_document(), "1", action="confront", target_ref="troll", seen_first=True)
    assert _combat(document)["participants"]["enemy:creature-troll:1"]["engaged"] == []
    before = deepcopy(document)
    document, refused = _turn(document, "2", action="attack")
    assert refused.refused and refused.changes == [] and refused.minutes == 0
    assert "within your reach" in refused.lines[0]
    assert document == before  # no turn taken
    document, closed = _turn(document, "2", action="close_in", target_ref="troll")
    assert not closed.refused and closed.report["reason"] == "combat_closed_in"
    assert "You close on the Troll." in closed.lines
    assert distance.engaged(_combat(document), "player", "enemy:creature-troll:1")
    document, again = _turn(document, "3", action="close_in")
    assert again.refused and "already stand beside" in again.lines[0]
    document, struck = _turn(document, "3", action="attack")
    assert not struck.refused and struck.report["hit"] is not None


def test_a_fight_the_hero_opens_with_a_blow_starts_with_the_foe_beside_them() -> None:
    document, opened = _turn(_document(), "1", action="attack", target_ref="troll")
    assert _combat(document)["participants"]["enemy:creature-troll:1"]["engaged"] == ["player"]


def test_a_charge_closes_and_strikes_harder_and_leaves_the_hero_open_until_their_next_turn() -> None:
    document, _ = _turn(_document(), "1", action="confront", target_ref="troll", seen_first=True)
    document, charged = _turn(document, "2", action="charge", target_ref="troll")
    assert charged.report["hero_did"][0]["charge"] is True and "You charge the Troll." in charged.lines
    assert not charged.open and sum("hit" in did for did in charged.report["hero_did"]) == 2  # 8 points, in blows
    defence = _combat(document)["participants"]["player"]["defense"]
    struck = [blow for blow in charged.report["other_turns"] if blow.get("target_id") == "player" and "hit" in blow]
    assert struck and struck[0]["target_defense"] == defence - distance.CHARGE_DEFENCE
    # the opening lasts until the hero's next turn only
    document, later = _turn(document, "3", action="defend")
    assert "charging" not in _combat(document)["participants"]["player"]


def test_falling_back_draws_parting_blows_only_from_foes_beside_the_party_and_ends_every_engagement() -> None:
    document, _, _ = whole_turn(_document(), turn_key="1", action="attack", target_ref="troll")
    document, fell = _turn(document, "2", action="fall_back")
    assert fell.report["reason"] == "combat_fell_back"
    assert [blow["actor_id"] for blow in fell.report["parting_blows"]] == ["enemy:creature-troll:1"]
    assert fell.report["parting_blows"][0]["parting_blow"] is True
    assert "You fall back together, out of reach." in fell.lines
    # the troll spends its turn closing again, so it struck no blow after the parting one
    assert [entry.get("kind") for entry in fell.report["other_turns"]] == ["engage"]
    clear = _document()
    clear, _ = _turn(clear, "1", action="confront", target_ref="troll", seen_first=True)
    clear, refused = _turn(clear, "2", action="fall_back")
    assert refused.refused and "nothing to fall back from" in refused.lines[0]
    assert fight(_document()["simulation_state"], action="fall_back", turn_key="1").refused


def test_a_ranged_blow_reaches_a_foe_far_off_and_is_less_true_while_a_foe_stands_beside_the_shooter() -> None:
    document, _ = _turn(_document(items=(BOW, ARROWS), wielding="item:bow"), "1", action="confront", target_ref="troll",
                        seen_first=True)
    document, shot = _turn(document, "2", action="attack")
    assert not shot.refused
    terms = {term["label"]: term["value"] for term in shot.report["rolls"][0]["terms"]}
    assert terms.get("Engaged", 0) == 0
    _combat(document)["participants"]["enemy:creature-troll:1"]["engaged"] = ["player"]
    document, pressed = _turn(document, "3", action="attack")
    terms = {term["label"]: term["value"] for term in pressed.report["rolls"][0]["terms"]}
    assert terms["Engaged"] == distance.ENGAGED_SHOT
    refused = fight(document["simulation_state"], action="charge", turn_key="4")
    assert refused is not None and refused.refused and "charge" in refused.lines[0]


def test_breaking_away_is_easier_when_no_foe_stands_beside_the_party() -> None:
    clear, _ = _turn(_document(), "1", action="confront", target_ref="troll", seen_first=True)
    pressed, _ = _turn(_document(), "1", action="confront", target_ref="troll")
    free = fight(clear["simulation_state"], action="flee", turn_key="2")
    held = fight(pressed["simulation_state"], action="flee", turn_key="2")
    assert free is not None and held is not None
    assert free.report["rolls"][-1]["bonus"] - held.report["rolls"][-1]["bonus"] == distance.UNENGAGED_BREAK
    for turn in (free, held):  # the die names what its bonus is made of
        assert sum(term["value"] for term in turn.report["rolls"][-1]["terms"]) == turn.report["rolls"][-1]["bonus"]
    assert {"label": "No foe beside you", "value": distance.UNENGAGED_BREAK} in free.report["rolls"][-1]["terms"]
    assert free.report["parting_blows"] == []


def test_an_archer_shoots_while_the_bandits_beside_it_must_first_close() -> None:
    band = (person_in_fight("stranger:1", {"name": "Brak", "role": "cutthroat"}, rank="fighter"),
            person_in_fight("stranger:2", {"name": "Lio", "role": "archer"}, rank="fighter"))
    assert "ranged" in band[1]["tags"] and "ranged" not in band[0]["tags"]
    document, met = _turn(_document(), "1", action="confront", band=band, seen_first=True)
    document, passed = _turn(document, "2", action="end_turn")
    acts = {entry["actor_id"]: "blow" if "hit" in entry else entry.get("kind") for entry in passed.report["other_turns"]}
    assert acts["stranger:1"] == "engage" and acts["stranger:2"] == "blow"


def test_a_foe_turning_to_a_new_target_leaves_its_other_engagements() -> None:
    combat = {"participants": {
        "player": {"actor_id": "player", "side": "party", "hp": 9, "max_hp": 9, "status": "active"},
        "npc:ines": {"actor_id": "npc:ines", "side": "party", "hp": 9, "max_hp": 9, "status": "active"},
        "enemy:wolf": {"actor_id": "enemy:wolf", "side": "enemy", "hp": 9, "max_hp": 9, "status": "active",
                       "engaged": ["player"]}}, "combat_log": []}
    distance.engage(combat, "player", "enemy:wolf")  # the hero closing adds to it
    assert combat["participants"]["enemy:wolf"]["engaged"] == ["player"]
    distance.engage(combat, "enemy:wolf", "npc:ines", only=True)
    assert distance.engaged_with(combat, "enemy:wolf") == ["npc:ines"]
    assert distance.engaged_with(combat, "player") == []


def test_an_abilitys_reach_is_its_authors_else_its_attack_kind_else_the_weapon_in_hand() -> None:
    melee = {"effect_ops": [{"op": "modify_next_check", "check": "melee_attack", "amount": 3}]}
    assert in_fight(melee).reach == "melee"
    assert in_fight({**melee, "range": "ranged"}).reach == "ranged"
    assert in_fight({**melee, "range": 5}).reach == "ranged"
    assert in_fight({"effect_ops": [{"op": "resource_delta", "resource": "hp", "target": "enemy",
                                     "amount": -10}]}).reach == ""


def test_a_spear_reaches_two_squares_on_the_grid_and_a_bow_shoots() -> None:
    assert distance.melee_reach(SPEAR) == 2 and distance.melee_reach(BOW) == 1 and distance.melee_reach({}) == 1
    assert distance.ranged_item(BOW) and not distance.ranged_item(SPEAR)


def test_the_upgrade_stands_an_open_fights_foes_beside_every_member_standing() -> None:
    document = {"simulation_state": {"combat_state": {"active": True, "participants": {
        "player": {"side": "party", "hp": 5, "status": "active"},
        "npc:ines": {"side": "party", "hp": 0, "status": "defeated"},
        "npc:dace": {"side": "party", "hp": 4, "status": "active"},
        "enemy:a": {"side": "enemy", "hp": 3, "status": "active"},
        "enemy:b": {"side": "enemy", "hp": 3, "status": "active", "engaged": ["npc:dace"]}}}}}
    upgraded = upgrade_fight_distance(document)["simulation_state"]["combat_state"]["participants"]
    assert upgraded["enemy:a"]["engaged"] == ["player", "npc:dace"]
    assert upgraded["enemy:b"]["engaged"] == ["npc:dace"]
    closed = {"simulation_state": {"combat_state": {"active": False, "participants": {
        "enemy:a": {"side": "enemy", "hp": 3}}}}}
    assert "engaged" not in upgrade_fight_distance(closed)["simulation_state"]["combat_state"]["participants"]["enemy:a"]


def test_a_nearest_foe_strikes_a_member_beside_it_before_the_first_of_the_party() -> None:
    from app.apps.rpg.rules.combat.tactics import foe_target

    combat = {"participants": {
        "player": {"actor_id": "player", "side": "party", "hp": 9, "max_hp": 9, "status": "active"},
        "npc:dace": {"actor_id": "npc:dace", "side": "party", "hp": 9, "max_hp": 9, "status": "active"},
        "enemy:boar": {"actor_id": "enemy:boar", "side": "enemy", "hp": 9, "max_hp": 9, "status": "active",
                       "name": "Boar", "engaged": ["npc:dace"]}}, "combat_log": []}
    assert foe_target(combat, "enemy:boar") == "npc:dace"
    combat["participants"]["enemy:boar"]["engaged"] = []
    assert foe_target(combat, "enemy:boar") == "player"
