"""A forged world publishes and plays: Q-308's advisory audits, the profile dossier and item fields, and places that
reach each other (docs/rpg/design/world-forge.md)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.genesis.forge import world_forge_presentation
from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_profile_generation import _cyberpunk_profile
from app.apps.rpg.genesis.forge.world_forge_profile_graph import build_profile_topic_graph
from app.apps.rpg.genesis.worlds import generation_compilation
from app.apps.rpg.genesis.worlds.generation_manifest_references import manifest_reference_issues
from app.apps.rpg.genesis.worlds.generation_profile_dossiers import profile_dossier_issues
from app.apps.rpg.genesis.worlds.generation_spatial_reachability import (
    SpatialReachabilityCompilationError,
    require_spatial_reachability,
    spatial_reachability_report,
)
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.place_connections import completed_connections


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
