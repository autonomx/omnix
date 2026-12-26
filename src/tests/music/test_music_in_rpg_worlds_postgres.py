"""An RPG world's music over real rows (docs/rpg/design/music.md, 3): chosen or made by its author, copied with the
world, heard by its campaigns, and never a turn of theirs."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.platform.music import contracts as studio_contract

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
SONG = {"title": "Market Day", "style": "lute and drum", "instrumental": True, "length_seconds": 40}


@pytest.fixture
def world(studio: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """The starter world, installed in the studio's workspace."""
    from app.platform.music import offers
    from tests.rpg.playthrough import campaigns

    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    studio.keeps_workspace = True  # a world's revisions can't be deleted
    starter = campaigns.BUNDLES / "the-market-road"
    return campaigns._import_and_adopt(starter, tmp_path / "resources", monkeypatch, name="music")


@pytest.fixture
def client() -> TestClient:
    from app.apps.rpg.edge.api.feature_routes.rpg_music_routes import (
        register_rpg_music_routes,
    )
    from tests.support.routers import include_router_registrar

    app = FastAPI()
    include_router_registrar(app, register_rpg_music_routes)
    return TestClient(app, base_url="http://127.0.0.1")


def _cue(body: dict[str, Any], cue: str) -> dict[str, Any]:
    return next(row for row in body["cues"] if row["cue"] == cue)


def _song(studio: Any, key: str, **changes: Any) -> str:
    asked = studio_contract.ask_for_song({**SONG, "form_key": key, **changes}, count=1)
    studio.work_all()
    return studio_contract.keep_take(asked.id, 1)


def _metadata(world_id: str) -> dict[str, Any]:
    from app.apps.rpg.genesis.worlds.world_music import _world

    return dict(_world(world_id, None).get("metadata") or {})


def _sound(asset_id: str) -> Any:
    from app.assets import default_asset_store

    return default_asset_store().get_asset(asset_id)


def test_a_song_from_the_library_becomes_a_piece_and_leaves_with_its_last_use(studio: Any, world: str, client: TestClient) -> None:
    version = _song(studio, "rpg-music-0001")
    listed = client.get("/api/rpg/music/library", params={"search": "market"}).json()["songs"]
    assert [(song["version_id"], song["too_long"]) for song in listed] == [(version, False)]

    path = f"/api/rpg/worlds/{world}/music"
    body = client.post(f"{path}/pieces", json={"cue": "town", "version_id": version}).json()
    [piece] = _cue(body, "town")["pieces"]
    assert (piece["title"], piece["seconds"], piece["cue"]) == ("Market Day", 40.0, "town")
    assert body["bytes"] > 0 and body["can_choose"] is True
    [stored] = _metadata(world)["music"]["pieces"]
    assert _sound(stored["asset_id"]).mime_type == "audio/mpeg"

    again = client.post(f"{path}/pieces", json={"cue": "town", "version_id": version}).json()
    assert _cue(again, "town")["pieces"] == [piece], "the same one again changes nothing"
    body = client.post(f"{path}/pieces", json={"cue": "inn", "version_id": version}).json()
    [other] = _cue(body, "inn")["pieces"]
    client.delete(f"{path}/pieces/{piece['id']}")
    assert _sound(stored["asset_id"]) is not None, "the inn still plays it"
    body = client.delete(f"{path}/pieces/{other['id']}").json()
    assert not _cue(body, "inn")["pieces"] and "music" not in _metadata(world)
    assert _sound(stored["asset_id"]) is None


def test_refusals_are_said_in_words(studio: Any, world: str, client: TestClient) -> None:
    path = f"/api/rpg/worlds/{world}/music"
    versions = [_song(studio, f"rpg-music-1{number:03d}") for number in range(4)]
    for version in versions[:3]:
        assert client.post(f"{path}/pieces", json={"cue": "town", "version_id": version}).status_code == 200
    full = client.post(f"{path}/pieces", json={"cue": "town", "version_id": versions[3]})
    assert full.status_code == 409 and full.json()["detail"]["code"] == "cue_full"
    long = _song(studio, "rpg-music-1100", length_seconds=300)
    refused = client.post(f"{path}/pieces", json={"cue": "inn", "version_id": long})
    assert refused.status_code == 409 and refused.json()["detail"]["message"]
    assert client.post(f"{path}/pieces", json={"cue": "inn", "version_id": "music:version:gone"}).status_code == 404
    assert client.post(f"{path}/pieces", json={"cue": "inn", "take": 1}).json()["detail"]["code"] == "nothing_made"
    assert client.post(f"{path}/pieces", json={"cue": "inn"}).status_code == 422
    assert client.post(f"{path}/pieces", json={"cue": "victory", "version_id": long}).status_code == 422
    assert client.get("/api/rpg/worlds/world:none/music").status_code == 404
    assert client.get("/api/rpg/title/campaign:none/music").status_code == 404


