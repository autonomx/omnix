"""Places' interior designs kept outside the campaign document (roadmap §7 Q-16, migrations 0215-0216)."""

from __future__ import annotations

import os
import uuid

import pytest

requires_postgres = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


@pytest.fixture
def designs_store():
    from app.apps.rpg.session.persistence.feature_repositories import RPG_REPOSITORY_SPECS
    from app.persistence.config import DatabaseSettings
    from app.persistence.database import PostgresDatabase
    from app.persistence.identity_service import ensure_local_identity
    from app.persistence.repository_registry import register_repository_specs
    from app.runtime.tenant_context import pop_tenant, push_tenant

    register_repository_specs(RPG_REPOSITORY_SPECS)
    database = PostgresDatabase(DatabaseSettings(url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=2))
    context = ensure_local_identity(database)
    token = push_tenant(context)
    world_id = f"world:design-test:{uuid.uuid4().hex[:8]}"
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        work.connection.execute("INSERT INTO omnix_rpg_worlds (workspace_id, id, title) VALUES (%s, %s, %s)",
                                (context.workspace_id, world_id, "Design test"))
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
        result = action(work.rpg_map_interior_designs)
        work.commit()
    return result


def _age(database, context, scope, column, location_id=None):
    """Move a row's claim or last change an hour back, as if that long had passed."""
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        work.connection.execute(f"UPDATE omnix_rpg_map_interior_designs SET {column} = {column} - interval '1 hour'"
                                " WHERE workspace_id = %s AND scope = %s AND (%s::text IS NULL OR location_id = %s)",
                                (context.workspace_id, scope, location_id, location_id))
        work.commit()


@pytest.mark.postgres
@requires_postgres
def test_a_place_is_claimed_once_designed_and_a_failure_is_tried_again_once_when_due(designs_store):
    database, context, world_id = designs_store
    scope = f"world:{world_id}"

    def claim(store):
        return store.claim(context, scope, "loc:club", world_id=world_id, campaign_id=None)

    def fail(held):
        return _do(database, lambda store: store.finish(context, scope, "loc:club", design=None, claim=held,
                                                        error="Timeout"))

    held = _do(database, claim)
    assert held is not None
    assert _do(database, claim) is None  # held by the first claim
    assert _do(database, lambda store: store.designs(context, [scope]))[(scope, "loc:club")]["waiting"] is True
    assert fail(held) is True
    assert _do(database, claim) is None  # a failure waits before its next try
    assert _do(database, lambda store: store.designs(context, [scope]))[(scope, "loc:club")]["waiting"] is True
    _age(database, context, scope, "updated_at")
    assert _do(database, lambda store: store.designs(context, [scope]))[(scope, "loc:club")]["waiting"] is False
    held = _do(database, claim)
    assert held is not None  # then it is tried again
    assert fail(held) is True
    _age(database, context, scope, "updated_at")
    assert _do(database, claim) is None  # out of attempts
    rows = _do(database, lambda store: store.designs(context, [scope]))
    assert rows[(scope, "loc:club")]["status"] == "failed" and rows[(scope, "loc:club")]["attempts"] == 2

    held = _do(database, lambda store: store.claim(context, scope, "loc:shrine", world_id=world_id, campaign_id=None))
    assert _do(database, lambda store: store.finish(context, scope, "loc:shrine", design={"front": {"label": "Nave"}},
                                                    claim=held, model="claude-sonnet-5-5")) is True
    rows = _do(database, lambda store: store.designs(context, [scope]))
    assert rows[(scope, "loc:shrine")]["status"] == "ready"
    assert rows[(scope, "loc:shrine")]["design"] == {"front": {"label": "Nave"}}
    assert _do(database, lambda store: store.claim(context, scope, "loc:shrine", world_id=world_id, campaign_id=None)) is None


@pytest.mark.postgres
@requires_postgres
def test_a_failure_with_no_model_to_ask_gives_its_attempt_back(designs_store):
    database, context, world_id = designs_store
    scope = f"world:{world_id}"

    def claim(store):
        return store.claim(context, scope, "loc:bar", world_id=world_id, campaign_id=None)

    for _ in range(3):  # a model out for long uses up nothing
        held = _do(database, claim)
        assert held is not None
        _do(database, lambda store: store.finish(context, scope, "loc:bar", design=None, claim=held, error="none",
                                                 counted=False))
        _age(database, context, scope, "updated_at")
    assert _do(database, lambda store: store.designs(context, [scope]))[(scope, "loc:bar")]["attempts"] == 0
    assert _do(database, claim) is not None


