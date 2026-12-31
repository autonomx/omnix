"""Places raised in play on the drawn maps (docs/rpg/design/building-and-places.md, section 8.4), and hidden places that
were found (docs/rpg/design/finds-and-old-stories.md, 4.4).

Everything is drawn as if nothing had been raised or found (``base_graph``), and those places are laid on top in the
order they came (``laid_nodes``), so building a house or finding a room changes nothing else on any map. What a raised
place is comes from its kind, never from the words the player gave it; what a found one is, from where its first road
leads. Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from math import hypot
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_mapping
from app.apps.rpg.world.map_atlas import (
    BUILDING_ROLES,
    BUILDING_ROUTE_MINUTES,
    PLACE_SETTINGS,
    SITE_KINDS,
    AtlasLore,
    AtlasPlace,
    MapAtlas,
    read_place,
    venue_of_part,
    venue_site,
)
from app.apps.rpg.world.map_contracts import MapObjectDefinition, MapPolygon, MapRenderOrder
from app.apps.rpg.world.world_graph import FoundAt, RaisedAt, RpgLocationNode, RpgRegionGraph, travel_minutes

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
_FOUND_FURTHER = 130  # half a ring: a raised and a found place by the same point never share one
_STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))


def raised_at(location_id: str, value: object) -> RaisedAt | None:
    """A source row's ``built`` as the graph keeps it; the number is the last part of the place's id."""
    if not isinstance(value, Mapping) or not value:
        return None
    number, lot = location_id.rpartition(":")[2], value.get("lot")
    return RaisedAt(number=int(number) if number.isdecimal() else 0, settlement=str(value.get("settlement") or ""),
                    kind=str(value.get("kind") or ""), lot=lot if isinstance(lot, int) and not isinstance(lot, bool) else None)


def found_at(value: object) -> FoundAt | None:
    """A source row's ``found`` as the graph keeps it."""
    if not isinstance(value, Mapping):
        return None
    after, index = value.get("after"), value.get("index")
    roads = tuple((str(road.get("to") or ""), BUILDING_ROUTE_MINUTES if minutes is None else minutes)
                  for road in value.get("roads") or () if isinstance(road, Mapping) and road.get("to")
                  for minutes in (travel_minutes(road.get("travel_time")),))
    return FoundAt(after=after if isinstance(after, int) else 0, index=index if isinstance(index, int) else 0, roads=roads)


def found_row(index: int, row: Mapping[str, Any], roads: Iterable[object] = ()) -> dict[str, Any]:
    """The mark a found place carries in the graph's source: when it was found and where its own roads lead (``roads``:
    an invented place's, which its row doesn't hold)."""
    after = row.get("found_after")
    return {"found": {"after": after if isinstance(after, int) else 0, "index": index,
                      "roads": [{"to": road.get("to"), "travel_time": road.get("travel_time")}
                                for road in (*roads, *(row.get("roads") or ())) if isinstance(road, Mapping)]}}


def source_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """What a world's place row says of having been raised, for the graph's source; {} for every other place, so its
    row is what it was."""
    built = row.get("built")
    if not isinstance(built, Mapping):
        return {}
    land = safe_mapping(row.get("land"))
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


def _came(node: RpgLocationNode) -> tuple[int, int, int, str]:
    """When a place was raised or found, among the others: a found one after those raised by then."""
    if node.found is not None:
        return node.found.after, 1, node.found.index, node.id
    return node.built.number, 0, 0, node.id  # type: ignore[union-attr]


def is_laid(node: RpgLocationNode) -> bool:
    """Whether a place came in play, raised or found, and so is laid over the world's own."""
    return node.built is not None or node.found is not None


def laid_nodes(graph: RpgRegionGraph) -> list[RpgLocationNode]:
    """The raised and the found places in the order they came, so that a later one moves no earlier one."""
    return sorted((node for node in graph.locations.values() if is_laid(node)), key=_came)


