"""Which pieces a scene is drawn with, looked up beside it (docs/rpg/design/opening-screen.md, 2.4). A choice is the
world's: a card holds none of it, so a new one shows without a turn. Nothing here asks a model."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.persistence.rpg_world_scenery_repository import PostgresRpgWorldSceneryRepository
from app.apps.rpg.rules.places.scenery_pieces import pieces_for
from app.persistence.unit_of_work import unit_of_work
from app.security.tenant_context import current_tenant


def cards_with_scenery(cards: Iterable[Mapping[str, Any]], *, database: Any | None = None) -> list[dict[str, Any]]:
    """Campaigns' cards, each with the pieces of its scene (``scenery``)."""
    cards = list(cards)
    choices = _choices("of_campaigns", [str(card["id"]) for card in cards], database)
    return [{**card, "scenery": pieces_for(choices.get(str(card["id"])), card["scene"]["ground"], card.get("place_id") or "")}
            for card in cards]


def covers_with_scenery(worlds: Iterable[Mapping[str, Any]], *, database: Any | None = None) -> list[dict[str, Any]]:
    """Worlds as *New campaign* lists them, each with the pieces of its cover. One that isn't installed keeps what its
    bundle gave it."""
    worlds = list(worlds)
    choices = _choices("of_worlds", [str(world["id"]) for world in worlds], database)
    return [{**world, "scenery": pieces_for(choices[world["id"]], world["scene"]["ground"])} if world["id"] in choices
            else dict(world) for world in worlds]


def place_scenery(campaign_id: str, ground: str, place_id: str, *, database: Any | None = None) -> dict[str, str]:
    """The pieces of a place a campaign is at, for the picture behind the story; none for a campaign without a world."""
    return pieces_for(_choices("of_campaigns", [campaign_id], database).get(campaign_id), ground, place_id)


def _choices(read: str, ids: list[str], database: Any | None) -> dict[str, dict[str, Any]]:
    if not ids:
        return {}
    with unit_of_work(database) as work:
        found = getattr(PostgresRpgWorldSceneryRepository(work.connection), read)(current_tenant(), ids)
        work.rollback()
    return found


__all__ = ["cards_with_scenery", "covers_with_scenery", "place_scenery"]
