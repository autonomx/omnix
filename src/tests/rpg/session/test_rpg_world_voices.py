"""A world's designed voices kept outside any campaign (designed-voices.md, migration 0222): asked for, claimed by
step, described, made ready (the old voice handed back), failed and asked again; the setting on by default; and the
cast's ranks, the world's voice under the player's own choice."""

from __future__ import annotations

import os
import uuid

import pytest

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]


@pytest.fixture
def voices_store():
    from app.apps.rpg.session.persistence.feature_repositories import RPG_REPOSITORY_SPECS
    from app.persistence.config import DatabaseSettings
    from app.persistence.database import PostgresDatabase
    from app.persistence.identity_service import ensure_local_identity
    from app.persistence.repository_registry import register_repository_specs
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import pop_tenant, push_tenant

    register_repository_specs(RPG_REPOSITORY_SPECS)
    database = PostgresDatabase(DatabaseSettings(url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=2))
    context = ensure_local_identity(database)
    token = push_tenant(context)
    world_id = f"world:voices-test:{uuid.uuid4().hex[:8]}"
    with unit_of_work(database) as work:
        work.connection.execute(
            "INSERT INTO omnix_rpg_worlds (workspace_id, id, title, genre, tone) VALUES (%s, %s, %s, %s, %s)",
            (context.workspace_id, world_id, "Voices test", "fantasy", "grim"))
        work.commit()
    try:
        yield database, context, world_id
    finally:
        with unit_of_work(database) as work:
            work.connection.execute("DELETE FROM omnix_rpg_worlds WHERE workspace_id = %s AND id = %s",
                                    (context.workspace_id, world_id))
            work.commit()
        pop_tenant(token)
        database.close()


def _do(database, action):
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        result = action(work)
        work.commit()
    return result


def test_a_voice_goes_from_asked_to_ready_and_hands_back_the_one_it_replaces(voices_store) -> None:
    database, context, world_id = voices_store
    voices = lambda work: work.rpg_world_voices  # noqa: E731
    assert _do(database, lambda work: voices(work).automatic(context, world_id)) is True
    asked = _do(database, lambda work: voices(work).ask(context, world_id, [("npc:orik", "Orik"), ("narrator", "The narrator")],
                                                        source_id="rpg_1", again=False))
    assert asked == ["npc:orik", "narrator"]
    assert _do(database, lambda work: voices(work).asked_at(context, world_id))
    # Asked again automatically: already on their way, nothing queued.
    assert _do(database, lambda work: voices(work).ask(context, world_id, [("npc:orik", "Orik")], source_id="rpg_1",
                                                       again=False)) == []
    claimed = _do(database, lambda work: voices(work).claim(context, world_id, step="describing", claim="job-1", limit=1))
    # Claimed in speaker order.
    assert [row["speaker_id"] for row in claimed] == ["narrator"] and claimed[0]["source_id"] == "rpg_1"
    # Another job takes the rest; the first takes back its own row when it runs again.
    assert [row["speaker_id"] for row in _do(database, lambda work: voices(work).claim(
        context, world_id, step="describing", claim="job-2", limit=5))] == ["npc:orik"]
    assert [row["speaker_id"] for row in _do(database, lambda work: voices(work).claim(
        context, world_id, step="describing", claim="job-1", limit=5))] == ["narrator"]
    assert _do(database, lambda work: voices(work).described(context, world_id, "npc:orik", claim="job-2",
                                                             design="A low voice.", casting="an old man", inferred=True))
    assert _do(database, lambda work: voices(work).failed(context, world_id, "narrator", claim="job-1", error="no model"))
    assert _do(database, lambda work: voices(work).waiting(context, world_id, "described")) == 1
    assert _do(database, lambda work: voices(work).claim(context, world_id, step="designing", claim="job-3", limit=5))
    assert _do(database, lambda work: voices(work).ready(context, world_id, "npc:orik", claim="job-9", voice_id="x",
                                                         revision="r")) is None  # not its claim
    assert _do(database, lambda work: voices(work).ready(context, world_id, "npc:orik", claim="job-3",
                                                         voice_id="orik-1", revision="r1")) == ""
    first = _do(database, lambda work: voices(work).voices(context, world_id))["npc:orik"]
    assert (first["casting_description"], first["pending_casting_description"]) == ("an old man", "")
    # Made again, with directions: the old voice is heard until the new one is ready, then handed back to be unlisted.
    assert _do(database, lambda work: voices(work).ask(context, world_id, [("npc:orik", "Orik")], source_id="rpg_2",
                                                       again=True, directions="  slower  ")) == ["npc:orik"]
    rows = _do(database, lambda work: voices(work).voices(context, world_id))
    assert rows["npc:orik"]["voice_id"] == "orik-1" and rows["npc:orik"]["status"] == "queued"
    assert rows["npc:orik"]["directions"] == "slower"
    assert rows["narrator"]["status"] == "failed" and rows["narrator"]["error"] == "no model"
    for step, claim in (("describing", "job-4"), ("designing", "job-5")):
        _do(database, lambda work, step=step, claim=claim: voices(work).claim(context, world_id, step=step, claim=claim,
                                                                             limit=5))
        if step == "describing":
            _do(database, lambda work: voices(work).described(context, world_id, "npc:orik", claim="job-4", design="d",
                                                              casting="c", inferred=False))
    assert _do(database, lambda work: voices(work).ready(context, world_id, "npc:orik", claim="job-5",
                                                         voice_id="orik-2", revision="r2")) == "orik-1"
    made = _do(database, lambda work: voices(work).voices(context, world_id))["npc:orik"]
    assert (made["casting_description"], made["previous_casting_description"], made["previous_voice_id"]) == (
        "c", "an old man", "orik-1")
    # Going back (Q-162): only from the voice it was read as; the previous voice and its descriptions return.
    assert not _do(database, lambda work: voices(work).go_back(context, world_id, "npc:orik", expected_voice_id="x",
                                                               revision="r1"))
    assert _do(database, lambda work: voices(work).go_back(context, world_id, "npc:orik", expected_voice_id="orik-2",
                                                           revision="r1"))
    back = _do(database, lambda work: voices(work).voices(context, world_id))["npc:orik"]
    assert (back["voice_id"], back["voice_revision"], back["casting_description"], back["previous_voice_id"]) == (
        "orik-1", "r1", "an old man", "")
    # A button for everyone keeps the directions.
    _do(database, lambda work: voices(work).ask(context, world_id, [("npc:orik", "Orik")], source_id="rpg_2",
                                                again=True))
    assert _do(database, lambda work: voices(work).voices(context, world_id))["npc:orik"]["directions"] == "slower"
    assert _do(database, lambda work: voices(work).fail_claimed(context, world_id, claim="job-5", error="x")) == 0
    assert _do(database, lambda work: voices(work).world(context, world_id))["genre"] == "fantasy"
    _do(database, lambda work: voices(work).set_automatic(context, world_id, False))
    assert _do(database, lambda work: voices(work).automatic(context, world_id)) is False


