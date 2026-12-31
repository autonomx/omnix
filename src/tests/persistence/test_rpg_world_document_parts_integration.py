"""Published worlds stored in shared parts (after-hollowmere-plan.md, section 6; migration 0254): what is read back, what is
written for a small change, what another workspace sees, and that nothing is lost with a delete, the move and the sweep
beside a publication."""
from __future__ import annotations

import copy
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.apps.rpg.declarations import _delete_world_document_parts
from app.apps.rpg.foundation.persistence import world_documents
from app.apps.rpg.foundation.persistence.document_parts import loads_ordered
from app.apps.rpg.foundation.safe_values import canonical_json
from app.apps.rpg.genesis.worlds.store_worlds_in_parts import move_worlds
from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.persistence.tenant_scope import system_scope
from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import pop_tenant, push_tenant, tenant_context

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.xdist_group("retention"),  # the sweep and the move look at every workspace
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"),
                       reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests"),
]


@pytest.fixture()
def database():
    database = PostgresDatabase(DatabaseSettings(
        url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=6, connect_timeout_seconds=10,
        statement_timeout_ms=30_000, application_name="omnix-rpg-world-parts"))
    ensure_local_identity(database)
    try:
        yield database
    finally:
        database.close()


@pytest.fixture()
def workspaces(database):
    """Two workspaces of their own, so what other tests left doesn't count here."""
    suffix = uuid4().hex[:10]
    contexts = [tenant_context(user_id=f"user:parts-{suffix}", workspace_id=f"workspace:parts-{name}-{suffix}",
                               membership_id=f"member:{name}", roles=("system",)) for name in ("a", "b")]
    with system_scope("identity.provision"), database.transaction() as connection:
        connection.execute("INSERT INTO omnix_users (id, display_name) VALUES (%s, 'parts')", (contexts[0].user_id,))
        for context in contexts:
            connection.execute("INSERT INTO omnix_workspaces (id, name, created_by) VALUES (%s, %s, %s)",
                               (context.workspace_id, context.workspace_id, context.user_id))
    return contexts


class _As:
    def __init__(self, context):
        self.context = context

    def __enter__(self):
        self.token = push_tenant(self.context)

    def __exit__(self, *_):
        pop_tenant(self.token)


def _facts(name: str) -> list[dict]:
    return [{"id": f"fact:{name}:{index}", "text": f"{name} {index}: the ferry stops at dusk", "z": 1, "a": 2} for index in range(300)]


def _document(name: str) -> dict:
    return {"title": name, "canon": {"facts": _facts("shared"), "generation_provenance": _facts("drafts"), "summary": "s",
                                     "indexes": {"words": _facts("words"), "b": {}, "aa": 1}},
            "topology": {"open": []}, "provenance": {"progressive_materialization": {"location_id": f"location:{name}"}}}


def _release(name: str) -> dict:
    return {"indexes": {"words": _facts("words"), "bubble": {"name": name}}, "certification": {"launch_ready": name == "ready"}}


def _world(database, context, world_id: str) -> None:
    with _As(context), unit_of_work(database) as work:
        work.world_scenarios.create_world(context, world_id=world_id, title="Parts")
        work.commit()


def _publish(database, context, world_id: str, revision: int, document: dict, release: dict) -> None:
    with _As(context), unit_of_work(database) as work:
        work.world_scenarios.publish_world_revision(context, world_id=world_id, document=document,
                                                    content_hash=uuid4().hex, expected_revision=revision - 1)
        work.world_scenarios.publish_world_release(context, world_id=world_id, world_revision=revision, document=release,
                                                   release_hash=uuid4().hex)
        work.commit()


def _store_whole(database, context, world_id: str, revision: int, document: dict, release: dict) -> None:
    """Rows as every version before migration 0254 wrote them."""
    with _As(context), database.transaction() as connection:
        connection.execute(
            "INSERT INTO omnix_rpg_world_revisions (workspace_id, world_id, revision, document_jsonb, content_hash) "
            "VALUES (%s, %s, %s, %s::jsonb, %s)", (context.workspace_id, world_id, revision, canonical_json(document), uuid4().hex))
        connection.execute(
            "INSERT INTO omnix_rpg_world_releases (workspace_id, world_id, world_revision, release, document_jsonb, release_hash) "
            "VALUES (%s, %s, %s, 1, %s::jsonb, %s)", (context.workspace_id, world_id, revision, canonical_json(release), uuid4().hex))


