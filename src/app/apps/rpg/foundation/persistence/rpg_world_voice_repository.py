"""A world's designed voices (docs/rpg/design/designed-voices.md, migration 0222): one per world and speaker, kept
outside any campaign document, and whether the world's people are given voices as they are met. The claims and steps
are the voice platform's (``DesignedVoiceStore``); the RPG's rows are keyed by world, their source a campaign."""
from __future__ import annotations

from app.persistence.tenant import TenantContext
from app.platform.voice.contracts import DesignedVoiceStore


class PostgresRpgWorldVoiceRepository(DesignedVoiceStore):
    TABLE = "omnix_rpg_world_voices"
    OWNER = "world_id"
    SOURCE = "source_campaign_id"
    SETTINGS = "omnix_rpg_world_voice_settings"

    def world(self, context: TenantContext, world_id: str) -> dict[str, str]:
        """The world's title, blurb, genre and tone: what its narrator's voice is described from."""
        row = self.connection.execute(
            "SELECT title, description, genre, tone FROM omnix_rpg_worlds WHERE workspace_id = %s AND id = %s",
            (context.workspace_id, world_id),
        ).fetchone()
        return {} if row is None else {"title": str(row[0] or ""), "description": str(row[1] or ""),
                                       "genre": str(row[2] or ""), "tone": str(row[3] or "")}


__all__ = ["PostgresRpgWorldVoiceRepository"]
