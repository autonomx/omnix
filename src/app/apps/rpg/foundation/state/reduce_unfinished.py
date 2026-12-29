"""Reductions of what is waiting on the player: the ``unfinished`` part (after-hollowmere-plan.md, section 1)."""
from __future__ import annotations

from .changes import ActsDropped, ActsLeft, QuestionAsked, QuestionClosed
from .reduce_table import writes
from .reduce_writer import _Writer, ChangeRejected

_UNFINISHED = ("simulation_state", "unfinished")


@writes(QuestionAsked, QuestionClosed)
def _question(writer: _Writer, change: QuestionAsked | QuestionClosed) -> None:
    held = dict(writer.get(_UNFINISHED) or {})
    if isinstance(change, QuestionAsked):
        held["question"] = change.model_dump(mode="json", exclude={"type"})
    elif not held.pop("question", None):
        raise ChangeRejected("no question is open")
    writer.set(_UNFINISHED, held)


@writes(ActsLeft, ActsDropped)
def _acts(writer: _Writer, change: ActsLeft | ActsDropped) -> None:
    held = dict(writer.get(_UNFINISHED) or {})
    if isinstance(change, ActsLeft):
        held["acts"] = [act.model_dump(mode="json") for act in change.acts]
        held["offered"] = change.offered
    else:
        if not held.pop("acts", None):
            raise ChangeRejected("no act waits")
        held.pop("offered", None)
    writer.set(_UNFINISHED, held)
