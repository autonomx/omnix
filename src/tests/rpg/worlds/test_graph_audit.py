"""An audit gives one report; the registry's gate reads that report, and a world issue is saved in one form."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.genesis.worlds import generation_compilation
from app.apps.rpg.genesis.worlds.generation_named_claims import ObjectiveNamedClaimCompilationError
from app.apps.rpg.genesis.worlds.generation_naming_portfolio import NamingPortfolioCompilationError
from app.apps.rpg.genesis.worlds.generation_starter_region import StarterRegionCompilationError
from app.apps.rpg.genesis.worlds.graph_audit import GraphAudit, GraphAuditError, WorldIssue, ordered
from app.apps.rpg.genesis.worlds.signature_contract import contract_domains, field_domains, signature_payload


def _report(*issues: WorldIssue) -> dict[str, Any]:
    return {"passed": not any(issue.blocking for issue in issues), "issues": [issue.as_dict() for issue in issues]}


def test_an_issue_is_saved_with_its_subject_after_its_code() -> None:
    saved = WorldIssue("gap", "a.b", "A gap.", {"count": 1}, subject={"topic_id": "places", "place_id": "p1"}).as_dict()
    assert list(saved.items()) == [("code", "gap"), ("topic_id", "places"), ("place_id", "p1"), ("path", "a.b"),
                                   ("message", "A gap."), ("evidence", {"count": 1}), ("severity", "error"),
                                   ("blocking", True)]
    assert WorldIssue("gap", "", "", {}, blocking=False).as_dict()["severity"] == "warning"


def test_issues_are_ordered_by_code_subject_and_path_and_the_last_of_each_is_kept() -> None:
    first, again = WorldIssue("b", "x", "first", {}), WorldIssue("b", "x", "again", {})
    other, early = WorldIssue("b", "a", "", {}, subject={"id": "z"}), WorldIssue("a", "z", "", {})
    assert ordered([first, other, again, early]) == (early, again, other)


def test_the_message_is_the_code_then_each_issue_s_fields() -> None:
    issues = [{"code": "gap", "path": "a.b"}, {"code": "loop", "path": "c"}]
    error = StarterRegionCompilationError(issues)
    assert str(error) == "starter_region_integrity_failed:gap:a.b;loop:c"
    assert error.as_dict() == {"ok": False, "code": "starter_region_integrity_failed", "issues": issues}
    assert isinstance(error, ValueError)


def test_a_field_can_carry_a_format() -> None:
    ratio = NamingPortfolioCompilationError([{"code": "dominant", "token": "ash", "count": 3, "entity_ratio": 2 / 3}])
    assert str(ratio) == "naming_portfolio_integrity_failed:dominant:ash:3:0.6667"
    named = ObjectiveNamedClaimCompilationError(
        [{"code": "unresolved", "subject_id": "npc_1", "predicate": "rules", "mentioned_name": "Ash"}])
    assert str(named) == "objective_named_claim_integrity_failed:unresolved:npc_1:rules:Ash"


def test_a_gate_is_its_report_read_again_and_names_only_what_blocks() -> None:
    blocking, warning = WorldIssue("gap", "a", "", {}), WorldIssue("thin", "b", "", {}, blocking=False)
    StarterRegionCompilationError.check(_report(warning))
    with pytest.raises(StarterRegionCompilationError) as raised:
        StarterRegionCompilationError.check(_report(blocking, warning))
    assert str(raised.value) == "starter_region_integrity_failed:gap:a"


def test_an_audit_without_an_error_is_advisory_and_the_report_already_made_is_not_made_again() -> None:
    made: list[str] = []

    def failed(*_: Any) -> dict[str, Any]:
        made.append("report")
        return _report(WorldIssue("gap", "a", "", {}))

    GraphAudit("advisory", failed).require([], {})
    assert made == []
    with pytest.raises(StarterRegionCompilationError):
        GraphAudit("blocking", failed, StarterRegionCompilationError).require([], {}, failed())
    assert made == ["report"]
    with pytest.raises(StarterRegionCompilationError):
        GraphAudit("stricter", lambda *_: _report(), StarterRegionCompilationError, failed).require([], {}, _report())


def test_every_registered_audit_has_a_unique_name_and_q_308_s_fourteen_are_advisory() -> None:
    audits = generation_compilation._graph_audits()
    assert len({audit.name for audit in audits}) == len(audits) == 26
    assert generation_compilation.ADVISORY_AUDITS == {
        "actor_portfolio", "conflict_portfolio", "countervailing_powers", "economic_scale",
        "entity_identity_contamination", "information_locality", "local_markets", "local_narrative",
        "mission_portfolio", "network_constraints", "ordinary_life", "resource_dependencies", "route_effects",
        "starting_market"}


def test_each_audit_module_s_error_is_a_graph_audit_error() -> None:
    import importlib
    import inspect
    from pathlib import Path

    folder = Path(generation_compilation.__file__).parent
    errors = []
    for path in sorted(folder.glob("generation_*.py")):
        module = importlib.import_module(f"app.apps.rpg.genesis.worlds.{path.stem}")
        errors += [value for name, value in vars(module).items()
                   if name.endswith("CompilationError") and inspect.isclass(value) and value.__module__ == module.__name__]
    shells = [error.__name__ for error in errors if not issubclass(error, GraphAuditError)]
    # The duplicate-canon gate lists its duplicates, not issues, and keeps its own message.
    assert shells == ["DuplicateCanonCompilationError"]


def test_a_signature_contract_names_its_topics_by_the_node_or_by_the_graph() -> None:
    graph = {"metadata": {"route_contract": {"domain_ids": ["places", ""]}},
             "nodes": [{"topic_id": "roads", "metadata": {"route_contract": {"required": True}}},
                       {"topic_id": "people", "metadata": {"route_contract": {"required": False},
                                                           "field_definitions": [{"field_id": "trade"}]}}]}
    assert contract_domains(graph, "route_contract") == {"places", "roads"}
    assert field_domains(graph, "trade") == {"people"}
    assert contract_domains(None, "route_contract") == field_domains(None, "trade") == set()


def test_a_signature_is_read_whole_or_not_at_all() -> None:
    parts = ("price_level", "staple")
    assert signature_payload({"price_level": "High", "staple": "barley"}, "local_market", parts) == (
        {"price_level": "high", "staple": "barley"}, ())
    assert signature_payload("dear", "local_market", parts) == (None, ("local_market_signature_must_be_object",))
    assert signature_payload({"price_level": "x" * 65, "staple": "all"}, "local_market", parts, refused={"all"})[1] == (
        "local_market_component_invalid:price_level", "local_market_component_unbounded:staple")
    assert signature_payload({"staple": "all"}, "ordinary_life", parts, refused={"all"}, refused_as="abstract_only") == (
        None, ("ordinary_life_component_required:price_level", "ordinary_life_component_abstract_only:staple"))
