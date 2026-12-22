"""Durable single-pass World Forge topic generation and review orchestration."""
from __future__ import annotations

import logging
import uuid
from typing import Any, Mapping, Sequence

from app.persistence.database import DatabaseUnavailableError
from app.apps.rpg.genesis.forge.world_forge_contract import (
    CampaignTopicGraph,
    CampaignTopicNode,
)
from app.apps.rpg.genesis.forge.world_forge_generation import (
    GeneratedTopic,
    WorldForgeTopicGenerator,
)
from app.apps.rpg.genesis.forge.world_forge_review import (
    failure_report,
    result_status,
    review_report,
)

from .generation_candidate_spool import (
    delete_candidate_spool,
    read_candidate_spool,
    write_candidate_spool,
)
from .generation_jobs import (
    WORLD_TOPIC_JOB_TYPE, WorldTopicGenerationSettings, canonical_hash, generation_progress, generation_topic_ids,
    world_generation_run_id,
)
from .generation_reconcile import (
    _database, available_completed_topics as available_completed_topics, reconcile_world_generation,
)
_LOGGER = logging.getLogger(__name__)


def start_world_generation(
    *,
    world_id: str,
    draft_revision: int,
    graph: CampaignTopicGraph,
    generation_context: Mapping[str, Any],
    topic_directives: Mapping[str, Mapping[str, Any]],
    entity_manifest_hash: str,
    settings: WorldTopicGenerationSettings,
    target_topic_ids: Sequence[str] | None = None,
    forced_topic_ids: Sequence[str] = (),
    pinned_topic_ids: Sequence[str] = (),
    scope: Mapping[str, Any] | None = None,
    strategy: str = "reuse_unchanged",
    database: Any | None = None,
    tenant_context: Any | None = None,
) -> dict[str, Any]:
    issues = graph.validate()
    if issues:
        raise ValueError("invalid_world_generation_graph:" + ",".join(issues))
    db = _database(database)
    from app.security.tenant_context import current_tenant
    from app.persistence.unit_of_work import unit_of_work

    context = tenant_context or current_tenant()
    targets = generation_topic_ids(graph, target_topic_ids)
    scope_payload = {"topic_ids": list(targets), **dict(scope or {})}
    scope_hash = canonical_hash(
        {
            "scope": scope_payload,
            "strategy": strategy,
            "forced_topic_ids": sorted(set(forced_topic_ids)),
            "pinned_topic_ids": sorted(set(pinned_topic_ids)),
            "directives": {
                key: dict(value) for key, value in sorted(topic_directives.items())
            },
        }
    )
    run_id = world_generation_run_id(
        world_id=world_id,
        draft_revision=draft_revision,
        scope_hash=scope_hash,
        run_nonce=uuid.uuid4().hex[:12],
    )
    run_context = {
        "generation_context": dict(generation_context),
        "topic_directives": {
            topic_id: dict(value)
            for topic_id, value in sorted(topic_directives.items())
        },
        "entity_manifest_hash": entity_manifest_hash,
        "scope": scope_payload,
        "scope_hash": scope_hash,
        "strategy": strategy,
        "target_topic_ids": list(targets),
        "forced_topic_ids": sorted(set(forced_topic_ids)),
        "pinned_topic_ids": sorted(set(pinned_topic_ids)),
        "content_generation_policy": "single_pass_manual_retry",
    }
    with unit_of_work(db) as work:
        if work.world_scenarios.get_world(context, world_id) is None:
            raise KeyError(f"world_not_found:{world_id}")
        run = work.world_generation.start(
            context,
            run_id=run_id,
            world_id=world_id,
            draft_revision=draft_revision,
            graph=graph.as_dict(),
            generation_context=run_context,
            settings=settings.as_dict(),
            plan={"job_ids": [], "topic_ids": list(targets)},
            progress=generation_progress(
                graph,
                active_topic_ids=(),
                target_topic_ids=targets,
            ),
        )
        work.commit()
    return reconcile_world_generation(run["run_id"], database=db)


