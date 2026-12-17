"""The lines of overheard conversations (docs/rpg/design/ambient-talk.md, section 8; migration 0227): at most two
claimed calls whatever retries do, no row no call, the first stored lines win, a closed row takes nothing, pending
only while its job is live, and rows pruned by the document."""
from __future__ import annotations

import os
from uuid import uuid4

import pytest

from app.apps.rpg.foundation.persistence.rpg_talk_lines_repository import line_state
from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.persistence.migrations import apply_migrations
from app.persistence.unit_of_work import unit_of_work

pytestmark = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)

LINES = [{"speaker": "npc:a", "text": "The toll doubled."}, {"speaker": "npc:b", "text": "Doubled?"}]


@pytest.fixture()
def database():
    database = PostgresDatabase(DatabaseSettings(
        url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=2, connect_timeout_seconds=10,
        statement_timeout_ms=30_000, application_name="omnix-rpg-talk-lines"))
    try:
        apply_migrations(database)
        yield database
    finally:
        database.close()


@pytest.fixture()
def campaign(database):
    context = ensure_local_identity(database)
    campaign_id = f"campaign:talk-{uuid4().hex}"
    start = {"manifest": {"session_id": campaign_id}, "runtime_state": {"state_revision": 0},
             "simulation_state": {"rng_seed": 1}}
    with unit_of_work(database) as work:
        work.rpg.create_campaign(context, campaign_id=campaign_id, title="Talk", state=start, engine_version="test",
                                 schema_version="test", seed="1")
        work.commit()
    return context, campaign_id


def _job(database, context, status: str) -> str:
    job_id = f"job:talk:{uuid4().hex}"
    with unit_of_work(database) as work:
        work.jobs.create_job(context, {"id": job_id, "module": "rpg", "job_type": "rpg.talk_lines",
                                       "resource_class": "gpu:llm", "input_payload": {}})
        work.connection.execute("UPDATE omnix_jobs SET status = %s WHERE id = %s", (status, job_id))
        work.commit()
    return job_id


def _work(database, step):
    with unit_of_work(database) as work:
        result = step(work)
        work.commit()
    return result


def test_two_claims_at_most_and_no_row_no_call(database, campaign) -> None:
    context, campaign_id = campaign
    lines = lambda work: work.rpg_talk_lines  # noqa: E731
    assert _work(database, lambda work: lines(work).claim(context, campaign_id, "talk:1:loc:a")) is None
    assert _work(database, lambda work: lines(work).make(context, campaign_id, "talk:1:loc:a", revision=1, minute=60))
    assert not _work(database, lambda work: lines(work).make(context, campaign_id, "talk:1:loc:a", revision=1,
                                                            minute=60))  # a row that exists is left alone
    claims = [_work(database, lambda work: lines(work).claim(context, campaign_id, "talk:1:loc:a")) for _ in range(4)]
    assert claims == [1, 2, None, None]


def test_the_first_stored_lines_win_and_a_closed_row_takes_nothing(database, campaign) -> None:
    context, campaign_id = campaign
    repo = lambda work: work.rpg_talk_lines  # noqa: E731
    for conversation in ("talk:1:loc:a", "talk:1:loc:b"):
        _work(database, lambda work: repo(work).make(context, campaign_id, conversation, revision=1, minute=60))
    assert _work(database, lambda work: repo(work).store(context, campaign_id, "talk:1:loc:a", LINES))
    assert not _work(database, lambda work: repo(work).store(context, campaign_id, "talk:1:loc:a", LINES[:1]))
    assert not _work(database, lambda work: repo(work).close(context, campaign_id, "talk:1:loc:a"))  # written stays
    assert _work(database, lambda work: repo(work).close(context, campaign_id, "talk:1:loc:b"))
    assert not _work(database, lambda work: repo(work).store(context, campaign_id, "talk:1:loc:b", LINES))
    assert _work(database, lambda work: repo(work).claim(context, campaign_id, "talk:1:loc:b")) is None
    rows = _work(database, lambda work: repo(work).rows(context, campaign_id, ["talk:1:loc:a", "talk:1:loc:b", "x"]))
    assert rows["talk:1:loc:a"]["lines"] == LINES and rows["talk:1:loc:b"]["closed"] and "x" not in rows


