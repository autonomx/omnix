"""A published world becomes the turn engine's world: places, people, routes, kit and quests (no database)."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.published_world_setup import (
    bestiary_mechanics,
    creator_setup,
    location_label,
    opening_kit,
    opening_quests,
    session_world_model,
)
from app.apps.rpg.rules import location_registry

REVISION = SimpleNamespace(
    world_id="world:glass",
    revision=2,
    title="The Glass Coast",
    canon={
        "summary": "A coast of glass dunes.",
        "regions": [{"id": "region:shore", "name": "The Shore", "summary": "Wind and salt glass"}],
        "characters": [
            {"id": "npc:ada", "name": "Ada Vell", "role": "tide warden", "biography": "Ada walks the Glass Strand."},
            {"id": "npc:bo", "name": "Bo Kett", "role": "innkeeper of the Salt Lamp", "biography": "Bo keeps the Salt Lamp."},
            {"id": "npc:cy", "name": "Cy", "role": "wanderer", "biography": "Nobody knows where."},
        ],
        "items": [{"id": "item:shard", "name": "Sea Shard", "type": "relic", "effect": "hums near water"}],
        "quests": [
            {"id": "quest:first-tide", "title": "First Tide", "tier": "intro", "objective": "Reach the Salt Lamp",
             "locations": ["location:strand"]},
            {"id": "quest:drowned-bell", "title": "The Drowned Bell", "objective": "Find the bell"},
        ],
        "factions": [{"id": "faction:wardens", "name": "Tide Wardens", "agenda": "Hold back the sea"}],
    },
    entity_manifest={"locations": ["location:strand", "location:salt-lamp", "location:lighthouse"]},
    topology={
        "locations": [
            {"id": "location:strand", "name": "Glass Strand", "region_id": "region:shore"},
            {"id": "location:salt-lamp", "name": "Salt Lamp", "region_id": "region:shore"},
        ],
        "routes": [{"id": "route:1", "from": "location:strand", "to": "location:salt-lamp", "travel_time": "90 minutes"}],
    },
    adventure_seeds=({"id": "seed:bell", "quest_id": "quest:drowned-bell", "hook": "A bell rings under the waves."},),
)
SCENARIO = SimpleNamespace(
    starting_location_id="location:strand",
    starting_epoch="Day 1, 07:00",
    initial_npc_ids=("npc:ada", "npc:bo"),
    opening_seed_ids=("seed:bell",),
    starting_resources={
        "currency": {"silver": 3, "copper": 7},
        "inventory": ["item:shard", "item:shard"],
        "stats": {"health": 80, "aether": 25},
    },
)


def _model() -> dict:
    return session_world_model(REVISION, SCENARIO, present_at_start=("npc:ada",))


def test_world_model_places_people_routes_and_services() -> None:
    model = _model()
    strand, lamp = model["locations"]["location:strand"], model["locations"]["location:salt-lamp"]
    assert strand["name"] == "Glass Strand" and strand["region_name"] == "The Shore"
    assert "The Shore" in strand["description"]
    # On the opening's map at the start; the innkeeper where their story names; the wanderer nowhere.
    assert [npc["name"] for npc in strand["present_npcs"]] == ["Ada Vell"]
    assert [npc["name"] for npc in lamp["present_npcs"]] == ["Bo Kett"]
    assert model["npcs"]["npc:cy"]["location_id"] == ""
    assert lamp["services"] == ["lodging", "meal", "drink"]
    # The lighthouse no road reaches is joined to the roads (lore_sections.joined_routes), from the strand.
    assert strand["exits"] == {"salt lamp": "location:salt-lamp", "lighthouse": "location:lighthouse"}
    assert model["locations"]["location:lighthouse"]["name"] == "Lighthouse"
    assert location_label(REVISION, "location:lighthouse") == "Lighthouse"


def test_creator_setup_replaces_the_starter_town() -> None:
    setup = creator_setup(REVISION, SCENARIO, _model(), {"genre": "fantasy"})
    assert setup["starting_location_id"] == "location:strand"
    assert setup["starting_npc_ids"] == ["npc:ada"]
    assert {row["location_id"] for row in setup["locations"]} == {
        "location:strand", "location:salt-lamp", "location:lighthouse",
    }
    assert {row["name"] for row in setup["npc_seeds"]} == {"Ada Vell", "Bo Kett", "Cy"}
    assert setup["factions"][0]["name"] == "Tide Wardens"


def test_opening_kit_and_quests() -> None:
    kit = opening_kit(
        REVISION,
        SCENARIO,
        equipment=[{"slot": "Weapon", "name": "Iron Dagger"}],
        inventory=[{"id": "iron_dagger", "name": "Iron Dagger", "quantity": 1}, {"id": "torch", "name": "Torch", "quantity": 2}],
    )
    assert [(item["name"], item["quantity"]) for item in kit["inventory"]] == [("Iron Dagger", 1), ("Sea Shard", 2)]
    assert kit["inventory"][1]["description"] == "hums near water"
    assert kit["currency"] == {"gold": 0, "silver": 3, "copper": 7}
    assert (kit["health"], kit["aether"]) == (80, 25)
    quests = opening_quests(REVISION, SCENARIO)
    assert [(quest["title"], quest["status"]) for quest in quests] == [
        ("First Tide", "active"), ("The Drowned Bell", "available"),
    ]
    assert quests[1]["hook"] == "A bell rings under the waves."
    # The player starts where the first quest begins.
    assert quests[0]["visited_locations"] == ["location:strand"] and quests[1]["visited_locations"] == []


_ITEM_CANON = {
    "items": [
        {"id": "item:rope", "name": "Rope", "type": "tool", "rarity": "common", "effect": "fifty feet of rope"},
        {"id": "item:lantern", "name": "Lantern", "type": "tool", "rarity": "uncommon", "effect": "a steady light"},
        {"id": "item:bread", "name": "Bread", "type": "food", "effect": "a day's meal"},
        {"id": "item:crown", "name": "Sunken Crown", "type": "relic", "rarity": "legendary", "effect": "old power"},
        {"id": "item:ledger", "name": "Ledger", "type": "quest", "rarity": "common", "effect": "the mill's ledger"},
    ],
}


def test_starting_item_choices_are_the_worlds_plain_things() -> None:
    from app.apps.rpg.genesis.worlds.published_world_setup import starting_item_choices

    # Common first, then of no rarity, then uncommon; never a legendary or a quest's thing.
    assert [row["id"] for row in starting_item_choices(_ITEM_CANON)] == ["item:rope", "item:bread", "item:lantern"]
    assert starting_item_choices(_ITEM_CANON)[0] == {"id": "item:rope", "name": "Rope", "type": "tool",
                                                     "description": "fifty feet of rope"}
    # A world written as lore: its item entities, but none hidden from the player.
    lore = {"entities": [
        {"id": "ent:items:stim", "kind": "consumable", "item_type": "potion", "name": "Stim Patch", "rarity": "common",
         "short_summary": "restores health"},
        {"id": "ent:items:key", "kind": "item", "name": "Vault Key", "rarity": "common",
         "visibility": "hidden_from_player"},
    ]}
    assert [row["name"] for row in starting_item_choices(lore)] == ["Stim Patch"]


def test_picked_starting_items_are_checked_against_the_choices() -> None:
    from app.apps.rpg.genesis.worlds.published_world_setup import picked_starting_items

    picked = picked_starting_items(_ITEM_CANON, ["item:lantern", "item:crown", "item:lantern", "item:rope",
                                                 "item:bread", "item:ledger"])
    # The crown and the ledger are not offered; a pick counts once; at most three.
    assert [(row["id"], row["quantity"]) for row in picked] == [("item:lantern", 1), ("item:rope", 1), ("item:bread", 1)]
    assert picked[0]["description"] == "a steady light" and picked[0]["type"] == "tool"
    assert picked_starting_items(_ITEM_CANON, "item:rope") == []  # not a list: nothing


def test_the_registry_uses_the_session_world() -> None:
    simulation = {"world_model": _model(), "player_state": {"location_id": "location:strand"}}
    assert location_registry.current_location_id(simulation) == "location:strand"
    assert [npc["name"] for npc in location_registry.present_npcs_for_current_location(simulation)] == ["Ada Vell"]
    assert location_registry.find_location_by_name("the salt lamp", simulation)["location_id"] == "location:salt-lamp"
    # A world-model session never falls back to the starter town's places.
    assert location_registry.find_location_by_name("market", simulation) == {}
    assert location_registry.default_location_id({"world_model": _model()}) == "location:strand"


def test_the_engine_has_no_places_of_its_own() -> None:
    # Every campaign plays from a world (roadmap §4.4): a state without one names no place.
    assert location_registry.current_location_id({}) == ""
    assert location_registry.find_location_by_name("market") == {}


def test_the_worlds_creatures_fight_as_themselves() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature

    revision = SimpleNamespace(revision=3, canon={"bestiary": [
        {"id": "creature:echo-wolf", "name": "Echo Wolf", "threat": "low", "traits": ["mimics voices"],
         "weakness": "bells and contradictory commands"},
        {"id": "creature:hollow-archon", "name": "Hollow Archon", "threat": "legendary"},
    ]})
    mechanics = bestiary_mechanics(revision)
    wolf = instantiate_campaign_creature({"campaign_mechanics": mechanics}, "Echo Wolf")
    assert wolf["actor_id"] == "enemy:creature-echo-wolf:1" and wolf["name"] == "Echo Wolf"
    assert (wolf["level"], wolf["hp"]) == (1, 10)
    assert wolf["vulnerabilities"][0]["aliases"] == ["bells", "contradictory commands"]
    archon = instantiate_campaign_creature({"campaign_mechanics": mechanics}, "creature:hollow-archon")
    assert archon["level"] == 8 and archon["vulnerabilities"] == []
    assert bestiary_mechanics(SimpleNamespace(revision=1, canon={})) == {}


def test_the_openings_derived_places_are_named_after_their_place_and_its_region_is_no_place() -> None:
    """Found in the browser (RQ-7.7): Vesper-9's opening offered a road to "Starter", the starter bubble's region."""
    from app.apps.rpg.genesis.worlds.published_world_setup import published_locations

    canon = {"entities": {"ent:places:station": {"id": "ent:places:station", "kind": "location",
                                                 "name": "Black Rain Station"}}}
    places = published_locations(canon, {"locations": ["ent:places:station"]}, (
        "region:ent-places-station:starter", "ent:places:station:interior", "ent:places:station:outskirts",
        "ent:places:station:outskirts:frontier"))
    assert {place["id"]: place["name"] for place in places} == {
        "ent:places:station": "Black Rain Station",
        "ent:places:station:interior": "Black Rain Station Interior",
        "ent:places:station:outskirts": "Black Rain Station Outskirts",
        "ent:places:station:outskirts:frontier": "Black Rain Station Outskirts Frontier",
    }


def test_a_places_derived_outskirts_are_its_regions_wilds() -> None:
    """The playtest: a city's outskirts were read as its streets, so its creatures were met nowhere."""
    from app.apps.rpg.genesis.worlds.published_world_setup import published_locations

    canon = {"entities": {
        "ent:regions:sump": {"id": "ent:regions:sump", "kind": "region", "name": "The Sump",
                             "wilds_terrain": "underground"},
        "ent:places:station": {"id": "ent:places:station", "kind": "location", "name": "Black Rain Station",
                               "region_id": "ent:regions:sump"}}}
    places = {place["id"]: place.get("habitat_terrain") for place in published_locations(
        canon, {"locations": ["ent:places:station"]},
        ("ent:places:station:interior", "ent:places:station:outskirts", "ent:places:station:outskirts:frontier"))}
    assert places["ent:places:station:outskirts"] == places["ent:places:station:outskirts:frontier"] == "underground"
    assert places["ent:places:station"] is None and places["ent:places:station:interior"] is None
