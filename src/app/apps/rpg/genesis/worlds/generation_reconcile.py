"""What a world's finished topic jobs come to: which results stand, which are reused, blocked or failed."""
from __future__ import annotations

import threading
from collections import Counter
from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicGraph
from .generation_jobs import (
    WORLD_TOPIC_JOB_TYPE, WorldTopicGenerationSettings, canonical_hash, generation_progress, plan_ready_topic_jobs,
    topic_generation_fingerprint,
)
from .generation_contract_receipt import contract_descriptor_from_candidate
from .generation_payloads import (
    graph_from_payload as _graph_from_payload, settings_from_payload as _settings_from_payload, protected as _protected,
    available_result_row as _available_result_row,
)

_ACTIVE_JOB_STATUSES = {"queued", "leased", "running", "waiting", "retrying"}
_NON_GENERATION_CATEGORIES = {"compiler", "audit", "index", "bootstrap"}
_reconcile_lock = threading.Lock()


def _database(value: Any | None) -> Any:
    if value is not None:
        return value
    from app.persistence.database import default_database

    return default_database()


def available_completed_topics(
    graph: CampaignTopicGraph,
    *,
    rows: Mapping[str, Mapping[str, Any]],
    generation_context: Mapping[str, Any],
    topic_directives: Mapping[str, Mapping[str, Any]],
    entity_manifest_hash: str,
    settings: WorldTopicGenerationSettings,
    forced_topic_ids: Sequence[str] = (),
    pinned_topic_ids: Sequence[str] = (),
    current_run_id: str = "",
    run_results: Mapping[str, Mapping[str, Any]] | None = None,
) -> tuple[
    dict[str, Mapping[str, Any]],
    tuple[str, ...],
    tuple[str, ...],
]:
    """Return same-run candidates plus reusable/protected approved authoring rows."""

    available: dict[str, Mapping[str, Any]] = {}
    reusable: list[str] = []
    protected: list[str] = []
    forced = set(forced_topic_ids)
    pinned = set(pinned_topic_ids)
    results = dict(run_results or {})
    for node in graph.topological_order():
        if node.category in _NON_GENERATION_CATEGORIES:
            continue
        if not set(node.dependencies).issubset(available):
            continue

        result_row = _available_result_row(results.get(node.topic_id) or {})
        if result_row is not None:
            available[node.topic_id] = result_row
            continue

        row = rows.get(node.topic_id)
        if row is None or str(row.get("status") or "") != "ready":
            continue
        provenance = row.get("provenance")
        provenance = provenance if isinstance(provenance, Mapping) else {}
        if (
            node.topic_id in forced
            and str(provenance.get("run_id") or "") != current_run_id
        ):
            continue
        if node.topic_id in pinned or _protected(row):
            available[node.topic_id] = {**dict(row), "dependency_trust": "accepted"}
            protected.append(node.topic_id)
            continue
        dependency_hashes = {
            dependency_id: str(available[dependency_id]["content_hash"])
            for dependency_id in node.dependencies
        }
        dependency_trust = {
            dependency_id: str(
                available[dependency_id].get("dependency_trust") or "accepted"
            )
            for dependency_id in node.dependencies
        }
        fingerprint, input_hash, directive_hash = topic_generation_fingerprint(
            node,
            normalized_topic_input={
                "generation_context": dict(generation_context),
                "target_count": node.target_count,
                "visibility": node.visibility,
                "dependency_trust": dependency_trust,
            },
            dependency_hashes=dependency_hashes,
            directives=dict(topic_directives.get(node.topic_id) or {}),
            entity_manifest_hash=entity_manifest_hash,
            settings=settings,
            contract_descriptor=contract_descriptor_from_candidate(
                dict(row.get("content") or {})
            ),
        )
        if str(provenance.get("generation_fingerprint") or "") != fingerprint:
            continue
        if str(row.get("input_hash") or "") != input_hash:
            continue
        if str(provenance.get("directive_hash") or "") != directive_hash:
            continue
        if dict(row.get("dependency_hashes") or {}) != dependency_hashes:
            continue
        available[node.topic_id] = {**dict(row), "dependency_trust": "accepted"}
        reusable.append(node.topic_id)
    return available, tuple(reusable), tuple(protected)


