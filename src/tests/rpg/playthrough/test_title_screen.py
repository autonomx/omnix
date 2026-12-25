"""The title screen over real campaigns (docs/rpg/design/opening-screen.md, 2.2): its three states, a card that is
current after a turn and an edit, one that is plain for a campaign that can't be read, and reads that change nothing."""
from __future__ import annotations

from uuid import uuid4

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, new_starter_game

pytestmark = POSTGRES


@pytest.fixture
def workspace(model):
    """A workspace of its own, so its campaigns are only this test's."""
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope
    from app.persistence.tenant import TenantContext
    from app.security.tenant_context import current_tenant, pop_tenant, push_tenant

    mine, name = current_tenant(), f"workspace:title-{uuid4().hex[:8]}"
    with system_scope("operator.cli"), default_database().transaction() as connection:
        connection.execute("INSERT INTO omnix_workspaces (id, name, created_by) VALUES (%s, 'title screen', %s)",
                           (name, mine.user_id))
    token = push_tenant(TenantContext(user_id=mine.user_id, workspace_id=name, membership_id="m", roles=frozenset({"owner"})))
    try:
        yield name
    finally:
        pop_tenant(token)


def _rows(sql: str, *values):
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope

    with system_scope("operator.cli"), default_database().transaction() as connection:
        return connection.execute(sql, values).fetchall()


def _change(sql: str, *values) -> None:
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope

    with system_scope("operator.cli"), default_database().transaction() as connection:
        connection.execute(sql, values)


def _screen(campaign_id: str = "") -> dict:
    from app.apps.rpg.session.title.service import title_screen

    return title_screen(campaign_id)


def test_a_new_player_a_returning_one_and_one_whose_campaigns_are_all_deleted(workspace) -> None:
    from app.apps.rpg.session.persistence.session_records import archive_session_in_postgres

    first = _screen()
    assert (first["state"], first["cards"], first["remembered"]) == ("first_visit", [], None)
    assert first["quick_start"]["world"] and len(first["quick_start"]["heroes"]) == 3
    session_id = new_starter_game()
    screen = _screen(session_id)
    assert screen["state"] == "returning" and [card["id"] for card in screen["cards"]] == [session_id]
    card = screen["cards"][0]
    assert screen["remembered"] == card
    assert card["readable"] and card["hero"]["name"] and card["hero"]["look"] and card["place"]
    assert card["day"] == 1 and card["part_of_day"] and card["days_left"] is None
    assert card["scene"]["ground"] == "room" and card["scene"]["light"] == "lamplight"
    archive_session_in_postgres(session_id)
    screen = _screen(session_id)
    assert screen["state"] == "only_deleted" and screen["remembered"] is None
    assert 29 <= screen["cards"][0]["days_left"] <= 30


def test_a_campaign_of_another_workspace_is_never_shown(workspace) -> None:
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope
    from app.apps.rpg.session.title.service import recap
    from app.persistence.tenant import TenantContext
    from app.security.tenant_context import current_tenant, pop_tenant, push_tenant

    theirs, other = new_starter_game(), f"workspace:title-{uuid4().hex[:8]}"
    user_id = current_tenant().user_id
    with system_scope("operator.cli"), default_database().transaction() as connection:
        connection.execute("INSERT INTO omnix_workspaces (id, name, created_by) VALUES (%s, 'another', %s)", (other, user_id))
    token = push_tenant(TenantContext(user_id=user_id, workspace_id=other, membership_id="m", roles=frozenset({"owner"})))
    try:
        assert _screen(theirs)["state"] == "first_visit"
        with pytest.raises(KeyError):
            recap(theirs)
        mine = new_starter_game()
        screen = _screen(theirs)
        assert [card["id"] for card in screen["cards"]] == [mine] and screen["remembered"] is None
    finally:
        pop_tenant(token)


def test_only_the_five_last_played_are_shown_and_a_remembered_one_beyond_them(workspace) -> None:
    ids = [new_starter_game(seed=seed) for seed in range(6)]
    for age, session_id in enumerate(ids):
        _change("UPDATE omnix_rpg_campaigns SET updated_at = CURRENT_TIMESTAMP - make_interval(hours => %s) WHERE id = %s",
                age, session_id)
    screen = _screen(ids[5])
    assert [card["id"] for card in screen["cards"]] == ids[:5]
    assert screen["remembered"]["id"] == ids[5]


