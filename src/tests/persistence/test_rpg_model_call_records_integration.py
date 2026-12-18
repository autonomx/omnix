"""The prompt inspector's records (takes-inspector-pacing-settings.md, part 2; migration 0232): nothing kept while the
switch is off, the bounds kept by the insert with no job run, a job's call tied to the turn it followed, one
workspace's records unseen by another, and gone with their turns at compaction."""
from __future__ import annotations

import copy
import os
from dataclasses import replace
from uuid import uuid4

import pytest

from app.apps.rpg import declarations
from app.apps.rpg.foundation.persistence import rpg_model_call_repository as repository
from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.persistence.migrations import apply_migrations
from app.persistence.tenant_scope import system_scope
from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import pop_tenant, push_tenant

pytestmark = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


@pytest.fixture()
def database():
    database = PostgresDatabase(DatabaseSettings(
        url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=3, connect_timeout_seconds=10,
        statement_timeout_ms=30_000, application_name="omnix-rpg-model-calls"))
    try:
        apply_migrations(database)
        yield database
    finally:
        database.close()


@pytest.fixture()
def tenant(database):
    local = ensure_local_identity(database)
    workspace = f"workspace:prompts-{uuid4().hex[:8]}"
    with system_scope("identity.provision"), database.transaction() as connection:
        connection.execute("INSERT INTO omnix_workspaces (id, name, created_by) VALUES (%s, %s, %s)",
                           (workspace, "Prompts", local.user_id))
    context = replace(local, workspace_id=workspace, membership_id=f"membership:{workspace}")
    token = push_tenant(context)
    try:
        yield context
    finally:
        pop_tenant(token)


def _state(campaign_id: str, revision: int) -> dict:
    return {"manifest": {"session_id": campaign_id, "title": "Prompts", "turn_count": revision},
            "state": {"player": {"level": 1}}, "runtime_state": {"state_revision": revision},
            "simulation_state": {"rng_seed": 5}}


def _campaign(database, context, turns: int = 0) -> str:
    campaign_id = f"campaign:prompts-{uuid4().hex}"
    with unit_of_work(database) as work:
        work.rpg.create_campaign(context, campaign_id=campaign_id, title="Prompts", state=_state(campaign_id, 0),
                                 engine_version="test", schema_version="test", seed="5")
        work.commit()
    for revision in range(1, turns + 1):
        _turn(database, context, campaign_id, revision)
    return campaign_id


def _turn(database, context, campaign_id: str, revision: int) -> None:
    with unit_of_work(database) as work:
        work.rpg.commit_turn(
            context, campaign_id=campaign_id, turn_id=f"turn:{campaign_id}:{revision}",
            submission_id=f"submit:{revision}", interaction_id=f"interaction:{campaign_id}:{revision}",
            expected_revision=revision - 1, command={"text": "look"}, next_state=copy.deepcopy(_state(campaign_id, revision)),
            canonical_effects={}, interaction_event={"sequence": revision, "interaction_id": f"interaction:{revision}"},
            compact_response={"ok": True}, engine_version="test", schema_version="test")
        work.commit()


def _record(campaign_id: str | None, **fields) -> dict:
    return {"kind": "intent", "request": {"messages": [{"role": "user", "content": "look"}]},
            "parts": [{"label": "whole"}], "result": {"content": "{}"}, "outcome": {"outcome": "accepted"},
            "campaign_id": campaign_id, **fields}


def _insert(database, context, record: dict) -> int | None:
    with unit_of_work(database) as work:
        kept = work.rpg_model_calls.insert(context, record)
        work.commit()
    return kept


def _switch(database, context, enabled: bool = True) -> None:
    with unit_of_work(database) as work:
        work.rpg_model_calls.switch(context, enabled)
        work.commit()


def _turns(database, context, campaign_id: str) -> list[str]:
    with unit_of_work(database) as work:
        return [turn["turn_id"] for turn in work.rpg_model_calls.turns(context, campaign_id)]


def _rows(database, context) -> int:
    with unit_of_work(database) as work:
        return int(work.connection.execute("SELECT count(*) FROM omnix_rpg_model_call_records WHERE workspace_id = %s",
                                           (context.workspace_id,)).fetchone()[0])


def test_nothing_is_kept_while_the_switch_is_off(database, tenant) -> None:
    campaign_id = _campaign(database, tenant, turns=1)
    assert _insert(database, tenant, _record(campaign_id)) is None
    _switch(database, tenant)
    assert _insert(database, tenant, _record(campaign_id)) is not None
    _switch(database, tenant, False)
    assert _insert(database, tenant, _record(campaign_id)) is None
    assert _rows(database, tenant) == 1


