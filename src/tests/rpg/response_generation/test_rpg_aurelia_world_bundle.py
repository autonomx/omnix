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
    # Twenty-seven world revisions: as released, as adopted, with the author's routines (play-sections.json), with its gear
    # and Valecourt's people (now its own topics, as the editor edits them), and with its consequences (EV-1:
    # fact_effects, group_members), then two from its re-export for the main story (main-story.md, Q-122), and three
    # from the re-export that gave Guild Initiation and Moonroot Expedition their own first quests of it (Q-144: as
    # adopted, with the new quests' lore, with their steps), and two from the re-export that gave Liora Fen her author's
    # profile (party.md, 1: as adopted, with the profile), and three from the re-export that gave her leanings and
    # her own story (party.md, 7: as adopted, with its lore, with its steps), and two from the re-export that gave
    # Starfall its watch (crime-and-law.md, 3: as adopted, with Captain Sunward's row), and two from the re-export that
    # gave it the Wayfarers' Guild (guilds-and-fixers.md: as adopted, with the guild), and two from the re-export
    # that gave it the Ember Road caravan (travel-modes.md, 10: as adopted, with its line), and two from the re-export
    # that gave its factions their polities (politics.md, 23: as adopted, with the blocks), and two from the re-export
    # that gave it its words for word (news-and-reputation.md, 12: as adopted, with the words), and two from the
    # re-export that gave it its creeds and cultures (belief-and-culture.md, 13: as adopted, with the block), and two from the re-export that
    # gave its weapons, its things to use and its creatures their prices and attacks (action-points.md, 3 and 6: as
    # adopted, with the prices), and three from the re-export that gave it a bow, a crossbow and their ammunition
    # (ammunition.md, 5: as adopted, with the things, with their sale), and three from the re-export that gave its powers
    # their ways, teachers and writings (powers.md, 9: as adopted, with the things, with their sale), and two from each
    # of the re-exports that gave it its illnesses (disease-and-medicine.md, 13), Starfall its bench
    # (stealth-and-intrigue.md, 13) and Starfall its building (building-and-places.md, 12): as adopted, with the
    # sections, and three from the re-export that gave its people their crafts (professions.md, 15: as adopted, with
    # the things, with their sale), and two from the re-export that gave its creatures their ways of fighting
    # (fight-tactics.md, 13: as adopted, with the sections), and two from the re-export that gave its people their games
    # and its festivals their contests (leisure.md, 6: as adopted, with the sections), and two from the re-export that
    # gave two of its creatures their grounds by season and two what they eat, and Valecourt its water meadows
    # (living-nature.md, 9: as adopted, with the sections), and two from the re-export that gave its openings a weapon
    # to start with and its people their pronouns (improvements-after-vesper-9.md, 2 and 5: as adopted, with the
    # sections), and three from the re-export that gave it its old stories (finds-and-old-stories.md, 10: as adopted,
    # with the copybook, with the stories); a map definition and a scenario revision belong to one world revision, and the last has each opening
    # twice: as adopted, and with its weapon; and the recommended one once more, with its three heroes
    # (opening-screen.md, 1.4).
    assert [row["revision"] for row in payload.world_revisions] == list(range(1, 54))
    assert len(payload.map_definitions) == 371
    assert len(payload.scenario_revisions) == 163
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
    newest = {}
    for row in payload.scenario_revisions:
        newest[row["document"]["scenario_id"]] = max(newest.get(row["document"]["scenario_id"], 0), row["revision"])
    assert {row["document"]["world_revision"] for row in payload.scenario_revisions
            if row["revision"] == newest[row["document"]["scenario_id"]]} == {53}  # every opening plays the latest
    assert payload.world_releases[0]["document"]["certification"]["launch_ready"] is True
    assert all(
        row["document"]["compatible_release"] == 1
        for row in payload.scenario_revisions
    )
