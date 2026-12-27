"""Central severity and waiver policy for World Forge findings."""
from __future__ import annotations

from collections import Counter
from typing import Any, Mapping, Sequence
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping

_FATAL_CODES = {
    "duplicate_id",
    "duplicate_canonical_identifier",
    "topic_candidate_invalid",
    "topic_candidate_missing",
    "unresolved_profile_reference",
    "profile_reference_wrong_domain",
    "dangling_relationship_endpoint",
    "geography_cycle",
}
_WARNING_CODES = {
    "section_title_required",
    "naming_similarity",
    "near_duplicate_name",
    "lexical_repetition",
    "style_repetition",
    "presentation_summary_short",
}
# A structurally recovered candidate asks a reviewer to look before promotion; publication revalidates the recovered
# rows in full, so once reviewed the finding may be waived (Q-308). A minimum-viability stand-in keeps its own code
# and stays an error.
_WARNING_PREFIXES = ("structured_recovery_",)
_ALLOWED_SEVERITIES = {"info", "warning", "error", "fatal"}
_WAIVABLE_SEVERITIES = {"info", "warning"}
REFERENCE_CONCENTRATION = "suspicious_reference_concentration"
# Errors that ask a question only a person can answer. A topic built around one enemy or one court points most of its
# entries at it: a flaw in some worlds and the design of others, so whoever reviews the topic may accept it.
_REVIEWER_DECIDED_ERRORS = {REFERENCE_CONCENTRATION}


def _findings(validation: Mapping[str, Any]) -> list[dict[str, Any]]:
    value = validation.get("outstanding_findings")
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        value = validation.get("issues")
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    return [dict(item) for item in value if isinstance(item, Mapping)]


def finding_severity(finding: Mapping[str, Any]) -> str:
    """Resolve severity fail-closed, with structural codes overriding provider labels."""

    code = str(finding.get("code") or "unknown")
    if code in _FATAL_CODES:
        return "fatal"
    explicit = str(finding.get("severity") or "").strip().casefold()
    if explicit in _ALLOWED_SEVERITIES:
        return explicit
    if code in _WARNING_CODES or code.startswith(_WARNING_PREFIXES):
        return "warning"
    return "error"


def _waivable(finding: Mapping[str, Any], severity: str) -> bool:
    if severity in _WAIVABLE_SEVERITIES:
        return True
    return severity == "error" and str(finding.get("code") or "") in _REVIEWER_DECIDED_ERRORS


def _finding_key(topic_id: str, finding: Mapping[str, Any]) -> tuple[str, ...]:
    return (
        topic_id,
        str(finding.get("code") or "unknown"),
        str(finding.get("item_id") or finding.get("entity_id") or ""),
        str(finding.get("field_id") or finding.get("field") or ""),
        str(finding.get("message") or ""),
    )


def finding_waiver_policy_report(
    result_rows: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Classify retained findings and decide whether waivers permit certification."""

    findings_by_key: dict[tuple[str, ...], dict[str, Any]] = {}
    active_waivers: list[dict[str, Any]] = []
    invalid_waivers: list[dict[str, Any]] = []
    blocking: list[dict[str, Any]] = []
    severity_counts: Counter[str] = Counter()

    for row in result_rows:
        topic_id = str(row.get("topic_id") or "")
        validation = _mapping(row.get("validation"))
        waiver = _mapping(validation.get("waiver"))
        waiver_status = str(
            validation.get("waiver_status") or waiver.get("status") or "none"
        ).casefold()
        reason = str(waiver.get("reason") or "").strip()
        accepted_by = str(waiver.get("accepted_by") or validation.get("accepted_by") or "")
        accepted_at = str(waiver.get("accepted_at") or validation.get("accepted_at") or "")

        for finding in _findings(validation):
            key = _finding_key(topic_id, finding)
            if key in findings_by_key:
                continue
            severity = finding_severity(finding)
            record = {
                **finding,
                "topic_id": topic_id,
                "severity": severity,
                "waiver_status": waiver_status,
            }
            findings_by_key[key] = record
            severity_counts[severity] += 1

            if waiver_status != "active":
                blocking.append({**record, "policy_reason": "finding_not_waived"})
                continue
            waiver_record = {
                "topic_id": topic_id,
                "code": str(finding.get("code") or "unknown"),
                "item_id": str(finding.get("item_id") or finding.get("entity_id") or ""),
                "field_id": str(finding.get("field_id") or finding.get("field") or ""),
                "severity": severity,
                "reason": reason,
                "accepted_by": accepted_by,
                "accepted_at": accepted_at,
            }
            if not reason:
                invalid = {**waiver_record, "policy_reason": "waiver_reason_required"}
                invalid_waivers.append(invalid)
                blocking.append({**record, "policy_reason": "waiver_reason_required"})
            elif not _waivable(finding, severity):
                invalid = {**waiver_record, "policy_reason": "severity_not_waivable"}
                invalid_waivers.append(invalid)
                blocking.append({**record, "policy_reason": "severity_not_waivable"})
            else:
                active_waivers.append(waiver_record)

    return {
        "schema_version": "rpg_world_finding_waiver_policy_v1",
        "passed": not blocking and not invalid_waivers,
        "severity_counts": dict(sorted(severity_counts.items())),
        "finding_count": len(findings_by_key),
        "active_waiver_count": len(active_waivers),
        "blocking_finding_count": len(blocking),
        "invalid_waiver_count": len(invalid_waivers),
        "active_waivers": active_waivers,
        "blocking_findings": blocking,
        "invalid_waivers": invalid_waivers,
        "waivable_severities": sorted(_WAIVABLE_SEVERITIES),
        "reviewer_decided_errors": sorted(_REVIEWER_DECIDED_ERRORS),
    }


def accepted_reference_concentrations(policy_report: Mapping[str, Any]) -> list[dict[str, str]]:
    """The topic fields whose concentrated references a reviewer accepted, for the publication's own check."""

    accepted = {
        (str(waiver.get("topic_id") or ""), str(waiver.get("field_id") or ""))
        for waiver in policy_report.get("active_waivers") or ()
        if waiver.get("code") == REFERENCE_CONCENTRATION
    }
    return [
        {"topic_id": topic_id, "field_id": field_id}
        for topic_id, field_id in sorted(accepted)
        if topic_id and field_id
    ]


__all__ = ["accepted_reference_concentrations", "finding_severity", "finding_waiver_policy_report"]
