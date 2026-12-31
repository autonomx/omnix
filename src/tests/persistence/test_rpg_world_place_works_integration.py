"""What a world's author writes of its buildings and works, from the editor to another install (PostgreSQL).

building-and-places.md, section 12: the section is saved as a draft, published into a revision and read back, and a
world with it goes out as a bundle an older install refuses and comes in again with nothing lost."""
from __future__ import annotations

import io
import json
import os
import uuid
import zipfile

import pytest

from tests.persistence.test_rpg_world_play_sections_integration import _aurelia_bundle, _pinned_revision

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]
VILLAGE, GUILD = "location:aurelia:starfall-village", "location:aurelia:wayfarer-guild"
SECTION = {
    "settlements": {VILLAGE: {"plots": 3, "public_works": [{"kind": "granary"}]}},
    "names": {"granary": "moon vault"},
    "places": {GUILD: {"keeps": True}},
    "place_outcomes": [{"when": {"the_hall_burned": "set"}, "place": GUILD, "condition": "damaged",
                        "line": "Its east wall is black to the eaves."}],
}


def test_a_worlds_buildings_and_works_are_published_exported_and_imported_whole(tmp_path, monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.play_section_authoring import (
        publish_play_sections,
        read_play_sections,
        save_play_sections,
    )
    from app.apps.rpg.genesis.worlds.published_opening_state import grounded_world
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle import replace_identifiers
    from app.apps.rpg.genesis.worlds.world_bundle_export import export_world_bundle
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    from app.apps.rpg.rules.places import authored

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    world_id = f"world:aurelia-works-{uuid.uuid4().hex[:10]}"
    imported = import_world_bundle(_aurelia_bundle(), target_world_id=world_id)
    adopt_shared_world(world_id, bundle_sha256=imported["bundle_sha256"])
    read = read_play_sections(world_id)
    settlements = {row["name"]: row for row in read["references"]["settlements"]}
    assert {"Starfall Village", "Valecourt", "Cinderhold"} <= set(settlements)
    village = settlements["Starfall Village"]["id"]
    guild = village.replace("starfall-village", "wayfarer-guild")
    section = replace_identifiers(SECTION, {VILLAGE: village, GUILD: guild})

    saved = save_play_sections(world_id, expected_content_hash=read["content_hash"],
                               document={**read["document"], "place_works": section})
    assert saved["findings"] == [] and saved["readiness"]["draft"]["place_works"] == "authored"
    publish_play_sections(world_id)
    assert read_play_sections(world_id)["document"]["place_works"] == section
    revision, pinned = _pinned_revision(world_id)
    assert revision.canon["place_works"] == section
    world = grounded_world(revision, {}, pinned["starting_location_id"])
    assert authored.held(section, world) == section  # a launch leaves nothing of it out

    out = export_world_bundle(world_id).content
    with zipfile.ZipFile(io.BytesIO(out)) as archive:
        assert json.loads(archive.read("manifest.json"))["version"] == 8  # Aurelia has old stories (finds-and-old-stories.md, 10)
        assert json.loads(archive.read("world.json"))["topic_history"] == []  # its earlier drafts go only when asked for
    with zipfile.ZipFile(io.BytesIO(export_world_bundle(world_id, drafting_history=True).content)) as archive:
        assert json.loads(archive.read("world.json"))["topic_history"]
    other = f"{world_id}-b"
    import_world_bundle(out, target_world_id=other)
    again, start = _pinned_revision(other)
    theirs = again.canon["place_works"]
    places = {row if isinstance(row, str) else row["id"] for row in again.topology["locations"]}
    assert set(theirs["settlements"]) | set(theirs["places"]) | {row["place"] for row in theirs["place_outcomes"]} <= places
    back = {new: old for new, old in zip(sorted(theirs["settlements"]) + sorted(theirs["places"]), [village, guild])}
    assert replace_identifiers(theirs, back) == section
    assert authored.held(theirs, grounded_world(again, {}, start["starting_location_id"])) == theirs
