"""The tactical grid's own rules (RQ-2.6; docs/rpg/design/combat.md): movement in a fight, cover and the grid's view.

The grid's commands are turns through the turn pipeline (``session/turn/tactical.py``; the playthrough's
``test_the_fight_stands_on_the_local_map`` plays them); these are the rules they read.
"""
from __future__ import annotations

from fastapi import FastAPI

from app.apps.rpg.edge.api.feature_routes.rpg_tactical_spatial_routes import register_rpg_tactical_spatial_routes
from app.apps.rpg.world.map_grid_contracts import (
    GridActorPlacement,
    GridMapDefinition,
    TerrainRule,
    with_grid_definition_hashes,
)
from app.apps.rpg.world.map_instance_runtime import create_map_instance_snapshot
from app.apps.rpg.world.tactical_spatial import (
    evaluate_cover,
    fighters_on_grid,
    grid_turn_summary,
    people_on_grid,
)
from tests.support.routers import include_router_registrar


def _definition(*, low_cover: bool = False) -> GridMapDefinition:
    rows = ["......." for _ in range(5)]
    palette = [TerrainRule(code=".", terrain_id="floor")]
    if low_cover:
        rows[2] = "..c...."
        palette.append(TerrainRule(code="c", terrain_id="low_cover", walkable=False, blocks_sight=False))
    return with_grid_definition_hashes(GridMapDefinition(
        map_id="map:tactical", level="encounter", definition_revision=1, world_id="world:tactical", world_revision=1,
        width=7, height=5, terrain_palette=tuple(palette), terrain_rows=tuple(rows)))


def _snapshot(definition: GridMapDefinition, *, player=(1, 2), enemy=(1, 1)):
    return create_map_instance_snapshot(
        map_instance_id="campaign:a:map:tactical", campaign_id="campaign:a", location_id="location:tactical",
        definition=definition,
        actors=(GridActorPlacement(actor_id="player:a", cell=player), GridActorPlacement(actor_id="enemy:a", cell=enemy)))


def test_low_cover_between_attacker_and_target_is_full_cover() -> None:
    definition = _definition(low_cover=True)
    cover = evaluate_cover(definition, _snapshot(definition, player=(1, 2), enemy=(3, 2)),
                           attacker_id="player:a", target_id="enemy:a")
    assert (cover.level, cover.defense_bonus, cover.line_of_sight) == ("full", 5, True)
    open_ground = evaluate_cover(_definition(), _snapshot(_definition()), attacker_id="player:a", target_id="enemy:a")
    assert (open_ground.level, open_ground.defense_bonus) == ("none", 0)


def test_the_grid_shows_whose_turn_it_is_and_who_can_be_attacked() -> None:
    assert grid_turn_summary({}, "s1", "player:s1") == {"combat_active": False, "actor_names": {}}
    simulation = {"combat_state": {
        "active": True, "round": 2, "turn_index": 0, "current_actor_id": "player",
        "hero_turn": {"max_points": 8, "points_left": 5, "parts": [["base", 8]], "blows": 1, "acted": True},
        "participants": {"player": {"side": "party", "hp": 10}, "npc:liora": {"side": "party", "hp": 9},
                         "enemy:wolf:1": {"side": "enemy", "hp": 4, "name": "Echo Wolf"},
                         "enemy:wolf:2": {"side": "enemy", "hp": 0, "name": "Echo Wolf"}},
    }}
    assert grid_turn_summary(simulation, "s1", "player:s1") == {
        "combat_active": True, "round": 2, "current_actor_id": "player:s1", "your_turn": True,
        "points_left": 5, "max_points": 8, "from": "8 points", "first": False, "end_defence": 1,
        "prices": {"blow": 3, "square": 1, "hard_square": 2, "open_ground": 10, "step_clear": 4, "close_in": 4},
        "reach": 1, "shoots": False, "ammunition": {}, "off_grid": False, "hostile_actor_ids": ["enemy:wolf:1"], "locked": [], "ground": [],
        "walks": [],
        "ally_actor_ids": ["npc:liora"], "beside": [], "called": {},
        "actor_names": {"enemy:wolf:1": "Echo Wolf", "enemy:wolf:2": "Echo Wolf"}}  # the foes by name, not id
    assert grid_turn_summary(simulation, "s1", "enemy:wolf:1")["your_turn"] is False
    simulation["combat_state"]["participants"]["enemy:wolf:1"]["preparing"] = {"name": "Howl", "squares": [[2, 3], [2, 4]]}
    assert grid_turn_summary(simulation, "s1", "player:s1")["locked"] == [  # powers.md, 7: what to be out of
        {"actor_id": "enemy:wolf:1", "name": "Howl", "cells": [[2, 3], [2, 4]]}]


