"""A place its author hid (docs/rpg/design/finds-and-old-stories.md, 4.4): what a campaign keeps of it, who may name it,
and what the find makes of it."""
from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.genesis.worlds.beginning import ground_places
from app.apps.rpg.genesis.worlds.generation_spatial_reachability import spatial_reachability_issues
from app.apps.rpg.genesis.worlds.map_atlas_source import atlas_inputs_from_revision
from app.apps.rpg.genesis.worlds.place_connections import completed_connections
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.rules import exploration
from app.apps.rpg.rules.quest import spots
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.rules.unfound import hidden_places, is_hidden, open_places, unfound, with_unfound
from app.apps.rpg.world.map_world_integration import world_graph_source
from tests.unit.rpg.deep_quest_world import HERE
from tests.unit.rpg.finds_world import finds_world
from tests.unit.rpg.test_finds_authoring import MILL, YARD, _revision

CRYPT, NICHE = "place:crypt", "place:niche"
CRYPT_ROW: dict[str, Any] = {
    "kind": "location", "name": "The Sorel Crypt", "region_id": "region:town", "hidden": True, "difficulty": 15,
    "description": "A low vault under the yard, dry and swept.", "roads": [{"to": YARD, "travel_time": "4 minutes"}],
    "spots": [{"id": "spot:shelf", "name": "a stone shelf", "check_difficulty": 10}]}
NICHE_ROW: dict[str, Any] = {
    "kind": "location", "name": "The Walled Niche", "region_id": "region:town", "hidden": True,
    "description": "Room for one person, standing.", "roads": [{"to": CRYPT}]}


def _model(**entities: Any) -> dict[str, Any]:
    revision = _revision(**{CRYPT: CRYPT_ROW, **entities})
    model = session_world_model(revision, SimpleNamespace(starting_location_id=YARD))
    ground_places(model, revision, {})
    return model


def test_a_hidden_place_waits_apart_from_the_worlds_places_with_its_own_marks() -> None:
    model = _model()
    assert set(model["locations"]) == {YARD, MILL} and list(unfound(model)) == [CRYPT]
    row = model["unfound"][CRYPT]
    assert (row["hidden"], row["difficulty"], row["roads"]) == (True, 15, [{"to": YARD, "travel_time": "4 minutes"}])
    assert (row["exits"], row["present_npcs"], row["services"]) == ({}, [], [])
    assert [spot["id"] for spot in row["spots"]] == ["spot:shelf"]
    assert CRYPT not in json.dumps({key: value for key, value in model.items() if key != "unfound"})
    assert is_hidden(model, CRYPT) and not is_hidden(model, YARD)
    assert list(open_places(model)) == list(model["locations"]) and set(with_unfound(model)["locations"]) == {YARD, MILL, CRYPT}


def test_a_world_that_hides_nothing_is_as_it_was() -> None:
    model = session_world_model(_revision(), SimpleNamespace(starting_location_id=YARD))
    assert "unfound" not in model and hidden_places(model) == {}


def test_no_one_lives_there_and_the_worlds_other_roads_are_as_without_it() -> None:
    lodger = {"kind": "npc", "name": "Ada", "role": "Keeper of the Sorel Crypt", "short_summary": "She keeps the crypt."}
    with_it, without = _model(**{"npc:ada": lodger}), session_world_model(
        _revision(**{"npc:ada": lodger}), SimpleNamespace(starting_location_id=YARD))
    assert with_it["npcs"]["npc:ada"]["location_id"] == without["npcs"]["npc:ada"]["location_id"] != CRYPT
    assert with_it["routes"] == without["routes"]


def test_a_secret_is_out_of_what_the_place_says_of_itself_for_good() -> None:
    told = {**CRYPT_ROW, "description": "A low vault. Marta lies here, not in the river."}
    keeper = {"kind": "npc", "name": "Pavel", "location_id": YARD, "hidden_truth": "Marta lies here, not in the river."}
    row = _model(**{CRYPT: told, "npc:pavel": keeper})["unfound"][CRYPT]
    assert "Marta" not in row["description"] and "vault" in row["description"]


def test_the_worlds_atlas_never_hears_of_it() -> None:
    revision = _revision(**{CRYPT: CRYPT_ROW})
    _, lore = atlas_inputs_from_revision({"canon": dict(revision.canon), "topology": {"locations": [YARD, MILL, CRYPT]},
                                          "blueprint_requirements": [{"location_id": CRYPT, "level": "site"}]})
    assert "Crypt" not in repr(lore) and CRYPT not in repr(lore)


