from __future__ import annotations

import importlib.util
import json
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
    "places": 13,  # with the loft nobody is told of (finds-and-old-stories.md, 10)
    "groups": 6,
    "cultures": 4,
    "actors": 18,  # with lore-additions.json's three at Black Rain Station, the fixer, the judge Halden Ferris, and Juno's five at the docks
    "networks": 4,
    "technology_augmentations": 6,
    "equipment_vehicles": 27,  # with the three pieces its makers make (professions.md, 15), Juno's Union Meal Chit, the Stim Patch, the Ration Bar, the Clean Licence Frame, two guns (ammunition.md, Q-647), three writings (powers.md, 9), four things to go unseen in (stealth-and-intrigue.md) and a cobbler's ledger (finds-and-old-stories.md)
    "roles_archetypes": 5,
    "threats": 13,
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
    assert sum(EXPECTED_COUNTS.values()) == 139  # 91 of the catalogue, the rest of lore-additions.json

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


def test_no_bundle_file_says_a_thing_twice() -> None:
    """A key written twice in a JSON object keeps the last alone: a merge left the openings amended twice, and two of the
    three lost the weapon and the cloak their heroes begin with."""
    def once(pairs):
        keys = [key for key, _value in pairs]
        assert len(keys) == len(set(keys)), sorted({key for key in keys if keys.count(key) > 1})
        return dict(pairs)

    for path in sorted(SAMPLE_DIR.parent.glob("*/*.json")):
        json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=once)


def test_every_opening_puts_a_weapon_in_its_heros_hand() -> None:
    payload = parse_world_bundle_archive(_materializer().build_bundle(SAMPLE_DIR)).payload
    openings = next(row["content"]["entities"] for row in payload.topics if row["topic_id"] == "opening_scenarios")
    assert len(openings) == 3
    for opening in openings:
        assert "Weapon" in [row["slot"] for row in opening["starting_kit"]["equipment"]], opening["id"]


def test_every_settlement_its_economy_names_is_one_on_its_map() -> None:
    """A town, or a district with a venue in it: a derived map read a town from one word of its lore, and Lantern Street
    lost its market, its stall and its work when that word was edited out."""
    materializer = _materializer()
    payload = parse_world_bundle_archive(materializer.build_bundle(SAMPLE_DIR)).payload
    metadata = payload.world["metadata"]
    atlas = metadata["map_atlas"]
    regions = {row["id"]: row for row in atlas["regions"]}
    places = {row["location_id"]: row for row in atlas["places"]}
    topics = {row["topic_id"]: row["content"] for row in payload.topics}
    # A hidden place is on no map until it is found (finds-and-old-stories.md, 4.4), so the atlas has no row for it.
    home = {row["id"]: str(row) for row in topics["places"]["entities"] if not row.get("hidden")}
    assert set(places) == set(home) and set(regions) == {row["id"] for row in topics["regions"]["entities"]}
    for row in metadata["play_sections"]["document"]["economy"]["settlements"]:
        settlement = row["settlement"]
        if settlement in places:
            assert places[settlement]["kind"] == "town", settlement
            continue
        assert regions[settlement]["terrain"] == "urban" and atlas["art_style"] == "cyber", settlement
        assert [key for key, place in places.items() if place["kind"] == "site" and place.get("role")
                and settlement in home[key]], settlement


def test_it_has_something_for_every_game_system_to_play() -> None:
    """What the playtest of 2026-12-22 found missing: a system whose section is empty is one the player never meets."""
    payload = parse_world_bundle_archive(_materializer().build_bundle(SAMPLE_DIR)).payload
    sections = payload.world["metadata"]["play_sections"]["document"]
    empty = [name for name in ("belief", "bestiary", "brokers", "deed_facts", "economy", "fact_effects", "group_members",
                               "illnesses", "knowledge", "quests", "routines", "travel", "watch", "word")
             if not sections.get(name)]
    assert not empty
    ids = {entity["id"] for topic in payload.topics for entity in topic["content"]["entities"]}
    named = {row["npc_id"] for row in sections["routines"] + sections["knowledge"]}
    named |= {row["giver_id"] for row in sections["quests"]} | {row["group_id"] for row in sections["watch"]}
    named |= {row[key] for row in sections["economy"]["providers"] for key in ("provider_id", "location_id")}
    assert named <= ids
    makes = [str(row["makes"]) for row in sections["economy"]["settlements"]]
    assert len(set(makes)) > 1  # or nothing is worth carrying from one market to another
