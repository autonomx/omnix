"""Faction-local information reach and delay certification."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_information_locality import information_locality_components
from .graph_audit import WorldIssue, ordered
from .signature_contract import field_domains, signature_payload
from .topic_graph import fingerprint as _fingerprint, mapping as _map, topic_entities as _entities
from app.apps.rpg.foundation.safe_values import normalised_key as _normalise

_DIVERSITY = ("channel_type", "latency_band", "distortion_risk")
_UNBOUNDED = {"instant", "global", "universal", "omniscient", "perfect", "unlimited", "none", "unknown", "placeholder"}
_LATENCY_RANK = {"same_day": 0, "one_day": 1, "several_days": 2, "one_week": 3, "irregular": 4, "event_triggered": 4}
_ROUTE_DELAY_RANK = {"same_day": 0, "one_day": 1, "several_days": 2, "one_week": 3, "irregular": 4, "courier_only": 4}


def _payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "information_locality", information_locality_components(), refused=_UNBOUNDED)


def _direct_delays(places: Mapping[str, Mapping[str, Any]]) -> dict[tuple[str, str], int]:
    delays = {}
    for place_id, place in places.items():
        for endpoint, effect in _map(place.get("route_effects")).items():
            payload = _map(effect); rank = _ROUTE_DELAY_RANK.get(_normalise(payload.get("information_delay")))
            if rank is not None:
                delays[(place_id, str(endpoint))] = rank
    return delays


def information_locality_issues(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> tuple[WorldIssue, ...]:
    domains = field_domains(topic_graph, "information_locality_signature"); entities = _entities(topic_rows)
    places = {str(row.get("id") or ""): row for topic, _index, row in entities if topic == "places" and str(row.get("id") or "")}
    groups = [(topic, index, row) for topic, index, row in entities if topic in domains or "information_locality_signature" in row]
    delays = _direct_delays(places); issues = []; payloads = {}; paths = {}
    for topic_id, index, group in groups:
        group_id = str(group.get("id") or f"{topic_id}:group:{index + 1}"); base = f"/{topic_id}/entities/{index}"; paths[group_id] = base
        anchor = str(group.get("information_anchor_place_id") or "").strip()
        raw_reach = group.get("information_place_ids")
        reach = tuple(str(value).strip() for value in raw_reach if str(value).strip()) if isinstance(raw_reach, Sequence) and not isinstance(raw_reach, (str, bytes)) else ()
        invalid = sorted({value for value in (*reach, anchor) if value and value not in places})
        if not anchor:
            issues.append(WorldIssue("information_anchor_required", f"{base}/information_anchor_place_id", "Faction information requires a canonical anchor place.", {}, {"group_id": group_id, "place_id": ""}))
        if not reach:
            issues.append(WorldIssue("information_reach_required", f"{base}/information_place_ids", "Faction information requires at least one canonical place in direct reach.", {}, {"group_id": group_id, "place_id": ""}))
        if invalid:
            issues.append(WorldIssue("information_place_reference_invalid", f"{base}/information_place_ids", "Information territory must resolve to canonical places.", {"invalid_place_ids": invalid}, {"group_id": group_id, "place_id": invalid[0]}))
        if anchor and reach and anchor not in reach:
            issues.append(WorldIssue("information_anchor_outside_reach", f"{base}/information_place_ids", "The anchor place must be included in direct information reach.", {"anchor_place_id": anchor}, {"group_id": group_id, "place_id": anchor}))
        if len(places) >= 4 and set(reach) == set(places):
            issues.append(WorldIssue("information_reach_universal", f"{base}/information_place_ids", "A faction cannot receive direct updates from every generated place.", {"place_count": len(places)}, {"group_id": group_id, "place_id": ""}))
        signature = group.get("information_locality_signature")
        if signature is None:
            issues.append(WorldIssue("information_locality_signature_required", f"{base}/information_locality_signature", "Faction information requires a bounded channel and delay signature.", {}, {"group_id": group_id, "place_id": ""})); continue
        payload, codes = _payload(signature)
        for code in codes:
            issues.append(WorldIssue(code, f"{base}/information_locality_signature", "Information-locality signature violates the categorical contract.", {"signature": dict(signature) if isinstance(signature, Mapping) else signature}, {"group_id": group_id, "place_id": ""}))
        if payload is None: continue
        payloads[group_id] = payload
        claimed = _LATENCY_RANK.get(payload.get("latency_band", ""))
        for endpoint in reach:
            if endpoint == anchor or claimed is None: continue
            route_rank = delays.get((anchor, endpoint))
            if route_rank is not None and claimed < route_rank:
                issues.append(WorldIssue("information_latency_faster_than_route", f"{base}/information_locality_signature/latency_band", "Faction latency cannot beat the direct route's information delay.", {"claimed_latency": payload.get("latency_band"), "route_delay_rank": route_rank}, {"group_id": group_id, "place_id": endpoint}))
            if route_rank is None and claimed == 0:
                issues.append(WorldIssue("same_day_information_without_direct_route", f"{base}/information_locality_signature/latency_band", "Same-day knowledge requires a direct canonical route from the information anchor.", {"anchor_place_id": anchor, "endpoint_place_id": endpoint}, {"group_id": group_id, "place_id": endpoint}))
    if len(groups) >= 4:
        by_signature: dict[Any, Any] = {}
        for group_id, payload in payloads.items(): by_signature.setdefault(_fingerprint(payload), []).append(group_id)
        for fingerprint, repeated in sorted(by_signature.items()):
            if len(repeated) > 1: issues.append(WorldIssue("duplicate_information_locality_signature", f"{paths[repeated[0]]}/information_locality_signature", "Multiple factions share the same complete information network.", {"fingerprint": fingerprint, "group_ids": sorted(repeated)}, {"group_id": repeated[0], "place_id": ""}))
        for component in _DIVERSITY:
            values = sorted({payload.get(component, "") for payload in payloads.values() if payload.get(component)})
            if len(values) < 2: issues.append(WorldIssue("information_locality_component_uniform", f"/information_locality/{component}", "Faction channels, latency, and distortion require portfolio diversity.", {"component": component, "values": values}, {"group_id": "", "place_id": ""}))
    return ordered(issues)


def information_locality_report(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> dict[str, Any]:
    domains = field_domains(topic_graph, "information_locality_signature"); groups = [row for topic, _index, row in _entities(topic_rows) if topic in domains or "information_locality_signature" in row]
    issues = information_locality_issues(topic_rows, topic_graph); valid = [payload for row in groups if (payload := _payload(row.get("information_locality_signature"))[0]) is not None]
    return {"schema_version": "rpg_world_information_locality_report_v1", "passed": not issues, "issues": [row.as_dict() for row in issues], "checks": {"contract_domain_ids": sorted(domains), "group_count": len(groups), "valid_signature_count": len(valid), "unique_signature_count": len({_fingerprint(row) for row in valid})}}


__all__ = ["information_locality_issues", "information_locality_report"]
