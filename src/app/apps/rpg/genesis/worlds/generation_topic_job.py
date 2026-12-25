"""One leased World Forge topic job, from its claim to its stored result.

``execute_claimed_world_topic_job`` runs the phases in order: claim (a result already stored finishes the job without
another model call), generate (or take the candidate a stopped process left in its spool), store, and, when any of
them raises, fail: a retry that fails keeps the candidate it was to replace. ``TopicJob`` is the job as its row states
it, and the one place that writes a topic result or completes the job.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.llm_priority import background_rpg_llm_priority
from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_generation import GeneratedTopic, WorldForgeTopicGenerator
from app.apps.rpg.genesis.forge.world_forge_review import failure_report, result_status, review_report
from app.persistence.database import DatabaseUnavailableError

from .generation_candidate_spool import delete_candidate_spool, read_candidate_spool, write_candidate_spool
from .generation_contract_bundle import build_topic_contract_bundle
from .generation_jobs import WORLD_TOPIC_JOB_TYPE, canonical_hash
from .generation_reconcile import _database, reconcile_world_generation
from app.apps.rpg.genesis.worlds.generation_routing import build_world_forge_generator_from_settings
from .providers.world_forge import attach_world_forge_progress_callback

_LOGGER = logging.getLogger(__name__)
_CONTRACT_KEYS = (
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
_ACCEPTED_REPORT = {
    "schema_version": "rpg_world_generation_review_v1",
    "status": "accepted",
    "blocking": False,
    "error_type": "",
    "reason_codes": [],
    "issues": [],
    "summary": "Candidate passed blocking validation.",
}


@dataclass(frozen=True)
class TopicJob:
    """The job's row, who holds its lease, and where it is stored."""

    row: Mapping[str, Any]
    payload: Mapping[str, Any]
    topic: Mapping[str, Any]
    worker_id: str
    database: Any
    tenant: Any

    @classmethod
    def read(cls, row: Mapping[str, Any], *, worker_id: str, database: Any) -> TopicJob:
        from app.security.tenant_context import current_tenant

        if str(row.get("job_type") or "") != WORLD_TOPIC_JOB_TYPE:
            raise ValueError("not_world_topic_job")
        payload = dict(row.get("input_payload") or {})
        return cls(row, payload, dict(payload.get("topic") or {}), worker_id, database, current_tenant())

    @property
    def job_id(self) -> str:
        return str(self.row.get("id") or "")

    @property
    def lease_token(self) -> str:
        return str(self.row.get("lease_token") or "")

    @property
    def run_id(self) -> str:
        return str(self.payload.get("run_id") or "")

    @property
    def world_id(self) -> str:
        return str(self.payload.get("world_id") or "")

    @property
    def topic_id(self) -> str:
        return str(self.topic.get("topic_id") or "")

    @property
    def draft_revision(self) -> int:
        return int(self.payload.get("draft_revision") or 1)

    def part(self, key: str) -> dict[str, Any]:
        """One mapping of the payload: ``directives``, ``dependency_hashes``, ``dependency_trust``, ``settings`` …"""
        return dict(self.payload.get(key) or {})

    def node(self) -> CampaignTopicNode:
        topic = self.topic
        return CampaignTopicNode(
            topic_id=self.topic_id,
            title=str(topic.get("title") or self.topic_id),
            category=str(topic.get("category") or "lore"),
            dependencies=tuple(str(item) for item in topic.get("dependencies") or ()),
            generator_role=str(topic.get("generator_role") or "world_forge"),
            required_before_launch=bool(topic.get("required_before_launch", True)),
            visibility=str(topic.get("visibility") or "game_master_canon"),
            target_count=int(topic.get("target_count") or 1),
            metadata=dict(topic.get("metadata") or {}),
        )

    def unit_of_work(self) -> Any:
        from app.persistence.unit_of_work import unit_of_work

        return unit_of_work(self.database)

    def put_result(self, work: Any, *, status: str, candidate: Mapping[str, Any] | None, candidate_hash: str,
                   validation: Mapping[str, Any], provider: Mapping[str, Any]) -> Mapping[str, Any]:
        return work.world_generation.put_topic_result(
            self.tenant,
            run_id=self.run_id,
            world_id=self.world_id,
            draft_revision=self.draft_revision,
            topic_id=self.topic_id,
            status=status,
            candidate=candidate,
            candidate_hash=candidate_hash,
            validation=validation,
            provider=provider,
            dependency_hashes=self.part("dependency_hashes"),
            dependency_trust=self.part("dependency_trust"),
            job_id=self.job_id,
        )

    def complete(self, work: Any, *, candidate_hash: str, status: str, message: str, **flags: bool) -> Mapping[str, Any]:
        """Finish the leased job with a pointer to its result; ``flags`` say how the result came about."""
        return work.jobs.complete(
            self.tenant,
            job_id=self.job_id,
            worker_id=self.worker_id,
            lease_token=self.lease_token,
            output_refs=[{
                "run_id": self.run_id,
                "world_id": self.world_id,
                "draft_revision": self.draft_revision,
                "topic_id": self.topic_id,
                "candidate_hash": candidate_hash,
                "result_status": status,
                **flags,
            }],
            progress={"current": 1, "total": 1, "message": message},
        )

    def outcome(self, *, completed: Mapping[str, Any], stored: Mapping[str, Any], candidate_hash: str, status: str,
                **more: Any) -> dict[str, Any]:
        """What a finished job answers, once the run has been brought up to date with it."""
        return {
            "ok": True,
            "status": "completed",
            "result_status": status,
            "job": completed,
            "topic_result": stored,
            "topic_id": self.topic_id,
            "content_hash": candidate_hash,
            "run": reconcile_world_generation(self.run_id, database=self.database),
            **more,
        }

    def checkpoint(self, batch: Mapping[str, Any]) -> None:
        """Record how many entity batches are done. A checkpoint that cannot be written stops nothing."""
        current = max(0, int(batch.get("batch_current") or 0))
        total = max(1, int(batch.get("batch_total") or 1))
        token_usage = dict(batch.get("token_usage") or {})
        try:
            with self.unit_of_work() as work:
                work.jobs.update_progress(
                    self.tenant,
                    job_id=self.job_id,
                    worker_id=self.worker_id,
                    lease_token=self.lease_token,
                    progress={
                        "current": current,
                        "total": total,
                        "message": f"world entity batch {current}/{total} generated",
                        "topic_id": self.topic_id,
                        "token_usage": token_usage,
                    },
                )
                work.commit()
        except Exception:
            _LOGGER.warning(
                "world_generation_progress_checkpoint_failed",
                exc_info=True,
                extra={"run_id": self.run_id, "topic_id": self.topic_id, "job_id": self.job_id},
            )


