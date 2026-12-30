from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from app.apps.rpg.genesis.worlds.world_bundle import parse_world_bundle_archive

SAMPLE_DIR = (
    Path(__file__).resolve().parents[4]
    / "resources"
    / "examples"
    / "rpg"
    / "world-bundles"
    / "aurelia-echoes-beyond-the-gate"
)
EXPECTED_ASSET_IDS = {
    "image:aurelia:arrival-grove",
    "image:aurelia:cover",
    "image:aurelia:liora-portrait",
    "image:aurelia:malrec-portrait",
    "image:aurelia:moonroot-ruins",
    "image:aurelia:seraphine-portrait",
    "image:aurelia:skybridge-pass",
    "image:aurelia:starfall-village",
    "image:aurelia:vael-portrait",
    "image:aurelia:wayfarer-guild",
    "image:aurelia:world-map",
}


def _materializer() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "aurelia_world_bundle_materializer",
        SAMPLE_DIR / "materialize.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_aurelia_sample_world_bundle_is_import_ready(tmp_path: Path) -> None:
    output = tmp_path / "aurelia.omnix-world.zip"
    materializer = _materializer()
    assert materializer.materialize_bundle(SAMPLE_DIR, output) == output
    content = output.read_bytes()
    repeated_output = tmp_path / "aurelia-repeat.omnix-world.zip"
    assert materializer.materialize_bundle(SAMPLE_DIR, repeated_output) == repeated_output
    assert repeated_output.read_bytes() == content

    parsed = parse_world_bundle_archive(content)
    payload = parsed.payload
    revision = payload.world_revisions[0]["document"]
    manifest = revision["entity_manifest"]
    quest_topic = next(row for row in payload.topics if row["topic_id"] == "quests")
    assets = {asset.asset_id: asset for asset in parsed.manifest.assets}

    assert parsed.manifest.source_world_id == "world:aurelia-echoes-beyond-the-gate"
    assert payload.world["title"] == "Aurelia: Echoes Beyond the Gate"
    assert payload.world["metadata"]["cover_image_asset_id"] == "image:aurelia:cover"
    assert payload.world["metadata"]["thumbnail_asset_id"] == "image:aurelia:world-map"
    assert set(payload.world["metadata"]["artwork_asset_ids"]) == EXPECTED_ASSET_IDS
    assert set(assets) == EXPECTED_ASSET_IDS
    assert all(asset.mime_type == "image/webp" for asset in assets.values())
    assert all(asset.archive_path.endswith(".webp") for asset in assets.values())
    assert all(asset.byte_size >= 2_000 for asset in assets.values())
    assert assets["image:aurelia:cover"].byte_size >= 10_000
    assert assets["image:aurelia:world-map"].byte_size >= 6_000
    assert all(
        len(parsed.asset_bytes[asset_id]) == asset.byte_size
        for asset_id, asset in assets.items()
    )

    assert len(payload.topics) == 11
    assert len(payload.topic_history) == 11
    assert len(payload.map_blueprints) == 7  # with Valecourt's and Cinderhold's (EV-8)
    # The world as it stands: an export leaves its past out (``world_bundle_export.as_it_stands``), so a re-export holds
    # the revision its author published last and each opening's own newest. The one before held every revision since its
    # release, a whole copy of the world each. Two are made by every re-export (adopted, then published): 55 is the one
    # that gave three of its creatures their numbers (after-hollowmere-plan.md, 4e).
    assert [row["revision"] for row in payload.world_revisions] == [55]
    assert len(payload.map_definitions) == 7
    assert len(payload.scenario_revisions) == 3
    assert len(manifest["characters"]) == 12  # with Valecourt's foundry master and engine warden
    assert len(manifest["factions"]) == 6
    assert len(revision["adventure_seeds"]) == 5
    assert len(quest_topic["content"]["quests"]) == 9  # with the two openings' own first quests (Q-144) and Liora's own

    map_ids = {row["map_id"] for row in payload.map_definitions}
    assert map_ids == {
        "map:aurelia:arrival-grove",
        "map:aurelia:starfall-village",
        "map:aurelia:wayfarer-guild",
        "map:aurelia:skybridge-pass",
        "map:aurelia:moonroot-ruins",
        "map:aurelia:valecourt",
        "map:aurelia:cinderhold",
    }
    assert all(row["status"] == "ready" for row in payload.map_blueprints)
    latest = payload.world_revisions[-1]["document"]
    assert len(latest["canon"]["routines"]) == 12  # a day for each of its twelve people
    assert len(latest["canon"]["economy"]["providers"]) == 6  # its shops, Valecourt's forge among them
    assert len(latest["canon"]["fact_effects"]) == 24 and len(latest["canon"]["group_members"]) == 5  # EV-1
    assert {row["simulation_readiness"] for row in latest["blueprint_requirements"]} == {"certified"}
    assert {row["document"]["world_revision"] for row in payload.scenario_revisions} == {55}  # every opening plays it
    assert payload.world_releases[0]["document"]["certification"]["launch_ready"] is True
    assert all(
        row["document"]["compatible_release"] == 1
        for row in payload.scenario_revisions
    )
