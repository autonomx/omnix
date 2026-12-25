"""Starting a World Forge generation run: its scope, its identity and its first jobs."""
from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicGraph

from .generation_jobs import (
    WorldTopicGenerationSettings, canonical_hash, generation_progress, generation_topic_ids, world_generation_run_id,
)
from .generation_reconcile import (
    _database, available_completed_topics as available_completed_topics, reconcile_world_generation,
)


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
