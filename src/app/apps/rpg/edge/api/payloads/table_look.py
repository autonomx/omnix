"""What the play screen dresses itself by (play-screen-look.md, 6.4): the world's genre and its art style.

A read-only field of the session read, taken before the player view strips the campaign's setup. It changes nothing
stored: the genre is the one the campaign kept from creation (``setup_payload.genre``), normalized as the server
normalizes genres; the art style is the one its world's atlas names. Either may be empty, and the web's resolver
(``tableThemeFor``, ``web/src/features/rpg/rpgTableThemes.ts``) reads an empty one as unknown.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.genesis.forge.world_forge_profile_generation import normalize_genre_key

logger = logging.getLogger(__name__)


def _genre(session: Mapping[str, Any]) -> str:
    setup = session.get("setup_payload")
    text = setup.get("genre") if isinstance(setup, Mapping) else None
    if not isinstance(text, str) or not text.strip():
        return ""
    key = normalize_genre_key(text)
    return "" if key == "unknown" else key


def _art_style(session: Mapping[str, Any]) -> str:
    from app.apps.rpg.genesis.worlds.map_atlas_source import campaign_map_inputs

    try:
        atlas, _lore = campaign_map_inputs(session)
    except Exception:  # the look is a nicety: a world that cannot be read shows the genre's theme, or the default
        logger.warning("rpg table look: the world's atlas could not be read", exc_info=True)
        return ""
    style = atlas.get("art_style") if isinstance(atlas, Mapping) else None
    return style.strip() if isinstance(style, str) else ""


def table_look(session: Mapping[str, Any]) -> dict[str, str]:
    """The campaign's genre key and its world's art style, each empty when unknown."""
    return {"genre": _genre(session), "art_style": _art_style(session)}


__all__ = ["table_look"]
