"""Explicit compilation modes for World Forge drafts and certified releases."""
from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Any, Literal, Mapping, Sequence

from .contracts import WorldRevisionDocument
from .generation_actor_portfolio import actor_portfolio_report
from .generation_audit_stages import two_stage_audit_report
from .generation_conflict_portfolio import conflict_portfolio_report
from .generation_countervailing_powers import countervailing_power_report
from .generation_cross_topic_duplicates import (
    CrossTopicDuplicateFieldCompilationError,
    cross_topic_duplicate_field_report,
)
from .generation_economic_scale import economic_scale_report
from .generation_entity_contamination import entity_identity_contamination_report
from .generation_exact_artifact import (
    PreparedWorldGenerationAudit,
    exact_artifact_binding_report,
    prepare_world_generation_audit_rows,
    require_exact_artifact_binding,
)
from .generation_finding_policy import accepted_reference_concentrations, finding_waiver_policy_report
from .generation_information_locality import information_locality_report
from .generation_local_markets import local_market_report
from .generation_local_narrative import local_narrative_report
from .generation_manifest_references import ManifestReferenceCompilationError, manifest_reference_report
from .generation_mission_portfolio import mission_portfolio_report
from .generation_named_claims import ObjectiveNamedClaimCompilationError, objective_named_claim_report
from .generation_naming_portfolio import NamingPortfolioCompilationError, naming_portfolio_report
from .generation_network_constraints import network_constraint_report
from .generation_ordinary_life import ordinary_life_report
from .generation_profile_dossiers import ProfileDossierCompilationError, profile_dossier_report
from .generation_profile_references import ProfileReferenceCompilationError, profile_reference_report
from .generation_publication import WorldGenerationPublication, compile_world_generation_publication
from .generation_resource_dependencies import resource_dependency_report
from .generation_route_effects import route_effect_report
from .generation_spatial_reachability import SpatialReachabilityCompilationError, spatial_reachability_report
from .generation_starter_bubble_release import StarterBubbleReleaseCompilationError, starter_bubble_release_report
from .generation_starter_core_locations import StarterCoreLocationCompilationError, starter_core_location_report
from .generation_starter_neighbor import StarterNeighborCompilationError, starter_neighbor_report
from .generation_starter_neighbor_artifacts import (
    StarterNeighborArtifactCompilationError,
    starter_neighbor_artifact_report,
)
from .generation_starter_region import StarterRegionCompilationError, starter_region_report
from .generation_starter_topology import StarterTopologyCompilationError, starter_topology_report
from .generation_starting_market import starting_market_report
from .generation_strict_integrity import require_unique_canon_identifiers, strict_integrity_report
from .graph_audit import GraphAudit

WorldGenerationCompilationMode = Literal["diagnostic_draft", "certified_release"]
Report = Mapping[str, Any]


@dataclass(frozen=True)
class WorldGenerationDiagnosticDraft:
    world_revision: WorldRevisionDocument
    certification: Mapping[str, Any]
    artifact_stage: str
    runtime_seed: Mapping[str, Any]
    materialization: Mapping[str, Any]
    playtest_report: Mapping[str, Any]
    mode: Literal["diagnostic_draft"] = "diagnostic_draft"

    def as_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "world_revision": self.world_revision.model_dump(mode="json"),
            "certification": dict(self.certification),
            "artifact_stage": self.artifact_stage,
            "runtime_seed": dict(self.runtime_seed),
            "materialization": dict(self.materialization),
            "playtest_report": dict(self.playtest_report),
        }


@dataclass(frozen=True)
class WorldGenerationCertifiedArtifact:
    publication: WorldGenerationPublication
    mode: Literal["certified_release"] = "certified_release"

    @property
    def world_revision(self) -> WorldRevisionDocument:
        return self.publication.world_revision

    @property
    def certification(self) -> Mapping[str, Any]:
        return self.publication.certification

    def as_dict(self) -> dict[str, Any]:
        return {"mode": self.mode, **self.publication.as_dict()}


def _review_rows(run: Mapping[str, Any], explicit: Sequence[Mapping[str, Any]] | None) -> list[Mapping[str, Any]]:
    if explicit is not None:
        return list(explicit)
    embedded = run.get("_review_results")
    if not isinstance(embedded, Sequence) or isinstance(embedded, (str, bytes)):
        return []
    return [row for row in embedded if isinstance(row, Mapping)]


