"""Version 25 (docs/rpg/design/needs.md, Q-76 and Q-78 to Q-82): needs by the hour, going without, food and water.

A campaign made before gets what a new game starts with: going without's clocks at 0, no worn points or effects, and
a full waterskin, in the pack and in the survival section; a need above warning is lowered to 60, so no hero wakes in
an upgraded campaign already going without. Each pool keeps its maximum as its base (factor 100). The world model's
places get their ground (``world/map_atlas.place_fields``: from the atlas the campaign's own world model implies, as
the upgrade reads only the document), each settlement a provisions stall (``rules/economy/staples``), and its food and
drink a quality (``rules/survival.graded_items``).
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.economy.staples import with_stalls
from app.apps.rpg.world.map_atlas import LAND_KEY, atlas_from_world_model, place_fields

LOWERED_TO = 60  # a need above warning, lowered: high, with a turn to do something about it


def upgrade_needs(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    _body(simulation, full=_waterskin(simulation, document.get("state")))
    _pools(simulation)
    world = _sections.world_model_of(simulation)
    if isinstance(world, dict) and isinstance(world.get("locations"), dict):
        genre = _s(_d(document.get("setup_payload")).get("genre")) or _s(_d(document.get("manifest")).get("genre"))
        from app.apps.rpg.world.map_world_integration import MapWorldIntegrationError

        locations = world["locations"]
        try:
            atlas = atlas_from_world_model(_passable(world), genre)
        except MapWorldIntegrationError:  # a world the map cannot read: its places read as open country (needs.md)
            atlas = None
        for location_id, land in (place_fields(atlas, world).items() if atlas is not None else ()):
            if isinstance(locations.get(location_id), dict) and land and LAND_KEY not in locations[location_id]:
                locations[location_id][LAND_KEY] = land
        stalled = with_stalls(world)
        world["providers"], world["offers"] = stalled["providers"], stalled["offers"]
        world["items"] = survival.graded_items(world)
    return document


def _passable(world: dict[str, Any]) -> dict[str, Any]:
    """The world model with its roads as the map's graph reads them: roads the travel rule takes, but the graph
    refuses, given their older id (``route:<from>:<to>``), an open status and both ways; a road with no end, or a
    second with the same id, left out. Only the ground is derived from it; the world model keeps its roads."""
    seen: set[str] = set()
    roads: list[dict[str, Any]] = []
    for row in world.get("routes") or ():
        if not isinstance(row, dict):
            continue
        start, end = _s(row.get("from_id") or row.get("from")), _s(row.get("to_id") or row.get("to"))
        road_id = _s(row.get("id") or row.get("route_id")) or f"route:{start}:{end}"
        if not start or not end or road_id in seen:
            continue
        seen.add(road_id)
        roads.append({**row, "id": road_id,
                      "status": row.get("status") if row.get("status") in {"open", "blocked", "locked"} else "open",
                      "direction": row.get("direction") if row.get("direction") in {"both", "forward"} else "both"})
    return {**world, "routes": roads}


def _body(simulation: dict[str, Any], *, full: bool) -> None:
    """The body's new records; the waterskin full when the hero carries one (``full``), else empty."""
    water = {"draughts": survival.WATERSKIN_DRAUGHTS if full else 0, "quality": "clean"}
    raw = _sections.survival_of(simulation)
    if not isinstance(raw, dict):  # the rest of the defaults come when it is first read
        simulation[survival.SURVIVAL_STATE_KEY] = {"waterskin": water}
        return
    for need in survival.NEEDS:
        value = raw.get(need)
        if isinstance(value, (int, float)) and value > survival.NEED_WARNING_AT:
            raw[need] = LOWERED_TO
    for key, value in survival.DEFAULT_SURVIVAL_STATE.items():
        if key in {"deprived", "recovering", "awake_minutes", "worn", "effects", "foraged", "waterskin"}:
            raw.setdefault(key, _copy(value))
    raw["waterskin"] = water


def _copy(value: Any) -> Any:
    return {key: _copy(item) for key, item in value.items()} if isinstance(value, dict) else (
        [_copy(item) for item in value] if isinstance(value, list) else value)


def _waterskin(simulation: dict[str, Any], state: Any) -> bool:
    """A waterskin in the pack and on the hero's sheet, unless the hero carries one; whether one is carried now."""
    player = _sections.player_state_of(simulation)
    inventory = _sections.inventory_state_of(player) if isinstance(player, dict) else None
    items = inventory.get("items") if isinstance(inventory, dict) else None
    if not isinstance(items, list):
        return False
    if any(isinstance(row, dict) and _s(row.get("item_id") or row.get("id")) == survival.WATERSKIN for row in items):
        return True
    items.append({"item_id": survival.WATERSKIN, "name": "Waterskin", "qty": 1, "category": "gear"})
    sheet = _d(state).get("player") if isinstance(state, dict) else None
    if isinstance(sheet, dict) and isinstance(sheet.get("inventory"), list):
        sheet["inventory"].append({"id": survival.WATERSKIN, "name": "Waterskin", "quantity": 1, "type": "gear"})
    return True


def _pools(simulation: dict[str, Any]) -> None:
    """Each pool's maximum kept as its base, nothing pressing it (factor 100)."""
    player = _sections.player_state_of(simulation)
    resources = player.get("resources") if isinstance(player, dict) else None
    for pool in (resources.values() if isinstance(resources, dict) else ()):
        if isinstance(pool, dict) and isinstance(pool.get("max"), (int, float)):
            pool.setdefault("base_max", pool["max"])
            pool.setdefault("factor", 100)


__all__ = ["LOWERED_TO", "upgrade_needs"]