def base_graph(graph: RpgRegionGraph) -> RpgRegionGraph:
    """The world graph as if nothing had been raised or found."""
    laid = {node.id for node in laid_nodes(graph)}
    if not laid:
        return graph
    return replace(graph, locations={key: node for key, node in graph.locations.items() if key not in laid},
                   routes=tuple(route for route in graph.routes if not laid & {route.from_id, route.to_id}))


def _leads_to(graph: RpgRegionGraph, node: RpgLocationNode) -> tuple[str, int]:
    """Where a found place's first road leads, of those to places that were there when it was found, with its minutes."""
    for to, minutes in node.found.roads:  # type: ignore[union-attr]
        end = graph.locations.get(to)
        if end is not None and to != node.id and (not is_laid(end) or _came(end) < _came(node)):
            return to, minutes
    return "", BUILDING_ROUTE_MINUTES


def beside(graph: RpgRegionGraph, location_id: str) -> str:
    """The place a raised one was put beside, the other end of its road; or the one a found one's first road leads to."""
    node = graph.locations.get(location_id)
    if node is not None and node.found is not None:
        return _leads_to(graph, node)[0]
    ends = [route.to_id if route.from_id == location_id else route.from_id
            for route in graph.routes if location_id in (route.from_id, route.to_id)]
    return next((end for end in sorted(ends) if end in graph.locations and graph.locations[end].built is None
                 and (node is None or not is_laid(graph.locations[end]) or _came(graph.locations[end]) < _came(node))), "")


def _found_place(node: RpgLocationNode, atlas: MapAtlas, graph: RpgRegionGraph, lore: AtlasLore,
                 stored: Mapping[str, Any]) -> AtlasPlace:
    """What a found place is, by where its first road leads and never by a stored atlas (4.4): a building of the town
    it opens into, a venue in a city's district, else a site. ``stored``: the atlas's own row for it, which gives at
    most its role, its setting and its site."""
    to, minutes = _leads_to(graph, node)
    by = atlas.place(to)
    terrain = atlas.region(node.region_id).terrain
    district = atlas.art_style == "cyber" and terrain == "urban"
    role, site, setting = read_place(node, lore.place_text.get(node.id, node.name), terrain, city=district)
    given = {key: str(stored.get(key) or "").strip().casefold() for key in ("role", "setting", "site")}
    role = given["role"] if given["role"] in BUILDING_ROLES else role
    setting = given["setting"] if given["setting"] in PLACE_SETTINGS else setting
    site = given["site"] if given["site"] in SITE_KINDS else site
    town = by if by is not None and by.kind == "town" else atlas.place(by.host) if by is not None and by.host else None
    if (town is not None and town.kind == "town" and minutes <= BUILDING_ROUTE_MINUTES
            and graph.locations[town.location_id].region_id == node.region_id):
        return AtlasPlace(node.id, "building", host=town.location_id, role=role, setting=setting)
    venues = {place.location_id for place in atlas.places if place.kind == "site" and place.role}
    if venue_of_part(node.id, venues):  # a venue's own inside is a part of it, not a venue of its own
        return AtlasPlace(node.id, "site", site="landmark", setting=setting)
    towns = {place.location_id for place in atlas.places if place.kind == "town"}
    if district and (to in venues or not any(graph.locations[key].region_id == node.region_id for key in towns
                                             if key in graph.locations)):
        return AtlasPlace(node.id, "site", site=venue_site(role), role=role, setting=setting)
    return AtlasPlace(node.id, "site", site=site, setting=setting)