def reconcile_world_generation(
    run_id: str,
    *,
    database: Any | None = None,
) -> dict[str, Any]:
    """Reconcile one DAG at a time to avoid duplicate downstream job creation."""

    with _reconcile_lock:
        return _reconcile_world_generation_unlocked(run_id, database=database)


def _result_map(rows: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    return {str(row.get("topic_id") or ""): row for row in rows}


def _record_reused_results(
    work: Any,
    context: Any,
    *,
    run: Mapping[str, Any],
    available: Mapping[str, Mapping[str, Any]],
    reusable_ids: Sequence[str],
    protected_ids: Sequence[str],
    existing_results: Mapping[str, Mapping[str, Any]],
) -> None:
    for topic_id in (*reusable_ids, *protected_ids):
        if topic_id in existing_results:
            continue
        row = available[topic_id]
        content = dict(row.get("content") or {})
        work.world_generation.put_topic_result(
            context,
            run_id=str(run["run_id"]),
            world_id=str(run["world_id"]),
            draft_revision=int(run["draft_revision"]),
            topic_id=topic_id,
            status="accepted",
            candidate=content,
            candidate_hash=str(row.get("content_hash") or canonical_hash(content)),
            validation={
                "schema_version": "rpg_world_generation_review_v1",
                "status": "accepted",
                "blocking": False,
                "reason_codes": [],
                "issues": [],
                "summary": "Reused approved authoring topic.",
            },
            provider={
                "source": "protected_authoring" if topic_id in protected_ids else "reused_authoring",
            },
            dependency_hashes=dict(row.get("dependency_hashes") or {}),
            dependency_trust={
                dependency_id: str(
                    available[dependency_id].get("dependency_trust") or "accepted"
                )
                for dependency_id in dict(row.get("dependency_hashes") or {})
                if dependency_id in available
            },
            job_id="",
        )


def _job_list(work: Any, context: Any, run_id: str) -> list[Mapping[str, Any]]:
    return [
        job
        for job in work.jobs.iter_jobs(context, job_types=(WORLD_TOPIC_JOB_TYPE,))
        if str(job["metadata"].get("run_id") or "") == run_id
    ]


def _terminal_job_failure_result(
    work: Any,
    context: Any,
    *,
    run: Mapping[str, Any],
    job: Mapping[str, Any],
) -> None:
    topic_id = str(dict(job.get("metadata") or {}).get("topic_id") or "")
    if not topic_id or work.world_generation.get_topic_result(
        context, run_id=str(run["run_id"]), topic_id=topic_id
    ) is not None:
        return
    error = dict(job.get("error") or {})
    work.world_generation.put_topic_result(
        context,
        run_id=str(run["run_id"]),
        world_id=str(run["world_id"]),
        draft_revision=int(run["draft_revision"]),
        topic_id=topic_id,
        status="failed",
        candidate=None,
        candidate_hash="",
        validation={
            "schema_version": "rpg_world_generation_review_v1",
            "status": "failed",
            "blocking": True,
            "error_type": str(error.get("type") or "WorldTopicJobFailure"),
            "reason_codes": [str(error.get("code") or "world_topic_job_failed")],
            "issues": [
                {
                    "code": str(error.get("code") or "world_topic_job_failed"),
                    "topic_id": topic_id,
                    "entity_id": "",
                    "field_id": "",
                    "message": str(error.get("message") or error),
                }
            ],
            "summary": str(error.get("message") or error),
        },
        provider={},
        dependency_hashes=dict(dict(job.get("input_payload") or {}).get("dependency_hashes") or {}),
        dependency_trust=dict(dict(job.get("input_payload") or {}).get("dependency_trust") or {}),
        job_id=str(job.get("id") or ""),
    )


def _issue_counts(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    by_code: Counter[str] = Counter()
    by_field: Counter[str] = Counter()
    by_topic: Counter[str] = Counter()
    for result in results:
        validation = dict(result.get("validation") or {})
        for issue in validation.get("issues") or ():
            if not isinstance(issue, Mapping):
                continue
            code = str(issue.get("code") or "unknown")
            field = str(issue.get("field_id") or "")
            topic = str(issue.get("topic_id") or result.get("topic_id") or "")
            by_code[code] += 1
            if field:
                by_field[field] += 1
            if topic:
                by_topic[topic] += 1
    return {
        "by_code": dict(sorted(by_code.items())),
        "by_field": dict(sorted(by_field.items())),
        "by_topic": dict(sorted(by_topic.items())),
    }


def _mark_blocked_results(
    work: Any,
    context: Any,
    *,
    run: Mapping[str, Any],
    graph: CampaignTopicGraph,
    targets: Sequence[str],
    available: Mapping[str, Mapping[str, Any]],
    results: Mapping[str, Mapping[str, Any]],
) -> None:
    node_map = graph.node_map()
    for topic_id in targets:
        if topic_id in results or topic_id in available:
            continue
        node = node_map[topic_id]
        missing = tuple(
            dependency for dependency in node.dependencies if dependency not in available
        )
        work.world_generation.put_topic_result(
            context,
            run_id=str(run["run_id"]),
            world_id=str(run["world_id"]),
            draft_revision=int(run["draft_revision"]),
            topic_id=topic_id,
            status="blocked",
            candidate=None,
            candidate_hash="",
            validation={
                "schema_version": "rpg_world_generation_review_v1",
                "status": "blocked",
                "blocking": True,
                "error_type": "DependencyUnavailable",
                "reason_codes": ["dependency_no_candidate"],
                "issues": [
                    {
                        "code": "dependency_no_candidate",
                        "topic_id": topic_id,
                        "entity_id": "",
                        "field_id": "dependencies",
                        "message": "No candidate was available for: " + ",".join(missing),
                        "supplied_value": list(missing),
                    }
                ],
                "summary": "Topic could not be scheduled because a dependency has no candidate.",
            },
            provider={},
            dependency_hashes={},
            dependency_trust={dependency: "missing" for dependency in missing},
            job_id="",
        )


def _reconcile_world_generation_unlocked(
    run_id: str,
    *,
    database: Any | None = None,
) -> dict[str, Any]:
    db = _database(database)
    from app.security.tenant_context import current_tenant
    from app.persistence.unit_of_work import unit_of_work

    context = current_tenant()
    with unit_of_work(db) as work:
        run = work.world_generation.get(context, run_id)
        if run is None:
            raise KeyError(f"world_generation_run_not_found:{run_id}")
        graph = _graph_from_payload(run["graph"])
        run_context = dict(run["context"])
        generation_context = dict(run_context.get("generation_context") or {})
        topic_directives = {
            str(key): dict(value)
            for key, value in dict(run_context.get("topic_directives") or {}).items()
            if isinstance(value, Mapping)
        }
        entity_manifest_hash = str(run_context.get("entity_manifest_hash") or "")
        targets = tuple(str(value) for value in run_context.get("target_topic_ids") or ())
        forced = tuple(str(value) for value in run_context.get("forced_topic_ids") or ())
        pinned = tuple(str(value) for value in run_context.get("pinned_topic_ids") or ())
        settings = _settings_from_payload(run["settings"])
        topic_rows = work.world_generation.list_topics(
            context,
            world_id=run["world_id"],
            draft_revision=run["draft_revision"],
        )
        topic_map = {str(row["topic_id"]): row for row in topic_rows}
        result_rows = work.world_generation.list_topic_results(context, run_id=run_id)
        results = _result_map(result_rows)
        available, reusable_ids, protected_ids = available_completed_topics(
            graph,
            rows=topic_map,
            generation_context=generation_context,
            topic_directives=topic_directives,
            entity_manifest_hash=entity_manifest_hash,
            settings=settings,
            forced_topic_ids=forced,
            pinned_topic_ids=pinned,
            current_run_id=run_id,
            run_results=results,
        )
        _record_reused_results(
            work,
            context,
            run=run,
            available=available,
            reusable_ids=reusable_ids,
            protected_ids=protected_ids,
            existing_results=results,
        )
        result_rows = work.world_generation.list_topic_results(context, run_id=run_id)
        results = _result_map(result_rows)
        available, reusable_ids, protected_ids = available_completed_topics(
            graph,
            rows=topic_map,
            generation_context=generation_context,
            topic_directives=topic_directives,
            entity_manifest_hash=entity_manifest_hash,
            settings=settings,
            forced_topic_ids=forced,
            pinned_topic_ids=pinned,
            current_run_id=run_id,
            run_results=results,
        )

        jobs = _job_list(work, context, run_id)
        for job in jobs:
            if str(job.get("status") or "") == "failed":
                _terminal_job_failure_result(work, context, run=run, job=job)
        result_rows = work.world_generation.list_topic_results(context, run_id=run_id)
        results = _result_map(result_rows)
        existing_job_ids = [str(job["id"]) for job in jobs]
        plans = plan_ready_topic_jobs(
            graph,
            run_id=run_id,
            world_id=run["world_id"],
            draft_revision=run["draft_revision"],
            generation_context=generation_context,
            topic_directives=topic_directives,
            completed_topics=available,
            existing_job_ids=existing_job_ids,
            entity_manifest_hash=entity_manifest_hash,
            settings=settings,
            target_topic_ids=targets,
        )
        for plan in plans:
            work.jobs.create_job(context, dict(plan.job_payload))
            existing_job_ids.append(plan.job_id)
        jobs = _job_list(work, context, run_id)
        active_topics = [
            str(dict(job.get("metadata") or {}).get("topic_id") or "")
            for job in jobs
            if str(job.get("status") or "") in _ACTIVE_JOB_STATUSES
        ]

        if not plans and not active_topics:
            _mark_blocked_results(
                work,
                context,
                run=run,
                graph=graph,
                targets=targets,
                available=available,
                results=results,
            )
            result_rows = work.world_generation.list_topic_results(context, run_id=run_id)
            results = _result_map(result_rows)

        accepted = [topic_id for topic_id, row in results.items() if row["status"] == "accepted"]
        flagged = [topic_id for topic_id, row in results.items() if row["status"] == "needs_review"]
        failed = [topic_id for topic_id, row in results.items() if row["status"] == "failed"]
        blocked = [topic_id for topic_id, row in results.items() if row["status"] == "blocked"]
        progress = generation_progress(
            graph,
            accepted_topic_ids=accepted,
            flagged_topic_ids=flagged,
            failed_topic_ids=failed,
            blocked_topic_ids=blocked,
            active_topic_ids=active_topics,
            issue_counts=_issue_counts(result_rows),
            target_topic_ids=targets,
        )
        status = "review" if progress["generation_complete"] else "running"
        plan_payload = {
            "job_ids": sorted(set(existing_job_ids)),
            "new_job_ids": [plan.job_id for plan in plans],
            "recovery_job_ids": [],
            "available_topic_ids": sorted(available),
            "reusable_topic_ids": sorted(reusable_ids),
            "protected_topic_ids": sorted(protected_ids),
            "topic_ids": list(targets),
            "topic_results": {
                topic_id: {
                    "status": str(row.get("status") or ""),
                    "candidate_hash": str(row.get("candidate_hash") or ""),
                    "reason_codes": list(dict(row.get("validation") or {}).get("reason_codes") or ()),
                }
                for topic_id, row in sorted(results.items())
            },
        }
        updated = work.world_generation.update(
            context,
            run_id=run_id,
            status=status,
            plan=plan_payload,
            progress=progress,
            error={},
        )
        work.commit()
    return updated
