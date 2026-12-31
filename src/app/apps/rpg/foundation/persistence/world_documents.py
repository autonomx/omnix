"""The one reader and the one writer of a published world's documents: its revisions' and its releases'.

Whoever wants one asks here, by its number, the newest, all of a world or by what it was made from, and gets the whole
document with its keys in the order JSONB keeps them. No other file names the document column of these two tables
(``src/tests/unit/rpg/test_world_documents_one_reader.py``), so how a document is stored is this file's own matter.
Counting and deleting rows needs no document and stays where it is.

A row holds the document's head, and its large parts are rows of their own, each stored once for the workspace
(``world_document_parts.py``, migration 0254); links say which are whose. A row from before has no ``part_count`` and is the
whole document, until ``store_in_parts`` moves it. Whoever writes parts holds the workspace's lock, shared, until the
transaction ends, and the retention job's sweep removes unlinked parts only when it gets that lock alone
(``app.apps.rpg.declarations``): so a part found already stored cannot go before it is linked. The sweep tries for the lock
and never waits for it, so no order between it and a world's own lock can lock two against each other.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import canonical_json
from app.persistence.keyset import keyset_rows

from .document_parts import loads_ordered
from .world_document_parts import IN_PARTS, WorldDocumentIncomplete, divided, joined

# What play never reads of a revision: how each topic of the canon was drafted (a third of a big world's document).
NOT_IN_PLAY = ("/canon/generation_provenance",)


def _with_parts(table: str, revision: str, release: str) -> str:
    """A row's parts as one object, path to content (null for a path that isn't wanted), read in the row's own statement:
    a world deleted beside a read is there whole or not at all."""
    return (f"(SELECT json_object_agg(link.path, CASE WHEN link.path = ANY(%s) THEN 'null'::jsonb ELSE part.content_jsonb END) "
            "FROM omnix_rpg_world_document_links AS link JOIN omnix_rpg_world_document_parts AS part "
            "ON part.workspace_id = link.workspace_id AND part.part_hash = link.part_hash "
            f"WHERE link.workspace_id = {table}.workspace_id AND link.world_id = {table}.world_id "
            f"AND link.world_revision = {table}.{revision} AND {release})")


_REVISION = ("workspace_id, world_id, revision, document_jsonb, content_hash, created_at, part_count, "
             + _with_parts("omnix_rpg_world_revisions", "revision", "link.release IS NULL"))
_RELEASE = ("workspace_id, world_id, world_revision, release, document_jsonb, release_hash, created_at, part_count, "
            + _with_parts("omnix_rpg_world_releases", "world_revision", "link.release = omnix_rpg_world_releases.release"))


def _document(head: Any, part_count: Any, parts: Any, without: tuple[str, ...], name: str) -> dict[str, Any]:
    if part_count is None:
        document = dict(head)
        for path in without:
            section, _, entry = path[1:].partition("/")
            if isinstance(document.get(section), dict):
                document[section].pop(entry, None)
        return document
    parts = parts or {}
    if not len(parts) == int(part_count) == int(head.get(IN_PARTS) or 0):
        raise WorldDocumentIncomplete(f"world_document_parts_missing:{name}")
    return joined(head, {path: value for path, value in parts.items() if path not in without})


def _revision_row(row: Any, without: tuple[str, ...] = ()) -> dict[str, Any]:
    return {"workspace_id": str(row[0]), "world_id": str(row[1]), "revision": int(row[2]),
            "document": _document(row[3], row[6], row[7], without, f"{row[1]}:{row[2]}"),
            "content_hash": str(row[4]), "created_at": row[5].isoformat()}


def _release_row(row: Any) -> dict[str, Any]:
    return {"workspace_id": str(row[0]), "world_id": str(row[1]), "world_revision": int(row[2]), "release": int(row[3]),
            "document": _document(row[4], row[7], row[8], (), f"{row[1]}:{row[2]}:{row[3]}"),
            "release_hash": str(row[5]), "created_at": row[6].isoformat()}


def _store_parts(connection: Any, workspace_id: str, parts: Mapping[str, tuple[str, str]]) -> None:
    """Hold the workspace's parts and store those of ``parts`` that aren't there yet, in their hashes' order, so two
    writers of the same new parts wait for each other and never both ways."""
    connection.execute("SELECT pg_advisory_xact_lock_shared(hashtextextended(%s, 0))", (parts_lock_key(workspace_id),))
    texts = dict(parts.values())
    stored = {str(row[0]) for row in connection.execute(
        "SELECT part_hash FROM omnix_rpg_world_document_parts WHERE workspace_id = %s AND part_hash = ANY(%s) LIMIT %s",
        (workspace_id, sorted(texts), len(texts))).fetchall()}
    for part_hash in sorted(set(texts) - stored):
        connection.execute(
            "INSERT INTO omnix_rpg_world_document_parts (workspace_id, part_hash, content_jsonb) VALUES (%s, %s, %s::jsonb) "
            "ON CONFLICT (workspace_id, part_hash) DO NOTHING", (workspace_id, part_hash, texts[part_hash]))


def _link_parts(connection: Any, workspace_id: str, world_id: str, world_revision: int, release: int | None,
                parts: Mapping[str, tuple[str, str]]) -> None:
    paths = sorted(parts)
    connection.execute(
        "INSERT INTO omnix_rpg_world_document_links (workspace_id, world_id, world_revision, release, path, part_hash) "
        "SELECT %s, %s, %s, %s, row.path, row.part_hash FROM unnest(%s::text[], %s::text[]) AS row (path, part_hash)",
        (workspace_id, world_id, int(world_revision), release, paths, [parts[path][0] for path in paths]))


def parts_lock_key(workspace_id: str) -> str:
    """The name of the lock on a workspace's parts (``app.apps.rpg.declarations`` takes it alone)."""
    return f"rpg-world-document-parts:{workspace_id}"