def with_raised(atlas: MapAtlas, graph: RpgRegionGraph, lore: AtlasLore | None = None,
                document: Mapping[str, Any] | None = None) -> MapAtlas:
    """The atlas of the base graph with the raised and the found places in it. A raised one is a building of its town,
    and with no town around it a place with an inside of its own, as a district's venues are; for a found one see
    ``_found_place`` (``document``: the stored atlas, whose rows for places the base graph lacks were dropped)."""
    more: list[AtlasPlace] = []
    base, lore = atlas, lore or AtlasLore()
    rows = {str(row.get("location_id") or row.get("id") or ""): row for row in (document or {}).get("places") or ()
            if isinstance(row, Mapping)}
    for node in laid_nodes(graph):
        atlas = replace(base, places=(*base.places, *more)) if more else base
        if node.found is not None:
            more.append(_found_place(node, atlas, graph, lore, rows.get(node.id, {})))
            continue
        built = node.built
        town, by = atlas.place(built.settlement), atlas.place(beside(graph, node.id))  # type: ignore[union-attr]
        role = ROLE_OF.get(built.kind, "hall")  # type: ignore[union-attr]
        setting = (town or by or AtlasPlace("")).setting
        if town is not None and town.kind == "town":
            more.append(AtlasPlace(node.id, "building", host=town.location_id, role=role, setting=setting))
        else:
            more.append(AtlasPlace(node.id, "site", site="landmark", role=role, setting=setting))
    return replace(base, places=(*base.places, *more)) if more else base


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
    raised: frozenset[str]  # the lots of these that were built on in play, or hold a place that was found
    unplaced: tuple[str, ...]


def lots_of(objects: Iterable[MapObjectDefinition], atlas: MapAtlas, graph: RpgRegionGraph, town_id: str,
            held: Sequence[int] = ()) -> Lots:
    """The lots of raised places and of open works (``held``) are taken out first; the world's own buildings take
    theirs from the rest, each a free one of its role if there is one, and after them the places that were found."""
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
    built_on = set(named)
    closed = {numbered[index] for index in held if index in numbered}
    laid = laid_nodes(graph)
    own = sorted(set(here) - {node.id for node in laid})
    found = [node.id for node in laid if node.found is not None and node.id in here]
    for location_id in (*own, *found):
        free = [item for item in lots if item.id not in named and item.id not in closed]
        same = [item for item in free if lot_role(item) == here[location_id].role]
        if not free:
            unplaced.append(location_id)
            continue
        lot_id = (same or free)[0].id
        named[lot_id] = location_id
        if location_id in found:
            built_on.add(lot_id)
    return Lots(named, frozenset(built_on), tuple(unplaced))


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
def moved(point: tuple[int, int], number: int, width: int, height: int, further: int = 0) -> tuple[int, int]:
    """A point beside another, by a raised place's number, always inside the map; ``further`` out for a found one."""
    dx, dy = _STEPS[number % len(_STEPS)]
    ring = 260 * (1 + number // len(_STEPS) % 3) + further
    margin = 400
    return (max(margin, min(width - margin, point[0] + dx * ring)), max(margin, min(height - margin, point[1] + dy * ring)))


def raised_anchors(graph: RpgRegionGraph, region_id: str, anchors: Mapping[str, tuple[int, int]], width: int, height: int
                   ) -> dict[str, tuple[int, int]]:
    """Where the raised and the found places of a region stand on the turn's map: at their settlement's point, or that
    of the place they were raised beside or lead to, moved a little; a found one by its own number, further out."""
    out: dict[str, tuple[int, int]] = {}
    for node in laid_nodes(graph):
        if node.region_id != region_id:
            continue
        by = beside(graph, node.id)
        at = anchors.get(by) or out.get(by) or (width // 2, height // 2)
        if node.found is not None:
            out[node.id] = moved(at, node.found.index, width, height, _FOUND_FURTHER)
            continue
        at = anchors.get(node.built.settlement) or at  # type: ignore[union-attr]
        out[node.id] = moved(at, node.built.number, width, height)  # type: ignore[union-attr]
    return out


__all__ = ["RAISED_TAG", "ROLE_OF", "Lots", "base_graph", "base_role", "beside", "found_at", "found_row",
           "free_lots", "is_laid", "laid_nodes", "listed", "lot_of", "lot_role", "lots_of", "raised_anchors", "raised_at", "raised_nodes", "source_row", "told_of", "with_raised"]
