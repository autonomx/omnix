"""Exports, backups and restores on PostgreSQL, with the fake engine."""
from __future__ import annotations

import io
import json
import os
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.platform.music import audio, exports, files
from app.platform.music.carried import carried, carry
from app.platform.music.contracts import SAMPLE_RATE
from app.platform.music.engines import DEFAULT_ENGINE, ENGINES, FLASH_ENGINE
from app.platform.music.fake_engine import tones
from app.runtime.ffmpeg import ffmpeg_binary

from .test_music_api_postgres import CREATE, _kept, client  # noqa: F401 - the fixture

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def _export(client: TestClient, studio: Any, version_id: str, key: str, **choices: Any) -> tuple[dict[str, Any], bytes]:  # noqa: F811
    asked = client.post("/api/music/exports", json={"form_key": key, "version_id": version_id, **choices})
    assert asked.status_code == 202, asked.text
    studio.work_all()
    done = client.get(f"/api/music/exports/{asked.json()['id']}").json()
    assert done["state"] == "ready", done
    answer = client.get(done["download_url"])
    assert "attachment" in answer.headers["content-disposition"]
    return done, answer.content


def test_a_version_goes_out_in_every_format(client: TestClient, studio: Any) -> None:  # noqa: F811
    kept = _kept(client, studio)
    client.patch(f"/api/music/songs/{kept['detail']['song']['id']}", json={"title": 'A/B: "Song"?'})
    original = audio.read(files.local_file(kept["detail"]["versions"][0]["audio_asset_id"]))
    for number, fmt in enumerate(("wav", "flac", "mp3")):
        done, content = _export(client, studio, kept["version_id"], f"export-00{number}", format=fmt)
        assert done["file_name"] == f"A B Song (version 1).{fmt}"
        with sf.SoundFile(io.BytesIO(content)) as sound:
            assert (sound.samplerate, sound.channels) == (48_000, 2)
            assert sound.comment.startswith("Made with AI")
            assert "omnix" not in sound.comment.lower() and "folk" not in sound.comment
            if fmt != "mp3":
                assert np.array_equal(sound.read(dtype="int32"), original), "no loudness chosen leaves the sound alone"
    storage = client.get("/api/music/storage").json()
    assert storage["exports"] > 0
    for each in client.get("/api/music/exports").json()["exports"]:
        assert client.delete(f"/api/music/exports/{each['id']}").status_code == 204
        assert client.get(f"/api/music/exports/{each['id']}/file").status_code == 404
    assert client.get("/api/music/storage").json()["exports"] == 0


def test_a_standard_loudness_changes_the_level(client: TestClient, studio: Any) -> None:  # noqa: F811
    version = _kept(client, studio)["version_id"]
    levels = []
    for number, loudness in enumerate(("streaming", "broadcast")):
        done, content = _export(client, studio, version, f"export-00{number}", format="wav", loudness=loudness)
        assert done["file_name"].endswith(f"(version 1, {loudness}).wav")
        with sf.SoundFile(io.BytesIO(content)) as sound:
            levels.append(float(np.sqrt(np.mean(np.square(sound.read())))))
    assert levels[0] > levels[1] * 1.5


def test_sending_the_form_twice_is_one_export(client: TestClient, studio: Any) -> None:  # noqa: F811
    version = _kept(client, studio)["version_id"]
    body = {"form_key": "export-001", "version_id": version, "format": "mp3"}
    first, second = (client.post("/api/music/exports", json=body).json() for _ in range(2))
    assert first["id"] == second["id"]
    assert studio.work_all() == 1
    assert client.post("/api/music/exports", json={**body, "form_key": "export-002", "version_id": "no"}).status_code == 404


def test_an_export_taken_away_before_it_is_made(client: TestClient, studio: Any) -> None:  # noqa: F811
    version = _kept(client, studio)["version_id"]
    asked = client.post("/api/music/exports", json={"form_key": "export-001", "version_id": version}).json()
    assert client.delete(f"/api/music/exports/{asked['id']}").status_code == 204
    studio.work_all()
    assert client.get("/api/music/exports").json()["exports"] == []


def test_a_missing_sound_file_is_said(client: TestClient, studio: Any) -> None:  # noqa: F811
    kept = _kept(client, studio)
    files.local_file(kept["detail"]["versions"][0]["audio_asset_id"]).unlink()
    asked = client.post("/api/music/exports", json={"form_key": "export-001", "version_id": kept["version_id"]}).json()
    studio.work_all()
    failed = client.get(f"/api/music/exports/{asked['id']}").json()
    assert (failed["state"], failed["download_url"]) == ("failed", None)
    assert "missing" in failed["message"]


