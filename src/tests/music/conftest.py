"""A workspace in PostgreSQL with the fake music engine, and a hand-turned worker."""
from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.jobs.handlers import registry_from_features
from app.jobs.models import ClaimJobRequest, JobRecord, ResourceClass
from app.platform.music.fake_engine import FakeEngine


class Studio:
    """What a test needs: the workspace, the engine, and a worker that runs one job when told to."""

    def __init__(self, database: Any, context: Any, engine: FakeEngine) -> None:
        from app.platform.music.feature import FEATURE

        self.database, self.context, self.engine = database, context, engine
        self.keeps_workspace = False
        self.registry = registry_from_features((FEATURE,))

    @property
    def where(self) -> tuple[Any, Any]:
        return self.database, self.context

    def work(self, *, cancellation: Any = None, held: str = "") -> JobRecord | None:
        """Run the next job, waiting ones included, except the one that is ``held``."""
        from app.composition.worker_runtime.durable_feature_worker import (
            _LeaseBoundJobStore,
            execute_durable_feature_job,
        )
        from app.jobs.store import default_job_store

        with self.database.transaction() as connection:
            connection.execute("UPDATE omnix_jobs SET available_at = clock_timestamp() + "
                               "CASE WHEN id = %s THEN INTERVAL '1 hour' ELSE INTERVAL '-1 second' END "
                               "WHERE workspace_id = %s AND status IN ('queued', 'retrying')",
                               (held, self.context.workspace_id))
        store = default_job_store()
        job = store.claim_next(ClaimJobRequest(
            worker_id="worker:music-test", lease_seconds=60,
            resource_classes=[ResourceClass.GPU_MUSIC, ResourceClass.GPU_LLM, ResourceClass.GPU_AUDIO,
                              ResourceClass.CPU],
        )).job
        if job is None:
            return None
        bound = _LeaseBoundJobStore(store, job)
        bound.mark_running(job.id)
        return execute_durable_feature_job(bound, job, self.registry, cancellation=cancellation)

    def work_all(self) -> int:
        count = 0
        while self.work() is not None:
            count += 1
            assert count < 50, "the jobs don't come to an end"
        return count


def end_waiting_music(database: Any) -> None:
    """Songs that other tests left waiting: a style that is being learnt steps aside for any workspace's song."""
    from app.persistence.tenant_scope import system_scope

    with system_scope("voice.swap"), database.transaction() as connection:
        connection.execute("UPDATE omnix_jobs SET status = 'canceled' WHERE resource_class = 'gpu:music' "
                           "AND status IN ('queued', 'waiting', 'retrying')")


@pytest.fixture
def studio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Studio]:
    if not os.environ.get("OMNIX_TEST_DATABASE_URL"):
        pytest.skip("PostgreSQL integration tests need OMNIX_TEST_DATABASE_URL")
    from app.persistence import blob_store
    from app.persistence import database as database_module
    from app.persistence.config import DatabaseSettings
    from app.persistence.database import PostgresDatabase
    from app.persistence.identity_service import (
        PostgresIdentityRepository,
        ensure_local_identity,
    )
    from app.persistence.job_store import PostgresJobStoreAdapter
    from app.persistence.shared_asset_store import production_asset_store
    from app.persistence.tenant_scope import system_scope
    from app.platform.music import engine_client, following
    from app.platform.music import exports as music_exports
    from app.platform.music import jobs as music_jobs
    from app.platform.music import routes as music_routes
    from app.platform.music import style_jobs as music_style_jobs
    from app.platform.music import words_jobs as music_words_jobs
    from app.runtime.tenant_context import pop_tenant, push_tenant

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path / "resources"))
    monkeypatch.setenv("OMNIX_MUSIC_ENGINE", "fake")
    monkeypatch.setattr(following, "POLL_SECONDS", 0.01)
    monkeypatch.setattr(following, "CHECK_SECONDS", 0.0)
    engine = FakeEngine(tmp_path / "engine")
    monkeypatch.setattr(engine_client, "engine_factory", lambda: engine)
    blob_store.reset_default_blob_store_for_tests()
    production_asset_store.cache_clear()
    database = PostgresDatabase(DatabaseSettings(url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_max=6))
    ensure_local_identity(database)
    end_waiting_music(database)
    seed = PostgresJobStoreAdapter(database)
    workspace_id = f"workspace:music:{uuid.uuid4().hex}"
    with system_scope("identity.provision"), database.transaction() as connection:
        connection.execute("INSERT INTO omnix_workspaces (id, name, created_by) VALUES (%s, 'Music test', %s)",
                           (workspace_id, seed.context.user_id))
        connection.execute(
            "INSERT INTO omnix_workspace_memberships (id, workspace_id, user_id, roles) VALUES (%s, %s, %s, %s)",
            (f"membership:{uuid.uuid4().hex}", workspace_id, seed.context.user_id, ["owner", "admin", "member"]),
        )
        context = PostgresIdentityRepository(connection).load_context(user_id=seed.context.user_id,
                                                                      workspace_id=workspace_id)
    original = database_module.default_database
    monkeypatch.setattr(database_module, "default_database", lambda: database)
    monkeypatch.setattr(music_jobs, "default_database", lambda: database)
    monkeypatch.setattr(music_style_jobs, "default_database", lambda: database)
    monkeypatch.setattr(music_words_jobs, "default_database", lambda: database)
    monkeypatch.setattr(music_exports, "default_database", lambda: database)
    monkeypatch.setattr(music_routes, "default_database", lambda: database)
    from app.jobs.store import (
        install_default_job_store_factory,
        reset_default_job_store_factory_for_tests,
    )

    install_default_job_store_factory(lambda: PostgresJobStoreAdapter(database, context=context))
    token = push_tenant(context)
    held = Studio(database, context, engine)
    try:
        yield held
    finally:
        pop_tenant(token)
        reset_default_job_store_factory_for_tests()
        database_module.default_database = original
        blob_store.reset_default_blob_store_for_tests()
        production_asset_store.cache_clear()
        if not held.keeps_workspace:
            with system_scope("identity.provision"), database.transaction() as connection:
                connection.execute("DELETE FROM omnix_workspaces WHERE id = %s", (workspace_id,))
        database.close()
