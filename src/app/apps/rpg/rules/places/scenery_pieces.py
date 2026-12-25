"""The pieces a world's scenes are drawn with: what stands on the skyline, which trees, roofs and landmark, how dense and
in which of the palette's colours (docs/rpg/design/opening-screen.md, 2.4).

The words are closed lists. A model picks from them once, when a world is made; it writes no shapes. ``checked_scenery``
reads its answer: a word the lists don't have, or one a ground has no use for, is the plain one there and costs the world
nothing else. A world without a choice has the plain pieces, which are each ground's own drawing.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.places.scenery import CITY_STYLE, GROUNDS

SCENERY_VERSION = 1
PLAIN = "plain"
MAX_PLACES = 12  # special places with pieces of their own

SKYLINE, TREES, ROOFS, LANDMARK, DENSITY, COLOUR = "skyline", "trees", "roofs", "landmark", "density", "colour"
PIECES: Mapping[str, tuple[str, ...]] = {
    SKYLINE: (PLAIN, "none", "hills", "peaks", "mesas", "keep", "spires", "city"),
    TREES: (PLAIN, "none", "broadleaf", "pine", "palm", "dead"),
    ROOFS: (PLAIN, "thatch", "tile", "slate", "turf", "copper"),
    LANDMARK: (PLAIN, "none", "stones", "signpost", "obelisk", "windmill", "watchtower", "pylon", "turbine"),
    DENSITY: (PLAIN, "sparse", "dense"),
    COLOUR: (PLAIN, "green", "teal", "gold", "crimson", "violet", "pale"),
}
_PARTS: Mapping[str, tuple[str, ...]] = {
    "street": (SKYLINE, ROOFS),
    "road": (SKYLINE, TREES, ROOFS, LANDMARK, DENSITY, COLOUR),
    "fields": (SKYLINE, ROOFS, LANDMARK, COLOUR),
    "hills": (SKYLINE, TREES, LANDMARK, DENSITY, COLOUR),
    "forest": (SKYLINE, TREES, DENSITY, COLOUR),
    "jungle": (SKYLINE, TREES, DENSITY, COLOUR),
    "mountain": (SKYLINE, TREES, LANDMARK, DENSITY),
    "snow": (SKYLINE, TREES, LANDMARK, DENSITY),
    "volcanic": (SKYLINE, LANDMARK),
    "swamp": (SKYLINE, COLOUR),
    "desert": (SKYLINE, TREES, LANDMARK, DENSITY),
    "coast": (SKYLINE, LANDMARK),
    "water": (SKYLINE,),
    "ruin": (SKYLINE, TREES, LANDMARK, COLOUR),
}
_CITY_GROUNDS = frozenset({"street", "coast", "water", "ruin"})  # a world of machines draws these as its city


def parts_of(ground: str, style: str = "") -> tuple[str, ...]:
    """The parts a model may pick for a ground; none for a place under a roof, or one its style draws as the city."""
    return () if style == CITY_STYLE and ground in _CITY_GROUNDS else _PARTS.get(ground, ())


def checked_scenery(answer: Mapping[str, Any], place_ids: Iterable[str]) -> tuple[dict[str, Any], list[str]]:
    """A choice as it is kept, and what was put right in it. ``place_ids`` are the world's places. A place's row is
    checked against every part, since its ground is known only where it is drawn."""
    findings: list[str] = []
    grounds: dict[str, dict[str, str]] = {}
    for ground, row in _rows(answer.get("grounds"), "ground"):
        if ground not in GROUNDS:
            findings.append(f"ground {ground[:40]!r} is not one")
        elif kept := _checked(row, _PARTS.get(ground, ()), ground, findings):
            grounds[ground] = kept
    known, places = set(place_ids), {}
    for place, row in _rows(answer.get("places"), "place_id"):
        if place not in known:
            findings.append(f"place {place[:40]!r} is not in the world")
        elif len(places) >= MAX_PLACES and place not in places:
            findings.append(f"place {place[:40]!r}: only {MAX_PLACES} have pieces of their own")
        elif kept := _checked(row, tuple(PIECES), place, findings):
            places[place] = kept
    return {"version": SCENERY_VERSION, "grounds": grounds, "places": places}, findings


def pieces_for(choice: Any, ground: str, place_id: str = "") -> dict[str, str]:
    """The pieces a place is drawn with, only those that aren't plain: its own where it has a choice, else its ground's.
    None from a choice of another version."""
    if not isinstance(choice, Mapping) or choice.get("version") != SCENERY_VERSION:
        return {}
    places, grounds = _mapping(choice.get("places")), _mapping(choice.get("grounds"))
    row = _mapping(places.get(place_id)) or _mapping(grounds.get(ground))
    return _checked(row, _PARTS.get(ground, ()), ground, [])


def _rows(rows: Any, key: str) -> list[tuple[str, Mapping[str, Any]]]:
    """A model answers a list of rows that name themselves; what is kept is by name."""
    if isinstance(rows, Mapping):
        return [(str(name), row) for name, row in rows.items() if isinstance(row, Mapping)]
    return [(str(row.get(key) or ""), row) for row in rows if isinstance(row, Mapping)] if isinstance(rows, list) else []


def _checked(row: Mapping[str, Any], parts: tuple[str, ...], where: str, findings: list[str]) -> dict[str, str]:
    kept: dict[str, str] = {}
    for part in PIECES:
        word = str(row.get(part) or PLAIN).strip().lower()
        if word == PLAIN:
            continue
        if part in parts and word in PIECES[part]:
            kept[part] = word
        else:
            findings.append(f"{where}: {part} {word[:40]!r} is drawn plain")
    return kept


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


__all__ = ["MAX_PLACES", "PIECES", "PLAIN", "SCENERY_VERSION", "checked_scenery", "parts_of", "pieces_for"]
