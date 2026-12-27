"""Fail-closed publication guard for durable World Forge runs."""
from __future__ import annotations

import json
from collections import Counter
from typing import Any, Mapping

from app.security.tenant_context import current_tenant
from app.persistence.unit_of_work import unit_of_work

from .generation_authorship_policy_signing import validate_policy_bound_authorship
from .generation_certified_publication import publish_certified_world_generation as _publish_certified
from .generation_test_mode import deterministic_world_forge_test_mode
from .topic_authoring import edited_from

_NON_GENERATION_CATEGORIES = {"compiler", "audit", "index", "bootstrap"}


class WorldGenerationRequiresReviewError(ValueError):
    def __init__(self, report: Mapping[str, Any]) -> None:
        self.report = dict(report)
        super().__init__(
            "world_generation_requires_review:"
            + json.dumps(self.report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        )


def _reason_counts(results: list[Mapping[str, Any]]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for result in results:
        for code in dict(result.get("validation") or {}).get("reason_codes") or ():
            counts[str(code)] += 1
    return dict(sorted(counts.items()))


def _generation_nodes(run: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    graph = dict(run.get("graph") or {})
    rows = tuple(
        dict(row)
        for row in graph.get("nodes") or ()
        if isinstance(row, Mapping)
        and str(row.get("category") or "lore") not in _NON_GENERATION_CATEGORIES
        and str(row.get("topic_id") or "")
    )
    if rows:
        return rows
    return tuple(
        {"topic_id": str(topic_id), "category": "lore", "dependencies": []}
        for topic_id in dict(run.get("context") or {}).get("target_topic_ids") or ()
        if str(topic_id)
    )


def _review_decisions(run: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    lineage = dict(run.get("lineage") or {})
    value = lineage.get("review_decisions")
    if not isinstance(value, Mapping):
        value = dict(run.get("plan") or {}).get("review_decisions")
    return {
        str(key): dict(row)
        for key, row in dict(value or {}).items()
        if isinstance(row, Mapping)
    }


def _test_fixture_exempt(content: Mapping[str, Any]) -> bool:
    if not deterministic_world_forge_test_mode():
        return False
    provenance = content.get("provenance")
    provenance = dict(provenance) if isinstance(provenance, Mapping) else {}
    return bool(provenance.get("deterministic_fixture_only")) or str(
        provenance.get("generator") or ""
    ).startswith("deterministic_")


def _authorship_reports(
    nodes: tuple[dict[str, Any], ...],
    *,
    authoring: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for node in nodes:
        topic_id = str(node.get("topic_id") or "")
        topic = authoring.get(topic_id)
        if topic is None or str(topic.get("status") or "") != "ready":
            continue
        content = topic.get("content")
        if not isinstance(content, Mapping):
            reports.append(
                {
                    "topic_id": topic_id,
                    "publishable": False,
                    "blocked_paths": [{"path": "/", "code": "topic_content_missing"}],
                }
            )
            continue
        if _test_fixture_exempt(content):
            continue
        metadata = node.get("metadata")
        metadata = dict(metadata) if isinstance(metadata, Mapping) else {}
        policy = metadata.get("authorship_policy")
        policy = dict(policy) if isinstance(policy, Mapping) else {}
        # A node without a policy (an older run kept no graph) is held to the one its own ledger was signed with.
        report = validate_policy_bound_authorship(content, policy=policy)
        if not report["publishable"]:
            reports.append({"topic_id": topic_id, **report})
    return reports


def publication_review_report(
    run_id: str,
    *,
    database: Any | None = None,
) -> dict[str, Any]:
    context = current_tenant()
    with unit_of_work(database) as work:
        run = work.world_generation.get(context, run_id)
        if run is None:
            work.rollback()
            raise KeyError(f"world_generation_run_not_found:{run_id}")
        results = work.world_generation.list_topic_results(context, run_id=run_id)
        topics = work.world_generation.list_topics(
            context,
            world_id=str(run["world_id"]),
            draft_revision=int(run["draft_revision"]),
        )
        work.rollback()

    targets = tuple(
        str(value)
        for value in dict(run.get("context") or {}).get("target_topic_ids") or ()
    )
    nodes = _generation_nodes(run)
    graph_topic_ids = tuple(str(node["topic_id"]) for node in nodes)
    graph_topic_set = set(graph_topic_ids)
    by_topic = {str(row.get("topic_id") or ""): row for row in results}
    authoring = {str(row.get("topic_id") or ""): row for row in topics}
    decisions = _review_decisions(run)
    # How the topics a retry carried over were decided in the runs before it (generation_retry._pin_parent_run).
    inherited = {
        str(key): dict(row)
        for key, row in dict(dict(run.get("lineage") or {}).get("inherited_review_decisions") or {}).items()
        if isinstance(row, Mapping)
    }

    missing = [topic_id for topic_id in targets if topic_id not in by_topic]
    replaced = {
        topic_id
        for topic_id, decision in decisions.items()
        if str(decision.get("decision") or "") == "replace"
    }
    kept = sorted(
        topic_id
        for topic_id, decision in decisions.items()
        if str(decision.get("decision") or "") == "keep"
    )
    pending_decisions = sorted(
        topic_id
        for topic_id in targets
        if "manual_retry_decision_required"
        in set(dict(by_topic.get(topic_id, {}).get("validation") or {}).get("reason_codes") or ())
        and topic_id not in decisions
    )
    flagged = [
        topic_id
        for topic_id in targets
        if str(by_topic.get(topic_id, {}).get("status") or "") == "needs_review"
        and topic_id not in replaced
    ]
    failed = [
        topic_id
        for topic_id in targets
        if str(by_topic.get(topic_id, {}).get("status") or "") == "failed"
    ]
    blocked = [
        topic_id
        for topic_id in targets
        if str(by_topic.get(topic_id, {}).get("status") or "") == "blocked"
    ]

    hash_mismatches: list[str] = []
    accepted_effective: list[str] = []
    for topic_id in targets:
        result = by_topic.get(topic_id)
        if result is None:
            continue
        decision = decisions.get(topic_id, {})
        if topic_id in replaced:
            expected_hash = str(decision.get("promoted_hash") or "")
        elif str(result.get("status") or "") == "accepted":
            expected_hash = str(result.get("candidate_hash") or "")
        else:
            continue
        topic = authoring.get(topic_id)
        if (
            not expected_hash
            or topic is None
            or str(topic.get("status") or "") != "ready"
            # An author's edit of the accepted version is published as they left it: its authorship is signed and the
            # release's checks read it as they read the rest. Anything else in its place was never accepted.
            or expected_hash not in {str(topic.get("content_hash") or ""), *edited_from(topic)}
        ):
            hash_mismatches.append(topic_id)
        else:
            accepted_effective.append(topic_id)

    missing_authoring = sorted(
        topic_id
        for topic_id in graph_topic_ids
        if topic_id not in authoring
        or str(authoring[topic_id].get("status") or "") != "ready"
    )
    dependency_mismatches: list[dict[str, str]] = []
    for node in nodes:
        topic_id = str(node["topic_id"])
        topic = authoring.get(topic_id)
        if topic is None or str(topic.get("status") or "") != "ready":
            continue
        if str(topic.get("source") or "") != "ai":
            continue
        stored_hashes = {
            str(key): str(value)
            for key, value in dict(topic.get("dependency_hashes") or {}).items()
        }
        for dependency_id in node.get("dependencies") or ():
            dependency_id = str(dependency_id)
            if dependency_id not in graph_topic_set:
                continue
            current = authoring.get(dependency_id)
            current_hash = str(current.get("content_hash") or "") if current else ""
            stored_hash = stored_hashes.get(dependency_id, "")
            # A dependency its author has edited since is the one the dependant was written from, as edited. One the
            # edit put out of date is marked stale and stops the publication as such.
            acceptable_hashes = {value for value in (current_hash, *edited_from(current)) if value}
            dependency_decision = decisions.get(dependency_id) or inherited.get(dependency_id, {})
            decision_kind = str(dependency_decision.get("decision") or "")
            # Accepting a reviewed candidate unedited only stamps its acceptance on it: the dependant was written
            # from the same content, under the hash the candidate had before the stamp.
            if decision_kind == "replace" or (decision_kind == "accept" and not dependency_decision.get("edited")):
                source_candidate_hash = str(dependency_decision.get("candidate_hash") or "")
                if source_candidate_hash:
                    acceptable_hashes.add(source_candidate_hash)
            if not acceptable_hashes or stored_hash not in acceptable_hashes:
                dependency_mismatches.append(
                    {
                        "topic_id": topic_id,
                        "dependency_id": dependency_id,
                        "stored_hash": stored_hash,
                        "current_hash": current_hash,
                    }
                )

    authorship_failures = _authorship_reports(nodes, authoring=authoring)
    blockers = (
        set(missing)
        | set(flagged)
        | set(failed)
        | set(blocked)
        | set(hash_mismatches)
        | set(kept)
        | set(pending_decisions)
        | set(missing_authoring)
        | {row["topic_id"] for row in dependency_mismatches}
        | {row["topic_id"] for row in authorship_failures}
    )
    return {
        "schema_version": "rpg_world_generation_publication_review_v4",
        "run_id": run_id,
        "world_id": str(run["world_id"]),
        "draft_revision": int(run["draft_revision"]),
        "publishable": not blockers and bool(targets) and bool(graph_topic_ids),
        "target_topic_ids": list(targets),
        "graph_topic_ids": list(graph_topic_ids),
        "accepted_topic_ids": sorted(accepted_effective),
        "missing_topic_ids": missing,
        "flagged_topic_ids": flagged,
        "failed_topic_ids": failed,
        "blocked_topic_ids": blocked,
        "pending_decision_topic_ids": pending_decisions,
        "kept_previous_topic_ids": kept,
        "hash_mismatch_topic_ids": sorted(hash_mismatches),
        "missing_authoring_topic_ids": missing_authoring,
        "dependency_hash_mismatches": dependency_mismatches,
        "authorship_failures": authorship_failures,
        "reason_counts": _reason_counts(results),
        "deterministic_test_mode": deterministic_world_forge_test_mode(),
    }


def publish_world_generation(
    run_id: str,
    *,
    database: Any | None = None,
) -> dict[str, Any]:
    report = publication_review_report(run_id, database=database)
    if not report["publishable"]:
        raise WorldGenerationRequiresReviewError(report)
    return _publish_certified(run_id, database=database)


__all__ = [
    "WorldGenerationRequiresReviewError",
    "publication_review_report",
    "publish_world_generation",
]