def test_a_call_belongs_to_its_turn_or_to_the_one_it_followed(database, tenant) -> None:
    campaign_id = _campaign(database, tenant, turns=3)
    _switch(database, tenant)
    _insert(database, tenant, _record(campaign_id, turn_id="interaction:3", revision=3))
    _insert(database, tenant, _record(campaign_id, kind="gm_direction", revision=2))  # a job of revision 2
    _insert(database, tenant, _record(campaign_id, kind="gm_question"))  # the latest turn
    _insert(database, tenant, _record(None, kind="forge"))  # outside play
    _insert(database, tenant, _record("campaign:never-stored", kind="forge"))
    with unit_of_work(database) as work:
        turns = work.rpg_model_calls.turns(tenant, campaign_id)
        calls = work.rpg_model_calls.calls(tenant, campaign_id, "interaction:3")
    assert [(turn["turn_id"], [call["kind"] for call in turn["calls"]]) for turn in turns] == [
        ("interaction:3", ["intent", "gm_question"]), ("interaction:2", ["gm_direction"])]
    assert calls[0]["request"]["messages"][0]["content"] == "look" and calls[0]["outcome"] == {"outcome": "accepted"}
    assert _rows(database, tenant) == 5


def test_the_insert_keeps_the_last_turns_the_last_days_and_the_workspaces_most(database, tenant, monkeypatch) -> None:
    monkeypatch.setattr(repository, "KEEPS_TURNS", 3)
    campaign_id = _campaign(database, tenant)
    _switch(database, tenant)
    for revision in range(1, 6):
        _turn(database, tenant, campaign_id, revision)
        _insert(database, tenant, _record(campaign_id, turn_id=f"interaction:{revision}", revision=revision))
    assert _turns(database, tenant, campaign_id) == ["interaction:5", "interaction:4", "interaction:3"]

    with system_scope("retention"), database.transaction() as connection:
        connection.execute("UPDATE omnix_rpg_model_call_records SET created_at = created_at - interval '8 days'"
                           " WHERE workspace_id = %s AND turn_id = 'interaction:4'", (tenant.workspace_id,))
    _insert(database, tenant, _record(campaign_id, turn_id="interaction:5", revision=5))
    assert _turns(database, tenant, campaign_id) == ["interaction:5", "interaction:3"]

    monkeypatch.setattr(repository, "KEEPS_ROWS", 2)
    _insert(database, tenant, _record(None))
    assert _rows(database, tenant) == 2


def test_the_sweep_takes_what_a_campaign_no_longer_played_left(database, tenant) -> None:
    campaign_id = _campaign(database, tenant, turns=1)
    _switch(database, tenant)
    _insert(database, tenant, _record(campaign_id))
    with system_scope("retention"), database.transaction() as connection:
        connection.execute("UPDATE omnix_rpg_model_call_records SET created_at = created_at - interval '8 days'"
                           " WHERE workspace_id = %s", (tenant.workspace_id,))
        assert declarations._delete_model_call_records(connection, 7, 100) >= 1
    assert _rows(database, tenant) == 0


def test_one_workspaces_records_are_not_anothers(database, tenant) -> None:
    campaign_id = _campaign(database, tenant, turns=1)
    _switch(database, tenant)
    _insert(database, tenant, _record(campaign_id))
    token = push_tenant(ensure_local_identity(database))
    try:
        with unit_of_work(database) as work:
            seen = work.connection.execute("SELECT count(*) FROM omnix_rpg_model_call_records WHERE campaign_id = %s",
                                           (campaign_id,)).fetchone()[0]
        superuser = _bypasses_rls(database)
    finally:
        pop_tenant(token)
    assert seen == 0 or superuser  # the policy; the test role may be a superuser, whom no policy binds


def _bypasses_rls(database) -> bool:
    with database.transaction() as connection:
        row = connection.execute("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user").fetchone()
    return bool(row[0])


def test_compaction_takes_the_records_with_their_turns(database, tenant, monkeypatch) -> None:
    monkeypatch.setattr(declarations, "COMPACTION_KEEPS_REVISIONS", 2)
    monkeypatch.setattr(declarations, "COMPACT_CAMPAIGNS_ABOVE_REVISIONS", 4)
    campaign_id = _campaign(database, tenant, turns=6)
    _switch(database, tenant)
    for revision in range(1, 7):
        _insert(database, tenant, _record(campaign_id, turn_id=f"interaction:{revision}", revision=revision))
    with unit_of_work(database) as work:
        work.rpg.keep_snapshot(tenant, campaign_id=campaign_id, revision=3, state=_state(campaign_id, 3),
                               engine_version="test", schema_version="test")
        work.commit()
    with system_scope("retention"), database.transaction() as connection:
        declarations._compact_long_campaigns(connection, 0, 1000)
    assert _turns(database, tenant, campaign_id) == ["interaction:6", "interaction:5", "interaction:4"]


