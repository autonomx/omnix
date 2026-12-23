"""Places raised in play on the drawn maps (docs/rpg/design/building-and-places.md, section 8.4).

Everything is drawn as if nothing had been raised (``base_graph``), and what was raised is laid on top in the order of
its numbers, so building a house changes nothing else on any map. What a raised place is comes from its kind, never
from the words the player gave it. Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from math import hypot
from typing import Any

from app.apps.rpg.world.map_atlas import AtlasPlace, MapAtlas
from app.apps.rpg.world.map_contracts import MapObjectDefinition, MapPolygon, MapRenderOrder
from app.apps.rpg.world.world_graph import RaisedAt, RpgLocationNode, RpgRegionGraph

RAISED_TAG = "raised"
ROLE_OF = {"house": "house", "workshop": "smithy", "stall": "market", "granary": "storehouse", "market_hall": "market",
           "infirmary": "healer"}  # what a kind is drawn as; any other is a hall
_TOLD = {"house": "A small new house of one room, with a hearth, a bed and a table.",
         "workshop": "A small new workshop of one room, with a bench and a clear work floor.",
         "stall": "A small new market stall with a counter and shelves for goods.",
         "granary": "A new granary: one long raised floor with grain bins along the walls and a loading door.",
         "wall": "The gatehouse of a new wall: a guards' room beside the gate, with a stair up to the walk.",
         "watch_house": "A new watch house of one room, with a desk, a rack of arms and a barred corner.",
         "market_hall": "A new market hall: a wide open floor between posts, with room for many stalls.",
         "school": "A new school of one tall room, with benches, a master's desk and shelves.",
         "infirmary": "A new infirmary of one long room, with beds along the walls and a table for remedies."}
_LOT = "building:"
_EDGE = (4300, 3650)  # by the market, where a building with no lot is listed
_STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))


def raised_at(location_id: str, value: object) -> RaisedAt | None:
    """A source row's ``built`` as the graph keeps it; the number is the last part of the place's id."""
    if not isinstance(value, Mapping) or not value:
        return None
    number, lot = location_id.rpartition(":")[2], value.get("lot")
    return RaisedAt(number=int(number) if number.isdecimal() else 0, settlement=str(value.get("settlement") or ""),
                    kind=str(value.get("kind") or ""), lot=lot if isinstance(lot, int) and not isinstance(lot, bool) else None)


def source_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """What a world's place row says of having been raised, for the graph's source; {} for every other place, so its
    row is what it was."""
    built = row.get("built")
    if not isinstance(built, Mapping):
        return {}
    land = row.get("land") if isinstance(row.get("land"), Mapping) else {}
    return {"built": {"settlement": str(land.get("settlement") or ""), "kind": str(built.get("kind") or ""),
                      "lot": built.get("lot")}}


def told_of(row: Mapping[str, Any], added: str = "") -> tuple[str, ...]:
    """What the code says of a raised place, before the player's own words of it: the first thing its inside is
    designed from, with the rooms ``added`` to it ("a stable and a guest room"). Nothing for any other place."""
    built = row.get("built")
    if not isinstance(built, Mapping):
        return ()
    said = _TOLD.get(str(built.get("kind") or ""), "A plain new building of one room.")
    if not built.get("work"):  # one bought, that stood there before
        said = said.replace(" new ", " ")
    return (f"{said} It has {added} as well." if added else said,)


def raised_nodes(graph: RpgRegionGraph) -> list[RpgLocationNode]:
    """The raised places in the order of their numbers."""
    return sorted((node for node in graph.locations.values() if node.built is not None),
                  key=lambda node: (node.built.number, node.id))  # type: ignore[union-attr]


def base_graph(graph: RpgRegionGraph) -> RpgRegionGraph:
    """The world graph as if nothing had been raised."""
    raised = {node.id for node in raised_nodes(graph)}
    if not raised:
        return graph
    return replace(graph, locations={key: node for key, node in graph.locations.items() if key not in raised},
                   routes=tuple(route for route in graph.routes if not raised & {route.from_id, route.to_id}))


def beside(graph: RpgRegionGraph, location_id: str) -> str:
    """The place a raised one was put beside: the other end of its road."""
    ends = [route.to_id if route.from_id == location_id else route.from_id
            for route in graph.routes if location_id in (route.from_id, route.to_id)]
    return next((end for end in sorted(ends) if end in graph.locations and graph.locations[end].built is None), "")


def with_raised(atlas: MapAtlas, graph: RpgRegionGraph) -> MapAtlas:
    """The atlas of the base graph with the raised places in it: a building of their town, and with no town around
    them a place with an inside of its own, as a district's venues are."""
    more = []
    for node in raised_nodes(graph):
        built = node.built
        town, by = atlas.place(built.settlement), atlas.place(beside(graph, node.id))  # type: ignore[union-attr]
        role = ROLE_OF.get(built.kind, "hall")  # type: ignore[union-attr]
        setting = (town or by or AtlasPlace("")).setting
        if town is not None and town.kind == "town":
            more.append(AtlasPlace(node.id, "building", host=town.location_id, role=role, setting=setting))
        else:
            more.append(AtlasPlace(node.id, "site", site="landmark", role=role, setting=setting))
    return replace(atlas, places=(*atlas.places, *more)) if more else atlas


# -- a town's lots ----------------------------------------------------------------------------------------------------
def lot_of(item: MapObjectDefinition) -> int:
    """A lot's number, which stays with its corner of the town (its role may be dealt anew)."""
    return int(item.id.split(":")[-2])