def _read(database, context, name: str, *arguments, **options):
    with _As(context), database.transaction() as connection:
        return getattr(world_documents, name)(connection, context.workspace_id, *arguments, **options)


def _parts(database, context) -> set[str]:
    with _As(context), database.transaction() as connection:
        return {str(row[0]) for row in connection.execute(
            "SELECT part_hash FROM omnix_rpg_world_document_parts WHERE workspace_id = %s", (context.workspace_id,)).fetchall()}


def _delete_revision(database, context, world_id: str, revision: int) -> None:
    with _As(context), database.transaction() as connection:
        for table, number in (("omnix_rpg_world_releases", "world_revision"), ("omnix_rpg_world_revisions", "revision")):
            connection.execute(f"DELETE FROM {table} WHERE workspace_id = %s AND world_id = %s AND {number} = %s",
                               (context.workspace_id, world_id, revision))


def _sweep(database, batch_size: int = 5000) -> int:
    with system_scope("retention"), database.transaction() as connection:
        return _delete_world_document_parts(connection, 1, batch_size)


def _age(database, context) -> None:
    with _As(context), database.transaction() as connection:
        connection.execute("UPDATE omnix_rpg_world_document_parts SET created_at = created_at - INTERVAL '3 days' "
                           "WHERE workspace_id = %s", (context.workspace_id,))


def _same(found: dict, document: dict) -> None:
    """The document with its keys in the order JSONB gives a whole one."""
    assert json.dumps(found) == json.dumps(loads_ordered(canonical_json(document)))


@pytest.mark.parametrize("stored", ["in parts", "whole", "moved"])
def test_every_reader_gives_the_document_that_was_published(database, workspaces, stored) -> None:
    context, _ = workspaces
    world = "world:read"
    _world(database, context, world)
    documents = [(_document("first"), _release("ready")), (_document("second"), _release("second"))]
    for number, (document, release) in enumerate(documents, start=1):
        (_publish if stored == "in parts" else _store_whole)(database, context, world, number, document, release)
    if stored == "moved":
        with _As(context), database.transaction() as connection:
            for row in world_documents.stored_whole(connection, context.workspace_id):
                assert world_documents.store_in_parts(connection, context.workspace_id, *row)
    assert bool(_parts(database, context)) is (stored != "whole")

    first, second = documents
    _same(_read(database, context, "read_revision", world, 1)["document"], first[0])
    _same(_read(database, context, "read_revision", world)["document"], second[0])
    _same(_read(database, context, "read_release", world, 1, 1)["document"], first[1])
    _same(_read(database, context, "read_release", world, 2)["document"], second[1])
    made = _read(database, context, "read_revision_made_from", world, "progressive_materialization",
                 {"location_id": "location:first"})
    assert made["revision"] == 1
    _same(made["document"], first[0])
    for name, position in (("read_revisions", 0), ("read_releases", 1)):
        rows = _read(database, context, name, world)
        for row, documents_ in zip(rows, documents, strict=True):
            _same(row["document"], documents_[position])
        assert _read(database, context, name, world, newest_first=True, limit=1)[0]["document"] == second[position]
    assert _read(database, context, "has_launch_ready_release", world)
    played = _read(database, context, "read_revision", world, 1, for_play=True)["document"]
    expected = copy.deepcopy(first[0])
    del expected["canon"]["generation_provenance"]
    _same(played, expected)
    assert _read(database, context, "read_revision", world, 9) is None and _read(database, context, "read_release", world, 9) is None


def test_an_editors_page_reads_the_newest_documents_alone(database, workspaces) -> None:
    """After the thirty days of Hollowmere: the editor asks for a world's sections every few seconds, and each answer read
    every revision and release whole (ten seconds of work for 17 of them)."""
    context, _ = workspaces
    world = "world:page"
    _world(database, context, world)
    with _As(context), unit_of_work(database) as work:
        assert work.world_library.list_world_revisions(context, world, newest_only=True) == []
        assert work.world_library.list_world_releases(context, world, newest_only=True) == []
        work.rollback()
    for number, name in enumerate(("first", "second"), start=1):
        _publish(database, context, world, number, _document(name), _release("ready"))
    with _As(context), unit_of_work(database) as work:
        for listed in (work.world_library.list_world_revisions, work.world_library.list_world_releases):
            whole = listed(context, world)
            assert len(whole) == 2
            older = {key: value for key, value in whole[1].items() if key != "document"}
            assert listed(context, world, newest_only=True) == [whole[0], older]
        work.rollback()