def test_the_grid_names_the_people_here_by_their_names_not_their_ids() -> None:
    """The playtest: the map's roster read "Colette Moreau D3e453", a name made of a townsperson's id."""
    here, elsewhere = "loc:platform", "loc:depot"
    simulation = {
        "player_state": {"location_id": here, "party_state": {"companions": [{"npc_id": "npc:mara"}]}},
        "present_npc_state": {"location_id": here, "present_npc_ids": ["pop:d3e453:colette-moreau"]},
        "npc_index": {"pop:d3e453:colette-moreau": {"name": "Colette Moreau", "location_id": elsewhere},
                      "pop:8e8138:karim-haddad": {"name": "Karim Haddad", "location_id": here},
                      "pop:111111:far-away": {"name": "Far Away", "location_id": elsewhere}},
        "world_model": {"npcs": {"npc:mara": {"name": "Mara Venn", "location_id": elsewhere}}},
    }
    assert grid_turn_summary(simulation, "s1", "player:s1")["actor_names"] == {
        "pop:d3e453:colette-moreau": "Colette Moreau",  # present
        "pop:8e8138:karim-haddad": "Karim Haddad",  # lives here
        "npc:mara": "Mara Venn",  # travels with the hero
    }
    fighting = {**simulation, "combat_state": {"active": True, "current_actor_id": "player", "participants": {
        "enemy:wolf:1": {"side": "enemy", "hp": 4, "name": "Echo Wolf"}}}}
    assert grid_turn_summary(fighting, "s1", "player:s1")["actor_names"]["pop:8e8138:karim-haddad"] == "Karim Haddad"


def test_tactical_routes_are_documented() -> None:
    app = FastAPI()
    include_router_registrar(app, register_rpg_tactical_spatial_routes)
    assert {"/api/rpg/map-instances/{map_instance_id}/tactical/move",
            "/api/rpg/map-instances/{map_instance_id}/tactical/attack"} <= app.openapi()["paths"].keys()


def test_observer_responses_name_the_campaign_revision_and_tactical_turn() -> None:
    from app.apps.rpg.world.map_observer_service import _campaign_turn

    class Rpg:
        def __init__(self, campaign):
            self.campaign = campaign

        def get_campaign(self, _context, campaign_id):
            return self.campaign if campaign_id == "s1" else None

    class Work:
        def __init__(self, campaign):
            self.rpg = Rpg(campaign)

    assert _campaign_turn(Work({"revision": 7, "state": {"runtime_state": {"dialogue_focus": {"target_id": "n"}}}}),
                          None, "s1", "player:s1") == ({
        "campaign_revision": 7, "tactical": {"combat_active": False, "actor_names": {}}},
        {"runtime_state": {"dialogue_focus": {"target_id": "n"}}})
    assert _campaign_turn(Work(None), None, "s1", "player:s1") == ({
        "campaign_revision": None, "tactical": {"combat_active": False}}, {})


def _fight(**wolf) -> dict:
    return {"active": True, "participants": {"player": {"side": "party", "hp": 10},
                                             "enemy:wolf:1": {"side": "enemy", "hp": 4, "name": "Echo Wolf", **wolf}}}


def test_the_fights_foes_stand_on_the_map_the_player_sees_and_not_on_the_maps_own() -> None:
    """RQ-7.7: the fight keeps where its foes stand (``test_fight_on_the_grid.py``); the map itself is unchanged."""
    definition = _definition()
    hero_only = create_map_instance_snapshot(
        map_instance_id="campaign:a:map:tactical", campaign_id="campaign:a", location_id="location:tactical",
        definition=definition, actors=(GridActorPlacement(actor_id="player:a", cell=(3, 2)),))
    seen = fighters_on_grid(hero_only, _fight(cell=[4, 3]))
    assert [actor.actor_id for actor in seen.actors] == ["player:a", "enemy:wolf:1"]
    assert [actor.actor_id for actor in hero_only.actors] == ["player:a"]
    assert fighters_on_grid(hero_only, _fight(cell=[4, 3], hp=0)).actors == hero_only.actors  # a fallen foe leaves the grid


def test_the_people_here_stand_on_the_map_where_they_keep_standing() -> None:
    """The people the routines put at a place stand on its map, off its edge and on open ground, each where the map
    and their id put them; who is here is the routines', so the map itself keeps only its own actors (combat.md)."""
    definition = _definition(low_cover=True)
    hero_only = create_map_instance_snapshot(
        map_instance_id="campaign:a:map:tactical", campaign_id="campaign:a", location_id="location:tactical",
        definition=definition, actors=(GridActorPlacement(actor_id="player:a", cell=(3, 2)),))
    here = {"present_npc_state": {"location_id": "location:tactical", "present_npc_ids": ["npc:static", "npc:oren"]}}
    seen = people_on_grid(definition, hero_only, here)
    people = {actor.actor_id: actor.cell for actor in seen.actors if actor.actor_id != "player:a"}
    assert sorted(people) == ["npc:oren", "npc:static"]
    for x, y in people.values():
        assert 0 < x < definition.width - 1 and 0 < y < definition.height - 1  # off the edge, where the ways out are
        assert (x, y) != (2, 2) and (x, y) != (3, 2)  # not on the cover, nor on the hero
    assert len(set(people.values())) == 2
    assert people_on_grid(definition, hero_only, here) == seen  # the same squares at every read
    assert [actor.actor_id for actor in hero_only.actors] == ["player:a"]  # the map itself is unchanged

    elsewhere = {"present_npc_state": {"location_id": "location:market", "present_npc_ids": ["npc:static"]}}
    assert people_on_grid(definition, hero_only, elsewhere) == hero_only  # another place's people are not here
    assert people_on_grid(definition, hero_only, {}) == hero_only
