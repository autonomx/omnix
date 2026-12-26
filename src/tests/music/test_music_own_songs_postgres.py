"""An engine that keeps notes on its songs, ends them itself, and is licensed to the owner alone."""
from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.persistence.tenant import LOCAL_USER_ID
from app.platform.music import audio, engines, files, jobs, offers, recipes, routes, service, takes
from app.platform.music.carried import carried, carry
from app.platform.music.contracts import EngineRun, EngineUnavailable, MusicRequest, MusicTake, RunStatus, samples
from app.platform.music.inputs import ContinueSong, CreateSong, RedoPart, TrimSong

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def ask(studio: Any) -> MusicRequest:
    return takes.submit(*studio.where, CreateSong(form_key="form-own-1", style="folk", lyrics="A line", length_seconds=40),
                        count=1)


def _file(url: str | None) -> Path:
    assert url
    return files.local_file(url.split("/api/assets/")[1].split("/")[0].replace("%3A", ":"))


def first(studio: Any, request: MusicRequest) -> MusicTake:
    return takes.get_request(*studio.where, request.id).takes[0]


def describe(monkeypatch: pytest.MonkeyPatch, **more: Any) -> None:
    monkeypatch.setitem(engines.ENGINES, "fake", engines.ENGINES["fake"].model_copy(update=more))


@pytest.fixture
def seen(studio: Any, monkeypatch: pytest.MonkeyPatch) -> list[bytes]:
    """The notes each edit's source came with. The engine writes new ones, and ends every song 5 s early."""
    describe(monkeypatch, edits_its_own=True, may_end_early=True)
    known: list[bytes] = []
    start = studio.engine.start

    def noting(run: EngineRun, source: Path | None, reference: Path | None = None, *, turn: int,
               engine: str = "") -> RunStatus:
        if source is not None:
            known.append(carried(source))
        status: RunStatus = start(run, source, reference, turn=turn, engine=engine)
        made = studio.engine._path(run.key)
        sound = audio.read(made)
        audio.write(made, sound if run.operation == "redo" else sound[:-samples(5)])
        carry(made, f"notes of {run.key}".encode())
        return status

    monkeypatch.setattr(studio.engine, "start", noting)
    return known


def test_the_notes_go_with_the_song_into_its_edits_but_not_into_a_trim(studio: Any, seen: list[bytes]) -> None:
    request = ask(studio)
    studio.work_all()
    song = takes.keep(*studio.where, request.id, 1)
    version = song.detail.versions[0]
    assert version.length_samples == samples(35)
    notes = carried(_file(version.audio_url))
    assert notes.startswith(b"notes of ")

    more = takes.submit(*studio.where, ContinueSong(form_key="form-own-2", operation="continue",
                                                   source_version_id=version.id, join=samples(33), add=samples(20),
                                                   lyrics="More"), count=1)
    redo = takes.submit(*studio.where, RedoPart(form_key="form-own-3", operation="redo", source_version_id=version.id,
                                               start=samples(5), end=samples(12)), count=1)
    studio.work_all()
    longer, redone = first(studio, more), first(studio, redo)
    assert seen == [notes, notes]
    assert (longer.state, longer.replaced_start, longer.replaced_end) == ("ready", samples(33), longer.length_samples)
    assert samples(47) < (longer.length_samples or 0) < samples(49)
    assert (redone.state, redone.length_samples) == ("ready", samples(35))
    assert carried(_file(redone.audio_url)) not in (b"", notes)

    takes.submit(*studio.where, TrimSong(form_key="form-own-4", operation="trim", source_version_id=version.id, start=0,
                                        end=samples(20)))
    studio.work_all()
    trim = next(each for each in service.get_song(*studio.where, song.detail.song.id).versions if each.kind == "trim")
    assert carried(_file(trim.audio_url)) == b""


