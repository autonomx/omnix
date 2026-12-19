"""What a campaign's hero met, as targets for the World Forge to paint (docs/rpg/design/looks.md, Q-284, Q-287..Q-291)."""
from __future__ import annotations

from app.apps.rpg.genesis.worlds.campaign_images import _image_key, met_targets, picture_mode


def _campaign(**simulation: object) -> dict:
    return {
        "manifest": {"id": "rpg_c1", "world_id": "world:w"},
        "metadata": {"genre": "fantasy"},
        "state": {"player": {"inventory": [
            {"item_id": "i1", "name": "Short Sword", "gear": {"kind": "blade"}},
            {"item_id": "i2", "name": "Long Sword", "gear": {"kind": "blade"}},
            {"item_id": "i3", "name": "Bread", "type": "food"},
        ]}},
        "simulation_state": {
            "ecology": {"bestiary": {"creature:wolf": {"met": 2}, "creature:unseen": {"met": 0},
                                     "creature:own": {"met": 1}}},
            "campaign_mechanics": {"creatures": {"creature:wolf": {"name": "Grey Wolf", "kind": "beast"},
                                                 "creature:own": {"name": "Echo Wolf", "kind": "beast"}}},
            "world_model": {"npcs": {"npc:tam": {"name": "Tamsin", "role": "smith"},
                                     "npc:bran": {"name": "Bran", "role": "innkeeper"},
                                     "npc:far": {"name": "Far Away", "role": "noble"}}},
            "people_memory": {"npc:tam": [{"text": "The hero bought a knife."}], "npc:bran": []},
            "player_state": {"party_state": {"companions": []}},
            **simulation,
        },
    }


def test_only_what_the_hero_met_and_the_world_does_not_paint_itself_becomes_a_target() -> None:
    targets = met_targets(_campaign(), campaign_id="rpg_c1", campaign_title="Ash's road",
                          world_own=frozenset({"creature:own", "npc:bran"}), genre="classic_fantasy")
    keys = [row["entity_id"] for row in targets]
    assert keys == ["creature:creature:wolf", "item:blade:steel", "item:food:herb", "person:npc:tam"]
    assert all(row["target_id"] == f"campaign:rpg_c1:{row['entity_id']}" for row in targets)
    wolf = targets[0]
    assert (wolf["target_type"], wolf["role"], wolf["campaign_id"]) == ("creature", "portrait", "rpg_c1")
    assert wolf["metadata"] == {"topic_id": "met", "thing": "creature", "key": "creature:creature:wolf",
                                "entity_name": "Grey Wolf", "campaign_id": "rpg_c1", "campaign_title": "Ash's road"}
    assert "Grey Wolf" in wolf["suggested_prompt"] and "quadruped" in wolf["suggested_prompt"]
    assert "classic fantasy" in wolf["suggested_prompt"]
    smith = targets[3]
    assert "Tamsin" in smith["suggested_prompt"] and "smith" in smith["suggested_prompt"]
    assert targets[1]["role"] == "icon"  # one per kind and material: the two blades share a target


def test_a_party_member_is_met_and_a_changed_look_changes_the_fingerprint() -> None:
    party = {"party_state": {"companions": [{"npc_id": "npc:far", "name": "Far Away"}]}}
    first = {row["entity_id"]: row for row in met_targets(_campaign(player_state=party), campaign_id="rpg_c1")}
    assert "person:npc:far" in first
    again = {row["entity_id"]: row for row in met_targets(_campaign(player_state=party), campaign_id="rpg_c1")}
    assert again == first  # the same campaign, the same targets
    changed = _campaign(player_state=party)
    changed["simulation_state"]["world_model"]["npcs"]["npc:far"]["role"] = "town guard"
    later = {row["entity_id"]: row for row in met_targets(changed, campaign_id="rpg_c1")}
    assert later["person:npc:far"]["source_content_hash"] != first["person:npc:far"]["source_content_hash"]
    assert later["person:npc:tam"]["source_content_hash"] == first["person:npc:tam"]["source_content_hash"]


def test_the_hero_waits_to_be_painted_too_by_their_look() -> None:
    campaign = _campaign()
    campaign["state"]["player"].update({"name": "Ash", "class": "Rogue", "pronouns": "she/her"})
    hero = {row["entity_id"]: row for row in met_targets(campaign, campaign_id="rpg_c1")}["person:player"]
    assert (hero["target_type"], hero["role"], hero["metadata"]["entity_name"]) == ("person", "portrait", "Ash")
    assert "Ash, Rogue" in hero["suggested_prompt"] and "dressed as a rogue" in hero["suggested_prompt"]


def test_a_world_is_drawn_unless_it_says_painted() -> None:
    assert picture_mode({"metadata": {"pictures": "painted"}}) == "painted"
    assert picture_mode({"metadata": {"pictures": "oils"}}) == "drawn"
    assert picture_mode({"metadata": {}}) == picture_mode(None) == "drawn"


def test_play_finds_a_world_portrait_by_its_topic_and_a_campaign_image_by_its_key() -> None:
    assert _image_key({"campaign_id": None, "entity_id": "npc:bran", "metadata": {"topic_id": "npcs"}}) == "person:npc:bran"
    assert _image_key({"campaign_id": None, "entity_id": "creature:x", "metadata": {"topic_id": "monsters"}}) \
        == "creature:creature:x"
    assert _image_key({"campaign_id": None, "entity_id": "loc:1", "metadata": {"topic_id": "locations"}}) == ""
    assert _image_key({"campaign_id": "rpg_c1", "entity_id": "item:blade:steel",
                       "metadata": {"key": "item:blade:steel"}}) == "item:blade:steel"
