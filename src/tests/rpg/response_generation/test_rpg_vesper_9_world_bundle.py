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
    / "vesper-9-city-of-borrowed-minds"
)
EXPECTED_COUNTS = {
    "setting_rules": 1,
    "history_timeline": 5,
    "regions": 5,
    "places": 7,
    "groups": 6,
    "cultures": 4,
    "actors": 17,  # with lore-additions.json's three at Black Rain Station, the fixer, and Juno's five at the docks
    "networks": 4,
    "technology_augmentations": 6,
    "equipment_vehicles": 20,  # with Juno's Union Meal Chit, the Stim Patch, the Ration Bar, the Clean Licence Frame, two guns (ammunition.md, Q-647) and three writings (powers.md, 9)
    "roles_archetypes": 5,
    "threats": 6,
    "economy_law": 4,
    "pressures": 6,  # with the Sump Rot (disease-and-medicine.md, 13)
    "quests": 10,  # with A Clean Signal, the other two openings' own first quests of the main story (Q-144), and Ines Okoro's own story (party.md, 7)
    "encounter_seeds": 6,
    "opening_threads": 3,
    "opening_scenarios": 3,  # with Last Call at the Undertone
}


def _materializer() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "vesper_9_world_bundle_materializer",
        SAMPLE_DIR / "materialize.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_vesper_9_sample_world_bundle_is_import_ready(tmp_path: Path) -> None:
    output = tmp_path / "vesper-9.omnix-world.zip"
    materializer = _materializer()
    assert materializer.materialize_bundle(SAMPLE_DIR, output) == output
    content = output.read_bytes()
    repeated_output = tmp_path / "vesper-9-repeat.omnix-world.zip"
    assert materializer.materialize_bundle(SAMPLE_DIR, repeated_output) == repeated_output
    assert repeated_output.read_bytes() == content

    parsed = parse_world_bundle_archive(content)
    payload = parsed.payload
    topics = {row["topic_id"]: row for row in payload.topics}

    assert parsed.manifest.source_world_id == "world:vesper-9-city-of-borrowed-minds"
    assert parsed.manifest.assets == ()
    assert payload.world["title"] == "Vesper-9: City of Borrowed Minds"
    assert payload.world["genre"] == "cyberpunk"
    assert payload.world["metadata"]["image_generation"] == {
        "assets_included": False,
        "prompts_included": True,
    }
    assert set(topics) == set(EXPECTED_COUNTS)
    assert {
        topic_id: len(row["content"]["entities"])
        for topic_id, row in topics.items()
    } == EXPECTED_COUNTS
    assert sum(EXPECTED_COUNTS.values()) == 118  # 91 of the catalogue, 27 of lore-additions.json

    for topic_id, row in topics.items():
        content = row["content"]
        assert row["status"] == "ready"
        assert content["image_prompts_only"] is True
        assert content["documents"][0]["full_text"].count("\n\n") >= 2
        for entity in content["entities"]:
            assert entity["description"].count("\n\n") >= 1
            if topic_id == "setting_rules":
                assert "image_prompt" not in entity
            else:
                assert len(entity["image_prompt"]) >= 240
                assert entity["image_role"]

    actors = topics["actors"]["content"]["entities"]
    assert all(actor["goal"] and actor["next_action"] for actor in actors)
    assert all(actor["reaction_conditions"] and actor["knowledge_limits"] for actor in actors)

    pressures = topics["pressures"]["content"]["entities"]
    assert all(pressure["next_tick_change"] for pressure in pressures)
    assert all(pressure["escalation_condition"] for pressure in pressures)