@pytest.mark.postgres
@requires_postgres
def test_a_stale_claim_is_taken_again_and_only_the_claim_holding_the_place_finishes_it(designs_store):
    database, context, world_id = designs_store
    scope = f"world:{world_id}"

    def claim(store):
        return store.claim(context, scope, "loc:forge", world_id=world_id, campaign_id=None)

    first = _do(database, claim)
    assert first is not None
    _age(database, context, scope, "claimed_at")
    assert _do(database, lambda store: store.designs(context, [scope]))[(scope, "loc:forge")]["waiting"] is False
    second = _do(database, claim)
    assert second is not None and second != first
    # The first job, its claim long stale, fails late: the place is the second claim's, still being designed.
    assert _do(database, lambda store: store.finish(context, scope, "loc:forge", design=None, claim=first,
                                                    error="late", counted=False)) is False
    rows = _do(database, lambda store: store.designs(context, [scope]))
    assert rows[(scope, "loc:forge")]["status"] == "pending" and rows[(scope, "loc:forge")]["attempts"] == 2
    assert _do(database, lambda store: store.finish(context, scope, "loc:forge", design={"front": {}},
                                                    claim=second)) is True
    # A result for a place no longer pending (designed meanwhile) changes nothing.
    assert _do(database, lambda store: store.finish(context, scope, "loc:forge", design=None, claim=second,
                                                    error="late")) is False
    rows = _do(database, lambda store: store.designs(context, [scope]))
    assert rows[(scope, "loc:forge")]["status"] == "ready"


@pytest.mark.postgres
@requires_postgres
def test_a_worlds_designs_go_with_the_world(designs_store):
    database, context, world_id = designs_store
    scope = f"world:{world_id}"
    assert _do(database, lambda store: store.claim(context, scope, "loc:inn", world_id=world_id, campaign_id=None))
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        work.connection.execute("DELETE FROM omnix_rpg_worlds WHERE workspace_id = %s AND id = %s",
                                (context.workspace_id, world_id))
        work.commit()
    assert _do(database, lambda store: store.designs(context, [scope])) == {}


@pytest.fixture
def campaign_id(designs_store):
    from app.persistence.unit_of_work import unit_of_work

    database, context, _ = designs_store
    campaign = f"campaign:design-test:{uuid.uuid4().hex[:8]}"
    with unit_of_work(database) as work:
        work.connection.execute(
            "INSERT INTO omnix_rpg_campaigns (id, workspace_id, owner_user_id, title, state_jsonb, state_hash,"
            " engine_version, schema_version, seed, summary_jsonb)"
            " VALUES (%s, %s, %s, 'Design test', '{}'::jsonb, %s, 'test', 'test', 'seed', '{}'::jsonb)",
            (campaign, context.workspace_id, context.user_id, "0" * 64))
        work.commit()
    try:
        yield campaign
    finally:
        with unit_of_work(database) as work:
            work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s",
                                    (context.workspace_id, campaign))
            work.commit()