def _provider_metadata(topic: GeneratedTopic) -> dict[str, Any]:
    provenance = dict(topic.provenance)
    receipt = dict(provenance.get("authoritative_contract_receipt") or {})
    return {
        "provider": provenance.get("provider"),
        "model": provenance.get("model"),
        "prompt_contract": provenance.get("provider_contract"),
        "structured_contract": provenance.get("structured_contract"),
        "schema_hash": provenance.get("schema_hash"),
        "response_format": provenance.get("response_format"),
        "finish_reason": provenance.get("finish_reason"),
        "provider_calls": provenance.get("attempt_count"),
        "latency_ms": provenance.get("latency_ms"),
        "usage": dict(provenance.get("usage") or {}),
        "token_estimate": dict(provenance.get("token_estimate") or {}),
        "contract_descriptor": {
            key: receipt.get(key)
            for key in (
                "contract_id",
                "contract_version",
                "provider_schema_hash",
                "provider_wire_schema_hash",
                "authored_schema_hash",
                "prompt_contract_hash",
                "canonical_contract_hash",
                "dossier_template_hash",
                "collection_policy_hash",
                "payload_limits_hash",
                "materializer_version",
                "semantic_policy_version",
                "schema_projection_version",
            )
            if receipt.get(key) not in (None, "")
        },
        "strategy_identity": provenance.get("strategy_identity"),
    }


def _terminally_fail_job(
    work: Any,
    context: Any,
    *,
    job: Mapping[str, Any],
    worker_id: str,
    lease_token: str,
    error: Mapping[str, Any],
) -> Mapping[str, Any]:
    work.jobs.set_max_attempts_to_current(
        context, job_id=str(job["id"])
    )
    return work.jobs.fail(
        context,
        job_id=str(job["id"]),
        worker_id=worker_id,
        lease_token=lease_token,
        error=dict(error),
        retry_delay_seconds=0,
    )


def _load_dependency_candidate(
    work: Any,
    context: Any,
    *,
    run_id: str,
    world_id: str,
    dependency_id: str,
    expected_hash: str,
) -> GeneratedTopic:
    result = work.world_generation.get_topic_result(
        context,
        run_id=run_id,
        topic_id=dependency_id,
    )
    if result is not None and result.get("candidate") is not None:
        if str(result.get("candidate_hash") or "") != expected_hash:
            raise RuntimeError(
                f"world_topic_dependency_mismatch:{dependency_id}:result_hash"
            )
        return GeneratedTopic.from_dict(dict(result["candidate"]))
    row = work.world_generation.get_topic(
        context,
        world_id=world_id,
        topic_id=dependency_id,
    )
    if row is None or str(row.get("content_hash") or "") != expected_hash:
        raise RuntimeError(
            f"world_topic_dependency_mismatch:{dependency_id}:authoring_hash"
        )
    return GeneratedTopic.from_dict(dict(row["content"]))


