"""What a release keeps of its certification: whether each audit passed and how often it found what, not every finding.

A release compiled from a generation run held every audit's findings twice over (the advisory reports once as compiled
and once after normalisation), 1.8 MB for Hollowmere, and each release made from it afterwards (a drawn place, a
starter area, a republication, an adoption) copied them all. Nothing reads them once the release is made: the writer's
page shows the run's own review, and the library leaves these reports out. The author's preview, compiled before
publication, still has them whole.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

# The reports whose findings nobody reads once the release is made.
AUDIT_REPORTS = ("advisory_audits", "post_normalisation_audits", "audit_stages")
_KEPT = ("schema_version", "passed", "failed_report_ids", "issue_counts", "resolved_count", "persistent_count",
         "introduced_count")


def _report(report: Mapping[str, Any]) -> dict[str, Any]:
    """``report`` without its findings: counted by code instead, and so for each report inside it."""
    kept = {key: report[key] for key in _KEPT if key in report}
    issues = report.get("issues")
    if isinstance(issues, (list, tuple)) and issues:
        codes = Counter(str(issue.get("code") or "") if isinstance(issue, Mapping) else "" for issue in issues)
        kept["issue_counts"] = dict(sorted(codes.items()))
    for key, value in report.items():
        if isinstance(value, Mapping) and key not in _KEPT:
            inner = {name: _report(row) for name, row in value.items() if isinstance(row, Mapping)} \
                if key == "reports" else _report(value)
            if inner:
                kept[key] = inner
    return kept


def kept_certification(certification: Mapping[str, Any] | None) -> dict[str, Any]:
    """``certification`` as a release keeps it. One already cut down comes back the same."""
    return {key: _report(value) if key in AUDIT_REPORTS and isinstance(value, Mapping) else value
            for key, value in dict(certification or {}).items()}


__all__ = ["AUDIT_REPORTS", "kept_certification"]