def test_the_find_moves_it_among_the_places_and_joins_its_roads() -> None:
    document = finds_world()
    model = document["simulation_state"]["world_model"]
    model["unfound"] = {CRYPT: {"name": "The Sorel Crypt", "hidden": True, "difficulty": 15, "exits": {},
                                "roads": [{"to": HERE, "travel_time": "4 minutes"}]},
                        NICHE: {"name": "The Walled Niche", "hidden": True, "exits": {}, "roads": [{"to": CRYPT}]}}
    simulation = document["simulation_state"]
    assert [row["id"] for row in exploration.hidden_here(simulation)] == [CRYPT]
    after = reduce(document, [exploration.site_found(simulation, CRYPT)])[0]
    found = after["simulation_state"]["world_model"]
    assert list(found["unfound"]) == [NICHE] and found["locations"][CRYPT]["hidden"] is False
    assert found["locations"][HERE]["exits"]["the sorel crypt"] == CRYPT
    assert found["locations"][CRYPT]["exits"] and any(route.get("to") == HERE and route.get("from") == CRYPT
                                                      and route["travel_time"] == "4 minutes" for route in found["routes"])
    assert A.exploration_of(after["simulation_state"])["found"] == [CRYPT]
    with pytest.raises(ChangeRejected):
        reduce(after, [c.SiteFound(location_id=CRYPT)])


def test_nothing_of_it_nor_of_what_lies_in_it_reaches_the_player() -> None:
    document = finds_world()
    simulation = document["simulation_state"]
    simulation["world_model"]["unfound"] = {CRYPT: {
        "name": "The Sorel Crypt", "hidden": True, "exits": {}, "roads": [{"to": HERE}],
        "spots": [{"id": "spot:shelf", "name": "a stone shelf"}]}}
    simulation["world_items"]["by_location"][CRYPT] = [
        {"item_id": "item:ring", "name": "a drowned ring", "spot": "spot:shelf", "clue": "thing:ring"}]
    assert CRYPT not in spots.shown_ground(simulation) and spots.in_the_open(simulation, CRYPT) == []
    sent = json.dumps(player_session_view(document), default=str).casefold()
    assert not [word for word in (CRYPT, "sorel crypt", "stone shelf", "drowned ring") if word in sent]


def test_the_forge_joins_no_road_to_it_and_the_reach_check_counts_only_its_own_first() -> None:
    def place(place_id: str, *to: str, **more: Any) -> dict[str, Any]:
        return {"id": place_id, "kind": "location", "region_id": "region:town", "connected_place_ids": list(to), **more}

    rows = [place("a", "b", "h"), place("b", "a"), place("h", hidden=True, roads=[{"to": "a"}, {"to": "b"}])]
    completed, added = completed_connections(rows, 1)
    assert completed[0]["connected_place_ids"] == ["b"] and not any("h" in pair for pair in added)
    # what a hidden place joins is not joined: the world falls apart without it
    apart = [place("a", "h"), place("b", "h"), place("h", hidden=True, roads=[{"to": "a"}, {"to": "b"}])]
    issues = _issues(apart)
    assert "spatial_graph_disconnected" in issues
    whole = [place("a", "b"), place("b", "a"), place("h", hidden=True, roads=[{"to": "a"}])]
    assert "spatial_graph_disconnected" not in _issues(whole)


def _issues(rows: list[dict[str, Any]]) -> set[str]:
    graph = {"depth": "standard", "nodes": [], "metadata": {"spatial_route_contract": {
        "domain_ids": ["places"], "minimum_route_count": 1, "depth": "standard"}}}
    return {issue.code for issue in spatial_reachability_issues([{"topic_id": "places", "entities": rows}], graph)}


SITE = "gm:c:hollow"


def test_the_rooms_of_an_invented_site_are_as_hidden_as_the_site_and_no_report_names_it() -> None:
    places = {"place:yard": {"name": "The Yard"}, SITE: {"name": "Rootfall Hollow", "site_id": SITE, "hidden": True},
              f"{SITE}:room-1": {"name": "Bone Pit", "site_id": SITE}}
    document = {"simulation_state": {"player_state": {"location_id": "place:yard"}, "world_model": {
        "locations": places, "routes": [{"id": "route:in", "from": SITE, "to": f"{SITE}:room-1"}, {"id": "route:out", "from": "place:yard", "to": "far"}]}}}
    model = document["simulation_state"]["world_model"]
    added = [c.InventionAdded(entry_id=SITE, family="place", name="Rootfall Hollow", row={"name": "Rootfall Hollow"}),
             c.AreaDetailed(area_id="region:town", entry_id=SITE, kind="site")]
    assert list(open_places(model)) == ["place:yard"] and is_hidden(model, f"{SITE}:room-1")
    assert list(hidden_places(model)) == [SITE]  # what a search can find: its rooms come with it
    graph = world_graph_source(document)
    assert list(graph["locations"]) == ["place:yard"] and [row["id"] for row in graph["routes"]] == ["route:out"]
    assert reported(added, before=document, after=document) == []
    places[SITE]["hidden"] = False
    assert set(open_places(model)) == set(places) == set(world_graph_source(document)["locations"])
    assert reported(added, before=document, after=document) == added
