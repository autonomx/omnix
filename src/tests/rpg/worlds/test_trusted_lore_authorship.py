from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.genesis.forge.world_forge_authorship_policy import (
    AUTHORED_REQUIRED,
    MACHINE_ALLOWED,
    STRUCTURAL_ONLY,
    field_authorship_policy,
    topic_authorship_policy,
)
from app.apps.rpg.genesis.forge.world_forge_profiles import FieldDefinition
from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument
from app.apps.rpg.genesis.worlds.generation_authorship import AuthorshipValidationError
from app.apps.rpg.genesis.worlds.generation_authorship_runtime import build_generation_artifact, generation_artifacts
from app.apps.rpg.genesis.worlds.generation_authorship_signing import (
    attach_signed_human_authorship,
    attach_signed_llm_authorship,
    attach_signed_partial_llm_authorship,
    harden_and_sign_generation_artifact,
    prove_path_aware_structural_repair,
    validate_signed_authorship,
)
from app.apps.rpg.genesis.worlds.generation_authorship_targeted_signing import harden_and_sign_targeted_artifact
from app.apps.rpg.genesis.worlds.revision_authorship import (
    prepare_direct_world_revision,
    require_revision_authorship,
)


@pytest.fixture(autouse=True)
def signing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "OMNIX_RPG_AUTHORSHIP_SIGNING_KEY",
        "test-only-world-authorship-signing-key-with-more-than-thirty-two-bytes",
    )
    monkeypatch.delenv("RPG_TEST_MODE", raising=False)


def _candidate() -> dict:
    return {
        "topic_id": "places",
        "documents": [],
        "entities": [
            {
                "id": "ent:place:001",
                "kind": "place",
                "name": "The Brass Lantern",
                "short_summary": (
                    "A rain-darkened inn where couriers trade sealed rumours beneath "
                    "the watch of an indebted proprietor."
                ),
                "dossier": {
                    "schema_version": "rpg_world_entity_dossier_v1",
                    "subtitle": "A refuge built on borrowed time",
                    "quote": None,
                    "quick_facts": [{"label": "Room price", "value": "5 silver"}],
                    "sections": [
                        {
                            "id": "overview",
                            "title": "Overview",
                            "paragraphs": [
                                "The Brass Lantern survives by sheltering people who cannot afford to be noticed elsewhere."
                            ],
                        },
                        {
                            "id": "pressures",
                            "title": "Current Pressures",
                            "paragraphs": [
                                "Its proprietor owes protection money to a syndicate that now wants the cellar for clandestine meetings."
                            ],
                        },
                    ],
                    "related_entity_ids": [],
                    "generated_from_legacy": False,
                },
            }
        ],
        "facts": [
            {
                "id": "fact:ent:place:001:room_price",
                "subject": "ent:place:001",
                "predicate": "room_price",
                "object": "5 silver",
                "authority": "generated_proposal",
                "approved_authority": "objective_canon",
                "visibility": "game_master_canon",
                "entity_refs": ["ent:place:001"],
                "topic_id": "places",
                "field_id": "room_price",
                "value_type": "string",
                "semantic_role": "economy",
                "source": "profile_structured_fact_compiler_v2",
                "authorship_class": "machine_structured",
            }
        ],
        "relationships": [],
        "knowledge_rules": [],
        "story_threads": [],
        "provenance": {
            "generator": "structured_world_forge_provider_v1",
            "provider": "lmstudio",
            "model": "qwen-test",
            "raw_response_hash": "a" * 64,
            "raw_response_hash_kind": "provider_response_set",
        },
    }


def _authored() -> tuple[dict, dict]:
    candidate = _candidate()
    artifact = build_generation_artifact(
        candidate,
        run_id="run:test",
        job_id="job:test",
        topic_id="places",
        provider=candidate["provenance"],
        settings={"generator_version": "v1", "prompt_version": "v1"},
    )
    artifact = harden_and_sign_generation_artifact(candidate, artifact)
    return attach_signed_llm_authorship(candidate, artifact), artifact