def write_revision(connection: Any, workspace_id: str, world_id: str, *, revision: int, document: Mapping[str, Any],
                   content_hash: str, created_at: Any = None) -> dict[str, Any]:
    """Store a world's revision under its number. A published revision never changes, so there is no other write."""
    head, parts = divided(document)
    _store_parts(connection, workspace_id, parts)
    created = connection.execute(
        "INSERT INTO omnix_rpg_world_revisions (workspace_id, world_id, revision, document_jsonb, content_hash, created_at, "
        "part_count) VALUES (%s, %s, %s, %s::jsonb, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP), %s) RETURNING created_at",
        (workspace_id, world_id, int(revision), head, content_hash, created_at, len(parts)),
    ).fetchone()[0]
    _link_parts(connection, workspace_id, world_id, int(revision), None, parts)
    return {"workspace_id": workspace_id, "world_id": world_id, "revision": int(revision),
            "document": loads_ordered(canonical_json(dict(document))), "content_hash": content_hash,
            "created_at": created.isoformat()}


def write_release(connection: Any, workspace_id: str, world_id: str, *, world_revision: int, release: int,
                  document: Mapping[str, Any], release_hash: str, created_at: Any = None) -> dict[str, Any]:
    """Store a release of a revision under its number."""
    head, parts = divided(document)
    _store_parts(connection, workspace_id, parts)
    created = connection.execute(
        "INSERT INTO omnix_rpg_world_releases (workspace_id, world_id, world_revision, release, document_jsonb, release_hash, "
        "created_at, part_count) VALUES (%s, %s, %s, %s, %s::jsonb, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP), %s) "
        "RETURNING created_at",
        (workspace_id, world_id, int(world_revision), int(release), head, release_hash, created_at, len(parts)),
    ).fetchone()[0]
    _link_parts(connection, workspace_id, world_id, int(world_revision), int(release), parts)
    return {"workspace_id": workspace_id, "world_id": world_id, "world_revision": int(world_revision), "release": int(release),
            "document": loads_ordered(canonical_json(dict(document))), "release_hash": release_hash,
            "created_at": created.isoformat()}


_REVISIONS = f"SELECT {_REVISION} FROM omnix_rpg_world_revisions WHERE workspace_id = %s AND world_id = %s"
_RELEASES = f"SELECT {_RELEASE} FROM omnix_rpg_world_releases WHERE workspace_id = %s AND world_id = %s"


