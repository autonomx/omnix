"""Where creatures live (docs/rpg/design/enemies.md, step 1): a place's terrain from its atlas ground, a site's kind,
a creature's habitats and regions, ``lives_at``, the refusal that names where it keeps to, the hunt, the road and the
wayside's checks, an invented place's ground, and the version-38 upgrade."""
from __future__ import annotations

import copy
from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.genesis.worlds.published_world_setup import creature_habitats, region_play
from app.apps.rpg.rules import ecology
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.exploration import hunt, huntable
from app.apps.rpg.session.upgrades.habitats import upgrade_habitats

_BASE = {"level": 1, "hp": 10, "defense": 10, "damage_min": 1, "damage_max": 2, "accuracy_bonus": 0, "xp_value": 25,
         "behaviour": "fights", "threat": "low"}
WOLF = {**_BASE, "definition_id": "creature:wolf", "name": "Wolf",
        "habitats": {"terrains": ["fields", "forest"], "site_kinds": []}}
BEAR = {**_BASE, "definition_id": "creature:cave-bear", "name": "Cave Bear",
        "habitats": {"terrains": ["mountain", "forest"], "site_kinds": ["cave"]}}
BAT = {**_BASE, "definition_id": "creature:bat", "name": "Bat", "habitats": {"terrains": [], "site_kinds": ["cave"]}}
SKELETON = {**_BASE, "definition_id": "creature:skeleton", "name": "Skeleton",
            "habitats": {"terrains": [], "site_kinds": ["crypt", "ruin"]}}
DRIFTER = {**_BASE, "definition_id": "creature:drifter", "name": "Drifter"}  # names no habitat: lives anywhere
MARSH_TOAD = {**_BASE, "definition_id": "creature:toad", "name": "Marsh Toad", "regions": ["region:marsh"],
              "habitats": {"terrains": [], "site_kinds": []}}
ALPHA = {**_BASE, "definition_id": "creature:alpha", "name": "Grey Alpha", "threat": "deadly", "level": 9}


def _place(name: str, region: str, **land: str) -> dict[str, Any]:
    return {"name": name, "region_id": region, "region_name": region.split(":")[-1].title(), "land": dict(land)}


def _document(*creatures: dict, here: str = "loc:wood") -> dict[str, Any]:
    locations = {
        "loc:town": _place("Hightown", "region:vale", kind="town", setting="plain", terrain="temperate",
                           settlement="loc:town"),
        "loc:road": _place("The North Road", "region:vale", kind="site", site="pass", setting="mountain",
                           terrain="temperate"),
        "loc:wood": _place("Old Wood", "region:vale", kind="site", site="landmark", setting="forest",
                           terrain="temperate"),
        "loc:meadow": _place("Wide Meadow", "region:vale", kind="site", site="landmark", setting="plain",
                             terrain="temperate"),
        "loc:cave": _place("Bear Hollow", "region:vale", kind="site", site="cave", setting="forest",
                           terrain="temperate"),
        "loc:tomb": _place("Old Tomb", "region:vale", kind="site", site="dungeon", setting="plain", terrain="temperate"),
        "loc:waste": _place("White Waste", "region:north", kind="site", site="landmark", setting="plain",
                            terrain="tundra"),
        "loc:canopy": {**_place("Green Deep", "region:jungle-coast", kind="site", site="landmark", setting="plain",
                                terrain="forest"), "region_name": "the Jungle Coast"},
        "loc:fen": _place("Black Fen", "region:marsh", kind="site", site="landmark", setting="swamp",
                          terrain="swamp"),
    }
    locations["loc:town"]["present_npcs"] = [{"id": "npc:smith", "name": "Smith"}]
    return {
        "state": {"turn_count": 3, "player": {"level": 1}},
        "manifest": {},
        "runtime_state": {},
        "simulation_state": {
            "location_id": here,
            "rng_seed": 7,
            "campaign_mechanics": {"creatures": {row["definition_id"]: copy.deepcopy(row) for row in creatures}},
            "world_model": {"locations": locations, "npcs": {"npc:smith": {"name": "Smith", "location_id": "loc:town"}},
                            "start_location_id": "loc:town"},
            "player_state": {"location_id": here, "hp": 40, "level": 1, "xp": 0, "xp_to_next": 100,
                             "resources": {"hp": {"current": 40, "max": 40}},
                             "inventory_state": {"items": [], "currency": {"gold": 0, "silver": 0, "copper": 0}}},
        },
    }


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def test_a_places_terrain_is_read_from_its_atlas_ground() -> None:
    sim = _sim(_document())
    assert ecology.terrain_of(sim, "loc:wood") == "forest"  # its setting
    assert ecology.terrain_of(sim, "loc:meadow") == "fields"  # a plain in a temperate region
    assert ecology.terrain_of(sim, "loc:waste") == "snow"  # a plain yields to its region: tundra reads as snow
    assert ecology.terrain_of(sim, "loc:road") == "road"  # no site kind, and a road's name
    assert ecology.terrain_of(sim, "loc:canopy") == "jungle"  # a forest region its name calls a jungle
    assert ecology.terrain_of(sim, "loc:town") == ""  # a settlement has none
    sim["world_model"]["locations"]["loc:meadow"]["habitat_terrain"] = "hills"
    assert ecology.terrain_of(sim, "loc:meadow") == "hills"  # its author's word wins


