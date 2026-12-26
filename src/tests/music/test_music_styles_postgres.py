"""Learning a style from the owner's own songs and wearing it, on PostgreSQL with the fake engine."""
from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.platform.music import (
    engines,
    routes,
    service,
    style_jobs,
    style_routes,
    styles,
    takes,
)
from app.platform.music.contracts import MusicVersion, samples
from app.platform.music.inputs import (
    ContinueSong,
    CoverSong,
    CreateSong,
    RedoPart,
    TrimSong,
)
from app.platform.music.stages import BEHIND_A_SONG

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL"),
]


def song(studio: Any, number: int, **more: Any) -> MusicVersion:
    asked = {"style": f"folk {number}", "lyrics": "[Verse]\nA line\nAnother", "language": "en", "length_seconds": 20, **more}
    request = takes.submit(*studio.where, CreateSong(form_key=f"form-song-{number}", **asked), count=1)
    studio.work_all()
    return takes.keep(*studio.where, request.id, 1).detail.versions[0]


@pytest.fixture
def songs(studio: Any) -> list[MusicVersion]:
    return [song(studio, number) for number in range(3)]


def asked_for(songs: list[MusicVersion], key: str = "form-style", **first: Any) -> styles.StyleInput:
    chosen = [styles.StyleSongInput(version_id=each.id, confirmed=True) for each in songs]
    chosen[0] = chosen[0].model_copy(update=first)
    return styles.StyleInput(form_key=key, name="Mine", songs=chosen)


def learnt(studio: Any, songs: list[MusicVersion]) -> styles.MusicStyle:
    style = styles.learn(*studio.where, asked_for(songs))
    studio.engine.teaching = True
    studio.work_all()
    studio.engine.teaching = False
    return styles.get_style(*studio.where, style.id)


def test_a_style_is_learnt_from_confirmed_songs(studio: Any, songs: list[MusicVersion]) -> None:
    first = styles.learn(*studio.where, asked_for(songs, caption="warm and slow"))
    assert styles.learn(*studio.where, asked_for(songs)).id == first.id
    assert (first.state, first.fits) == ("waiting", True)
    studio.engine.teaching = True
    assert studio.work_all() == 1
    style = styles.get_style(*studio.where, first.id)
    assert (style.state, style.progress, style.byte_size) == ("ready", 1.0, len(b"a style"))
    (run,) = studio.engine.taught
    assert [each.caption for each in run.songs] == ["warm and slow", "folk 1", "folk 2"]
    assert "A line" in run.songs[0].lyrics and run.songs[0].length_samples == samples(20)
    # What was confirmed is kept with the style, for each recording.
    assert [(each.version_id, each.wording, each.confirmed_by) for each in style.songs] == [
        (each.id, styles.TEACHING_WORDING, studio.context.user_id) for each in songs]
    assert service.storage(*studio.where, 50).styles == style.byte_size


@pytest.mark.parametrize(("change", "code"), [
    ({"confirmed": False}, "music_style_unconfirmed"),
    ({"caption": "x" * 2_000}, "music_style_undescribed"),
])
def test_a_song_that_may_not_teach_is_refused(studio: Any, songs: list[MusicVersion], change: dict[str, Any],
                                              code: str) -> None:
    with pytest.raises(service.MusicConflict) as refused:
        styles.learn(*studio.where, asked_for(songs, **change))
    assert refused.value.code == code
    assert styles.list_styles(*studio.where) == []


def test_too_few_and_doubled_songs_are_refused(studio: Any, songs: list[MusicVersion]) -> None:
    for chosen, code in ((songs[:2], "music_style_too_few"), ([*songs, songs[0]], "music_style_twice")):
        with pytest.raises(service.MusicConflict) as refused:
            styles.learn(*studio.where, asked_for(chosen))
        assert refused.value.code == code


def test_what_a_closed_licence_made_teaches_nobody_and_neither_does_what_was_cut_from_it(
        studio: Any, songs: list[MusicVersion], monkeypatch: pytest.MonkeyPatch) -> None:
    trim = takes.submit(*studio.where, TrimSong(form_key="form-trim", operation="trim", source_version_id=songs[0].id,
                                               start=0, end=samples(15)))
    studio.work_all()
    detail = service.get_song(*studio.where, songs[0].song_id)
    cut = next(each for each in detail.versions if each.kind == "trim")
    assert trim.id
    closed = engines.ENGINES["fake"].model_copy(update={"outputs_may_teach": False})
    monkeypatch.setitem(engines.ENGINES, "fake", closed)
    with pytest.raises(service.MusicConflict) as refused:
        styles.learn(*studio.where, asked_for([cut, *songs[1:]]))
    assert refused.value.code == "music_style_not_allowed"


def test_songs_go_first_and_the_learning_goes_on_afterwards(studio: Any, songs: list[MusicVersion]) -> None:
    style = styles.learn(*studio.where, asked_for(songs))
    request = takes.submit(*studio.where, CreateSong(form_key="form-song-9", style="folk", lyrics="A line",
                                                     length_seconds=20), count=1)
    studio.engine.teaching = True
    learning = studio.work()
    assert learning is not None and studio.engine.taught == []
    studio.engine.teaching = False
    studio.work(held=learning.id)
    assert takes.get_request(*studio.where, request.id).takes[0].state == "ready"
    assert styles.get_style(*studio.where, style.id).state == "waiting"
    studio.engine.teaching = True
    studio.work_all()
    assert styles.get_style(*studio.where, style.id).state == "ready"


