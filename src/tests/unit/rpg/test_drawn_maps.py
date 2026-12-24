"""The four code-drawn map levels from a world's atlas (docs/rpg/design/maps.md)."""

from __future__ import annotations

import copy

import pytest

from app.apps.rpg.world.map_atlas import AtlasLore, checked_atlas, derive_atlas
from app.apps.rpg.world.map_atlas_assembler import WORLD_MAP_ID, region_map_id, settlement_map_id
from app.apps.rpg.world.map_contracts import MapDefinition
from app.apps.rpg.world.map_drawn import INTERIOR_PREFIX, drawn_maps, travel_minutes
from app.apps.rpg.world.map_geography import WORLD_HEIGHT, WORLD_WIDTH, WorldGeography
from app.apps.rpg.world.map_repository import MapDefinitionRepository
from app.apps.rpg.world.map_world_integration import canonical_world_map_model

PLACES = {
    "loc:grove": ("The Grove", "reg:march"),
    "loc:village": ("Brook Village", "reg:march"),
    "loc:guild": ("Wayfarers' Guild", "reg:march"),
    "loc:tavern": ("The Copper Kettle Tavern", "reg:march"),
    "loc:pass": ("High Pass", "reg:peaks"),
    "loc:ruins": ("Old Ruins", "reg:woods"),
    "loc:city": ("Great City", "reg:heart"),
}
ROUTES = [("loc:grove", "loc:village", "20 minutes"), ("loc:village", "loc:guild", "2 minutes"),
          ("loc:village", "loc:tavern", "3 minutes"), ("loc:village", "loc:pass", "4 hours"),
          ("loc:pass", "loc:ruins", "3 hours"), ("loc:village", "loc:city", "1 day")]
LORE = AtlasLore(
    genre="storybook high fantasy",
    region_names={"reg:march": "The March", "reg:peaks": "The Peaks", "reg:woods": "Deepwood", "reg:heart": "Heartland"},
    region_text={"reg:march": "Frontier farms by the sea coast", "reg:peaks": "Mountain monasteries",
                 "reg:woods": "Forests over old vaults", "reg:heart": "Royal roads and foundries"},
    place_levels={"loc:grove": "encounter", "loc:village": "settlement", "loc:guild": "interior",
                  "loc:tavern": "interior", "loc:pass": "encounter", "loc:ruins": "dungeon", "loc:city": "settlement"},
    start_location_id="loc:grove",
)


def _session(here: str = "loc:village", discovered: tuple[str, ...] = ("loc:grove", "loc:village")) -> dict:
    return {
        "manifest": {"session_id": "session:test"},
        "state": {"world_graph": {
            "schema_version": 1, "seed": 4242, "current_location_id": here,
            "discovered_location_ids": list(discovered),
            "locations": [{"id": key, "name": name, "region_id": region} for key, (name, region) in PLACES.items()],
            "routes": [{"id": f"route:{a}:{b}", "from": a, "to": b} for a, b, _ in ROUTES],
        }},
        "simulation_state": {"world_model": {"routes": [{"id": f"route:{a}:{b}", "travel_time": time}
                                                        for a, b, time in ROUTES]}},
    }


def _maps(**kwargs):
    maps = drawn_maps(_session(**kwargs), lore=LORE)
    assert maps is not None
    return maps


def test_the_derived_atlas_reads_the_lore():
    session = _session()
    model = canonical_world_map_model(session)
    atlas = derive_atlas(model.graph, LORE.__class__(**{**LORE.__dict__, "route_minutes": {
        f"route:{a}:{b}": travel_minutes(time) for a, b, time in ROUTES}}))
    kinds = {place.location_id: (place.kind, place.host or place.size or place.site) for place in atlas.places}
    assert kinds["loc:guild"] == ("building", "loc:village")
    assert kinds["loc:tavern"] == ("building", "loc:village")
    assert kinds["loc:village"][0] == "town" and kinds["loc:city"] == ("town", "city")
    assert kinds["loc:ruins"] == ("site", "ruin") and kinds["loc:pass"] == ("site", "pass")
    assert atlas.place("loc:tavern").role == "inn" and atlas.place("loc:guild").role == "hall"
    assert atlas.region("reg:peaks").terrain == "mountain" and atlas.region("reg:march").terrain == "coast"
    assert atlas.region("reg:march").position == "center"  # the start's region
    assert derive_atlas(model.graph, AtlasLore(genre="a neon cyberpunk megacity")).art_style == "cyber"


def test_a_proposed_atlas_keeps_only_what_is_valid():
    model = canonical_world_map_model(_session())
    atlas, findings = checked_atlas({
        "art_style": "watercolour", "sea": "east",
        "regions": [{"id": "reg:peaks", "terrain": "tundra", "position": "north"}, {"id": "reg:nowhere"}],
        "places": [{"location_id": "loc:guild", "kind": "building", "host": "loc:city", "role": "hall"},
                   {"location_id": "loc:ruins", "kind": "site", "site": "castle"},
                   {"location_id": "loc:unknown", "kind": "town"}],
    }, model.graph, LORE)
    assert atlas.art_style == "village" and atlas.sea == "east" and atlas.source == "lore"
    assert atlas.region("reg:peaks").terrain == "tundra" and atlas.region("reg:peaks").position == "north"
    assert atlas.place("loc:guild").kind == "site"  # its host is in another region
    assert atlas.place("loc:ruins").site == "ruin"
    assert {"art_style", "unknown_region:reg:nowhere", "loc:ruins.site", "unknown_place:loc:unknown",
            "loc:guild.host"} <= set(findings)


def test_the_world_is_the_same_for_a_seed_and_every_place_stands_on_land_in_its_region():
    maps = _maps()
    again = WorldGeography(maps.model.seed, maps.atlas, maps.model.graph)
    assert again.positions == maps.geography.positions and again.grid == maps.geography.grid
    for location_id, (x, y) in maps.geography.positions.items():
        assert 0 < x < WORLD_WIDTH and 0 < y < WORLD_HEIGHT
        column, row = maps.geography.cell_of(x, y)
        assert maps.geography.grid[row][column] not in {"~", "="}, location_id
        assert maps.geography.regions_grid[row][column] == maps.model.graph.locations[location_id].region_id


