"""The campaign a turn starts from: loaded once, kept for the turn, and a turn refused before it began."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator
from copy import deepcopy

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.session.turn.proposals import fold_at_load, take_folded

_TURN_START: ContextVar[dict[str, Any] | None] = ContextVar("RPG_TURN_START", default=None)


@contextmanager
def keeping_turn_start() -> Iterator[dict[str, Any]]:
    """Hand the caller the campaign the turn starts from, as the pipeline loads it (the turn route reports the
    TurnOutcome against it, instead of loading the campaign again: RQ-6.4)."""
    holder: dict[str, Any] = {}
    token = _TURN_START.set(holder)
    try:
        yield holder
    finally:
        _TURN_START.reset(token)


def _load(ctx: Any, *, fold: bool = True) -> dict[str, Any]:
    """Step 1: the turn-start campaign (a copy of the caller's, when it hands one in), as stored: the hero's simulation
    record was filled from the sheet when the campaign was created (``upgrades/hero_record.py``). The proposals
    pending from earlier turns are folded in (EV-11), unless ``fold`` is off (a rewind puts an earlier game back, and
    they wait for the turn after it)."""
    from app.apps.rpg.session.session_runtime_store import load_runtime_session

    override = _d(ctx.session_override)
    session = deepcopy(override) if override else _d(load_runtime_session(ctx.session_id))
    if not session:
        return session
    holder = _TURN_START.get()
    if holder is not None and "document" not in holder:
        holder["document"] = session  # the turn reduces copies of it: it stays as the turn found it
    take_folded()  # nothing an earlier turn in this context folded in is this one's
    counted = _d(ctx.action).get("turn_kind") != "world_tick"  # time passing is no turn of the hero's
    return fold_at_load(ctx.session_id, session, counted=counted) if fold else session


def _refused(ctx: Any, error: str, status_code: int, message: str) -> Any:
    ctx.result = {"ok": False, "error": error, "session_id": ctx.session_id, "status_code": status_code,
                  "message": message, "trace_id": ctx.trace_id}
    ctx.resolved = True
    return ctx
