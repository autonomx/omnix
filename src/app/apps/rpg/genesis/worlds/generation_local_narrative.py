"""Local narrative-opportunity certification for assembled worlds."""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_local_narrative import local_narrative_components
from .graph_audit import WorldIssue, ordered
from .signature_contract import field_domains, signature_payload
from .topic_graph import (
    fingerprint as _fingerprint,
)
from .topic_graph import (
    mapping as _map,
)
from .topic_graph import (
    topic_entities as _entities,
)
from app.apps.rpg.foundation.safe_values import text_tuple as _ids

_DIVERSITY = ("discovery_channel", "entry_mode", "consequence_scope")
_UNBOUNDED = {
    "global", "universal", "omniscient", "unlimited", "instant",
    "perfect", "none", "unknown", "placeholder",
}
_REFERENCE_FIELDS = {
    "local_place_ids": frozenset({"places"}),
    "local_pressure_ids": frozenset({"pressures"}),
    "local_actor_ids": frozenset({"actors"}),
    "local_group_ids": frozenset({"groups"}),
    "local_evidence_source_ids": frozenset({"places", "pressures", "actors", "groups"}),
}


def _payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "local_narrative", local_narrative_components(), refused=_UNBOUNDED)


def local_narrative_issues(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> tuple[WorldIssue, ...]:
    domains = field_domains(topic_graph, "local_narrative_signature")
    entities = _entities(topic_rows)
    registry = {
        str(row.get("id") or ""): (topic_id, row)
        for topic_id, _index, row in entities
        if str(row.get("id") or "")
    }
    opportunities = [
        (topic_id, index, row)
        for topic_id, index, row in entities
        if topic_id in domains or "local_narrative_signature" in row
    ]
    issues: list[WorldIssue] = []
    fingerprints: dict[str, list[str]] = {}
    pressure_counts: dict[str, int] = {}
    payloads: list[dict[str, str]] = []
    for topic_id, index, opportunity in opportunities:
        opportunity_id = str(opportunity.get("id") or f"{topic_id}:opportunity:{index + 1}")
        base = f"/{topic_id}/entities/{index}"
        references: dict[str, tuple[str, ...]] = {}
        for field, allowed_topics in _REFERENCE_FIELDS.items():
            values = _ids(opportunity.get(field))
            references[field] = values
            if not values:
                issues.append(WorldIssue(
                    "local_narrative_reference_required", f"{base}/{field}",
                    "Local narrative opportunities require explicit canonical grounding references.",
                    {"field": field},
                    {"opportunity_id": opportunity_id},
                ))
                continue
            invalid = sorted(
                value for value in values
                if value not in registry or registry[value][0] not in allowed_topics
            )
            if invalid:
                issues.append(WorldIssue(
                    "local_narrative_reference_invalid", f"{base}/{field}",
                    "Local narrative references must resolve to the expected canonical domains.",
                    {"field": field, "invalid_entity_ids": invalid},
                    {"opportunity_id": opportunity_id},
                ))
        local_ids = set().union(*(set(values) for field, values in references.items() if field != "local_evidence_source_ids"))
        remote_evidence = sorted(set(references["local_evidence_source_ids"]) - local_ids)
        if remote_evidence:
            issues.append(WorldIssue(
                "local_narrative_evidence_not_local", f"{base}/local_evidence_source_ids",
                "Evidence sources must also appear in the opportunity's local grounding set.",
                {"remote_evidence_source_ids": remote_evidence},
                {"opportunity_id": opportunity_id},
            ))
        local_places = set(references["local_place_ids"])
        for actor_id in references["local_actor_ids"]:
            actor = registry.get(actor_id)
            actor_place = str(_map(actor[1] if actor else {}).get("location_id") or "")
            if actor_place and actor_place not in local_places:
                issues.append(WorldIssue(
                    "local_narrative_actor_outside_places", f"{base}/local_actor_ids",
                    "Locally grounded actors must be located at one of the opportunity places.",
                    {"actor_id": actor_id, "actor_place_id": actor_place, "local_place_ids": sorted(local_places)},
                    {"opportunity_id": opportunity_id},
                ))
        signature = opportunity.get("local_narrative_signature")
        if signature is None:
            issues.append(WorldIssue(
                "local_narrative_signature_required", f"{base}/local_narrative_signature",
                "Local opportunities require a bounded discovery and consequence signature.", {},
                {"opportunity_id": opportunity_id},
            ))
            continue
        payload, codes = _payload(signature)
        for code in codes:
            issues.append(WorldIssue(
                code, f"{base}/local_narrative_signature",
                "Local narrative signature violates the categorical contract.",
                {"signature": dict(signature) if isinstance(signature, Mapping) else signature},
                {"opportunity_id": opportunity_id},
            ))
        if payload is None:
            continue
        payloads.append(payload)
        for pressure_id in set(references["local_pressure_ids"]):
            pressure_counts[pressure_id] = pressure_counts.get(pressure_id, 0) + 1
        if payload.get("information_scope") == "single_place" and len(local_places) != 1:
            issues.append(WorldIssue(
                "single_place_opportunity_has_multiple_places", f"{base}/local_place_ids",
                "A single-place discovery claim must identify exactly one canonical place.",
                {"local_place_ids": sorted(local_places)},
                {"opportunity_id": opportunity_id},
            ))
        if payload.get("information_scope") == "faction_reach" and local_places:
            reaches = [
                set(_ids(_map(registry.get(group_id, ("", {}))[1]).get("information_place_ids")))
                for group_id in references["local_group_ids"]
            ]
            if not any(local_places.issubset(reach) for reach in reaches):
                issues.append(WorldIssue(
                    "local_narrative_exceeds_faction_information_reach", f"{base}/local_narrative_signature/information_scope",
                    "Faction-reach discovery cannot cover places outside every referenced group's direct information territory.",
                    {"local_place_ids": sorted(local_places), "local_group_ids": list(references["local_group_ids"])},
                    {"opportunity_id": opportunity_id},
                ))
        identity = {
            "signature": payload,
            **{field: sorted(values) for field, values in references.items()},
        }
        fingerprints.setdefault(_fingerprint(identity), []).append(opportunity_id)
    for fingerprint, repeated in sorted(fingerprints.items()):
        if len(repeated) > 1:
            issues.append(WorldIssue(
                "duplicate_local_narrative_opportunity", "/local_narrative/portfolio",
                "Multiple opportunities share the same complete local grounding and discovery profile.",
                {"fingerprint": fingerprint, "opportunity_ids": sorted(repeated)},
                {"opportunity_id": repeated[0]},
            ))
    if len(opportunities) >= 4:
        maximum = max(pressure_counts.values(), default=0)
        if maximum > math.ceil(len(opportunities) * 0.75):
            dominant = sorted(key for key, value in pressure_counts.items() if value == maximum)
            issues.append(WorldIssue(
                "local_narrative_pressure_concentration_high", "/local_narrative/pressure_concentration",
                "One pressure cannot drive almost every local narrative opportunity.",
                {"pressure_ids": dominant, "opportunity_count": len(opportunities), "maximum_count": maximum},
                {"opportunity_id": dominant[0] if dominant else ""},
            ))
        for component in _DIVERSITY:
            component_values = sorted({payload.get(component, "") for payload in payloads if payload.get(component)})
            if len(component_values) < 2:
                issues.append(WorldIssue(
                    "local_narrative_component_uniform", f"/local_narrative/{component}",
                    "Discovery channels, entry modes, and consequence scopes require portfolio diversity.",
                    {"component": component, "values": component_values},
                    {"opportunity_id": ""},
                ))
    return ordered(issues)


def local_narrative_report(
    topic_rows: Sequence[Mapping[str, Any]],
    topic_graph: Mapping[str, Any] | None,
) -> dict[str, Any]:
    domains = field_domains(topic_graph, "local_narrative_signature")
    opportunities = [
        row for topic_id, _index, row in _entities(topic_rows)
        if topic_id in domains or "local_narrative_signature" in row
    ]
    issues = local_narrative_issues(topic_rows, topic_graph)
    valid = [payload for row in opportunities if (payload := _payload(row.get("local_narrative_signature"))[0]) is not None]
    return {
        "schema_version": "rpg_world_local_narrative_report_v1",
        "passed": not issues,
        "issues": [row.as_dict() for row in issues],
        "checks": {
            "contract_domain_ids": sorted(domains),
            "opportunity_count": len(opportunities),
            "valid_signature_count": len(valid),
            "unique_signature_count": len({_fingerprint(row) for row in valid}),
        },
    }


__all__ = [
    "local_narrative_issues",
    "local_narrative_report",
]
