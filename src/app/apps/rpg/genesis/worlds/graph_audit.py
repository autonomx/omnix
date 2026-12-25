"""What a world graph audit is: one report, and the error a certified release raises when the report fails.

An audit module (``generation_<audit>.py``) supplies one report: ``passed``, its ``issues`` and what it counted. The
gate is that report read again, never a second audit: ``GraphAuditError.check`` raises when it failed, with the
report's blocking issues. An audit registered without an error is advisory (Q-308): its report is kept, and nothing
waits for it.

An issue is a ``WorldIssue``: a code, the path it stands at, a message for the reader, its evidence and the ids of
what it is about. An audit whose issue is a count over the whole world (a name used too often) or carries a claim
keeps its own issue type; the gate reads every issue in its saved form.

The error's message is ``<code>:`` and then each issue's fields joined by ``:``, the issues joined by ``;``; a field
is a key of the saved issue, with an optional format (``entity_ratio:.4f``). An audit whose issue does not read as a
list of fields overrides ``render``. ``compilation`` runs the audits in the order of its registry.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, ClassVar, NamedTuple

ReportFn = Callable[[Sequence[Mapping[str, Any]], Mapping[str, Any] | None], dict[str, Any]]


@dataclass(frozen=True)
class WorldIssue:
    """One thing an audit found. ``subject`` names what it is about (``{"place_id": …}``); ``{}`` for the world."""

    code: str
    path: str
    message: str
    evidence: Mapping[str, Any]
    subject: Mapping[str, str] = field(default_factory=dict)
    blocking: bool = True

    @property
    def key(self) -> tuple[str, ...]:
        return (self.code, *self.subject.values(), self.path)

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, **self.subject, "path": self.path, "message": self.message,
                "evidence": dict(self.evidence), "severity": "error" if self.blocking else "warning",
                "blocking": self.blocking}


def ordered(issues: Iterable[WorldIssue]) -> tuple[WorldIssue, ...]:
    """The issues by code, subject and path, the last of each kept."""
    unique = {issue.key: issue for issue in issues}
    return tuple(unique[key] for key in sorted(unique))


class GraphAuditError(ValueError):
    code: ClassVar[str]
    fields: ClassVar[tuple[str, ...]] = ("code", "path")

    def __init__(self, issues: Iterable[Mapping[str, Any]]) -> None:
        self.issues = tuple(issues)
        super().__init__(f"{self.code}:" + ";".join(self.render(issue) for issue in self.issues))

    @classmethod
    def render(cls, issue: Mapping[str, Any]) -> str:
        parts = []
        for name in cls.fields:
            key, _, spec = name.partition(":")
            parts.append(format(issue[key], spec))
        return ":".join(parts)

    @classmethod
    def check(cls, report: Mapping[str, Any]) -> None:
        """Raise when ``report`` failed, with its blocking issues."""
        if not report["passed"]:
            raise cls(issue for issue in report["issues"] if issue["blocking"])

    def as_dict(self) -> dict[str, Any]:
        return {"ok": False, "code": self.code, "issues": [dict(issue) for issue in self.issues]}


class GraphAudit(NamedTuple):
    name: str
    report: ReportFn
    error: type[GraphAuditError] | None = None
    certified_report: ReportFn | None = None  # what the gate reads, where a release is held to more than a draft

    def require(self, rows: Sequence[Mapping[str, Any]], graph: Mapping[str, Any] | None,
                report: Mapping[str, Any] | None = None) -> None:
        """Raise when a release may not have this world; ``report`` is the one already computed for it."""
        if self.error is None:
            return
        if self.certified_report is not None:
            report = self.certified_report(rows, graph)
        self.error.check(self.report(rows, graph) if report is None else report)


__all__ = ["GraphAudit", "GraphAuditError", "ReportFn", "WorldIssue", "ordered"]