@dataclass(frozen=True)
class _Candidate:
    """A generated topic, its review, and what the provider said of making it."""

    generated: GeneratedTopic
    status: str
    validation: Mapping[str, Any]
    provider: Mapping[str, Any]


def execute_claimed_world_topic_job(
    *,
    job: Mapping[str, Any],
    worker_id: str,
    generator: WorldForgeTopicGenerator | None = None,
    database: Any | None = None,
) -> dict[str, Any]:
    topic = TopicJob.read(job, worker_id=worker_id, database=_database(database))
    try:
        kept, dependencies = _claim(topic)
        if kept is None:
            node = topic.node()
            generate = generator or _configured_generator(topic)
            _require_planned_contract(topic, node, dependencies)
            candidate = _spooled(topic) or _generate(topic, node, generate, dependencies)
            kept = _store(topic, candidate)
    except DatabaseUnavailableError:
        # A second lease may resume this exact spool, but no provider call is repeated.
        raise
    except Exception as exc:
        _LOGGER.exception("rpg_world_topic_generation_failed world=%s topic=%s job=%s",
                          topic.world_id, topic.topic_id, topic.job_id)
        return _fail(topic, exc)
    # The result is stored and the job is complete: nothing that goes wrong from here on is the topic's failure.
    outcome = topic.outcome(**kept)
    delete_candidate_spool(topic.job_id)
    return outcome


# -- claim -----------------------------------------------------------------------------------------------------------