def test_only_the_owner_makes_songs_with_an_engine_licensed_to_them(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    describe(monkeypatch, owner_only=True)
    assert studio.context.user_id == LOCAL_USER_ID
    request = ask(studio)
    studio.work_all()
    song = takes.keep(*studio.where, request.id, 1)
    guest = replace(studio.context, user_id="user:guest")
    asked = CreateSong(form_key="form-own-9", style="folk", lyrics="A line", length_seconds=40)
    for refused in (lambda: takes.submit(studio.database, guest, asked),
                    lambda: takes.more_takes(studio.database, guest, request.id, 1)):
        with pytest.raises(service.MusicConflict, match="Only the owner") as answer:
            refused()
        assert answer.value.code == "music_engine_owner_only"
    # Cutting a song needs no engine.
    takes.submit(studio.database, guest, TrimSong(form_key="form-own-8", operation="trim", start=0, end=samples(20),
                                                 source_version_id=song.version_id))
    monkeypatch.setattr(routes, "current_tenant", lambda: guest)
    assert (routes.engine().health.state, "Only the owner" in routes.engine().health.message) == ("off", True)
    monkeypatch.setattr(routes, "current_tenant", lambda: studio.context)
    assert routes.engine().health.state == "ready"


def test_a_licence_gets_its_link_while_its_engine_is_selected_and_while_its_songs_are_here(
        studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    own, other = engines.ENGINES["fake"], engines.ENGINES[engines.DEFAULT_ENGINE]
    describe(monkeypatch, credit="Makers", credit_url="https://makers.example")
    credited = engines.ENGINES["fake"]

    def links(selected: Any) -> list[str]:
        return [credit.url for credit in service.credits_due(*studio.where, selected)]

    assert (links(credited), links(other), links(own)) == (["https://makers.example"], [], [])
    request = ask(studio)
    studio.work_all()
    assert links(other) == ["https://makers.example"], "a take can be heard before it is kept"
    song = takes.keep(*studio.where, request.id, 1)
    assert links(other) == links(credited) == ["https://makers.example"]
    # What was cut from a song is still that engine's, also when only the cut is left.
    takes.submit(*studio.where, TrimSong(form_key="form-own-2", operation="trim", start=0, end=samples(20),
                                        source_version_id=song.version_id))
    studio.work_all()
    service.delete_version(*studio.where, song.version_id)
    assert [each.deleted for each in service.get_song(*studio.where, song.detail.song.id).versions].count(True) == 1
    assert links(other) == ["https://makers.example"]


def test_a_take_is_made_for_the_one_who_asked(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The worker runs as the workspace, so the request says whose song it is, and each take is judged by that."""
    guest = replace(studio.context, user_id="user:guest")
    asked = CreateSong(form_key="form-own-5", style="folk", lyrics="A line", length_seconds=40)
    request = takes.submit(studio.database, guest, asked, count=1)
    describe(monkeypatch, owner_only=True)
    studio.work_all()
    take = first(studio, request)
    assert take.state == "failed" and "Only the owner" in take.error_message
    assert studio.engine.started == []
    # The owner can't have more takes made for a guest either.
    with pytest.raises(service.MusicConflict, match="Somebody else asked for this song. Only the owner"):
        takes.more_takes(*studio.where, request.id, 1)
    # An agent's run asks for the person who approved it.
    run = replace(studio.context, user_id="agent-run:1")
    for approver, allowed in (("", False), ("user:guest", False), (LOCAL_USER_ID, True)):
        form = asked.model_copy(update={"form_key": "form-own-run"})
        if not allowed:
            with pytest.raises(service.MusicConflict, match="Only the owner"):
                takes.submit(studio.database, run, form, count=1, asked_by=approver)
            continue
        request = takes.submit(studio.database, run, form, count=1, asked_by=approver)
        studio.work_all()
        assert first(studio, request).state == "ready"
    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    assert "Only the owner" in offers.why_no_songs("user:guest") and offers.why_no_songs(LOCAL_USER_ID) == ""


def test_a_sound_that_was_made_is_kept_whichever_engine_is_selected_since(
        studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The worker stopped after the engine was done and before it fetched the sound."""
    guest = replace(studio.context, user_id="user:guest")
    request = takes.submit(studio.database, guest, CreateSong(form_key="form-own-6", style="folk", lyrics="A line",
                                                              length_seconds=40), count=2)
    with monkeypatch.context() as stopped:
        stopped.setattr(jobs, "_store_made", lambda *_of: (_ for _ in ()).throw(EngineUnavailable("away")))
        studio.work()
    [made] = studio.engine.started
    other = engines.ENGINES[engines.DEFAULT_ENGINE].model_copy(update={"owner_only": True})
    monkeypatch.setattr(takes, "selected_engine", lambda: other)
    # Both services were restarted, and the music service answers later than the worker asks.
    with monkeypatch.context() as restarting:
        restarting.setattr(studio.engine, "run", lambda _key: (_ for _ in ()).throw(EngineUnavailable("not yet")))
        studio.work()
        now = {recipes.take_key(request.id, take.number): (take.state, take.stage)
               for take in takes.get_request(*studio.where, request.id).takes}
        assert now[made.key] == ("waiting", "not yet")
    studio.work_all()
    kept, refused = sorted(takes.get_request(*studio.where, request.id).takes, key=lambda take: take.state == "failed")
    assert (kept.state, refused.state) == ("ready", "failed"), kept.error_message
    assert "Only the owner" in refused.error_message
    assert studio.engine.started == [made]


def test_a_take_that_is_refused_while_it_is_made_frees_the_engine(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    guest = replace(studio.context, user_id="user:guest")
    request = takes.submit(studio.database, guest, CreateSong(form_key="form-own-7", style="folk", lyrics="A line",
                                                              length_seconds=40), count=1)
    key = recipes.take_key(request.id, 1)
    studio.engine.runs[key] = RunStatus(key=key, state="running", stage="generating")
    describe(monkeypatch, owner_only=True)
    studio.work_all()
    assert first(studio, request).state == "failed"
    assert studio.engine.run(key).state == "ended"


def test_more_takes_are_refused_when_they_cant_be_made_any_more(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    request = ask(studio)
    studio.work_all()
    song = takes.keep(*studio.where, request.id, 1)
    redo = takes.submit(*studio.where, RedoPart(form_key="form-own-3", operation="redo", start=samples(5), end=samples(12),
                                               source_version_id=song.version_id), count=1)
    studio.work_all()
    with monkeypatch.context() as other:
        # Another engine was chosen since, which can't redo.
        other.setitem(engines.ENGINES, "fake", engines.ENGINES["fake"].model_copy(update={"operations": ("create",)}))
        with pytest.raises(ValueError):
            takes.more_takes(*studio.where, redo.id, 1)
    service.update_song(*studio.where, song.detail.song.id, {"binned": True})
    service.delete_song(*studio.where, song.detail.song.id)
    with pytest.raises((service.MusicConflict, service.MusicNotFound)):
        takes.more_takes(*studio.where, redo.id, 1)
    assert len(studio.engine.started) == 2


def test_the_engine_that_made_a_take_says_how_it_ends(studio: Any, seen: list[bytes], monkeypatch: pytest.MonkeyPatch) -> None:
    """Another engine can be chosen while the take is being made."""
    assert seen == []
    never = engines.ENGINES[engines.DEFAULT_ENGINE]
    assert not never.may_end_early
    monkeypatch.setattr(jobs, "selected_engine", lambda: never)
    request = ask(studio)
    studio.work_all()
    take = first(studio, request)
    assert (take.state, take.length_samples) == ("ready", samples(35)), take.error_message