def test_every_level_builds_and_links_up_and_down():
    maps = _maps()
    definitions = maps.repository.list()
    MapDefinitionRepository(definitions).validate_hierarchy()
    levels = {definition.level for definition in definitions}
    assert levels == {"world", "region", "settlement", "interior"}
    world = maps.repository.get(WORLD_MAP_ID)
    assert {item.child_map_id for item in world.objects if "region" in item.tags} == {
        region_map_id(region) for region in ("reg:march", "reg:peaks", "reg:woods", "reg:heart")}
    assert maps.chain("loc:guild") == (WORLD_MAP_ID, region_map_id("reg:march"), settlement_map_id("loc:village"),
                                       INTERIOR_PREFIX + "loc:guild")
    # A site has its own ground under its region (Q-67), drawn in the open by its kind's plan.
    assert maps.chain("loc:ruins") == (WORLD_MAP_ID, region_map_id("reg:woods"), INTERIOR_PREFIX + "loc:ruins")
    ruins = maps.repository.get(INTERIOR_PREFIX + "loc:ruins")
    assert ruins.parent_map_id == region_map_id("reg:woods") and "x" not in "".join(ruins.terrain.rows)


def test_a_town_holds_the_worlds_own_buildings_and_names_its_roads():
    town = _maps().repository.get(settlement_map_id("loc:village"))
    named = {item.location_id: item for item in town.objects if "named" in item.tags}
    assert set(named) == {"loc:guild", "loc:tavern"}
    assert named["loc:tavern"].label == "The Copper Kettle Tavern" and named["loc:tavern"].tags[1] == "inn"
    assert named["loc:tavern"].child_map_id == INTERIOR_PREFIX + "loc:tavern"
    assert town.art_style == "village"
    gates = [item.label for item in town.objects if item.kind == "gate"]
    assert "Road to High Pass" in gates


def test_a_region_map_draws_its_land_places_and_roads_inside_it():
    region = _maps().repository.get(region_map_id("reg:march"))
    assert region.terrain is not None and region.parent_map_id == WORLD_MAP_ID
    assert {item.location_id for item in region.objects} == {"loc:grove", "loc:village"}  # buildings are in town
    assert {route.route_id for route in region.route_geometry} >= {"route:loc:grove:loc:village",
                                                                   "route:loc:village:loc:pass"}
    assert all(region.bounds.contains(point) for route in region.route_geometry for point in route.points)


def test_an_interior_has_its_door_and_furniture_inside_its_walls():
    interior = _maps().repository.get(INTERIOR_PREFIX + "loc:tavern")
    assert interior.level == "interior" and interior.parent_map_id == settlement_map_id("loc:village")
    door = next(item for item in interior.objects if item.kind == "entrance")
    assert door.location_id == "loc:tavern"
    furniture = [item for item in interior.objects if item.kind == "prop"]
    assert {"counter", "hearth"} <= {item.tags[1] for item in furniture}
    for item in furniture:
        assert interior.terrain.code_at(item.x, item.y - 1) in {".", ","}, item.id


def test_interiors_open_only_where_the_hero_is_or_has_been():
    away = _maps(here="loc:grove", discovered=("loc:grove", "loc:village"))
    assert not away.opens(INTERIOR_PREFIX + "loc:tavern")
    assert not away.opens(f"{INTERIOR_PREFIX}loc:village:00")
    assert away.opens(settlement_map_id("loc:village")) and away.opens(WORLD_MAP_ID)
    inside = _maps(here="loc:tavern", discovered=("loc:tavern",))
    assert inside.opens(INTERIOR_PREFIX + "loc:tavern")
    in_town = _maps(here="loc:village")
    assert in_town.opens(f"{INTERIOR_PREFIX}loc:village:00") and not in_town.opens(INTERIOR_PREFIX + "loc:guild")
    # A town opens once the hero knows it or a place in it; the city they have not heard of is refused.
    assert away.refusal(settlement_map_id("loc:city")) == "map_not_known"
    assert away.refusal(INTERIOR_PREFIX + "loc:tavern") == "map_not_visited"
    assert _maps(here="loc:grove", discovered=("loc:grove", "loc:city")).opens(settlement_map_id("loc:city"))
    assert _maps(here="loc:tavern", discovered=("loc:tavern",)).opens(settlement_map_id("loc:village"))


def test_a_crowded_region_still_gives_each_place_its_own_spot():
    from app.apps.rpg.world.world_graph import RpgLocationNode, RpgRegionGraph, RpgRoute

    places = {f"loc:site{index:02d}": RpgLocationNode(id=f"loc:site{index:02d}", name=f"Site {index}", region_id="reg:one")
              for index in range(40)}
    ids = sorted(places)
    graph = RpgRegionGraph(locations=places, routes=tuple(RpgRoute(a, b, id=f"route:{a}:{b}") for a, b in zip(ids, ids[1:])))
    lore = AtlasLore(genre="fantasy", region_names={"reg:one": "One"}, region_text={"reg:one": "plains"},
                     place_levels={key: "encounter" for key in ids}, start_location_id=ids[0])
    atlas = derive_atlas(graph, lore)
    geography = WorldGeography(7, atlas, graph)
    points = list(geography.positions.values())
    assert len(set(points)) == len(points)  # never two places on one point
    for location_id, (x, y) in geography.positions.items():
        column, row = geography.cell_of(x, y)
        assert geography.grid[row][column] not in {"~", "="}, location_id


def test_browsing_shows_what_the_hero_knows_and_changes_nothing():
    session = _session(here="loc:tavern", discovered=("loc:grove", "loc:village", "loc:tavern"))
    before = copy.deepcopy(session)
    maps = drawn_maps(session, lore=LORE)
    region = maps.browse_overlay(session, region_map_id("reg:march"))
    assert set(region.visible_object_ids) == {"location:loc:grove", "location:loc:village"}
    assert region.markers[0].object_id == "location:loc:village"  # the tavern is in the village
    peaks = maps.browse_overlay(session, region_map_id("reg:peaks"))
    assert peaks.visible_object_ids == () and peaks.markers == ()
    world = maps.browse_overlay(session, WORLD_MAP_ID)
    assert "region:reg:march" in world.visible_object_ids and "region:reg:woods" not in world.visible_object_ids
    town = maps.browse_overlay(session, settlement_map_id("loc:village"))
    tavern = next(item for item in maps.repository.get(settlement_map_id("loc:village")).objects
                  if item.location_id == "loc:tavern")
    assert town.markers[0].object_id == tavern.id
    assert session == before


