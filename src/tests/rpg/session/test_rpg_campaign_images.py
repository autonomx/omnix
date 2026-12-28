"""Campaign targets in the World Forge and the pictures play shows (docs/rpg/design/looks.md, "Painted mode";
roadmap §7 Q-284, Q-287 to Q-291; migration 0226)."""

from __future__ import annotations

import json
import os
import uuid
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


def _document(campaign_id: str, world_id: str, *, wolf: str = "A grey wolf of the hills.") -> dict:
    return {
        "manifest": {"id": campaign_id, "world_id": world_id},
        "setup_payload": {"genre": "fantasy"},
        "state": {"player": {"inventory": [{"item_id": "i1", "name": "Short Sword", "gear": {"kind": "blade"}}]}},
        "simulation_state": {
            "ecology": {"bestiary": {"creature:wolf": {"met": 1}}},
            "campaign_mechanics": {"creatures": {"creature:wolf": {"name": "Grey Wolf", "kind": "beast",
                                                                   "description": wolf}}},
            "world_model": {"npcs": {"npc:tam": {"name": "Tamsin", "role": "smith"},
                                     "npc:bran": {"name": "Bran", "role": "innkeeper"}}},
            "people_memory": {"npc:tam": [{"text": "met"}], "npc:bran": [{"text": "met"}]},
        },
    }


@pytest.fixture(autouse=True)
def no_jobs_yet(monkeypatch):
    """The image jobs' store, with no job in it (a target asked for is queued by the fake below)."""
    from app.apps.rpg.genesis.worlds import world_images

    monkeypatch.setattr(world_images, "default_job_store", lambda: SimpleNamespace(get_job=lambda job_id: None))


@pytest.fixture
def world_campaign():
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
    suffix = uuid.uuid4().hex[:8]
    world_id, campaign_id = f"world:pictures-{suffix}", f"rpg_pictures_{suffix}"
    with unit_of_work(database) as work:
        work.world_scenarios.create_world(context, world_id=world_id, title="Pictures")
        work.connection.execute(
            "INSERT INTO omnix_rpg_campaigns (id, workspace_id, owner_user_id, title, state_jsonb, state_hash,"
            " engine_version, schema_version, seed)"
            " VALUES (%s, %s, %s, 'Ash''s road', %s::jsonb, %s, 'test', 'test', 'seed')",  # its summary is derived
            (campaign_id, context.workspace_id, context.user_id,
             json.dumps({"manifest": {"id": campaign_id, "world_id": world_id}}), "0" * 64))
        # The world paints Bran itself (its own portrait target, approved).
        work.connection.execute(
            "INSERT INTO omnix_rpg_world_image_targets (workspace_id, world_id, target_id, target_type, entity_id,"
            " role, source_content_hash, status, review_state, active_asset_id, metadata_jsonb)"
            " VALUES (%s, %s, 'entity:npc:bran:portrait', 'npc', 'npc:bran', 'portrait', 'h', 'ready', 'approved',"
            " 'asset:bran', '{\"topic_id\": \"npcs\"}'::jsonb)",
            (context.workspace_id, world_id))
        work.commit()
    try:
        yield SimpleNamespace(database=database, context=context, world_id=world_id, campaign_id=campaign_id)
    finally:
        with unit_of_work(database) as work:
            work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (campaign_id,))
            work.connection.execute("DELETE FROM omnix_rpg_worlds WHERE id = %s", (world_id,))
            work.commit()
        pop_tenant(token)
        database.close()


def _paint(env, target_id: str, asset_id: str) -> None:
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(env.database) as work:
        work.connection.execute(
            "UPDATE omnix_rpg_world_image_targets SET status = 'ready', review_state = 'approved',"
            " active_asset_id = %s WHERE workspace_id = %s AND world_id = %s AND target_id = %s",
            (asset_id, env.context.workspace_id, env.world_id, target_id))
        work.commit()


