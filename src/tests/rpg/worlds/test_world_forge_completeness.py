"""A forged world publishes and plays: Q-308's advisory audits, the profile dossier and item fields, and places that
reach each other (docs/rpg/design/world-forge.md)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.genesis.forge import world_forge_presentation
from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_profile_generation import _cyberpunk_profile
from app.apps.rpg.genesis.forge.world_forge_profile_graph import build_profile_topic_graph
from app.apps.rpg.genesis.worlds import generation_compilation, generation_named_claims
from app.apps.rpg.genesis.worlds.generation_finding_policy import finding_severity
from app.apps.rpg.genesis.worlds.generation_manifest_binding import realigned_structured_fact_ids
from app.apps.rpg.genesis.worlds.generation_manifest_references import manifest_reference_issues
from app.apps.rpg.genesis.worlds.generation_profile_dossiers import profile_dossier_issues
from app.apps.rpg.genesis.worlds.generation_spatial_reachability import (
    SpatialReachabilityCompilationError,
    require_spatial_reachability,
    spatial_reachability_report,
)
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.place_connections import completed_connections
from app.apps.rpg.genesis.worlds.topic_overview_document import overview_document


def test_every_advisory_audit_is_a_registered_audit() -> None:
    names = {name for name, _report, _require in generation_compilation._graph_audits()}
    assert generation_compilation.ADVISORY_AUDITS <= names
    # What stays blocking (Q-308): references, duplicates, the dossier, reachability, the starting area.
    assert {"profile_dossier_quality", "manifest_reference_closure", "cross_topic_duplicate_fields",
            "spatial_reachability", "starter_topology", "starter_bubble_release"}.isdisjoint(
        generation_compilation.ADVISORY_AUDITS)


def test_the_certified_gate_skips_an_advisory_audit_and_runs_a_blocking_one(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[str] = []

    def failing(name: str) -> Any:
        def require(_rows: Any, _graph: Any) -> None:
            ran.append(name)
            raise ValueError(name)
        return require

    monkeypatch.setattr(generation_compilation, "_graph_audits", lambda: (
        ("actor_portfolio", lambda *_: {}, failing("actor_portfolio")),
        ("spatial_reachability", lambda *_: {}, failing("spatial_reachability")),
    ))
    monkeypatch.setattr(generation_compilation, "require_unique_canon_identifiers", lambda _rows: None)
    with pytest.raises(ValueError, match="spatial_reachability"):
        generation_compilation._require_certified([], {})
    assert ran == ["spatial_reachability"]


def test_advisory_reports_are_nested_where_publication_reads_no_failure() -> None:
    reports: dict[str, Any] = {"actor_portfolio": {"passed": False}, "spatial_reachability": {"passed": True}}
    advisory = generation_compilation._split_advisory(reports)
    assert reports == {"spatial_reachability": {"passed": True}}
    assert advisory["failed_report_ids"] == ["actor_portfolio"]
    assert "passed" not in advisory
    post = generation_compilation._post_normalisation_report({"actor_portfolio": {"passed": False},
                                                               "spatial_reachability": {"passed": True}})
    assert post["passed"] is True
    assert post["advisory_audits"]["failed_report_ids"] == ["actor_portfolio"]


def _places(*rows: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"topic_id": "places", "candidate": {"topic_id": "places", "entities": list(rows)}}]


_GRAPH = {"nodes": [{"topic_id": "places", "metadata": {"spatial_route_contract": {"required": True}}}],
          "metadata": {"spatial_route_contract": {"minimum_route_count": 1}}}


def test_a_route_signature_does_not_block_but_a_place_out_of_reach_does() -> None:
    joined = _places({"id": "place:a", "connected_place_ids": ["place:b"], "travel_route_signature": "a sentence"},
                     {"id": "place:b", "connected_place_ids": ["place:a"], "travel_route_signature": {}})
    report = spatial_reachability_report(joined, _GRAPH)
    assert report["passed"] is True
    assert report["issues"] and not any(issue["blocking"] for issue in report["issues"])
    require_spatial_reachability(joined, _GRAPH)

    apart = _places({"id": "place:a", "connected_place_ids": [], "travel_route_signature": {}},
                    {"id": "place:b", "connected_place_ids": [], "travel_route_signature": {}})
    assert spatial_reachability_report(apart, _GRAPH)["passed"] is False
    with pytest.raises(SpatialReachabilityCompilationError, match="spatial_graph_disconnected"):
        require_spatial_reachability(apart, _GRAPH)


def test_places_in_pieces_are_joined_within_their_region_first_then_to_the_floor() -> None:
    places = [
        {"id": "p1", "region_id": "r1", "connected_place_ids": ["p9", "p1"]},
        {"id": "p2", "region_id": "r2", "connected_place_ids": []},
        {"id": "p3", "region_id": "r1"},
        {"id": "p4", "region_id": "r2", "connected_place_ids": ["p2"]},
    ]
    rows, added = completed_connections(places, 4)
    # Unknown and self targets are dropped; p1-p3 (one region) joins before any road across regions.
    assert added[0] == ("p1", "p3")
    assert len(added) == 3
    connected = {row["id"]: row["connected_place_ids"] for row in rows}
    assert connected["p1"][0] == "p3"
    assert all(connected.values())
    edges = {tuple(sorted((source, target))) for source, targets in connected.items() for target in targets}
    assert len(edges) == 4

    whole, none_added = completed_connections([{"id": "a", "connected_place_ids": ["b"]}, {"id": "b"}], 1)
    assert none_added == [] and whole[1] == {"id": "b"}


def _node(topic_id: str) -> CampaignTopicNode:
    graph = build_profile_topic_graph(_cyberpunk_profile(), campaign_template="test", depth="quick")
    return next(node for node in graph.nodes if node.topic_id == topic_id)


def test_actors_groups_places_and_items_ask_for_what_their_systems_read() -> None:
    def fields(topic_id: str) -> dict[str, dict[str, Any]]:
        return {row["field_id"]: row for row in _node(topic_id).metadata["field_definitions"]}

    actors = fields("actors")
    for field in ("appearance", "personality", "backstory", "speech_style", "motives", "secrets"):
        assert actors[field]["required"] is True
    assert fields("groups")["values"]["required"] is True
    assert fields("places")["sensory_profile"]["required"] is True
    items = fields("equipment_vehicles")
    assert "pistol" in items["item_kind"]["enum_values"] and "goods" not in items["item_kind"]["enum_values"]
    assert items["rarity"]["enum_values"] == ["common", "uncommon", "rare", "epic", "legendary"]


def test_a_forged_person_and_group_take_their_profile_lists_from_the_contract_fields() -> None:
    facts = ({"field_id": "goal", "object": "Clear her brother's debt."}, {"field_id": "group_ids", "object": ["g:1"]},
             {"field_id": "motives", "object": {"a": "Family"}})
    person = world_forge_presentation._canonical_entity(_node("actors"), {"id": "a:1", "name": "Ines"}, facts)
    assert person["goals"] == ["Clear her brother's debt."]
    assert person["faction_ids"] == ["g:1"]
    assert person["known_facts"] == []
    assert person["motives"] == {"a": "Family"}  # a structured fact is never rewritten
    group = world_forge_presentation._canonical_entity(
        _node("groups"), {"id": "g:1"}, ({"field_id": "current_objective", "object": "Hold the docks."},))
    assert group["goals"] == ["Hold the docks."]


def test_the_dossier_audit_reads_a_list_written_as_an_object() -> None:
    graph = {"metadata": {"resolved_profile": {"domains": [{"domain_id": "groups"}]}}}
    rows = [{"topic_id": "groups", "candidate": {"entities": [
        {"id": "g:1", "kind": "group", "name": "Dock Union", "values": {"1": "Solidarity"}, "goals": ["Hold"]}]}}]
    assert profile_dossier_issues(rows, graph) == ()


def test_a_dossier_s_source_facts_and_a_fact_s_field_are_not_entity_references() -> None:
    rows = [{"topic_id": "quests", "candidate": {
        "entities": [{"id": "q:1", "presentation_source_fact_ids": ["fact:q_1:giver_id"]}],
        "facts": [{"id": "fact:q_1:giver_id", "subject": "q:1", "field_id": "giver_id"}]}}]
    codes = {issue.code for issue in manifest_reference_issues(rows, {})}
    assert "unresolved_canonical_entity_reference" not in codes


def test_a_forged_item_plays_as_its_kind_and_a_person_answers_for_their_first_group() -> None:
    canon = {"entities": [
        {"id": "e:1", "kind": "equipment", "name": "Needle Pistol", "item_kind": "pistol", "rarity": "uncommon"},
        {"id": "e:2", "kind": "equipment", "name": "Odd Box", "item_kind": "not-a-kind"},
        {"id": "a:1", "kind": "actor", "name": "Ines", "group_ids": ["g:1", "g:2"]},
    ]}
    items = {row["id"]: row for row in lore_rows(canon, "items")}
    assert items["e:1"]["kind"] == "pistol" and items["e:1"]["rarity"] == "uncommon"
    assert "kind" not in items["e:2"]
    assert lore_rows(canon, "characters")[0]["group_id"] == "g:1"


def _claims(text: str, aliases: dict[str, set[str]]) -> dict[str, str]:
    found = generation_named_claims._extract_claims(
        text, subject_id="a:1", path="history", source_section="history", assertion_mode="objective", aliases=aliases)
    return {claim.mentioned_name: claim.resolution for claim in found}


def test_a_name_ends_with_its_sentence_and_a_short_form_names_its_one_entity() -> None:
    aliases = {"sundering of oathstone": {"h:1"}, "silent winter of sealed holds": {"h:2"},
               "silent winter of the north": {"h:3"}}
    assert _claims("She came south after the Sundering. She never went back.", aliases) == {"Sundering": "resolved"}
    # Two events begin "Silent Winter of ...": the short form names neither.
    assert _claims("They met during the Silent Winter, and parted.", aliases) == {"Silent Winter": "unresolved"}


def test_a_fact_named_for_the_provider_id_takes_its_entity_s_id_everywhere() -> None:
    topic = {"topic_id": "regions",
             "entities": [{"id": "ent:regions:001", "presentation_source_fact_ids": ["fact:ent_region_001:name"]}],
             "facts": [{"id": "fact:ent_region_001:name", "subject": "ent:regions:001", "field_id": "name",
                        "object": "The Reach"},
                       {"id": "fact:ent_regions_001:climate", "subject": "ent:regions:001", "field_id": "climate"}],
             "knowledge_rules": [{"id": "kr:regions:001", "evidence_id": "fact:ent_region_001:name"}]}
    realigned, renames = realigned_structured_fact_ids(topic)
    assert renames == {"fact:ent_region_001:name": "fact:ent_regions_001:name"}
    assert realigned["facts"][0]["id"] == "fact:ent_regions_001:name"
    assert realigned["facts"][0]["object"] == "The Reach"
    assert realigned["entities"][0]["presentation_source_fact_ids"] == ["fact:ent_regions_001:name"]
    assert realigned["knowledge_rules"][0]["evidence_id"] == "fact:ent_regions_001:name"
    assert realigned_structured_fact_ids(realigned) == (realigned, {})


def test_a_presented_entity_keeps_its_manifest_slot() -> None:
    entity = world_forge_presentation._canonical_entity(
        _node("places"), {"id": "ent:places:001", "manifest_slot_id": "slot:places:001"}, ())
    assert entity["manifest_slot_id"] == "slot:places:001"


def test_a_topic_without_a_page_gets_one_from_its_entities_summaries_as_hidden_as_they_are() -> None:
    entities = [{"id": "t:1", "visibility": "game_master_canon", "short_summary": "A wolf that hunts in the fog.",
                 "secrets": ["It was once a man."]},
                {"id": "t:2", "visibility": "game_master_canon", "short_summary": "  Barrow  wights. "},
                {"id": "t:3", "visibility": "game_master_canon"}]
    page = overview_document("threats", "Threats and Creatures", entities)
    assert page is not None
    assert page["document_id"] == "doc:threats:overview"
    assert page["title"] == "Threats and Creatures"
    assert page["full_text"] == "A wolf that hunts in the fog.\n\nBarrow wights."
    assert page["entities"] == ["t:1", "t:2"]
    assert page["visibility"] == "game_master_canon"
    assert "once a man" not in str(page)
    mixed = overview_document("x", "", [{"id": "a", "visibility": "public", "short_summary": "A."},
                                         {"id": "b", "visibility": "learned", "short_summary": "B."}])
    assert mixed is not None and mixed["visibility"] == "game_master_canon" and mixed["title"] == "X"
    assert overview_document("x", "X", [{"id": "a"}]) is None


def test_a_reviewed_structural_recovery_may_be_waived_but_a_stand_in_may_not() -> None:
    assert finding_severity({"code": "structured_recovery_same_model_extraction"}) == "warning"
    assert finding_severity({"code": "minimum_viability_review"}) == "error"


def _revision(number: int, starter: dict[str, Any] | None = None) -> dict[str, Any]:
    provenance = {"source": "durable_world_generation", **({"starter_bubble": starter} if starter else {})}
    return {"revision": number, "content_hash": f"sha256:{number}", "document": {"provenance": provenance}}


def test_an_opening_is_promoted_again_from_a_world_published_since(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import contextmanager
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds import launch_repair_service

    promoted = {"starting_location_id": "place:1", "source_world_revision": 2}
    revisions = [_revision(1), _revision(2), _revision(3, promoted)]
    release = {"world_revision": 3, "release": 1, "release_hash": "h", "document": {
        "certification": {"launch_ready": True}}}

    @contextmanager
    def work(_database: Any = None) -> Any:
        yield SimpleNamespace(rollback=lambda: None, world_library=SimpleNamespace(
            list_world_revisions=lambda _context, _world: revisions,
            list_world_releases=lambda _context, _world: [release]))

    monkeypatch.setattr(launch_repair_service, "unit_of_work", work)
    monkeypatch.setattr(launch_repair_service, "current_tenant", lambda: None)

    def found() -> dict[str, Any] | None:
        return launch_repair_service._existing_ready_promotion(
            "world:1", starting_location_id="place:1", play_sections="", database=None)

    assert found() is not None and found()["world_revision"] == 3
    revisions.append(_revision(4))  # the world generated and published again
    assert found() is None


def test_a_forged_quest_says_what_it_asks_and_gives() -> None:
    canon = {"entities": [{"id": "q:1", "kind": "quest", "name": "The Tally", "location_ids": ["p:1"],
                           "objectives": {"primary": "Reconcile the notches.", "secondary": ["Find the buyer."]},
                           "rewards": {"standing": "A seat at the reading.", "silver": "A share of the purse."}},
                          {"id": "q:2", "kind": "quest", "name": "The Cairn", "objectives": ["Read the gate-log."],
                           "rewards": ["A sealed pass."]}]}
    first, second = lore_rows(canon, "quests")
    assert (first["objective"], first["rewards"]) == ("Reconcile the notches.",
                                                      ["A seat at the reading.", "A share of the purse."])
    assert (second["objective"], second["rewards"]) == ("Read the gate-log.", ["A sealed pass."])


def test_a_part_of_a_place_out_of_doors_lies_in_its_place_s_region() -> None:
    from app.apps.rpg.genesis.worlds.published_world_setup import published_locations

    canon = {"entities": [{"id": "r:1", "kind": "region", "name": "The Reach"},
                          {"id": "p:1", "kind": "place", "name": "Ford", "region_id": "r:1"}]}
    topology = {"locations": [{"id": "p:1"}, {"id": "p:1:interior"}, {"id": "p:1:outskirts"},
                              {"id": "p:1:outskirts:frontier"}, {"id": "p:2", "name": "Elsewhere"}]}
    regions = {row["id"]: row["region_id"] for row in published_locations(canon, topology)}
    assert regions == {"p:1": "r:1", "p:1:interior": "", "p:1:outskirts": "r:1", "p:1:outskirts:frontier": "r:1",
                       "p:2": ""}


def test_a_forged_threat_and_pressure_choose_how_they_play_from_the_game_s_lists() -> None:
    from typing import get_args

    from app.apps.rpg.genesis.forge.world_forge_profile_generation import _core_domains
    from app.apps.rpg.genesis.worlds.published_world_setup import _THREAT_STATS
    from app.apps.rpg.genesis.worlds.world_play_sections import WorldPressure
    from app.apps.rpg.rules.creature_kinds import THREAT_LEVELS
    from app.apps.rpg.rules.pressures import ENCOUNTER_FLOOR, INTENSITIES, REGION_DIMENSIONS

    assert set(THREAT_LEVELS) == set(_THREAT_STATS)  # each rating has its numbers
    assert REGION_DIMENSIONS == get_args(WorldPressure.model_fields["dimension"].annotation)
    # Simmering troubles keep the roads quiet; pressing and boiling ones make them dangerous.
    assert INTENSITIES["simmering"] <= ENCOUNTER_FLOOR < INTENSITIES["pressing"] < INTENSITIES["boiling"]
    [pressures] = [domain for domain in _core_domains() if domain.domain_id == "pressures"]
    fields = {field.field_id: field for field in pressures.fields}
    assert fields["region_id"].required and fields["region_id"].allowed_target_domains == ("regions",)
    assert fields["region_dimension"].enum_values == REGION_DIMENSIONS
    assert fields["intensity"].enum_values == tuple(INTENSITIES)
    assert "regions" in pressures.dependencies


_PRESSURED = {
    "entities": {
        "reg:marsh": {"id": "reg:marsh", "kind": "region", "name": "The Marsh"},
        "reg:peaks": {"id": "reg:peaks", "kind": "region", "name": "The Peaks"},
        "place:ford": {"id": "place:ford", "kind": "location", "name": "The Ford", "region_id": "reg:peaks"},
        "thr:lurker": {"id": "thr:lurker", "kind": "threat", "name": "Bog Lurker", "threat_level": "high",
                       "region_ids": ["reg:marsh"]},
        "thr:hawk": {"id": "thr:hawk", "kind": "threat", "name": "Crag Hawk", "threat_level": "low",
                     "region_ids": ["reg:peaks"]},
        "prs:tolls": {"id": "prs:tolls", "kind": "pressure", "name": "The Marsh Tolls", "region_id": "reg:marsh",
                      "region_dimension": "trade_access", "intensity": "boiling",
                      "short_summary": "Bandit tolls choke the causeway."},
        "prs:feud": {"id": "prs:feud", "kind": "pressure", "name": "The Feud", "place_ids": ["place:ford"],
                     "intensity": "simmering"},
        "qst:causeway": {"id": "qst:causeway", "kind": "quest", "name": "Clear the Causeway",
                         "local_pressure_ids": ["prs:tolls"]},
    },
}


def test_a_forged_pressure_plays_in_its_region_as_hard_as_it_presses() -> None:
    from app.apps.rpg.genesis.worlds.published_pressures import lore_pressures, pressure_planning

    tolls, feud = lore_pressures(_PRESSURED)
    assert (tolls.region_id, tolls.dimension, tolls.severity) == ("reg:marsh", "trade_access", 65.0)
    # Eased by the quest that names it, and on the roads by felling its own region's creatures only.
    assert [(lever.action, lever.amount) for lever in tolls.levers] == [
        ("quest:qst:causeway", 15.0), ("defeat:thr:lurker", 8.0)]
    # A pressure that names no region lies in its first place's; one that names no dimension bears on the peace.
    assert (feud.region_id, feud.dimension, feud.severity, feud.levers) == (
        "reg:peaks", "political_stability", 30.0, ())
    planning, source = pressure_planning(_PRESSURED)
    plan = {row["pressure_id"]: row for row in planning["pressure_plan"]["pressures"]}
    # The world's own troubles, then its roads' danger from its creatures (a high threat: above the floor).
    assert source == "derived" and {"prs:tolls", "prs:feud", "pressure:roads:marsh", "pressure:roads:peaks"} <= set(plan)
    assert plan["pressure:roads:marsh"]["severity"] == 55.0


def test_places_on_the_roads_to_a_crossroads_town_are_no_suspicious_concentration() -> None:
    from app.apps.rpg.genesis.forge import world_forge_semantic_quality
    from app.apps.rpg.genesis.forge.world_forge_profile_graph import _SPATIAL_FIELDS

    [roads] = [field for field in _SPATIAL_FIELDS if field.field_id == "connected_place_ids"]
    assert roads.semantic_role in world_forge_semantic_quality._REFERENCE_CONCENTRATION_EXEMPT_ROLES
