"""The budget of a world newborn's naming (docs/rpg/design/living-world.md, section 4; migration 0228), kept outside
the campaign document, one row per campaign, child and birth revision.

As talk lines keep theirs (``rpg_talk_lines_repository``): the row is made at 0 calls by the turn's after-commit hook,
before its job; each call is first **claimed** by one statement that raises ``calls_spent`` only while it is below 2
and the row is ``waiting``, committed before the call. A claim never inserts: no row, no call. A row that proposed a
name is ``proposed``; one whose calls are spent without a name is ``spent``, and the newborn stays described. Rows go
with their campaign and workspace (cascades) and are never exported.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.persistence.tenant import TenantContext

MAX_CALLS = 2


class PostgresRpgLivesNamesRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def make(self, context: TenantContext, campaign_id: str, child_id: str, *, birth_revision: int) -> bool:
        """The naming's row at 0 calls (the after-commit hook's, before its job); a row that exists is left alone.
        True when it was made."""
        cursor = self.connection.execute(
            "INSERT INTO omnix_rpg_lives_names (workspace_id, campaign_id, child_id, birth_revision)"
            " VALUES (%s, %s, %s, %s) ON CONFLICT (workspace_id, campaign_id, child_id, birth_revision) DO NOTHING",
            (context.workspace_id, campaign_id, child_id[:300], max(0, int(birth_revision))),
        )
        return bool(getattr(cursor, "rowcount", 0))

    def known(self, context: TenantContext, campaign_id: str, child_ids: Sequence[str], *,
              undone: bool = False) -> set[str]:
        """Which of these children have a row at any birth revision (the hook queues the others). With ``undone``
        (after a rewind or a restore) a ``proposed`` row doesn't count: its name may have been undone with its
        timeline; a ``waiting`` row (a job at work) or a ``spent`` one (described for good) still does."""
        ids = [str(value) for value in dict.fromkeys(child_ids) if str(value)]
        if not ids:
            return set()
        found = self.connection.execute(
            "SELECT DISTINCT child_id FROM omnix_rpg_lives_names"
            " WHERE workspace_id = %s AND campaign_id = %s AND child_id = ANY(%s)"
            " AND NOT (%s AND state = 'proposed') LIMIT %s",
            (context.workspace_id, campaign_id, ids, undone, len(ids)),
        ).fetchall()
        return {str(row[0]) for row in found}

    def claim(self, context: TenantContext, campaign_id: str, child_id: str, *, birth_revision: int) -> int | None:
        """Claim one model call: the calls now spent (1 or 2), or None when none is left, the row is done or there is
        no row. The caller commits before it calls."""
        row = self.connection.execute(
            "UPDATE omnix_rpg_lives_names SET calls_spent = calls_spent + 1, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND campaign_id = %s AND child_id = %s AND birth_revision = %s"
            " AND calls_spent < %s AND state = 'waiting' RETURNING calls_spent",
            (context.workspace_id, campaign_id, child_id, int(birth_revision), MAX_CALLS),
        ).fetchone()
        return int(row[0]) if row is not None else None

    def finish(self, context: TenantContext, campaign_id: str, child_id: str, *, birth_revision: int,
               proposed: bool) -> bool:
        """The row done: ``proposed`` when a name was given to the campaign, else ``spent`` (no call is made again)."""
        cursor = self.connection.execute(
            "UPDATE omnix_rpg_lives_names SET state = %s, updated_at = CURRENT_TIMESTAMP"
            " WHERE workspace_id = %s AND campaign_id = %s AND child_id = %s AND birth_revision = %s"
            " AND state = 'waiting'",
            ("proposed" if proposed else "spent", context.workspace_id, campaign_id, child_id, int(birth_revision)),
        )
        return bool(getattr(cursor, "rowcount", 0))


__all__ = ["MAX_CALLS", "PostgresRpgLivesNamesRepository"]