def _claim(topic: TopicJob) -> tuple[dict[str, Any] | None, dict[str, GeneratedTopic]]:
    """What ``TopicJob.outcome`` is told when the result is already stored, else the topics this one builds on.

    A process may die after storing the topic result but before completing its leased job. The result is then the
    idempotency receipt: the job is completed without a second model call.
    """
    with topic.unit_of_work() as work:
        if work.world_generation.get(topic.tenant, topic.run_id) is None:
            raise KeyError(f"world_generation_run_not_found:{topic.run_id}")
        stored = work.world_generation.get_topic_result(topic.tenant, run_id=topic.run_id, topic_id=topic.topic_id)
        if stored is None:
            dependencies = {
                dependency_id: _load_dependency_candidate(work, topic, dependency_id, str(expected_hash))
                for dependency_id, expected_hash in sorted(topic.part("dependency_hashes").items())
            }
            work.rollback()
            return None, dependencies
        candidate_hash, status = str(stored.get("candidate_hash") or ""), str(stored.get("status") or "")
        completed = topic.complete(work, candidate_hash=candidate_hash, status=status,
                                   message="existing world topic result finalized", replayed_existing_result=True)
        work.commit()
    return {"completed": completed, "stored": dict(stored), "candidate_hash": candidate_hash, "status": status,
            "replayed_existing_result": True}, {}


def _load_dependency_candidate(work: Any, topic: TopicJob, dependency_id: str, expected_hash: str) -> GeneratedTopic:
    result = work.world_generation.get_topic_result(topic.tenant, run_id=topic.run_id, topic_id=dependency_id)
    if result is not None and result.get("candidate") is not None:
        if str(result.get("candidate_hash") or "") != expected_hash:
            raise RuntimeError(f"world_topic_dependency_mismatch:{dependency_id}:result_hash")
        return GeneratedTopic.from_dict(dict(result["candidate"]))
    row = work.world_generation.get_topic(topic.tenant, world_id=topic.world_id, topic_id=dependency_id)
    if row is None or str(row.get("content_hash") or "") != expected_hash:
        raise RuntimeError(f"world_topic_dependency_mismatch:{dependency_id}:authoring_hash")
    return GeneratedTopic.from_dict(dict(row["content"]))


# -- generate --------------------------------------------------------------------------------------------------------


def _configured_generator(topic: TopicJob) -> WorldForgeTopicGenerator:
    return build_world_forge_generator_from_settings(topic.part("settings"))


def _require_planned_contract(topic: TopicJob, node: CampaignTopicNode,
                              dependencies: Mapping[str, GeneratedTopic]) -> None:
    """The contract the job was planned with is still the one this code would ask the model for."""
    slots = topic.payload.get("entity_manifest_slots") or ()
    bundle = build_topic_contract_bundle(
        node,
        allocated_entity_ids=tuple(str(item.get("entity_id") or "") for item in slots
                                   if isinstance(item, Mapping) and str(item.get("entity_id") or "")),
        dependencies=dependencies,
    )
    planned = topic.part("contract_descriptor")
    if planned and bundle.descriptor() != planned:
        raise RuntimeError(f"world_topic_contract_mismatch_before_provider_call:{topic.topic_id}")


def _spooled(topic: TopicJob) -> _Candidate | None:
    """The candidate an earlier lease of this job generated but did not store."""
    spooled = read_candidate_spool(topic.job_id)
    if spooled is None:
        return None
    if str(spooled.get("run_id") or "") != topic.run_id or str(spooled.get("topic_id") or "") != topic.topic_id:
        raise RuntimeError(f"world_generation_spool_identity_mismatch:{topic.job_id}")
    generated = GeneratedTopic.from_dict(dict(spooled.get("candidate") or {}))
    return _Candidate(
        generated,
        status=str(spooled.get("status") or result_status(generated)),
        validation=dict(spooled.get("validation") or review_report(generated)),
        provider=dict(spooled.get("provider") or _provider_metadata(generated)),
    )