def with_accepted_concentrations(run: Mapping[str, Any], finding_policy: Mapping[str, Any]) -> Mapping[str, Any]:
    """The run whose context tells the publication's semantic check what its reviewer accepted. Every compile of a
    run's world needs it: one without it refuses a world its reviewer has passed."""

    return _accepting(run, accepted_reference_concentrations(finding_policy))


def as_published_where_it_was_made(run: Mapping[str, Any]) -> Mapping[str, Any]:
    """The run of a world that came published in a bundle without its reviews: its reviewer passed it where it was made,
    so no concentration of its references is held against it here."""
    return _accepting(run, [
        {"topic_id": str(node.get("topic_id") or ""), "field_id": str(field.get("field_id") or "")}
        for node in dict(run.get("graph") or {}).get("nodes") or ()
        for field in dict(node.get("metadata") or {}).get("field_definitions") or ()])


def _accepting(run: Mapping[str, Any], accepted: Sequence[Mapping[str, str]]) -> Mapping[str, Any]:
    context = dict(run.get("context") or {})
    known = dict(context.get("generation_context") or {}).get("accepted_reference_concentrations") or ()
    accepted = [*known, *(row for row in accepted if row not in known)]
    if not accepted:
        return run
    generation_context = {
        **dict(context.get("generation_context") or {}),
        "accepted_reference_concentrations": accepted,
    }
    return {**dict(run), "context": {**context, "generation_context": generation_context}}


def _graph_audits() -> tuple[GraphAudit, ...]:
    """Every audit of a world, in the order a release is held to them. One without an error is advisory.

    Advisory audits (Q-308, owner 2026-12-11) are of how a world reads that no game system plays: the signature
    vocabularies, the portfolios' variety and prose heuristics. Each still runs and is kept in the certification's
    ``advisory_audits``; a failure is listed there and blocks nothing. The starting market's canonical vendor too: no
    system reads ``vendor_inventory_item_ids``; a town's sellers are its population's, stocked from the world's items.
    References, duplicates, the profile dossier, places reaching each other, the starting area and named claims stay
    blocking.
    """
    return (
        GraphAudit("profile_reference_integrity", profile_reference_report, ProfileReferenceCompilationError),
        GraphAudit("profile_dossier_quality", profile_dossier_report, ProfileDossierCompilationError),
        GraphAudit("manifest_reference_closure", manifest_reference_report, ManifestReferenceCompilationError,
                   certified_report=partial(manifest_reference_report, require_binding=True)),
        GraphAudit("cross_topic_duplicate_fields", cross_topic_duplicate_field_report, CrossTopicDuplicateFieldCompilationError),
        GraphAudit("mission_portfolio", mission_portfolio_report),
        GraphAudit("entity_identity_contamination", entity_identity_contamination_report),
        GraphAudit("naming_portfolio", naming_portfolio_report, NamingPortfolioCompilationError),
        GraphAudit("conflict_portfolio", conflict_portfolio_report),
        GraphAudit("actor_portfolio", actor_portfolio_report),
        GraphAudit("network_constraints", network_constraint_report),
        GraphAudit("spatial_reachability", spatial_reachability_report, SpatialReachabilityCompilationError),
        GraphAudit("resource_dependencies", resource_dependency_report),
        GraphAudit("economic_scale", economic_scale_report),
        GraphAudit("ordinary_life", ordinary_life_report),
        GraphAudit("countervailing_powers", countervailing_power_report),
        GraphAudit("local_markets", local_market_report),
        GraphAudit("route_effects", route_effect_report),
        GraphAudit("information_locality", information_locality_report),
        GraphAudit("local_narrative", local_narrative_report),
        GraphAudit("starting_market", starting_market_report),
        GraphAudit("starter_topology", starter_topology_report, StarterTopologyCompilationError),
        GraphAudit("starter_region", starter_region_report, StarterRegionCompilationError),
        GraphAudit("starter_core_locations", starter_core_location_report, StarterCoreLocationCompilationError),
        GraphAudit("starter_neighbor", starter_neighbor_report, StarterNeighborCompilationError),
        GraphAudit("starter_neighbor_artifacts", starter_neighbor_artifact_report, StarterNeighborArtifactCompilationError),
        GraphAudit("starter_bubble_release", starter_bubble_release_report, StarterBubbleReleaseCompilationError),
    )


