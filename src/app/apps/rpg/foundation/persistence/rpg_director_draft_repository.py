"""A director's quest before it is played (docs/rpg/design/director-quests.md, The preview; migration 0218)."""
from __future__ import annotations

import json
from typing import Any

from app.persistence.tenant import TenantContext

# A claim older than this was left by a process that stopped: the draft may be written again (longer than the
# longest job: an Epic story's chapters and its repair).
STALE_CLAIM_SECONDS = 1800
_COLUMNS = ("draft_id, scope, owner_id, status, brief, options, note, package, report, previous, progress, model,"
            " claimed_at, updated_at,"
            " status = 'writing' AND claimed_at >= CURRENT_TIMESTAMP - make_interval(secs => %s)")


def _dumps(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False, sort_keys=True)


def _json(value: object, empty: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, (str, bytes)):
        try:
            return json.loads(value)
        except ValueError:
            return empty
    return empty


def _stamp(value: Any) -> str:
    """A claim as text, always in UTC: the job compares it with the one the request stored, and two connections with
    other time zones would write the same instant two ways."""
    from datetime import timezone

    if getattr(value, "tzinfo", None) is not None:
        value = value.astimezone(timezone.utc)
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _row(row: Any) -> dict[str, Any]:
    return {"draft_id": str(row[0]), "scope": str(row[1]), "owner_id": str(row[2]), "status": str(row[3]),
            "brief": str(row[4]), "options": _json(row[5], {}), "note": str(row[6]), "package": _json(row[7], {}),
            "report": _json(row[8], {}), "previous": _json(row[9], {}), "progress": _json(row[10], {}),
            "model": str(row[11]), "claim": _stamp(row[12]), "updated_at": _stamp(row[13]), "busy": bool(row[14])}


class PostgresRpgDirectorDraftRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def create(self, context: TenantContext, *, draft_id: str, scope: str, owner_id: str, brief: str,
               options: dict[str, Any]) -> str:
        """A new draft, being written: returns its claim (the job finishes it with that)."""
        row = self.connection.execute(
            "INSERT INTO omnix_rpg_director_drafts (workspace_id, draft_id, scope, owner_id, brief, options)"
            " VALUES (%s, %s, %s, %s, %s, %s::jsonb) RETURNING claimed_at",
            (context.workspace_id, draft_id, scope, owner_id, brief, _dumps(options)),
        ).fetchone()
        return _stamp(row[0])

    def lock_owner(self, context: TenantContext, scope: str, owner_id: str) -> None:
        """Hold an owner's drafts for this transaction (a check-then-create stays one at a time)."""
        self.connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                                (f"rpg-director:{context.workspace_id}:{scope}:{owner_id}",))

    def get(self, context: TenantContext, draft_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            f"SELECT {_COLUMNS} FROM omnix_rpg_director_drafts WHERE workspace_id = %s AND draft_id = %s",
            (STALE_CLAIM_SECONDS, context.workspace_id, draft_id),
        ).fetchone()
        return _row(row) if row is not None else None

    def for_owner(self, context: TenantContext, scope: str, owner_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        """An owner's drafts, the latest first, discarded ones left out."""
        rows = self.connection.execute(
            f"SELECT {_COLUMNS} FROM omnix_rpg_director_drafts WHERE workspace_id = %s AND scope = %s AND owner_id = %s"
            " AND status <> 'discarded' ORDER BY updated_at DESC, draft_id LIMIT %s",
            (STALE_CLAIM_SECONDS, context.workspace_id, scope, owner_id, max(1, min(200, int(limit)))),
        ).fetchall()
        return [_row(row) for row in rows]

    def progress(self, context: TenantContext, draft_id: str, *, claim: str, progress: dict[str, Any]) -> bool:
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_director_drafts SET progress = %s::jsonb, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND draft_id = %s AND status = 'writing' AND claimed_at = %s::timestamptz",
            (_dumps(progress), context.workspace_id, draft_id, claim),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def finish(self, context: TenantContext, draft_id: str, *, claim: str, ready: bool, package: dict[str, Any],
               report: dict[str, Any], model: str = "") -> bool:
        """A written draft's outcome: ready (its package and report) or failed (the report says why). False when the
        claim no longer holds it (discarded, or written again since)."""
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_director_drafts SET status = CASE WHEN %s THEN 'ready' ELSE 'failed' END,"
            " package = %s::jsonb, report = %s::jsonb, model = %s, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND draft_id = %s AND status = 'writing' AND claimed_at = %s::timestamptz",
            (ready, _dumps(package), _dumps(report), model[:200], context.workspace_id, draft_id, claim),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def rewrite(self, context: TenantContext, draft_id: str, *, note: str = "",
                options: dict[str, Any] | None = None) -> str | None:
        """Write the draft again (regenerate, with a note): the draft before is kept for one undo, and shown while the
        new one is written; a failed one does not replace a draft before kept already. Also takes a claim a stopped
        process left. None while it is being written, or when it is gone or settled."""
        row = self.connection.execute(
            """
            UPDATE omnix_rpg_director_drafts
               SET previous = CASE WHEN status = 'ready' OR (status = 'failed' AND NOT previous ? 'status')
                                   THEN jsonb_build_object('status', status, 'package', package, 'report', report,
                                                           'options', options, 'note', note, 'model', model)
                                   ELSE previous END,
                   status = 'writing', note = %s, options = COALESCE(%s::jsonb, options), progress = '{}'::jsonb,
                   claimed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
             WHERE workspace_id = %s AND draft_id = %s
               AND (status IN ('ready', 'failed')
                    OR (status = 'writing' AND claimed_at < CURRENT_TIMESTAMP - make_interval(secs => %s)))
            RETURNING claimed_at
            """,
            (note[:300], _dumps(options) if options is not None else None, context.workspace_id, draft_id,
             STALE_CLAIM_SECONDS),
        ).fetchone()
        return _stamp(row[0]) if row is not None else None

    def undo(self, context: TenantContext, draft_id: str) -> bool:
        """The draft before the last regenerate back in its place (once): a draft being written stops being written."""
        cursor = self.connection.execute(
            """
            UPDATE omnix_rpg_director_drafts
               SET status = previous->>'status', package = previous->'package', report = previous->'report',
                   options = previous->'options', note = previous->>'note', model = previous->>'model',
                   previous = '{}'::jsonb, progress = '{}'::jsonb, claimed_at = CURRENT_TIMESTAMP,
                   updated_at = CURRENT_TIMESTAMP
             WHERE workspace_id = %s AND draft_id = %s AND previous ? 'status'
               AND status IN ('ready', 'failed', 'writing')
            """,
            (context.workspace_id, draft_id),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def edit(self, context: TenantContext, draft_id: str, *, package: dict[str, Any], report: dict[str, Any],
             edited_from: dict[str, Any] | None = None) -> bool:
        """An author's text edit, checked again whole by the caller: the ready draft's package and report replaced,
        only while its package is still ``edited_from`` (one written again meanwhile is not overwritten)."""
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_director_drafts SET package = %s::jsonb, report = %s::jsonb, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND draft_id = %s AND status = 'ready'"
            " AND (%s::jsonb IS NULL OR package = %s::jsonb)",
            (_dumps(package), _dumps(report), context.workspace_id, draft_id,
             None if edited_from is None else _dumps(edited_from), None if edited_from is None else _dumps(edited_from)),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def settle(self, context: TenantContext, draft_id: str, status: str) -> bool:
        """Discard a draft, or mark an author's saved into the world; a draft being written may be discarded."""
        if status not in {"discarded", "saved"}:
            raise ValueError(f"director_draft_status_invalid:{status}")
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_director_drafts SET status = %s, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND draft_id = %s AND status IN ('writing', 'ready', 'failed')"
            " AND (%s = 'discarded' OR status = 'ready')",
            (status, context.workspace_id, draft_id, status),
        )
        return bool(getattr(cursor, "rowcount", 0))
