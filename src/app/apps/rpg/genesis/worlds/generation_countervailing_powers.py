"""Countervailing-power portfolio certification for assembled worlds."""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from app.apps.rpg.genesis.forge.world_forge_countervailing_powers import countervailing_power_components
from .graph_audit import WorldIssue, ordered
from .signature_contract import contract_domains, field_domains, signature_payload
from .topic_graph import (
    fingerprint as _fingerprint,
)
from .topic_graph import (
    topic_entities as _entities,
)

_DIVERSITY = ("constraint_mechanism", "leverage_type", "vulnerability")
_ABSOLUTES = {"absolute", "unlimited", "unopposed", "universal", "invulnerable", "none", "unknown", "placeholder"}


def _domains(graph: Mapping[str, Any] | None) -> set[str]:
    return (contract_domains(graph, "countervailing_power_contract")
            | field_domains(graph, "countervailing_power_signature"))


def _payload(value: Any) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    return signature_payload(value, "countervailing_power", countervailing_power_components(), refused=_ABSOLUTES)


def countervailing_power_issues(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> tuple[WorldIssue, ...]:
    domains = _domains(topic_graph); entities = _entities(topic_rows)
    groups = [(topic, index, row) for topic, index, row in entities if topic in domains or "countervailing_power_signature" in row]
    group_ids = {str(row.get("id") or "") for _topic, _index, row in groups if str(row.get("id") or "")}
    issues = []; payloads = {}; constraints = {}; paths = {}
    for topic_id, index, group in groups:
        group_id = str(group.get("id") or f"{topic_id}:group:{index + 1}")
        base = f"/{topic_id}/entities/{index}"; paths[group_id] = base
        raw_targets = group.get("constrained_by_group_ids")
        targets = tuple(str(value).strip() for value in raw_targets if str(value).strip()) if isinstance(raw_targets, Sequence) and not isinstance(raw_targets, (str, bytes)) else ()
        constraints[group_id] = targets
        if not targets:
            issues.append(WorldIssue("countervailing_constraint_required", f"{base}/constrained_by_group_ids", "Every major power must be constrained by another canonical group.", {}, {"group_id": group_id}))
        invalid = sorted({value for value in targets if value not in group_ids or value == group_id})
        if invalid:
            issues.append(WorldIssue("countervailing_constraint_reference_invalid", f"{base}/constrained_by_group_ids", "Constraint references must resolve to other canonical groups.", {"invalid_group_ids": invalid}, {"group_id": group_id}))
        signature = group.get("countervailing_power_signature")
        if signature is None:
            issues.append(WorldIssue("countervailing_power_signature_required", f"{base}/countervailing_power_signature", "Major groups require a bounded countervailing-power signature.", {}, {"group_id": group_id})); continue
        payload, codes = _payload(signature)
        for code in codes:
            issues.append(WorldIssue(code, f"{base}/countervailing_power_signature", "Countervailing-power signature violates the categorical contract.", {"signature": dict(signature) if isinstance(signature, Mapping) else signature}, {"group_id": group_id}))
        if payload is not None:
            payloads[group_id] = payload
    count = len(groups)
    if count >= 3:
        adjacency = {group_id: {value for value in targets if value in group_ids and value != group_id} for group_id, targets in constraints.items()}
        undirected = {group_id: set(values) for group_id, values in adjacency.items()}
        for source, linked in adjacency.items():
            for target in linked:
                undirected.setdefault(target, set()).add(source)
        seen = set(); pending = [min(group_ids)] if group_ids else []
        while pending:
            current = pending.pop()
            if current in seen: continue
            seen.add(current); pending.extend(undirected.get(current, set()) - seen)
        if seen != group_ids:
            issues.append(WorldIssue("countervailing_power_graph_disconnected", "/countervailing_powers/graph", "Major powers must form one connected constraint graph.", {"unreachable_group_ids": sorted(group_ids - seen)}, {"group_id": ""}))
        by_signature: dict[Any, Any] = {}
        for group_id, payload in payloads.items(): by_signature.setdefault(_fingerprint(payload), []).append(group_id)
        for fingerprint, repeated in sorted(by_signature.items()):
            if len(repeated) > 1:
                issues.append(WorldIssue("duplicate_countervailing_power_signature", f"{paths[repeated[0]]}/countervailing_power_signature", "Multiple powers share the same complete constraint profile.", {"fingerprint": fingerprint, "group_ids": sorted(repeated)}, {"group_id": repeated[0]}))
        for component in _DIVERSITY:
            values = sorted({payload.get(component, "") for payload in payloads.values() if payload.get(component)})
            if len(values) < 2:
                issues.append(WorldIssue("countervailing_power_component_uniform", f"/countervailing_powers/{component}", "Constraint mechanisms, leverage, and vulnerabilities require portfolio diversity.", {"component": component, "values": values}, {"group_id": ""}))
        target_counts = {group_id: sum(group_id in values for values in adjacency.values()) for group_id in group_ids}
        maximum = max(target_counts.values(), default=0)
        if maximum > math.ceil(count * 0.75):
            dominant = sorted(group_id for group_id, value in target_counts.items() if value == maximum)
            issues.append(WorldIssue("countervailing_constraint_concentration_high", "/countervailing_powers/concentration", "One group cannot be the sole counterweight to almost every other power.", {"group_ids": dominant, "constraint_count": maximum, "group_count": count}, {"group_id": dominant[0]}))
    return ordered(issues)


def countervailing_power_report(topic_rows: Sequence[Mapping[str, Any]], topic_graph: Mapping[str, Any] | None) -> dict[str, Any]:
    domains = _domains(topic_graph); groups = [row for topic, _index, row in _entities(topic_rows) if topic in domains or "countervailing_power_signature" in row]
    issues = countervailing_power_issues(topic_rows, topic_graph)
    payloads = [_payload(row.get("countervailing_power_signature"))[0] for row in groups]
    valid = [row for row in payloads if row is not None]
    return {"schema_version": "rpg_world_countervailing_power_report_v1", "passed": not issues, "issues": [row.as_dict() for row in issues], "checks": {"contract_domain_ids": sorted(domains), "group_count": len(groups), "valid_signature_count": len(valid), "unique_signature_count": len({_fingerprint(row) for row in valid})}}


__all__ = ["countervailing_power_issues", "countervailing_power_report"]