def _routes() -> dict:
    from types import SimpleNamespace

    from fastapi import APIRouter

    from app.apps.rpg.edge.api.feature_routes.rpg_model_call_routes import register_rpg_model_call_routes

    router = APIRouter()
    register_rpg_model_call_routes(router, SimpleNamespace())
    return {route.name: route.endpoint for route in router.routes}


def test_a_turns_calls_are_kept_once_it_commits_and_every_view_is_audited(database, tenant, monkeypatch) -> None:
    from app.apps.rpg.edge.api.feature_routes.rpg_model_call_routes import RpgPromptInspectorBody
    from app.apps.rpg.foundation import model_records, prompt_inspector
    from app.persistence.audit import PostgresAuditSink
    from app.security.audit import audit_sink, install_audit_sink

    campaign_id = _campaign(database, tenant, turns=1)
    routes = _routes()

    def call(kind: str) -> None:
        with model_records.model_call(kind):
            call = model_records.begin("chat", ([{"role": "user", "content": f"the {kind} prompt"}],), {}, provider=None)
            model_records.finish(call, result="words")
            model_records.attach_outcome("accepted")

    before = audit_sink()
    install_audit_sink(PostgresAuditSink(database))
    monkeypatch.setattr(model_records, "_SINKS", [])  # another test of this process may have installed it for good
    model_records.add_sink(prompt_inspector._sink)
    try:
        assert routes["rpg_prompt_inspector"]() == {"ok": True, "enabled": False, "operator": True}
        with model_records.recording_turn(campaign_id):
            call("while_off")
        assert prompt_inspector.flush() and _rows(database, tenant) == 0

        routes["rpg_switch_prompt_inspector"](RpgPromptInspectorBody(enabled=True))
        with model_records.recording_turn(campaign_id):
            call("intent")
            assert prompt_inspector.flush() and _rows(database, tenant) == 0  # it waits for the turn's id
            _turn(database, tenant, campaign_id, 2)
            model_records.settle_turn("interaction:2", 2)
            call("narrator")
        with model_records.recording_turn(campaign_id):
            call("refused_turn")  # nothing committed: it follows the latest turn
        assert prompt_inspector.flush()

        listed = routes["rpg_model_call_turns"](campaign_id)["turns"]
        assert [(turn["turn_id"], [row["kind"] for row in turn["calls"]]) for turn in listed] == [
            ("interaction:2", ["intent", "narrator", "refused_turn"])]
        early = _campaign(database, tenant, turns=0)
        with model_records.recording_scope(campaign_id=early):
            call("area")  # a launch's job, before there is a turn to follow
        assert prompt_inspector.flush()
        [first] = routes["rpg_model_call_turns"](early)["turns"]
        assert (first["turn_id"], first["revision"]) == ("before-the-first-turn", None)
        assert [row["kind"] for row in routes["rpg_turn_model_calls"](early, first["turn_id"])["calls"]] == ["area"]
        calls = routes["rpg_turn_model_calls"](campaign_id, "interaction:2")["calls"]
        assert calls[0]["request"]["messages"] == [{"role": "user", "content": "the intent prompt"}]

        routes["rpg_switch_prompt_inspector"](RpgPromptInspectorBody(enabled=False))
        call("off_again")
        assert prompt_inspector.flush() and _rows(database, tenant) == 4
    finally:
        model_records.remove_sink(prompt_inspector._sink)
        install_audit_sink(before)
    with system_scope("audit.write"), database.transaction() as connection:
        audited = connection.execute("SELECT action, aggregate_id, payload->>'turn_id' FROM omnix_audit_events"
                                     " WHERE workspace_id = %s AND action LIKE 'rpg.prompts.%%' ORDER BY id",
                                     (tenant.workspace_id,)).fetchall()
    assert [tuple(row) for row in audited] == [
        ("rpg.prompts.switch", tenant.workspace_id, None), ("rpg.prompts.view", campaign_id, ""),
        ("rpg.prompts.view", early, ""), ("rpg.prompts.view", early, "before-the-first-turn"),
        ("rpg.prompts.view", campaign_id, "interaction:2"), ("rpg.prompts.switch", tenant.workspace_id, None)]
