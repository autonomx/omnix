"""Version 60 (docs/rpg/design/ammunition.md, 9): ammunition in a running campaign.

- An Arrow Bundle of the starter kit is twenty arrows, and a world's own shots, curios until now, say their type:
  in the hero's pack, and wherever else things are kept (the ground, a chest, a member's things).
- A hero with an ability that shoots and no weapon that does is given a plain one, and a bundle for each type of shot
  their weapons take and they have none of (Q-646).
- Every provisions stall sells the shots of the world's shooting weapons and of the hero's.

Deterministic, and it adds nothing that is there already.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.law_book import HELD_BY
from app.apps.rpg.genesis.worlds.gear_kit import ARROWS, outfitted
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.economy.ammunition_trade import with_ammunition
from app.apps.rpg.rules.interactions import ammunition, gear_items
from app.apps.rpg.rules.player.tree import abilities

MARKS = frozenset({"act_id", "stolen_from", "stolen_owner", "owner", HELD_BY})  # whose it is, or who holds it


def upgrade_ammunition(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    world = _sections.world_model_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(world, dict) or not world:
        return document
    _definitions(world)
    _elsewhere(world, {key: value for key, value in simulation.items() if value is not world})
    player = _sections.player_state_of(simulation)
    store = _sections.inventory_state_of(player) if isinstance(player, dict) else None
    sheet = _d(document.get("state")).get("player")
    if isinstance(store, dict) and isinstance(store.get("items"), list):  # the sheet follows it (``merge_inventories``)
        holder, key, count = store, "items", "qty"
    elif isinstance(sheet, dict) and isinstance(sheet.get("inventory"), list):  # no turn played yet
        holder, key, count = sheet, "inventory", "quantity"
    else:
        return document
    rows = _converted(world, holder[key], count)
    given = outfitted(world, [row for row in rows if isinstance(row, dict)], ability_use.known(document),
                      level=gear_items.hero_level(simulation))
    holder[key] = [*rows, *(row if count == "quantity" else _stored(row) for row in given)]
    world.update(with_ammunition(world, pack=[row for row in holder[key] if isinstance(row, dict)],
                                 abilities=abilities(_d(_d(document.get("state")).get("ability_tree"))).values()))
    return document


def _definitions(world: dict[str, Any]) -> None:
    """Each type's shots defined, and whatever was written as ammunition read as the type it is."""
    def read(row: Any) -> Any:
        if isinstance(row, dict) and _s(row.get("type")).casefold() == ammunition.KIND and not row.get("kind"):
            return {**row, "gear": gear_items.derived(world, row)}
        return row

    if isinstance(world.get("items"), list):
        world["items"] = [read(row) for row in world["items"]]
    held = {key: read(row) if key != ARROWS else row for key, row in _d(world.get("item_definitions")).items()}
    for key, row in ammunition.definitions(world).items():
        row = {**row, "id": key}
        held.setdefault(key, {**row, "gear": gear_items.derived(world, row)})
    world["item_definitions"] = held


def _elsewhere(world: dict[str, Any], value: Any) -> None:
    """The same for every list of made things the campaign holds, where it lies (the hero's pack is one of them)."""
    if isinstance(value, dict):
        for inner in value.values():
            _elsewhere(world, inner)
    elif isinstance(value, list):
        if any(isinstance(row, dict) and row.get("item_id") and isinstance(row.get("gear"), dict) for row in value):
            value[:] = _converted(world, value, "qty")
        else:
            for inner in value:
                _elsewhere(world, inner)


def _converted(world: dict[str, Any], rows: list[Any], count: str) -> list[Any]:
    """Rows of things: the kit's bundle as its arrows, joined to any there are (a stolen or held one keeps its marks, and
    stays its own stack); a world's own shots with their type."""
    arrows = ammunition.types_of(world)["arrow"]
    key, holder = ammunition.definition_id(arrows.id), {"world_model": world}
    out: list[Any] = []
    loose = 0
    for row in rows:
        if not isinstance(row, dict):
            out.append(row)
        elif gear_items.definition_id_of(row) == ARROWS and MARKS & set(row):
            many = arrows.bundle * max(1, ammunition.quantity(row))
            made = gear_items.instance_row(holder, gear_items.definition(holder, key), quantity=many)
            out.append({**row, **{name: made[name] for name in ("name", "category", "definition_id", "gear")},
                        count: many, **({"type": ammunition.KIND} if "type" in row else {})})
        elif gear_items.definition_id_of(row) == ARROWS:
            loose += arrows.bundle * max(1, ammunition.quantity(row))
        else:
            found = _d(gear_items.definition({"world_model": world}, gear_items.definition_id_of(row)).get("gear"))
            out.append({**row, "gear": {**_d(row.get("gear")), "kind": ammunition.KIND, "ammunition": _s(found["ammunition"])}}
                       if _s(found.get("ammunition")) else row)
    if not loose:
        return out
    held = next((row for row in out if isinstance(row, dict) and gear_items.definition_id_of(row) == key
                 and not MARKS & set(row)), None)
    if held is not None:
        held[count] = ammunition.quantity(held) + loose
        return out
    made = gear_items.instance_row(holder, gear_items.definition(holder, key), quantity=loose)
    return [*out, made if count == "qty" else {
        **{name: value for name, value in made.items() if name != "qty"}, "id": key, "quantity": loose,
        "type": ammunition.KIND}]


def _stored(row: dict[str, Any]) -> dict[str, Any]:
    """A sheet's row as the store keeps it."""
    return {**{key: value for key, value in row.items() if key not in {"id", "quantity", "type"}},
            "qty": int(row.get("quantity") or 1)}


__all__ = ["upgrade_ammunition"]
