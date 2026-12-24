"""What the page of a world's old stories chooses from (docs/rpg/design/finds-and-old-stories.md, section 10): where a
piece can be found, as ``{id, name}`` by what the player sees there. Pure."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s

from .find_checks import checked_world
from .story_checks import inscriptions, spots, things
from .world_play_sections import parse_play_sections

NONE: dict[str, list[dict[str, str]]] = {"spots": [], "inscriptions": [], "things": []}


def find_choices(canon: Mapping[str, Any], places: Iterable[Mapping[str, Any]]) -> dict[str, list[dict[str, str]]]:
    """The spots and the inscriptions, each with the place it is in, and the things that are marked."""
    world = checked_world(canon, parse_play_sections(canon)[0], places)

    def row(key: str, name: str, place_id: str) -> dict[str, str]:
        place = _s(world.places.get(place_id, {}).get("name")) or place_id
        return {"id": key, "name": f"{name or key} ({place})" if place else name or key}

    def in_order(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
        return sorted(rows, key=lambda one: (one["name"].casefold(), one["id"]))

    return {
        "spots": in_order(row(key, _s(spot.get("name")), place_id) for key, (place_id, spot) in spots(world).items()),
        "inscriptions": in_order(row(key, _s(one.get("name")), place_id) for key, (place_id, one) in inscriptions(world).items()),
        "things": in_order(row(key, _s(thing.get("name")), _s(thing.get("place"))) for key, thing in things(world).items()),
    }


__all__ = ["NONE", "find_choices"]