def test_a_piece_is_made_for_a_moment_and_its_other_takes_are_put_away(studio: Any, world: str, client: TestClient) -> None:
    path = f"/api/rpg/worlds/{world}/music"
    order = {"cue": "wilds", "words": "wide, quiet road music", "form_key": "rpg-make-0001"}
    body = client.post(f"{path}/make", json=order).json()
    assert [take["state"] for take in _cue(body, "wilds")["making"]] == ["waiting", "waiting"]
    studio.work_all()
    ready = _cue(client.get(path).json(), "wilds")
    assert [take["state"] for take in ready["making"]] == ["ready", "ready"] and ready["making"][0]["url"]
    body = client.post(f"{path}/pieces", json={"cue": "wilds", "take": 2}).json()
    assert len(_cue(body, "wilds")["pieces"]) == 1

    first = _metadata(world)["music"]["asked"]["wilds"]
    client.post(f"{path}/make", json={**order, "form_key": "rpg-make-0002"})
    assert _metadata(world)["music"]["asked"]["wilds"] != first
    assert [take.audio_url is None for take in studio_contract.read_request(first).takes] == [True, False], "one was used"
    assert client.post(f"{path}/make/wilds/now").status_code == 200
    body = client.delete(f"{path}/make/wilds").json()
    assert _cue(body, "wilds")["making"] == [] and "asked" not in _metadata(world)["music"]
    [song] = studio_contract.library_songs("")
    assert song.project_id, "a kept take stays in the library, in the world's own project"


def test_a_shared_world_carries_its_music_and_not_what_is_being_made(studio: Any, world: str, client: TestClient) -> None:
    from app.apps.rpg.genesis.worlds.world_bundle import parse_world_bundle_archive
    from app.apps.rpg.genesis.worlds.world_bundle_export import export_world_bundle
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    assert parse_world_bundle_archive(export_world_bundle(world).content).manifest.version < 9
    path = f"/api/rpg/worlds/{world}/music"
    client.post(f"{path}/pieces", json={"cue": "title", "version_id": _song(studio, "rpg-music-2001")})
    client.post(f"{path}/make", json={"cue": "deep", "words": "low drones", "form_key": "rpg-make-2001"})

    bundle = export_world_bundle(world).content
    parsed = parse_world_bundle_archive(bundle)
    assert parsed.manifest.version == 9 and set(parsed.payload.world["metadata"]["music"]) == {"pieces"}
    copy = f"{world}-copy"
    import_world_bundle(bundle, target_world_id=copy)
    [here], [there] = _metadata(world)["music"]["pieces"], _metadata(copy)["music"]["pieces"]
    assert {**there, "asset_id": ""} == {**here, "asset_id": ""} and there["asset_id"] != here["asset_id"]
    sound = _sound(there["asset_id"])
    assert (sound.type.value, sound.mime_type) == ("music", "audio/mpeg")
    client.delete(f"{path}/pieces/{here['id']}")
    assert _sound(there["asset_id"]) is not None, "a copy keeps its own"


def test_a_campaign_plays_its_worlds_music_and_no_turn_is_played(
        studio: Any, world: str, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.session.service import load_session
    from app.platform.music import engines
    from tests.rpg.playthrough import campaigns

    campaign = campaigns._launch_scenario(world, "", {"name": "Wren", "pronouns": "they/them"})
    before = load_session(campaign)
    assert client.get(f"/api/rpg/title/{campaign}/music").json() == {"ok": True, "pieces": [], "credits": []}
    plain, maker = engines.ENGINES["fake"], {"text": "Makers", "url": "https://makers.example"}
    monkeypatch.setitem(engines.ENGINES, "fake", plain.model_copy(update={"credit": maker["text"], "credit_url": maker["url"]}))
    client.post(f"/api/rpg/worlds/{world}/music/pieces", json={"cue": "town", "version_id": _song(studio, "rpg-music-3001")})
    heard = client.get(f"/api/rpg/title/{campaign}/music").json()
    [piece] = heard["pieces"]
    assert heard["credits"] == client.get(f"/api/rpg/worlds/{world}/music").json()["credits"] == [maker]
    assert client.get(f"/api/rpg/sessions/{campaign}/songs").json()["credits"] == [maker], "songs are made there"
    assert piece["cue"] == "town" and piece["url"].startswith("/api/assets/")
    assert load_session(campaign) == before
