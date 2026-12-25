"""New campaign (docs/rpg/design/opening-screen.md, 1.4): which world, where it begins, who the hero is. Looking installs
nothing, and a ready-made hero of any world is what the card showed."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest

from tests.rpg.playthrough.campaigns import AURELIA, POSTGRES, VESPER, _import_and_adopt, bundle_bytes
from tests.rpg.playthrough.test_quick_start import WREN, _campaigns, _document, _start
from tests.rpg.playthrough.test_title_screen import _change, _rows, _screen, workspace  # noqa: F401  (a fixture)

pytestmark = POSTGRES


def _worlds() -> dict[str, dict]:
    from app.apps.rpg.genesis.worlds.new_campaign_choices import world_choices

    return {row["id"]: row for row in world_choices()}


def _openings(world_id: str) -> list[dict]:
    from app.apps.rpg.genesis.worlds.new_campaign_choices import opening_choices

    return opening_choices(world_id)["openings"]


def _starter() -> str:
    from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, installed_world_id

    return installed_world_id(STARTER)


def _refused(reason: str, hero: str = WREN, **choices) -> None:
    from app.apps.rpg.session.title.quick_start import QuickStartRefused

    with pytest.raises(QuickStartRefused, match=reason):
        _start(hero, **choices)


def test_looking_at_the_starter_world_installs_nothing_and_an_older_one_isnt_shown(workspace) -> None:  # noqa: F811
    starter = _starter()
    assert next(iter(_worlds())) == starter and _worlds()[starter]["state"] == "ready"
    openings = _openings(starter)
    assert openings[0]["recommended"] and len(openings[0]["heroes"]) == 3
    assert openings[-1]["under_way"] and openings[-1]["level"] == 14
    assert not any(row["recommended"] or row["under_way"] for row in openings[1:-1])
    assert _rows("SELECT id FROM omnix_rpg_worlds WHERE workspace_id = %s", workspace) == []

    _start()
    assert list(_worlds()) == [starter]
    assert _openings(starter) == openings
    _change("INSERT INTO omnix_rpg_worlds (workspace_id, id, title, genre, description, metadata_jsonb) SELECT "
            "workspace_id, %s, title, genre, description, metadata_jsonb FROM omnix_rpg_worlds WHERE workspace_id = %s",
            starter[:-12] + "0" * 12, workspace)
    assert list(_worlds()) == [starter]


def test_the_story_already_under_way_can_be_begun(workspace) -> None:  # noqa: F811
    last = _openings(_starter())[-1]
    [hero] = last["heroes"]
    campaign_id = _start(hero["id"], world_id=_starter(), scenario_id=last["id"])
    [card] = _screen()["cards"]
    assert card["id"] == campaign_id and card["hero"]["name"] == hero["name"] and card["level"] == 14
    assert len(card["companions"]) == 3


@pytest.mark.parametrize("source", [AURELIA, VESPER], ids=["aurelia", "vesper"])
def test_the_heroes_of_other_worlds_are_what_their_cards_show(workspace, tmp_path, monkeypatch, source) -> None:  # noqa: F811
    from app.apps.rpg.genesis.worlds.launch_repair_service import prepare_opening_scenarios_for_launch
    from app.apps.rpg.genesis.worlds.ready_heroes import hero_option
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    world_id = _import_and_adopt(source, tmp_path, monkeypatch, name="new-campaign")
    if source == VESPER:
        assert _worlds()[world_id]["state"] == "prepare" and _openings(world_id) == []
        _refused("unknown_opening", world_id=world_id, scenario_id="scenario:none")
        prepare_opening_scenarios_for_launch(world_id)
    world, opening = _worlds()[world_id], _openings(world_id)[0]
    assert world["state"] == "ready" and world["line"] and world["scene"]["ground"] in ("forest", "street")
    assert opening["recommended"] and opening["place"] and len(opening["heroes"]) == 3
    assert all(len(row["heroes"]) in (0, 3) for row in _openings(world_id))
    with unit_of_work() as work:
        document = work.world_library.list_scenario_revisions(current_tenant(), opening["id"])[0]["document"]
        work.rollback()
    for shown in opening["heroes"]:
        campaign_id = _start(shown["id"], world_id=world_id, scenario_id=opening["id"])
        card = _screen(campaign_id)["remembered"]
        assert card["hero"]["name"] == shown["name"]
        assert set(card["hero"]["look"].items()) ^ set(shown["look"].items()) == set(), shown["name"]
        state = _document(campaign_id)["state"]
        option = hero_option(document["protagonist_options"], shown["id"])
        assert state["ability_state"]["unlocked"], shown["name"]
        owned = str(state["player"]["inventory"]) + str(state["player"]["equipment"])
        missing = [item for item in option["starting_items"] if item not in owned]
        assert not missing, (shown["name"], missing, owned[:3000])


def test_a_world_from_another_omnix_is_looked_through_before_it_is_played(workspace, tmp_path, monkeypatch) -> None:  # noqa: F811
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle
    from app.persistence.repository_registry import register_feature_repositories

    register_feature_repositories("rpg")
    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    world_id = f"world:shared-{uuid4().hex[:10]}"
    import_world_bundle(bundle_bytes(AURELIA), target_world_id=world_id)
    assert _worlds()[world_id]["state"] == "adopt"
    opening = _openings(world_id)[0]
    _refused("not_adopted", opening["heroes"][0]["id"], world_id=world_id, scenario_id=opening["id"])
    _change("UPDATE omnix_rpg_worlds SET status = 'archived' WHERE id = %s", world_id)
    assert world_id not in _worlds()
    _refused("unknown_opening", opening["heroes"][0]["id"], world_id=world_id, scenario_id=opening["id"])


def test_the_routes_and_a_request_that_is_sent_twice(workspace) -> None:  # noqa: F811
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_title_routes import register_rpg_title_routes
    from tests.support.routers import include_router_registrar

    app = FastAPI()
    include_router_registrar(app, register_rpg_title_routes)
    client = TestClient(app, base_url="http://127.0.0.1")
    [world] = client.get("/api/rpg/title/worlds").json()["worlds"]
    openings = client.get(f"/api/rpg/title/worlds/{world['id']}/openings").json()["openings"]
    assert client.get("/api/rpg/title/worlds/world:nowhere/openings").status_code == 404
    assert client.post("/api/rpg/title/worlds/world:nowhere/ready", json={"scenario_id": "a"}).status_code == 404
    body = {"hero_id": WREN, "request_id": "request-new-campaign", "world_id": world["id"], "scenario_id": openings[0]["id"],
            "seed": 77, "main_story_premise": "  Who rings the drowned bell? "}
    first, again = (client.post("/api/rpg/quick-start", json=body).json() for _ in range(2))
    assert first["card"]["id"] == again["card"]["id"] and len(_campaigns(workspace)) == 1
    # What stood under "More choices" is the campaign's own: its story and its seed.
    document = _document(first["card"]["id"])
    assert "Who rings the drowned bell?" in json.dumps(document["simulation_state"])
    assert '"seed": 77' in json.dumps(document)
    nowhere = client.post("/api/rpg/quick-start", json={**body, "request_id": "request-two", "scenario_id": "scenario:none"})
    assert nowhere.status_code == 404 and nowhere.json()["detail"]["code"] == "quick_start_unknown_opening"
    ready = client.post(f"/api/rpg/title/worlds/{world['id']}/ready", json={"scenario_id": openings[1]["id"]}).json()
    assert _rows("SELECT title FROM omnix_rpg_scenarios WHERE workspace_id = %s AND id = %s",
                 workspace, ready["scenario_id"]) == [(openings[1]["title"],)]