def test_pending_only_while_the_job_is_live(database, campaign) -> None:
    context, campaign_id = campaign
    queued, failed = _job(database, context, "queued"), _job(database, context, "failed")
    repo = lambda work: work.rpg_talk_lines  # noqa: E731
    for conversation, job_id in (("talk:2:loc:a", queued), ("talk:2:loc:b", failed), ("talk:2:loc:c", "")):
        _work(database, lambda work: repo(work).make(context, campaign_id, conversation, revision=2, minute=60))
        if job_id:
            assert _work(database, lambda work: repo(work).set_job(context, campaign_id, conversation, job_id))
    live = _work(database, lambda work: work.jobs.live_job_ids(context, [queued, failed, "job:never-made"]))
    assert live == [queued]
    rows = _work(database, lambda work: repo(work).rows(context, campaign_id, ["talk:2:loc:a", "talk:2:loc:b",
                                                                              "talk:2:loc:c"]))
    states = {key: line_state(row, live) for key, row in rows.items()}
    assert states == {"talk:2:loc:a": "pending", "talk:2:loc:b": "gist", "talk:2:loc:c": "gist"}
    assert line_state(None, live) == "gist"
    assert sorted(_work(database, lambda work: repo(work).undone_jobs(context, campaign_id))) == sorted([queued, failed])


def test_rows_are_pruned_by_the_document_not_by_age(database, campaign) -> None:
    context, campaign_id = campaign
    queued = _job(database, context, "queued")
    repo = lambda work: work.rpg_talk_lines  # noqa: E731
    made = {"talk:3:loc:listed": 3, "talk:3:loc:written": 3, "talk:3:loc:closed": 3, "talk:3:loc:running": 3,
            "talk:9:loc:later": 9}
    for conversation, revision in made.items():
        _work(database, lambda work: repo(work).make(context, campaign_id, conversation, revision=revision, minute=1))
    _work(database, lambda work: repo(work).store(context, campaign_id, "talk:3:loc:written", LINES))
    _work(database, lambda work: repo(work).close(context, campaign_id, "talk:3:loc:closed"))
    _work(database, lambda work: repo(work).set_job(context, campaign_id, "talk:3:loc:running", queued))
    pruned = _work(database, lambda work: repo(work).prune(context, campaign_id, revision=5,
                                                           listed=["talk:3:loc:listed"], live_jobs=[queued]))
    left = _work(database, lambda work: repo(work).rows(context, campaign_id, list(made)))
    # the listed row stays; a row whose job can still claim stays; a later revision's row is left for a later job
    assert pruned == 2 and sorted(left) == ["talk:3:loc:listed", "talk:3:loc:running", "talk:9:loc:later"]


def test_a_prune_with_nothing_listed_and_no_live_job_takes_every_done_row(database, campaign) -> None:
    context, campaign_id = campaign
    repo = lambda work: work.rpg_talk_lines  # noqa: E731
    made = ["talk:3:loc:a", "talk:3:loc:b"]
    for conversation in made:
        _work(database, lambda work: repo(work).make(context, campaign_id, conversation, revision=3, minute=1))
    _work(database, lambda work: repo(work).close(context, campaign_id, "talk:3:loc:a"))
    # the common case: the document lists no thread, and no job is live (empty arrays on both sides)
    pruned = _work(database, lambda work: repo(work).prune(context, campaign_id, revision=5, listed=[], live_jobs=[]))
    assert pruned == 2 and _work(database, lambda work: repo(work).rows(context, campaign_id, made)) == {}


def test_imported_rows_are_closed_and_never_pending(database, campaign) -> None:
    context, campaign_id = campaign
    repo = lambda work: work.rpg_talk_lines  # noqa: E731
    rows = [{"conversation_id": "talk:4:loc:a", "revision": 4, "minute": 9, "lines": LINES},
            {"conversation_id": "talk:4:loc:b", "revision": 4, "minute": 9, "lines": None}]
    assert _work(database, lambda work: repo(work).put_imported(context, campaign_id, rows)) == 1
    stored = _work(database, lambda work: repo(work).rows(context, campaign_id, ["talk:4:loc:a"]))["talk:4:loc:a"]
    assert stored["closed"] and stored["lines"] == LINES and stored["calls_spent"] == 2
    assert _work(database, lambda work: repo(work).claim(context, campaign_id, "talk:4:loc:a")) is None
    written = _work(database, lambda work: repo(work).written(context, campaign_id, ["talk:4:loc:a", "talk:4:loc:b"]))
    assert [row["conversation_id"] for row in written] == ["talk:4:loc:a"]


def test_deleting_the_campaign_deletes_its_lines(database, campaign) -> None:
    context, campaign_id = campaign
    _work(database, lambda work: work.rpg_talk_lines.make(context, campaign_id, "talk:5:loc:a", revision=5, minute=1))
    with database.transaction() as connection:
        connection.execute("SELECT set_config('omnix.system', 'on', true)")
        connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (campaign_id,))
        left = connection.execute("SELECT count(*) FROM omnix_rpg_talk_lines WHERE campaign_id = %s",
                                  (campaign_id,)).fetchone()[0]
    assert left == 0