def _generate(topic: TopicJob, node: CampaignTopicNode, generator: WorldForgeTopicGenerator,
              dependencies: Mapping[str, GeneratedTopic]) -> _Candidate:
    """Ask the model once, review what it wrote, and spool it before the database hears of it."""
    detach: Callable[[], None] = attach_world_forge_progress_callback(generator, topic.checkpoint)
    try:
        with background_rpg_llm_priority():
            generated = generator.generate(
                node,
                seed=int(topic.part("settings").get("seed") or 0),
                campaign_context={
                    **topic.part("generation_context"),
                    "world_id": topic.world_id,
                    "draft_revision": topic.draft_revision,
                    "topic_directives": topic.part("directives"),
                    "dependency_trust": topic.part("dependency_trust"),
                },
                dependency_topics=dependencies,
            )
    finally:
        detach()
    if generated.topic_id != topic.topic_id:
        raise RuntimeError(f"world_topic_generator_returned:{generated.topic_id}:expected:{topic.topic_id}")
    candidate = _Candidate(generated, status=result_status(generated),
                           validation=review_report(generated) or dict(_ACCEPTED_REPORT),
                           provider=_provider_metadata(generated))
    content = generated.as_dict()
    write_candidate_spool(topic.job_id, {
        "schema_version": "rpg_world_generation_candidate_spool_v1",
        "run_id": topic.run_id,
        "world_id": topic.world_id,
        "draft_revision": topic.draft_revision,
        "topic_id": topic.topic_id,
        "candidate": content,
        "candidate_hash": canonical_hash(content),
        "status": candidate.status,
        "validation": candidate.validation,
        "provider": candidate.provider,
        "dependency_hashes": topic.part("dependency_hashes"),
        "dependency_trust": topic.part("dependency_trust"),
        "job_id": topic.job_id,
    })
    return candidate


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
        "contract_descriptor": {key: receipt.get(key) for key in _CONTRACT_KEYS if receipt.get(key) not in (None, "")},
        "strategy_identity": provenance.get("strategy_identity"),
    }


# -- store -----------------------------------------------------------------------------------------------------------


def _store(topic: TopicJob, candidate: _Candidate) -> dict[str, Any]:
    """Keep the candidate as the run's result, and as the world's topic too when its review accepted it. What
    ``TopicJob.outcome`` is told of it."""
    status = candidate.status
    provenance = {
        **dict(candidate.generated.provenance),
        "generation_fingerprint": str(topic.payload.get("fingerprint") or ""),
        "directive_hash": str(topic.payload.get("directive_hash") or ""),
        "entity_manifest_hash": str(topic.payload.get("entity_manifest_hash") or ""),
        "job_id": topic.job_id,
        "run_id": topic.run_id,
        "generation_result_status": status,
        "contract_descriptor": topic.part("contract_descriptor"),
    }
    content = {**candidate.generated.as_dict(), "provenance": provenance}
    content_hash = canonical_hash(content)
    with topic.unit_of_work() as work:
        stored = topic.put_result(work, status=status, candidate=content, candidate_hash=content_hash,
                                  validation=candidate.validation, provider=candidate.provider)
        if status == "accepted":
            work.world_scenarios.put_topic(
                topic.tenant,
                world_id=topic.world_id,
                topic_id=topic.topic_id,
                draft_revision=topic.draft_revision,
                source="ai",
                status="ready",
                content=content,
                directives=topic.part("directives"),
                dependency_hashes=topic.part("dependency_hashes"),
                input_hash=str(topic.payload.get("input_hash") or ""),
                content_hash=content_hash,
                provenance=provenance,
            )
        completed = topic.complete(
            work, candidate_hash=content_hash, status=status,
            message="world topic accepted" if status == "accepted" else "world topic retained for review")
        work.commit()
    return {"completed": completed, "stored": stored, "candidate_hash": content_hash, "status": status}


# -- fail ------------------------------------------------------------------------------------------------------------


