"""Songs made of a campaign's deeds (docs/rpg/design/music.md, 5; migrations 0244 and 0249). Not the campaign's state: no rule
reads one. A row moves on only from the state and the attempt it was read with, so two pages that ask at once make one
song."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.persistence.tenant import TenantContext

MOST = 10
_COLUMNS = ("id", "deed", "revision", "line", "asked_day", "asked_text", "state", "attempt", "draft_id", "song_jsonb",
            "request_id", "message", "title", "words", "asset_id", "seconds", "made_with", "asked_by")
_MOVED = frozenset({"state", "attempt", "draft_id", "song_jsonb", "request_id", "message", "title", "words", "asset_id",
                    "seconds", "made_with", "asked_by"})


class PostgresRpgCampaignSongRepository:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def _read(self, where: str, values: tuple[Any, ...]) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            f"SELECT {', '.join(_COLUMNS)} FROM omnix_rpg_campaign_songs WHERE {where} "
            f"ORDER BY created_at DESC, id LIMIT {MOST}", values).fetchall()
        return [dict(zip(_COLUMNS, row, strict=True)) for row in rows]

    def all(self, context: TenantContext, campaign_id: str) -> list[dict[str, Any]]:
        """The campaign's songs, the last asked for first."""
        return self._read("workspace_id = %s AND campaign_id = %s", (context.workspace_id, campaign_id))

    def one(self, context: TenantContext, campaign_id: str, song_id: str) -> dict[str, Any] | None:
        return next(iter(self._read("workspace_id = %s AND campaign_id = %s AND id = %s",
                                    (context.workspace_id, campaign_id, song_id))), None)

    def add(self, context: TenantContext, campaign_id: str, song: Mapping[str, Any]) -> bool:
        """A song to be written. False when it can't be: its deed has one, one is being made, or there are ``MOST``."""
        return self.connection.execute(
            "INSERT INTO omnix_rpg_campaign_songs (workspace_id, campaign_id, id, deed, revision, line, asked_day, asked_text, "
            "asked_by) "
            "SELECT %s, %s, %s, %s, %s, %s, %s, %s, %s WHERE (SELECT count(*) FROM omnix_rpg_campaign_songs "
            "WHERE workspace_id = %s AND campaign_id = %s) < %s ON CONFLICT DO NOTHING",
            (context.workspace_id, campaign_id, song["id"], song["deed"], int(song["revision"]), song["line"],
             int(song["asked_day"]), song["asked_text"], song["asked_by"], context.workspace_id, campaign_id, MOST)).rowcount == 1

    def move(self, context: TenantContext, campaign_id: str, song: Mapping[str, Any], **changes: Any) -> bool:
        """Change a song that still is as it was read; False when another caller moved it, or it is gone."""
        if unknown := set(changes) - _MOVED:
            raise ValueError(f"not a song's: {sorted(unknown)}")
        if "song_jsonb" in changes:
            changes["song_jsonb"] = json.dumps(changes["song_jsonb"])
        names = list(changes)
        return self.connection.execute(
            f"UPDATE omnix_rpg_campaign_songs SET {', '.join(f'{name} = %s' for name in names)} "
            "WHERE workspace_id = %s AND campaign_id = %s AND id = %s AND state = %s AND attempt = %s",
            (*(changes[name] for name in names), context.workspace_id, campaign_id, song["id"], song["state"],
             song["attempt"])).rowcount == 1

    def is_one_made(self, context: TenantContext, campaign_id: str) -> bool:
        return bool(self._read("workspace_id = %s AND campaign_id = %s AND state IN ('writing', 'making')",
                               (context.workspace_id, campaign_id)))

    def remove(self, context: TenantContext, campaign_id: str, song_id: str) -> None:
        self.connection.execute(
            "DELETE FROM omnix_rpg_campaign_songs WHERE workspace_id = %s AND campaign_id = %s AND id = %s",
            (context.workspace_id, campaign_id, song_id))

    def sung(self, context: TenantContext, campaign_id: str, *, revision: int, day: int) -> list[dict[str, Any]]:
        """The finished songs asked for before ``day`` whose deed is on ``revision``'s line of descent."""
        return self._read(
            "workspace_id = %s AND campaign_id = %s AND state = 'ready' AND asked_day < %s AND revision IN ("
            "WITH RECURSIVE line(revision) AS (SELECT %s::bigint UNION ALL SELECT lines.parent "
            "FROM omnix_rpg_chronicle_lines lines JOIN line ON lines.revision = line.revision "
            "WHERE lines.workspace_id = %s AND lines.campaign_id = %s) SELECT revision FROM line)",
            (context.workspace_id, campaign_id, int(day), int(revision), context.workspace_id, campaign_id))


__all__ = ["MOST", "PostgresRpgCampaignSongRepository"]