def test_a_sites_kind_comes_from_its_author_its_site_or_its_atlas_word() -> None:
    sim = _sim(_document())
    assert ecology.site_kind_of(sim, "loc:cave") == "cave"
    assert ecology.site_kind_of(sim, "loc:tomb") == "crypt"  # the atlas's dungeon
    assert ecology.site_kind_of(sim, "loc:wood") == ""  # a landmark is outdoors
    sim["world_model"]["locations"]["loc:room"] = {"name": "A Cell", "region_id": "region:vale", "site_id": "loc:tomb"}
    assert ecology.site_kind_of(sim, "loc:room") == "crypt"  # a room is read through its site
    assert ecology.terrain_of(sim, "loc:room") == "fields"  # and stands on its site's ground


def test_creatures_live_where_their_habitats_say() -> None:
    sim = _sim(_document())
    assert ecology.lives_at(sim, BEAR, "loc:cave") and ecology.lives_at(sim, BEAR, "loc:wood")
    assert not ecology.lives_at(sim, BEAR, "loc:meadow")
    assert ecology.lives_at(sim, BAT, "loc:cave") and not ecology.lives_at(sim, BAT, "loc:wood")
    assert ecology.lives_at(sim, SKELETON, "loc:tomb") and not ecology.lives_at(sim, SKELETON, "loc:cave")
    assert all(ecology.lives_at(sim, DRIFTER, place) for place in ("loc:wood", "loc:tomb", "loc:waste"))
    assert ecology.lives_at(sim, MARSH_TOAD, "loc:fen") and not ecology.lives_at(sim, MARSH_TOAD, "loc:wood")
    assert ecology.lives_in_region(sim, BAT, "region:vale") and not ecology.lives_in_region(sim, BAT, "region:north")


def test_habitats_are_derived_from_generic_words() -> None:
    assert ecology.derived_habitats("Wolf", ["hunts in the brush"]) == {"terrains": ["fields", "forest"],
                                                                         "site_kinds": []}
    assert ecology.derived_habitats("Giant Rat", ["lives in cellars"]) == {"terrains": [], "site_kinds": ["cellar"]}
    assert ecology.derived_habitats("Icefang", ["frost on its breath"]) == {"terrains": ["mountain", "snow"],
                                                                           "site_kinds": []}
    assert ecology.derived_habitats("Glass Wight", ["wears a stolen face"]) == {"terrains": [], "site_kinds": []}


def test_a_worlds_creature_keeps_its_authors_habitats_else_its_words() -> None:
    class Play:
        terrains, site_kinds, regions, unique = ("swamp",), (), ("region:marsh",), True

    assert creature_habitats({"name": "Bog Lurker", "traits": ["hides in the forest"]}, Play()) == {
        "habitats": {"terrains": ["swamp"], "site_kinds": []}, "regions": ["region:marsh"], "unique": True}
    assert creature_habitats({"name": "Ash Hound", "habitats": ["volcanic slopes", "a region-specific lair"],
                              "region_ids": ["region:ash"]}) == {
        "habitats": {"terrains": ["volcanic"], "site_kinds": ["lair"]}, "regions": ["region:ash"], "unique": False}


