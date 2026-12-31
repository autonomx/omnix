"""How a world plays, written in the world editor and published (RQ-4.1; PostgreSQL).

Aurelia (whose people's routines its author wrote) is imported and adopted; its author takes World Forge's draft from
the lore, sets a price, and saves it with
the world. Saving names a newer save, refuses a wrongly shaped draft, and shows what the world lacks. Publishing
republishes the world with the draft and pins its openings to it; the revision they launch from plays the price.
"""
from __future__ import annotations

import importlib.util
import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]

_AURELIA = Path(__file__).resolve().parents[3] / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate"


def _aurelia_bundle() -> bytes:
    spec = importlib.util.spec_from_file_location("aurelia_materialize", _AURELIA / "materialize.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._build_bundle(_AURELIA)


def _pinned_revision(world_id: str):
    """The world revision the "Gateborn: First Light" opening launches from now."""
    from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument

    with unit_of_work() as work:
        context = current_tenant()
        scenario = next(row for row in work.world_library.iter_scenarios(context, world_id=world_id)
                        if "gateborn" in str(row["id"]))
        pinned = dict(work.world_library.list_scenario_revisions(context, str(scenario["id"]))[0]["document"])
        row = work.world_scenarios.get_world_revision(context, world_id, int(pinned["world_revision"]))
        work.rollback()
    return WorldRevisionDocument.model_validate(row["document"]), pinned


def test_an_author_writes_how_the_world_plays_and_the_next_campaign_plays_it(tmp_path, monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.play_section_authoring import (
        PlaySectionsInvalidError,
        draft_play_sections_from_lore,
        publish_play_sections,
        read_play_sections,
        save_play_sections,
    )
    from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    world_id = f"world:aurelia-sections-{uuid.uuid4().hex[:10]}"
    imported = import_world_bundle(_aurelia_bundle(), target_world_id=world_id)
    adopt_shared_world(world_id, bundle_sha256=imported["bundle_sha256"])

    first = read_play_sections(world_id)
    assert not first["saved"] and first["published_revision"] is not None
    lore = {"economy": "authored", "routines": "authored", "knowledge": "authored", "pressures": "authored",
            "bestiary": "authored", "quests": "authored", "fact_effects": "authored", "group_members": "authored",
            "budgets": "derived", "deed_facts": "derived", "place_works": "derived"}
    # Aurelia's author wrote every section: its shops, its people's days and what they know, its pressures, its
    # creatures' numbers and its quests' steps.
    assert first["readiness"]["published"] == lore
    assert first["references"]["people"] and first["references"]["places"]

    drafted = draft_play_sections_from_lore(world_id)["document"]
    provider = drafted["economy"]["providers"][0]
    provider["sells"][0]["price"] = {"gold": 7, "silver": 0, "copper": 0}
    saved = save_play_sections(world_id, expected_content_hash=first["content_hash"], document=drafted)
    assert saved["saved"] and saved["unpublished"] and saved["findings"] == []
    # The written sections are kept as written: what its facts change, which no draft writes, and its group rosters
    # (the guild that brokers work is answered for by its people; guilds-and-fixers.md, 16).
    assert drafted["fact_effects"] and drafted["fact_effects"] == first["document"]["fact_effects"]
    assert saved["readiness"]["draft"] == lore
    assert saved["readiness"]["published"] == lore  # not published yet

    with pytest.raises(ValueError, match="world_play_sections_conflict"):  # written over a newer save
        save_play_sections(world_id, expected_content_hash=first["content_hash"], document=drafted)
    with pytest.raises(PlaySectionsInvalidError) as invalid:
        save_play_sections(world_id, expected_content_hash=saved["content_hash"],
                           document={**drafted, "routines": [{"npc_id": ""}]})
    assert invalid.value.findings and invalid.value.findings[0].startswith("play_section_invalid:routines.0.npc_id:")

    lacking = save_play_sections(world_id, expected_content_hash=saved["content_hash"],
                                 document={**drafted, "routines": [*drafted["routines"], {"npc_id": "npc:nobody"}]})
    assert lacking["findings"] == ["play_section_unknown_person:routines:npc:nobody"]  # kept, and named
    with pytest.raises(ValueError, match="world_play_sections_invalid:play_section_unknown_person"):
        publish_play_sections(world_id)  # a publication refuses it
    saved = save_play_sections(world_id, expected_content_hash=lacking["content_hash"], document=drafted)

    published = publish_play_sections(world_id)
    assert published["saved"] and not published["unpublished"]
    assert published["readiness"]["published"] == lore

    revision, pinned = _pinned_revision(world_id)
    assert revision.revision == published["published_revision"]
    played = session_world_model(revision, SimpleNamespace(starting_location_id=pinned["starting_location_id"]))
    assert played["authorship"]["economy"] == "authored"
    offer = provider["sells"][0]
    priced = next(row for row in played["offers"][provider["provider_id"]]
                  if row["offer_id"] == f"{provider['provider_id']}:{offer['offer_key']}")
    assert priced["price"] == {"gold": 7, "silver": 0, "copper": 0}

    # The world still launches: republishing kept its maps' certified readiness (the blueprints did not change).
    from app.apps.rpg.genesis.worlds.contracts import WorldReleaseDocument
    from app.apps.rpg.genesis.worlds.semantic_validation import release_launch_findings

    with unit_of_work() as work:
        releases = [row for row in work.world_library.list_world_releases(current_tenant(), world_id)
                    if int(row.get("world_revision") or 0) == revision.revision]
        work.rollback()
    release = WorldReleaseDocument.model_validate(max(releases, key=lambda row: int(row["release"]))["document"])
    assert release_launch_findings(revision, release) == ()


def test_a_worlds_professions_are_kept_while_another_section_is_changed(tmp_path, monkeypatch) -> None:
    """professions.md, section 11: written and published, then a save of another section and a draft from before."""
    from app.apps.rpg.genesis.worlds.play_section_authoring import (
        publish_play_sections, read_play_sections, save_play_sections)
    from app.apps.rpg.genesis.worlds.play_section_publication import PLAY_SECTIONS_KEY
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    world_id = f"world:aurelia-trades-{uuid.uuid4().hex[:10]}"
    adopt_shared_world(world_id, bundle_sha256=import_world_bundle(_aurelia_bundle(), target_world_id=world_id)["bundle_sha256"])
    first = read_play_sections(world_id)
    place, bow = first["references"]["places"][0]["id"], next(
        row["id"] for row in first["references"]["items"] if "crossbow" in row["name"].lower())
    section = {
        "trade_words": {"carpentry": "bowyery"},
        "recipes": [{"makes": {"item_id": bow}, "goods": [{"group": "timber", "share": 1000}], "note": "Seasoned a year."}],
        "yields": [{"place": place, "goods": [{"good": "timber"}]}],
        "finds": [{"place": place, "things": [{"item_id": bow, "weight": 2, "once": True}]}]}
    saved = save_play_sections(world_id, expected_content_hash=first["content_hash"],
                               document={**first["document"], "professions": section})
    assert saved["findings"] == [] and saved["unpublished"]
    published = publish_play_sections(world_id)
    written = published["document"]["professions"]
    assert not published["unpublished"] and written["recipes"][0]["note"] == "Seasoned a year."

    other = save_play_sections(world_id, expected_content_hash=published["content_hash"],
                               document={**published["document"], "routines": published["document"]["routines"][1:]})
    assert other["unpublished"] and other["document"]["professions"] == written
    # A draft from before there was such a section, with one recipe added in the editor: the others are still there.
    with unit_of_work() as work:
        world = work.world_scenarios.get_world(current_tenant(), world_id)
        metadata = dict(world["metadata"])
        older = {key: value for key, value in metadata[PLAY_SECTIONS_KEY]["document"].items() if key != "professions"}
        work.world_scenarios.replace_world_metadata(current_tenant(), world_id, {**metadata, PLAY_SECTIONS_KEY: {"document": older}})
        work.commit()
    opened = read_play_sections(world_id)
    assert opened["document"]["professions"] == written and opened["findings"] == []


def test_a_reward_reworded_in_the_editor_is_judged_by_its_new_words(tmp_path, monkeypatch) -> None:
    """after-hollowmere-plan.md, 5: the page asks for the kind of what a publication would carry, not of the old line."""
    from app.apps.rpg.genesis.worlds.entity_authoring import update_world_entity
    from app.apps.rpg.genesis.worlds.play_section_authoring import publish_play_sections, read_play_sections, save_play_sections
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    world_id = f"world:aurelia-rewards-{uuid.uuid4().hex[:10]}"
    adopt_shared_world(world_id, bundle_sha256=import_world_bundle(_aurelia_bundle(), target_world_id=world_id)["bundle_sha256"])
    first = read_play_sections(world_id)
    assert first["findings"] == []
    with unit_of_work() as work:
        topic = next(row for row in work.world_library.list_topics(current_tenant(), world_id) if row["content"].get("quests"))
        work.rollback()
    quest = topic["content"]["quests"][0]
    line = "a lantern that never gutters"
    update_world_entity(world_id, str(topic["topic_id"]), quest["id"], expected_draft_revision=int(topic["draft_revision"]),
                        expected_content_hash=str(topic["content_hash"]), changes={"rewards": [line]})

    finding = f"play_section_unkinded_reward:quests:{quest['id']}:{line}"
    assert finding in read_play_sections(world_id)["findings"]
    with pytest.raises(ValueError, match="play_section_unkinded_reward"):
        publish_play_sections(world_id)
    promise = {"line": line, "kind": "item", "thing": {"id": "item:reward:lantern", "name": "Steady Lantern", "type": "tool"}}
    quests = [{**row, "promises": [promise]} if row["id"] == quest["id"] else row for row in first["document"]["quests"]]
    saved = save_play_sections(world_id, expected_content_hash=first["content_hash"],
                               document={**first["document"], "quests": quests})
    assert saved["findings"] == []
    publish_play_sections(world_id)
    revision, _ = _pinned_revision(world_id)
    published = next(row for row in revision.canon["quests"] if row["id"] == quest["id"])
    assert published["rewards"] == [line]
    assert [row["line"] for row in published["promises"]] == [line]
