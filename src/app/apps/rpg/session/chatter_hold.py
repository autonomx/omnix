"""Chatter makes way for what the player waits for (docs/rpg/design/npc-chatter.md, 8).

Kept apart from ``session/chatter.py`` so the turn's path loads nothing of chatter's own. ``stop_chatter`` is a turn's
first act: it stops a conversation this process is writing and waits for nothing. Another process's is stopped by its
own watcher, which sees the lock. ``chatter_waits`` also holds the second lock for what runs outside a turn.
"""
from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from app.runtime.cancellation import CancellationToken

_WRITING: dict[str, set[CancellationToken]] = {}
_LOCK = threading.Lock()


@contextmanager
def writing(session_id: str) -> Iterator[CancellationToken]:
    """The token of a conversation being written here, which ``stop_chatter`` cancels."""
    token = CancellationToken()
    with _LOCK:
        _WRITING.setdefault(session_id, set()).add(token)
    try:
        yield token
    finally:
        with _LOCK:
            tokens = _WRITING.get(session_id, set())
            tokens.discard(token)
            if not tokens:
                _WRITING.pop(session_id, None)


def stop_chatter(session_id: str) -> None:
    """Tell this process's conversation of the campaign to stop. Never raises, never waits."""
    with _LOCK:
        tokens = list(_WRITING.get(session_id, ()))
    for token in tokens:
        try:
            token.cancel()
        except Exception:  # noqa: BLE001 - what it would have said is thrown away in any case
            import logging

            logging.getLogger(__name__).warning("rpg_chatter_not_stopped session=%s", session_id, exc_info=True)


def keep_chatter_away(session_id: str) -> Callable[[], None]:
    """Stop chatter and keep any from starting until the returned function is called, from any thread."""
    from app.apps.rpg.session.persistence.turn_order import keep_chatter_waiting

    stop_chatter(session_id)
    return keep_chatter_waiting(session_id)


@contextmanager
def chatter_waits(session_id: str) -> Iterator[None]:
    """``keep_chatter_away`` for a block."""
    let_go = keep_chatter_away(session_id)
    try:
        yield
    finally:
        let_go()


__all__ = ["chatter_waits", "keep_chatter_away", "stop_chatter", "writing"]