def test_a_regions_play_is_kept_only_as_its_author_wrote_it() -> None:
    canon = {"regions": [{"id": "region:north", "name": "North", "danger": {"low": 7, "high": 9},
                          "master": {"creature": "creature:alpha", "lair": "loc:den"}},
                         {"id": "region:vale", "name": "Vale", "danger": {"low": 3, "high": 1}}]}
    assert region_play(canon) == {"region:north": {"danger": {"low": 7, "high": 9},
                                                   "master": {"creature": "creature:alpha", "lair": "loc:den"}}}


def test_a_creature_looked_for_where_none_is_is_not_put_there_by_the_look() -> None:
    """The 2026-12-22 playthrough: "I look around for the scrubber drones" was answered "You study the Scrubber
    Drone.", and the narrator told of one; the attack that followed found none."""
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import _resolve_turn

    look = PlannedAction(mechanic="look", target_id=WOLF["definition_id"], reason="model_reading")
    away = _resolve_turn(look, _document(WOLF, here="loc:road"), "I look around for the wolf")
    assert away.refused and not away.told and away.minutes == 0
    assert away.lines == ["No Wolf is here. It keeps to the fields and the forest."]
    wood = _document(WOLF, here="loc:wood")
    near = _resolve_turn(look, wood, "I look around for the wolf")
    assert near.refused and near.lines[0].startswith("You see no Wolf yet.")
    met = fight(_sim(wood), action="attack", target_ref="wolf", turn_key="0")
    fought, _ = reduce(wood, met.changes)
    assert _resolve_turn(look, fought, "I look at the wolf").lines == ["You study the Wolf."]


def test_a_creature_named_where_it_does_not_live_is_refused_naming_its_habitat_and_no_turn_is_taken() -> None:
    refused = fight(_sim(_document(WOLF, here="loc:road")), action="attack", target_ref="wolf", turn_key="0")
    assert refused.refused and refused.minutes == 0 and not refused.changes
    assert refused.lines == ["No Wolf is here. It keeps to the fields and the forest."]
    met = fight(_sim(_document(WOLF, here="loc:wood")), action="attack", target_ref="wolf", turn_key="0")
    assert not met.refused and met.report["reason"] == "combat_started"
    in_town = fight(_sim(_document(WOLF, here="loc:town")), action="attack", target_ref="wolf", turn_key="0")
    keeps = "The world's creatures keep to the wild, where no one lives."
    assert in_town.lines == [f"No Wolf is here. {keeps} It keeps to the fields and the forest."]
    # Named on a hunt in town, it says the same, and a place the hero knows where it lives.
    document = _document(WOLF, here="loc:town")
    document["simulation_state"]["visited_locations"] = ["loc:town", "loc:wood", "loc:road"]
    name = document["simulation_state"]["world_model"]["locations"]["loc:wood"]["name"]
    assert hunt(_sim(document), "wolf", turn=1).lines == [
        f"There is nothing to hunt here: {keeps[0].lower()}{keeps[1:]} The Wolf keeps to the fields and the forest; "
        f"you know of {name}."]
    # The Hollowmere playtest: never been there, but the road from here goes to it and a card offers it.
    document["simulation_state"]["visited_locations"] = ["loc:town"]
    world = document["simulation_state"]["world_model"]
    world["routes"] = [{"from": "loc:town", "to": "loc:road"}]
    assert ecology.whereabouts(_sim(document), WOLF) == "It keeps to the fields and the forest."
    world["routes"].append({"from": "loc:wood", "to": "loc:town"})
    assert ecology.whereabouts(_sim(document), WOLF) == f"It keeps to the fields and the forest; you know of {name}."