ADVISORY_AUDITS = frozenset(audit.name for audit in _graph_audits() if audit.error is None)


def _reports(topic_rows: list[Mapping[str, Any]], graph: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    values = {audit.name: audit.report(topic_rows, graph) for audit in _graph_audits()}
    values["strict_integrity"] = strict_integrity_report(topic_rows)
    values["objective_named_claims"] = objective_named_claim_report(topic_rows)
    return values


def _require_certified(topic_rows: list[Mapping[str, Any]], graph: Mapping[str, Any],
                       reports: Mapping[str, Report]) -> None:
    """Raise at the first thing a release may not have. ``reports`` are the ones already computed for these rows."""
    require_unique_canon_identifiers(topic_rows)
    for audit in _graph_audits():
        audit.require(topic_rows, graph, reports.get(audit.name))
    ObjectiveNamedClaimCompilationError.check(reports["objective_named_claims"])


def _advisory_report(reports: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The advisory audits' reports, nested so publication reads no failure in them (it fails a top-level report
    with ``passed`` false)."""
    return {
        "schema_version": "rpg_world_advisory_audits_v1",
        "failed_report_ids": sorted(name for name, report in reports.items() if not bool(report.get("passed"))),
        "reports": {name: dict(report) for name, report in reports.items()},
    }


def _split_advisory(reports: dict[str, Any]) -> dict[str, Any]:
    """Take the advisory audits' reports out of ``reports`` and return them as one advisory report."""
    return _advisory_report({name: reports.pop(name) for name in sorted(ADVISORY_AUDITS) if name in reports})


def _post_normalisation_report(
    reports: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    blocking = {name: report for name, report in reports.items() if name not in ADVISORY_AUDITS}
    failed = sorted(name for name, report in blocking.items() if not bool(report.get("passed")))
    return {
        "schema_version": "rpg_world_post_normalisation_audits_v1",
        "passed": not failed,
        "issues": [
            {
                "code": "post_normalisation_audit_failed",
                "severity": "error",
                "blocking": True,
                "failed_report_ids": failed,
            }
        ] if failed else [],
        "failed_report_ids": failed,
        "reports": {name: dict(report) for name, report in blocking.items()},
        "advisory_audits": _advisory_report(
            {name: report for name, report in reports.items() if name in ADVISORY_AUDITS}),
    }


def _certification(
    base: Mapping[str, Any],
    *,
    mode: WorldGenerationCompilationMode,
    reports: Mapping[str, Report],
    audit_stages: Report,
    finding_policy: Report,
) -> dict[str, Any]:
    payload = {
        **dict(base),
        "compilation_mode": mode,
        **{name: dict(report) for name, report in reports.items()},
        "audit_stages": dict(audit_stages),
        "finding_waiver_policy": dict(finding_policy),
    }
    missing = [str(value) for value in payload.get("missing_requirements") or () if str(value)]
    requirements = {**reports, "post_repair_audit": audit_stages, "finding_waiver_policy": finding_policy}
    for name, report in requirements.items():
        if not bool(report.get("passed")):
            payload["launch_ready"] = False
            missing.append(name)
    payload["missing_requirements"] = list(dict.fromkeys(missing))
    return payload


def _prepare_exact_input(
    *,
    mode: WorldGenerationCompilationMode,
    run: Mapping[str, Any],
    world: Mapping[str, Any],
    topic_rows: list[Mapping[str, Any]],
    starting_location_override: str,
) -> tuple[PreparedWorldGenerationAudit | None, list[Mapping[str, Any]], Mapping[str, Any], str]:
    try:
        prepared = prepare_world_generation_audit_rows(
            run=run,
            world=world,
            topic_rows=topic_rows,
            starting_location_override=starting_location_override,
        )
    except (KeyError, TypeError, ValueError) as exc:
        if mode == "certified_release":
            raise
        return None, topic_rows, dict(run.get("graph") or {}), str(exc)
    return prepared, list(prepared.topic_rows), dict(prepared.graph), ""


def compile_world_generation_artifact(
    *,
    mode: WorldGenerationCompilationMode,
    run: Mapping[str, Any],
    world: Mapping[str, Any],
    topic_rows: list[Mapping[str, Any]],
    revision: int,
    starting_location_override: str = "",
    asset_bindings: Mapping[str, Any] | None = None,
    review_results: Sequence[Mapping[str, Any]] | None = None,
) -> WorldGenerationDiagnosticDraft | WorldGenerationCertifiedArtifact:
    if mode not in {"diagnostic_draft", "certified_release"}:
        raise ValueError(f"unsupported_world_generation_compilation_mode:{mode}")
    graph = dict(run.get("graph") or {})
    reports: dict[str, Any] = _reports(topic_rows, graph)
    advisory = _split_advisory(reports)
    finding_policy = finding_waiver_policy_report(_review_rows(run, review_results))
    run = with_accepted_concentrations(run, finding_policy)
    if mode == "certified_release":
        _require_certified(topic_rows, graph, reports)
    prepared, publication_rows, publication_graph, preparation_error = _prepare_exact_input(
        mode=mode,
        run=run,
        world=world,
        topic_rows=topic_rows,
        starting_location_override=starting_location_override,
    )
    if prepared is not None:
        post_reports = _reports(publication_rows, publication_graph)
        reports["post_normalisation_audits"] = _post_normalisation_report(post_reports)
        if mode == "certified_release":
            _require_certified(publication_rows, publication_graph, post_reports)
    publication = compile_world_generation_publication(
        run=run,
        world=world,
        topic_rows=publication_rows,
        revision=revision,
        starting_location_override=starting_location_override,
        asset_bindings=asset_bindings,
    )
    if prepared is None:
        binding = {
            "schema_version": "rpg_world_exact_artifact_binding_v1",
            "passed": True,
            "skipped": True,
            "issues": [],
            "checks": {"prepared_input_available": False},
            "preparation_error": preparation_error,
        }
    else:
        binding = exact_artifact_binding_report(prepared, publication)
    reports["exact_artifact_binding"] = binding
    if mode == "certified_release":
        require_exact_artifact_binding(binding)
    consistency = publication.certification.get("consistency_report")
    audit_stages = two_stage_audit_report(
        topic_rows,
        dict(consistency) if isinstance(consistency, Mapping) else None,
        default_post_passed=bool(publication.certification.get("launch_ready")),
    )
    certification = _certification(
        publication.certification,
        mode=mode,
        reports=reports,
        audit_stages=audit_stages,
        finding_policy=finding_policy,
    )
    certification["advisory_audits"] = advisory
    if mode == "certified_release":
        return WorldGenerationCertifiedArtifact(
            publication=WorldGenerationPublication(
                world_revision=publication.world_revision,
                world_release=publication.world_release,
                certification=certification,
            )
        )
    release = publication.world_release
    return WorldGenerationDiagnosticDraft(
        world_revision=publication.world_revision,
        certification=certification,
        artifact_stage=str(release.artifact_stage),
        runtime_seed=dict(release.runtime_seed),
        materialization=dict(release.materialization),
        playtest_report=dict(release.playtest_report),
    )


def compile_world_generation_diagnostic_draft(**kwargs: Any) -> WorldGenerationDiagnosticDraft:
    artifact = compile_world_generation_artifact(mode="diagnostic_draft", **kwargs)
    if not isinstance(artifact, WorldGenerationDiagnosticDraft):
        raise AssertionError("diagnostic_compilation_returned_release")
    return artifact


def compile_world_generation_certified_artifact(**kwargs: Any) -> WorldGenerationCertifiedArtifact:
    artifact = compile_world_generation_artifact(mode="certified_release", **kwargs)
    if not isinstance(artifact, WorldGenerationCertifiedArtifact):
        raise AssertionError("certified_compilation_returned_draft")
    return artifact


__all__ = [
    "ADVISORY_AUDITS",
    "WorldGenerationCertifiedArtifact",
    "WorldGenerationCompilationMode",
    "WorldGenerationDiagnosticDraft",
    "compile_world_generation_artifact",
    "compile_world_generation_certified_artifact",
    "compile_world_generation_diagnostic_draft",
]
