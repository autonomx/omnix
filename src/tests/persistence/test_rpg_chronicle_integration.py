"""The chronicle (docs/rpg/design/living-world.md, section 5; migration 0229): a turn's rows written by its commit
with the revision's parent, none for a submission already committed, none for a failed commit, and the rows that
count read on the current line of descent through a rewind and a restore back onto the abandoned line; a root counts
its own rows at once."""
from __future__ import annotations

import copy
import os
from uuid import uuid4

import pytest

from app.apps.rpg.foundation.persistence.rpg_chronicle_repository import insert_rows, record_revision
from app.persistence.errors import RevisionConflict
from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.persistence.migrations import apply_migrations
from app.persistence.unit_of_work import unit_of_work

pytestmark = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


@pytest.fixture()
def database():
    database = PostgresDatabase(DatabaseSettings(
        url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=2, connect_timeout_seconds=10,
        statement_timeout_ms=30_000, application_name="omnix-rpg-chronicle"))
    try:
        apply_migrations(database)
        yield database
    finally:
        database.close()


def _start(campaign_id: str) -> dict:
    return {"manifest": {"session_id": campaign_id, "title": "Chronicle", "turn_count": 0},
            "state": {"player": {"level": 1}}, "runtime_state": {"state_revision": 0},
            "simulation_state": {"rng_seed": 5}}


@pytest.fixture()
def campaign(database):
    context = ensure_local_identity(database)
    campaign_id = f"campaign:chronicle-{uuid4().hex}"
    with unit_of_work(database) as work:
        work.rpg.create_campaign(context, campaign_id=campaign_id, title="Chronicle", state=_start(campaign_id),
                                 engine_version="test", schema_version="test", seed="5")
        work.commit()
    return context, campaign_id


def _row(text: str) -> dict:
    return {"kind": "word", "act": "told", "text": text, "weight": 2, "day": 3}


def _commit(database, context, campaign_id: str, revision: int, rows: list[dict], *, command: dict | None = None,
            submission: str = "") -> dict:
    state = _start(campaign_id)
    state["runtime_state"]["state_revision"] = revision
    state["manifest"]["turn_count"] = revision
    with unit_of_work(database) as work:
        committed = work.rpg.commit_turn(
            context, campaign_id=campaign_id, turn_id=f"turn:{campaign_id}:{revision}",
            submission_id=submission or f"submit:{revision}", interaction_id=f"interaction:{campaign_id}:{revision}",
            expected_revision=revision - 1, command=command or {"text": f"turn {revision}"},
            next_state=copy.deepcopy(state), canonical_effects={}, interaction_event={"sequence": revision},
            compact_response={"ok": True}, engine_version="test", schema_version="test", chronicle_rows=rows)
        work.commit()
    return committed


def _line(database, context, campaign_id: str, revision: int) -> list[str]:
    with unit_of_work(database) as work:
        return [row["text"] for row in work.rpg_chronicle.on_line(context, campaign_id, revision)]


def test_a_turn_writes_its_rows_and_parent_once(database, campaign) -> None:
    context, campaign_id = campaign
    _commit(database, context, campaign_id, 1, [_row("first")])
    _commit(database, context, campaign_id, 2, [_row("second"), _row("also second")])
    assert _line(database, context, campaign_id, 2) == ["also second", "second", "first"]  # newest first
    replay = _commit(database, context, campaign_id, 2, [_row("again")], submission="submit:2")
    assert replay["idempotent_replay"] is True
    with pytest.raises(RevisionConflict):  # a stale commit writes nothing
        _commit(database, context, campaign_id, 2, [_row("stale")], submission="submit:stale")
    assert _line(database, context, campaign_id, 2) == ["also second", "second", "first"]


def test_an_out_of_turn_save_and_archiving_keep_the_line(database, campaign) -> None:
    from app.apps.rpg.session.persistence.session_records import archive_session_in_postgres, save_session_to_postgres

    context, campaign_id = campaign
    _commit(database, context, campaign_id, 1, [_row("r1")])
    _commit(database, context, campaign_id, 2, [_row("r2")])
    edited = _start(campaign_id)  # a settings change: a new revision outside a turn
    edited["runtime_state"]["state_revision"] = 3
    edited["manifest"]["turn_count"] = 3
    save_session_to_postgres(edited)
    assert _line(database, context, campaign_id, 3) == ["r2", "r1"]
    assert archive_session_in_postgres(campaign_id)["ok"] is True
    assert _line(database, context, campaign_id, 4) == ["r2", "r1"]


