"""Place-local market certification for assembled worlds."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_local_markets import local_market_components
from .graph_audit import WorldIssue, ordered
from .signature_contract import field_domains, signature_payload
from .topic_graph import fingerprint as _fingerprint, mapping as _map, topic_entities as _entities
from app.apps.rpg.foundation.safe_values import normalised_key as _normalise

_DIVERSITY = ("supply_reliability", "price_level", "shock_sensitivity")
_ABSOLUTES = {"global", "universal", "unlimited", "instant", "static", "none", "unknown", "placeholder"}


def _payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "local_market", local_market_components(), refused=_ABSOLUTES)


def local_market_issues(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> tuple[WorldIssue, ...]:
    domains = field_domains(topic_graph, "local_market_signature"); places = [(topic, index, row) for topic, index, row in _entities(topic_rows) if topic in domains or "local_market_signature" in row]
    issues = []; payloads = {}; paths = {}
    for topic_id, index, place in places:
        place_id = str(place.get("id") or f"{topic_id}:place:{index + 1}"); path = f"/{topic_id}/entities/{index}/local_market_signature"; paths[place_id] = path
        signature = place.get("local_market_signature")
        if signature is None:
            issues.append(WorldIssue("local_market_signature_required", path, "Every generated place requires a bounded local market state.", {}, {"place_id": place_id})); continue
        payload, codes = _payload(signature)
        for code in codes:
            issues.append(WorldIssue(code, path, "Local market signature violates the categorical contract.", {"signature": dict(signature) if isinstance(signature, Mapping) else signature}, {"place_id": place_id}))
        if payload is None: continue
        payloads[place_id] = payload
        scale = _map(place.get("economic_scale_signature")); scarcity = _normalise(scale.get("scarcity_level"))
        if scarcity in {"scarce", "critical"} and payload.get("supply_reliability") == "robust":
            issues.append(WorldIssue("local_market_supply_conflicts_with_scarcity", path, "Scarce places cannot claim robust local supply.", {"scarcity_level": scarcity, "supply_reliability": "robust"}, {"place_id": place_id}))
        if scarcity == "critical" and payload.get("price_level") in {"discounted", "stable"}:
            issues.append(WorldIssue("local_market_price_conflicts_with_scarcity", path, "Critical scarcity requires elevated, volatile, crisis, or barter pricing.", {"scarcity_level": scarcity, "price_level": payload.get("price_level")}, {"place_id": place_id}))
    if len(places) >= 4:
        by_signature: dict[Any, Any] = {}
        for place_id, payload in payloads.items(): by_signature.setdefault(_fingerprint(payload), []).append(place_id)
        for fingerprint, repeated in sorted(by_signature.items()):
            if len(repeated) > 1: issues.append(WorldIssue("duplicate_local_market_signature", paths[repeated[0]], "Multiple places share the same complete local market state.", {"fingerprint": fingerprint, "place_ids": sorted(repeated)}, {"place_id": repeated[0]}))
        for component in _DIVERSITY:
            values = sorted({payload.get(component, "") for payload in payloads.values() if payload.get(component)})
            if len(values) < 2: issues.append(WorldIssue("local_market_component_uniform", f"/local_markets/{component}", "Place markets require distinct supply, price, and shock conditions.", {"component": component, "values": values}, {"place_id": ""}))
    return ordered(issues)


def local_market_report(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> dict[str, Any]:
    domains = field_domains(topic_graph, "local_market_signature"); places = [row for topic, _index, row in _entities(topic_rows) if topic in domains or "local_market_signature" in row]
    issues = local_market_issues(topic_rows, topic_graph); valid = [payload for row in places if (payload := _payload(row.get("local_market_signature"))[0]) is not None]
    return {"schema_version": "rpg_world_local_market_report_v1", "passed": not issues, "issues": [row.as_dict() for row in issues], "checks": {"contract_domain_ids": sorted(domains), "place_count": len(places), "valid_signature_count": len(valid), "unique_signature_count": len({_fingerprint(row) for row in valid})}}


__all__ = ["local_market_issues", "local_market_report"]