def _fail(topic: TopicJob, exc: Exception) -> dict[str, Any]:
    """Store why the job failed. A manual retry keeps the candidate it was to replace, so work on it can go on."""
    report, diagnostics = failure_report(topic.topic_id, exc), _diagnostics(topic, exc)
    with topic.unit_of_work() as work:
        prior, source = _prior_candidate(work, topic)
        if prior is None:
            topic.put_result(work, status="failed", candidate=None, candidate_hash="", validation=report,
                             provider=diagnostics)
            failed = _fail_for_good(work, topic, exc)
            work.commit()
        else:
            retained = _retained(topic, prior, source, exc)
            candidate_hash = canonical_hash(retained)
            stored = topic.put_result(work, status="needs_review", candidate=retained, candidate_hash=candidate_hash,
                                      validation=_retained_report(report), provider=diagnostics)
            completed = topic.complete(work, candidate_hash=candidate_hash, status="needs_review",
                                       message="retry failed; prior approved topic retained",
                                       prior_candidate_retained=True)
            work.commit()
    if prior is not None:
        return topic.outcome(completed=completed, stored=stored, candidate_hash=candidate_hash, status="needs_review",
                             prior_candidate_retained=True, retry_error=str(exc))
    reconcile_world_generation(topic.run_id, database=topic.database)
    return {
        "ok": False,
        "status": "failed",
        "job": failed,
        "topic_id": topic.topic_id,
        "error": "world_topic_generation_failed",
        "detail": str(exc),
    }


def _diagnostics(topic: TopicJob, exc: Exception) -> dict[str, Any]:
    diagnostics = dict(getattr(exc, "diagnostics", {}) or {})
    artifact = dict(diagnostics.get("failure_artifact") or {})
    if artifact:
        diagnostics["failure_artifact"] = {
            **artifact,
            "run_id": topic.run_id,
            "job_id": topic.job_id,
            "topic_id": topic.topic_id,
            "attempt": int(topic.row.get("attempt_count") or 1),
        }
    return diagnostics


def _prior_candidate(work: Any, topic: TopicJob) -> tuple[Mapping[str, Any] | None, str]:
    """The candidate a manual retry was to replace, and where it was found: in the retry itself, else the world's topic."""
    retry = dict(topic.part("directives").get("manual_retry") or {})
    if not retry:
        return None, ""
    if isinstance(retry.get("prior_candidate"), Mapping):
        return retry["prior_candidate"], "retry_directive"
    row = work.world_generation.get_topic(topic.tenant, world_id=topic.world_id, topic_id=topic.topic_id)
    if not isinstance(row, Mapping) or str(row.get("status") or "") != "ready":
        return None, ""
    content = row.get("content")
    if int(row.get("draft_revision") or 0) != topic.draft_revision or not isinstance(content, Mapping):
        return None, ""
    if GeneratedTopic.from_dict(dict(content)).topic_id != topic.topic_id:
        return None, ""
    return content, "durable_authoring"


def _retained(topic: TopicJob, prior: Mapping[str, Any], source: str, exc: Exception) -> dict[str, Any]:
    return {
        **prior,
        "provenance": {
            **dict(prior.get("provenance") or {}),
            "manual_retry_failure": {
                "run_id": topic.run_id,
                "job_id": topic.job_id,
                "error_type": type(exc).__name__,
                "message": str(exc),
                "prior_candidate_retained": True,
                "prior_candidate_source": source,
            },
        },
    }


def _retained_report(report: Mapping[str, Any]) -> dict[str, Any]:
    codes = ("manual_retry_failed_prior_candidate_retained", *(report.get("reason_codes") or ()))
    return {
        **report,
        "status": "needs_review",
        "blocking": True,
        "reason_codes": list(dict.fromkeys(codes)),
        "summary": "Retry failed; the prior approved candidate was retained so dependent regeneration can continue.",
    }


def _fail_for_good(work: Any, topic: TopicJob, exc: Exception) -> Mapping[str, Any]:
    """Fail the job with no attempts left: a topic is generated again only when its author asks."""
    work.jobs.set_max_attempts_to_current(topic.tenant, job_id=str(topic.row["id"]))
    return work.jobs.fail(
        topic.tenant,
        job_id=str(topic.row["id"]),
        worker_id=topic.worker_id,
        lease_token=topic.lease_token,
        error={"code": "world_topic_generation_failed", "type": type(exc).__name__, "message": str(exc)},
        retry_delay_seconds=0,
    )


__all__ = ["TopicJob", "execute_claimed_world_topic_job"]
