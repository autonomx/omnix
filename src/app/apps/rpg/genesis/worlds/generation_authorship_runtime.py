"""The generation artifact of World Forge topic results: built here, signed and checked in generation_authorship_signing.py."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence

from .generation_authorship import (
    AuthorshipClass,
    AuthorshipValidationError,
    content_hash,
    lore_string_leaves as _base_lore_string_leaves,
)

_MACHINE_FACT_FIELDS = {
    "id",
    "subject",
    "predicate",
    "object",
    "authority",
    "approved_authority",
    "visibility",
    "entity_refs",
    "topic_id",
    "field_id",
    "value_type",
    "semantic_role",
    "source",
    "authorship_class",
    "lookup",
    "lookup_schema",
}


def _machine_structured_fact_paths(candidate: Mapping[str, Any]) -> set[str]:
    paths: set[str] = set()
    facts = candidate.get("facts")
    if not isinstance(facts, (list, tuple)):
        return paths
    for index, value in enumerate(facts):
        if not isinstance(value, Mapping):
            continue
        row = dict(value)
        machine = (
            str(row.get("authorship_class") or "")
            == AuthorshipClass.MACHINE_STRUCTURED.value
            or str(row.get("source") or "").startswith(
                "profile_structured_fact_compiler_"
            )
        )
        if not machine:
            continue
        prefix = f"/facts/{index}/"
        for leaf in _base_lore_string_leaves({"facts": [row]}):
            path = str(leaf["path"])
            parts = [part for part in path.split("/") if part]
            if len(parts) >= 3 and parts[2] in _MACHINE_FACT_FIELDS:
                suffix = "/".join(parts[2:])
                paths.add(prefix + suffix)
    return paths


def lore_string_leaves(candidate: Mapping[str, Any]) -> tuple[dict[str, str], ...]:
    machine_paths = _machine_structured_fact_paths(candidate)
    return tuple(
        row
        for row in _base_lore_string_leaves(candidate)
        if str(row["path"]) not in machine_paths
    )


def _authorship(candidate: Mapping[str, Any]) -> dict[str, Any]:
    provenance = candidate.get("provenance")
    provenance = dict(provenance) if isinstance(provenance, Mapping) else {}
    value = provenance.get("authorship")
    return dict(value) if isinstance(value, Mapping) else {}


def _authored_payload_rows(
    candidate: Mapping[str, Any],
    *,
    authored_paths: Iterable[str] | None = None,
) -> list[dict[str, str]]:
    allowed = None if authored_paths is None else {str(path) for path in authored_paths}
    return sorted(
        [
            {"path": str(row["path"]), "content_hash": str(row["content_hash"])}
            for row in lore_string_leaves(candidate)
            if allowed is None or str(row["path"]) in allowed
        ],
        key=lambda row: (row["path"], row["content_hash"]),
    )


def _artifact_without_hash(value: Mapping[str, Any]) -> dict[str, Any]:
    artifact = deepcopy(dict(value))
    artifact.pop("artifact_hash", None)
    return artifact


def build_generation_artifact(
    candidate: Mapping[str, Any],
    *,
    run_id: str,
    job_id: str,
    topic_id: str,
    provider: Mapping[str, Any],
    settings: Mapping[str, Any] | None = None,
    attempt: int = 1,
    authored_paths: Iterable[str] | None = None,
    parent_artifact_ids: Iterable[str] = (),
) -> dict[str, Any]:
    """Build a server-owned artifact for all or a declared subset of lore paths."""

    provider_row = dict(provider)
    settings_row = dict(settings or {})
    recovery = provider_row.get("structured_recovery")
    recovery = dict(recovery) if isinstance(recovery, Mapping) else {}
    authored_strings = _authored_payload_rows(
        candidate,
        authored_paths=authored_paths,
    )
    parsed_hash = content_hash(authored_strings)
    raw_hash = str(
        provider_row.get("raw_response_hash")
        or provider_row.get("provider_response_hash")
        or recovery.get("accepted_response_hash")
        or recovery.get("original_candidate_hash")
        or ""
    )
    raw_hash_kind = str(
        provider_row.get("raw_response_hash_kind") or "provider_response"
    )
    if not raw_hash:
        raw_hash = parsed_hash
        raw_hash_kind = "authored_payload_fallback"
    transformations: list[str] = []
    method = str(recovery.get("method") or "")
    if method:
        transformations.append(method)
    transformations.extend(str(value) for value in recovery.get("repair_codes") or ())
    transformations.extend(str(value) for value in provider_row.get("transformations") or ())
    parents = tuple(dict.fromkeys(str(value) for value in parent_artifact_ids if str(value)))
    identity = {
        "run_id": run_id,
        "job_id": job_id,
        "topic_id": topic_id,
        "authored_payload_hash": parsed_hash,
        "provider": str(provider_row.get("provider") or ""),
        "model": str(provider_row.get("model") or ""),
        "parents": list(parents),
    }
    artifact = {
        "schema_version": "rpg_world_generation_artifact_v2",
        "generation_artifact_id": "genart:" + content_hash(identity)[:32],
        "generation_run_id": run_id,
        "job_id": job_id,
        "topic_id": topic_id,
        "provider": str(provider_row.get("provider") or ""),
        "model": str(provider_row.get("model") or ""),
        "generator": str(provider_row.get("generator") or ""),
        "generator_version": str(settings_row.get("generator_version") or ""),
        "prompt_version": str(settings_row.get("prompt_version") or ""),
        "raw_response_hash": raw_hash,
        "raw_response_hash_kind": raw_hash_kind,
        "parsed_payload_hash": parsed_hash,
        "authored_strings": authored_strings,
        "parent_generation_artifact_ids": list(parents),
        "attempt": max(1, int(attempt or 1)),
        "authorship_class": AuthorshipClass.LLM_AUTHORED.value,
        "transformations": list(dict.fromkeys(transformations)),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    artifact["artifact_hash"] = content_hash(_artifact_without_hash(artifact))
    return artifact


def generation_artifacts(candidate: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    authorship = _authorship(candidate)
    result: dict[str, dict[str, Any]] = {}
    values = authorship.get("generation_artifacts")
    if isinstance(values, Mapping):
        for key, value in values.items():
            if isinstance(value, Mapping):
                artifact = dict(value)
                artifact_id = str(artifact.get("generation_artifact_id") or key)
                if artifact_id:
                    result[artifact_id] = artifact
    elif isinstance(values, Sequence) and not isinstance(values, (str, bytes, bytearray)):
        for value in values:
            if not isinstance(value, Mapping):
                continue
            artifact = dict(value)
            artifact_id = str(artifact.get("generation_artifact_id") or "")
            if artifact_id:
                result[artifact_id] = artifact
    legacy = authorship.get("generation_artifact")
    if isinstance(legacy, Mapping):
        artifact = dict(legacy)
        artifact_id = str(artifact.get("generation_artifact_id") or "")
        if artifact_id:
            result.setdefault(artifact_id, artifact)
    return result


def generation_artifact(candidate: Mapping[str, Any]) -> dict[str, Any]:
    authorship = _authorship(candidate)
    primary_id = str(authorship.get("generation_artifact_id") or "")
    artifacts = generation_artifacts(candidate)
    if primary_id and primary_id in artifacts:
        return artifacts[primary_id]
    legacy = authorship.get("generation_artifact")
    if isinstance(legacy, Mapping):
        return dict(legacy)
    return next(reversed(artifacts.values()), {}) if artifacts else {}


__all__ = [
    "AuthorshipClass",
    "AuthorshipValidationError",
    "build_generation_artifact",
    "generation_artifact",
    "generation_artifacts",
    "lore_string_leaves",
]