def test_a_small_change_writes_no_large_part_again_and_worlds_share_theirs(database, workspaces) -> None:
    context, other = workspaces
    for world in ("world:one", "world:two"):
        _world(database, context, world)
    _publish(database, context, "world:one", 1, _document("one"), _release("one"))
    before = _parts(database, context)
    assert len(before) == 3  # facts, drafts, and the words the revision and its release both have
    _publish(database, context, "world:one", 2, {**_document("one"), "topology": {"open": ["location:mill"]}}, _release("more"))
    _publish(database, context, "world:two", 1, _document("two"), _release("two"))
    assert _parts(database, context) == before
    assert _parts(database, other) == set()

    # Another workspace with the same world has parts of its own, and finds none of the first one's.
    _world(database, other, "world:one")
    assert _read(database, other, "read_revision", "world:one") is None
    _publish(database, other, "world:one", 1, _document("one"), _release("one"))
    assert _parts(database, other) == before
    _delete_revision(database, other, "world:one", 1)
    _age(database, other)
    _sweep(database)
    assert _parts(database, other) == set() and _parts(database, context) == before
    _same(_read(database, context, "read_revision", "world:one", 1)["document"], _document("one"))


def test_a_document_with_a_part_missing_is_refused_not_returned_in_pieces(database, workspaces) -> None:
    context, _ = workspaces
    _world(database, context, "world:torn")
    _publish(database, context, "world:torn", 1, _document("torn"), _release("torn"))
    with _As(context), database.transaction() as connection:
        connection.execute("DELETE FROM omnix_rpg_world_document_links WHERE workspace_id = %s AND path = '/canon/facts'",
                           (context.workspace_id,))
    with pytest.raises(world_documents.WorldDocumentIncomplete):
        _read(database, context, "read_revision", "world:torn", 1)


def test_the_sweep_takes_only_old_parts_nobody_links_and_never_beside_a_writer(database, workspaces) -> None:
    context, other = workspaces
    for one in workspaces:
        _world(database, one, "world:swept")
        _publish(database, one, "world:swept", 1, _document("one"), _release("one"))
        _publish(database, one, "world:swept", 2, {**_document("one"), "adventure_seeds": _facts(one.workspace_id)}, _release("two"))
    kept = _read(database, context, "read_revision", "world:swept", 1)
    for one in workspaces:
        _delete_revision(database, one, "world:swept", 2)
    _sweep(database)
    assert len(_parts(database, context)) == 4  # too young to go
    for one in workspaces:
        _age(database, one)

    with _As(context), unit_of_work(database) as writer:
        writer.connection.execute("SELECT pg_advisory_xact_lock_shared(hashtextextended(%s, 0))",
                                  (world_documents.parts_lock_key(context.workspace_id),))
        _sweep(database)
        assert len(_parts(database, context)) == 4 and len(_parts(database, other)) == 3  # it left the busy one, and went on
        writer.rollback()
    assert _sweep(database, batch_size=1) == 1  # a full batch: the worker asks again
    assert _sweep(database, batch_size=1) == 0
    assert len(_parts(database, context)) == 3
    assert _read(database, context, "read_revision", "world:swept", 1) == kept


def test_the_retention_job_has_the_sweeps_policy(database) -> None:
    from app.persistence.retention import RetentionWorker, handler_for

    policy = next(one for one in RetentionWorker(database).policies() if one.record_type == "rpg_world_document_parts")
    assert policy.retention_days == 1 and not policy.maintenance_only
    assert handler_for(policy.record_type) is _delete_world_document_parts


