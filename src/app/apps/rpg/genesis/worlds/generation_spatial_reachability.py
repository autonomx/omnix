"""Depth-scaled spatial reachability and bounded travel certification."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping, Sequence, cast

from app.apps.rpg.genesis.forge.world_forge_spatial_routes import (
    minimum_route_count,
    route_way_findings,
    spatial_route_components,
)
from .graph_audit import GraphAuditError, WorldIssue, ordered
from .signature_contract import contract_domains, signature_payload
from .published_finds import is_hidden, own_roads
from .topic_graph import candidate as _candidate, mapping as _mapping, rows as _rows
from app.apps.rpg.foundation.safe_values import distinct_texts as _id_list

_FORBIDDEN_VALUES = {
    "travel_time_band": {
        "instant",
        "zero_time",
        "none",
        "teleport",
        "immediate_everywhere",
    },
    "access_mode": {
        "teleportation",
        "instant_transfer",
        "unrestricted_everywhere",
    },
    "route_blocker": {
        "none",
        "unrestricted",
        "always_open",
        "no_blocker",
    },
    "failure_condition": {
        "none",
        "infallible",
        "cannot_fail",
        "no_failure",
    },
}
# Whether places reach each other blocks publication; how a route's signature reads does not (Q-308): the game
# draws its roads from the places and regions (lore_sections.lore_routes), and no system reads the signature.
_BLOCKING_CODES = frozenset({
    "place_connection_required",
    "spatial_route_self_reference",
    "spatial_route_target_unknown",
    "spatial_graph_disconnected",
    "spatial_route_count_below_depth_floor",
})
_DIVERSITY_COMPONENTS = (
    "travel_time_band",
    "access_mode",
    "route_blocker",
    "failure_condition",
)


class SpatialReachabilityCompilationError(GraphAuditError):
    code = "spatial_reachability_failed"
    fields = ("code", "topic_id", "place_id", "path")


def _graph_contract(topic_graph: Mapping[str, Any] | None) -> dict[str, Any]:
    return _mapping(
        _mapping(topic_graph).get("metadata", {}).get("spatial_route_contract")
    )


def _signature_payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "travel_route", spatial_route_components())


def _place_rows(
    topic_rows: Sequence[Mapping[str, Any]],
    required_domains: set[str],
) -> tuple[tuple[str, int, dict[str, Any]], ...]:
    values: list[tuple[str, int, dict[str, Any]]] = []
    for topic_index, raw_topic in enumerate(topic_rows, start=1):
        topic = _mapping(raw_topic)
        candidate = _candidate(topic)
        topic_id = str(
            topic.get("topic_id")
            or candidate.get("topic_id")
            or f"topic:{topic_index}"
        )
        for index, entity in enumerate(_rows(candidate.get("entities"))):
            if topic_id in required_domains or "travel_route_signature" in entity:
                values.append((topic_id, index, entity))
    return tuple(values)


def _connected_components(
    place_ids: set[str],
    edges: set[tuple[str, str]],
) -> tuple[tuple[str, ...], ...]:
    adjacency: dict[str, set[str]] = {place_id: set() for place_id in place_ids}
    for source_id, target_id in edges:
        adjacency[source_id].add(target_id)
        adjacency[target_id].add(source_id)
    pending = set(place_ids)
    components: list[tuple[str, ...]] = []
    while pending:
        root = min(pending)
        seen = {root}
        frontier = [root]
        while frontier:
            current = frontier.pop()
            for target_id in sorted(adjacency[current]):
                if target_id not in seen:
                    seen.add(target_id)
                    frontier.append(target_id)
        pending.difference_update(seen)
        components.append(tuple(sorted(seen)))
    return tuple(sorted(components, key=lambda value: (value[0] if value else "", value)))


def spatial_reachability_issues(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> tuple[WorldIssue, ...]:
    required_domains = contract_domains(topic_graph, "spatial_route_contract")
    rows = _place_rows(topic_rows, required_domains)
    place_ids = {
        str(place.get("id") or "")
        for _topic_id, _index, place in rows
        if str(place.get("id") or "")
    }
    hidden = {str(place.get("id") or "") for _topic_id, _index, place in rows if is_hidden(place)}
    issues: list[WorldIssue] = []
    edges: set[tuple[str, str]] = set()
    signatures: dict[str, dict[str, str]] = {}
    for topic_id, index, place in rows:
        place_id = str(place.get("id") or f"{topic_id}:place:{index + 1}")
        path = f"/{topic_id}/entities/{index}"
        # A place nobody knows of is joined by its own roads, and only the first counts: until it is found it can't
        # be what joins two others (finds-and-old-stories.md, 4.4).
        connected_ids = (tuple(road["to"] for road in own_roads(place))[:1] if place_id in hidden
                         else _id_list(place.get("connected_place_ids")))
        valid_targets: list[str] = []
        if not connected_ids:
            issues.append(
                WorldIssue(
                    code="place_connection_required",
                    subject={"topic_id": topic_id, "place_id": place_id},
                    path=f"{path}/connected_place_ids",
                    message="Every contracted place requires at least one canonical route endpoint.",
                    evidence={"connected_place_ids": []},
                )
            )
        for target_id in connected_ids:
            if target_id == place_id:
                issues.append(
                    WorldIssue(
                        code="spatial_route_self_reference",
                        subject={"topic_id": topic_id, "place_id": place_id},
                        path=f"{path}/connected_place_ids",
                        message="A place cannot use itself as a travel route endpoint.",
                        evidence={"target_place_id": target_id},
                    )
                )
                continue
            if target_id not in place_ids:
                issues.append(
                    WorldIssue(
                        code="spatial_route_target_unknown",
                        subject={"topic_id": topic_id, "place_id": place_id},
                        path=f"{path}/connected_place_ids",
                        message="Travel route endpoints must resolve to canonical places.",
                        evidence={"target_place_id": target_id},
                    )
                )
                continue
            valid_targets.append(target_id)
            if target_id in hidden and place_id not in hidden:
                continue  # no road of the world leads there
            edges.add(cast(tuple[str, str], tuple(sorted((place_id, target_id)))))
        signature = place.get("travel_route_signature")
        if signature is None and place_id in hidden:
            continue
        if signature is None:
            issues.append(
                WorldIssue(
                    code="travel_route_signature_required",
                    subject={"topic_id": topic_id, "place_id": place_id},
                    path=f"{path}/travel_route_signature",
                    message="Every contracted place requires bounded travel constraints.",
                    evidence={"valid_target_ids": sorted(valid_targets)},
                )
            )
            continue
        payload, signature_issues = _signature_payload(signature)
        for code in signature_issues:
            issues.append(
                WorldIssue(
                    code=code,
                    subject={"topic_id": topic_id, "place_id": place_id},
                    path=f"{path}/travel_route_signature",
                    message="Travel route signature does not satisfy the categorical contract.",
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
        for code in route_way_findings(signature):  # its way and access agree with its access mode (phase 3)
            issues.append(
                WorldIssue(
                    code=code,
                    subject={"topic_id": topic_id, "place_id": place_id},
                    path=f"{path}/travel_route_signature",
                    message="A route's way and required access must agree with its access mode.",
                    evidence={"signature": dict(signature)},
                )
            )
        signatures[place_id] = payload
        for component, forbidden_values in _FORBIDDEN_VALUES.items():
            value = payload.get(component, "")
            if value in forbidden_values:
                issues.append(
                    WorldIssue(
                        code="unbounded_spatial_route",
                        subject={"topic_id": topic_id, "place_id": place_id},
                        path=f"{path}/travel_route_signature/{component}",
                        message=(
                            "Routes must expose non-zero travel, bounded access, "
                            "blockers, and concrete failure conditions."
                        ),
                        evidence={"component": component, "value": value},
                    )
                )

    if len(place_ids) >= 2:
        components = _connected_components(place_ids, edges)
        if len(components) != 1:
            issues.append(
                WorldIssue(
                    code="spatial_graph_disconnected",
                    subject={"topic_id": "", "place_id": ""},
                    path="/spatial_route_portfolio/components",
                    message="All campaign places must be reachable through explicit routes.",
                    evidence={"components": [list(value) for value in components]},
                )
            )
        contract = _graph_contract(topic_graph)
        depth = str(contract.get("depth") or _mapping(topic_graph).get("depth") or "standard")
        required_routes = int(
            contract.get("minimum_route_count")
            or minimum_route_count(len(place_ids), depth)
        )
        if len(edges) < required_routes:
            issues.append(
                WorldIssue(
                    code="spatial_route_count_below_depth_floor",
                    subject={"topic_id": "", "place_id": ""},
                    path="/spatial_route_portfolio/routes",
                    message="The route graph is too sparse for the selected campaign depth.",
                    evidence={
                        "depth": depth,
                        "route_count": len(edges),
                        "minimum_route_count": required_routes,
                        "routes": [list(value) for value in sorted(edges)],
                    },
                )
            )
    if len(place_ids) >= 5:
        for component in _DIVERSITY_COMPONENTS:
            values = sorted(
                {
                    payload.get(component, "")
                    for payload in signatures.values()
                    if payload.get(component)
                }
            )
            if len(values) < 2:
                issues.append(
                    WorldIssue(
                        code="spatial_route_portfolio_too_uniform",
                        subject={"topic_id": "", "place_id": ""},
                        path=f"/spatial_route_portfolio/{component}",
                        message="Larger worlds require varied travel times, modes, blockers, and failures.",
                        evidence={"component": component, "values": values},
                    )
                )
    return tuple(replace(issue, blocking=issue.code in _BLOCKING_CODES) for issue in ordered(issues))


def spatial_reachability_report(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> dict[str, Any]:
    required_domains = contract_domains(topic_graph, "spatial_route_contract")
    rows = _place_rows(topic_rows, required_domains)
    place_ids = {
        str(place.get("id") or "")
        for _topic, _index, place in rows
        if str(place.get("id") or "")
    }
    edges = {
        tuple(sorted((source_id, target_id)))
        for _topic, _index, place in rows
        if (source_id := str(place.get("id") or ""))
        for target_id in _id_list(place.get("connected_place_ids"))
        if target_id in place_ids and target_id != source_id
    }
    signatures = {
        place_id: payload
        for _topic, index, place in rows
        if (place_id := str(place.get("id") or f"place:{index + 1}"))
        and (
            payload := _signature_payload(place.get("travel_route_signature"))[0]
        )
        is not None
    }
    contract = _graph_contract(topic_graph)
    depth = str(contract.get("depth") or _mapping(topic_graph).get("depth") or "standard")
    required_routes = int(
        contract.get("minimum_route_count")
        or minimum_route_count(len(place_ids), depth)
    )
    components = _connected_components(place_ids, cast(Any, edges)) if place_ids else ()
    issues = spatial_reachability_issues(topic_rows, topic_graph)
    return {
        "schema_version": "rpg_world_spatial_reachability_v1",
        "passed": not any(issue.blocking for issue in issues),
        "issues": [issue.as_dict() for issue in issues],
        "checks": {
            "required_domain_count": len(required_domains),
            "place_count": len(place_ids),
            "route_count": len(edges),
            "minimum_route_count": required_routes,
            "connected_component_count": len(components),
            "valid_signature_count": len(signatures),
            "component_diversity": {
                component: len(
                    {
                        payload.get(component, "")
                        for payload in signatures.values()
                        if payload.get(component)
                    }
                )
                for component in spatial_route_components()
            },
        },
        "routes": [
            {"source_place_id": source_id, "target_place_id": target_id}
            for source_id, target_id in sorted(edges)
        ],
        "components": [list(value) for value in components],
    }


__all__ = [
    "SpatialReachabilityCompilationError",
    "spatial_reachability_issues",
    "spatial_reachability_report",
]
