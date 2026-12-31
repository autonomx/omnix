"""The written lines of overheard conversations (docs/rpg/design/ambient-talk.md, section 8; migration 0227), kept
outside the campaign document, one row per conversation.

Two guarantees, whatever retries, crashes or duplicate workers do:

- **at most two model calls in all**: the row is made at 0 calls by the turn's after-commit hook, before its job;
  each call is first **claimed** by one statement that raises ``calls_spent`` only while it is below 2 and the row
  isn't closed, and that is committed before the call. A claim never inserts: no row, no call;
- **the first stored lines win**: lines are set only where the row has none and isn't closed.

Rows are pruned by the document (the conversations it no longer lists), never by age (section 8).
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.persistence.keyset import keyset_rows
from app.persistence.tenant import TenantContext

MAX_CALLS = 2
_COLUMNS = "conversation_id, revision, minute, calls_spent, closed, job_id, lines_jsonb"


def _row(row: Sequence[Any]) -> dict[str, Any]:
    lines = row[6]
    if isinstance(lines, str):
        lines = json.loads(lines)
    return {"conversation_id": str(row[0]), "revision": int(row[1]), "minute": int(row[2]),
            "calls_spent": int(row[3]), "closed": bool(row[4]), "job_id": str(row[5] or ""),
            "lines": [dict(line) for line in lines] if isinstance(lines, list) else None}


def line_state(row: Mapping[str, Any] | None, live_jobs: Iterable[str]) -> str:
    """How a thread's lines stand (section 8): ``written`` when stored; ``pending`` only while the row is not closed
    and its job is live; ``gist`` otherwise (closed, a job finished or failed, a job never made, no row)."""
    if row is None:
        return "gist"
    if row.get("lines"):
        return "written"
    if not row.get("closed") and row.get("job_id") and row["job_id"] in set(live_jobs):
        return "pending"
    return "gist"


class PostgresRpgTalkLinesRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def make(self, context: TenantContext, campaign_id: str, conversation_id: str, *, revision: int,
             minute: int) -> bool:
        """The conversation's row at 0 calls (the after-commit hook's, before its job); a row that exists is left
        alone. True when it was made."""
        cursor = self.connection.execute(
            "INSERT INTO omnix_rpg_talk_lines (workspace_id, campaign_id, conversation_id, revision, minute)"
            " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (workspace_id, campaign_id, conversation_id) DO NOTHING",
            (context.workspace_id, campaign_id, conversation_id, max(0, int(revision)), max(0, int(minute))),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def set_job(self, context: TenantContext, campaign_id: str, conversation_id: str, job_id: str) -> bool:
        """The job that writes the conversation's lines, recorded on its row (the reader never rebuilds the id)."""
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_talk_lines SET job_id = %s, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND campaign_id = %s AND conversation_id = %s AND job_id = ''",
            (job_id[:300], context.workspace_id, campaign_id, conversation_id),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def claim(self, context: TenantContext, campaign_id: str, conversation_id: str) -> int | None:
        """Claim one model call: the calls now spent (1 or 2), or None when none is left, the row is closed or
        there is no row. The caller commits before it calls."""
        row = self.connection.execute(
            "UPDATE omnix_rpg_talk_lines SET calls_spent = calls_spent + 1, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND campaign_id = %s AND conversation_id = %s"
            " AND calls_spent < %s AND NOT closed RETURNING calls_spent",
            (context.workspace_id, campaign_id, conversation_id, MAX_CALLS),
        ).fetchone()
        return int(row[0]) if row is not None else None

    def store(self, context: TenantContext, campaign_id: str, conversation_id: str,
              lines: Sequence[Mapping[str, Any]]) -> bool:
        """The conversation's lines, only where the row has none and isn't closed: the first stored win."""
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_talk_lines SET lines_jsonb = %s::jsonb, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND campaign_id = %s AND conversation_id = %s"
            " AND lines_jsonb IS NULL AND NOT closed",
            (json.dumps([dict(line) for line in lines]), context.workspace_id, campaign_id, conversation_id),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def close(self, context: TenantContext, campaign_id: str, conversation_id: str) -> bool:
        """No lines will come (the job ended without them): the thread shows its gist, and the prune may take it."""
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_talk_lines SET closed = TRUE, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND campaign_id = %s AND conversation_id = %s AND lines_jsonb IS NULL",
            (context.workspace_id, campaign_id, conversation_id),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def rows(self, context: TenantContext, campaign_id: str, conversation_ids: Sequence[str]) -> dict[str, dict[str, Any]]:
        """The rows of these conversations, by id."""
        ids = [str(value) for value in dict.fromkeys(conversation_ids) if str(value)]
        if not ids:
            return {}
        found = self.connection.execute(
            f"SELECT {_COLUMNS} FROM omnix_rpg_talk_lines"
            " WHERE workspace_id = %s AND campaign_id = %s AND conversation_id = ANY(%s) LIMIT %s",
            (context.workspace_id, campaign_id, ids, len(ids)),
        ).fetchall()
        return {str(row[0]): _row(row) for row in found}

    def undone_jobs(self, context: TenantContext, campaign_id: str) -> list[str]:
        """The job ids of the campaign's rows still without lines and not closed: those the prune asks the jobs about
        (no RPG SQL joins the jobs table)."""
        found = keyset_rows(
            self.connection,
            "SELECT DISTINCT job_id FROM omnix_rpg_talk_lines WHERE workspace_id = %s AND campaign_id = %s"
            " AND NOT closed AND lines_jsonb IS NULL AND job_id <> ''",
            (context.workspace_id, campaign_id),
            key=("job_id",),
        )
        return [str(row[0]) for row in found]

    def prune(self, context: TenantContext, campaign_id: str, *, revision: int, listed: Sequence[str],
              live_jobs: Sequence[str]) -> int:
        """Rows the document no longer lists, done (closed, written, or their job not live) and at or below the
        revision the caller read; a row whose job can still claim, and a later revision's rows, are left. The number
        pruned."""
        cursor = self.connection.execute(
            "DELETE FROM omnix_rpg_talk_lines WHERE workspace_id = %s AND campaign_id = %s AND revision <= %s"
            " AND (closed OR lines_jsonb IS NOT NULL OR job_id <> ALL(%s))"
            " AND conversation_id <> ALL(%s)",
            (context.workspace_id, campaign_id, int(revision), list(live_jobs), list(listed)),
        )
        return int(getattr(cursor, "rowcount", 0) or 0)

    def written(self, context: TenantContext, campaign_id: str, conversation_ids: Sequence[str]) -> list[dict[str, Any]]:
        """The written rows of these conversations, for a campaign's export (section 8)."""
        return [row for row in self.rows(context, campaign_id, conversation_ids).values() if row["lines"]]

    def put_imported(self, context: TenantContext, campaign_id: str, rows: Sequence[Mapping[str, Any]]) -> int:
        """An imported campaign's written rows, closed: they have no claims and are never pending."""
        written = 0
        for row in rows:
            lines = row.get("lines")
            conversation_id = str(row.get("conversation_id") or "")
            if not conversation_id or not isinstance(lines, list) or not lines:
                continue
            cursor = self.connection.execute(
                "INSERT INTO omnix_rpg_talk_lines (workspace_id, campaign_id, conversation_id, revision, minute,"
                " calls_spent, closed, lines_jsonb) VALUES (%s, %s, %s, %s, %s, %s, TRUE, %s::jsonb)"
                " ON CONFLICT (workspace_id, campaign_id, conversation_id) DO NOTHING",
                (context.workspace_id, campaign_id, conversation_id[:200], max(0, int(row.get("revision") or 0)),
                 max(0, int(row.get("minute") or 0)), MAX_CALLS, json.dumps([dict(line) for line in lines])),
            )
            written += int(getattr(cursor, "rowcount", 0) or 0)
        return written


__all__ = ["MAX_CALLS", "PostgresRpgTalkLinesRepository", "line_state"]
