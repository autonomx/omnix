"""Canonical resource dependency and failure-propagation certification."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_resource_dependencies import (
    resource_dependency_components,
)
from .graph_audit import WorldIssue, ordered
from .signature_contract import contract_domains, signature_payload
from .topic_graph import fingerprint as _fingerprint
from app.apps.rpg.foundation.safe_values import distinct_texts as _id_list
from app.apps.rpg.genesis.worlds.topic_graph import topic_entities as _all_entities

_FORBIDDEN_VALUES = {
    "supply_mode": {
        "self_sufficient",
        "unlimited",
        "spontaneous",
        "needs_nothing",
    },
    "dependency_strength": {
        "none",
        "independent",
        "self_sufficient",
    },
    "bottleneck_type": {
        "none",
        "no_bottleneck",
        "unlimited_capacity",
    },
    "depletion_horizon": {
        "never",
        "infinite",
        "unlimited",
    },
    "failure_consequence": {
        "none",
        "no_effect",
        "harmless",
    },
    "recovery_mode": {
        "instant",
        "automatic",
        "none_needed",
    },
}
_DIVERSITY_COMPONENTS = (
    "resource_class",
    "bottleneck_type",
    "failure_consequence",
)
_CHOKEPOINT_STRENGTHS = {"critical", "single_source"}
_CHOKEPOINT_TYPES = {
    "single_source",
    "transport_chokepoint",
    "licensed_access",
    "specialist_labour",
    "political_embargo",
}
_NO_SUBSTITUTE = {"no_substitute", "none", "unavailable"}


def _signature_payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "resource_dependency", resource_dependency_components())


def _resource_rows(
    entities: Sequence[tuple[str, int, Mapping[str, Any]]],
    required_domains: set[str],
) -> tuple[tuple[str, int, dict[str, Any]], ...]:
    return tuple(
        (topic_id, index, dict(entity))
        for topic_id, index, entity in entities
        if topic_id in required_domains
        or "resource_dependency_signature" in entity
    )


def resource_dependency_issues(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> tuple[WorldIssue, ...]:
    required_domains = contract_domains(topic_graph, "resource_dependency_contract")
    entities = _all_entities(topic_rows)
    rows = _resource_rows(entities, required_domains)
    registry = {
        str(entity.get("id") or ""): topic_id
        for topic_id, _index, entity in entities
        if str(entity.get("id") or "")
    }
    issues: list[WorldIssue] = []
    payloads: dict[str, dict[str, str]] = {}
    paths: dict[str, str] = {}
    topics: dict[str, str] = {}
    providers_by_entity: dict[str, tuple[str, ...]] = {}
    consumers_by_entity: dict[str, tuple[str, ...]] = {}
    for topic_id, index, entity in rows:
        entity_id = str(entity.get("id") or f"{topic_id}:resource:{index + 1}")
        path = f"/{topic_id}/entities/{index}"
        paths[entity_id] = path
        topics[entity_id] = topic_id
        providers = _id_list(entity.get("resource_provider_ids"))
        consumers = _id_list(entity.get("resource_consumer_ids"))
        providers_by_entity[entity_id] = providers
        consumers_by_entity[entity_id] = consumers
        if not providers:
            issues.append(
                WorldIssue(
                    code="resource_provider_required",
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=f"{path}/resource_provider_ids",
                    message="Resource-bearing entities require canonical input providers.",
                    evidence={"resource_provider_ids": []},
                )
            )
        if not consumers:
            issues.append(
                WorldIssue(
                    code="resource_consumer_required",
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=f"{path}/resource_consumer_ids",
                    message="Resource-bearing entities require canonical downstream consumers.",
                    evidence={"resource_consumer_ids": []},
                )
            )
        unknown_providers = sorted(set(providers) - set(registry))
        unknown_consumers = sorted(set(consumers) - set(registry))
        if unknown_providers:
            issues.append(
                WorldIssue(
                    code="resource_provider_unknown",
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=f"{path}/resource_provider_ids",
                    message="Every resource provider must resolve to canonical world identity.",
                    evidence={"unknown_provider_ids": unknown_providers},
                )
            )
        if unknown_consumers:
            issues.append(
                WorldIssue(
                    code="resource_consumer_unknown",
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=f"{path}/resource_consumer_ids",
                    message="Every resource consumer must resolve to canonical world identity.",
                    evidence={"unknown_consumer_ids": unknown_consumers},
                )
            )
        if providers and consumers and set(providers) == set(consumers):
            issues.append(
                WorldIssue(
                    code="resource_provider_consumer_sets_identical",
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=path,
                    message="Provider and consumer sets must describe a real supply transition.",
                    evidence={
                        "resource_provider_ids": list(providers),
                        "resource_consumer_ids": list(consumers),
                    },
                )
            )
        signature = entity.get("resource_dependency_signature")
        if signature is None:
            issues.append(
                WorldIssue(
                    code="resource_dependency_signature_required",
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=f"{path}/resource_dependency_signature",
                    message="Resource-bearing entities require bounded dependency semantics.",
                    evidence={},
                )
            )
            continue
        payload, signature_issues = _signature_payload(signature)
        for code in signature_issues:
            issues.append(
                WorldIssue(
                    code=code,
                    subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                    path=f"{path}/resource_dependency_signature",
                    message="Resource dependency signature does not satisfy the categorical contract.",
                    evidence={
                        "signature": (
                            dict(signature)
                            if isinstance(signature, Mapping)
                            else signature
                        )
                    },
                )
            )
        if payload is None:
            continue
        payloads[entity_id] = payload
        for component, forbidden_values in _FORBIDDEN_VALUES.items():
            value = payload.get(component, "")
            if value in forbidden_values:
                issues.append(
                    WorldIssue(
                        code="unbounded_resource_dependency",
                        subject={"topic_id": topic_id, "resource_entity_id": entity_id},
                        path=f"{path}/resource_dependency_signature/{component}",
                        message="Resource systems must depend on finite supply and concrete recovery.",
                        evidence={"component": component, "value": value},
                    )
                )

    if len(rows) >= 4:
        by_fingerprint: dict[str, list[str]] = {}
        for entity_id, payload in payloads.items():
            by_fingerprint.setdefault(_fingerprint(payload), []).append(entity_id)
        for fingerprint, entity_ids in sorted(by_fingerprint.items()):
            if len(entity_ids) < 2:
                continue
            first_id = sorted(entity_ids)[0]
            issues.append(
                WorldIssue(
                    code="duplicate_resource_dependency_signature",
                    subject={"topic_id": topics.get(first_id, ""), "resource_entity_id": first_id},
                    path=f"{paths[first_id]}/resource_dependency_signature",
                    message="Multiple resource systems share the same complete dependency shape.",
                    evidence={
                        "fingerprint": fingerprint,
                        "resource_entity_ids": sorted(entity_ids),
                    },
                )
            )
        for component in _DIVERSITY_COMPONENTS:
            values = sorted(
                {
                    payload.get(component, "")
                    for payload in payloads.values()
                    if payload.get(component)
                }
            )
            if len(values) < 2:
                issues.append(
                    WorldIssue(
                        code="resource_dependency_portfolio_too_uniform",
                        subject={"topic_id": "", "resource_entity_id": ""},
                        path=f"/resource_dependency_portfolio/{component}",
                        message="Resource portfolios require varied classes, bottlenecks, and failure effects.",
                        evidence={"component": component, "values": values},
                    )
                )
        has_chokepoint = any(
            payload.get("dependency_strength") in _CHOKEPOINT_STRENGTHS
            or payload.get("bottleneck_type") in _CHOKEPOINT_TYPES
            or payload.get("substitute_class") in _NO_SUBSTITUTE
            for payload in payloads.values()
        )
        if not has_chokepoint:
            issues.append(
                WorldIssue(
                    code="resource_portfolio_missing_chokepoint",
                    subject={"topic_id": "", "resource_entity_id": ""},
                    path="/resource_dependency_portfolio/chokepoints",
                    message="At least one resource chain must expose a meaningful chokepoint.",
                    evidence={},
                )
            )
        has_substitute = any(
            payload.get("substitute_class")
            and payload.get("substitute_class") not in _NO_SUBSTITUTE
            for payload in payloads.values()
        )
        if not has_substitute:
            issues.append(
                WorldIssue(
                    code="resource_portfolio_missing_substitute",
                    subject={"topic_id": "", "resource_entity_id": ""},
                    path="/resource_dependency_portfolio/substitutes",
                    message="At least one resource chain must expose a viable substitute or fallback.",
                    evidence={},
                )
            )
        all_providers = {
            provider_id
            for values in providers_by_entity.values()
            for provider_id in values
            if provider_id in registry
        }
        all_consumers = {
            consumer_id
            for values in consumers_by_entity.values()
            for consumer_id in values
            if consumer_id in registry
        }
        if len(all_providers) < 2:
            issues.append(
                WorldIssue(
                    code="resource_provider_portfolio_too_narrow",
                    subject={"topic_id": "", "resource_entity_id": ""},
                    path="/resource_dependency_portfolio/providers",
                    message="The world must not route every resource through one provider identity.",
                    evidence={"resource_provider_ids": sorted(all_providers)},
                )
            )
        if len(all_consumers) < 2:
            issues.append(
                WorldIssue(
                    code="resource_consumer_portfolio_too_narrow",
                    subject={"topic_id": "", "resource_entity_id": ""},
                    path="/resource_dependency_portfolio/consumers",
                    message="The world must expose more than one downstream resource consumer.",
                    evidence={"resource_consumer_ids": sorted(all_consumers)},
                )
            )
    return ordered(issues)


def resource_dependency_report(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> dict[str, Any]:
    required_domains = contract_domains(topic_graph, "resource_dependency_contract")
    entities = _all_entities(topic_rows)
    rows = _resource_rows(entities, required_domains)
    registry = {
        str(entity.get("id") or "")
        for _topic_id, _index, entity in entities
        if str(entity.get("id") or "")
    }
    payloads = {
        entity_id: payload
        for topic_id, index, entity in rows
        if (entity_id := str(entity.get("id") or f"{topic_id}:resource:{index + 1}"))
        and (
            payload := _signature_payload(
                entity.get("resource_dependency_signature")
            )[0]
        )
        is not None
    }
    providers = sorted(
        {
            provider_id
            for _topic, _index, entity in rows
            for provider_id in _id_list(entity.get("resource_provider_ids"))
            if provider_id in registry
        }
    )
    consumers = sorted(
        {
            consumer_id
            for _topic, _index, entity in rows
            for consumer_id in _id_list(entity.get("resource_consumer_ids"))
            if consumer_id in registry
        }
    )
    issues = resource_dependency_issues(topic_rows, topic_graph)
    return {
        "schema_version": "rpg_world_resource_dependency_portfolio_v1",
        "passed": not issues,
        "issues": [issue.as_dict() for issue in issues],
        "checks": {
            "required_domain_count": len(required_domains),
            "resource_entity_count": len(rows),
            "valid_signature_count": len(payloads),
            "unique_signature_count": len(
                {_fingerprint(payload) for payload in payloads.values()}
            ),
            "provider_count": len(providers),
            "consumer_count": len(consumers),
            "has_chokepoint": any(
                payload.get("dependency_strength") in _CHOKEPOINT_STRENGTHS
                or payload.get("bottleneck_type") in _CHOKEPOINT_TYPES
                or payload.get("substitute_class") in _NO_SUBSTITUTE
                for payload in payloads.values()
            ),
            "has_substitute": any(
                payload.get("substitute_class")
                and payload.get("substitute_class") not in _NO_SUBSTITUTE
                for payload in payloads.values()
            ),
            "component_diversity": {
                component: len(
                    {
                        payload.get(component, "")
                        for payload in payloads.values()
                        if payload.get(component)
                    }
                )
                for component in resource_dependency_components()
            },
        },
        "resource_provider_ids": providers,
        "resource_consumer_ids": consumers,
        "dependencies": [
            {
                "resource_entity_id": str(entity.get("id") or ""),
                "provider_ids": list(_id_list(entity.get("resource_provider_ids"))),
                "consumer_ids": list(_id_list(entity.get("resource_consumer_ids"))),
            }
            for _topic, _index, entity in rows
        ],
    }


__all__ = [
    "resource_dependency_issues",
    "resource_dependency_report",
]