def test_a_learning_steps_aside_for_a_song_that_comes_while_it_runs(studio: Any, songs: list[MusicVersion],
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    style = styles.learn(*studio.where, asked_for(songs))
    studio.engine.teaching = True
    studio.engine.hold.clear()
    answers = iter([False, True, True])
    monkeypatch.setattr(style_jobs, "song_waits_behind", lambda _job: next(answers))
    studio.work()
    aside = styles.get_style(*studio.where, style.id)
    assert (aside.state, aside.stage) == ("waiting", BEHIND_A_SONG) and aside.progress == pytest.approx(0.5)
    assert studio.engine.run(f"style:{style.id}").state == "ended"
    monkeypatch.setattr(style_jobs, "song_waits_behind", lambda _job: False)
    studio.engine.hold.set()
    studio.work_all()
    assert styles.get_style(*studio.where, style.id).state == "ready" and len(studio.engine.taught) == 2


def test_a_style_nobody_wants_any_more_leaves_nothing(studio: Any, songs: list[MusicVersion]) -> None:
    style = styles.learn(*studio.where, asked_for(songs))
    styles.delete(*studio.where, style.id)
    studio.engine.teaching = True
    studio.work_all()
    assert studio.engine.taught == [] and styles.list_styles(*studio.where) == []


def test_a_failed_learning_says_why(studio: Any, songs: list[MusicVersion]) -> None:
    studio.engine.fail_with = ("music_out_of_memory", "The graphics card was full.")
    style = learnt(studio, songs)
    assert (style.state, style.error_message) == ("failed", "The graphics card was full.")


def test_songs_wear_a_style_and_changes_to_them_keep_it(studio: Any, songs: list[MusicVersion]) -> None:
    style = learnt(studio, songs)
    worn = song(studio, 5, trained_style=style.id)
    assert studio.engine.started[-1].trained_style == style.id and studio.engine.styles == {style.id: b"a style"}
    assert worn.engine["trained_style_name"] == "Mine"

    def change(request: Any) -> str:
        takes.submit(*studio.where, request, count=1)
        studio.work_all()
        return studio.engine.started[-1].trained_style

    assert change(RedoPart(form_key="form-redo", operation="redo", source_version_id=worn.id, start=samples(5),
                           end=samples(12))) == style.id
    assert change(CoverSong(form_key="form-cover", operation="cover", source_version_id=worn.id, style="rock", lyrics="A line")) == ""
    assert change(CoverSong(form_key="form-cover-2", operation="cover", source_version_id=songs[0].id, style="rock", lyrics="A line",
                            trained_style=style.id)) == style.id
    # Without the style, a change to the song is still possible, and a new song that asks for it isn't.
    styles.delete(*studio.where, style.id)
    assert studio.engine.styles == {}
    assert change(ContinueSong(form_key="form-more", operation="continue", source_version_id=worn.id, join=samples(18),
                               add=samples(10), lyrics="Another line", ending=True)) == ""
    with pytest.raises(service.MusicConflict) as refused:
        song(studio, 6, trained_style=style.id)
    assert refused.value.code == "music_style_gone"


def test_a_style_fits_only_the_engine_it_was_made_for(studio: Any, songs: list[MusicVersion],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    from app.platform.music import wearing

    style = learnt(studio, songs)
    other = engines.ENGINES["fake"].model_copy(update={"id": "other"})
    for module in (styles, takes):
        monkeypatch.setattr(module, "selected_engine", lambda: other)
    assert not styles.get_style(*studio.where, style.id).fits
    with pytest.raises(service.MusicConflict) as refused:
        song(studio, 7, trained_style=style.id)
    assert refused.value.code == "music_style_other_engine" and wearing.worn_for


@pytest.fixture
def client(studio: Any) -> Iterator[TestClient]:
    from app.runtime.tenant_context import pop_tenant, push_tenant

    application = FastAPI()

    @application.middleware("http")
    async def as_the_tenant(request: Any, call_next: Any) -> Any:
        token = push_tenant(studio.context)
        try:
            return await call_next(request)
        finally:
            pop_tenant(token)

    application.include_router(routes.router)
    application.include_router(style_routes.router)
    with TestClient(application) as made:
        yield made


def test_the_routes(studio: Any, songs: list[MusicVersion], client: TestClient) -> None:
    nothing = client.get("/api/music/styles").json()
    assert nothing["styles"] == [] and nothing["wording"] == styles.TEACHING_WORDING
    refused = client.post("/api/music/styles", json=asked_for(songs, confirmed=False).model_dump())
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "music_style_unconfirmed"
    made = client.post("/api/music/styles", json=asked_for(songs).model_dump())
    assert made.status_code == 202
    path = f"/api/music/styles/{made.json()['id']}"
    assert client.patch(path, json={"name": "Ours"}).json()["name"] == "Ours"
    assert client.post(f"{path}/now").json()["state"] == "waiting"
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
