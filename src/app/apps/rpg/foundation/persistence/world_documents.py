"""The one reader and the one writer of a published world's documents: its revisions' and its releases'.

Whoever wants one asks here, by its number, the newest, all of a world or by what it was made from, and gets the whole
document with its keys in the order JSONB keeps them. No other file names the document column of these two tables
(``src/tests/unit/rpg/test_world_documents_one_reader.py``), so how a document is stored is this file's own matter.
Counting and deleting rows needs no document and stays where it is.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import canonical_json

_REVISION = "workspace_id, world_id, revision, document_jsonb, content_hash, created_at"
_RELEASE = "workspace_id, world_id, world_revision, release, document_jsonb, release_hash, created_at"


def _revision_row(row: Any) -> dict[str, Any]:
    return {"workspace_id": str(row[0]), "world_id": str(row[1]), "revision": int(row[2]), "document": dict(row[3]),
            "content_hash": str(row[4]), "created_at": row[5].isoformat()}


def _release_row(row: Any) -> dict[str, Any]:
    return {"workspace_id": str(row[0]), "world_id": str(row[1]), "world_revision": int(row[2]), "release": int(row[3]),
            "document": dict(row[4]), "release_hash": str(row[5]), "created_at": row[6].isoformat()}


def write_revision(connection: Any, workspace_id: str, world_id: str, *, revision: int, document: Mapping[str, Any],
                   content_hash: str, created_at: Any = None) -> dict[str, Any]:
    """Store a world's revision under its number. A published revision never changes, so there is no other write."""
    return _revision_row(connection.execute(
        f"INSERT INTO omnix_rpg_world_revisions (workspace_id, world_id, revision, document_jsonb, content_hash, created_at) "
        f"VALUES (%s, %s, %s, %s::jsonb, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP)) RETURNING {_REVISION}",
        (workspace_id, world_id, int(revision), canonical_json(dict(document)), content_hash, created_at),
    ).fetchone())


def write_release(connection: Any, workspace_id: str, world_id: str, *, world_revision: int, release: int,
                  document: Mapping[str, Any], release_hash: str, created_at: Any = None) -> dict[str, Any]:
    """Store a release of a revision under its number."""
    return _release_row(connection.execute(
        f"INSERT INTO omnix_rpg_world_releases (workspace_id, world_id, world_revision, release, document_jsonb, "
        f"release_hash, created_at) VALUES (%s, %s, %s, %s, %s::jsonb, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP)) "
        f"RETURNING {_RELEASE}",
        (workspace_id, world_id, int(world_revision), int(release), canonical_json(dict(document)), release_hash, created_at),
    ).fetchone())


def _revisions(connection: Any, where: str, values: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [_revision_row(row) for row in connection.execute(
        f"SELECT {_REVISION} FROM omnix_rpg_world_revisions WHERE workspace_id = %s AND world_id = %s {where}",
        values).fetchall()]


def _releases(connection: Any, where: str, values: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [_release_row(row) for row in connection.execute(
        f"SELECT {_RELEASE} FROM omnix_rpg_world_releases WHERE workspace_id = %s AND world_id = %s {where}",
        values).fetchall()]


def read_revision(connection: Any, workspace_id: str, world_id: str, revision: int | None = None) -> dict[str, Any] | None:
    """One revision of a world; without a number, the newest."""
    if revision is None:
        rows = _revisions(connection, "ORDER BY revision DESC LIMIT 1", (workspace_id, world_id))
    else:
        rows = _revisions(connection, "AND revision = %s", (workspace_id, world_id, int(revision)))
    return rows[0] if rows else None


def read_revision_made_from(connection: Any, workspace_id: str, world_id: str, step: str,
                            made_from: Mapping[str, Any]) -> dict[str, Any] | None:
    """The newest revision whose provenance names ``step`` (``progressive_materialization``) with these values."""
    rows = _revisions(
        connection,
        "AND document_jsonb #>> %s::text[] = %s " * len(made_from) + "ORDER BY revision DESC LIMIT 1",
        (workspace_id, world_id, *(part for name, value in made_from.items() for part in (["provenance", step, name], str(value)))),
    )
    return rows[0] if rows else None


def read_revisions(connection: Any, workspace_id: str, world_id: str, *, newest_first: bool = False,
                   limit: int | None = None) -> list[dict[str, Any]]:
    """Every revision of a world, in order; at most ``limit`` when given."""
    return _revisions(connection, f"ORDER BY revision {'DESC' if newest_first else 'ASC'} LIMIT %s",
                      (workspace_id, world_id, limit))


def read_release(connection: Any, workspace_id: str, world_id: str, world_revision: int,
                 release: int | None = None) -> dict[str, Any] | None:
    """One release of a world's revision; without a number, the revision's newest."""
    if release is None:
        rows = _releases(connection, "AND world_revision = %s ORDER BY release DESC LIMIT 1",
                         (workspace_id, world_id, int(world_revision)))
    else:
        rows = _releases(connection, "AND world_revision = %s AND release = %s",
                         (workspace_id, world_id, int(world_revision), int(release)))
    return rows[0] if rows else None


def read_releases(connection: Any, workspace_id: str, world_id: str, *, newest_first: bool = False,
                  limit: int | None = None) -> list[dict[str, Any]]:
    """Every release of a world, in its revisions' order; at most ``limit`` when given."""
    way = "DESC" if newest_first else "ASC"
    return _releases(connection, f"ORDER BY world_revision {way}, release {way} LIMIT %s", (workspace_id, world_id, limit))


def has_launch_ready_release(connection: Any, workspace_id: str, world_id: str) -> bool:
    """Whether any release of the world can be played."""
    return connection.execute(
        "SELECT 1 FROM omnix_rpg_world_releases WHERE workspace_id = %s AND world_id = %s "
        "AND document_jsonb -> 'certification' ->> 'launch_ready' = 'true' LIMIT 1",
        (workspace_id, world_id)).fetchone() is not None


__all__ = ["has_launch_ready_release", "read_release", "read_releases", "read_revision", "read_revision_made_from",
           "read_revisions", "write_release", "write_revision"]