def lot_role(item: MapObjectDefinition) -> str:
    return item.tags[1] if len(item.tags) > 1 else "house"


def base_role(item: MapObjectDefinition) -> str:
    """What a building of a town is with nothing raised in play: a lot built on is what its number's lot was."""
    return item.id.rpartition(":")[2] if RAISED_TAG in item.tags else lot_role(item)


@dataclass(frozen=True)
class Lots:
    """Who stands on which of a town's lots: place ids by the lot's object id, and the places left without one."""
    named: Mapping[str, str]
    raised: frozenset[str]  # the lots of these that were built on in play
    unplaced: tuple[str, ...]


def lots_of(objects: Iterable[MapObjectDefinition], atlas: MapAtlas, graph: RpgRegionGraph, town_id: str,
            held: Sequence[int] = ()) -> Lots:
    """The lots of raised places and of open works (``held``) are taken out first; the world's own buildings take
    theirs from the rest, each a free one of its role if there is one."""
    lots = sorted((item for item in objects if item.id.startswith(_LOT)), key=lambda item: item.id)
    here = {place.location_id: place for place in atlas.buildings_in(town_id)}
    numbered = {lot_of(item): item.id for item in lots}
    named: dict[str, str] = {}
    unplaced: list[str] = []
    for node in raised_nodes(graph):
        if node.id not in here:
            continue
        lot = numbered.get(node.built.lot) if node.built.lot is not None else None  # type: ignore[union-attr]
        if lot is None or lot in named:
            unplaced.append(node.id)
        else:
            named[lot] = node.id
    built_on = frozenset(named)
    closed = {numbered[index] for index in held if index in numbered}
    for location_id, place in sorted(here.items()):
        node = graph.locations.get(location_id)
        if node is not None and node.built is not None:
            continue
        free = [item for item in lots if item.id not in named and item.id not in closed]
        same = [item for item in free if lot_role(item) == place.role]
        if free:
            named[(same or free)[0].id] = location_id
        else:
            unplaced.append(location_id)
    return Lots(named, built_on, tuple(unplaced))


def listed(town_id: str, location_id: str, number: int, *, name: str, child_map_id: str, role: str) -> MapObjectDefinition:
    """A building no lot is left for: a point at the edge of the market that isn't drawn, in the list beside the map."""
    x, y = _EDGE[0] + (number % 8) * 200, _EDGE[1] + (number // 8 % 4) * 120
    spot = MapPolygon(points=((-60, -60), (60, -60), (60, 60), (-60, 60)))
    return MapObjectDefinition(id=f"listed:{town_id}:{location_id}", kind="entrance", x=x, y=y, location_id=location_id,
                               child_map_id=child_map_id, label=name, description=name, footprint=spot, hitbox=spot,
                               render_order=MapRenderOrder(layer="structures", sort_y=y), tags=("named", role))


def free_lots(objects: Iterable[MapObjectDefinition], held: Sequence[int], known: Iterable[str], *,
              homes_last: bool = False) -> list[tuple[int, str]]:
    """A town's lots with nothing of its own on them, each with what it is by: the nearest gate, or building the hero
    knows, to its middle (the lower id when two are as near). ``homes_last``: the houses of the town's people come after
    every other lot, for a building that is bought (building-and-places.md, 9.2)."""
    items, hero_knows = list(objects), set(known)
    marks = [item for item in items if item.label and
             (item.kind == "gate" or item.kind == "building" and "named" in item.tags and item.location_id in hero_knows)]
    out: list[tuple[bool, int, str]] = []
    for item in items:
        if not item.id.startswith(_LOT) or "named" in item.tags or lot_of(item) in held:
            continue
        near = min(marks, key=lambda mark: (hypot(mark.x - item.x, mark.y - item.y), mark.id), default=None)
        out.append((homes_last and base_role(item) == "house", lot_of(item), _by(near)))
    return [(lot, by) for _, lot, by in sorted(out)]


def _by(mark: MapObjectDefinition | None) -> str:
    if mark is None:
        return ""
    return f"by the {mark.label[:1].lower()}{mark.label[1:]}" if mark.kind == "gate" else f"by {mark.label}"


# -- the turn's own map of a region -----------------------------------------------------------------------------------
def moved(point: tuple[int, int], number: int, width: int, height: int) -> tuple[int, int]:
    """A point beside another, by a raised place's number, always inside the map."""
    dx, dy = _STEPS[number % len(_STEPS)]
    ring = 260 * (1 + number // len(_STEPS) % 3)
    margin = 400
    return (max(margin, min(width - margin, point[0] + dx * ring)), max(margin, min(height - margin, point[1] + dy * ring)))


def raised_anchors(graph: RpgRegionGraph, region_id: str, anchors: Mapping[str, tuple[int, int]], width: int, height: int
                   ) -> dict[str, tuple[int, int]]:
    """Where the raised places of a region stand on the turn's map: at their settlement's point, or that of the place
    they were raised beside, moved a little."""
    out = {}
    for node in raised_nodes(graph):
        if node.region_id != region_id:
            continue
        at = anchors.get(node.built.settlement) or anchors.get(beside(graph, node.id)) or (width // 2, height // 2)  # type: ignore[union-attr]
        out[node.id] = moved(at, node.built.number, width, height)  # type: ignore[union-attr]
    return out


__all__ = ["RAISED_TAG", "ROLE_OF", "Lots", "base_graph", "base_role", "beside", "free_lots", "listed", "lot_of", "lot_role", "lots_of",
           "raised_anchors", "raised_at", "raised_nodes", "source_row", "told_of", "with_raised"]
