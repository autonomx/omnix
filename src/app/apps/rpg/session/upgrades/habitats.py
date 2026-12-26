"""Version 38 (docs/rpg/design/enemies.md, step 1): where creatures live.

Each creature definition of the campaign gets its ``habitats`` from the words of its own name, traits and description
(``rules/ecology.derived_habitats``: none where no word fits, so it lives anywhere, as before), no ``regions`` and no
``unique`` mark. The places the game master invented, and their sites' rooms, get their ground (``land``) as a new
invention's is made: the region's terrain, the setting of the place its first road leads from; a room its site's.
Only the campaign's own copy of its world is read.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.ecology import derived_habitats, invented_land
from app.apps.rpg.foundation.state.settlements import LAND


def upgrade_habitats(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    creatures = _d(_sections.campaign_mechanics_of(simulation)).get("creatures")
    for row in (creatures.values() if isinstance(creatures, dict) else ()):
        if isinstance(row, dict) and "habitats" not in row:
            row["habitats"] = derived_habitats(row.get("name"), row.get("tags"), row.get("description"))
            row.setdefault("regions", [])
            row.setdefault("unique", False)
    world = _sections.world_model_of(simulation)
    locations = world.get("locations") if isinstance(world, dict) else None
    if not isinstance(locations, dict):
        return document
    entries = _d(_d(_sections.lore_layer_of(simulation)).get("entries"))
    for entry_id, entry in sorted(entries.items()):
        place = locations.get(entry_id)
        if not isinstance(place, dict) or not _d(entry).get("family") == "place":
            continue
        if not isinstance(place.get(LAND), dict):
            roads = _l(_d(_d(entry).get("play")).get("roads"))
            land = invented_land(simulation, _s(place.get("region_id")), _s(_d(roads[0]).get("to")) if roads else "")
            if land:
                place[LAND] = land
        for room in _l(_d(_d(_d(entry).get("play")).get("site")).get("rooms")):
            row = locations.get(_s(_d(room).get("id")))
            if isinstance(row, dict) and not isinstance(row.get(LAND), dict) and isinstance(place.get(LAND), dict):
                row[LAND] = dict(place[LAND])
    return document


__all__ = ["upgrade_habitats"]
