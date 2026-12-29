"""The chronicle (docs/rpg/design/living-world.md, section 5; migration 0229), kept outside the campaign document.

- ``omnix_rpg_chronicle``: one row per notable committed event, written by ``commit_turn`` after its conditional
  ``UPDATE`` of the campaign succeeded, in the turn's transaction (``insert_rows``);
  ``cause`` (migration 0236) is why a world fact came about, the hero's alone: no digest or prompt reads it;
- ``omnix_rpg_chronicle_lines``: each revision's parent, written by ``record_revision`` wherever a campaign's revision
  moves (a turn's commit: in its own statement, ``turn_commit_write``), in the same transaction as its ``UPDATE
  omnix_rpg_campaigns`` (a persistence invariant, held by a gate).

The rows that count are those on the current revision's line of descent, found in one recursive query **seeded with
the current revision itself**, whether or not it has a parent row, walking parents while rows exist: a root (a new
campaign's first revision, an import's) counts its own rows at once. Nothing is ever marked or deleted for a rewind.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.persistence.tenant import TenantContext

LINE_MOST = 2000  # the most rows a read returns, newest first
TEXT_MOST = 400
_COLUMNS = ("revision", "ordinal", "day", "minute", "kind", "act", "subjects", "settlement", "text", "weight",
            "word_id", "source", "witnessed", "cause")
_KINDS = frozenset({"word", "death", "wedding", "birth", "match", "politics", "quest", "story", "economy", "fact"})


def _int(value: Any, *, low: int = 0, high: int | None = None) -> int:
    number = value if isinstance(value, int) and not isinstance(value, bool) else 0
    number = max(low, number)
    return min(high, number) if high is not None else number


def _text(value: Any, most: int) -> str:
    return " ".join(str(value).split())[:most] if isinstance(value, str) else ""


def clean_row(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """A row as stored: every field typed and clamped, an unknown kind refused (None). Used for the selector's rows
    and, the same way, for a transfer's rows, so an edited file can put nothing in that a turn wouldn't."""
    kind = _text(row.get("kind"), 40)
    if kind not in _KINDS:
        return None
    subjects = [_text(subject, 200) for subject in row.get("subjects") or () if _text(subject, 200)]
    return {"day": _int(row.get("day")), "minute": _int(row.get("minute")), "kind": kind,
            "act": _text(row.get("act"), 40), "subjects": sorted(dict.fromkeys(subjects))[:12],
            "settlement": _text(row.get("settlement"), 200), "text": _text(row.get("text"), TEXT_MOST),
            "weight": _int(row.get("weight"), high=9), "word_id": _text(row.get("word_id"), 300),
            "source": _text(row.get("source"), 40), "witnessed": row.get("witnessed") is True,
            "cause": _text(row.get("cause"), TEXT_MOST)}


def on_a_line(revision: int, parent: int) -> bool:
    """Whether ``parent`` is one a revision can follow; the first revision and a parent not before it record nothing."""
    return int(revision) >= 1 and 0 <= int(parent) < int(revision)


def record_revision(connection: Any, workspace_id: str, campaign_id: str, revision: int, parent: int) -> None:
    """A revision's parent, in the caller's transaction (beside its ``UPDATE omnix_rpg_campaigns``). Takes a
    connection, since archiving runs on a raw one. A parent at or above the revision records nothing."""
    revision, parent = int(revision), int(parent)
    if not on_a_line(revision, parent):
        return
    connection.execute(
        "INSERT INTO omnix_rpg_chronicle_lines (workspace_id, campaign_id, revision, parent) VALUES (%s, %s, %s, %s)"
        " ON CONFLICT (workspace_id, campaign_id, revision) DO NOTHING",
        (workspace_id, campaign_id, revision, parent),
    )


def insert_rows(connection: Any, workspace_id: str, campaign_id: str, revision: int,
                rows: Iterable[Mapping[str, Any]]) -> int:
    """The revision's rows, cleaned, in order; rows already there are left (a replay writes none twice)."""
    cleaned = [row for raw in rows if (row := clean_row(raw)) is not None]
    if not cleaned:
        return 0
    columns = "day, minute, kind, act, subjects, settlement, text, weight, word_id, source, witnessed, cause"
    cursor = connection.execute(
        f"INSERT INTO omnix_rpg_chronicle (workspace_id, campaign_id, revision, ordinal, {columns})"
        f" SELECT %s, %s, %s, ordinal, {columns} FROM jsonb_to_recordset(%s::jsonb) AS row(ordinal int, day int,"
        " minute int, kind text, act text, subjects jsonb, settlement text, text text, weight int, word_id text,"
        " source text, witnessed boolean, cause text)"
        " ON CONFLICT (workspace_id, campaign_id, revision, ordinal) DO NOTHING",
        (workspace_id, campaign_id, int(revision),
         json.dumps([{**row, "ordinal": ordinal} for ordinal, row in enumerate(cleaned)])))
    return int(getattr(cursor, "rowcount", 0) or 0)


def _row(values: Sequence[Any]) -> dict[str, Any]:
    row = dict(zip(_COLUMNS, values, strict=True))
    subjects = row["subjects"]
    row["subjects"] = json.loads(subjects) if isinstance(subjects, str) else list(subjects or ())
    return {**row, "revision": int(row["revision"]), "ordinal": int(row["ordinal"]), "day": int(row["day"]),
            "minute": int(row["minute"]), "weight": int(row["weight"]), "witnessed": bool(row["witnessed"])}


class PostgresRpgChronicleRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def on_line(self, context: TenantContext, campaign_id: str, revision: int, *,
                limit: int = LINE_MOST) -> list[dict[str, Any]]:
        """The rows on ``revision``'s line of descent, newest first (by revision, then the latest written first)."""
        found = self.connection.execute(
            "WITH RECURSIVE line(revision) AS ("
            " SELECT %s::bigint"
            " UNION ALL"
            " SELECT lines.parent FROM omnix_rpg_chronicle_lines lines JOIN line ON lines.revision = line.revision"
            " WHERE lines.workspace_id = %s AND lines.campaign_id = %s)"
            f" SELECT {', '.join('chronicle.' + column for column in _COLUMNS)}"
            " FROM omnix_rpg_chronicle chronicle JOIN line ON chronicle.revision = line.revision"
            " WHERE chronicle.workspace_id = %s AND chronicle.campaign_id = %s"
            " ORDER BY chronicle.revision DESC, chronicle.ordinal DESC LIMIT %s",
            (int(revision), context.workspace_id, campaign_id, context.workspace_id, campaign_id,
             max(1, min(LINE_MOST, int(limit)))),
        ).fetchall()
        return [_row(row) for row in found]

    def put_imported(self, context: TenantContext, campaign_id: str, revision: int,
                     rows: Iterable[Mapping[str, Any]]) -> int:
        """An imported campaign's rows, every one at the import's own revision (its root), cleaned."""
        return insert_rows(self.connection, context.workspace_id, campaign_id, revision, rows)


__all__ = ["LINE_MOST", "PostgresRpgChronicleRepository", "clean_row", "insert_rows", "on_a_line", "record_revision"]