def test_the_worlds_voice_ranks_over_the_authors_and_under_the_players(voices_store) -> None:
    database, context, _world_id = voices_store
    campaign = f"rpg_voices_{uuid.uuid4().hex[:8]}"
    _do(database, lambda work: work.connection.execute(
        "INSERT INTO omnix_rpg_campaigns (id, workspace_id, owner_user_id, title, revision, state_jsonb, state_hash, "
        "engine_version, schema_version, seed) VALUES (%s, %s, %s, 'Voices', 0, '{}'::jsonb, %s, 'test', 'test', '1')",
        (campaign, context.workspace_id, context.user_id, "0" * 64)))
    try:
        cast = lambda work: work.rpg_voice_cast  # noqa: E731
        _do(database, lambda work: cast(work).put(context, campaign, "npc:orik", voice_id="deep", voice_revision="r",
                                                  chosen_by="author"))
        _do(database, lambda work: cast(work).put(context, campaign, "npc:orik", voice_id="orik-1", voice_revision="o",
                                                  chosen_by="world"))
        assert _do(database, lambda work: cast(work).cast(context, campaign))["npc:orik"]["chosen_by"] == "world"
        _do(database, lambda work: cast(work).put(context, campaign, "npc:orik", voice_id="mine", voice_revision="m",
                                                  chosen_by="player"))
        _do(database, lambda work: cast(work).put(context, campaign, "npc:orik", voice_id="orik-2", voice_revision="o",
                                                  chosen_by="world"))
        assert _do(database, lambda work: cast(work).cast(context, campaign))["npc:orik"]["voice_id"] == "mine"
        _do(database, lambda work: cast(work).forget_choices(context, campaign, ["npc:orik"]))
        assert "npc:orik" not in _do(database, lambda work: cast(work).cast(context, campaign))
    finally:
        _do(database, lambda work: work.connection.execute(
            "DELETE FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s", (context.workspace_id, campaign)))