def test_a_published_worlds_lore_draws_its_buildings_inside_its_towns():
    """Aurelia as published: its guild is a room in Starfall Village, its capitals are towns, its regions read."""
    import json
    import zipfile
    from pathlib import Path

    from app.apps.rpg.genesis.worlds.map_atlas_source import atlas_inputs_from_revision
    from app.apps.rpg.world.world_graph import RpgLocationNode, RpgRegionGraph, RpgRoute

    bundle = Path(__file__).resolve().parents[3].parent / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate.omnix-world.zip"
    document = json.loads(zipfile.ZipFile(bundle).read("world.json"))["world_revisions"][-1]["document"]
    stored, lore = atlas_inputs_from_revision(document)
    topology = document["topology"]
    graph = RpgRegionGraph(
        locations={row["id"]: RpgLocationNode(id=row["id"], name=row["name"], region_id=row["region_id"])
                   for row in topology["locations"]},
        routes=tuple(RpgRoute(row["from"], row["to"], id=row["id"]) for row in topology["routes"]))
    atlas = derive_atlas(graph, lore)
    assert stored is None and lore.region_names["region:cloudspine"] == "Cloudspine"
    guild = atlas.place("location:aurelia:wayfarer-guild")
    assert (guild.kind, guild.host) == ("building", "location:aurelia:starfall-village")
    assert atlas.place("location:aurelia:valecourt").kind == "town"  # a capital
    assert atlas.place("location:aurelia:moonroot-ruins").kind == "site"
    assert atlas.region("region:cloudspine").terrain == "mountain"
    assert atlas.region("region:ashen-east").terrain == "volcanic"


@pytest.mark.parametrize("words,minutes", [("20 minutes", 20), ("4 hours", 240), ("1 day", 1440), ("soon", None)])
def test_travel_times_read_as_minutes(words, minutes):
    assert travel_minutes(words) == minutes


def test_a_definition_without_drawn_fields_keeps_its_revision():
    from app.apps.rpg.world.map_serialization import definition_revision, map_content_revision
    from app.apps.rpg.world.map_contracts import MapBounds

    definition = MapDefinition(map_id="settlement:test", level="settlement", bounds=MapBounds(width=100, height=100))
    legacy = {key: value for key, value in __import__("dataclasses").asdict(definition).items()
              if key not in {"terrain", "art_style", "pieces", "design", "design_undo"}}
    legacy["definition_revision"] = ""
    assert definition_revision(definition) == map_content_revision(legacy)


def test_a_move_reuses_the_drawing_and_only_the_heros_view_changes():
    at_grove = _maps(here="loc:grove")
    at_village = _maps(here="loc:village")
    assert at_village.repository is at_grove.repository  # the world is not drawn again for a move
    assert (at_grove.model.current_location_id, at_village.model.current_location_id) == ("loc:grove", "loc:village")
    assert at_village.browse_overlay(_session(here="loc:village"), region_map_id("reg:march")).markers[0].object_id \
        == "location:loc:village"


def test_a_known_town_hides_the_buildings_the_hero_does_not_know():
    session = _session(here="loc:grove", discovered=("loc:grove", "loc:village"))
    maps = drawn_maps(session, lore=LORE)
    town = maps.repository.get(settlement_map_id("loc:village"))
    visible = set(maps.browse_overlay(session, town.map_id).visible_object_ids)
    named = {item.location_id: item.id for item in town.objects if "named" in item.tags}
    assert named["loc:tavern"] not in visible and named["loc:guild"] not in visible
    assert any(item.id in visible for item in town.objects if item.id.startswith("building:") and "named" not in item.tags)
    inside = _session(here="loc:tavern", discovered=("loc:grove", "loc:village", "loc:tavern"))
    assert named["loc:tavern"] in drawn_maps(inside, lore=LORE).browse_overlay(inside, town.map_id).visible_object_ids


CITY = {
    "loc:club": ("The Rust Club", "reg:sumps", ("repair",)),
    "loc:market": ("Neon Night Market", "reg:sumps", ()),
    "loc:spire": ("Glass Spire", "reg:crown", ()),
    "loc:club:interior": ("The Rust Club Interior", "", ()),
    "loc:club:interior:back": ("The Rust Club Back Room", "", ()),
}
CITY_LORE = AtlasLore(
    genre="cyberpunk", region_names={"reg:sumps": "The Sumps", "reg:crown": "The Crown"},
    region_text={"reg:sumps": "The Sumps. Crowded decks", "reg:crown": "The Crown. Executive towers"},
    place_text={"loc:club": "The Rust Club. A club in a pump hall where shrine keepers bless batteries",
                "loc:market": "Neon Night Market. Stalls where shrine keepers bless batteries",
                "loc:spire": "Glass Spire. A tower of glass"},
    start_location_id="loc:club",
)


def _city(here: str = "loc:club", visited: tuple[str, ...] = ()) -> dict:
    routes = [("loc:club", "loc:market"), ("loc:market", "loc:spire"), ("loc:club", "loc:club:interior"),
              ("loc:club:interior", "loc:club:interior:back"), ("loc:spire", "loc:club:interior:back")]
    return {
        "manifest": {"session_id": "session:city"},
        "simulation_state": {"location_id": here, "visited_locations": list(visited), "world_model": {
            "locations": {key: {"name": name, "region_id": region, "services": list(services)}
                          for key, (name, region, services) in CITY.items()},
            "routes": [{"id": f"route:{a}:{b}", "from": a, "to": b} for a, b in routes]}},
    }


def test_a_city_worlds_venues_stand_in_its_districts_and_open_their_own_maps() -> None:
    """A world whose regions are a city's districts has no towns: each venue stands where it is on its district's map
    and opens its own inside (the market as its name says, though its lore mentions a shrine)."""
    maps = drawn_maps(_city(), lore=CITY_LORE)
    assert maps is not None and maps.atlas.art_style == "cyber"
    assert {region.terrain for region in maps.atlas.regions} == {"urban"}  # a cyber world's districts are city
    market = maps.atlas.place("loc:market")
    assert market is not None and (market.kind, market.role) == ("site", "market")
    assert maps.chain("loc:club") == (WORLD_MAP_ID, region_map_id("reg:sumps"), INTERIOR_PREFIX + "loc:club")
    district = maps.repository.get(region_map_id("reg:sumps"))
    child = {item.location_id: item.child_map_id for item in district.objects if item.location_id}
    assert child["loc:market"] == INTERIOR_PREFIX + "loc:market"
    inside = maps.repository.get(INTERIOR_PREFIX + "loc:club")
    assert inside.level == "interior" and inside.parent_map_id == region_map_id("reg:sumps") and inside.art_style == "cyber"
    assert maps.opens(INTERIOR_PREFIX + "loc:club") and maps.refusal(INTERIOR_PREFIX + "loc:market") == "map_not_visited"
    spire = maps.repository.get(INTERIOR_PREFIX + "loc:spire")  # a tower: its own ground, walled round (Q-67)
    assert spire.parent_map_id == region_map_id("reg:crown") and maps.site_kind("loc:spire") == "tower"
    assert maps.site_kind("loc:club") == "" and maps.refusal(INTERIOR_PREFIX + "loc:spire") == "map_not_visited"