def test_round_trip_requires_exact_string_hashes_and_server_artifact() -> None:
    authored, artifact = _authored()
    report = validate_signed_authorship(authored)
    assert report["publishable"] is True
    assert set(generation_artifacts(authored)) == {artifact["generation_artifact_id"]}

    mutated = deepcopy(authored)
    mutated["entities"][0]["dossier"]["sections"][0]["paragraphs"][0] += " Changed."
    invalid = validate_signed_authorship(mutated)
    assert invalid["publishable"] is False
    assert {row["path"] for row in invalid["blocked_paths"]} >= {
        "/entities/0/dossier/sections/0/paragraphs/0"
    }


def test_forged_topic_level_provenance_is_not_authorship_proof() -> None:
    candidate = _candidate()
    candidate["provenance"].update(
        {"used_llm": True, "provider_authored_presentation": True}
    )
    report = validate_signed_authorship(candidate)
    assert report["publishable"] is False
    assert any(
        row["code"] in {"trusted_authorship_missing", "server_generation_artifact_missing"}
        for row in report["blocked_paths"]
    )


def test_human_edit_preserves_llm_parent_lineage_without_ai_relabelling() -> None:
    authored, _ = _authored()
    edited = deepcopy(authored)
    edited["entities"][0]["short_summary"] = (
        "A rain-darkened refuge where couriers trade sealed rumours while its owner "
        "struggles beneath syndicate debt."
    )
    mixed = attach_signed_human_authorship(
        edited,
        event_id="humanedit:test",
        prior_candidate=authored,
        edited_llm=True,
    )
    report = validate_signed_authorship(mixed)
    origins = {
        row["path"]: row
        for row in mixed["provenance"]["authorship"]["origin_ledger"]
    }
    assert report["publishable"] is True
    assert origins["/entities/0/short_summary"]["authorship_class"] == "human_edited_llm"
    assert origins["/entities/0/short_summary"]["human_edit_event_id"] == "humanedit:test"
    assert origins["/entities/0/short_summary"]["parent_origin"]["authorship_class"] == "llm_authored"


def test_targeted_regeneration_uses_a_second_artifact_only_for_changed_paths() -> None:
    authored, old_artifact = _authored()
    regenerated = deepcopy(authored)
    path = "/entities/0/short_summary"
    regenerated["entities"][0]["short_summary"] = (
        "A rain-darkened inn where encrypted couriers exchange sealed rumours while "
        "its proprietor bargains for another week of safety."
    )
    new_artifact = build_generation_artifact(
        regenerated,
        run_id="run:targeted",
        job_id="job:targeted",
        topic_id="places",
        provider={
            "generator": "structured_world_forge_provider_v1",
            "provider": "lmstudio",
            "model": "qwen-test",
            "raw_response_hash": "b" * 64,
            "raw_response_hash_kind": "provider_response",
            "transformations": ["targeted_regeneration_merge"],
        },
        authored_paths=(path,),
        parent_artifact_ids=(old_artifact["generation_artifact_id"],),
    )
    new_artifact = harden_and_sign_targeted_artifact(regenerated, new_artifact, authored_paths=(path,))
    merged = attach_signed_partial_llm_authorship(
        regenerated,
        new_artifact,
        llm_paths=(path,),
        prior_candidate=authored,
    )
    report = validate_signed_authorship(merged)
    origins = {
        row["path"]: row
        for row in merged["provenance"]["authorship"]["origin_ledger"]
    }
    assert report["publishable"] is True
    assert report["generation_artifact_count"] == 2
    assert origins[path]["generation_artifact_id"] == new_artifact["generation_artifact_id"]
    assert origins["/entities/0/name"]["generation_artifact_id"] == old_artifact["generation_artifact_id"]
    assert set(generation_artifacts(merged)) == {
        old_artifact["generation_artifact_id"],
        new_artifact["generation_artifact_id"],
    }


