"""The picture a player chooses for their hero, over a real campaign and with no image model (docs/rpg/design/looks.md,
"A picture of the player's own"): what makes a job, what is shown when, and what nobody else hears of it."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, new_starter_game
from tests.rpg.playthrough.test_scene_pictures import Jobs, _sql

pytestmark = POSTGRES


@pytest.fixture
def jobs(monkeypatch):
    import app.jobs

    store = Jobs()
    monkeypatch.setattr(app.jobs, "default_job_store", lambda: store)
    return store


@pytest.fixture
def game(model, jobs):
    from app.apps.rpg.session.service import load_session

    campaign_id = new_starter_game()
    return SimpleNamespace(id=campaign_id, document=load_session(campaign_id))


@pytest.fixture
def assets(monkeypatch):
    import app.assets

    kept = {"image-reference:mine": SimpleNamespace(module="image-reference"),
            "music:song": SimpleNamespace(module="music")}
    monkeypatch.setattr(app.assets, "default_asset_store", lambda: SimpleNamespace(get_asset=kept.get))


def _title_look(game) -> dict:
    from app.apps.rpg.session.title.service import title_screen

    return next(card for card in title_screen(game.id)["cards"] if card["id"] == game.id)["hero"]["look"]


def test_nothing_is_chosen_until_the_player_asks(game, jobs) -> None:
    from app.apps.rpg.session.hero_picture import hero_picture

    assert hero_picture(game.id) == {"state": "none", "shown": "", "picture": "", "face": {}, "can_change": True,
                                     "can_paint": True, "reason": ""}
    assert not jobs.jobs and not jobs.asked


def test_another_drawing_is_another_face_everywhere_and_the_first_comes_back(game, jobs) -> None:
    from app.apps.rpg.session.hero_picture import another_drawing, hero_picture

    first = _title_look(game)
    one = another_drawing(game.document)
    two = another_drawing(game.document)
    assert one["shown"] == two["shown"] == "drawing" and one["face"] and one["face"] != two["face"]
    assert hero_picture(game.id)["face"] == two["face"]
    look = _title_look(game)
    assert {name: look[name] for name in two["face"]} == two["face"] and look["outfit"] == first["outfit"]
    assert another_drawing(game.document, first=True)["face"] == {} and _title_look(game) == first
    assert not jobs.jobs


def test_a_painting_is_of_the_face_that_is_drawn_and_is_shown_once_it_is_done(game, jobs) -> None:
    from app.apps.rpg.session.hero_picture import another_drawing, hero_picture, paint, show

    face = another_drawing(game.document)["face"]
    asked = paint(game.document)
    assert (asked["state"], asked["shown"], asked["picture"]) == ("queued", "drawing", "")
    payload = jobs.jobs["job:0"].payload
    assert face["skin"].replace("_", " ") + " skin" in payload["prompt"]
    assert payload["load_if_needed"] is True and payload["provider_id"] == "image:flux_klein"
    jobs.jobs["job:0"].status = "running"
    assert paint(game.document)["state"] == "painting" and len(jobs.jobs) == 1  # a second tab's press
    jobs.done("asset:hero")
    done = hero_picture(game.id)
    assert (done["state"], done["shown"], done["picture"]) == ("ready", "picture", "asset:hero")
    jobs.asked.clear()
    assert hero_picture(game.id) == done and not jobs.asked
    assert (show(game.id, "drawing")["shown"], hero_picture(game.id)["picture"]) == ("drawing", "asset:hero")
    assert show(game.id, "picture") == done
    assert show(game.id, "")["shown"] == ""  # what the world shows, as before anything was chosen


def test_a_failed_painting_says_why_and_keeps_what_was_shown(game, jobs) -> None:
    from app.apps.rpg.session.hero_picture import another_drawing, hero_picture, paint

    paint(game.document)
    jobs.done("asset:one")
    hero_picture(game.id)
    paint(game.document)
    jobs.failed("image_memory_short", "9 GB is free and 14 GB is needed.")
    failed = hero_picture(game.id)
    assert (failed["state"], failed["reason"]) == ("failed", "9 GB is free and 14 GB is needed.")
    assert (failed["shown"], failed["picture"]) == ("picture", "asset:one")
    assert another_drawing(game.document)["reason"] == ""


def test_choosing_something_else_gives_up_the_painting_that_was_on_its_way(game, jobs, assets) -> None:
    from app.apps.rpg.session.hero_picture import hero_picture, paint, show, use_uploaded

    paint(game.document)
    assert show(game.id, "drawing")["state"] == "none" and jobs.jobs["job:0"].status == "canceled"
    paint(game.document)
    jobs.jobs["job:1"].status = "running"
    mine = use_uploaded(game.id, "image-reference:mine")
    assert (mine["state"], mine["shown"], mine["picture"]) == ("ready", "picture", "image-reference:mine")
    jobs.done("asset:late")  # it was being painted, so it finished
    assert hero_picture(game.id) == mine


def test_only_an_uploaded_picture_is_taken_and_only_a_picture_there_is_is_shown(game, jobs, assets) -> None:
    from app.apps.rpg.session.hero_picture import HeroPictureRefused, hero_picture, show, use_uploaded

    for asset_id in ("music:song", "image-reference:nobodys"):
        with pytest.raises(HeroPictureRefused, match="not_a_picture"):
            use_uploaded(game.id, asset_id)
    with pytest.raises(HeroPictureRefused, match="no_picture"):
        show(game.id, "picture")
    assert hero_picture(game.id)["shown"] == ""


def test_no_painting_in_an_archived_world_and_no_picture_without_one(game, jobs) -> None:
    from app.apps.rpg.session.hero_picture import HeroPictureRefused, another_drawing, hero_picture, paint

    _sql("UPDATE omnix_rpg_worlds SET status = 'archived' WHERE id = (SELECT summary_jsonb #>> '{manifest,world_id}' "
         "FROM omnix_rpg_campaigns WHERE id = %s)", game.id)
    try:
        assert hero_picture(game.id)["can_paint"] is False and another_drawing(game.document)["face"]
        with pytest.raises(HeroPictureRefused, match="cannot_paint"):
            paint(game.document)
    finally:
        _sql("UPDATE omnix_rpg_worlds SET status = 'published' WHERE status = 'archived' AND id = (SELECT summary_jsonb "
             "#>> '{manifest,world_id}' FROM omnix_rpg_campaigns WHERE id = %s)", game.id)
    assert hero_picture("no-such-campaign")["can_change"] is False
    assert not jobs.jobs


def test_the_campaign_and_the_world_forge_hear_nothing_of_it(game, jobs) -> None:
    from app.apps.rpg.genesis.worlds.campaign_images import read_campaign_image_targets
    from app.apps.rpg.session.hero_picture import another_drawing, paint
    from app.apps.rpg.session.service import load_session

    another_drawing(game.document)
    paint(game.document)
    assert load_session(game.id) == game.document
    listed = read_campaign_image_targets(game.document["manifest"]["world_id"], documents=load_session)
    assert not [row for row in listed["targets"] if row["target_type"] == "hero"]


def test_the_routes_say_what_was_refused_in_words(game, jobs, assets) -> None:
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_picture_routes import register_rpg_picture_routes

    router = APIRouter()
    register_rpg_picture_routes(router)
    app = FastAPI()
    app.include_router(router)
    client, at = TestClient(app), f"/api/rpg/sessions/{game.id}/hero-picture"
    assert client.get(at).json()["state"] == "none"
    assert client.post(f"{at}/drawing", json={}).json()["face"]
    assert client.post(f"{at}/painting").json()["state"] == "queued"
    assert client.put(at, json={"show": "picture", "asset_id": "image-reference:mine"}).json()["shown"] == "picture"
    refused = client.put(at, json={"show": "picture", "asset_id": "music:song"})
    assert refused.status_code == 409 and refused.json()["detail"]["message"].startswith("That picture can't be used")
    assert client.post("/api/rpg/sessions/none/hero-picture/painting").status_code == 404
