"""A ballad of a hero's deed over real rows (docs/rpg/design/music.md, 5): asked for by the player, made in steps, and
sung on a later evening; never a turn, and nothing the campaign's state knows of."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.apps.rpg.foundation.state import access
from app.apps.rpg.session import campaign_songs
from app.persistence.unit_of_work import unit_of_work
from app.platform.music import contracts

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
WORDS = {"title": "Bram at the Ford", "style": "tavern ballad, lute", "lyrics": "[Verse]\nThe water ran high\n[Chorus]\nOh, Wren"}
DEED = {"day": 1, "kind": "word", "act": "saved", "weight": 5, "witnessed": True, "settlement": "",
        "text": "The hero pulled Bram out of the river.", "cause": "The ford was in flood."}


class Writer:
    def __init__(self) -> None:
        self.answer, self.asked = json.dumps(WORDS), []

    def __call__(self, messages: Any) -> str:
        self.asked.append(json.dumps(messages))
        return self.answer


@pytest.fixture
def writer(monkeypatch: pytest.MonkeyPatch) -> Writer:
    from app.platform.music import draft

    fake = Writer()
    monkeypatch.setattr(draft, "ask_the_writer", fake)
    return fake


@pytest.fixture
def campaign(studio: Any, writer: Writer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    from app.platform.music import offers
    from tests.rpg.playthrough import campaigns

    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    studio.keeps_workspace = True  # a world's revisions can't be deleted
    world = campaigns._import_and_adopt(campaigns.BUNDLES / "the-market-road", tmp_path / "resources", monkeypatch, name="songs")
    return campaigns._launch_scenario(world, "", {"name": "Wren", "pronouns": "they/them"})


@pytest.fixture
def client() -> TestClient:
    from app.apps.rpg.edge.api.feature_routes.rpg_music_routes import (
        register_rpg_music_routes,
    )
    from tests.support.routers import include_router_registrar

    app = FastAPI()
    include_router_registrar(app, register_rpg_music_routes)
    return TestClient(app, base_url="http://127.0.0.1")


def _turn(context: Any, campaign_id: str, *rows: dict[str, Any], days: int = 0, back_to: int = -1) -> int:
    """Commit a turn that writes ``rows``, ``days`` later than the one before, or a rewind. Its revision."""
    with unit_of_work() as work:
        held = work.rpg.get_campaign(context, campaign_id, read_only=True)
        state, revision = copy.deepcopy(dict(held["state"])), int(held["revision"]) + 1
        around = access.simulation_state_of(state).setdefault("environment", {})
        around["absolute_minutes"] = int(around.get("absolute_minutes") or 0) + days * 1440
        state["runtime_state"]["state_revision"] = revision
        work.rpg.commit_turn(
            context, campaign_id=campaign_id, turn_id=f"turn:{campaign_id}:{revision}", submission_id=f"submit:{revision}",
            interaction_id=f"interaction:{campaign_id}:{revision}", expected_revision=revision - 1,
            command={"turn_kind": "rewind", "restored_revision": back_to} if back_to >= 0 else {"text": "on"}, next_state=state, canonical_effects={}, interaction_event={"sequence": revision},
            compact_response={"ok": True}, engine_version="test", schema_version="test", chronicle_rows=list(rows))
        work.commit()
    return revision


def _rows(campaign_id: str) -> list[dict[str, Any]]:
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        return list(work.rpg_campaign_songs.all(current_tenant(), campaign_id))


def _asset(asset_id: str) -> Any:
    from app.assets import default_asset_store

    return default_asset_store().get_asset(asset_id)


def _finish(studio: Any, client: TestClient, path: str) -> dict[str, Any]:
    """Look at the page and run what it asked for until its newest song is made or has failed."""
    for _ in range(6):
        body = client.get(path).json()
        if body["songs"][0]["state"] in ("ready", "failed"):
            return dict(body["songs"][0])
        studio.work_all()
    raise AssertionError(f"not made: {body}")


def test_a_known_deed_becomes_a_song_and_an_inn_sings_it_on_a_later_day(
        studio: Any, campaign: str, writer: Writer, client: TestClient) -> None:
    from app.apps.rpg.session.service import load_session

    path, music = f"/api/rpg/sessions/{campaign}/songs", f"/api/rpg/title/{campaign}/music"
    revision = _turn(studio.context, campaign, DEED, {**DEED, "text": "The miller sold her mill."},
                     {**DEED, "text": "The hero freed a prisoner unseen.", "witnessed": False},
                     {**DEED, "act": "robbed", "text": "The hero robbed the miller.", "word_id": "crime:none"})
    before = load_session(campaign)
    assert client.get(path).json()["can_make"] is True
    for refused in (f"{revision}:1", f"{revision}:2", f"{revision}:3", f"{revision}:9"):
        answer = client.post(path, json={"deed": refused, "form_key": "ballad-page-0"})
        assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "no_such_deed"), refused

    order = {"deed": f"{revision}:0", "form_key": "ballad-page-1"}
    [song] = client.post(path, json=order).json()["songs"]
    assert (song["state"], song["line"]) == ("writing", DEED["text"])
    assert len(client.post(path, json=order).json()["songs"]) == 1, "pressed twice"
    assert len(client.post(path, json={**order, "form_key": "ballad-page-2"}).json()["songs"]) == 1, "two tabs"
    song = _finish(studio, client, path)
    assert (song["state"], song["title"], song["words"]) == ("ready", WORDS["title"], WORDS["lyrics"]), song
    assert song["url"].startswith("/api/assets/") and song["seconds"] == 120.0
    [asked] = writer.asked
    assert "pulled Bram out of the river" in asked and "The ford was in flood" in asked and "Wren" in asked

    assert client.get(music).json()["pieces"] == [], "it was only asked for today"
    assert load_session(campaign) == before
    _turn(studio.context, campaign, days=1)
    [piece] = client.get(music).json()["pieces"]
    assert (piece["cue"], piece["title"], piece["url"]) == ("song", WORDS["title"], song["url"])


def test_a_song_of_a_deed_that_was_rewound_is_kept_and_not_sung(studio: Any, campaign: str, client: TestClient) -> None:
    path, music = f"/api/rpg/sessions/{campaign}/songs", f"/api/rpg/title/{campaign}/music"
    revision = _turn(studio.context, campaign, DEED)
    client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-1"})
    song = _finish(studio, client, path)
    _turn(studio.context, campaign, days=2)
    assert len(client.get(music).json()["pieces"]) == 1
    _turn(studio.context, campaign, back_to=revision - 1)
    assert client.get(music).json()["pieces"] == []
    assert [row["id"] for row in client.get(path).json()["songs"]] == [song["id"]]

    asset = next(iter(_rows(campaign)))["asset_id"]
    assert _asset(asset) is not None
    assert client.delete(f"{path}/{song['id']}").json()["songs"] == []
    assert _asset(asset) is None
    assert client.delete(f"{path}/{song['id']}").json()["detail"]["code"] == "song_gone"


def test_each_failure_is_told_and_try_again_keeps_the_words(
        studio: Any, campaign: str, writer: Writer, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    path = f"/api/rpg/sessions/{campaign}/songs"
    revision = _turn(studio.context, campaign, DEED, {**DEED, "text": "The hero mended the bridge."})
    writer.answer = "no words today"
    client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-1"})
    song = _finish(studio, client, path)
    assert song["state"] == "failed" and song["message"] and not song["words"]
    writer.answer = json.dumps(WORDS)
    assert client.post(f"{path}/{song['id']}/again").json()["songs"][0]["state"] == "writing"
    busy = client.post(path, json={"deed": f"{revision}:1", "form_key": "ballad-page-2"})
    assert busy.json()["detail"]["code"] == "one_at_a_time"

    client.get(path)
    studio.work()  # the words
    client.get(path)
    [making] = _rows(campaign)
    assert making["state"] == "making"
    contracts.put_request_away(making["request_id"])  # removed in the Music Studio
    song = _finish(studio, client, path)
    assert song["state"] == "failed" and song["words"] == WORDS["lyrics"]
    asked = len(writer.asked)
    client.post(f"{path}/{song['id']}/again")
    assert _finish(studio, client, path)["state"] == "ready"
    assert len(writer.asked) == asked, "only the sound was made again"


def test_a_song_is_the_ones_who_asked_whoever_looks_at_the_page(
        studio: Any, campaign: str, client: TestClient) -> None:
    from dataclasses import replace

    from app.runtime.tenant_context import pop_tenant, push_tenant

    def as_guest(act: Any) -> Any:
        token = push_tenant(replace(studio.context, user_id="user:guest"))
        try:
            return act()
        finally:
            pop_tenant(token)

    def asked_by() -> str:
        [row] = _rows(campaign)
        with studio.database.transaction() as connection:
            [found] = connection.execute("SELECT asked_by FROM omnix_music_requests WHERE id = %s", (row["request_id"],)).fetchone()
        assert row["asked_by"] == found
        return str(found)

    path = f"/api/rpg/sessions/{campaign}/songs"
    revision = _turn(studio.context, campaign, DEED)
    client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-1"})
    client.get(path)
    studio.work()  # the words
    as_guest(lambda: campaign_songs.songs_shown(campaign))
    assert asked_by() == studio.context.user_id
    contracts.put_request_away(_rows(campaign)[0]["request_id"])
    assert client.get(path).json()["songs"][0]["state"] == "failed"
    as_guest(lambda: campaign_songs.try_again(campaign, _rows(campaign)[0]["id"]))
    client.get(path)
    assert asked_by() == "user:guest"


def test_a_campaign_holds_ten_songs_and_takes_them_with_it(studio: Any, campaign: str, client: TestClient) -> None:
    path = f"/api/rpg/sessions/{campaign}/songs"
    revision = _turn(studio.context, campaign, *({**DEED, "text": f"The hero felled wolf {n}."} for n in range(11)))
    with unit_of_work() as work:
        for number in range(10):
            row = {"id": f"song:{number}", "deed": f"{revision}:{number}", "revision": revision, "line": "A wolf",
                   "asked_day": 0, "asked_text": "x", "asked_by": "user:local"}
            assert work.rpg_campaign_songs.add(studio.context, campaign, row)
            assert work.rpg_campaign_songs.move(studio.context, campaign, {**row, "state": "writing", "attempt": 1}, state="failed")
        work.commit()
    full = client.post(path, json={"deed": f"{revision}:10", "form_key": "ballad-page-1"})
    assert (full.status_code, full.json()["detail"]["code"]) == (409, "songs_full")
    with unit_of_work() as work:
        work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (campaign,))
        assert work.rpg_campaign_songs.all(studio.context, campaign) == []
        work.rollback()
    assert client.get("/api/rpg/sessions/campaign:none/songs").status_code == 404


def _ready_song(studio: Any, campaign: str, client: TestClient) -> str:
    path = f"/api/rpg/sessions/{campaign}/songs"
    revision = _turn(studio.context, campaign, DEED)
    client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-1"})
    assert _finish(studio, client, path)["state"] == "ready"
    with unit_of_work() as work:
        asset_id = work.rpg_campaign_songs.all(studio.context, campaign)[0]["asset_id"]
        work.rollback()
    return asset_id


def test_the_sweep_of_an_old_campaign_takes_its_songs_sounds(studio: Any, campaign: str, client: TestClient) -> None:
    from app.apps.rpg.declarations import _delete_archived_campaigns
    from app.persistence.tenant_scope import system_scope
    from app.runtime.tenant_context import pop_tenant, push_tenant, tenant_context

    asset_id = _ready_song(studio, campaign, client)
    assert _asset(asset_id) is not None
    with system_scope("operator.cli"), studio.database.transaction() as connection:
        _delete_archived_campaigns(connection, 30, 1_000)
        assert _asset(asset_id) is not None  # still played
        connection.execute("UPDATE omnix_rpg_campaigns SET status = 'archived', "
                           "updated_at = CURRENT_TIMESTAMP - INTERVAL '31 days' WHERE id = %s", (campaign,))
        elsewhere = push_tenant(tenant_context(user_id="system", workspace_id="another", membership_id="system", roles=("system",)))
        try:  # the sweep goes over every workspace and runs in none of them
            assert _delete_archived_campaigns(connection, 30, 1_000) >= 1
        finally:
            pop_tenant(elsewhere)
    assert _asset(asset_id) is None


def test_a_deleted_world_takes_its_music_and_its_campaigns_songs(studio: Any, campaign: str, client: TestClient) -> None:
    from app.apps.rpg.genesis.worlds import world_music
    from app.apps.rpg.genesis.worlds.lifecycle_service import delete_world_project
    from app.platform.music import contracts as music

    song = _ready_song(studio, campaign, client)
    with unit_of_work() as work:
        world_id, title = work.connection.execute(
            "SELECT world.id, world.title FROM omnix_rpg_worlds AS world JOIN omnix_rpg_campaign_world_bindings AS bound "
            "ON bound.world_id = world.id AND bound.workspace_id = world.workspace_id WHERE bound.campaign_id = %s",
            (campaign,)).fetchone()
        work.rollback()
    world_music.add_piece(world_id, "town", music.library_songs("")[0].current_version_id)
    [piece] = [row for row in world_music.campaign_music(campaign) if row["cue"] == "town"]
    sound = piece["url"].split("/")[3].replace("%3A", ":")
    assert _asset(sound) is not None and _asset(song) is not None
    delete_world_project(world_id, confirmation_title=title, acknowledge_permanent=True)
    assert _asset(sound) is None and _asset(song) is None


def test_a_song_that_cant_be_read_or_finished_is_said_and_the_worlds_music_stays(
        studio: Any, campaign: str, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    path = f"/api/rpg/sessions/{campaign}/songs"
    revision = _turn(studio.context, campaign, DEED)
    client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-1"})

    def broken(*_: Any, **__: Any) -> None:
        raise PermissionError("the disk is full")

    with monkeypatch.context() as patch:
        patch.setattr(campaign_songs, "_write", broken)
        [song] = client.get(path).json()["songs"]
    assert (song["state"], song["message"]) == ("failed", "The song couldn't be finished.")
    monkeypatch.setattr(campaign_songs, "sung", broken)
    assert client.get(f"/api/rpg/title/{campaign}/music").json() == {"ok": True, "pieces": [], "credits": []}


def test_without_the_music_studio_songs_are_heard_and_none_is_made(
        studio: Any, campaign: str, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import offers

    path = f"/api/rpg/sessions/{campaign}/songs"
    revision = _turn(studio.context, campaign, DEED)
    client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-1"})
    assert _finish(studio, client, path)["state"] == "ready"
    monkeypatch.setattr(offers, "is_enabled", lambda: False)
    body = client.get(path).json()
    assert body["can_make"] is False and body["reason"] and body["songs"][0]["url"]
    refused = client.post(path, json={"deed": f"{revision}:0", "form_key": "ballad-page-2"})
    assert refused.status_code == 409
