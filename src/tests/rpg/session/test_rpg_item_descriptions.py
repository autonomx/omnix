"""Things' descriptions written once for the world, kept outside the campaign document (roadmap §7 Q-129,
migration 0220)."""

from __future__ import annotations

import os
import uuid

import pytest

requires_postgres = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


@pytest.fixture
def descriptions_store():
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
    world_id = f"world:item-test:{uuid.uuid4().hex[:8]}"
    with unit_of_work(database) as work:
        work.connection.execute("INSERT INTO omnix_rpg_worlds (workspace_id, id, title) VALUES (%s, %s, %s)",
                                (context.workspace_id, world_id, "Item test"))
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
        result = action(work.rpg_item_descriptions)
        work.commit()
    return result


def _age(database, context, world_id, column):
    """Move the world's rows' claim or last change an hour back, as if that long had passed."""
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        work.connection.execute(f"UPDATE omnix_rpg_world_item_descriptions SET {column} = {column} - interval '1 hour'"
                                " WHERE workspace_id = %s AND world_id = %s", (context.workspace_id, world_id))
        work.commit()


@pytest.mark.postgres
@requires_postgres
def test_a_thing_is_claimed_once_described_and_kept_by_its_own_details(descriptions_store):
    database, context, world_id = descriptions_store

    def claim(digest="d1"):
        return _do(database, lambda store: store.claim(context, world_id, "item:coldcase", digest))

    assert _do(database, lambda store: store.description(context, world_id, "item:coldcase", "d1")) is None
    held = claim()
    assert held is not None
    assert claim() is None  # held by the first claim
    assert _do(database, lambda store: store.description(context, world_id, "item:coldcase", "d1"))["waiting"] is True
    assert claim("d2") is not None  # the same id with other details is another thing
    assert _do(database, lambda store: store.finish(context, world_id, "item:coldcase", "d1", claim=held,
                                                    description="A case of frosted glass.", model="default")) is True
    row = _do(database, lambda store: store.description(context, world_id, "item:coldcase", "d1"))
    assert (row["status"], row["description"], row["waiting"]) == ("ready", "A case of frosted glass.", False)
    assert claim() is None  # described: never asked for again


@pytest.mark.postgres
@requires_postgres
def test_a_failure_is_tried_again_when_due_and_one_with_no_model_gives_its_try_back(descriptions_store):
    database, context, world_id = descriptions_store

    def claim():
        return _do(database, lambda store: store.claim(context, world_id, "item:knife", "d1"))

    def fail(held, counted=True):
        return _do(database, lambda store: store.finish(context, world_id, "item:knife", "d1", claim=held,
                                                        description=None, error="Timeout", counted=counted))

    held = claim()
    assert fail(held, counted=False) is True
    assert _do(database, lambda store: store.description(context, world_id, "item:knife", "d1"))["attempts"] == 0
    assert claim() is None  # a failure waits before its next try
    _age(database, context, world_id, "updated_at")
    for _ in range(3):
        held = claim()
        assert held is not None
        assert fail(held) is True
        _age(database, context, world_id, "updated_at")
    assert claim() is None  # out of tries
    row = _do(database, lambda store: store.description(context, world_id, "item:knife", "d1"))
    assert (row["status"], row["attempts"], row["waiting"]) == ("failed", 3, True)


@pytest.mark.postgres
@requires_postgres
def test_a_stale_claim_is_taken_again_and_the_old_one_finishes_nothing(descriptions_store):
    database, context, world_id = descriptions_store
    first = _do(database, lambda store: store.claim(context, world_id, "item:lamp", "d1"))
    _age(database, context, world_id, "claimed_at")
    second = _do(database, lambda store: store.claim(context, world_id, "item:lamp", "d1"))
    assert second is not None and second != first
    assert _do(database, lambda store: store.finish(context, world_id, "item:lamp", "d1", claim=first,
                                                    description="Old words.")) is False
    assert _do(database, lambda store: store.finish(context, world_id, "item:lamp", "d1", claim=second,
                                                    description="A brass lamp.")) is True