def _revisions(connection: Any, where: str, values: tuple[Any, ...], without: tuple[str, ...] = (), *,
               limit: int = 1) -> list[dict[str, Any]]:
    return [_revision_row(row, without) for row in connection.execute(
        f"{_REVISIONS} {where} LIMIT %s", (list(without), *values, limit)).fetchall()]


def _releases(connection: Any, where: str, values: tuple[Any, ...], *, limit: int = 1) -> list[dict[str, Any]]:
    return [_release_row(row) for row in connection.execute(
        f"{_RELEASES} {where} LIMIT %s", ([], *values, limit)).fetchall()]


def read_revision(connection: Any, workspace_id: str, world_id: str, revision: int | None = None, *,
                  for_play: bool = False) -> dict[str, Any] | None:
    """One revision of a world; without a number, the newest. ``for_play``, without what play never reads of it
    (``NOT_IN_PLAY``)."""
    without = NOT_IN_PLAY if for_play else ()
    if revision is None:
        rows = _revisions(connection, "ORDER BY revision DESC", (workspace_id, world_id), without)
    else:
        rows = _revisions(connection, "AND revision = %s", (workspace_id, world_id, int(revision)), without)
    return rows[0] if rows else None


def read_revision_made_from(connection: Any, workspace_id: str, world_id: str, step: str,
                            made_from: Mapping[str, Any]) -> dict[str, Any] | None:
    """The newest revision whose provenance names ``step`` (``progressive_materialization``) with these values."""
    rows = _revisions(
        connection,
        "AND document_jsonb #>> %s::text[] = %s " * len(made_from) + "ORDER BY revision DESC",
        (workspace_id, world_id, *(part for name, value in made_from.items() for part in (["provenance", step, name], str(value)))),
    )
    return rows[0] if rows else None


def read_revisions(connection: Any, workspace_id: str, world_id: str, *, newest: int | None = None) -> list[dict[str, Any]]:
    """Every revision of a world, in order; or its ``newest`` so many, newest first."""
    if newest is not None:
        return _revisions(connection, "ORDER BY revision DESC", (workspace_id, world_id), limit=newest)
    return [_revision_row(row) for row in keyset_rows(connection, _REVISIONS, ([], workspace_id, world_id), key=("revision",))]


def list_revisions(connection: Any, workspace_id: str, world_id: str, *, limit: int) -> list[dict[str, Any]]:
    """A world's revisions without their documents, newest first."""
    return [{"revision": int(row[0]), "content_hash": str(row[1]), "created_at": row[2].isoformat()} for row in connection.execute(
        "SELECT revision, content_hash, created_at FROM omnix_rpg_world_revisions WHERE workspace_id = %s AND world_id = %s "
        "ORDER BY revision DESC LIMIT %s", (workspace_id, world_id, limit)).fetchall()]


def list_releases(connection: Any, workspace_id: str, world_id: str, *, limit: int) -> list[dict[str, Any]]:
    """A world's releases without their documents, newest first."""
    return [{"world_revision": int(row[0]), "release": int(row[1]), "release_hash": str(row[2]), "created_at": row[3].isoformat()}
            for row in connection.execute(
                "SELECT world_revision, release, release_hash, created_at FROM omnix_rpg_world_releases "
                "WHERE workspace_id = %s AND world_id = %s ORDER BY world_revision DESC, release DESC LIMIT %s",
                (workspace_id, world_id, limit)).fetchall()]


def read_release(connection: Any, workspace_id: str, world_id: str, world_revision: int,
                 release: int | None = None) -> dict[str, Any] | None:
    """One release of a world's revision; without a number, the revision's newest."""
    if release is None:
        rows = _releases(connection, "AND world_revision = %s ORDER BY release DESC",
                         (workspace_id, world_id, int(world_revision)))
    else:
        rows = _releases(connection, "AND world_revision = %s AND release = %s",
                         (workspace_id, world_id, int(world_revision), int(release)))
    return rows[0] if rows else None


def read_releases(connection: Any, workspace_id: str, world_id: str, *, newest: int | None = None) -> list[dict[str, Any]]:
    """Every release of a world, in its revisions' order; or its ``newest`` so many, newest first."""
    if newest is not None:
        return _releases(connection, "ORDER BY world_revision DESC, release DESC", (workspace_id, world_id), limit=newest)
    return [_release_row(row) for row in keyset_rows(connection, _RELEASES, ([], workspace_id, world_id),
                                                     key=("world_revision", "release"))]


