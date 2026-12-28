"""Music's HTTP API on PostgreSQL, with the fake engine."""
from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.platform.music import audio, covers, files
from app.platform.music import routes as music_routes
from app.platform.music.contracts import SAMPLE_RATE, EngineStanding, samples
from app.platform.music.engine_client import MusicServiceEngine
from app.platform.music.engines import FLASH_ENGINE
from app.platform.music.fake_engine import tones
from app.runtime.ffmpeg import ffmpeg_binary

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]
CREATE = {"operation": "create", "form_key": "form-0001", "style": "folk", "lyrics": "A line\nAnother",
          "length_seconds": 30}


@pytest.fixture
def client(studio: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(music_routes, "current_tenant", lambda: studio.context)
    application = FastAPI()

    @application.middleware("http")
    async def as_the_tenant(request: Any, call_next: Any) -> Any:
        from app.runtime.tenant_context import pop_tenant, push_tenant

        token = push_tenant(studio.context)
        try:
            return await call_next(request)
        finally:
            pop_tenant(token)

    application.include_router(music_routes.router)
    with TestClient(application) as made:
        yield made


def _kept(client: TestClient, studio: Any, key: str = "form-0001") -> dict[str, Any]:
    request = client.post("/api/music/requests", json={**CREATE, "form_key": key}).json()
    studio.work_all()
    answer = client.post(f"/api/music/requests/{request['id']}/takes/1/keep")
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_a_song_from_the_form_to_the_library(client: TestClient, studio: Any) -> None:
    asked = client.post("/api/music/requests", json=CREATE)
    assert asked.status_code == 202 and len(asked.json()["takes"]) == 2
    studio.work_all()
    listed = client.get("/api/music/requests").json()["requests"]
    assert [take["state"] for take in listed[0]["takes"]] == ["ready", "ready"]
    waveform = client.get(f"/api/music/requests/{asked.json()['id']}/takes/1/waveform")
    assert waveform.status_code == 200
    kept = client.post(f"/api/music/requests/{asked.json()['id']}/takes/1/keep").json()
    song = client.get(f"/api/music/songs/{kept['detail']['song']['id']}").json()
    assert song["versions"][0]["kind"] == "create" and song["versions"][0]["audio_url"]
    assert client.get("/api/music/storage").json()["versions"] > 0


def test_the_library_counts_its_shelves(client: TestClient, studio: Any) -> None:
    songs = [_kept(client, studio, f"form-000{number}")["detail"]["song"]["id"] for number in range(3)]
    client.patch(f"/api/music/songs/{songs[0]}", json={"favourite": True})
    client.patch(f"/api/music/songs/{songs[1]}", json={"favourite": True, "binned": True})
    with studio.database.transaction() as connection:
        connection.execute("UPDATE omnix_music_songs SET updated_at = now() - interval '15 days' WHERE id = %s", (songs[2],))
    assert client.get("/api/music/storage").json()["shelves"] == {"all": 2, "favourites": 1, "recent": 1, "binned": 1}
    recent = client.get("/api/music/songs", params={"recent": True}).json()["items"]
    assert [song["id"] for song in recent] == [songs[0]]


def test_takes_and_covers_by_the_form(client: TestClient, studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    three = client.post("/api/music/requests", params={"count": 3}, json={**CREATE, "form_key": "form-three"}).json()
    assert len(three["takes"]) == 3
    assert len(client.post(f"/api/music/requests/{three['id']}/takes", json={"shown": 3, "count": 1}).json()["takes"]) == 4
    assert client.post("/api/music/requests", params={"count": 9}, json=CREATE).status_code == 422
    client.delete(f"/api/music/requests/{three['id']}")
    monkeypatch.setattr(covers, "is_cloud_profile", lambda: False)
    monkeypatch.setattr(covers, "get_image_service_status", lambda _provider: {"loaded": True})
    song = _kept(client, studio)["detail"]["song"]["id"]
    asked = client.post(f"/api/music/songs/{song}/cover", json={"idea": "a ship"})
    assert asked.status_code == 202 and asked.json()["song"]["cover_state"] == "making"
    gone = client.delete(f"/api/music/songs/{song}/cover", params={"waiting_only": True})
    assert gone.json()["song"]["cover_state"] == "" and client.delete("/api/music/songs/none/cover").status_code == 404


def test_songs_come_in_pages(client: TestClient, studio: Any) -> None:
    for number in range(3):
        _kept(client, studio, f"form-000{number}")
    first = client.get("/api/music/songs", params={"limit": 2}).json()
    second = client.get("/api/music/songs", params={"limit": 2, "cursor": first["next_cursor"]}).json()
    assert (len(first["items"]), first["has_more"], len(second["items"]), second["has_more"]) == (2, True, 1, False)
    assert len({song["id"] for song in first["items"] + second["items"]}) == 3
    assert client.get("/api/music/songs", params={"cursor": "nonsense"}).status_code == 422


def test_projects_hold_songs_and_let_them_go(client: TestClient, studio: Any) -> None:
    song = _kept(client, studio)["detail"]["song"]["id"]
    project = client.post("/api/music/projects", json={"name": "Album"}).json()["id"]
    moved = client.patch(f"/api/music/songs/{song}", json={"project_id": project, "favourite": True, "title": "New"})
    assert moved.json()["song"]["project_id"] == project and moved.json()["song"]["title"] == "New"
    assert len(client.get("/api/music/songs", params={"project_id": project, "favourites": True}).json()["items"]) == 1
    assert client.delete(f"/api/music/projects/{project}").status_code == 204
    assert client.get(f"/api/music/songs/{song}").json()["song"]["project_id"] is None


def test_a_name_of_only_spaces_is_no_name(client: TestClient, studio: Any) -> None:
    song = _kept(client, studio)["detail"]["song"]["id"]
    assert client.post("/api/music/projects", json={"name": "   "}).status_code == 422
    assert client.patch(f"/api/music/songs/{song}", json={"title": "  "}).status_code == 422
    assert client.post("/api/music/projects", json={"name": " Album "}).json()["name"] == "Album"


def test_refusals_say_what_is_wrong(client: TestClient, studio: Any) -> None:
    assert client.get("/api/music/songs/none").status_code == 404
    version = _kept(client, studio)["version_id"]
    short = client.post("/api/music/requests", json={
        "operation": "redo", "form_key": "form-short", "source_version_id": version, "start": 0, "end": samples(500)})
    assert short.status_code == 422 and short.json()["detail"]["message"]
    client.post("/api/music/requests", json={**CREATE, "form_key": "form-late"})
    late = client.get("/api/music/requests").json()["requests"][0]["id"]
    refused = client.post(f"/api/music/requests/{late}/takes/1/keep")
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "music_take_not_ready"


def test_an_upload_needs_the_confirmation_and_a_known_kind(client: TestClient, tmp_path: Path) -> None:
    query = {"form_key": "form-upload", "file_name": "mine.flac"}
    assert client.post("/api/music/uploads", params=query, content=b"x").json()["detail"]["code"] == "music_rights_needed"
    wrong = client.post("/api/music/uploads", params={**query, "file_name": "a.m3u8", "rights_confirmed": True},
                        content=b"x")
    assert wrong.status_code == 422
    empty = client.post("/api/music/uploads", params={**query, "rights_confirmed": True}, content=b"")
    assert empty.status_code == 422
    folder = files.music_folder("uploads")
    assert not folder.exists() or not list(folder.iterdir())


def test_an_upload_over_the_limit_is_not_kept(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(music_routes, "MOST_UPLOAD_BYTES", 10)
    query = {"form_key": "form-upload", "file_name": "mine.flac", "rights_confirmed": True}
    assert client.post("/api/music/uploads", params=query, content=b"x" * 11).status_code == 413
    chunked = client.post("/api/music/uploads", params=query, content=(b"x" * 6 for _ in range(3)))
    assert chunked.status_code == 413
    assert not list(files.music_folder("uploads").iterdir())


def test_an_upload_becomes_a_song(client: TestClient, studio: Any, tmp_path: Path) -> None:
    try:
        ffmpeg_binary()
    except RuntimeError as exc:
        pytest.skip(str(exc))
    audio.write(tmp_path / "mine.flac", tones(SAMPLE_RATE * 12, 3))
    query = {"form_key": "form-upload", "file_name": "mine.flac", "rights_confirmed": True}
    sent = client.post("/api/music/uploads", params=query, content=(tmp_path / "mine.flac").read_bytes())
    assert sent.status_code == 202, sent.text
    assert "spool" not in sent.json()["inputs"]
    studio.work_all()
    songs = client.get("/api/music/songs").json()["items"]
    assert [song["title"] for song in songs] == ["mine"]
    version = f"/api/music/versions/{songs[0]['current_version_id']}"
    client.patch(version, json={"language": "en", "tempo": 90, "musical_key": "C major"})
    emptied = client.patch(version, json={"language": None, "tempo": None, "musical_key": None, "time_signature": None})
    assert emptied.status_code == 200, emptied.text
    assert [emptied.json()[name] for name in ("language", "tempo", "musical_key", "time_signature")] == ["", None, "", ""]


def test_the_engine_view_says_when_the_service_is_off(client: TestClient, studio: Any,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import engine_client

    view = client.get("/api/music/engine").json()
    assert view["info"]["id"] == "fake" and view["health"]["state"] == "ready"
    monkeypatch.setattr(engine_client, "engine_factory", lambda: MusicServiceEngine(""))
    off = client.get("/api/music/engine").json()["health"]
    assert off["state"] == "off" and "isn't set up" in off["message"]


def test_the_owner_chooses_the_engine_of_this_computer(client: TestClient, studio: Any,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    from app.persistence.tts_music_turns import choose_music_engine, chosen_music_engine
    from app.platform.music.engines import selected_engine

    small, large = "ace-step-1.5-turbo", "ace-step-1.5-xl-turbo"
    monkeypatch.setenv("OMNIX_MUSIC_ENGINE", small)
    studio.engine.known = [EngineStanding(id=small, needs_gpu_gb=14.7, gpu_total_gb=24, gpu_free_gb=17),
                           EngineStanding(id=large, missing="Get it.")]
    try:
        found = client.get("/api/music/engines").json()
        assert found["may_choose"] and found["answered"]
        assert {one["info"]["id"]: one["selected"] for one in found["choices"]} == {
            small: True, large: False}
        assert client.put("/api/music/engine", json={"engine": "nothing"}).status_code == 404
        missing = client.put("/api/music/engine", json={"engine": large})
        assert missing.status_code == 409 and missing.json()["detail"]["message"] == "Get it."
        studio.engine.known[1] = EngineStanding(id=large, needs_gpu_gb=17.3)
        chosen = client.put("/api/music/engine", json={"engine": large}).json()
        assert [one["info"]["id"] for one in chosen["choices"] if one["selected"]] == [large]
        assert selected_engine().id == large, "the choice counts before the setting of the computer"
        assert client.get("/api/music/engine").json()["info"]["id"] == large
        monkeypatch.setattr(music_routes, "LOCAL_USER_ID", "somebody:else")
        assert not client.get("/api/music/engines").json()["may_choose"]
        assert client.put("/api/music/engine", json={"engine": small}).status_code == 403
        assert chosen_music_engine() == large
        choose_music_engine("one-omnix-no-longer-knows")
        assert selected_engine().id == small
    finally:
        choose_music_engine("")


def test_flash_is_offered_only_where_it_is_installed(client: TestClient, studio: Any,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import engine_client

    small = "ace-step-1.5-turbo"

    def offered() -> list[str]:
        return [one["info"]["id"] for one in client.get("/api/music/engines").json()["choices"]]

    monkeypatch.setenv("OMNIX_MUSIC_ENGINE", small)
    studio.engine.known = [EngineStanding(id=small), EngineStanding(id=FLASH_ENGINE, missing="Get it.")]
    assert offered() == [small]
    assert client.put("/api/music/engine", json={"engine": FLASH_ENGINE}).status_code == 404
    studio.engine.known[1] = EngineStanding(id=FLASH_ENGINE)
    assert offered() == [small, FLASH_ENGINE]
    monkeypatch.setattr(engine_client, "engine_factory", lambda: MusicServiceEngine(""))
    assert FLASH_ENGINE not in offered() and small in offered(), "nor while the service is off"
    monkeypatch.setenv("OMNIX_MUSIC_ENGINE", FLASH_ENGINE)
    assert FLASH_ENGINE in offered(), "the one in use is always named"


def test_only_the_owner_loads_and_unloads_the_model(client: TestClient, studio: Any,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import engine_client

    studio.engine.wanted = studio.engine.ready = False
    loaded = client.post("/api/music/model/load").json()
    assert (loaded["wanted"], loaded["state"]) == (True, "ready")
    assert client.get("/api/music/engine").json()["health"]["wanted"]
    assert not client.post("/api/music/model/unload").json()["wanted"]
    studio.engine.refuses = "It isn't installed."
    refused = client.post("/api/music/model/load")
    assert (refused.status_code, refused.json()["detail"]["message"]) == (409, "It isn't installed.")
    with monkeypatch.context() as other:
        other.setattr(music_routes, "LOCAL_USER_ID", "somebody:else")
        assert client.post("/api/music/model/load").status_code == 403
        assert client.post("/api/music/model/unload").status_code == 403
    monkeypatch.setattr(engine_client, "engine_factory", lambda: MusicServiceEngine(""))
    assert client.post("/api/music/model/load").json()["detail"]["code"] == "music_service_off"


def test_only_the_owner_loads_and_unloads_the_singer(client: TestClient, studio: Any,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import engine_client

    loaded = client.post("/api/music/singer/load").json()
    assert (loaded["singer"]["wanted"], loaded["singer"]["loaded"]) == (True, True)
    assert client.get("/api/music/engine").json()["health"]["singer"]["wanted"]
    assert not client.post("/api/music/singer/unload").json()["singer"]["wanted"]
    studio.engine.no_singer = "Install it in Models."
    refused = client.post("/api/music/singer/load")
    assert (refused.status_code, refused.json()["detail"]["message"]) == (409, "Install it in Models.")
    with monkeypatch.context() as other:
        other.setattr(music_routes, "LOCAL_USER_ID", "somebody:else")
        assert client.post("/api/music/singer/load").status_code == 403
        assert client.post("/api/music/singer/unload").status_code == 403
    monkeypatch.setattr(engine_client, "engine_factory", lambda: MusicServiceEngine(""))
    assert client.post("/api/music/singer/load").json()["detail"]["code"] == "music_service_off"


def test_every_engine_is_named_while_the_service_is_off(client: TestClient, studio: Any,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import engine_client

    monkeypatch.setattr(engine_client, "engine_factory", lambda: MusicServiceEngine(""))
    found = client.get("/api/music/engines").json()
    assert not found["answered"] and "ace-step-1.5-xl-turbo" in [one["info"]["id"] for one in found["choices"]]


def test_stop_the_song_and_make_it_now(client: TestClient, studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.persistence import tts_music_turns

    told: list[tuple[str, str]] = []
    monkeypatch.setattr(music_routes, "ask_music_to_leave", lambda when, by: told.append((when, by)))
    assert client.post("/api/music/stop").json() == {"answered": False}, "there is no music service"
    monkeypatch.setattr(music_routes, "ask_music_to_leave", lambda when, by: told.append((when, by)) or {"ok": True})
    assert client.post("/api/music/stop").json() == {"answered": True}
    assert [when for when, _by in told] == ["now", "now"]

    studio.engine.ready = False
    request = client.post("/api/music/requests", json=CREATE).json()
    studio.work()
    tts_music_turns.say_music_waits("quiet", "Waits for quiet")
    waiting = client.get(f"/api/music/requests/{request['id']}").json()["takes"]
    assert waiting[0]["waits_for"] == "quiet"
    assert client.post(f"/api/music/requests/{request['id']}/now").status_code == 200
    assert client.post("/api/music/requests/nowhere/now").status_code == 404
    asked = tts_music_turns.music_requests([take["job_id"] for take in waiting])
    assert asked and all(row.make_now_seconds is not None for row in asked.values())


def test_a_draft_through_the_api(client: TestClient, studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import draft

    monkeypatch.setattr(draft, "ask_the_writer", lambda _messages: '{"title": "T", "style": "folk", "lyrics": "A line"}')
    asked = client.post("/api/music/lyrics", json={"form_key": "form-0001", "description": "a folk song"})
    assert asked.status_code == 202
    studio.work_all()
    done = client.get(f"/api/music/lyrics/{asked.json()['id']}").json()
    assert done["state"] == "ready" and done["draft"]["style"] == "folk"
    taken = client.post("/api/music/requests", json=CREATE).json()["takes"][0]["job_id"]
    assert client.get(f"/api/music/lyrics/{taken}").status_code == 404


def test_a_draft_suits_the_recording_that_leads(client: TestClient, studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import draft

    song = client.post("/api/music/requests?count=1", json=CREATE).json()
    studio.work_all()
    version = client.post(f"/api/music/requests/{song['id']}/takes/1/keep").json()["detail"]["versions"][0]["id"]
    known = client.get(f"/api/music/versions/{version}/heard").json()
    assert (known["style"], known["saved"], known["can_change_words"]) == ("folk", False, False)
    assert client.get("/api/music/versions/version:none/heard").status_code == 404
    seen: list[Any] = []
    monkeypatch.setattr(draft, "ask_the_writer", lambda messages: seen.append(messages) or '{"title": "T", "lyrics": "A line"}')
    asked = {"description": "a song", "sounds_like": version}
    started = client.post("/api/music/lyrics", json={"form_key": "form-0002", **asked})
    studio.work_all()
    assert client.get(f"/api/music/lyrics/{started.json()['id']}").json()["draft"]["style"] == "folk"
    assert "folk" in str(seen[0])
    told = client.put(f"/api/music/versions/{version}/heard", json={"style": "slow lute"}).json()
    assert (told["style"], told["edited"]) == ("slow lute", True)
    like = {"description": "a song", "words_like": version, "part": "lyrics"}
    started = client.post("/api/music/lyrics", json={"form_key": "form-0004", **like})
    studio.work_all()
    assert client.get(f"/api/music/lyrics/{started.json()['id']}").json()["state"] == "ready"
    assert known["words"] and json.loads(seen[-1][1]["content"])["reference"] == known["words"]
    gone = client.post("/api/music/lyrics", json={"form_key": "form-0003", **asked, "sounds_like": "version:none"})
    assert gone.status_code == 404


def test_a_wrong_request_is_told_about_its_own_operation(client: TestClient, studio: Any) -> None:
    answer = client.post("/api/music/requests", json={"operation": "redo", "form_key": "form-0001", "start": 0, "end": 5})
    assert answer.status_code == 422
    assert [each["loc"] for each in answer.json()["detail"]] == [["body", "redo", "source_version_id"]]
