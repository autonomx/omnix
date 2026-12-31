"""The prompt inspector's recorder in play (takes-inspector-pacing-settings.md, part 2; Q-558, Q-559).

A finished record is handed here by ``model_records``. It waits in a bounded queue for one writer thread, which keeps
it in ``omnix_rpg_model_call_records`` when the workspace's operator has switched the inspector on. The turn's thread
never writes and never waits: a full queue drops the record, counted and logged, and a write that fails is logged and
dropped. A call of a turn under way waits for the turn's id (``model_records.TurnMark``). The switch is the database's
(the insert reads it), and a workspace known to be off is not queued for ``SWITCH_SECONDS``, so a process may take that
long to notice it was switched on elsewhere; one switched off records nothing from that moment.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Any

from app.apps.rpg.foundation import model_records
from app.apps.rpg.foundation.persistence.rpg_model_call_repository import in_unit_of_work

logger = logging.getLogger(__name__)
QUEUE_MOST = 256
SWITCH_SECONDS = 10.0

_QUEUE: queue.Queue[tuple[Any, model_records.ModelCallRecord]] = queue.Queue(maxsize=QUEUE_MOST)
_OFF_UNTIL: dict[str, float] = {}
_LOCK = threading.Lock()
_WRITER: threading.Thread | None = None
_INSTALLED = False
_DROPPED = [0]


def install() -> None:
    """Record RPG's model calls in this process, where there is a database to keep them in. Called by
    ``provider_access`` as it hands out a provider, so every process that calls a model has it."""
    global _INSTALLED
    if _INSTALLED:
        return
    from app.persistence.runtime import uses_postgresql_runtime

    if not uses_postgresql_runtime():
        return
    with _LOCK:
        if not _INSTALLED:
            model_records.add_sink(_sink)
            _INSTALLED = True


def dropped() -> int:
    """The records this process dropped because the queue was full."""
    return _DROPPED[0]


def switched(workspace_id: str, enabled: bool) -> None:
    """The operator moved the switch in this process: the next call sees it."""
    now = time.monotonic()
    with _LOCK:
        for lapsed in [key for key, until in _OFF_UNTIL.items() if until <= now]:
            _OFF_UNTIL.pop(lapsed)
        if enabled:
            _OFF_UNTIL.pop(workspace_id, None)
        else:
            _OFF_UNTIL[workspace_id] = now + SWITCH_SECONDS


def _sink(record: model_records.ModelCallRecord) -> None:
    from app.runtime.tenant_context import current_tenant

    try:
        tenant = current_tenant()
    except RuntimeError:
        return
    if _OFF_UNTIL.get(tenant.workspace_id, 0.0) > time.monotonic():
        return
    mark = record.scope.get("turn")
    if isinstance(mark, model_records.TurnMark):
        mark.when_settled(lambda: _enqueue(tenant, record))
    else:
        _enqueue(tenant, record)


def _enqueue(tenant: Any, record: model_records.ModelCallRecord) -> None:
    global _WRITER
    try:
        _QUEUE.put_nowait((tenant, record))
    except queue.Full:
        with _LOCK:
            _DROPPED[0] += 1
            count = _DROPPED[0]
        if count == 1 or count % 100 == 0:
            logger.warning("rpg_prompt_inspector_queue_full dropped=%s", count)
        return
    with _LOCK:
        if _WRITER is None or not _WRITER.is_alive():
            _WRITER = threading.Thread(target=_write_all, name="rpg-prompt-inspector", daemon=True)
            _WRITER.start()


def _write_all() -> None:
    while True:
        tenant, record = _QUEUE.get()
        try:
            _write(tenant, record)
        except Exception:  # a record that cannot be kept is dropped: it decides nothing in play
            logger.warning("rpg_prompt_inspector_write_failed kind=%s", record.kind, exc_info=True)
        finally:
            _QUEUE.task_done()


def _write(tenant: Any, record: model_records.ModelCallRecord) -> None:
    from app.runtime.tenant_context import pop_tenant, push_tenant

    if _OFF_UNTIL.get(tenant.workspace_id, 0.0) > time.monotonic():
        return
    token = push_tenant(tenant)
    try:
        kept = in_unit_of_work(lambda records, context: records.insert(context, record.as_dict()), write=True)
    finally:
        pop_tenant(token)
    if kept is None:
        switched(tenant.workspace_id, False)


def flush(timeout_s: float = 10.0) -> bool:
    """Wait for the queue to empty (tests and tools); False when it did not in ``timeout_s``."""
    deadline = time.monotonic() + timeout_s
    while _QUEUE.unfinished_tasks:
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)
    return True


__all__ = ["QUEUE_MOST", "SWITCH_SECONDS", "dropped", "flush", "install", "switched"]
