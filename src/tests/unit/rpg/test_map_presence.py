"""What the maps show of the hour, the weather and the ways walked (docs/rpg/design/maps.md, "Night and weather" and
"Walking"): read from the campaign, stored nowhere."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from app.apps.rpg.edge.api.feature_routes import rpg_map_routes
from app.apps.rpg.foundation.state.access import turn_count_of
from app.apps.rpg.rules import weather
from app.apps.rpg.world.environment import build_initial_environment_seed_state
from app.apps.rpg.world.map_atlas_assembler import WORLD_MAP_ID, region_map_id, settlement_map_id
from app.apps.rpg.world.map_drawn import INTERIOR_PREFIX, drawn_maps
from app.apps.rpg.world.map_grid_contracts import GridActorPlacement
from app.apps.rpg.world.map_interior_grid import door_cell, drawn_grid_map_id, interior_grid
from app.apps.rpg.world.map_instance_runtime import create_map_instance_snapshot
from app.apps.rpg.world.map_living_state import merge_living_overlay_payload, project_living_map_state
from app.apps.rpg.world.map_observer_runtime import observe_map, project_observer_knowledge
from app.apps.rpg.world.map_observer_service import _shown, _walks_seen
from app.apps.rpg.world.tactical_spatial import grid_turn_summary
from tests.unit.rpg.test_drawn_maps import LORE, PLACES, _session

VILLAGE, TAVERN, RUINS = "loc:village", "loc:tavern", "loc:ruins"


def _campaign(here: str = VILLAGE, *, live: bool = True) -> dict:
    session = _session(here=here, discovered=tuple(PLACES))
    simulation = session["simulation_state"]
    simulation["player_state"] = {"location_id": here}
    simulation["world_model"]["locations"] = {
        place: {"name": name, "region_id": region, "environment": {"climate_profile_id": "temperate_hills"}}
        for place, (name, region) in PLACES.items()}
    if live:
        simulation["environment"] = build_initial_environment_seed_state(
            campaign_seed=7, campaign_contract={}, location_id=here, location={"time_label": "Day 1 • 23:00"},
            place_environment={"region_id": PLACES[here][1], "climate_profile_id": "temperate_hills"})["environment"]
        simulation["environment"].setdefault("skies", {})
    return session


def _environment(session: dict, map_id: str) -> dict:
    maps = drawn_maps(session, lore=LORE)
    assert maps is not None
    return dict(maps.browse_overlay(session, map_id).environment)


@pytest.fixture
def raining(monkeypatch) -> None:
    now = weather.here
    monkeypatch.setattr(weather, "here", lambda *args, **kwargs: replace(now(*args, **kwargs), sky="rain", strength="heavy"))


def test_the_maps_the_hero_is_under_have_the_hour_and_the_weather_there(raining) -> None:
    session = _campaign()
    for map_id in (region_map_id("reg:march"), settlement_map_id(VILLAGE)):
        shown = _environment(session, map_id)
        assert (shown["light"], shown["weather"], shown["strength"]) == ("night", "rain", "heavy"), map_id
        assert set(shown) == {"light", "weather", "strength", "ground", "visibility", "season"}


def test_the_world_and_the_places_the_hero_is_not_in_have_the_hour_alone(raining) -> None:
    session = _campaign()
    for map_id in (WORLD_MAP_ID, region_map_id("reg:peaks"), settlement_map_id("loc:city")):
        assert _environment(session, map_id) == {"light": "night"}, map_id


def test_a_room_is_inside_and_a_ruin_is_under_the_sky(raining) -> None:
    assert _environment(_campaign(TAVERN), INTERIOR_PREFIX + TAVERN) == {"light": "night", "shelter": "inside"}
    assert _environment(_campaign(RUINS), INTERIOR_PREFIX + RUINS)["weather"] == "rain"


def test_a_cave_has_no_sky_however_open_its_ground(raining) -> None:
    session = _campaign(RUINS)
    maps = drawn_maps(session, lore=LORE)
    cave = replace(maps, atlas=replace(maps.atlas, places=tuple(
        replace(place, site="cave") if place.location_id == RUINS else place for place in maps.atlas.places)))
    definition = maps.repository.get(INTERIOR_PREFIX + RUINS)
    simulation = session["simulation_state"]
    assert maps.environment(definition, simulation)["weather"] == "rain"
    assert cave.environment(definition, simulation) == {"light": "night", "shelter": "inside"}


def test_a_drawn_map_never_shows_the_new_game_templates_weather() -> None:
    """A campaign from before the live weather has none; ``state.world`` still says what the template said."""
    session = _campaign(live=False)
    session["state"]["world"] = {"weather": "snow", "light": "moonlight", "time": "Night"}
    maps = drawn_maps(session, lore=LORE)
    definition = maps.repository.get(settlement_map_id(VILLAGE))
    living = project_living_map_state(session, definition)
    assert merge_living_overlay_payload({"environment": _environment(session, definition.map_id)}, (), living)["environment"] == {}
    plain = replace(definition, art_style="")  # an older map, drawn by hand, still reads it
    assert project_living_map_state(session, plain).environment["weather"] == "snow"


def test_the_turns_own_overlay_has_the_campaigns_weather_too(monkeypatch, raining) -> None:
    session = _campaign()
    maps = drawn_maps(session, lore=LORE)
    map_id = settlement_map_id(VILLAGE)
    ready = replace(maps.browse_overlay(session, map_id), environment={"weather": "snow"})
    monkeypatch.setattr(rpg_map_routes, "_drawn_maps", lambda _session: maps)
    monkeypatch.setattr(rpg_map_routes, "_drawn_definition", lambda *_args: maps.repository.get(map_id))
    monkeypatch.setattr(rpg_map_routes, "project_session_map_overlay", lambda *_args: ready)
    _definition, overlay = rpg_map_routes._drawn_overlay(session, map_id)
    assert overlay.environment["weather"] == "rain"


def test_a_rooms_grid_says_where_its_door_is() -> None:
    drawn = drawn_maps(_campaign(TAVERN), lore=LORE).repository.get(INTERIOR_PREFIX + TAVERN)
    grid = interior_grid(drawn, map_id=drawn_grid_map_id("campaign:t", drawn.map_id), location_id=TAVERN, world_id="world:t",
                         world_revision=1)
    assert grid is not None
    snapshot = create_map_instance_snapshot(map_instance_id="i", campaign_id="campaign:t", location_id=TAVERN, definition=grid,
                                             actors=(GridActorPlacement(actor_id="player:t", cell=door_cell(drawn)),))
    known, _event = observe_map(grid, snapshot, observer_actor_id="player:t")
    door = project_observer_knowledge(grid, snapshot, known)["grid"]["door"]
    entrance = next(item for item in drawn.objects if item.kind == "entrance")
    assert door == [entrance.x // drawn.terrain.cell, entrance.y // drawn.terrain.cell]


def _fight(*log: dict) -> dict:
    return {"combat_state": {"active": True, "round": 3, "current_actor_id": "player", "combat_log": list(log),
                             "participants": {"player": {"side": "party", "hp": 9},
                                              "enemy:wolf:1": {"side": "enemy", "hp": 4}}}}


def test_the_grid_has_the_squares_walked_this_round_and_the_last_in_the_logs_order() -> None:
    walks = grid_turn_summary(_fight(
        {"round": 1, "actor_id": "player", "path": [[0, 0], [1, 0]]},
        {"round": 2, "actor_id": "enemy:wolf:1", "path": [[5, 5], [4, 4], [3, 4]]},
        {"round": 3, "actor_id": "player"},
        {"round": 3, "actor_id": "player", "path": [[1, 0]]},
        {"round": 3, "actor_id": "player", "path": [[1, 0], [1, 1]]},
    ), "s1", "player:s1")["walks"]
    assert walks == [{"n": 1, "actor_id": "enemy:wolf:1", "path": [[5, 5], [4, 4], [3, 4]]},
                     {"n": 4, "actor_id": "player:s1", "path": [[1, 0], [1, 1]]}]


def test_of_a_walk_the_hero_sees_only_the_squares_in_their_sight() -> None:
    shown = {"actors": [{"actor_id": "enemy:wolf:1"}]}
    walk = {"n": 1, "actor_id": "enemy:wolf:1", "path": [[0, 0], [1, 0], [2, 0], [3, 0]]}
    assert _walks_seen([walk], shown, {(0, 0), (2, 0), (3, 0)}) == [{**walk, "path": [[2, 0], [3, 0]]}]  # from the dark
    assert _walks_seen([walk], shown, {(3, 0)}) == []  # one square is no way
    assert _walks_seen([{**walk, "actor_id": "enemy:lurker"}], shown, {(0, 0), (1, 0), (2, 0), (3, 0)}) == []


def test_a_room_says_who_is_here_and_who_is_dead_on_the_drawing_and_on_the_grid() -> None:
    session = _campaign(TAVERN)
    simulation = session["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:mara": {"name": "Mara"}, "npc:olen": {"name": "Olen", "dead": True},
                                         "npc:away": {"name": "Away"}}
    simulation["present_npc_state"] = {"location_id": TAVERN, "present_npc_ids": ["npc:mara", "npc:olen"]}
    maps = drawn_maps(session, lore=LORE)
    drawn = maps.repository.get(INTERIOR_PREFIX + TAVERN)
    about = {"here": ("npc:mara",), "dead": ("npc:olen",)}
    assert maps.browse_overlay(session, drawn.map_id).people == about
    assert maps.browse_overlay(session, settlement_map_id(VILLAGE)).people == {}  # a town's people are at home, not here
    grid = interior_grid(drawn, map_id=drawn_grid_map_id("campaign:t", drawn.map_id), location_id=TAVERN, world_id="world:t",
                         world_revision=1)
    snapshot = create_map_instance_snapshot(map_instance_id="i", campaign_id="campaign:t", location_id=TAVERN, definition=grid,
                                             actors=(GridActorPlacement(actor_id="player:t", cell=door_cell(drawn)),))
    known, _event = observe_map(grid, snapshot, observer_actor_id="player:t")
    view = _shown({"tactical": {"combat_active": False}}, project_observer_knowledge(grid, snapshot, known), grid, snapshot, session)
    assert view["projection"]["people"] == about


def test_the_map_chain_says_where_the_hero_is_on_the_maps_above_their_room_and_which_turn_it_is(monkeypatch) -> None:
    def chain(here: str) -> dict:
        session = _campaign(here)
        monkeypatch.setattr(rpg_map_routes, "_load_session_or_404", lambda _session_id: session)
        monkeypatch.setattr(rpg_map_routes, "_drawn_maps", lambda _session: drawn_maps(session, lore=LORE))
        router, app = APIRouter(), FastAPI()
        rpg_map_routes.register_rpg_map_routes(router, SimpleNamespace())
        app.include_router(router)
        response = TestClient(app).get("/api/rpg/sessions/session:one/map-chain")
        assert response.status_code == 200, response.text
        return response.json()

    tavern, ruins = chain(TAVERN), chain(RUINS)
    points = {row["map_id"]: (row["x"], row["y"]) for row in tavern["points"]}
    assert list(points) == [WORLD_MAP_ID, region_map_id("reg:march"), settlement_map_id(VILLAGE)]  # its room stands them in itself
    assert tavern["chain"][-1] == INTERIOR_PREFIX + TAVERN and tavern["turn"] == turn_count_of(_campaign(TAVERN))
    elsewhere = {row["map_id"]: (row["x"], row["y"]) for row in ruins["points"]}
    assert elsewhere[WORLD_MAP_ID] != points[WORLD_MAP_ID]  # another region: the way between is the world map's
    ruined = region_map_id(PLACES[RUINS][1])
    marker = next(marker for marker in drawn_maps(_campaign(RUINS), lore=LORE).browse_overlay(_campaign(RUINS), ruined).markers
                  if marker.kind == "player")
    assert elsewhere[ruined] == (marker.x, marker.y)
