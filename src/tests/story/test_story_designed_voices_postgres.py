"""A story's designed voices on PostgreSQL (docs/rpg/design/designed-voices.md, migration 0223): asked for by a
button or automatically, described and made in the background, heard over an automatic voice and under the writer's
own choice, and refused to a guest."""
from __future__ import annotations

import os
from dataclasses import replace
from types import SimpleNamespace

import pytest

from tests.story.test_story_projects_postgres import _as, two_accounts  # noqa: F401 (fixture)
from tests.story.test_story_voices_postgres import _cast, castable, story  # noqa: F401 (fixture)

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="PostgreSQL integration tests need OMNIX_TEST_DATABASE_URL",
    ),
]


@pytest.fixture
def jobs(monkeypatch):
    """The jobs the voices would queue, by type and key (none runs)."""
    from app.apps.story import designed_voices

    queued: list[tuple[str, str, str]] = []
    monkeypatch.setattr(designed_voices, "_enqueue",
                        lambda job_type, project_id, key, job_store: queued.append((job_type, project_id, key)))
    return queued


def _rows(database, account, project_id):
    from app.apps.story.repository import PostgresStoryDesignedVoiceRepository
    from app.persistence.unit_of_work import unit_of_work

    with _as(account), unit_of_work(database) as work:
        rows = PostgresStoryDesignedVoiceRepository(work.connection).voices(account, project_id)
        work.rollback()
    return rows


def _writer(characters, setting, refused_because):
    """The model's answer: every character described, the narrator from the story's tone."""
    assert setting["about"] == "p"
    return {"voices": [{"key": row["key"], "design": f"A clear, steady voice with an even pace, for {row['kind']}s "
                        "who speak plainly.", "casting": f"a steady {row['kind']}", "inferred": True}
                       for row in characters]}


def test_automatic_mode_queues_everyone_once_and_switched_off_queues_no_one(story, jobs):  # noqa: F811
    from app.apps.story import designed_voices

    database, account, _, project_id, _ = story
    with _as(account):
        assert designed_voices.queue_automatic(database, account, project_id) == ["narrator", "mara", "pip"]
        assert designed_voices.queue_automatic(database, account, project_id) == []
    assert [(kind, owner) for kind, owner, _ in jobs] == [("story.voices.describe", project_id)]
    rows = _rows(database, account, project_id)
    assert {speaker: (row["status"], row["source_id"]) for speaker, row in rows.items()} == {
        speaker: ("queued", "automatic") for speaker in ("narrator", "mara", "pip")}
    with _as(account):
        designed_voices.set_automatic(database, account, project_id, False)
        from app.apps.story.service import replace_characters

        replace_characters(database, account, project_id, [
            {"id": "mara", "name": "Mara", "role": "sailor", "description": "old and deep voiced"},
            {"id": "pip", "name": "Pip", "description": "a bright young child"},
            {"id": "wren", "name": "Wren", "description": "a lighthouse keeper"}])
        assert designed_voices.queue_automatic(database, account, project_id) == []
    assert "wren" not in _rows(database, account, project_id)


def test_a_voice_described_and_made_is_heard_over_the_automatic_one_and_under_the_writers(story, castable, jobs):  # noqa: F811
    from app.apps.story import designed_voices, routes
    from app.apps.story.contracts import StoryVoiceChoice, StoryVoiceDesignRequest

    database, account, _, project_id, _ = story
    with _as(account):
        before = _cast(routes.get_story_voices(project_id))
        routes.choose_story_voice(project_id, "mara", StoryVoiceChoice(voice_id="v-bright"))
        body = routes.design_story_voices(project_id, StoryVoiceDesignRequest(speaker_ids=["mara"]))
        # The writer's own choice for Mara was dropped: she is cast automatically until her voice is made.
        assert _cast(body)["mara"].chosen_by == "auto"
        assert [(row.speaker_id, row.status) for row in body.designs.designs] == [("mara", "queued")]
        assert body.designs.may_design and body.designs.automatic
        report = designed_voices.describe(project_id, "job-describe", writer=_writer, database=database)
        assert report["described"] == 1 and report["more"] == 0
        made = []

        def make(job, job_store, *, name, label, description, casting, language):
            made.append((name, label, casting))
            castable.append({"voice_id": "mara-own", "name": f"{name} ({label})", "description": casting,
                             "castable": True, "revision": "m1"})
            return {"voice_id": "mara-own", "revision": "m1"}

        designed = designed_voices.design(SimpleNamespace(id="job-design"), None, project_id, make=make,
                                          database=database)
        assert designed["designed"] == 1 and made == [("Mara", "Story", "a steady person")]
        heard = _cast(routes.get_story_voices(project_id))
        assert (heard["mara"].voice_id, heard["mara"].chosen_by) == ("mara-own", "designed")
        # No one else is given Mara's voice, and the others keep theirs.
        assert heard["pip"].voice_id == before["pip"].voice_id
        # The writer's choice still wins.
        routes.choose_story_voice(project_id, "mara", StoryVoiceChoice(voice_id="v-warm"))
        assert _cast(routes.get_story_voices(project_id))["mara"].chosen_by == "writer"
    assert [kind for kind, _, _ in jobs] == ["story.voices.describe", "story.voices.design"]


def test_a_character_gone_from_the_cast_fails_with_why_and_the_rest_are_described(story, jobs):  # noqa: F811
    from app.apps.story import designed_voices
    from app.apps.story.service import replace_characters

    database, account, _, project_id, _ = story
    with _as(account):
        designed_voices.ask(database, account, project_id, None)
        replace_characters(database, account, project_id, [{"id": "mara", "name": "Mara", "description": "old"}])
        report = designed_voices.describe(project_id, "job-1", writer=_writer, database=database)
    assert report["described"] == 2 and report["refused"] == ["pip"]
    rows = _rows(database, account, project_id)
    assert rows["pip"]["status"] == "failed" and rows["pip"]["error"] == "the character is no longer in the story"
    assert rows["narrator"]["status"] == rows["mara"]["status"] == "described"


def test_a_guest_may_not_make_voices(story, jobs):  # noqa: F811
    from fastapi import HTTPException

    from app.apps.story import designed_voices, routes
    from app.apps.story.contracts import StoryVoiceAutomatic, StoryVoiceDesignRequest

    database, account, _, project_id, _ = story
    guest = replace(account, roles=frozenset({"guest"}))
    with _as(guest):
        assert routes.get_story_voices(project_id).designs.may_design is False
        for call in (lambda: routes.design_story_voices(project_id, StoryVoiceDesignRequest()),
                     lambda: routes.set_story_voice_designs_automatic(project_id, StoryVoiceAutomatic(automatic=True))):
            with pytest.raises(HTTPException) as refused:
                call()
            assert refused.value.status_code == 403
        assert designed_voices.queue_automatic(database, guest, project_id) == []
    assert jobs == [] and _rows(database, account, project_id) == {}
