"""Painting a campaign's scene from the title screen, over a real campaign and with no image model
(docs/rpg/design/opening-screen.md, 2.6): what makes a job, whose picture is shown when, and who never sees one."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, new_starter_game

pytestmark = POSTGRES


class Jobs:
    """The job store's part the pictures use; a job stands where the test puts it."""

    def __init__(self) -> None:
        self.jobs: dict[str, SimpleNamespace] = {}
        self.asked: list[str] = []

    def create_job(self, request):
        job = SimpleNamespace(id=f"job:{len(self.jobs)}", status="queued", output_refs=[], error=None,
                              payload=request.input_payload)
        self.jobs[job.id] = job
        return job

    def get_job(self, job_id):
        self.asked.append(job_id)
        return self.jobs.get(job_id)

    def request_cancel(self, job_id, request):
        self.jobs[job_id].status = "canceled"

    def done(self, asset_id: str) -> None:
        job = list(self.jobs.values())[-1]
        job.status, job.output_refs = "completed", [{"asset_id": asset_id}]

    def failed(self, code: str, message: str) -> None:
        job = list(self.jobs.values())[-1]
        job.status, job.error = "failed", SimpleNamespace(code=code, message=message)


@pytest.fixture
def jobs(monkeypatch):
    import app.jobs

    store = Jobs()
    monkeypatch.setattr(app.jobs, "default_job_store", lambda: store)
    return store


@pytest.fixture
def game(model, jobs):
    from app.apps.rpg.session.title.pictures import picture_key
    from app.apps.rpg.session.title.service import campaign_card

    campaign_id = new_starter_game()
    return SimpleNamespace(id=campaign_id, key=picture_key(campaign_card(campaign_id)))


def _card(game) -> dict:
    from app.apps.rpg.session.title.service import title_screen

    screen = title_screen(game.id)
    return next(card for card in screen["cards"] if card["id"] == game.id)


def _sql(statement: str, *values):
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope

    with system_scope("operator.cli"), default_database().transaction() as connection:
        cursor = connection.execute(statement, values)
        return cursor.fetchall() if cursor.description else []


def test_opening_the_title_makes_no_job_and_looks_at_none(game, jobs) -> None:
    card = _card(game)
    assert (card["picture"], card["can_paint"], card["painting"]) == ("", True, False)
    assert not jobs.jobs and not jobs.asked


def test_one_press_paints_one_picture_and_every_tab_waits_for_it(game, jobs) -> None:
    from app.apps.rpg.session.title.pictures import paint, picture

    first = paint(game.id, game.key, "asset:guide")
    assert first["state"] == "queued" and not first["picture"]
    list(jobs.jobs.values())[0].status = "running"
    assert paint(game.id, game.key, "asset:other")["state"] == "painting" and len(jobs.jobs) == 1
    assert _card(game)["painting"] is True
    payload = jobs.jobs["job:0"].payload
    assert payload["provider_id"] == "image:flux_klein" and payload["reference_asset_ids"] == ["asset:guide"]
    assert payload["load_if_needed"] is True and payload["unload_after_generation"] is False
    assert (payload["width"], payload["height"]) == (1344, 768)
    jobs.done("asset:inn")
    assert _card(game)["painting"] is False
    assert _card(game)["picture"] == "asset:inn"  # the page that asked was closed; the title still hears of it
    jobs.asked.clear()
    assert _card(game)["picture"] == "asset:inn" and not jobs.asked
    assert picture(game.id, game.key)["state"] == "ready"


def test_the_painting_is_seen_only_in_its_own_scene(game, jobs) -> None:
    from app.apps.rpg.session.title.pictures import PaintingRefused, paint, picture

    paint(game.id, game.key, "asset:guide")
    jobs.done("asset:inn")
    elsewhere = game.key.replace("lamplight", "night")
    assert picture(game.id, elsewhere)["picture"] == "" and picture(game.id, game.key)["picture"] == "asset:inn"
    with pytest.raises(PaintingRefused, match="scene_changed"):
        paint(game.id, elsewhere, "asset:guide")
    assert len(jobs.jobs) == 1


def test_painting_again_keeps_the_old_picture_until_the_new_one_is_there(game, jobs) -> None:
    from app.apps.rpg.session.title.pictures import paint, picture

    paint(game.id, game.key, "asset:guide")
    jobs.done("asset:one")
    assert picture(game.id, game.key)["picture"] == "asset:one"
    assert paint(game.id, game.key, "asset:guide")["picture"] == "asset:one"
    assert _card(game)["picture"] == "asset:one"
    jobs.failed("image_memory_short", "9 GB is free and 14 GB is needed.")
    answer = picture(game.id, game.key)
    assert (answer["state"], answer["picture"]) == ("failed", "asset:one")
    assert answer["reason"] == "9 GB is free and 14 GB is needed."
    assert paint(game.id, game.key, "asset:guide")["reason"] == ""
    jobs.done("asset:two")
    assert _card(game)["picture"] == "asset:two"