def test_a_card_is_kept_and_worked_out_again_when_the_campaign_or_the_code_changed(workspace, monkeypatch) -> None:
    from app.apps.rpg.session.service import load_session, save_session
    from app.apps.rpg.session.title import service

    worked_out = []
    card_of = service.card_of
    monkeypatch.setattr(service, "card_of", lambda document: worked_out.append(1) or card_of(document))
    session_id = new_starter_game()
    first = _screen()["cards"][0]
    assert _screen()["cards"][0] == first and len(worked_out) == 1

    session = load_session(session_id)
    session["simulation_state"]["environment"]["absolute_minutes"] += 1440
    session["simulation_state"]["player_state"]["location_id"] = elsewhere = next(
        place for place, row in sorted(session["simulation_state"]["world_model"]["locations"].items())
        if (row.get("land") or {}).get("kind") == "town")
    save_session(session, compact=False)
    moved = _screen()["cards"][0]
    assert len(worked_out) == 2
    assert (moved["place_id"], moved["day"], moved["scene"]["ground"]) == (elsewhere, first["day"] + 1, "street")

    monkeypatch.setattr(service, "CARD_VERSION", service.CARD_VERSION + 1)
    _screen(), _screen()
    assert len(worked_out) == 3


def test_a_damaged_campaign_has_a_plain_card_and_hides_no_other(workspace) -> None:
    from app.apps.rpg.session.title.service import recap

    good, bad = new_starter_game(seed=1), new_starter_game(seed=2)
    _change("UPDATE omnix_rpg_campaigns SET state_jsonb = jsonb_set(state_jsonb, '{simulation_state}', '{}'), "
            "revision = revision + 1, title = 'Broken' WHERE id = %s", bad)
    for _ in range(2):  # worked out, then as it was kept
        cards = {card["id"]: card for card in _screen()["cards"]}
        assert cards[good]["readable"] and not cards[bad]["readable"]
        assert cards[bad]["title"] == "Broken" and cards[bad]["scene"]["ground"] in ("road", "street")
    assert isinstance(recap(bad), str)


def test_an_older_campaign_is_read_without_storing_its_upgrade(workspace) -> None:
    session_id = new_starter_game()
    stamp = _rows("SELECT state_jsonb -> 'manifest' FROM omnix_rpg_campaigns WHERE id = %s", session_id)[0][0]
    key = next(key for key in ("schema_version", "document_version") if key in stamp)
    _change("UPDATE omnix_rpg_campaigns SET state_jsonb = jsonb_set(state_jsonb, %s, '79') WHERE id = %s",
            ["manifest", key], session_id)
    before = _rows("SELECT state_jsonb::text, revision, updated_at FROM omnix_rpg_campaigns WHERE id = %s", session_id)
    assert _screen()["cards"][0]["readable"]
    from app.apps.rpg.session.title.service import recap
    recap(session_id)
    assert _rows("SELECT state_jsonb::text, revision, updated_at FROM omnix_rpg_campaigns WHERE id = %s", session_id) == before


def test_the_routes_answer_the_opening_and_then_the_last_turn(launch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_title_routes import register_rpg_title_routes
    from tests.support.routers import include_router_registrar

    play = launch("starter")
    app = FastAPI()
    include_router_registrar(app, register_rpg_title_routes)
    client = TestClient(app, base_url="http://127.0.0.1")
    said = client.get(f"/api/rpg/title/{play.session_id}/recap").json()["recap"]
    before = client.get("/api/rpg/title", params={"campaign_id": play.session_id}).json()["remembered"]
    assert said, "a campaign nobody has played yet opens with its first telling"
    play.turn("I look around the room.")
    after = client.get("/api/rpg/title", params={"campaign_id": play.session_id}).json()["remembered"]
    assert after["turns"] == before["turns"] + 1
    assert client.get(f"/api/rpg/title/{play.session_id}/recap").json()["recap"] not in ("", said)
    assert client.get("/api/rpg/title/campaign:nobody/recap").status_code == 404
