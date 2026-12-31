from __future__ import annotations

import os
import socket
import subprocess
import sys
from dataclasses import replace
from typing import Any

import pytest

from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.persistence.migrations import apply_migrations
from app.persistence.unit_of_work import unit_of_work
from app.apps.rpg.genesis.forge.world_forge_profile_generation import (
    GENERIC_LAYOUT_SOURCE,
    HeuristicWorldLocalProfileGenerator,
)
from app.apps.rpg.genesis.worlds.contracts import WorldProjectCreate
from app.apps.rpg.genesis.worlds.generation_jobs import WORLD_TOPIC_RESOURCE_CLASS
from app.apps.rpg.genesis.worlds.generation_worker import (
    _process_gone,
    _recover_interrupted_jobs,
    _recover_worker_database_interruption,
    run_world_generation_worker_once,
)
from app.apps.rpg.genesis.worlds.postgres_service import create_world_project
from app.apps.rpg.genesis.worlds.profile_generation_jobs import (
    WORLD_PROFILE_JOB_TYPE,
    retry_world_profile_creation,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


def _database() -> PostgresDatabase:
    return PostgresDatabase(
        DatabaseSettings(
            url=os.environ["OMNIX_TEST_DATABASE_URL"],
            pool_min=1,
            pool_max=3,
            connect_timeout_seconds=10,
            statement_timeout_ms=30_000,
            application_name="omnix-world-profile-generation",
        )
    )


def _reset(database: PostgresDatabase) -> None:
    apply_migrations(database)
    with database.transaction() as connection:
        connection.execute(
            "TRUNCATE omnix_rpg_world_generation_runs, "
            "omnix_rpg_campaign_map_events, omnix_rpg_campaign_map_instances, "
            "omnix_rpg_map_definitions, omnix_rpg_campaign_world_bindings, "
            "omnix_rpg_scenario_revisions, omnix_rpg_scenarios, "
            "omnix_rpg_world_releases, omnix_rpg_world_revisions, "
            "omnix_rpg_world_topics, omnix_rpg_worlds, "
            "omnix_rpg_campaign_genesis_runs, omnix_rpg_narrative_responses, "
            "omnix_rpg_hermes_research, "
            "omnix_rpg_campaign_bible_revisions, omnix_rpg_campaign_bibles, "
            "omnix_rpg_participants, omnix_rpg_snapshots, omnix_rpg_interactions, "
            "omnix_rpg_turns, omnix_rpg_campaigns, omnix_job_attempts, "
            "omnix_job_events, omnix_jobs, omnix_outbox_events, omnix_audit_events, "
            "omnix_workspace_memberships, omnix_workspaces, omnix_users CASCADE"
        )
    ensure_local_identity(database)


def test_unknown_world_profile_is_generated_and_pinned_before_lore(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = _database()
    try:
        _reset(database)
        monkeypatch.setenv("RPG_TEST_MODE", "deterministic")
        monkeypatch.setattr(
            "app.apps.rpg.genesis.worlds.postgres_service.kick_world_generation_worker",
            lambda **_kwargs: False,
        )

        created = create_world_project(
            WorldProjectCreate(
                world_id="world:dream-ecology",
                title="The Migrating Dream",
                description="A surreal ecology where settlements migrate between dreams.",
                source_mode="ai",
                genre="migrating dream ecology",
                tone="surreal political mystery",
                seed=23,
                metadata={"campaign_mode": "persistent_living_world"},
            ),
            database=database,
        )
        initial_binding = created["metadata"]["genre_profile_binding"]
        assert initial_binding["status"] == "generating"
        assert initial_binding["profile_hash"] == ""

        context = ensure_local_identity(database)
        with unit_of_work(database) as work:
            jobs = [
                job
                for job in work.jobs.list_jobs(context, limit=20)
                if job["job_type"] == WORLD_PROFILE_JOB_TYPE
            ]
            work.rollback()
        assert len(jobs) == 1
        assert jobs[0]["status"] == "queued"

        completed = run_world_generation_worker_once(
            database=database,
            worker_id="world-profile-worker:test",
            profile_generator=HeuristicWorldLocalProfileGenerator(),
        )
        assert completed is not None
        assert completed["ok"] is True
        assert completed["status"] == "completed"

        with unit_of_work(database) as work:
            world = work.world_scenarios.get_world(context, "world:dream-ecology")
            job = work.jobs.get_job(context, jobs[0]["id"])
            runs = work.world_library.list_generation_runs(
                context,
                world_id="world:dream-ecology",
            )
            work.rollback()
        assert world is not None
        binding = world["metadata"]["genre_profile_binding"]
        assert binding["status"] == "ready"
        assert binding["source"] == "generated_world_local"
        assert binding["profile_id"] == "world_local:migrating_dream_ecology"
        assert binding["profile_hash"].startswith("sha256:")
        assert binding["profile"]["content_hash"] == binding["profile_hash"]
        assert "genre_elements" in {
            domain["domain_id"] for domain in binding["profile"]["domains"]
        }
        assert job is not None and job["status"] == "completed"
        assert runs == []
    finally:
        database.close()


class _GenericStandsIn(HeuristicWorldLocalProfileGenerator):
    """What the provider's generator hands over when the model's own layout can't be read."""

    def generate_profile(self, **asked: Any) -> Any:
        profile = super().generate_profile(**asked)
        return replace(profile, provenance={**dict(profile.provenance), "source": GENERIC_LAYOUT_SOURCE})


def test_the_author_may_ask_again_when_the_generic_layout_stands_in(monkeypatch: pytest.MonkeyPatch) -> None:
    database = _database()
    try:
        _reset(database)
        monkeypatch.setenv("RPG_TEST_MODE", "deterministic")
        for module in ("postgres_service", "generation_worker"):
            monkeypatch.setattr(
                f"app.apps.rpg.genesis.worlds.{module}.kick_world_generation_worker", lambda **_kwargs: False
            )
        create_world_project(
            WorldProjectCreate(world_id="world:soot", title="Soot", description="A city of soot.", source_mode="ai",
                               genre="industrial gothic mystery", tone="grim", seed=23, metadata={}),
            database=database,
        )

        def work_once(generator: Any) -> None:
            done = run_world_generation_worker_once(
                database=database, worker_id="world-profile-worker:test", profile_generator=generator
            )
            assert done is not None and done["ok"] is True

        work_once(_GenericStandsIn())
        assert retry_world_profile_creation("world:soot", database=database)["review"]["status"] == "generating"

        work_once(HeuristicWorldLocalProfileGenerator())
        with pytest.raises(ValueError, match="world_profile_retry_not_available"):
            retry_world_profile_creation("world:soot", database=database)
    finally:
        database.close()


@pytest.mark.parametrize("stopped_by", ["omnix stopped", "database lost"])
def test_a_job_that_was_running_when_omnix_stopped_is_taken_up_again(
    monkeypatch: pytest.MonkeyPatch,
    stopped_by: str,
) -> None:
    """The recovery read its rows by number, so with one running job it crashed and no world was written again."""

    database = _database()
    worker_id = "rpg-world-generation:local:1"
    try:
        _reset(database)
        monkeypatch.setenv("RPG_TEST_MODE", "deterministic")
        monkeypatch.setattr(
            "app.apps.rpg.genesis.worlds.postgres_service.kick_world_generation_worker",
            lambda **_kwargs: False,
        )
        create_world_project(
            WorldProjectCreate(
                world_id="world:dream-ecology",
                title="The Migrating Dream",
                description="A surreal ecology where settlements migrate between dreams.",
                source_mode="ai",
                genre="migrating dream ecology",
                tone="surreal political mystery",
                seed=23,
                metadata={"campaign_mode": "persistent_living_world"},
            ),
            database=database,
        )
        context = ensure_local_identity(database)
        with unit_of_work(database) as work:
            job = work.jobs.claim_next(
                context, worker_id=worker_id, resource_classes=[WORLD_TOPIC_RESOURCE_CLASS], lease_seconds=3600
            )
            work.jobs.mark_running(context, job_id=job["id"], worker_id=worker_id, lease_token=str(job["lease_token"]))
            work.commit()

        if stopped_by == "omnix stopped":
            assert _recover_interrupted_jobs(database=database) == {"discarded": 0, "requeued": 1}
        else:
            assert _recover_worker_database_interruption(worker_id, database=database) == 1

        completed = run_world_generation_worker_once(
            database=database,
            worker_id=worker_id,
            profile_generator=HeuristicWorldLocalProfileGenerator(),
        )
        assert completed is not None
        assert completed["status"] == "completed"
    finally:
        database.close()


def _ended_process() -> int:
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    return ended.pid


def test_only_a_job_whose_process_has_ended_is_taken_up_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """A gateway that starts beside another took the other's running jobs, and each topic was written twice."""

    database = _database()
    running = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    here = socket.gethostname()
    try:
        _reset(database)
        monkeypatch.setenv("RPG_TEST_MODE", "deterministic")
        monkeypatch.setattr(
            "app.apps.rpg.genesis.worlds.postgres_service.kick_world_generation_worker", lambda **_kwargs: False
        )
        create_world_project(
            WorldProjectCreate(
                world_id="world:two-gateways", title="Two Gateways", description="A harbour with two gates.",
                source_mode="ai", genre="harbour mystery", tone="calm", seed=3,
                metadata={"campaign_mode": "persistent_living_world"},
            ),
            database=database,
        )
        context = ensure_local_identity(database)

        def lease_to(owner: str, status: str = "running") -> None:
            with database.connection() as connection:
                connection.execute(
                    "UPDATE omnix_jobs SET status = 'queued', lease_owner = NULL, lease_token = NULL, "
                    "lease_expires_at = NULL, available_at = now() - interval '1 hour', attempt_count = 0"
                )
                connection.commit()
            with unit_of_work(database) as work:
                job = work.jobs.claim_next(
                    context, worker_id=owner, resource_classes=[WORLD_TOPIC_RESOURCE_CLASS], lease_seconds=3600
                )
                work.jobs.mark_running(context, job_id=job["id"], worker_id=owner, lease_token=str(job["lease_token"]))
                if status != "running":
                    work.connection.execute(
                        "UPDATE omnix_jobs SET status = %s WHERE id = %s", (status, job["id"])
                    )
                work.commit()

        def statuses() -> list[str]:
            with database.connection() as connection:
                return [row[0] for row in connection.execute("SELECT status FROM omnix_jobs").fetchall()]

        for owner in (f"{here}:{running.pid}:0", f"another-machine:{_ended_process()}:0"):
            lease_to(f"rpg-world-generation:local:{owner}")
            assert _recover_interrupted_jobs(database=database)["requeued"] == 0
            assert statuses() == ["running"]
        for owner in (f"{here}:{_ended_process()}:0", f"{here}:{os.getpid()}:0", "1"):
            lease_to(f"rpg-world-generation:local:{owner}")
            assert _recover_interrupted_jobs(database=database)["requeued"] == 1

        lease_to(f"rpg-world-generation:local:{here}:{_ended_process()}:0", status="cancel_requested")
        assert _recover_interrupted_jobs(database=database)["requeued"] == 0
        assert statuses() == ["canceled"]
        with unit_of_work(database) as work:  # its attempt is closed with it
            assert not work.connection.execute(
                "SELECT 1 FROM omnix_job_attempts WHERE status IN ('leased', 'running')").fetchall()
    finally:
        running.kill()
        running.wait()
        database.close()


def test_a_process_is_known_to_run_or_to_have_ended() -> None:
    running = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        assert not _process_gone(running.pid) and not _process_gone(os.getpid())
        assert running.poll() is None
        assert _process_gone(_ended_process())
    finally:
        running.kill()
        running.wait()