def execute_claimed_world_topic_job(
    *,
    job: Mapping[str, Any],
    worker_id: str,
    generator: WorldForgeTopicGenerator | None = None,
    database: Any | None = None,
) -> dict[str, Any]:
    if str(job.get("job_type") or "") != WORLD_TOPIC_JOB_TYPE:
        raise ValueError("not_world_topic_job")
    db = _database(database)
    payload = dict(job.get("input_payload") or {})
    run_id = str(payload.get("run_id") or "")
    world_id = str(payload.get("world_id") or "")
    topic_payload = dict(payload.get("topic") or {})
    topic_id = str(topic_payload.get("topic_id") or "")
    lease_token = str(job.get("lease_token") or "")
    job_id = str(job.get("id") or "")
    from app.security.tenant_context import current_tenant
    from app.persistence.unit_of_work import unit_of_work

    context = current_tenant()
    try:
        existing_result: Mapping[str, Any] | None = None
        completed_existing_job: Mapping[str, Any] | None = None
        with unit_of_work(db) as work:
            run = work.world_generation.get(context, run_id)
            if run is None:
                raise KeyError(f"world_generation_run_not_found:{run_id}")
            existing_result = work.world_generation.get_topic_result(
                context,
                run_id=run_id,
                topic_id=topic_id,
            )
            if existing_result is not None:
                # A process may die after persisting the durable topic result but
                # before completing its leased job. Treat that result as the
                # idempotency receipt: finalize the job without a second model call.
                completed_existing_job = work.jobs.complete(
                    context,
                    job_id=job_id,
                    worker_id=worker_id,
                    lease_token=lease_token,
                    output_refs=[
                        {
                            "run_id": run_id,
                            "world_id": world_id,
                            "draft_revision": int(payload.get("draft_revision") or 1),
                            "topic_id": topic_id,
                            "candidate_hash": str(existing_result.get("candidate_hash") or ""),
                            "result_status": str(existing_result.get("status") or ""),
                            "replayed_existing_result": True,
                        }
                    ],
                    progress={
                        "current": 1,
                        "total": 1,
                        "message": "existing world topic result finalized",
                    },
                )
                work.commit()
            else:
                dependency_hashes = dict(payload.get("dependency_hashes") or {})
                dependency_topics = {
                    dependency_id: _load_dependency_candidate(
                        work,
                        context,
                        run_id=run_id,
                        world_id=world_id,
                        dependency_id=dependency_id,
                        expected_hash=str(expected_hash),
                    )
                    for dependency_id, expected_hash in sorted(dependency_hashes.items())
                }
                work.rollback()

        if existing_result is not None and completed_existing_job is not None:
            run = reconcile_world_generation(run_id, database=db)
            return {
                "ok": True,
                "status": "completed",
                "result_status": str(existing_result.get("status") or ""),
                "job": completed_existing_job,
                "topic_result": dict(existing_result),
                "topic_id": topic_id,
                "content_hash": str(existing_result.get("candidate_hash") or ""),
                "run": run,
                "replayed_existing_result": True,
            }

        node = CampaignTopicNode(
            topic_id=topic_id,
            title=str(topic_payload.get("title") or topic_id),
            category=str(topic_payload.get("category") or "lore"),
            dependencies=tuple(str(item) for item in topic_payload.get("dependencies") or ()),
            generator_role=str(topic_payload.get("generator_role") or "world_forge"),
            required_before_launch=bool(topic_payload.get("required_before_launch", True)),
            visibility=str(topic_payload.get("visibility") or "game_master_canon"),
            target_count=int(topic_payload.get("target_count") or 1),
            metadata=dict(topic_payload.get("metadata") or {}),
        )
        selected_generator = generator
        if selected_generator is None:
            from .generation_routing import build_world_forge_generator_from_settings

            selected_generator = build_world_forge_generator_from_settings(
                dict(payload.get("settings") or {})
            )

        from .generation_contract_bundle import build_topic_contract_bundle

        planned_descriptor = dict(payload.get("contract_descriptor") or {})
        runtime_bundle = build_topic_contract_bundle(
            node,
            allocated_entity_ids=tuple(
                str(item.get("entity_id") or "")
                for item in payload.get("entity_manifest_slots") or ()
                if isinstance(item, Mapping) and str(item.get("entity_id") or "")
            ),
            dependencies=dependency_topics,
        )
        if planned_descriptor and runtime_bundle.descriptor() != planned_descriptor:
            raise RuntimeError(
                f"world_topic_contract_mismatch_before_provider_call:{topic_id}"
            )

        from app.apps.rpg.genesis.worlds.providers.world_forge import attach_world_forge_progress_callback

        def checkpoint_batch_progress(checkpoint: Mapping[str, Any]) -> None:
            token_usage = dict(checkpoint.get("token_usage") or {})
            batch_current = max(0, int(checkpoint.get("batch_current") or 0))
            batch_total = max(1, int(checkpoint.get("batch_total") or 1))
            try:
                with unit_of_work(db) as checkpoint_work:
                    checkpoint_work.jobs.update_progress(
                        context,
                        job_id=job_id,
                        worker_id=worker_id,
                        lease_token=lease_token,
                        progress={
                            "current": batch_current,
                            "total": batch_total,
                            "message": f"world entity batch {batch_current}/{batch_total} generated",
                            "topic_id": topic_id,
                            "token_usage": token_usage,
                        },
                    )
                    checkpoint_work.commit()
            except Exception:
                _LOGGER.warning(
                    "world_generation_progress_checkpoint_failed",
                    exc_info=True,
                    extra={"run_id": run_id, "topic_id": topic_id, "job_id": job_id},
                )

        spooled = read_candidate_spool(job_id)
        if spooled is not None:
            if (
                str(spooled.get("run_id") or "") != run_id
                or str(spooled.get("topic_id") or "") != topic_id
            ):
                raise RuntimeError(f"world_generation_spool_identity_mismatch:{job_id}")
            generated = GeneratedTopic.from_dict(dict(spooled.get("candidate") or {}))
            content = generated.as_dict()
            content_hash = str(spooled.get("candidate_hash") or canonical_hash(content))
            status = str(spooled.get("status") or result_status(generated))
            validation = dict(spooled.get("validation") or review_report(generated))
            provider = dict(spooled.get("provider") or _provider_metadata(generated))
        else:
            detach = attach_world_forge_progress_callback(
                selected_generator,
                checkpoint_batch_progress,
            )
            from app.apps.rpg.foundation.llm_priority import background_rpg_llm_priority

            try:
                with background_rpg_llm_priority():
                    generated = selected_generator.generate(
                        node,
                        seed=int(dict(payload.get("settings") or {}).get("seed") or 0),
                        campaign_context={
                            **dict(payload.get("generation_context") or {}),
                            "world_id": world_id,
                            "draft_revision": int(payload.get("draft_revision") or 1),
                            "topic_directives": dict(payload.get("directives") or {}),
                            "dependency_trust": dict(payload.get("dependency_trust") or {}),
                        },
                        dependency_topics=dependency_topics,
                    )
            finally:
                detach()
            if generated.topic_id != topic_id:
                raise RuntimeError(
                    f"world_topic_generator_returned:{generated.topic_id}:expected:{topic_id}"
                )
            content = generated.as_dict()
            content_hash = canonical_hash(content)
            status = result_status(generated)
            validation = review_report(generated)
            if not validation:
                validation = {
                    "schema_version": "rpg_world_generation_review_v1",
                    "status": "accepted",
                    "blocking": False,
                    "error_type": "",
                    "reason_codes": [],
                    "issues": [],
                    "summary": "Candidate passed blocking validation.",
                }
            provider = _provider_metadata(generated)
            write_candidate_spool(
                job_id,
                {
                    "schema_version": "rpg_world_generation_candidate_spool_v1",
                    "run_id": run_id,
                    "world_id": world_id,
                    "draft_revision": int(payload.get("draft_revision") or 1),
                    "topic_id": topic_id,
                    "candidate": content,
                    "candidate_hash": content_hash,
                    "status": status,
                    "validation": validation,
                    "provider": provider,
                    "dependency_hashes": dict(payload.get("dependency_hashes") or {}),
                    "dependency_trust": dict(payload.get("dependency_trust") or {}),
                    "job_id": job_id,
                },
            )

        provenance = {
            **dict(generated.provenance),
            "generation_fingerprint": str(payload.get("fingerprint") or ""),
            "directive_hash": str(payload.get("directive_hash") or ""),
            "entity_manifest_hash": str(payload.get("entity_manifest_hash") or ""),
            "job_id": job_id,
            "run_id": run_id,
            "generation_result_status": status,
            "contract_descriptor": planned_descriptor,
        }
        content = {**content, "provenance": provenance}
        content_hash = canonical_hash(content)
        with unit_of_work(db) as work:
            stored_result = work.world_generation.put_topic_result(
                context,
                run_id=run_id,
                world_id=world_id,
                draft_revision=int(payload.get("draft_revision") or 1),
                topic_id=topic_id,
                status=status,
                candidate=content,
                candidate_hash=content_hash,
                validation=validation,
                provider=provider,
                dependency_hashes=dict(payload.get("dependency_hashes") or {}),
                dependency_trust=dict(payload.get("dependency_trust") or {}),
                job_id=job_id,
            )
            if status == "accepted":
                work.world_scenarios.put_topic(
                    context,
                    world_id=world_id,
                    topic_id=topic_id,
                    draft_revision=int(payload.get("draft_revision") or 1),
                    source="ai",
                    status="ready",
                    content=content,
                    directives=dict(payload.get("directives") or {}),
                    dependency_hashes=dict(payload.get("dependency_hashes") or {}),
                    input_hash=str(payload.get("input_hash") or ""),
                    content_hash=content_hash,
                    provenance=provenance,
                )
            completed = work.jobs.complete(
                context,
                job_id=job_id,
                worker_id=worker_id,
                lease_token=lease_token,
                output_refs=[
                    {
                        "run_id": run_id,
                        "world_id": world_id,
                        "draft_revision": int(payload.get("draft_revision") or 1),
                        "topic_id": topic_id,
                        "candidate_hash": content_hash,
                        "result_status": status,
                    }
                ],
                progress={
                    "current": 1,
                    "total": 1,
                    "message": (
                        "world topic accepted"
                        if status == "accepted"
                        else "world topic retained for review"
                    ),
                },
            )
            work.commit()
        delete_candidate_spool(job_id)
        run = reconcile_world_generation(run_id, database=db)
        return {
            "ok": True,
            "status": "completed",
            "result_status": status,
            "job": completed,
            "topic_result": stored_result,
            "topic_id": topic_id,
            "content_hash": content_hash,
            "run": run,
        }
    except DatabaseUnavailableError:
        # A second lease may resume this exact spool, but no provider call is repeated.
        raise
    except Exception as exc:
        try:
            with unit_of_work(db) as work:
                report = failure_report(topic_id, exc)
                diagnostics = dict(getattr(exc, "diagnostics", {}) or {})
                artifact = dict(diagnostics.get("failure_artifact") or {})
                if artifact:
                    artifact.update(
                        {
                            "run_id": run_id,
                            "job_id": job_id,
                            "topic_id": topic_id,
                            "attempt": int(job.get("attempt_count") or 1),
                        }
                    )
                    diagnostics["failure_artifact"] = artifact
                directives = dict(payload.get("directives") or {})
                manual_retry = dict(directives.get("manual_retry") or {})
                prior_candidate = manual_retry.get("prior_candidate")
                prior_candidate_source = "retry_directive"
                if manual_retry and not isinstance(prior_candidate, Mapping):
                    authoring_row = work.world_generation.get_topic(
                        context,
                        world_id=world_id,
                        topic_id=topic_id,
                    )
                    authoring_content = (
                        authoring_row.get("content")
                        if isinstance(authoring_row, Mapping)
                        else None
                    )
                    if (
                        isinstance(authoring_row, Mapping)
                        and str(authoring_row.get("status") or "") == "ready"
                        and int(authoring_row.get("draft_revision") or 0)
                        == int(payload.get("draft_revision") or 1)
                        and isinstance(authoring_content, Mapping)
                    ):
                        candidate = GeneratedTopic.from_dict(dict(authoring_content))
                        if candidate.topic_id == topic_id:
                            prior_candidate = authoring_content
                            prior_candidate_source = "durable_authoring"
                if isinstance(prior_candidate, Mapping):
                    retained = dict(prior_candidate)
                    retained_provenance = dict(retained.get("provenance") or {})
                    retained_provenance["manual_retry_failure"] = {
                        "run_id": run_id,
                        "job_id": job_id,
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                        "prior_candidate_retained": True,
                        "prior_candidate_source": prior_candidate_source,
                    }
                    retained["provenance"] = retained_provenance
                    retained_hash = canonical_hash(retained)
                    reason_codes = list(report.get("reason_codes") or ())
                    reason_codes.insert(
                        0, "manual_retry_failed_prior_candidate_retained"
                    )
                    report = {
                        **report,
                        "status": "needs_review",
                        "blocking": True,
                        "reason_codes": list(dict.fromkeys(reason_codes)),
                        "summary": (
                            "Retry failed; the prior approved candidate was retained "
                            "so dependent regeneration can continue."
                        ),
                    }
                    stored_result = work.world_generation.put_topic_result(
                        context,
                        run_id=run_id,
                        world_id=world_id,
                        draft_revision=int(payload.get("draft_revision") or 1),
                        topic_id=topic_id,
                        status="needs_review",
                        candidate=retained,
                        candidate_hash=retained_hash,
                        validation=report,
                        provider=diagnostics,
                        dependency_hashes=dict(
                            payload.get("dependency_hashes") or {}
                        ),
                        dependency_trust=dict(
                            payload.get("dependency_trust") or {}
                        ),
                        job_id=job_id,
                    )
                    completed_job = work.jobs.complete(
                        context,
                        job_id=job_id,
                        worker_id=worker_id,
                        lease_token=lease_token,
                        output_refs=[
                            {
                                "run_id": run_id,
                                "world_id": world_id,
                                "draft_revision": int(
                                    payload.get("draft_revision") or 1
                                ),
                                "topic_id": topic_id,
                                "candidate_hash": retained_hash,
                                "result_status": "needs_review",
                                "prior_candidate_retained": True,
                            }
                        ],
                        progress={
                            "current": 1,
                            "total": 1,
                            "message": (
                                "retry failed; prior approved topic retained"
                            ),
                        },
                    )
                else:
                    work.world_generation.put_topic_result(
                        context,
                        run_id=run_id,
                        world_id=world_id,
                        draft_revision=int(payload.get("draft_revision") or 1),
                        topic_id=topic_id,
                        status="failed",
                        candidate=None,
                        candidate_hash="",
                        validation=report,
                        provider=diagnostics,
                        dependency_hashes=dict(
                            payload.get("dependency_hashes") or {}
                        ),
                        dependency_trust=dict(
                            payload.get("dependency_trust") or {}
                        ),
                        job_id=job_id,
                    )
                    failed_job = _terminally_fail_job(
                        work,
                        context,
                        job=job,
                        worker_id=worker_id,
                        lease_token=lease_token,
                        error={
                            "code": "world_topic_generation_failed",
                            "type": type(exc).__name__,
                            "message": str(exc),
                        },
                    )
                work.commit()
            run = reconcile_world_generation(run_id, database=db)
        except DatabaseUnavailableError:
            raise
        if isinstance(prior_candidate, Mapping):
            return {
                "ok": True,
                "status": "completed",
                "result_status": "needs_review",
                "job": completed_job,
                "topic_result": stored_result,
                "topic_id": topic_id,
                "content_hash": retained_hash,
                "run": run,
                "prior_candidate_retained": True,
                "retry_error": str(exc),
            }
        return {
            "ok": False,
            "status": "failed",
            "job": failed_job,
            "topic_id": topic_id,
            "error": "world_topic_generation_failed",
            "detail": str(exc),
        }