def test_the_forge_lists_what_the_hero_met_and_play_shows_it_once_painted(world_campaign, monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import campaign_images, world_images
    from app.apps.rpg.genesis.worlds.world_image_bindings import approved_world_asset_bindings
    from app.persistence.unit_of_work import unit_of_work

    env = world_campaign
    document = _document(env.campaign_id, env.world_id)
    documents = {env.campaign_id: document}.get
    shown = campaign_images.read_campaign_image_targets(env.world_id, documents=documents, database=env.database)

    assert shown["mode"] == "drawn" and shown["campaigns"] == [{"id": env.campaign_id, "title": "Ash's road"}]
    keys = [row["entity_id"] for row in shown["targets"]]
    assert keys == ["creature:creature:wolf", "item:blade:steel", "person:npc:tam"]  # Bran is the world's own
    assert shown["waiting"] == 3 and {row["campaign_id"] for row in shown["targets"]} == {env.campaign_id}
    # The world's own list, its count and what publication binds hold none of the campaign's targets.
    own = world_images.read_world_image_targets(env.world_id, database=env.database)["targets"]
    assert not [row for row in own if row["target_id"].startswith("campaign:")]
    with unit_of_work(env.database) as work:
        bound = approved_world_asset_bindings(work, env.context, env.world_id)
        work.rollback()
    assert list(bound) == ["entity:npc:bran:portrait"]

    # A drawn world shows no pictures; a painted one shows the ready ones, the campaign's and the world's own.
    wolf = f"campaign:{env.campaign_id}:creature:creature:wolf"
    _paint(env, wolf, "asset:wolf")
    assert campaign_images.session_images(document, database=env.database) == {"mode": "drawn", "images": {}}
    campaign_images.set_picture_mode(env.world_id, "painted", database=env.database)
    assert campaign_images.session_images(document, database=env.database) == {
        "mode": "painted", "images": {"creature:creature:wolf": "asset:wolf", "person:npc:bran": "asset:bran"}}

    # A changed look marks its image out of date: play draws it again until it is painted anew.
    changed = _document(env.campaign_id, env.world_id, wolf="A huge black wolf with curled horns.")
    again = campaign_images.read_campaign_image_targets(env.world_id, documents={env.campaign_id: changed}.get,
                                                        database=env.database)
    assert {row["entity_id"]: row["status"] for row in again["targets"]}["creature:creature:wolf"] == "stale"
    assert "creature:creature:wolf" not in campaign_images.session_images(changed, database=env.database)["images"]

    # The button paints every one waiting through the world's image jobs.
    created: list[dict] = []

    def fake_job(*, owner_id, payload, job_store):
        created.append(payload)
        return SimpleNamespace(id=f"job:{len(created)}", status="queued")

    monkeypatch.setattr("app.apps.rpg.genesis.worlds.world_image_jobs.create_world_image_job", fake_job)
    jobs = campaign_images.generate_campaign_images(env.world_id, documents={env.campaign_id: changed}.get,
                                                    database=env.database)["jobs"]
    assert sorted(job["target_id"] for job in jobs) == sorted(row["target_id"] for row in again["targets"])
    assert all(payload["metadata"]["world_id"] == env.world_id for payload in created)
    # A batch: the first picture must not free the model the rest are painted with.
    assert all(payload["unload_after_generation"] is False for payload in created)
    assert any("Grey Wolf" in payload["prompt"] and "horns" in payload["prompt"] for payload in created)

    with pytest.raises(ValueError, match="invalid_picture_mode"):
        campaign_images.set_picture_mode(env.world_id, "oils", database=env.database)


def test_a_deleted_campaign_takes_its_targets_with_it(world_campaign) -> None:
    from app.apps.rpg.genesis.worlds import campaign_images
    from app.persistence.unit_of_work import unit_of_work

    env = world_campaign
    documents = {env.campaign_id: _document(env.campaign_id, env.world_id)}.get
    campaign_images.read_campaign_image_targets(env.world_id, documents=documents, database=env.database)
    with unit_of_work(env.database) as work:
        work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (env.campaign_id,))
        left = work.connection.execute(
            "SELECT COUNT(*) FROM omnix_rpg_world_image_targets WHERE world_id = %s AND campaign_id IS NOT NULL",
            (env.world_id,)).fetchone()[0]
        work.commit()
    assert left == 0


