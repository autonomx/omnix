"""Everything that stops a generated world from being published, found in one pass. Pure.

Publication raises at the first thing it refuses. Fixing a world needs all of them: each blocking check is asked here
in the order publication asks it, and the later ones are asked even when an earlier one failed. ``worsened`` tells
whether an edit brought a problem the world did not have, which a problem that was only hidden before is not.
"""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.genesis.forge.world_forge_fact_pipeline import StructuredFactValidationError
from app.apps.rpg.genesis.forge.world_forge_integrity import WorldForgeIntegrityError
from app.apps.rpg.genesis.forge.world_forge_semantic_quality import WorldForgeSemanticQualityError

from .generation_compilation import _graph_audits, _review_rows, _with_accepted_concentrations
from .generation_exact_artifact import prepare_world_generation_audit_rows
from .generation_finding_policy import finding_waiver_policy_report
from .generation_named_claims import ObjectiveNamedClaimCompilationError, objective_named_claim_report
from .generation_strict_integrity import duplicate_canon_identifiers
from .graph_audit import GraphAuditError
from .play_section_publication import PlaySectionsRefused

Rows = Sequence[Mapping[str, Any]]
_WORDING = {"evidence", "message", "reason", "severity", "blocking", "candidates", "resolution"}
# How far the preparation of the published rows came: its topics are revalidated one by one, then the whole canon is
# audited, then the prepared rows are held to the blocking audits again. With nothing left there, the world is put
# together as publication would store it: how it plays is checked, then the rest. Each step hides the ones after it.
_TOPICS, _CANON, _PREPARED, _PLAY, _WHOLE = 0, 1, 2, 3, 4


@dataclass(frozen=True)
class PublicationProblem:
    """One thing publication refuses. ``issue`` is the check's own row, as a refused publish carries it."""

    check: str
    issue: Mapping[str, Any]

    @property
    def key(self) -> str:
        """What makes it the same problem after an edit: everything but how it is worded and counted."""
        named = {name: value for name, value in self.issue.items() if name not in _WORDING}
        return f"{self.check}:{json.dumps(named, sort_keys=True, ensure_ascii=False, default=str)}"


@dataclass(frozen=True)
class PublicationProblems:
    problems: tuple[PublicationProblem, ...]
    reached: int = _PREPARED

    @property
    def keys(self) -> Counter[str]:
        return Counter(problem.key for problem in self.problems)

    def worsened(self, before: PublicationProblems) -> tuple[PublicationProblem, ...]:
        """The problems an edit brought: those ``before`` did not have, in a check it had come to."""
        left, kept = before.keys, self.keys
        hidden = {f"prepare:{stage}" for stage in range(before.reached + 1, _WHOLE + 1)}
        if before.reached == _TOPICS and not any(
                kept[problem.key] for problem in before.problems if problem.check == f"prepare:{_TOPICS}"):
            hidden.add(f"prepare:{_TOPICS}")  # the first topic refused was put right, and the next one shows
        new = []
        for problem in self.problems:
            if left[problem.key] > 0:
                left[problem.key] -= 1
            elif problem.check.split("/")[0] not in hidden:
                new.append(problem)
        return tuple(new)


def _audited(rows: Rows, graph: Mapping[str, Any], prefix: str = "") -> list[PublicationProblem]:
    """What the blocking audits refuse in ``rows``. An advisory audit blocks nothing, so it isn't run."""
    found = [PublicationProblem(f"{prefix}unique_identifiers", {"code": "duplicate_canonical_identifier", **item.as_dict()})
             for item in duplicate_canon_identifiers(rows)]
    for audit in _graph_audits():
        try:
            audit.require(rows, graph)
        except GraphAuditError as exc:
            found += _of(f"{prefix}{audit.name}", exc.issues)
    try:
        ObjectiveNamedClaimCompilationError.check(objective_named_claim_report(rows))
    except ObjectiveNamedClaimCompilationError as exc:
        found += _of(f"{prefix}objective_named_claims", exc.issues)
    return found


def _of(check: str, issues: Iterable[Any]) -> list[PublicationProblem]:
    return [PublicationProblem(check, dict(issue) if isinstance(issue, Mapping) else issue.as_dict()) for issue in issues]


def refusal_problem(error: Exception) -> PublicationProblem:
    """A refusal that names nothing in the world: it is shown, and nobody can be asked to edit it away."""
    code = str(error).split(":", 1)[0].strip()[:120]
    return PublicationProblem("publication", {"code": code or type(error).__name__, "message": str(error)[:400]})


def rehearsal_problems(error: Exception | None) -> PublicationProblems:
    """What putting the whole world together was refused for, once the checks above name nothing."""
    if error is None:
        return PublicationProblems((), _WHOLE)
    if isinstance(error, PlaySectionsRefused):
        return PublicationProblems(tuple(_of(f"prepare:{_PLAY}", (
            {"code": "world_play_section", "finding": row, "message": row} for row in error.findings))), _PLAY)
    problem = refusal_problem(error)
    return PublicationProblems((PublicationProblem(f"prepare:{_WHOLE}", problem.issue),), _WHOLE)


def _prepared(run: Mapping[str, Any], world: Mapping[str, Any], rows: Rows) -> tuple[list[PublicationProblem], int]:
    try:
        prepared = prepare_world_generation_audit_rows(run=run, world=world, topic_rows=rows)
    except StructuredFactValidationError as exc:
        return _of(f"prepare:{_TOPICS}", exc.issues), _TOPICS
    except WorldForgeSemanticQualityError as exc:
        return _of(f"prepare:{_TOPICS}", (issue for issue in exc.report.issues if issue.severity == "error")), _TOPICS
    except WorldForgeIntegrityError as exc:
        return _of(f"prepare:{_CANON}", exc.issues), _CANON
    except (KeyError, TypeError, ValueError) as exc:
        return [refusal_problem(exc)], _TOPICS
    return _audited(prepared.topic_rows, prepared.graph, f"prepare:{_PREPARED}/"), _PREPARED


def publication_problems(run: Mapping[str, Any], world: Mapping[str, Any], rows: Rows) -> PublicationProblems:
    """Every problem of a generated world. ``run`` is the one publication compiles (its graph with the release
    contracts, its review results in it)."""
    found = _audited(rows, dict(run.get("graph") or {}))
    accepted = _with_accepted_concentrations(run, finding_waiver_policy_report(_review_rows(run, None)))
    prepared, reached = _prepared(accepted, world, rows)
    seen = {(problem.check, problem.key.split(":", 1)[1]) for problem in found}
    # The prepared rows are the same world normalised: what was already found in it is one problem, not two.
    fresh = [problem for problem in prepared
             if (problem.check.partition("/")[2], problem.key[len(problem.check) + 1:]) not in seen]
    return PublicationProblems((*found, *fresh), reached)


__all__ = ["PublicationProblem", "PublicationProblems", "publication_problems", "refusal_problem", "rehearsal_problems"]