def test_a_job_given_up_while_it_waits_has_not_failed(game, jobs) -> None:
    from app.apps.rpg.session.title.pictures import paint, picture, remove

    paint(game.id, game.key, "asset:guide")
    answer = remove(game.id, game.key, waiting_only=True)  # the player entered the world
    assert (answer["state"], answer["reason"]) == ("none", "") and jobs.jobs["job:0"].status == "canceled"
    paint(game.id, game.key, "asset:guide")
    jobs.done("asset:one")
    picture(game.id, game.key)
    paint(game.id, game.key, "asset:guide")
    answer = remove(game.id, game.key, waiting_only=True)
    assert (answer["state"], answer["picture"]) == ("ready", "asset:one")
    paint(game.id, game.key, "asset:guide")
    jobs.jobs["job:3"].status = "running"
    assert remove(game.id, game.key, waiting_only=True)["state"] == "painting"  # it finishes


def test_a_removed_picture_is_never_seen_again(game, jobs) -> None:
    from app.apps.rpg.session.title.pictures import paint, picture, remove

    paint(game.id, game.key, "asset:guide")
    jobs.done("asset:one")
    picture(game.id, game.key)
    paint(game.id, game.key, "asset:guide")
    jobs.jobs["job:1"].status = "running"
    assert remove(game.id, game.key)["picture"] == "" and _card(game)["picture"] == ""
    paint(game.id, game.key, "asset:guide")
    assert picture(game.id, game.key)["picture"] == ""
    late = jobs.jobs["job:1"]
    late.status, late.output_refs = "completed", [{"asset_id": "asset:late"}]
    assert picture(game.id, game.key)["picture"] == ""
    jobs.failed("image_generation_failed", "whatever")
    answer = picture(game.id, game.key)
    assert (answer["picture"], answer["reason"]) == ("", "The picture couldn't be painted.")


def test_where_nothing_can_be_painted_a_painting_is_still_shown(game, jobs, monkeypatch) -> None:
    from app.apps.rpg.session.title import pictures

    pictures.paint(game.id, game.key, "asset:guide")
    jobs.done("asset:one")
    _card(game)
    monkeypatch.setattr(pictures, "is_cloud_profile", lambda: True)
    assert (_card(game)["picture"], _card(game)["can_paint"]) == ("asset:one", False)
    for refused in (lambda: pictures.paint(game.id, game.key, "asset:guide"), lambda: pictures.remove(game.id, game.key)):
        with pytest.raises(pictures.PaintingRefused, match="cannot_paint"):
            refused()
    monkeypatch.undo()


def test_neither_the_world_forge_nor_play_takes_a_scene(game, jobs) -> None:
    from app.apps.rpg.genesis.worlds import campaign_images
    from app.apps.rpg.session.service import load_session
    from app.apps.rpg.session.title.pictures import paint, picture

    paint(game.id, game.key, "asset:guide")
    jobs.done("asset:one")
    picture(game.id, game.key)
    document = load_session(game.id)
    world_id, target = document["manifest"]["world_id"], f"campaign:{game.id}:scene:{game.key}"
    documents = {game.id: document}.get
    listed = campaign_images.read_campaign_image_targets(world_id, documents=documents)["targets"]
    assert target not in [row["target_id"] for row in listed]
    with pytest.raises((KeyError, ValueError)):
        campaign_images.generate_campaign_images(world_id, documents=documents, target_ids=[target])
    assert len(jobs.jobs) == 1
    before = campaign_images.picture_mode({"metadata": {}})
    assert before == "drawn"
    try:
        campaign_images.set_picture_mode(world_id, "painted")
        assert "asset:one" not in campaign_images.session_images(document)["images"].values()
    finally:
        campaign_images.set_picture_mode(world_id, "drawn")


def test_a_painting_goes_with_its_campaign(game, jobs) -> None:
    from app.apps.rpg.session.title.pictures import paint

    paint(game.id, game.key, "asset:guide")
    count = "SELECT count(*) FROM omnix_rpg_world_image_targets WHERE campaign_id = %s AND target_type = 'scene'"
    assert _sql(count, game.id) == [(1,)]
    _sql("DELETE FROM omnix_rpg_campaigns WHERE id = %s", game.id)
    assert _sql(count, game.id) == [(0,)]