def test_lyrics_as_text_and_with_times(client: TestClient, studio: Any) -> None:  # noqa: F811
    kept = _kept(client, studio)
    where = f"/api/music/versions/{kept['version_id']}"
    assert client.get(f"{where}/lyrics").text == "A line\nAnother\n"
    refused = client.get(f"{where}/lyrics", params={"timed": True})
    assert refused.status_code == 409 and "confirmed" in refused.json()["detail"]["message"]
    line = kept["detail"]["versions"][0]["lyrics"][0]
    marked = client.patch(where, json={"lines": [{**line, "start_sample": 48_000, "end_sample": 96_000}]})
    assert marked.status_code == 200, marked.text
    timed = client.get(f"{where}/lyrics", params={"timed": True})
    assert "[00:01.00]" in timed.text and "Another" not in timed.text
    assert ".lrc" in timed.headers["content-disposition"]


# -- backups --------------------------------------------------------------------------------------


def _need_ffmpeg() -> None:
    try:
        ffmpeg_binary()
    except RuntimeError as exc:
        pytest.skip(str(exc))


def _project(client: TestClient, studio: Any, folder: Path) -> str:  # noqa: F811
    """A project with a made song that has a redo, and an upload that was trimmed."""
    project = client.post("/api/music/projects", json={"name": "Demo"}).json()["id"]
    kept = _kept(client, studio)
    song = kept["detail"]["song"]["id"]
    client.patch(f"/api/music/versions/{kept['version_id']}", json={
        "label": "the first", "regions": [{"id": "p1", "label": "Verse", "start_sample": 0, "end_sample": 480_000}]})
    redo = client.post("/api/music/requests", json={
        "operation": "redo", "form_key": "form-redo", "source_version_id": kept["version_id"],
        "start": SAMPLE_RATE * 10, "end": SAMPLE_RATE * 16})
    assert redo.status_code == 202, redo.text
    studio.work_all()
    assert client.post(f"/api/music/requests/{redo.json()['id']}/takes/1/keep").status_code == 200
    client.patch(f"/api/music/songs/{song}", json={"project_id": project, "favourite": True})
    audio.write(folder / "mine.flac", tones(SAMPLE_RATE * 12, 3))
    client.post("/api/music/uploads", content=(folder / "mine.flac").read_bytes(), params={
        "form_key": "form-upload", "file_name": "mine.flac", "rights_confirmed": True, "project_id": project})
    studio.work_all()
    upload = next(each for each in client.get("/api/music/songs").json()["items"] if each["title"] == "mine")
    trim = client.post("/api/music/requests", json={
        "operation": "trim", "form_key": "form-trim", "source_version_id": upload["current_version_id"],
        "start": 0, "end": SAMPLE_RATE * 5})
    assert trim.status_code == 202, trim.text
    studio.work_all()
    # The upload itself goes; the trimmed version still points to it and to its rights record.
    assert client.delete(f"/api/music/versions/{upload['current_version_id']}").status_code == 200
    return project


def _backup(client: TestClient, studio: Any, project: str) -> bytes:  # noqa: F811
    asked = client.post("/api/music/backups", json={"form_key": "backup-001", "project_id": project})
    assert asked.status_code == 202, asked.text
    studio.work_all()
    done = client.get(f"/api/music/exports/{asked.json()['id']}").json()
    assert done["state"] == "ready", done
    assert done["file_name"].startswith("Demo - music backup ")
    return client.get(done["download_url"]).content


def _restore(client: TestClient, studio: Any, content: bytes, key: str = "restore-001") -> dict[str, Any]:  # noqa: F811
    asked = client.post("/api/music/backups/restore", content=content,
                        params={"form_key": key, "file_name": "backup.zip"})
    assert asked.status_code == 202, asked.text
    studio.work_all()
    assert not list(files.music_folder("uploads").iterdir()), "the received file is gone"
    return client.get(f"/api/music/exports/{asked.json()['id']}").json()


def _songs(client: TestClient, project: str) -> list[dict[str, Any]]:  # noqa: F811
    listed = client.get("/api/music/songs", params={"project_id": project}).json()["items"]
    return sorted((client.get(f"/api/music/songs/{song['id']}").json() for song in listed),
                  key=lambda each: each["song"]["title"])


