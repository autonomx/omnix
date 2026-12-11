"""Designed creatures' portraits kept outside the campaign document (roadmap §7 Q-201, migration 0225)."""

from __future__ import annotations

import os
import uuid

import pytest

requires_postgres = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


@pytest.fixture
def portraits_store():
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
    campaign_id = f"rpg_portrait_{uuid.uuid4().hex[:8]}"
    with unit_of_work(database) as work:
        work.connection.execute(
            "INSERT INTO omnix_rpg_campaigns (id, workspace_id, owner_user_id, title, state_jsonb, state_hash,"
            " engine_version, schema_version, seed, summary_jsonb)"
            " VALUES (%s, %s, %s, 'Portrait test', '{}'::jsonb, %s, 'test', 'test', 'seed', '{}'::jsonb)",
            (campaign_id, context.workspace_id, context.user_id, "0" * 64))
        work.commit()
    try:
        yield database, context, campaign_id
    finally:
        with unit_of_work(database) as work:
            work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (campaign_id,))
            work.commit()
        pop_tenant(token)
        database.close()


def _do(database, action):
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        result = action(work.rpg_creature_portraits)
        work.commit()
    return result


def _age(database, context, scope, definition_id, column):
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        work.connection.execute(
            f"UPDATE omnix_rpg_creature_portraits SET {column} = {column} - interval '1 hour'"  # noqa: S608 - a fixed column
            " WHERE workspace_id = %s AND scope = %s AND definition_id = %s",
            (context.workspace_id, scope, definition_id))
        work.commit()


@requires_postgres
def test_a_portrait_is_claimed_once_finished_and_read_back(portraits_store) -> None:
    database, context, campaign_id = portraits_store
    scope = f"campaign:{campaign_id}"
    claim = _do(database, lambda repo: repo.claim(context, scope, "gm:c:hound", campaign_id=campaign_id))
    assert claim is not None
    assert _do(database, lambda repo: repo.claim(context, scope, "gm:c:hound", campaign_id=campaign_id)) is None
    assert _do(database, lambda repo: repo.portraits(context, scope))["gm:c:hound"]["waiting"] is True
    drawing = {"id": "portrait", "cells": [4, 4], "shapes": [{"type": "circle", "values": [2, 2, 1]}]}
    assert _do(database, lambda repo: repo.finish(context, scope, "gm:c:hound", portrait=drawing, claim=claim,
                                                  model="claude-sonnet-5-5"))
    row = _do(database, lambda repo: repo.portraits(context, scope))["gm:c:hound"]
    assert (row["status"], row["portrait"], row["model"]) == ("ready", drawing, "claude-sonnet-5-5")
    assert _do(database, lambda repo: repo.claim(context, scope, "gm:c:hound", campaign_id=campaign_id)) is None


@requires_postgres
def test_a_failure_is_tried_again_after_a_while_and_a_stale_claim_is_taken_over(portraits_store) -> None:
    database, context, campaign_id = portraits_store
    scope = f"campaign:{campaign_id}"
    claim = _do(database, lambda repo: repo.claim(context, scope, "gm:c:moth", campaign_id=campaign_id))
    assert _do(database, lambda repo: repo.finish(context, scope, "gm:c:moth", portrait=None, claim=claim,
                                                  error="too_few_shapes"))
    assert _do(database, lambda repo: repo.claim(context, scope, "gm:c:moth", campaign_id=campaign_id)) is None  # not yet due
    _age(database, context, scope, "gm:c:moth", "updated_at")
    second = _do(database, lambda repo: repo.claim(context, scope, "gm:c:moth", campaign_id=campaign_id))
    assert second is not None
    _age(database, context, scope, "gm:c:moth", "claimed_at")  # the process that claimed it stopped
    third = _do(database, lambda repo: repo.claim(context, scope, "gm:c:moth", campaign_id=campaign_id))
    assert third is not None and third != second
    assert not _do(database, lambda repo: repo.finish(context, scope, "gm:c:moth", portrait={}, claim=second))
    # A failure with no model to ask gives its try back.
    assert _do(database, lambda repo: repo.finish(context, scope, "gm:c:moth", portrait=None, claim=third,
                                                  error="no model", counted=False))
    assert _do(database, lambda repo: repo.portraits(context, scope))["gm:c:moth"]["attempts"] == 2