def test_places_in_no_region_stand_with_the_place_they_belong_to() -> None:
    """An opening's added rooms name no region: they stand in their place's region, not in one of their own."""
    maps = drawn_maps(_city(), lore=CITY_LORE)
    assert maps is not None
    regions = {key: node.region_id for key, node in maps.model.graph.locations.items()}
    assert regions["loc:club:interior"] == regions["loc:club:interior:back"] == "reg:sumps"
    assert sorted(region.id for region in maps.atlas.regions) == ["reg:crown", "reg:sumps"]


def test_a_stored_atlas_keeps_a_venues_inside() -> None:
    from app.apps.rpg.world.map_atlas import atlas_document, stored_atlas

    maps = drawn_maps(_city(), lore=CITY_LORE)
    assert maps is not None
    kept = stored_atlas(atlas_document(maps.atlas), maps.model.graph, CITY_LORE)
    assert kept.place("loc:market").role == "market"  # type: ignore[union-attr]
    proposal = {**atlas_document(maps.atlas), "places": [{"location_id": "loc:market", "kind": "site", "site": "camp"}]}
    checked, _ = checked_atlas(proposal, maps.model.graph, CITY_LORE)
    assert checked.place("loc:market").role == "market"  # type: ignore[union-attr]  # the model knows no inside


def test_a_fantasy_region_that_mentions_a_city_keeps_its_towns() -> None:
    """Review, 2026-12-05: the city rules are a cyber world's alone. A fantasy region whose lore speaks of a city
    keeps its village, the inn in it, and a barrow whose guards keep watch stays a landmark."""
    from app.apps.rpg.world.map_atlas import derive_atlas
    from app.apps.rpg.world.map_world_integration import region_graph_from_topology

    graph = region_graph_from_topology({
        "locations": {"loc:riverside": {"name": "Riverside", "region_id": "reg:farm", "services": ["trade"]},
                      "loc:rest": {"name": "Miller's Rest Inn", "region_id": "reg:farm", "services": ["lodging"]},
                      "loc:barrow": {"name": "Old Barrow", "region_id": "reg:farm"}},
        "routes": [{"id": "route:a", "from": "loc:riverside", "to": "loc:rest"},
                   {"id": "route:b", "from": "loc:riverside", "to": "loc:barrow"}]})
    lore = AtlasLore(genre="high fantasy", region_text={"reg:farm": "Farmland around the old cathedral city"},
                     place_text={"loc:riverside": "Riverside. A busy village of millers",
                                 "loc:barrow": "Old Barrow. The guards keep watch"},
                     route_minutes={"route:a": 5, "route:b": 60})
    atlas = derive_atlas(graph, lore)
    kinds = {place.location_id: (place.kind, place.role) for place in atlas.places}
    assert kinds == {"loc:riverside": ("town", ""), "loc:rest": ("building", "inn"), "loc:barrow": ("site", "")}


def test_a_city_venue_reads_its_name_and_its_rooms_are_inside_it() -> None:
    """Review, 2026-12-05: docks are a port by their name, a nightclub an inn; a hero in a venue's own room (an
    opening's ``venue:interior``) is inside the venue."""
    lore = AtlasLore(genre="cyberpunk", place_text={"loc:club": "The Rust Club. A nightclub and neutral exchange",
                                                    "loc:market": "Neon Night Market. Stalls", "loc:spire": "Glass Spire",
                                                    "loc:docks": "Rust Docks. A port trading salvage"})
    session = _city(here="loc:club:interior")
    session["simulation_state"]["world_model"]["locations"]["loc:docks"] = {"name": "Rust Docks", "region_id": "reg:sumps"}
    maps = drawn_maps(session, lore=lore)
    assert maps is not None
    assert maps.atlas.place("loc:club").role == "inn"  # type: ignore[union-attr]
    docks = maps.atlas.place("loc:docks")
    assert docks is not None and (docks.site, docks.role) == ("port", "")
    assert maps.chain("loc:club:interior")[-1] == INTERIOR_PREFIX + "loc:club"
    assert maps.opens(INTERIOR_PREFIX + "loc:club") and not maps.opens(INTERIOR_PREFIX + "loc:market")


def test_a_site_the_world_gives_a_grid_of_its_own_keeps_it() -> None:
    """Q-67: every site has its own ground, but one the world gives a grid of its own keeps that grid as it is (an
    authored map holds the world's hazards and objects; a site's room is laid out by the exploration rule, EV-10)."""
    session = _city()
    places = session["simulation_state"]["world_model"]["locations"]
    places["loc:spire"]["map_id"] = "map:world:spire"  # authored
    places["loc:spire:room-1"] = {"name": "Spire Stair", "region_id": "reg:crown", "site_id": "loc:spire",
                                  "map_id": "map:loc:spire:room-1", "deferred": True}  # as the reducer writes it
    session["simulation_state"]["world_model"]["routes"].append({"id": "route:stair", "from": "loc:spire", "to": "loc:spire:room-1"})
    maps = drawn_maps(session, lore=CITY_LORE)
    assert maps is not None
    assert maps.chain("loc:spire")[-1] == region_map_id("reg:crown") and maps.site_kind("loc:spire") == ""
    assert maps.chain("loc:spire:room-1")[-1] == region_map_id("reg:crown")
    assert maps.repository.find(INTERIOR_PREFIX + "loc:spire") is None
    district = maps.repository.get(region_map_id("reg:crown"))
    assert all(item.child_map_id is None for item in district.objects if item.location_id in {"loc:spire", "loc:spire:room-1"})