def _told(detail: dict[str, Any]) -> Any:
    """A song without its ids and places."""
    numbers = {version["id"]: version["number"] for version in detail["versions"]}
    skipped = {"id", "song_id", "audio_asset_id", "audio_url", "audio_bytes", "parent_version_id", "rights"}
    return (detail["song"]["title"], detail["song"]["favourite"], numbers[detail["song"]["current_version_id"]], [
        ({key: value for key, value in version.items() if key not in skipped}, numbers.get(version["parent_version_id"]),
         {key: value for key, value in (version["rights"] or {}).items() if key != "id"})
        for version in detail["versions"]])


def _assets(studio: Any) -> int:
    with studio.database.transaction() as connection:
        return int(connection.execute("SELECT count(*) FROM omnix_assets WHERE workspace_id = %s "
                                      "AND lifecycle_status <> 'deleted'", (studio.context.workspace_id,)).fetchone()[0])


def test_a_project_comes_back_as_it_was(client: TestClient, studio: Any, tmp_path: Path) -> None:  # noqa: F811
    _need_ffmpeg()
    project = _project(client, studio, tmp_path)
    content = _backup(client, studio, project)
    done = _restore(client, studio, content)
    assert done["state"] == "ready", done
    assert client.get("/api/music/projects").json()["projects"][1]["name"] == "Demo (restored)"
    before, after = _songs(client, project), _songs(client, done["project_id"])
    assert len(before) == 2 and [_told(each) for each in after] == [_told(each) for each in before]
    assert any(version["deleted"] for each in after for version in each["versions"])
    ids = {version["id"] for each in before + after for version in each["versions"]}
    assert len(ids) == sum(len(each["versions"]) for each in before + after), "every id is new"
    for old, new in zip(before, after, strict=True):
        for one, other in zip(old["versions"], new["versions"], strict=True):
            if one["deleted"]:
                continue
            assert np.array_equal(audio.read(files.local_file(one["audio_asset_id"])),
                                  audio.read(files.local_file(other["audio_asset_id"])))
            assert client.get(f"/api/music/versions/{one['id']}/waveform").json() \
                == client.get(f"/api/music/versions/{other['id']}/waveform").json()
    again = client.post("/api/music/backups/restore", content=content,
                        params={"form_key": "restore-001", "file_name": "backup.zip"})
    assert again.json()["id"] == done["id"] and studio.work_all() == 0
    # Without the restored project the first one is still whole.
    song = after[0]["song"]["id"]
    client.patch(f"/api/music/songs/{song}", json={"binned": True})
    assert client.delete(f"/api/music/songs/{song}").json()["freed_bytes"] > 0
    assert len(_songs(client, project)) == 2


