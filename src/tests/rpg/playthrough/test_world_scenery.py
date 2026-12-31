"""A world's scenery over real rows (docs/rpg/design/opening-screen.md, 2.4): chosen once and off the request, shown
without a turn, kept while it is chosen again, and never asked for by looking at the game or playing it."""
from __future__ import annotations


import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, new_starter_game
from tests.rpg.playthrough.test_title_screen import _change, _rows, _screen, workspace  # noqa: F401  (a fixture)
from tests.support.waiting import wait_until

pytestmark = POSTGRES
GREEN = {"grounds": [{"ground": "street", "skyline": "peaks", "roofs": "thatch"},
                     {"ground": "road", "trees": "pine", "landmark": "a talking tower"}]}


@pytest.fixture
def world(workspace) -> tuple[str, str, str]:  # noqa: F811
    """A campaign standing in a town: its id, its world's and the town's."""
    from app.apps.rpg.session.service import load_session, save_session

    campaign_id = new_starter_game()
    session = load_session(campaign_id)
    town = next(place for place, row in sorted(session["simulation_state"]["world_model"]["locations"].items())
                if (row.get("land") or {}).get("kind") == "town")
    session["simulation_state"]["player_state"]["location_id"] = town
    save_session(session, compact=False)
    [[world_id]] = _rows("SELECT summary_jsonb #>> '{manifest,world_id}' FROM omnix_rpg_campaigns WHERE id = %s", campaign_id)
    return campaign_id, world_id, town


def _state(world_id: str) -> dict:
    from app.apps.rpg.genesis.worlds.scenery_authoring import world_scenery_state

    return wait_until(lambda: world_scenery_state(world_id), lambda state: state["state"] != "choosing",
                      timeout=20, interval=0.05)


def _pieces() -> dict:
    return _screen()["cards"][0]["scenery"]


def test_a_choice_is_made_once_and_shows_without_a_turn(world) -> None:
    from app.apps.rpg.genesis.worlds.scenery_authoring import request_world_scenery
    from app.apps.rpg.session.title.service import campaign_card

    campaign_id, world_id, town = world
    asked: list[dict] = []
    assert _state(world_id)["state"] == "none" and _pieces() == {}
    revision = _rows("SELECT revision, state_jsonb::text FROM omnix_rpg_campaigns WHERE id = %s", campaign_id)

    assert request_world_scenery(world_id, chooser=lambda digest: asked.append(dict(digest)) or GREEN)
    state = _state(world_id)
    assert state["state"] == "ready" and not state["failed"]
    assert state["grounds"]["road"] == {"trees": "pine"}, "a word the list doesn't have is dropped alone"
    assert _pieces() == campaign_card(campaign_id)["scenery"] == {"skyline": "peaks", "roofs": "thatch"}
    assert _rows("SELECT revision, state_jsonb::text FROM omnix_rpg_campaigns WHERE id = %s", campaign_id) == revision

    assert not request_world_scenery(world_id, chooser=lambda digest: asked.append(dict(digest)) or {})
    assert len(asked) == 1 and town in {place["id"] for place in asked[0]["places"]}
    assert set(asked[0]) == {"world", "regions", "places", "grounds", "allowed", "most_special_places"}
    assert {key for place in asked[0]["places"] for key in place} == {"id", "name", "region_id", "description"}


def test_choosing_again_keeps_the_choice_until_the_next_one_is_there(world) -> None:
    from app.apps.rpg.genesis.worlds import scenery_authoring as authoring

    _, world_id, town = world
    authoring.request_world_scenery(world_id, chooser=lambda digest: GREEN)
    _state(world_id)
    seen = {}

    def broken(digest):
        seen["meanwhile"] = _pieces(), authoring.world_scenery_state(world_id)["state"]
        with pytest.raises(authoring.SceneryRefused, match="being_chosen"):
            authoring.choose_world_scenery_again(world_id, chooser=lambda digest: {})
        raise RuntimeError("the model said nothing useful")

    authoring.choose_world_scenery_again(world_id, chooser=broken)
    state = _state(world_id)
    assert seen["meanwhile"] == ({"skyline": "peaks", "roofs": "thatch"}, "choosing")
    assert (state["state"], state["failed"]) == ("ready", True) and _pieces() == {"skyline": "peaks", "roofs": "thatch"}

    authoring.choose_world_scenery_again(world_id, chooser=lambda digest: {
        **GREEN, "places": [{"place_id": town, "skyline": "spires"}, {"place_id": "nowhere", "skyline": "keep"}]})
    state = _state(world_id)
    assert (state["state"], state["failed"], list(state["places"])) == ("ready", False, [town])
    assert _pieces() == {"skyline": "spires"}, "a special place has its own"


def test_a_bundles_scenery_stands_until_an_author_chooses_again(world) -> None:
    from app.apps.rpg.genesis.worlds.scenery_authoring import choose_world_scenery_again, request_world_scenery

    _, world_id, _ = world
    _change("UPDATE omnix_rpg_worlds SET metadata_jsonb = metadata_jsonb || "
            "'{\"scenery\": {\"version\": 1, \"grounds\": {\"street\": {\"roofs\": \"copper\"}}}}'::jsonb WHERE id = %s "
            "AND workspace_id = (SELECT workspace_id FROM omnix_rpg_campaigns WHERE id = %s)", world_id, world[0])
    assert _pieces() == {"roofs": "copper"} and _state(world_id)["state"] == "ready"
    assert not request_world_scenery(world_id, chooser=lambda digest: GREEN)
    choose_world_scenery_again(world_id, chooser=lambda digest: GREEN)
    _state(world_id)
    assert _pieces()["roofs"] == "thatch"


def test_opening_the_game_and_playing_it_never_ask_for_scenery(launch, monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_title_routes import register_rpg_title_routes
    from app.apps.rpg.genesis.worlds import scenery_authoring
    from tests.support.routers import include_router_registrar

    asked: list[str] = []
    monkeypatch.setattr(scenery_authoring, "_start", lambda world_id, **_: asked.append(world_id) or False)
    monkeypatch.setattr(scenery_authoring, "model_chooser", lambda digest: asked.append("model") or {})
    play = launch("starter")
    app = FastAPI()
    include_router_registrar(app, register_rpg_title_routes)
    client = TestClient(app, base_url="http://127.0.0.1")
    play.turn("I look around the room.")
    assert client.get("/api/rpg/title", params={"campaign_id": play.session_id}).json()["remembered"]["scenery"] == {}
    route = f"/api/rpg/title/{play.session_id}/scenery"
    assert client.get(route, params={"ground": "street", "place_id": "x"}).json() == {"ok": True, "scenery": {}}
    [[world_id]] = _rows("SELECT summary_jsonb #>> '{manifest,world_id}' FROM omnix_rpg_campaigns WHERE id = %s", play.session_id)
    assert client.get(f"/api/rpg/worlds/{world_id}/scenery").json()["state"] in ("none", "ready")
    assert asked == []
    assert client.get("/api/rpg/worlds/world:nobody/scenery").status_code == 404