def _authored_grid(map_id: str = "map:world:spire"):
    """A world's own grid of a site, as an authored map has it: woods, a road, water, a cliff, two named areas (one a
    secret) and an arrival spawn."""
    from app.apps.rpg.world.map_grid_contracts import (
        GridMapDefinition, GridSpawnPoint, GridZone, TerrainRule, with_grid_definition_hashes)

    return with_grid_definition_hashes(GridMapDefinition(
        map_id=map_id, level="encounter", definition_revision=1, world_id="world:city", world_revision=1,
        width=6, height=4,
        terrain_palette=(TerrainRule(code=".", terrain_id="grass"), TerrainRule(code="r", terrain_id="road", movement_cost=7),
                         TerrainRule(code="f", terrain_id="forest", blocks_sight=True, movement_cost=15),
                         TerrainRule(code="w", terrain_id="water", walkable=False, movement_cost=99),
                         TerrainRule(code="#", terrain_id="cliff", walkable=False, blocks_sight=True, movement_cost=99)),
        terrain_rows=("ff..ww", "f.rr.w", "..rr..", "##..##"),
        spawn_points=(GridSpawnPoint(spawn_point_id="spawn:guide", cell=(4, 2), tags=("npc",)),
                      GridSpawnPoint(spawn_point_id="spawn:arrival", cell=(2, 2), tags=("player", "arrival"))),
        zones=(GridZone(zone_id="zone:ford", name="The Ford", cells=((4, 0), (5, 0))),
               GridZone(zone_id="zone:cache", name="Hidden Cache", cells=((0, 0),), secret=True)),
        metadata={"location_id": "loc:spire"},
    ))


