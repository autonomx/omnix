"""Route-specific travel-effect certification for assembled worlds."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_route_effects import route_effect_components
from .graph_audit import WorldIssue, ordered
from .signature_contract import field_domains, signature_payload
from .topic_graph import fingerprint as _fingerprint, mapping as _map, topic_entities as _entities
from app.apps.rpg.foundation.safe_values import normalised_key as _normalise

_DIVERSITY = ("hazard_level", "supply_effect", "information_delay")
_UNBOUNDED = {"zero", "free", "instant", "global", "unlimited", "universal", "static", "none", "unknown", "placeholder"}
_MATERIAL_SUPPLY_EFFECTS = {"improves_supply", "stabilises_supply", "reduces_supply", "bottleneck_supply", "cuts_supply"}


def _payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "route_effect", route_effect_components(), refused=_UNBOUNDED)


def route_effect_issues(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> tuple[WorldIssue, ...]:
    domains = field_domains(topic_graph, "route_effects"); entities = _entities(topic_rows)
    places = [(topic, index, row) for topic, index, row in entities if topic in domains or "route_effects" in row]
    place_ids = {str(row.get("id") or "") for _topic, _index, row in places if str(row.get("id") or "")}
    issues = []; valid_payloads = []; route_pairs = set()
    for topic_id, index, place in places:
        place_id = str(place.get("id") or f"{topic_id}:place:{index + 1}"); base = f"/{topic_id}/entities/{index}/route_effects"
        connected_raw = place.get("connected_place_ids")
        connected = tuple(str(value).strip() for value in connected_raw if str(value).strip()) if isinstance(connected_raw, Sequence) and not isinstance(connected_raw, (str, bytes)) else ()
        effects = place.get("route_effects")
        if not isinstance(effects, Mapping):
            issues.append(WorldIssue("route_effects_required", base, "Every canonical connection requires endpoint-specific travel effects.", {}, {"place_id": place_id, "endpoint_id": ""})); continue
        effect_map = {str(key): value for key, value in effects.items() if str(key)}
        missing = sorted(set(connected) - set(effect_map)); extra = sorted(set(effect_map) - set(connected))
        if missing:
            issues.append(WorldIssue("route_effect_endpoint_missing", base, "Every connected endpoint requires a route-effect entry.", {"missing_endpoint_ids": missing}, {"place_id": place_id, "endpoint_id": missing[0]}))
        if extra:
            issues.append(WorldIssue("route_effect_endpoint_not_connected", base, "Route effects cannot invent endpoints outside connected_place_ids.", {"extra_endpoint_ids": extra}, {"place_id": place_id, "endpoint_id": extra[0]}))
        invalid_refs = sorted(endpoint for endpoint in connected if endpoint not in place_ids or endpoint == place_id)
        if invalid_refs:
            issues.append(WorldIssue("route_effect_endpoint_reference_invalid", base, "Route-effect endpoints must resolve to other canonical places.", {"invalid_endpoint_ids": invalid_refs}, {"place_id": place_id, "endpoint_id": invalid_refs[0]}))
        for endpoint in sorted(set(connected) & set(effect_map)):
            path = f"{base}/{endpoint}"; payload, codes = _payload(effect_map[endpoint])
            for code in codes:
                issues.append(WorldIssue(code, path, "Route-effect signature violates the bounded categorical contract.", {"signature": dict(effect_map[endpoint]) if isinstance(effect_map[endpoint], Mapping) else effect_map[endpoint]}, {"place_id": place_id, "endpoint_id": endpoint}))
            if payload is not None:
                valid_payloads.append(payload); route_pairs.add(tuple(sorted((place_id, endpoint))))
        market = _map(place.get("local_market_signature"))
        if _normalise(market.get("shock_sensitivity")) == "route_sensitive":
            material = any((_payload(effect_map.get(endpoint))[0] or {}).get("supply_effect") in _MATERIAL_SUPPLY_EFFECTS for endpoint in connected)
            if not material:
                issues.append(WorldIssue("route_sensitive_market_without_route_effect", base, "Route-sensitive markets require at least one route with a material supply effect.", {"connected_place_ids": list(connected)}, {"place_id": place_id, "endpoint_id": ""}))
    if len(valid_payloads) >= 4:
        counts: dict[Any, Any] = {}
        for payload in valid_payloads: counts.setdefault(_fingerprint(payload), 0); counts[_fingerprint(payload)] += 1
        if max(counts.values(), default=0) > max(2, len(valid_payloads) // 2):
            issues.append(WorldIssue("route_effect_portfolio_too_repetitive", "/route_effects/portfolio", "One exact route-effect template cannot dominate the route network.", {"route_effect_count": len(valid_payloads), "maximum_duplicate_count": max(counts.values())}, {"place_id": "", "endpoint_id": ""}))
        for component in _DIVERSITY:
            values = sorted({payload.get(component, "") for payload in valid_payloads if payload.get(component)})
            if len(values) < 2:
                issues.append(WorldIssue("route_effect_component_uniform", f"/route_effects/{component}", "Route hazards, supply effects, and information delays require network diversity.", {"component": component, "values": values}, {"place_id": "", "endpoint_id": ""}))
    return ordered(issues)


def route_effect_report(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> dict[str, Any]:
    domains = field_domains(topic_graph, "route_effects"); places = [row for topic, _index, row in _entities(topic_rows) if topic in domains or "route_effects" in row]
    issues = route_effect_issues(topic_rows, topic_graph)
    route_count = sum(len(_map(row.get("route_effects"))) for row in places)
    return {"schema_version": "rpg_world_route_effect_report_v1", "passed": not issues, "issues": [row.as_dict() for row in issues], "checks": {"contract_domain_ids": sorted(domains), "place_count": len(places), "directional_route_effect_count": route_count}}


__all__ = ["route_effect_issues", "route_effect_report"]
