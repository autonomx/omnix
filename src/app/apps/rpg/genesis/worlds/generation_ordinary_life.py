"""Ordinary-life cultural coverage certification for assembled worlds."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_ordinary_life import ordinary_life_components
from .graph_audit import WorldIssue, ordered
from .signature_contract import contract_domains, signature_payload
from .topic_graph import (
    fingerprint as _fingerprint,
)
from .topic_graph import (
    topic_entities as _entities,
)

_DIVERSITY_COMPONENTS = ("food_staple", "work_pattern", "leisure_practice", "care_practice")
_ABSTRACT_ONLY = {
    "class_only", "corporate_only", "faction_only", "ideology_only", "military_only",
    "professional_only", "religion_only", "status_only", "universal", "unknown",
    "none", "not_applicable", "placeholder", "generic",
}


def _payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "ordinary_life", ordinary_life_components(), refused=_ABSTRACT_ONLY, refused_as="abstract_only")


def ordinary_life_issues(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> tuple[WorldIssue, ...]:
    domains = contract_domains(topic_graph, "ordinary_life_contract")
    entities = _entities(topic_rows)
    registry = {str(entity.get("id") or ""): topic_id for topic_id, _index, entity in entities if str(entity.get("id") or "")}
    place_ids = {entity_id for entity_id, topic_id in registry.items() if topic_id == "places"}
    cultures = [(topic_id, index, entity) for topic_id, index, entity in entities if topic_id in domains or "ordinary_life_signature" in entity]
    issues: list[WorldIssue] = []
    payloads: dict[str, dict[str, str]] = {}
    paths: dict[str, str] = {}
    for topic_id, index, culture in cultures:
        culture_id = str(culture.get("id") or f"{topic_id}:culture:{index + 1}")
        signature_path = f"/{topic_id}/entities/{index}/ordinary_life_signature"
        paths[culture_id] = signature_path
        raw_places = culture.get("ordinary_life_place_ids")
        places = tuple(str(value).strip() for value in raw_places if str(value).strip()) if isinstance(raw_places, Sequence) and not isinstance(raw_places, (str, bytes)) else ()
        if not places:
            issues.append(WorldIssue("ordinary_life_place_grounding_required", f"/{topic_id}/entities/{index}/ordinary_life_place_ids", "Cultures require at least one canonical place where ordinary life is practised.", {"topic_id": topic_id}, {"culture_id": culture_id}))
        unknown = sorted(set(places) - place_ids)
        if unknown:
            issues.append(WorldIssue("ordinary_life_place_reference_invalid", f"/{topic_id}/entities/{index}/ordinary_life_place_ids", "Ordinary-life place references must resolve to canonical places.", {"unknown_place_ids": unknown}, {"culture_id": culture_id}))
        signature = culture.get("ordinary_life_signature")
        if signature is None:
            issues.append(WorldIssue("ordinary_life_signature_required", signature_path, "Cultures require a structured ordinary-life signature.", {"topic_id": topic_id}, {"culture_id": culture_id}))
            continue
        payload, signature_issues = _payload(signature)
        for code in signature_issues:
            issues.append(WorldIssue(code, signature_path, "Ordinary-life signature does not satisfy the categorical contract.", {"signature": dict(signature) if isinstance(signature, Mapping) else signature}, {"culture_id": culture_id}))
        if payload is not None:
            payloads[culture_id] = payload
    if len(cultures) >= 3:
        by_signature: dict[str, list[str]] = {}
        for culture_id, payload in payloads.items():
            by_signature.setdefault(_fingerprint(payload), []).append(culture_id)
        for fingerprint, repeated in sorted(by_signature.items()):
            if len(repeated) > 1:
                issues.append(WorldIssue("duplicate_ordinary_life_signature", paths.get(repeated[0], ""), "Multiple cultures share the same complete ordinary-life template.", {"fingerprint": fingerprint, "culture_ids": sorted(repeated)}, {"culture_id": repeated[0]}))
        for component in _DIVERSITY_COMPONENTS:
            values = sorted({payload.get(component, "") for payload in payloads.values() if payload.get(component)})
            if len(values) < 2:
                issues.append(WorldIssue("ordinary_life_component_uniform", f"/ordinary_life/{component}", "Food, work, leisure, and care practices require portfolio diversity.", {"component": component, "values": values, "culture_count": len(cultures)}, {"culture_id": ""}))
    return ordered(issues)


def ordinary_life_report(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> dict[str, Any]:
    domains = contract_domains(topic_graph, "ordinary_life_contract")
    cultures = [entity for topic_id, _index, entity in _entities(topic_rows) if topic_id in domains or "ordinary_life_signature" in entity]
    issues = ordinary_life_issues(topic_rows, topic_graph)
    signatures = [entity.get("ordinary_life_signature") for entity in cultures if isinstance(entity.get("ordinary_life_signature"), Mapping)]
    return {
        "schema_version": "rpg_world_ordinary_life_report_v1",
        "passed": not issues,
        "issues": [row.as_dict() for row in issues],
        "checks": {
            "contract_domain_ids": sorted(domains),
            "culture_count": len(cultures),
            "valid_signature_count": sum(1 for value in signatures if _payload(value)[0] is not None),
            "unique_signature_count": len({_fingerprint(_payload(value)[0] or {}) for value in signatures if _payload(value)[0] is not None}),
        },
    }


__all__ = [
    "ordinary_life_issues",
    "ordinary_life_report",
]