@pytest.mark.postgres
@requires_postgres
def test_a_redesign_is_the_campaigns_own_keeps_the_design_shown_and_may_be_undone(designs_store, campaign_id):
    database, context, world_id = designs_store
    world, own = f"world:{world_id}", f"campaign:{campaign_id}"
    shown = {"front": {"label": "Taproom"}}
    held = _do(database, lambda store: store.claim(context, world, "loc:inn", world_id=world_id, campaign_id=None))
    _do(database, lambda store: store.finish(context, world, "loc:inn", design=shown, claim=held))

    def redesign(store, note="A stage at the back"):
        return store.redesign(context, own, "loc:inn", world_id=None, campaign_id=campaign_id, instructions=note,
                              shown=shown)

    first = _do(database, redesign)
    assert first is not None and _do(database, redesign) is None  # one redesign at a time
    rows = _do(database, lambda store: store.designs(context, [world, own]))
    assert rows[(world, "loc:inn")]["design"] == shown  # the world's design is never touched
    assert rows[(own, "loc:inn")]["status"] == "pending" and rows[(own, "loc:inn")]["instructions"] == "A stage at the back"
    # A redesign that fails leaves the design shown before it, with nothing to undo.
    assert _do(database, lambda store: store.finish(context, own, "loc:inn", design=None, claim=first, error="bad"))
    row = _do(database, lambda store: store.designs(context, [own]))[(own, "loc:inn")]
    assert (row["status"], row["design"], row["undoable"], row["error"]) == ("ready", shown, False, "bad")
    assert _do(database, lambda store: store.undo(context, own, "loc:inn")) is False

    second = _do(database, redesign)
    new = {"front": {"label": "Stage hall"}}
    assert _do(database, lambda store: store.finish(context, own, "loc:inn", design=new, claim=second, model="m"))
    row = _do(database, lambda store: store.designs(context, [own]))[(own, "loc:inn")]
    assert (row["status"], row["design"], row["undoable"]) == ("ready", new, True)
    assert _do(database, lambda store: store.undo(context, own, "loc:inn")) is True
    row = _do(database, lambda store: store.designs(context, [own]))[(own, "loc:inn")]
    assert (row["design"], row["undoable"], row["instructions"]) == (shown, False, "")
    # Its tries are spent at once: a failed redesign is never tried again by itself.
    assert _do(database, lambda store: store.claim(context, own, "loc:inn", world_id=None, campaign_id=campaign_id)) is None


@pytest.mark.postgres
@requires_postgres
def test_an_authors_redesign_changes_the_worlds_design_and_may_be_undone(designs_store):
    database, context, world_id = designs_store
    world = f"world:{world_id}"
    shown = {"front": {"label": "Nave"}}
    held = _do(database, lambda store: store.claim(context, world, "loc:shrine", world_id=world_id, campaign_id=None))
    _do(database, lambda store: store.finish(context, world, "loc:shrine", design=shown, claim=held))
    claim = _do(database, lambda store: store.redesign(context, world, "loc:shrine", world_id=world_id, campaign_id=None,
                                                       instructions="An altar of salt", shown=shown))
    assert claim is not None
    new = {"front": {"label": "Salt chapel"}}
    assert _do(database, lambda store: store.finish(context, world, "loc:shrine", design=new, claim=claim, model="m"))
    row = _do(database, lambda store: store.designs(context, [world]))[(world, "loc:shrine")]
    assert (row["design"], row["undoable"], row["instructions"]) == (new, True, "An altar of salt")
    assert _do(database, lambda store: store.undo(context, world, "loc:shrine")) is True
    assert _do(database, lambda store: store.designs(context, [world]))[(world, "loc:shrine")]["design"] == shown


@pytest.mark.postgres
@requires_postgres
def test_undoing_a_redesign_keeps_the_note_of_the_rooms_it_was_asked_for_with(designs_store, campaign_id):
    """So a room the hero had built isn't drawn in again after they undid it (building-and-places.md, 9.1)."""
    database, context, _ = designs_store
    own = f"campaign:{campaign_id}"
    shown = {"front": {"label": "Front room"}}
    held = _do(database, lambda store: store.claim(context, own, "loc:house", world_id=None, campaign_id=campaign_id,
                                                   instructions="[rooms: stable]"))
    _do(database, lambda store: store.finish(context, own, "loc:house", design=shown, claim=held))
    row = _do(database, lambda store: store.designs(context, [own]))[(own, "loc:house")]
    assert row["instructions"] == "[rooms: stable]"
    note = "Built onto it since: a forge. [rooms: forge, stable]"
    claim = _do(database, lambda store: store.redesign(context, own, "loc:house", world_id=None, campaign_id=campaign_id,
                                                       instructions=note, shown=shown))
    _do(database, lambda store: store.finish(context, own, "loc:house", design={"front": {"label": "Forge"}}, claim=claim))
    assert _do(database, lambda store: store.undo(context, own, "loc:house")) is True
    row = _do(database, lambda store: store.designs(context, [own]))[(own, "loc:house")]
    assert (row["design"], row["instructions"]) == (shown, "[rooms: forge, stable]")
