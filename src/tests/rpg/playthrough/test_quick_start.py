"""One click into a story (docs/rpg/design/opening-screen.md, 2.3): one request makes one campaign however often it is
sent, a launch that was cut off is seen by nobody, and each hero can do on their first day what their sentence says."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from uuid import uuid4

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.test_title_screen import _change, _rows, _screen, workspace  # noqa: F401  (a fixture)

pytestmark = POSTGRES

WREN, CORIN, ISOLDE = "protagonist:wren-ashby", "protagonist:corin-hale", "protagonist:isolde-marrow"


def _start(hero: str = WREN, request: str = "", **choices) -> str:
    from app.apps.rpg.session.title.quick_start import quick_start

    return quick_start(hero, request or uuid4().hex, **choices)


def _campaigns(workspace: str) -> list[tuple]:  # noqa: F811
    return _rows("SELECT id, status FROM omnix_rpg_campaigns WHERE workspace_id = %s ORDER BY created_at", workspace)


def _document(campaign_id: str) -> dict:
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

    return load_session_from_postgres(campaign_id)


def _cut_off(campaign_id: str) -> None:
    """As a launch leaves it that ended after the campaign was saved and before it was bound to its world."""
    _change("DELETE FROM omnix_rpg_campaign_world_bindings WHERE campaign_id = %s", campaign_id)


def _listed() -> list[str]:
    from app.apps.rpg.session.persistence.session_records import list_session_summaries_from_postgres

    return [row["manifest"]["session_id"] for row in list_session_summaries_from_postgres()]


def test_the_same_request_twice_makes_one_campaign_and_another_makes_another(workspace) -> None:  # noqa: F811
    first = _start(request="request-one", gameplay={"difficulty": "story", "permadeath": True})
    assert _start(request="request-one") == first and [row[0] for row in _campaigns(workspace)] == [first]
    assert _document(first)["setup_payload"]["difficulty"] == "story"
    assert _start(request="request-two") != first and len(_campaigns(workspace)) == 2


def test_the_same_request_twice_at_once_makes_one_campaign(workspace) -> None:  # noqa: F811
    with ThreadPoolExecutor(2) as pool:
        tries = [pool.submit(copy_context().run, _start, WREN, "request-both") for _ in range(2)]
        ids = {attempt.result(timeout=120) for attempt in tries}
    assert len(ids) == 1 and [tuple(row) for row in _campaigns(workspace)] == [(ids.pop(), "active")]


@pytest.mark.parametrize("hero", [WREN, CORIN, ISOLDE])
def test_the_hero_looks_as_they_were_shown_and_can_do_what_their_sentence_says(workspace, hero) -> None:  # noqa: F811
    shown = next(row for row in _screen()["quick_start"]["heroes"] if row["id"] == hero)
    campaign_id = _start(hero)
    [card] = _screen()["cards"]
    assert card["id"] == campaign_id and card["hero"] == {"name": shown["name"], "look": shown["look"]}
    state = _document(campaign_id)["state"]
    player, known = state["player"], set(state["ability_state"]["unlocked"])
    carried = {item["name"]: item["quantity"] for item in player["inventory"]}
    held = str(player["equipment"])
    assert player["currency"]["silver"] == 10
    if hero == WREN:
        assert "aimed_shot" in known and "Shortbow" in held and carried["Arrows"] == 20
    elif hero == CORIN:
        assert "power_strike" in known and "Hand Axe" in held and player["stats"]["strength"] == 16
    else:
        assert "arcane_dart" in known and any("Primer" in name for name in carried)


def test_a_launch_that_was_cut_off_is_seen_by_nobody_and_a_repeat_gives_a_whole_one(workspace) -> None:  # noqa: F811
    from app.apps.rpg.session.title.service import recap

    first = _start(request="request-cut")
    _cut_off(first)
    assert _screen(first)["state"] == "first_visit" and _screen(first)["remembered"] is None and _listed() == []
    with pytest.raises(KeyError):
        recap(first)
    second = _start(request="request-cut")
    assert second != first and [card["id"] for card in _screen()["cards"]] == [second] == _listed()
    assert dict(_campaigns(workspace)) == {first: "archived", second: "active"}
    assert _start(request="request-cut") == second


def test_a_failed_launch_says_so_and_after_three_nothing_is_launched(workspace, monkeypatch) -> None:  # noqa: F811
    from app.apps.rpg.foundation.persistence.rpg_world_scenario_repository import PostgresRpgWorldScenarioRepository
    from app.apps.rpg.session.title.quick_start import QuickStartRefused

    def closed(self, *values, **named):
        raise RuntimeError("no binding today")

    with monkeypatch.context() as broken:
        broken.setattr(PostgresRpgWorldScenarioRepository, "bind_campaign", closed)
        for _ in range(4):
            with pytest.raises(QuickStartRefused, match="failed"):
                _start(request="request-broken")
        with pytest.raises(QuickStartRefused, match="failed"):
            _start(request="request-lost")
    assert [row[1] for row in _campaigns(workspace)] == ["archived"] * 4  # three attempts, and one of the other's
    assert _screen()["state"] == "first_visit"
    assert _start(request="request-lost") == _screen()["cards"][0]["id"]  # its first answer was lost on the way
    with pytest.raises(QuickStartRefused, match="failed"):
        _start(request="request-broken")


def test_a_deleted_campaign_is_no_answer_and_nobody_unknown_is_launched(workspace) -> None:  # noqa: F811
    from app.apps.rpg.session.persistence.session_records import archive_session_in_postgres
    from app.apps.rpg.session.title.quick_start import QuickStartRefused

    archive_session_in_postgres(_start(request="request-gone"))
    with pytest.raises(QuickStartRefused, match="deleted"):
        _start(request="request-gone")
    with pytest.raises(QuickStartRefused, match="unknown_hero"):
        _start("protagonist:nobody")
    assert len(_campaigns(workspace)) == 1 and _screen()["state"] == "only_deleted"


def test_the_sweep_takes_what_was_never_opened_after_a_day_and_never_a_bound_one(workspace) -> None:  # noqa: F811
    from app.apps.rpg.declarations import _delete_archived_campaigns
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope

    bound, old, new = (_start(request=f"request-{name}") for name in ("bound", "old", "new"))
    for campaign_id in (old, new):
        _cut_off(campaign_id)
    for campaign_id in (bound, old):
        _change("UPDATE omnix_rpg_campaigns SET updated_at = CURRENT_TIMESTAMP - INTERVAL '26 hours' WHERE id = %s", campaign_id)
    with system_scope("operator.cli"), default_database().transaction() as connection:
        _delete_archived_campaigns(connection, 30, 1000)
    assert {row[0] for row in _campaigns(workspace)} == {bound, new}


def test_an_imported_one_is_bound_from_its_own_document_or_refused(workspace) -> None:  # noqa: F811
    from app.apps.rpg.foundation.persistence.package_builder import build_campaign_save_package
    from app.apps.rpg.session.persistence.campaign_transfer import CampaignTransferRefused, import_campaign

    campaign_id = _start()
    package = build_campaign_save_package(_document(campaign_id))
    assert not package.get("transfer")
    _change("DELETE FROM omnix_rpg_campaigns WHERE id = %s", campaign_id)
    import_campaign(package)
    assert [card["id"] for card in _screen()["cards"]] == [campaign_id]
    _change("DELETE FROM omnix_rpg_campaigns WHERE id = %s", campaign_id)
    document = package["campaign"]["document"]
    document["state"]["world_binding"] = {**document["state"]["world_binding"], "world_id": "world:elsewhere"}
    with pytest.raises(CampaignTransferRefused, match="rpg_campaign_world_not_installed:world:elsewhere"):
        import_campaign(package)
    document["state"].pop("world_binding")
    with pytest.raises(CampaignTransferRefused, match="rpg_campaign_world_not_installed"):
        import_campaign(package)
    assert _campaigns(workspace) == []


def test_the_route_answers_with_the_card_and_says_why_it_can_not(workspace) -> None:  # noqa: F811
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_title_routes import register_rpg_title_routes
    from tests.support.routers import include_router_registrar

    app = FastAPI()
    include_router_registrar(app, register_rpg_title_routes)
    client = TestClient(app, base_url="http://127.0.0.1")
    answer = client.post("/api/rpg/quick-start", json={"hero_id": CORIN, "request_id": "request-route"})
    assert answer.status_code == 200 and answer.json()["card"]["hero"]["name"] == "Corin Hale"
    assert client.get("/api/rpg/title").json()["cards"] == [answer.json()["card"]]
    assert client.post("/api/rpg/quick-start", json={"hero_id": "nobody", "request_id": "request-none"}).status_code == 404
    assert client.post("/api/rpg/quick-start", json={"hero_id": CORIN, "request_id": "short"}).status_code == 422