def test_a_site_with_an_authored_map_is_drawn_from_it_square_for_square() -> None:
    """Q-77: a site's ground drawn from the world's own grid has its size, a cell for each square, each terrain drawn
    by what its rule says it is (woods a tree on grass, a road dirt, water, a cliff rock), the way in on its arrival
    square and its named areas as labels, none a secret."""
    from app.apps.rpg.world.map_grid_ground import grid_ground_definition
    from app.apps.rpg.world.map_interior_assembler import CELL

    ground = grid_ground_definition(_authored_grid(), map_id=INTERIOR_PREFIX + "loc:spire", location_id="loc:spire",
                                    name="The Spire", seed=7, parent_map_id=region_map_id("reg:crown"),
                                    art_style="cyber")
    assert ground is not None and ground.level == "interior" and ground.terrain is not None
    assert ground.terrain.rows == ("gggg==", "ggyyg=", "ggyygg", "oogg" + "oo")
    assert (ground.bounds.width, ground.bounds.height) == (6 * CELL, 4 * CELL)
    door = next(item for item in ground.objects if item.kind == "entrance")
    assert (door.x // CELL, door.y // CELL) == (2, 2) and door.label == "Way in" and door.location_id == "loc:spire"
    assert "door" not in door.tags and "arrival" in door.tags  # an arrival, never drawn as a door in a wall
    trees = sorted((item.x // CELL, item.y // CELL - 1) for item in ground.objects if "tree" in item.tags)
    assert trees == [(0, 0), (0, 1), (1, 0)]
    assert [label.text for label in ground.labels] == ["The Ford"]
    assert grid_ground_definition(_authored_grid(), map_id="interior:x", location_id="loc:spire", name="The Spire",
                                  seed=7, parent_map_id=None, art_style="cyber") is not None


def test_an_authored_sites_ground_is_drawn_when_its_grid_is_given_and_its_grid_stays_its_own() -> None:
    """Q-77: given the world's own grid (the map routes give it), an authored site has its ground under its district,
    drawn from that grid and never designed; without it (the turn), the site keeps its district's map. The card shows
    everyone where the grid has them."""
    from app.apps.rpg.world.map_people import GridStanding

    session = _city(here="loc:spire")
    session["simulation_state"]["world_model"]["locations"]["loc:spire"]["map_id"] = "map:world:spire"
    session["simulation_state"]["world_model"]["npcs"] = {"npc:warden": {"name": "Warden Ilse"}}
    grid = _authored_grid()
    plain = drawn_maps(session, lore=CITY_LORE)
    given = drawn_maps(session, lore=CITY_LORE, authored={"loc:spire": grid, "loc:club": _authored_grid("map:club")})
    assert plain is not None and given is not None
    assert plain.chain("loc:spire")[-1] == region_map_id("reg:crown") and plain.ground_grid("loc:spire") is None
    ground_id = INTERIOR_PREFIX + "loc:spire"
    assert given.chain("loc:spire")[-1] == ground_id and given.ground_grid("loc:spire") == grid
    assert given.ground_grid("loc:club") is None  # no authored map on the world's place: the grid is not its own
    assert given.site_kind("loc:spire") == "" and given.designable(ground_id) == "" and given.redesignable(ground_id) == ""
    drawing = given.repository.get(ground_id)
    assert drawing.parent_map_id == region_map_id("reg:crown") and drawing.terrain.rows[0] == "gggg=="
    district = given.repository.get(region_map_id("reg:crown"))
    assert next(item.child_map_id for item in district.objects if item.location_id == "loc:spire") == ground_id
    standing = GridStanding(hero=(3, 1), people=(("npc:warden", (5, 2)),))
    overlay = given.browse_overlay(session, ground_id, standing)
    cell = drawing.terrain.cell
    marks = {marker.id: (marker.x // cell, marker.y // cell, marker.label) for marker in overlay.markers}
    assert marks["marker:player"][:2] == (3, 1) and marks["marker:npc:npc:warden"] == (5, 2, "Warden Ilse")


def test_the_turn_never_lays_an_authored_sites_grid_out_from_its_drawing(monkeypatch) -> None:
    """Q-77: the turn's room is no ground drawn from the world's own grid, so the place keeps that grid."""
    import app.apps.rpg.genesis.worlds.campaign_drawn_maps as campaign_maps

    session = _city(here="loc:spire")
    session["simulation_state"]["world_model"]["locations"]["loc:spire"]["map_id"] = "map:world:spire"
    given = drawn_maps(session, lore=CITY_LORE, authored={"loc:spire": _authored_grid()})
    asked: list[dict] = []

    def drawing(*_args, **kwargs):
        asked.append(kwargs)
        return given

    monkeypatch.setattr(campaign_maps, "campaign_drawn_maps", drawing)
    assert campaign_maps.drawn_room(session, "loc:spire") is None  # were the grids given, the ground is refused
    assert campaign_maps.drawn_room(session, "loc:club") is not None  # a venue's room is still laid out from its drawing
    assert asked and all(not call.get("with_authored") for call in asked)  # and the turn never asks for the grids


def test_a_part_of_an_authored_site_is_in_it_and_has_no_ground_of_its_own() -> None:
    """Review, 2026-12-07: a part of a site that keeps its own grid (``{site}:interior``) is in that site, whether or
    not the site's grid is given: without it (the turn), its chain ends at the region and the turn keeps its grid;
    with it (the map routes), it is on the site's ground."""
    session = _city(here="loc:club:interior")
    session["simulation_state"]["world_model"]["locations"]["loc:club"]["map_id"] = "map:world:club"
    plain = drawn_maps(session, lore=CITY_LORE)
    given = drawn_maps(session, lore=CITY_LORE, authored={"loc:club": _authored_grid("map:world:club")})
    assert plain is not None and given is not None
    for part in ("loc:club:interior", "loc:club:interior:back"):
        assert part not in plain.grounds() and plain.chain(part)[-1] == region_map_id("reg:sumps")
        assert given.chain(part)[-1] == INTERIOR_PREFIX + "loc:club"


def test_a_sites_room_is_no_authored_map_though_it_names_one() -> None:
    """Review, 2026-12-07: a site's room (EV-10) names its map (``map:{room}``) beside its site's id; the exploration
    rule lays it out, so no ground is drawn from it even if its grid is given."""
    from app.apps.rpg.world.map_drawn import authored_map_ids

    session = _city(here="loc:spire")
    places = session["simulation_state"]["world_model"]["locations"]
    places["loc:spire:room-1"] = {"name": "Spire Stair", "region_id": "reg:crown", "site_id": "loc:spire",
                                  "map_id": "map:loc:spire:room-1", "deferred": True}
    session["simulation_state"]["world_model"]["routes"].append({"id": "route:stair", "from": "loc:spire", "to": "loc:spire:room-1"})
    assert authored_map_ids(places) == {}
    maps = drawn_maps(session, lore=CITY_LORE, authored={"loc:spire:room-1": _authored_grid("map:loc:spire:room-1")})
    assert maps is not None and "loc:spire:room-1" not in maps.grounds()
    assert maps.chain("loc:spire:room-1")[-1] == region_map_id("reg:crown")


def test_a_grounds_terrain_is_what_its_rule_and_name_say_and_its_way_in_is_the_turns_arrival() -> None:
    """Review, 2026-12-07: a terrain the rule leaves open is read by its name, never a chasm or a tree by default; the
    way in is where the turn puts the hero (``map_instance_runtime.arrival_cell``: a ``start`` spawn too)."""
    from app.apps.rpg.world.map_grid_contracts import GridSpawnPoint, TerrainRule
    from app.apps.rpg.world.map_grid_ground import DROP, arrival_square, ground_code
    from app.apps.rpg.world.map_instance_runtime import arrival_cell

    blocked = {"open-air": DROP, "void-crack": DROP, "river": "=", "iron-fence": "o", "lava": "o"}
    for name, code in blocked.items():
        assert ground_code(TerrainRule(code="z", terrain_id=name, walkable=False)) == code, name
    assert ground_code(TerrainRule(code="z", terrain_id="thick-fog", blocks_sight=True)) == "g"
    assert ground_code(TerrainRule(code="z", terrain_id="old-forest", blocks_sight=True)) == "woods"
    assert ground_code(TerrainRule(code="z", terrain_id="stone-path")) == "r"
    grid = _authored_grid().model_copy(update={"spawn_points": (
        GridSpawnPoint(spawn_point_id="spawn:z", cell=(4, 2), tags=("npc",)),
        GridSpawnPoint(spawn_point_id="spawn:start", cell=(3, 2), tags=("start",)))})
    assert arrival_square(grid) == tuple(arrival_cell(grid)) == (3, 2)


def test_only_a_venues_own_rooms_are_inside_it() -> None:
    """Re-review, 2026-12-05: a room under a venue's room is inside the venue; its outskirts, or a shop whose id
    extends the venue's, stand on their own (the hero there is not inside, and the shop keeps its own inside)."""
    session = _city(here="loc:club:interior:back")
    places = session["simulation_state"]["world_model"]["locations"]
    places["loc:club:outskirts"] = {"name": "The Rust Club Outskirts", "region_id": ""}
    places["loc:club:shop"] = {"name": "Corner Shop", "region_id": "reg:sumps", "services": ["trade"]}
    session["simulation_state"]["world_model"]["routes"].append({"id": "route:out", "from": "loc:club", "to": "loc:club:outskirts"})
    maps = drawn_maps(session, lore=CITY_LORE)
    assert maps is not None
    assert maps.chain("loc:club:interior:back")[-1] == INTERIOR_PREFIX + "loc:club" and maps.opens(INTERIOR_PREFIX + "loc:club")
    assert maps.chain("loc:club:outskirts")[-1] == INTERIOR_PREFIX + "loc:club:outskirts"  # its own ground (Q-67)
    shop = maps.atlas.place("loc:club:shop")
    assert shop is not None and shop.role == "market"
    outside = drawn_maps({**session, "simulation_state": {**session["simulation_state"], "location_id": "loc:club:outskirts"}},
                         lore=CITY_LORE)
    assert outside is not None and not outside.opens(INTERIOR_PREFIX + "loc:club")


def test_a_city_place_is_what_its_name_says_before_its_lore() -> None:
    from app.apps.rpg.world.map_atlas import derive_atlas
    from app.apps.rpg.world.map_world_integration import region_graph_from_topology

    names = {"loc:a": "Spire Lounge", "loc:b": "Temple Bar", "loc:c": "Rust Docks"}
    graph = region_graph_from_topology({"locations": {key: {"name": name, "region_id": "reg:d"} for key, name in names.items()},
                                        "routes": []})
    atlas = derive_atlas(graph, AtlasLore(genre="cyberpunk", place_text={"loc:c": "Rust Docks. Cranes and a club"}))
    read = {place.location_id: (place.kind, place.role, place.site) for place in atlas.places}
    assert read["loc:a"][1] == read["loc:b"][1] == "inn" and read["loc:c"] == ("site", "", "port")


def test_a_proposal_cannot_make_a_venues_room_a_venue() -> None:
    maps = drawn_maps(_city(), lore=CITY_LORE)
    assert maps is not None
    for row in ({"location_id": "loc:club:interior", "kind": "site", "role": "inn"},
                {"location_id": "loc:club:interior", "kind": "building", "host": "loc:market", "role": "inn"}):
        proposal = {"places": [{"location_id": "loc:market", "kind": "town"}, row]}
        checked, _ = checked_atlas(proposal, maps.model.graph, CITY_LORE)
        room = checked.place("loc:club:interior")
        assert room is not None and (room.kind, room.role, room.host) == ("site", "", "")  # still the club's room


def test_a_fantasy_dock_stays_a_building_of_its_town_and_a_part_is_read_by_whole_words() -> None:
    """Re-review, 2026-12-05: the city readings leave fantasy worlds as they were (a dock by a town is a building of
    it), and a part loses its parent's name only as whole words ("Supermarket" under "Market" stays a market)."""
    from app.apps.rpg.world.map_atlas import derive_atlas
    from app.apps.rpg.world.map_world_integration import region_graph_from_topology

    fantasy = region_graph_from_topology({
        "locations": {"loc:t": {"name": "Saltby", "region_id": "reg:a", "services": ["trade"]},
                      "loc:d": {"name": "Fishers Dock", "region_id": "reg:a", "services": ["trade"]}},
        "routes": [{"id": "route:t:d", "from": "loc:t", "to": "loc:d"}]})
    dock = derive_atlas(fantasy, AtlasLore(genre="high fantasy", route_minutes={"route:t:d": 5})).place("loc:d")
    assert dock is not None and (dock.kind, dock.host, dock.role) == ("building", "loc:t", "stable")

    city = region_graph_from_topology({
        "locations": {"loc:m": {"name": "Market", "region_id": "reg:a"},
                      "loc:m:super": {"name": "Supermarket", "region_id": "reg:a"}}, "routes": []})
    shop = derive_atlas(city, AtlasLore(genre="cyberpunk")).place("loc:m:super")
    assert shop is not None and shop.role == "market"


def test_no_building_is_left_in_a_town_that_became_a_venues_room() -> None:
    """Last review, 2026-12-05: a proposal making a venue's room a town, with a building in it, leaves that building
    a venue where it stands rather than in a town that is no longer one; a cyber place outside the city districts
    reads its kind and its role from one table (a harbour's docks are a stable there, as in any world)."""
    from app.apps.rpg.world.map_atlas import derive_atlas
    from app.apps.rpg.world.map_world_integration import region_graph_from_topology

    maps = drawn_maps(_city(), lore=CITY_LORE)
    assert maps is not None
    proposal = {"places": [{"location_id": "loc:club:interior", "kind": "town"},
                           {"location_id": "loc:market", "kind": "building", "host": "loc:club:interior", "role": "market"}]}
    checked, findings = checked_atlas(proposal, maps.model.graph, CITY_LORE)
    market = checked.place("loc:market")
    assert market is not None and (market.kind, market.host, market.role) == ("site", "", "market")
    assert "loc:market.host" in findings

    harbour = region_graph_from_topology({"locations": {"loc:d": {"name": "Rust Docks", "region_id": "reg:h",
                                                                  "services": ["repair"]}}, "routes": []})
    docks = derive_atlas(harbour, AtlasLore(genre="cyberpunk", region_text={"reg:h": "A harbor on the sea coast"})).place("loc:d")
    assert docks is not None and docks.role == "stable"


def _designed_maps(**kwargs):
    """The maps with the tavern described in the lore, its design passed in as stored (roadmap §7 Q-16)."""
    from dataclasses import replace as replaced

    lore = replaced(LORE, place_text={"loc:tavern": "The Copper Kettle: a round taproom around a well."})
    maps = drawn_maps(_session(here="loc:tavern", discovered=("loc:grove", "loc:village", "loc:tavern")),
                      lore=lore, **kwargs)
    assert maps is not None
    return maps


def test_a_described_place_without_a_design_is_drawn_from_its_role_while_its_design_is_on_its_way():
    from app.apps.rpg.world.map_interior_design import checked_design

    maps = _designed_maps()
    interior_id = INTERIOR_PREFIX + "loc:tavern"
    assert maps.designable(interior_id) == "loc:tavern"
    assert maps.designable(INTERIOR_PREFIX + "loc:guild") == ""  # no description to design it from
    assert maps.designable(settlement_map_id("loc:village")) == ""
    waiting = maps.repository.get(interior_id)
    assert waiting.design == "pending" and waiting.pieces == ()
    settled = _designed_maps(settled=frozenset({"loc:tavern"}), design_key="settled")
    assert settled.designable(interior_id) == "" and settled.repository.get(interior_id).design == ""
    # With no model to ask, nothing is on its way: the role's plan is drawn as it is, not marked pending.
    no_model = _designed_maps(can_design=False)
    assert no_model.designable(interior_id) == "" and no_model.repository.get(interior_id).design == ""
    assert no_model.repository.get(interior_id).definition_revision != waiting.definition_revision

    answer = {"shape": "round", "front": {"label": "Taproom", "floor": "stone", "furniture": [
        {"kind": "well", "label": "The well", "where": "center"}, {"kind": "counter", "label": "Bar", "where": "back",
                                                                  "cells": [3, 1]}]},
              "new_pieces": [{"id": "well", "label": "Well", "cells": [2, 2], "shapes": [
                  {"type": "circle", "cx": 1, "cy": 1, "r": 0.9, "fill": "stone.base", "stroke": "stone.line"},
                  {"type": "circle", "cx": 1, "cy": 1, "r": 0.6, "fill": "water"},
                  {"type": "rect", "x": 0.2, "y": 0.9, "w": 1.6, "h": 0.2, "fill": "wood.base"}]}]}
    design, _ = checked_design(answer)
    designed = _designed_maps(designs={"loc:tavern": design}, design_key="designed")
    drawn = designed.repository.get(interior_id)
    assert drawn.design == "designed" and [piece.kind for piece in drawn.pieces] == ["piece:well"]
    assert [label.text for label in drawn.labels] == ["Taproom"]
    assert designed.designable(interior_id) == ""
    assert drawn.definition_revision != waiting.definition_revision

    # A redesign for the campaign (Q-16): the design shown stands, marked, until the new one is ready; then it may be
    # undone. A place being designed is not redesigned again.
    assert designed.redesignable(interior_id) == "loc:tavern" and designed.redesignable(settlement_map_id("loc:village")) == ""
    redesigning = _designed_maps(designs={"loc:tavern": design}, designing=frozenset({"loc:tavern"}),
                                 undoable=frozenset({"loc:tavern"}), design_key="redesigning")
    shown = redesigning.repository.get(interior_id)
    assert shown.design == "redesigning" and not shown.design_undo and shown.pieces == drawn.pieces
    assert redesigning.redesignable(interior_id) == ""
    undoable = _designed_maps(designs={"loc:tavern": design}, undoable=frozenset({"loc:tavern"}), design_key="undo")
    assert undoable.repository.get(interior_id).design_undo is True
    assert len({drawn.definition_revision, shown.definition_revision,
                undoable.repository.get(interior_id).definition_revision}) == 3


def _in_the_tavern(*, tick: int = 7, focus: str = "", present: tuple[str, ...] = ("npc:mara", "npc:tobin"),
                   where: str = "loc:tavern") -> dict:
    session = _session(here="loc:tavern", discovered=("loc:grove", "loc:village", "loc:tavern"))
    session["simulation_state"].update({
        "tick": tick,
        "npc_index": {"npc:mara": {"name": "Mara"}, "npc:tobin": {"name": "Tobin"}, "npc:ash": {"name": "Ash"}},
        "present_npc_state": {"location_id": where, "present_npc_ids": list(present)},
    })
    session["runtime_state"] = {"dialogue_focus": {"target_id": focus, "target_name": "", "tick": tick}} if focus else {}
    return session


def _standing(session: dict) -> tuple[MapDefinition, dict[str, tuple[int, int]], tuple[int, int]]:
    maps = drawn_maps(session, lore=LORE)
    interior = maps.repository.get(INTERIOR_PREFIX + "loc:tavern")
    overlay = maps.browse_overlay(session, interior.map_id)
    cell = interior.terrain.cell
    people = {marker.label: (marker.x // cell, marker.y // cell) for marker in overlay.markers if marker.kind == "npc"}
    hero = next(marker for marker in overlay.markers if marker.kind == "player")
    return interior, people, (hero.x, hero.y)


def test_the_people_here_stand_on_the_rooms_open_floor_and_the_hero_at_the_door():
    session = _in_the_tavern()
    before = copy.deepcopy(session)
    interior, people, hero = _standing(session)
    assert set(people) == {"Mara", "Tobin"} and len(set(people.values())) == 2
    furniture = set()
    for item in interior.objects:
        if item.kind == "prop":
            columns, rows = (int(part) for part in item.tags[2].removeprefix("cells:").split("x"))
            left, top = (item.x - columns * interior.terrain.cell // 2) // interior.terrain.cell, item.y // interior.terrain.cell - rows
            furniture |= {(left + dx, top + dy) for dx in range(columns) for dy in range(rows)}
    for column, row in people.values():
        assert interior.terrain.rows[row][column] in {".", ",", "k", "r", "y", "n"} and (column, row) not in furniture
    door = next(item for item in interior.objects if item.kind == "entrance")
    assert hero == (door.x, door.y)
    assert session == before  # a read: nothing is stored
    elsewhere = _standing(_in_the_tavern(where="loc:village"))[1]
    assert elsewhere == {}  # who is here is the routines', for this place only


def test_the_hero_stands_beside_the_one_they_talk_to_and_the_others_move_about_their_spot():
    people = _standing(_in_the_tavern(focus="npc:mara"))[1]
    interior, _, hero = _standing(_in_the_tavern(focus="npc:mara"))
    cell = interior.terrain.cell
    hero_cell = (hero[0] // cell, hero[1] // cell)
    mara = people["Mara"]
    assert max(abs(hero_cell[0] - mara[0]), abs(hero_cell[1] - mara[1])) == 1
    door = next(item for item in interior.objects if item.kind == "entrance")
    assert hero != (door.x, door.y)
    # From turn to turn: the one the hero talks to stays; the others move about their own spot, never far.
    turns = [_standing(_in_the_tavern(tick=tick, focus="npc:mara"))[1] for tick in range(7, 17)]
    assert {turn["Mara"] for turn in turns} == {mara}
    tobin = {turn["Tobin"] for turn in turns}
    assert len(tobin) > 1
    assert max(abs(a[0] - b[0]) for a in tobin for b in tobin) <= 4 and max(abs(a[1] - b[1]) for a in tobin for b in tobin) <= 4
    assert _standing(_in_the_tavern(tick=9, focus="npc:mara"))[1] == turns[2]  # the same turn reads the same way
    # Talking to someone who is not here leaves the hero at the door.
    assert _standing(_in_the_tavern(focus="npc:ash"))[2] == (door.x, door.y)


def test_a_buildings_design_that_asks_for_the_open_air_is_drawn_walled() -> None:
    """Q-67: only a site is laid out in the open; a building's design asking for it keeps its walls."""
    from app.apps.rpg.world.map_interior_design import checked_design

    design, _ = checked_design({"size": "medium", "shape": "open", "edge": "water",
                                "front": {"label": "Taproom", "floor": "wood", "furniture": []}})
    drawn = _designed_maps(designs={"loc:tavern": design}, design_key="open").repository.get(INTERIOR_PREFIX + "loc:tavern")
    rows = "".join(drawn.terrain.rows)  # type: ignore[union-attr]
    assert "#" in rows and "=" not in rows


def test_a_place_its_author_calls_a_sewer_is_no_venue_whatever_stands_above_it():
    """A cistern under a market was read as the market, and its district's townspeople were given rooms in it."""
    from app.apps.rpg.genesis.worlds.map_atlas_source import atlas_inputs_from_revision
    from app.apps.rpg.world.world_graph import RpgLocationNode, RpgRegionGraph

    def read(**place) -> object:
        row = {"id": "place:cistern", "name": "the Cistern", "region_id": "region:deep",
               "description": "It lies under the night market.", **place}
        _, lore = atlas_inputs_from_revision(
            {"canon": {"themes": ["cyberpunk"], "regions": [{"id": "region:deep", "name": "Deep", "summary": "A city district."}]},
             "topology": {"locations": [row]}})
        graph = RpgRegionGraph(locations={row["id"]: RpgLocationNode(id=row["id"], name=row["name"],
                                                                     region_id=row["region_id"])}, routes=())
        return derive_atlas(graph, lore).place("place:cistern")

    assert read().role == "market"
    assert (read(site_kind="sewer").kind, read(site_kind="sewer").role) == ("site", "")


def test_docks_with_a_store_are_still_a_port_in_the_open():
    """Vesper-9's docks, given a role so that their district has a venue, were drawn as a walled storehouse."""
    from app.apps.rpg.world.map_atlas import AtlasPlace

    assert AtlasPlace("place:docks", site="port", role="storehouse").ground == "port"
    assert AtlasPlace("place:old", site="ruin").ground == "ruin" and AtlasPlace("place:stone").ground == "landmark"
    assert AtlasPlace("place:club", site="landmark", role="inn").ground == ""
    assert AtlasPlace("place:station", site="tower", role="hall").ground == ""
    assert AtlasPlace("place:shop", kind="building", role="smithy").ground == ""