def has_revision(connection: Any, workspace_id: str, world_id: str, revision: int) -> bool:
    """Whether the world has a revision of this number."""
    return connection.execute(
        "SELECT 1 FROM omnix_rpg_world_revisions WHERE workspace_id = %s AND world_id = %s AND revision = %s",
        (workspace_id, world_id, int(revision))).fetchone() is not None


def has_launch_ready_release(connection: Any, workspace_id: str, world_id: str) -> bool:
    """Whether any release of the world can be played."""
    return connection.execute(
        "SELECT 1 FROM omnix_rpg_world_releases WHERE workspace_id = %s AND world_id = %s "
        "AND document_jsonb -> 'certification' ->> 'launch_ready' = 'true' LIMIT 1",
        (workspace_id, world_id)).fetchone() is not None


def stored_whole(connection: Any, workspace_id: str) -> list[tuple[str, int, int | None]]:
    """A workspace's rows still stored whole: world, revision, and the release or None for the revision itself."""
    revisions = keyset_rows(connection, "SELECT world_id, revision FROM omnix_rpg_world_revisions "
                            "WHERE workspace_id = %s AND part_count IS NULL", (workspace_id,), key=("world_id", "revision"))
    releases = keyset_rows(connection, "SELECT world_id, world_revision, release FROM omnix_rpg_world_releases "
                           "WHERE workspace_id = %s AND part_count IS NULL", (workspace_id,),
                           key=("world_id", "world_revision", "release"))
    rows = [(str(row[0]), int(row[1]), None) for row in revisions] + [(str(row[0]), int(row[1]), int(row[2])) for row in releases]
    return sorted(rows, key=lambda row: (row[0], row[1], row[2] or 0))  # a release's number is 1 or more


def store_in_parts(connection: Any, workspace_id: str, world_id: str, world_revision: int, release: int | None = None) -> bool:
    """Move one row that is stored whole into parts; False when it is gone or already in parts. The row is held from its
    reading to the transaction's end, and read back: a difference, its keys' order included, raises, and nothing moved."""
    connection.execute("SELECT pg_advisory_xact_lock_shared(hashtextextended(%s, 0))", (parts_lock_key(workspace_id),))
    connection.execute("SELECT 1 FROM omnix_rpg_worlds WHERE workspace_id = %s AND id = %s FOR NO KEY UPDATE",
                       (workspace_id, world_id))
    table, number = ("omnix_rpg_world_revisions", "revision") if release is None else ("omnix_rpg_world_releases", "world_revision")
    which = f"workspace_id = %s AND world_id = %s AND {number} = %s AND part_count IS NULL" + ("" if release is None else " AND release = %s")
    key = (workspace_id, world_id, int(world_revision), *(() if release is None else (int(release),)))
    row = connection.execute(f"SELECT document_jsonb FROM {table} WHERE {which} FOR NO KEY UPDATE", key).fetchone()
    if row is None:
        return False
    head, parts = divided(row[0])
    _store_parts(connection, workspace_id, parts)
    connection.execute(f"UPDATE {table} SET document_jsonb = %s::jsonb, part_count = %s WHERE {which}", (head, len(parts), *key))
    _link_parts(connection, workspace_id, world_id, int(world_revision), release, parts)
    again = (read_revision(connection, workspace_id, world_id, world_revision) if release is None
             else read_release(connection, workspace_id, world_id, world_revision, release))
    if again is None or json.dumps(again["document"]) != json.dumps(row[0]):
        raise WorldDocumentIncomplete(f"world_document_reads_back_different:{world_id}:{world_revision}:{release or ''}")
    return True


__all__ = ["NOT_IN_PLAY", "WorldDocumentIncomplete", "has_launch_ready_release", "has_revision", "list_releases", "list_revisions",
           "parts_lock_key", "read_release", "read_releases", "read_revision", "read_revision_made_from", "read_revisions", "store_in_parts", "stored_whole", "write_release",
           "write_revision"]
