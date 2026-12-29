"""A shared world imported from a bundle launches only after someone here adopts it (PostgreSQL)."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant

pytestmark = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)

_AURELIA = Path(__file__).resolve().parents[3] / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate"


def _aurelia_bundle() -> bytes:
    spec = importlib.util.spec_from_file_location("aurelia_materialize", _AURELIA / "materialize.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._build_bundle(_AURELIA)


def _database() -> PostgresDatabase:
    return PostgresDatabase(
        DatabaseSettings(
            url=os.environ["OMNIX_TEST_DATABASE_URL"],
            pool_min=1,
            pool_max=3,
            connect_timeout_seconds=10,
            statement_timeout_ms=120_000,
            application_name="omnix-shared-world-adoption",
        )
    )


def _latest_opening(database: PostgresDatabase, world_id: str) -> dict:
    with unit_of_work(database) as work:
        context = current_tenant()
        scenario = next(iter(work.world_library.iter_scenarios(context, world_id=world_id)))
        latest = work.world_library.list_scenario_revisions(context, str(scenario["id"]))[0]
        work.rollback()
    document = dict(latest["document"])
    return {
        "world_id": world_id,
        "world_revision": int(document["world_revision"]),
        "world_release": int(document["compatible_release"]),
        "scenario_id": str(document["scenario_id"]),
        "scenario_revision": int(document["revision"]),
    }


def test_imported_world_launches_only_after_it_is_adopted(tmp_path, monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.authoring_service import update_world_metadata
    from app.apps.rpg.genesis.worlds.launch_repair_service import (
        prepare_opening_scenarios_for_launch,
        repair_world_for_launch,
    )
    from app.apps.rpg.genesis.worlds.postgres_service import load_published_resources, load_release_definitions
    from app.apps.rpg.genesis.worlds.semantic_validation import validate_scenario_against_release
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    database = _database()
    world_id = f"world:adoption-check-{os.getpid()}-{tmp_path.name[-6:]}"
    try:
        imported = import_world_bundle(_aurelia_bundle(), target_world_id=world_id, database=database)
        assert imported["launch_preparation"] == {"status": "adoption_required"}
        opening = _latest_opening(database, world_id)
        # Whatever authorship its revisions claim (a bundle's provenance is the exporting install's), it waits.
        with pytest.raises(ValueError, match="world_adoption_required"):
            load_published_resources(**opening, database=database)
        # Nor can its openings be prepared or repaired into launchable ones before it is adopted.
        with pytest.raises(ValueError, match="world_adoption_required"):
            prepare_opening_scenarios_for_launch(world_id, database=database)
        with pytest.raises(ValueError, match="world_adoption_required"):
            repair_world_for_launch(
                world_id,
                scenario_id=opening["scenario_id"],
                starting_location_id="location:aurelia:arrival-grove",
                database=database,
            )

        # A metadata edit cannot claim an adoption: only adopting writes that record.
        with unit_of_work(database) as work:
            draft_revision = int(work.world_scenarios.get_world(current_tenant(), world_id)["draft_revision"])
            work.rollback()
        edited = update_world_metadata(
            world_id,
            expected_draft_revision=draft_revision,
            changes={"metadata": {"world_adoption": {"bundle_sha256": imported["bundle_sha256"]}, "note": "kept"}},
            database=database,
        )["world"]
        assert "world_adoption" not in edited["metadata"] and edited["metadata"]["note"] == "kept"
        assert edited["metadata"]["world_bundle_import"]["bundle_sha256"] == imported["bundle_sha256"]

        with pytest.raises(ValueError, match="world_adoption_bundle_mismatch"):
            adopt_shared_world(world_id, bundle_sha256="0" * 64, database=database)

        adopted = adopt_shared_world(world_id, bundle_sha256=imported["bundle_sha256"], database=database)
        assert adopted["status"] == "adopted" and adopted["launch_ready"] is True
        assert len(adopted["openings"]) == 3

        opening = _latest_opening(database, world_id)
        assert opening["world_revision"] == adopted["world_revision"]
        revision, release, scenario = load_published_resources(**opening, database=database)
        assert revision.provenance["adoption"]["bundle_sha256"] == imported["bundle_sha256"]
        assert release.certification["authorship_source"] == "adopted_shared_world"
        definitions = load_release_definitions(revision, release, database=database)
        assert validate_scenario_against_release(scenario, release, definitions, revision).map_id

        again = adopt_shared_world(world_id, bundle_sha256=imported["bundle_sha256"], database=database)
        assert again["reused"] is True
    finally:
        database.close()


def _two_town_bundle(source_id: str) -> bytes:
    """A world published once for each of its two openings' towns: each release binds its own town's map only."""

    from app.apps.rpg.genesis.worlds.contracts import MapDefinitionBinding
    from app.apps.rpg.genesis.worlds.service import (
        compile_scenario_revision,
        compile_world_release,
        compile_world_revision,
    )
    from app.apps.rpg.genesis.worlds.world_bundle import WorldBundlePayload, build_world_bundle_archive
    from app.apps.rpg.world.map_grid_contracts import (
        GridMapDefinition,
        GridSpawnPoint,
        TerrainRule,
        with_grid_definition_hashes,
    )

    towns = ("harbor", "mill")
    rows: dict[str, list[dict]] = {key: [] for key in ("maps", "revisions", "releases", "scenarios", "openings")}
    for number, town in enumerate(towns, start=1):
        definition = with_grid_definition_hashes(GridMapDefinition(
            map_id=f"map:{source_id}:{town}", level="settlement", definition_revision=1, world_id=source_id,
            world_revision=number, width=3, height=3,
            terrain_palette=(TerrainRule(code=".", terrain_id="floor"),), terrain_rows=("...", "...", "..."),
            spawn_points=(GridSpawnPoint(spawn_point_id="spawn:arrival", cell=(1, 1), tags=("player", "arrival")),),
            metadata={"location_id": f"location:{town}"}))
        revision = compile_world_revision(
            world_id=source_id, revision=number, title="Two Towns", canon={}, entity_manifest={},
            topology={"locations": [f"location:{name}" for name in towns]})
        release = compile_world_release(
            revision, release=1,
            map_bindings=(MapDefinitionBinding(
                map_id=definition.map_id, blueprint_revision=1, definition_revision=1,
                definition_hash=definition.definition_hash,
                semantic_interface_hash=definition.semantic_interface_hash),),
            certification={"launch_ready": True, "missing_requirements": []})
        scenario = compile_scenario_revision(
            scenario_id=f"scenario:{source_id}:{town}", revision=1, world_revision=revision, compatible_release=1,
            starting_location_id=f"location:{town}")
        rows["maps"].append({
            "map_id": definition.map_id, "definition_revision": 1, "world_revision": number,
            "document": definition.model_dump(mode="json"), "definition_hash": definition.definition_hash,
            "semantic_interface_hash": definition.semantic_interface_hash})
        rows["revisions"].append({"revision": number, "document": revision.model_dump(mode="json"),
                                  "content_hash": revision.content_hash})
        rows["releases"].append({"world_revision": number, "release": 1, "document": release.model_dump(mode="json"),
                                 "release_hash": release.release_hash})
        rows["scenarios"].append({"id": scenario.scenario_id, "title": town, "description": "", "status": "published",
                                  "metadata": {}})
        rows["openings"].append({"scenario_id": scenario.scenario_id, "revision": 1, "world_revision": number,
                                 "document": scenario.model_dump(mode="json"), "content_hash": scenario.content_hash})
    return build_world_bundle_archive(WorldBundlePayload(
        world={"id": source_id, "title": "Two Towns", "description": "", "status": "published", "source_mode": "hybrid",
               "genre": "fantasy", "tone": "bright", "seed": 7, "draft_revision": 1,
               "metadata": {"world_adoption": {"bundle_sha256": "0" * 64}}},
        map_definitions=tuple(rows["maps"]), world_revisions=tuple(rows["revisions"]),
        world_releases=tuple(rows["releases"]), scenarios=tuple(rows["scenarios"]),
        scenario_revisions=tuple(rows["openings"])), ()).content


def test_a_world_whose_openings_start_in_two_towns_is_adopted_with_the_maps_of_both(tmp_path, monkeypatch) -> None:
    """Each release holds the maps of one starting town; adopting only the newest left the other opening mapless."""

    from app.apps.rpg.genesis.worlds.postgres_service import load_published_resources, load_release_definitions
    from app.apps.rpg.genesis.worlds.semantic_validation import validate_scenario_against_release
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    database = _database()
    world_id = f"world:two-towns-{os.getpid()}-{tmp_path.name[-6:]}"
    try:
        imported = import_world_bundle(_two_town_bundle(f"{world_id}-made"), target_world_id=world_id,
                                       database=database)
        # Its bundle says that its maker adopted it; the person it was sent to has still to do so.
        with unit_of_work(database) as work:
            metadata = dict(work.world_scenarios.get_world(current_tenant(), world_id)["metadata"])
            work.rollback()
        assert "world_adoption" not in metadata

        adopted = adopt_shared_world(world_id, bundle_sha256=imported["bundle_sha256"], database=database)
        assert adopted["status"] == "adopted" and adopted["reused"] is False
        assert adopted["launch_ready"] is True and len(adopted["openings"]) == 2

        with unit_of_work(database) as work:
            context = current_tenant()
            openings = [dict(work.world_library.list_scenario_revisions(context, str(row["id"]))[0]["document"])
                        for row in work.world_library.iter_scenarios(context, world_id=world_id)]
            work.rollback()
        started = {}
        for row in openings:
            revision, release, scenario = load_published_resources(
                world_id=world_id, world_revision=int(row["world_revision"]),
                world_release=int(row["compatible_release"]), scenario_id=row["scenario_id"],
                scenario_revision=int(row["revision"]), database=database)
            definitions = load_release_definitions(revision, release, database=database)
            start = validate_scenario_against_release(scenario, release, definitions, revision)
            assert release.certification["launch_ready"] is True
            assert revision.provenance["adoption"]["bundle_sha256"] == imported["bundle_sha256"]
            started[start.metadata["location_id"]] = revision.revision
        # The newest imported release is still the newest once adopted.
        assert started == {"location:harbor": 3, "location:mill": 4} and adopted["world_revision"] == 4
    finally:
        database.close()


def test_an_opening_can_start_while_a_revision_of_its_world_is_being_written(tmp_path, monkeypatch) -> None:
    """A launch leaves the next places' maps to a worker that publishes a revision of the whole world: for a big world
    that takes seconds, and a second launch meanwhile failed on the world's lock. Archiving still stops a launch."""

    from app.persistence.database import PostgresLockTimeoutError
    from app.apps.rpg.genesis.worlds.lifecycle_service import archive_world_project, require_scenario_writable
    from app.apps.rpg.genesis.worlds.progressive_materialization import materialize_deferred_location
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    database = _database()
    context = current_tenant()
    world_id = f"world:busy-{os.getpid()}-{tmp_path.name[-6:]}"

    def start(scenario_id: str) -> dict:
        with unit_of_work(database) as work:
            work.connection.execute("SET LOCAL lock_timeout = '300ms'")
            opening = require_scenario_writable(work, context, scenario_id)
            work.rollback()
        return opening

    try:
        import_world_bundle(_two_town_bundle(f"{world_id}-made"), target_world_id=world_id, database=database)
        scenario_id = _latest_opening(database, world_id)["scenario_id"]
        with unit_of_work(database) as publishing:
            newest = publishing.world_scenarios.latest_world_revision(context, world_id)
            publishing.world_scenarios.publish_world_revision(
                context, world_id=world_id, document=newest["document"], content_hash="busy",
                expected_revision=int(newest["revision"]))
            assert start(scenario_id)["id"] == scenario_id
            publishing.rollback()

        with unit_of_work(database) as archiving:
            archiving.world_scenarios.get_world(context, world_id, for_update=True)
            with pytest.raises(PostgresLockTimeoutError):
                start(scenario_id)
            archiving.rollback()

        archive_world_project(world_id, database=database)
        with pytest.raises(ValueError, match="world_archived"):
            start(scenario_id)
        # A map asked for before the archiving would publish the world again.
        with pytest.raises(ValueError, match="world_archived"):
            materialize_deferred_location(world_id=world_id, source_world_revision=1, location_id="location:mill",
                                          database=database)
    finally:
        database.close()
