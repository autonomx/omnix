"""A world's hidden places as if all of them were found (docs/rpg/design/finds-and-old-stories.md, 4.4): what the launch
settles each one's ground with, and what the author's preview shows. A campaign's own maps never read this: there a
place comes when it is found, by the same laying (``map_raised``). Pure."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.state.settlements import LAND
from app.apps.rpg.world.map_atlas import AtlasLore, MapAtlas
from app.apps.rpg.world.map_drawn import housed_graph
from app.apps.rpg.world.map_raised import found_row, with_raised
from app.apps.rpg.world.map_world_integration import region_graph_from_topology


def _first_road(row: Mapping[str, Any]) -> str:
    return next((str(road.get("to") or "") for road in row.get("roads") or () if isinstance(road, Mapping)), "")


def in_order(hidden: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """The hidden places in the order they are laid: by id, one behind another after that one."""
    left, order = sorted(hidden), []
    while left:
        ready = next((key for key in left if _first_road(hidden[key]) not in left), left[0])
        order.append(ready)
        left.remove(ready)
    return order


def as_found(hidden: Mapping[str, Mapping[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """The places and the roads they add to a graph's source, each place marked as found."""
    places = {key: {"name": hidden[key].get("name"), "region_id": hidden[key].get("region_id"),
                    **found_row(index, hidden[key])} for index, key in enumerate(in_order(hidden))}
    roads = [{"id": f"route:{key}:{road['to']}", "from": key, "to": str(road["to"]), "travel_time": road.get("travel_time")}
             for key in places for road in hidden[key].get("roads") or () if isinstance(road, Mapping) and road.get("to")]
    return places, roads


def hidden_ground(atlas: MapAtlas, world_model: Mapping[str, Any], hidden: Mapping[str, Mapping[str, Any]],
                  lore: AtlasLore, document: Mapping[str, Any] | None = None) -> dict[str, dict[str, str]]:
    """Each hidden place's ``land``, as the maps will lay it. The open places have theirs already, from the atlas
    without these: a hidden venue makes no district of a region where no open one does."""
    if not hidden:
        return {}
    added, roads = as_found(hidden)
    open_rows = {str(key): row for key, row in dict(world_model.get("locations") or {}).items() if isinstance(row, Mapping)}
    places = {**open_rows, **added}
    graph = housed_graph(region_graph_from_topology({"locations": places, "routes": [*(world_model.get("routes") or ()), *roads]}),
                         places)
    text = {key: " ".join(filter(None, (str(row.get("name") or ""), str(row.get("description") or ""))))
            for key, row in hidden.items()}
    laid = with_raised(atlas, graph, replace(lore, place_text={**lore.place_text, **text}), document)
    districts = {settlement for row in open_rows.values()
                 if (settlement := str((row.get(LAND) or {}).get("settlement") or "")) and settlement not in open_rows}
    out = {}
    for key in added:
        place, region = laid.place(key), graph.locations[key].region_id
        if place is None:  # with_raised lays out every place added
            raise KeyError(key)
        land = {"kind": place.kind, "site": place.site, "setting": place.setting, "terrain": laid.region(region).terrain,
                "settlement": place.host or (region if place.role and region in districts else "")}
        out[key] = {name: value for name, value in land.items() if value}
    return out


__all__ = ["as_found", "hidden_ground", "in_order"]