def test_the_move_can_run_again_and_goes_on_after_a_row_that_fails(database, workspaces, monkeypatch) -> None:
    context, other = workspaces
    for one in workspaces:
        _world(database, one, "world:old")
        _store_whole(database, one, "world:old", 1, _document("old"), _release("old"))
        _store_whole(database, one, "world:old", 2, _document("older"), _release("older"))
    before = {one.workspace_id: (_read(database, one, "read_revisions", "world:old"), _read(database, one, "read_releases", "world:old"))
              for one in workspaces}
    assert move_worlds(database, count_only=True)["stored_whole"] >= 8
    assert _parts(database, context) == set()

    right = world_documents.read_release

    def read_differently(connection, workspace_id, world_id, world_revision, release=None):
        row = right(connection, workspace_id, world_id, world_revision, release)
        return {**row, "document": {}} if workspace_id == other.workspace_id and world_revision == 1 else row

    monkeypatch.setattr(world_documents, "read_release", read_differently)
    report = move_worlds(database)
    monkeypatch.undo()
    assert report["failed"] == [{"workspace_id": other.workspace_id, "document": "world:old:1:1", "error": "WorldDocumentIncomplete"}]
    with _As(other), database.transaction() as connection:
        assert world_documents.stored_whole(connection, other.workspace_id) == [("world:old", 1, 1)]
    again = move_worlds(database)
    assert (again["stored_whole"], again["moved"], again["failed"]) == (1, 1, [])
    assert move_worlds(database)["stored_whole"] == 0
    for one in workspaces:
        rows = (_read(database, one, "read_revisions", "world:old"), _read(database, one, "read_releases", "world:old"))
        assert json.dumps(rows) == json.dumps(before[one.workspace_id])


def test_nothing_is_lost_with_a_delete_the_move_and_the_sweep_beside_publications(database, workspaces) -> None:
    """Two worlds with the same parts, one published over and over while the other comes and goes, old rows are moved and
    the sweep runs all the time on parts that are old at once."""
    context, _ = workspaces
    for world in ("world:grows", "world:comes-and-goes", "world:old"):
        _world(database, context, world)
    for number in range(1, 9):
        _store_whole(database, context, "world:old", number, _document(f"old {number}"), _release(f"old {number}"))
    rounds, stop = 12, threading.Event()

    def grow() -> None:
        for number in range(1, rounds + 1):
            _publish(database, context, "world:grows", number, {**_document("same"), "number": number}, _release("same"))

    def come_and_go() -> None:
        for _ in range(rounds):
            _publish(database, context, "world:comes-and-goes", 1, _document("same"), _release("same"))
            _delete_revision(database, context, "world:comes-and-goes", 1)

    def move() -> None:
        with _As(context), database.transaction() as connection:
            rows = world_documents.stored_whole(connection, context.workspace_id)
        for row in rows:
            with _As(context), database.transaction() as connection:
                world_documents.store_in_parts(connection, context.workspace_id, *row)

    def sweep() -> int:
        swept = 0
        while not stop.is_set():
            with system_scope("retention"), database.transaction() as connection:
                # Every part old enough at once: only the links and the lock protect them.
                connection.execute("UPDATE omnix_rpg_world_document_parts SET created_at = created_at - INTERVAL '3 days' "
                                   "WHERE workspace_id = %s AND created_at > CURRENT_TIMESTAMP - INTERVAL '2 days' "
                                   "AND pg_try_advisory_xact_lock(hashtextextended(%s, 0))",
                                   (context.workspace_id, world_documents.parts_lock_key(context.workspace_id)))
                swept += _delete_world_document_parts(connection, 1, 5000)
            time.sleep(0.002)
        return swept

    with ThreadPoolExecutor(max_workers=4) as pool:
        sweeping = pool.submit(sweep)
        try:
            for one in [pool.submit(work) for work in (grow, come_and_go, move)]:
                one.result(timeout=90)
        finally:
            stop.set()
        sweeping.result(timeout=30)

    grown = _read(database, context, "read_revisions", "world:grows")
    assert [row["document"] for row in grown] == [{**_document("same"), "number": number} for number in range(1, rounds + 1)]
    assert len(_read(database, context, "read_releases", "world:grows")) == rounds
    old = _read(database, context, "read_revisions", "world:old")
    assert [row["document"] for row in old] == [_document(f"old {number}") for number in range(1, 9)]
    with _As(context), database.transaction() as connection:
        assert world_documents.stored_whole(connection, context.workspace_id) == []