def test_the_forge_offers_map_paint_and_play_shows_it_in_a_painted_world(world_campaign, monkeypatch) -> None:
    """Painted maps (docs/rpg/design/maps.md, "Painted maps"; Q-300 to Q-303): a surface per kind of ground and a
    backdrop per world and region map, kept out of the world's own images, painted on the owner's word."""
    from app.apps.rpg.genesis.worlds import campaign_images, map_paint, world_images
    from app.apps.rpg.genesis.worlds.world_image_bindings import approved_world_asset_bindings
    from app.persistence.unit_of_work import unit_of_work

    env = world_campaign
    terrain = {"art_style": "village", "maps": [
        {"map_id": "world:generated:atlas", "level": "world", "name": "World", "rows": ("~~", "~g"), "width": 2000,
         "height": 1000}]}
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.map_atlas_authoring.world_terrain_maps",
                        lambda world_id, database=None: terrain)
    shown = map_paint.read_map_paint(env.world_id, database=env.database)
    backdrop = "map:backdrop:world:generated:atlas"
    assert shown["art_style"] == "village" and shown["images"] == {}
    assert len(shown["targets"]) == len(map_paint.SURFACES) + 1 and shown["waiting"] == len(shown["targets"])
    own = world_images.read_world_image_targets(env.world_id, database=env.database)["targets"]
    assert not [row for row in own if row["target_id"].startswith("map:")]

    # The button paints every surface waiting; a backdrop needs its guide, the drawn map the browser uploaded.
    created: list[dict] = []
    ids = iter(range(1, 1000))

    def fake_job(*, owner_id, payload, job_store):
        created.append(payload)
        return SimpleNamespace(id=f"job:map:{next(ids)}", status="queued")

    monkeypatch.setattr("app.apps.rpg.genesis.worlds.world_image_jobs.create_world_image_job", fake_job)
    jobs = map_paint.generate_map_paint(env.world_id, database=env.database)["jobs"]
    assert len(jobs) == len(map_paint.SURFACES) and all(job["target_id"].startswith("map:surface:") for job in jobs)
    assert {(payload["width"], payload["height"]) for payload in created} == {(512, 512)}
    with pytest.raises(ValueError, match="map_backdrop_guide_required"):
        map_paint.generate_map_paint(env.world_id, target_ids=[backdrop], database=env.database)
    created.clear()
    map_paint.generate_map_paint(env.world_id, target_ids=[backdrop], guides={backdrop: "asset:guide"},
                                 database=env.database)
    assert created[0]["reference_asset_ids"] == ["asset:guide"] and (created[0]["width"], created[0]["height"]) == (1024, 512)

    # A picture that failed says why, on its own row, for the page to put in words.
    failure = {"code": "image_generation_failed", "message": "model_unavailable"}
    sea_job = next(job["job_id"] for job in jobs if job["target_id"] == "map:surface:village:sea")
    with unit_of_work(env.database) as work:
        work.connection.execute("UPDATE omnix_rpg_world_image_attempts SET error_jsonb = %s::jsonb WHERE job_id = %s "
                                "AND workspace_id = %s", (json.dumps(failure), sea_job, env.context.workspace_id))
        work.commit()
    errors = {row["target_id"]: row["error"] for row in map_paint.read_map_paint(env.world_id, database=env.database)["targets"]}
    assert errors.pop("map:surface:village:sea") == failure and not any(errors.values())

    # Ready paint: play shows it in a painted world, under the keys the drawing asks for; publication binds none.
    _paint(env, "map:surface:village:sea", "asset:sea")
    _paint(env, backdrop, "asset:backdrop")
    document = _document(env.campaign_id, env.world_id)
    campaign_images.set_picture_mode(env.world_id, "painted", database=env.database)
    images = campaign_images.session_images(document, database=env.database)["images"]
    fitted = map_paint.terrain_key(("~~", "~g"))
    assert images["surface:village:sea"] == "asset:sea"
    assert images[f"backdrop:world:generated:atlas:{fitted}"] == "asset:backdrop"
    with unit_of_work(env.database) as work:
        bound = approved_world_asset_bindings(work, env.context, env.world_id)
        work.rollback()
    assert list(bound) == ["entity:npc:bran:portrait"]

    # A changed atlas: the backdrop is out of date, and a region the world no longer has is no longer offered.
    terrain["maps"] = [{**terrain["maps"][0], "rows": ("~g", "~g")}]
    again = map_paint.read_map_paint(env.world_id, database=env.database)
    assert {row["target_id"]: row["status"] for row in again["targets"]}[backdrop] == "stale"
    assert f"backdrop:world:generated:atlas:{fitted}" not in again["images"]
    terrain["maps"] = []
    assert backdrop not in {row["target_id"] for row in map_paint.read_map_paint(env.world_id, database=env.database)["targets"]}