def test_the_line_of_descent_through_a_rewind_and_a_restore(database, campaign) -> None:
    context, campaign_id = campaign
    for revision in (1, 2, 3):
        _commit(database, context, campaign_id, revision, [_row(f"r{revision}")])
    _commit(database, context, campaign_id, 4, [_row("after rewind")],
            command={"turn_kind": "rewind", "restored_revision": 1})
    assert _line(database, context, campaign_id, 4) == ["after rewind", "r1"]
    _commit(database, context, campaign_id, 5, [], command={"turn_kind": "rewind", "restored_revision": 3})
    assert _line(database, context, campaign_id, 5) == ["r3", "r2", "r1"]  # back onto the abandoned line
    assert _line(database, context, campaign_id, 4) == ["after rewind", "r1"]  # nothing marked, nothing deleted


def test_a_root_counts_its_own_rows_at_once_and_after_the_next_turn(database, campaign) -> None:
    context, campaign_id = campaign
    with unit_of_work(database) as work:  # an import's rows sit at its own revision, with no parent row
        work.rpg_chronicle.put_imported(context, campaign_id, 0, [_row("imported"), {"kind": "narration"}])
        work.commit()
    assert _line(database, context, campaign_id, 0) == ["imported"]
    _commit(database, context, campaign_id, 1, [_row("played")])
    assert _line(database, context, campaign_id, 1) == ["played", "imported"]


def test_record_revision_and_rows_on_a_raw_connection(database, campaign) -> None:
    context, campaign_id = campaign
    with database.transaction() as connection:
        connection.execute("SELECT set_config('omnix.workspace_id', %s, true)", (context.workspace_id,))
        record_revision(connection, context.workspace_id, campaign_id, 7, 0)
        insert_rows(connection, context.workspace_id, campaign_id, 7, [_row("archived")])
    assert _line(database, context, campaign_id, 7) == ["archived"]


def test_a_facts_row_keeps_whom_it_is_about_where_and_why(database, campaign) -> None:
    """delayed-consequences.md, section 7 (migration 0236): why a world fact came about, kept with its row."""
    context, campaign_id = campaign
    row = {**_row("Bread costs double."), "kind": "fact", "act": "landed", "subjects": ["npc:baker"],
           "settlement": "place:town", "cause": "You let the barge go."}
    _commit(database, context, campaign_id, 1, [row, _row("no cause")])
    with unit_of_work(database) as work:
        plain, kept = work.rpg_chronicle.on_line(context, campaign_id, 1)
        work.rollback()
    assert {key: kept[key] for key in row} == row
    assert (plain["cause"], plain["subjects"]) == ("", [])


def test_a_newborns_naming_claims_two_calls_at_most(database, campaign) -> None:
    """living-world.md, section 4: the budget of two, kept in omnix_rpg_lives_names (migration 0228)."""
    context, campaign_id = campaign
    child = "person:lives:npc:ada:5"
    with unit_of_work(database) as work:
        assert work.rpg_lives_names.claim(context, campaign_id, child, birth_revision=3) is None  # no row, no call
        assert work.rpg_lives_names.make(context, campaign_id, child, birth_revision=3)
        assert not work.rpg_lives_names.make(context, campaign_id, child, birth_revision=3)
        claims = [work.rpg_lives_names.claim(context, campaign_id, child, birth_revision=3) for _ in range(3)]
        assert claims == [1, 2, None]
        assert work.rpg_lives_names.known(context, campaign_id, [child, "person:lives:other"]) == {child}
        assert work.rpg_lives_names.finish(context, campaign_id, child, birth_revision=3, proposed=True)
        # after a rewind a proposed row doesn't count (its name may be undone); a waiting or spent one does
        assert work.rpg_lives_names.known(context, campaign_id, [child], undone=True) == set()
        assert work.rpg_lives_names.make(context, campaign_id, child, birth_revision=9)  # a rewind's replayed birth
        assert work.rpg_lives_names.known(context, campaign_id, [child], undone=True) == {child}
        work.commit()