def test_a_unique_creature_with_a_lair_is_met_only_there_until_then_where_it_lives() -> None:
    document = _document(ALPHA, here="loc:wood")
    assert not fight(_sim(document), action="attack", target_ref="grey alpha", turn_key="0").refused  # as today
    document["simulation_state"]["world_model"]["region_play"] = {
        "region:vale": {"master": {"creature": "creature:alpha", "lair": "loc:cave"}}}
    away = fight(_sim(document), action="attack", target_ref="grey alpha", turn_key="0")
    assert away.refused and away.lines[0].startswith("No Grey Alpha is here. It is met in its own lair")
    document["simulation_state"]["location_id"] = document["simulation_state"]["player_state"]["location_id"] = "loc:cave"
    met = fight(_sim(document), action="attack", target_ref="grey alpha", turn_key="0")
    assert not met.refused
    alpha = met.report["combat_state"]["participants"]["enemy:creature-alpha:1"]
    assert alpha["rank"] == "boss" and alpha["level"] == 9 and len(alpha.get("affixes") or ()) == 1  # its lair's boss
    # A lair of rooms: the master waits in its last room, not at the door.
    simulation = _sim(document)
    simulation["lore_layer"] = {"entries": {"loc:cave": {"play": {"site": {"rooms": [
        {"id": "loc:cave:room-1", "name": "Mouth"}, {"id": "loc:cave:room-2", "name": "Den"}]}}}}}
    simulation["world_model"]["locations"]["loc:cave:room-1"] = {"name": "Mouth", "region_id": "region:vale",
                                                                 "site_id": "loc:cave"}
    for place in ("loc:cave", "loc:cave:room-1"):
        simulation["location_id"] = simulation["player_state"]["location_id"] = place
        door = fight(simulation, action="attack", target_ref="grey alpha", turn_key="0")
        assert door.refused and door.lines[0] == "The Grey Alpha is not here. It waits deeper in its lair.", place


def test_a_regions_master_is_met_in_its_lair_though_people_keep_watch_there() -> None:
    """The Hollowmere playthrough: the Pulse-Sleeper's lair is the Heartbeat Pit, where two people live, so attacking it
    there was refused: "No The Pulse-Sleeper is here. The world's creatures keep to the wild, where no one lives."."""
    sleeper = {**ALPHA, "definition_id": "creature:sleeper", "name": "The Pulse-Sleeper"}
    document = _document(sleeper, here="loc:cave")
    simulation = _sim(document)
    simulation["world_model"]["region_play"] = {
        "region:vale": {"master": {"creature": "creature:sleeper", "lair": "loc:cave"}}}
    simulation["world_model"].setdefault("npcs", {})["npc:keeper"] = {"name": "Keeper", "location_id": "loc:cave"}
    met = fight(simulation, action="attack", target_ref="the pulse-sleeper", turn_key="0")
    assert not met.refused
    assert met.report["combat_state"]["participants"]["enemy:creature-sleeper:1"]["rank"] == "boss"
    hunted = hunt(simulation, "creature:sleeper", turn=1)
    assert hunted.refused and hunted.lines == [
        "The Pulse-Sleeper needs no searching out: this is its lair. Go for it, and it will meet you."]
    # Elsewhere it is said to be away in words that read as a name, not as a kind.
    simulation["location_id"] = simulation["player_state"]["location_id"] = "loc:wood"
    away = fight(simulation, action="attack", target_ref="the pulse-sleeper", turn_key="0")
    assert away.lines[0].startswith("The Pulse-Sleeper is not here. It is met in its own lair")


def test_the_hunt_finds_only_what_lives_here() -> None:
    wood = _sim(_document(WOLF, BAT, ALPHA, here="loc:wood"))
    assert huntable(wood, "loc:wood") == ["creature:wolf"]  # no bat in the open, no unique one at random
    found = [hunt(wood, turn=turn).found for turn in range(20)]
    assert "creature:wolf" in found and set(found) <= {"creature:wolf", ""}
    road = hunt(_sim(_document(WOLF, here="loc:road")), "wolf", turn=1)
    assert not road.refused and road.found == "" and road.minutes > 0
    assert road.lines == ["You find no sign of the Wolf here. It keeps to the fields and the forest."]
    town = hunt(_sim(_document(WOLF, here="loc:town")), turn=1)
    assert town.refused and town.minutes == 0


def test_a_found_creature_is_fought() -> None:
    document = _document(WOLF, here="loc:wood")
    turn = next(turn for turn in range(40) if hunt(_sim(document), "wolf", turn=turn).found)
    hunted = hunt(_sim(document), "wolf", turn=turn)
    met = fight(_sim(document), action="confront", target_ref=hunted.found, turn_key=str(turn))
    assert met.report["combat_state"]["active"] is True and hunted.rolls[0]["result"] == "success"


def test_the_road_and_the_wayside_keep_to_where_creatures_live() -> None:
    from app.apps.rpg.rules.wayside import creatures_live_in

    sim = _sim(_document(WOLF, BAT))
    card = {"kind": "skirmish", "sides": [{"name": "the wolves", "creature_id": "creature:bat", "count": 1}]}
    assert creatures_live_in(sim, card, "region:vale") and not creatures_live_in(sim, card, "region:north")


