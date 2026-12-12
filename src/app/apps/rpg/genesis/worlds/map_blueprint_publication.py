"""Merge ready authored map blueprints into immutable world publications."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .contracts import WorldReleaseDocument, WorldRevisionDocument
from .service import compile_world_release, compile_world_revision

_UNDRAWN = frozenset({"stub", "semantic", "failed"})  # as semantic_validation.release_launch_findings reads them


def merge_authored_blueprints(
    world_revision: WorldRevisionDocument,
    world_release: WorldReleaseDocument,
    requirements: Sequence[dict[str, Any]],
) -> tuple[WorldRevisionDocument, WorldReleaseDocument]:
    if not requirements:
        return world_revision, world_release
    by_map = {
        str(row.get("map_id") or ""): dict(row)
        for row in world_revision.blueprint_requirements
        if row.get("map_id")
    }
    bound = {binding.map_id for binding in world_release.map_bindings}
    for requirement in requirements:
        merged = dict(requirement)
        current = by_map.get(str(requirement["map_id"])) or {}
        if (current.get("blueprint_hash") == requirement.get("blueprint_hash")
                and current.get("semantic_interface_hash") == requirement.get("semantic_interface_hash")):
            # The blueprint the revision's map was already readied from: its readiness (a certified definition, the
            # release binds it) stands. A changed blueprint starts again from the blueprint's own readiness.
            for key in ("simulation_readiness", "presentation_readiness"):
                if current.get(key):
                    merged[key] = current[key]
        if (str(merged.get("simulation_readiness") or "semantic") in _UNDRAWN and merged["map_id"] not in bound
                and "required_before_launch" not in current):
            # A plan for a map no release draws yet: the place is drawn when the hero first goes there, and the start's own
            # maps are their own requirements. Said here, so a bundle's import, which certifies the release again
            # (semantic_validation.release_launch_findings), launches what publication launched.
            merged["required_before_launch"] = False
        by_map[str(requirement["map_id"])] = merged
    authored = [
        {
            "map_id": str(row["map_id"]),
            "blueprint_revision": int(row["blueprint_revision"]),
            "blueprint_hash": str(row["blueprint_hash"]),
            "semantic_interface_hash": str(row["semantic_interface_hash"]),
        }
        for row in requirements
    ]
    revision = compile_world_revision(
        world_id=world_revision.world_id,
        revision=world_revision.revision,
        title=world_revision.title,
        canon=world_revision.canon,
        entity_manifest=world_revision.entity_manifest,
        topology=world_revision.topology,
        adventure_seeds=world_revision.adventure_seeds,
        blueprint_requirements=(by_map[key] for key in sorted(by_map)),
        provenance={
            **dict(world_revision.provenance),
            "authored_map_blueprints": authored,
        },
    )
    release = compile_world_release(
        revision,
        release=world_release.release,
        map_bindings=world_release.map_bindings,
        indexes=world_release.indexes,
        asset_bindings=world_release.asset_bindings,
        compiler_provenance={
            **dict(world_release.compiler_provenance),
            "authored_map_blueprints": authored,
        },
        certification={
            **dict(world_release.certification),
            "authored_map_blueprint_count": len(authored),
        },
        artifact_stage=world_release.artifact_stage,
        runtime_seed=world_release.runtime_seed,
        materialization=world_release.materialization,
        playtest_report=world_release.playtest_report,
    )
    return revision, release
