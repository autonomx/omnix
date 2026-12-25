"""Write a world author's play sections into each new publication (RQ-4.1).

The world editor keeps the author's sections with the world (``play_section_authoring``); a publication (a
generation run's, or a repair's from the world's topics) compiles canon from the lore and then writes them in, as it
does authored map blueprints. A draft whose references the world lacks stops the publication here, naming them,
rather than at launch.
"""
from __future__ import annotations

from typing import Any, Mapping

from .contracts import WorldReleaseDocument, WorldRevisionDocument
from .forged_old_stories import forged_stories, with_forged_stories
from .generation_jobs import canonical_hash
from .semantic_validation import play_section_release_findings
from .service import compile_world_release, compile_world_revision
from .world_play_sections import NAMES_PRICES, PlaySectionsDraft, draft_findings, unknown_creatures, with_play_sections

PLAY_SECTIONS_KEY = "play_sections"  # the world's metadata entry holding the author's draft


def authored_play_sections(world: Mapping[str, Any]) -> PlaySectionsDraft | None:
    """The author's draft kept with the world, or None when they have saved none."""
    stored = dict(world.get("metadata") or {}).get(PLAY_SECTIONS_KEY)
    if not isinstance(stored, Mapping):
        return None
    draft, findings = draft_findings(stored.get("document"))
    if draft is None:
        raise ValueError("world_play_sections_invalid:" + ",".join(findings[:5]))
    return draft


def play_sections_hash(draft: PlaySectionsDraft | None) -> str:
    """What a publication records of the draft it wrote in (its revision's ``authored_play_sections``); "" for none."""
    return canonical_hash(draft.model_dump(mode="json", exclude_none=True)) if draft is not None else ""


def _forged(draft: PlaySectionsDraft | None, world: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """World Forge's old stories, while the author has none of their own on the page."""
    return forged_stories(world) if draft is None or draft.old_stories is None else []


def publication_hash(draft: PlaySectionsDraft | None, world: Mapping[str, Any] | None) -> str:
    """What a publication records of all that was written into it: the draft, and the old stories forged for the world."""
    forged = _forged(draft, world)
    return canonical_hash({"draft": play_sections_hash(draft), "forged": forged}) if forged else play_sections_hash(draft)


def names_prices(world: Mapping[str, Any]) -> bool:
    """Whether the world was begun or forged with the mark that its things name their prices in points."""
    return dict(world.get("metadata") or {}).get(NAMES_PRICES) is True


def _compiled_from(revision: WorldRevisionDocument) -> dict[str, Any]:
    """What a revision was compiled from, to compile it again with something changed."""
    return {key: getattr(revision, key) for key in ("world_id", "revision", "title", "canon", "entity_manifest", "topology",
                                                    "adventure_seeds", "blueprint_requirements", "provenance")}


def merge_authored_play_sections(
    world_revision: WorldRevisionDocument,
    world_release: WorldReleaseDocument,
    draft: PlaySectionsDraft | None,
    approved: Mapping[str, Mapping[str, Any]] | None = None,
    *,
    priced: bool = False,
    world: Mapping[str, Any] | None = None,
) -> tuple[WorldRevisionDocument, WorldReleaseDocument]:
    """The revision and release with the author's play sections written in, and the inventions they approved from
    their campaigns' review (EV-0, part 2: each a lore entity with its play data, ``session/lore_review.py``).
    ``priced`` (``names_prices``) writes the mark in, and what it asks for is checked here with the rest. ``world``:
    the world, whose atlas its places' ground is read from, and whose forged old stories come last, each that fits
    (``forged_old_stories``)."""
    forged = _forged(draft, world)
    if draft is None and not approved and not priced and not forged:
        return world_revision, world_release
    canon = with_play_sections(world_revision.canon, draft) if draft is not None else dict(world_revision.canon)
    if priced:
        canon[NAMES_PRICES] = True
    topology = world_revision.topology
    if approved:  # after the author's sections, which they only add to
        from .approved_inventions import manifest_with_approved, with_approved_inventions

        canon, topology = with_approved_inventions(canon, topology, approved)
        manifest = manifest_with_approved(world_revision.entity_manifest, approved)
    else:
        manifest = world_revision.entity_manifest
    revision = compile_world_revision(
        world_id=world_revision.world_id,
        revision=world_revision.revision,
        title=world_revision.title,
        canon=canon,
        entity_manifest=manifest,
        topology=topology,
        adventure_seeds=world_revision.adventure_seeds,
        blueprint_requirements=world_revision.blueprint_requirements,
        provenance={**dict(world_revision.provenance), "authored_play_sections": publication_hash(draft, world)},
    )
    findings = ((*unknown_creatures(world_revision.canon, draft),) if draft is not None else ()) \
        + tuple(play_section_release_findings(revision, world))
    if findings and (draft is not None or approved or priced):  # forged stories alone never stop a publication
        raise ValueError("world_play_sections_invalid:" + ",".join(findings[:5]))
    if forged:
        told = with_forged_stories(revision.canon, forged, lambda canon: set(play_section_release_findings(
            revision.model_copy(update={"canon": canon}), world)) - set(findings))
        revision = compile_world_revision(**{**_compiled_from(revision), "canon": told})
    release = compile_world_release(
        revision,
        release=world_release.release,
        map_bindings=world_release.map_bindings,
        indexes=world_release.indexes,
        asset_bindings=world_release.asset_bindings,
        compiler_provenance={**dict(world_release.compiler_provenance), "authored_play_sections": True},
        certification=_without_what_was_replaced(world_release.certification, world_revision, world)
        if draft is not None else dict(world_release.certification),
        artifact_stage=world_release.artifact_stage,
        runtime_seed=world_release.runtime_seed,
        materialization=world_release.materialization,
        playtest_report=world_release.playtest_report,
    )
    return revision, release


def _without_what_was_replaced(certification: Mapping[str, Any], before: WorldRevisionDocument,
                               world: Mapping[str, Any] | None) -> dict[str, Any]:
    """``certification`` without what was wrong with the sections the author's have replaced, which were checked just
    now: else a world refused for one of its sections could never be published again with that section put right."""
    missing = [str(row) for row in certification.get("missing_requirements") or ()]
    if not missing:
        return dict(certification)
    replaced = set(play_section_release_findings(before, world))
    left = [row for row in missing if row not in replaced]
    if len(left) == len(missing):
        return dict(certification)
    return {**certification, "missing_requirements": left, "launch_ready": not left}


__all__ = ["PLAY_SECTIONS_KEY", "authored_play_sections", "merge_authored_play_sections", "names_prices",
           "play_sections_hash", "publication_hash"]