def test_an_invented_place_gets_its_regions_ground_and_its_rooms_their_sites() -> None:
    from app.apps.rpg.rules.inventions import place_entry

    sim = _sim(_document())
    row, _play, why = place_entry(sim, "Fox Hollow", "A hollow.", {"roads": [{"to": "loc:wood"}]})
    assert not why and row["land"] == {"setting": "forest", "terrain": "temperate"}


def test_the_upgrade_gives_definitions_habitats_and_invented_places_their_ground() -> None:
    document = _document({**_BASE, "definition_id": "creature:rat", "name": "Giant Rat", "tags": ["lives in cellars"]})
    world = document["simulation_state"]["world_model"]
    world["locations"]["gm:den"] = {"name": "The Den", "region_id": "region:vale", "hidden": True}
    world["locations"]["gm:den:room-1"] = {"name": "The Entrance", "region_id": "region:vale", "site_id": "gm:den"}
    document["simulation_state"]["lore_layer"] = {"entries": {"gm:den": {
        "family": "place", "play": {"roads": [{"to": "loc:wood"}], "site": {"rooms": [{"id": "gm:den:room-1"}]}}}}}
    upgraded = upgrade_habitats(document)
    rat = upgraded["simulation_state"]["campaign_mechanics"]["creatures"]["creature:rat"]
    assert rat["habitats"] == {"terrains": [], "site_kinds": ["cellar"]} and rat["regions"] == [] and rat["unique"] is False
    assert world["locations"]["gm:den"]["land"] == {"setting": "forest", "terrain": "temperate"}
    assert world["locations"]["gm:den:room-1"]["land"] == world["locations"]["gm:den"]["land"]
    again = upgrade_habitats(copy.deepcopy(upgraded))
    assert again == upgraded  # once is enough


def test_a_room_takes_its_sites_ground_when_the_site_is_invented() -> None:
    from app.apps.rpg.foundation.state.changes import InventionAdded

    document = _document()
    row = {"name": "The Den", "region_id": "region:vale", "land": {"terrain": "temperate"}, "hidden": True}
    play = {"roads": [{"to": "loc:wood"}], "site": {"rooms": [{"id": "gm:den:room-1", "name": "Entrance"}]}}
    folded, _ = reduce(document, [InventionAdded(entry_id="gm:den", family="place", name="The Den", row=row, play=play,
                                                 provenance={})])
    assert folded["simulation_state"]["world_model"]["locations"]["gm:den:room-1"]["land"] == {"terrain": "temperate"}


def test_the_hunt_reads_the_danger_budget_not_written_experience() -> None:
    hoarder = {**WOLF, "definition_id": "creature:hoarder", "name": "Hoarder", "xp_value": 320}
    dire = {**WOLF, "definition_id": "creature:dire-wolf", "name": "Dire Wolf", "level": 9, "hp": 90}
    wood = _sim(_document(hoarder, dire, here="loc:wood"))
    assert huntable(wood, "loc:wood") == ["creature:hoarder"]  # a written reward is not its danger (section 7)
    too_much = hunt(wood, "dire wolf", turn=1)
    assert not too_much.refused and too_much.found == "" and too_much.minutes > 0
    assert too_much.lines == ["You find the trail of the Dire Wolf, but it is more than you can face yet."]


def test_one_of_a_kind_is_not_hunted_and_no_rooms_encounter_is_a_champion() -> None:
    hunted = hunt(_sim(_document(WOLF, {**ALPHA, "habitats": WOLF["habitats"]}, here="loc:wood")), "grey alpha", turn=1)
    assert hunted.refused and hunted.lines == [
        "No Grey Alpha is to be found by searching. It is met in its own lair, or where a quest sends you after it."]
    sim = _sim(_document(DRIFTER, here="loc:wood"))

    def ranks() -> set[str]:
        return {ecology.compose_encounter(sim, place="loc:wood", purpose="road", seed_key=str(key))["members"][0]["rank"]
                for key in range(300)}

    assert "champion" in ranks()  # in the wild, now and then
    sim["world_model"]["locations"]["loc:wood"]["site_id"] = "loc:den"  # as a site's room: never
    assert "champion" not in ranks()