def test_partial_regeneration_rejects_uncovered_application_text() -> None:
    authored, old_artifact = _authored()
    changed = deepcopy(authored)
    changed["entities"][0]["short_summary"] = "Provider-authored replacement summary."
    changed["entities"][0]["dossier"]["subtitle"] = "Application-added filler"
    path = "/entities/0/short_summary"
    artifact = build_generation_artifact(
        changed,
        run_id="run:targeted",
        job_id="job:targeted",
        topic_id="places",
        provider={
            "generator": "structured_world_forge_provider_v1",
            "provider": "lmstudio",
            "model": "qwen-test",
            "raw_response_hash": "c" * 64,
        },
        authored_paths=(path,),
        parent_artifact_ids=(old_artifact["generation_artifact_id"],),
    )
    artifact = harden_and_sign_targeted_artifact(changed, artifact, authored_paths=(path,))
    with pytest.raises(AuthorshipValidationError) as raised:
        attach_signed_partial_llm_authorship(
            changed,
            artifact,
            llm_paths=(path,),
            prior_candidate=authored,
        )
    assert raised.value.report["blocked_paths"] == [
        {"path": "/entities/0/dossier/subtitle", "code": "partial_authorship_uncovered_change"}
    ]


def test_structured_fact_value_is_machine_structured_not_lore_prose() -> None:
    authored, _ = _authored()
    origins = {
        row["path"]: row
        for row in authored["provenance"]["authorship"]["origin_ledger"]
    }
    assert "/facts/0/object" not in origins  # no lore, so no author is asked for
    assert validate_signed_authorship(authored)["publishable"]


def test_deterministic_marker_blocks_otherwise_valid_candidate() -> None:
    authored, _ = _authored()
    authored["provenance"]["generator"] = "deterministic_world_forge_v1"
    report = validate_signed_authorship(authored)
    assert report["publishable"] is False
    assert any(
        row["code"] == "deterministic_world_forge_v1"
        for row in report["blocked_paths"]
    )


def test_structural_repair_proves_no_lore_strings_changed() -> None:
    candidate = _candidate()
    proof = prove_path_aware_structural_repair({"response": candidate}, candidate)
    assert proof["non_authoring"] is True
    changed = deepcopy(candidate)
    changed["entities"][0]["dossier"]["sections"][0]["paragraphs"].append(
        "Application-authored filler is forbidden."
    )
    with pytest.raises(AuthorshipValidationError):
        prove_path_aware_structural_repair(candidate, changed)


def test_profile_fields_publish_explicit_authorship_policy() -> None:
    description = FieldDefinition("description", "string", required=True)
    price = FieldDefinition("price", "number")
    location = FieldDefinition(
        "location_id",
        "entity_ref",
        allowed_target_domains=("places",),
    )
    assert field_authorship_policy(description) == AUTHORED_REQUIRED
    assert field_authorship_policy(price) == MACHINE_ALLOWED
    assert field_authorship_policy(location) == STRUCTURAL_ONLY
    policy = topic_authorship_policy((description, price, location))
    assert policy["entity_fields"] == {
        "description": AUTHORED_REQUIRED,
        "price": MACHINE_ALLOWED,
        "location_id": STRUCTURAL_ONLY,
    }


def test_manual_revision_gets_server_created_human_authorship() -> None:
    document = WorldRevisionDocument(
        world_id="world:manual",
        revision=1,
        title="Manual World",
        canon={"summary": "A human-authored world where the old road remembers every traveller."},
    )
    prepared = prepare_direct_world_revision(
        {"id": "world:manual", "source_mode": "manual"}, document
    )
    report = require_revision_authorship(prepared)
    assert prepared.provenance["source"] == "manual_world_authoring"
    assert report["publishable"] is True
    assert prepared.content_hash.startswith("sha256:")


def test_direct_ai_revision_is_rejected_in_favour_of_guarded_generation(monkeypatch) -> None:
    monkeypatch.delenv("RPG_TEST_MODE", raising=False)
    document = WorldRevisionDocument(
        world_id="world:ai",
        revision=1,
        title="AI World",
        canon={"summary": "Client supplied text must not impersonate generated canon."},
    )
    with pytest.raises(ValueError, match="world_revision_requires_guarded_generation"):
        prepare_direct_world_revision(
            {"id": "world:ai", "source_mode": "ai"}, document
        )


def test_unknown_revision_cannot_be_released() -> None:
    revision = WorldRevisionDocument(
        world_id="world:legacy",
        revision=1,
        title="Legacy World",
        canon={"summary": "Unknown inherited prose."},
        provenance={"source": "legacy_import"},
        content_hash="sha256:" + "e" * 64,
    )
    with pytest.raises(ValueError, match="world_revision_authorship_untrusted"):
        require_revision_authorship(revision)
