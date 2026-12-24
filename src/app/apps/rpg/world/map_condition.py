"""How a map shows the condition of the world's buildings (docs/rpg/design/building-and-places.md, 8.4). Pure.

A map goes by what the hero knows (``rules/places/known``), and for the place they are in by what it is. A place not
sound has one mark, laid over the drawn map at each reading; a ruin's inside is drawn by code from its role's own plan:
the outline with gaps in it, open to the sky, and what fire and war leave of the furniture.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.world.map_contracts import MapDefinition, MapMarker
from app.apps.rpg.world.map_interior_assembler import RUIN, InteriorPlan, PlannedPiece, RoomPlan, role_plan

# What of a building's furniture is left when it lies in ruins: stone and iron.
_LEFT = frozenset({"altar", "anvil", "column", "forge", "hearth", "statue", "stove", "trough"})
_RUBBLE = (PlannedPiece("rubble", "Rubble", 2, 1, "free"), PlannedPiece("rubble", "Rubble", 2, 1, "side"),
           PlannedPiece("rubble", "Fallen beams", 2, 1, "free"), PlannedPiece("boulder", "Fallen stone", 1, 1, "side"))


def drawn_condition(simulation: Mapping[str, Any], place_id: str, here: str) -> str:
    """How a place is shown: as the hero knows it, and as it is where they are."""
    from app.apps.rpg.rules.places.condition import building_of, condition_of
    from app.apps.rpg.rules.places.known import known_condition

    if here and place_id in (here, building_of(simulation, here)):
        return condition_of(simulation, place_id)
    return known_condition(simulation, place_id)


def drawn_ruins(simulation: Mapping[str, Any], here: str) -> frozenset[str]:
    """The places whose inside is drawn as a ruin."""
    from app.apps.rpg.foundation.state import places_book as B
    from app.apps.rpg.foundation.state.access import place_works_of
    from app.apps.rpg.rules.places.condition import building_of

    book = place_works_of(simulation)
    if not book:
        return frozenset()
    rows = {*B.rows(book, B.HERO_KNOWS), *((here, building_of(simulation, here)) if here else ())} - {""}
    return frozenset(place for place in rows if drawn_condition(simulation, place, here) == B.RUINED)


def ruin_plan(role: str) -> InteriorPlan:
    """A building of this role in ruins: one open room within what stands of its walls."""
    whole = role_plan(role)
    kept = tuple(piece for room in whole.rooms for piece in room.pieces if piece.kind in _LEFT)
    return InteriorPlan((RoomPlan("ruin", "Ruin", "r", (*kept, *_RUBBLE)),), whole.size, fitted=False, shape=RUIN)


def condition_markers(definition: MapDefinition, simulation: Mapping[str, Any], visible: set[str], here: str = ""
                      ) -> tuple[MapMarker, ...]:
    """A mark on each place of a town's or a region's map that isn't sound, in the words of its condition."""
    from app.apps.rpg.rules.places.condition import MARKS, any_hurt

    if definition.level == "interior" or not (any_hurt(simulation) or _known_any(simulation)):
        return ()
    out = []
    for item in definition.objects:
        if item.id not in visible or not item.location_id or item.kind == "gate":
            continue
        label = MARKS.get(drawn_condition(simulation, item.location_id, here))
        if label:
            out.append(MapMarker(id=f"marker:damaged:{item.id}", kind="damaged", x=item.x, y=item.y,
                                 object_id=item.id, label=label))
    return tuple(out)


def _known_any(simulation: Mapping[str, Any]) -> bool:
    from app.apps.rpg.foundation.state import places_book as B
    from app.apps.rpg.foundation.state.access import place_works_of

    return bool(B.rows(place_works_of(simulation), B.HERO_KNOWS))


def shut_markers(definition: MapDefinition, simulation: Mapping[str, Any], visible: set[str]
                 ) -> tuple[MapMarker, ...]:
    """A mark on each place of a town the hero may not walk into now (crime-and-law.md, 6): a home, a shop after its
    hours, a restricted place; labelled with why, and "locked" while its lock holds."""
    from app.apps.rpg.rules.crime.places import mark

    words = {"private": "Private", "shop": "Shut", "restricted": "Restricted"}
    out = []
    for item in definition.objects:
        if item.id not in visible or not item.location_id:
            continue
        marked = mark(simulation, item.location_id)
        if not marked or not marked.get("shut"):
            continue
        label = words.get(str(marked.get("access")), "Shut") + (", locked" if marked.get("locked") else "")
        out.append(MapMarker(id=f"marker:shut:{item.id}", kind="shut", x=item.x, y=item.y, object_id=item.id,
                             label=label))
    return tuple(out)


def town_markers(definition: MapDefinition, simulation: Mapping[str, Any], visible: set[str], here: str = ""
                 ) -> tuple[MapMarker, ...]:
    """A town's marks, one for each place: its condition when it can't be used; its padlock, with "damaged" added to
    its words when it is that; else that it is damaged."""
    from app.apps.rpg.rules.places.condition import MARKS

    damaged = MARKS["damaged"]
    hurt = {marker.object_id: marker for marker in condition_markers(definition, simulation, visible, here)}
    out = []
    for shut in shut_markers(definition, simulation, visible):
        known = hurt.get(shut.object_id)
        if known is not None and known.label != damaged:
            continue
        if known is not None:
            hurt.pop(shut.object_id)
            shut = MapMarker(id=shut.id, kind="shut", x=shut.x, y=shut.y, object_id=shut.object_id,
                             label=f"{shut.label}, {damaged.lower()}")
        out.append(shut)
    return (*out, *hurt.values())


__all__ = ["condition_markers", "drawn_condition", "drawn_ruins", "ruin_plan", "shut_markers", "town_markers"]
