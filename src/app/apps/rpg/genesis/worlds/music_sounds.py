"""Deleting the sound files that a world's music and its campaigns' songs leave behind (docs/rpg/design/music.md, 3)."""
from __future__ import annotations

import logging
from typing import Any

from app.apps.rpg.foundation.persistence.rpg_world_music_repository import PostgresRpgWorldMusicRepository
from app.persistence.unit_of_work import unit_of_work
from app.security.tenant_context import current_tenant

_LOGGER = logging.getLogger(__name__)


def forget_sound(asset_id: str, database: Any | None) -> None:
    """Delete a copy that no world plays any more. One that can't be deleted is only a file too many."""
    from app.assets import default_asset_store

    try:
        with unit_of_work(database) as work:
            used = PostgresRpgWorldMusicRepository(work.connection).is_used(current_tenant(), asset_id)
            work.rollback()
        if not used:
            default_asset_store().delete_asset(asset_id)
    except (OSError, RuntimeError, KeyError):
        _LOGGER.warning("The sound %s couldn't be deleted", asset_id, exc_info=True)


__all__ = ["forget_sound"]