def _repacked(content: bytes, change: Any) -> bytes:
    """The backup with its list of songs or its files changed."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    change(entries)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, each in entries.items():
            archive.writestr(name, each)
    return out.getvalue()


def test_a_bad_backup_leaves_nothing_behind(client: TestClient, studio: Any, tmp_path: Path) -> None:  # noqa: F811
    _need_ffmpeg()
    content = _backup(client, studio, _project(client, studio, tmp_path))
    assets, songs = _assets(studio), len(client.get("/api/music/songs").json()["items"])

    def last_sound(entries: dict[str, bytes]) -> None:
        name = max(each for each in entries if each.startswith("audio/"))
        entries[name] = entries[name][:-4] + b"\1\2\3\4"

    def not_music(entries: dict[str, bytes]) -> None:
        import hashlib

        manifest = json.loads(entries["music-backup.json"])
        listed = manifest["files"][-1]
        fake = b"#EXTM3U\nfile:///etc/passwd\n"
        listed.update(byte_size=len(fake), sha256=hashlib.sha256(fake).hexdigest())
        entries[listed["path"]] = fake
        entries["music-backup.json"] = json.dumps(manifest).encode()

    def another_length(entries: dict[str, bytes]) -> None:
        manifest = json.loads(entries["music-backup.json"])
        manifest["songs"][-1]["versions"][-1]["length_samples"] += 1
        entries["music-backup.json"] = json.dumps(manifest).encode()

    def outside(entries: dict[str, bytes]) -> None:
        entries["../../evil.flac"] = b"x"

    for number, change in enumerate((last_sound, not_music, another_length, outside)):
        done = _restore(client, studio, _repacked(content, change), f"restore-00{number}")
        assert done["state"] == "failed" and done["message"], change.__name__
        assert len(client.get("/api/music/projects").json()["projects"]) == 1, change.__name__
        assert (_assets(studio), len(client.get("/api/music/songs").json()["items"])) == (assets, songs), change.__name__
    assert not list(files.music_folder("work").iterdir())


def test_a_crash_while_the_rows_are_written_leaves_nothing(  # noqa: F811
    client: TestClient, studio: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,  # noqa: F811
) -> None:
    _need_ffmpeg()
    content = _backup(client, studio, _project(client, studio, tmp_path))
    assets = _assets(studio)
    real, calls = exports.PostgresMusicRepository.replace_regions, []

    def breaks_once(self: Any, *args: Any) -> None:
        calls.append(args)
        if len(calls) == 2:
            raise RuntimeError("the database went away")
        real(self, *args)

    monkeypatch.setattr(exports.PostgresMusicRepository, "replace_regions", breaks_once)
    asked = client.post("/api/music/backups/restore", content=content,
                        params={"form_key": "restore-001", "file_name": "backup.zip"}).json()
    studio.work()
    assert len(client.get("/api/music/projects").json()["projects"]) == 1 and _assets(studio) == assets
    studio.work_all()
    assert client.get(f"/api/music/exports/{asked['id']}").json()["state"] == "ready", "the next attempt does it all"
    assert len(client.get("/api/music/projects").json()["projects"]) == 2


def test_no_room_and_nothing_to_pack(client: TestClient, studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    from collections import namedtuple

    project = client.post("/api/music/projects", json={"name": "Empty"}).json()["id"]
    empty = client.post("/api/music/backups", json={"form_key": "backup-001", "project_id": project})
    assert empty.status_code == 409 and "no songs" in empty.json()["detail"]["message"]
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr("app.platform.music.routes.shutil.disk_usage", lambda _path: usage(10, 9, 1_000_000_001))
    full = client.post("/api/music/backups/restore", content=b"12345", params={"form_key": "restore-001",
                                                                              "file_name": "b.zip"})
    assert full.status_code == 507
    assert not list(files.music_folder("uploads").iterdir())


def test_a_restored_song_can_still_be_changed_by_the_engine_that_made_it(  # noqa: F811
    client: TestClient, studio: Any, monkeypatch: pytest.MonkeyPatch,  # noqa: F811
) -> None:
    """Such an engine needs its notes, which travel in the sound file."""
    monkeypatch.setitem(ENGINES, "fake", ENGINES["fake"].model_copy(update={"edits_its_own": True}))
    start, came_with = studio.engine.start, []

    def noting(run: Any, source: Path | None, reference: Path | None = None, *, turn: int,
               engine: str = "") -> Any:
        if source is not None:
            came_with.append(carried(source))
        status = start(run, source, reference, turn=turn, engine=engine)
        carry(studio.engine._path(run.key), b"what it remembers")
        return status

    monkeypatch.setattr(studio.engine, "start", noting)
    project = client.post("/api/music/projects", json={"name": "Demo"}).json()["id"]
    kept = _kept(client, studio)
    client.patch(f"/api/music/songs/{kept['detail']['song']['id']}", json={"project_id": project})
    done = _restore(client, studio, _backup(client, studio, project))
    assert done["state"] == "ready", done
    (restored,) = _songs(client, done["project_id"])
    version = restored["versions"][0]
    assert carried(files.local_file(version["audio_asset_id"])) == b"what it remembers"
    redo = client.post("/api/music/requests", json={
        "operation": "redo", "form_key": "form-redo", "source_version_id": version["id"],
        "start": SAMPLE_RATE * 10, "end": SAMPLE_RATE * 16})
    assert redo.status_code == 202, redo.text
    studio.work_all()
    assert client.get(f"/api/music/requests/{redo.json()['id']}").json()["takes"][0]["state"] == "ready"
    assert came_with == [b"what it remembers"] * len(came_with) and came_with


def test_an_export_names_every_engine_and_who_may_not_learn_from_it() -> None:
    flash, step = ENGINES[FLASH_ENGINE], ENGINES[DEFAULT_ENGINE]

    def row(number: str, parent: str | None, kind: str, **engine: str) -> dict[str, Any]:
        return {"id": number, "parent_version_id": parent, "kind": kind, "engine": engine}

    song = row("1", None, "create", id=FLASH_ENGINE)
    cover = row("2", "1", "cover", id=DEFAULT_ENGINE)
    trim = row("3", "2", "trim")
    forbids = "Not for teaching other AI models (ACE Music v1 Flash)."
    rows = [song, cover, trim]
    assert exports.made_with(song, rows) == f"Made with AI. {flash.credit}. {forbids}"
    assert exports.made_with(trim, rows) == f"Made with AI. {step.credit}, {flash.credit}. {forbids}"
    own = row("4", None, "upload")
    assert exports.made_with(own, [own]) == ""
    known = row("5", None, "upload", not_for_teaching=FLASH_ENGINE)
    assert exports.made_with(known, [known]) == f"Made with AI. {forbids}"
