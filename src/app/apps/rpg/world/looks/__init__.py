"""How people, creatures and items look (docs/rpg/design/looks.md, Q-283 to Q-293). Pure.

A look is chosen from closed lists (``vocabulary``) and derived on read from what the campaign already keeps, seeded by
the thing's id, in the world's art style; nothing is written to the campaign document (Q-293). The web's parts kit
draws a look; the World Forge paints from it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.world.looks.creatures import checked_creature_look, creature_look
from app.apps.rpg.world.looks.items import item_kind, item_look
from app.apps.rpg.world.looks.people import hero_look, outfit_of, person_look
from app.apps.rpg.world.looks.vocabulary import STYLES, style_of


def campaign_style(document: Mapping[str, Any]) -> str:
    """A campaign's art style, from its world's genre as the campaign keeps it (the maps' atlas may name its own)."""
    from app.apps.rpg.world.map_atlas import art_style_of_genre

    metadata = document.get("metadata") if isinstance(document.get("metadata"), Mapping) else {}
    return style_of(art_style_of_genre(str(metadata.get("genre") or "")))


__all__ = ["STYLES", "campaign_style", "checked_creature_look", "creature_look", "hero_look", "item_kind",
           "item_look", "outfit_of", "person_look", "style_of"]
