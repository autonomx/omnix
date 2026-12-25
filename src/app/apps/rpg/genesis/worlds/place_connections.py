"""A forged world's places reach each other (docs/rpg/design/world-forge.md, Q-308).

The model proposes each place's ``connected_place_ids`` one place at a time, and a place written before the others
cannot see how they joined, so a topic's places can come back in pieces, or with fewer roads than its depth asks.
Publication refuses both (``generation_spatial_reachability``). This completes them as launch joins a world that names
no roads (``lore_sections.lore_routes``): first the pieces are joined, a place to one of its own region where it can
be, and then roads are added between places of a region, and then between regions, in the order the places are
listed, until the depth's floor is met. What the model wrote is kept; a target that is no place of the topic, or the
place itself, is dropped, as no road leads there. A hidden place is passed by: its own ``roads`` join it when it is
found, and a road written to it is dropped (finds-and-old-stories.md, 4.4). Pure: it reads the rows and returns new ones.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence


def _text(value: Any) -> str:
    return str(value or "").strip()


def completed_connections(
    places: Sequence[Mapping[str, Any]], minimum_routes: int,
) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """``places`` with their ``connected_place_ids`` completed, and the roads added (each pair in listed order)."""
    rows = [dict(place) for place in places]
    order = ["" if row.get("hidden") is True else _text(row.get("id")) for row in rows]
    position = {place_id: index for index, place_id in enumerate(order) if place_id}
    region = {_text(row.get("id")): _text(row.get("region_id")) for row in rows}
    edges: set[tuple[str, str]] = set()
    kept: dict[str, list[str]] = {}
    for row in rows:
        source = _text(row.get("id"))
        if source not in position:
            continue
        targets = row.get("connected_place_ids")
        listed = [_text(target) for target in targets] if isinstance(targets, (list, tuple)) else []
        kept[source] = [target for target in dict.fromkeys(listed) if target in position and target != source]
        edges.update(tuple(sorted((source, target), key=position.__getitem__)) for target in kept[source])  # type: ignore[misc]

    parent = {place_id: place_id for place_id in position}

    def root(place_id: str) -> str:
        while parent[place_id] != place_id:
            parent[place_id] = parent[parent[place_id]]
            place_id = parent[place_id]
        return place_id

    for left, right in edges:
        parent[root(left)] = root(right)
    ids = [place_id for place_id in order if place_id in position]
    pairs = [(left, right) for index, left in enumerate(ids) for right in ids[index + 1:]]
    # Places of one region first (as launch joins a region's places), then across regions; each in listed order.
    pairs.sort(key=lambda pair: (region[pair[0]] != region[pair[1]] or not region[pair[0]],))
    added: list[tuple[str, str]] = []
    for left, right in pairs:
        if root(left) != root(right):
            parent[root(left)] = root(right)
            edges.add((left, right))
            added.append((left, right))
    for left, right in pairs:
        if len(edges) >= minimum_routes:
            break
        if (left, right) not in edges:
            edges.add((left, right))
            added.append((left, right))
    for row in rows:
        source = _text(row.get("id"))
        if source not in position:
            continue
        joined = [right if left == source else left for left, right in added if source in (left, right)]
        if joined or row.get("connected_place_ids") is not None:
            row["connected_place_ids"] = [*kept[source], *(place for place in joined if place not in kept[source])]
    return rows, added


__all__ = ["completed_connections"]
