"""The engine's kit (docs/rpg/design/gear-and-items.md, section 3): the starter gear every world's hero may set out with,
as generic definitions (``kit:<slug>``) that classify like any item, at level 1.

It holds generic words and no world's names, and serves every world. At launch the kit's definitions and the staples
are written into the campaign's ``world_model.item_definitions`` (``with_definitions``), and the hero's starting pack
is made into instances (``starting_pack``): a world's own item from the world's definition, the kit's from the
kit's, and a label the kit does not know as a definition of its own beside them.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.ability_use import needs_a_shooter
from app.apps.rpg.rules.economy.ammunition_trade import given_weapon
from app.apps.rpg.rules.economy.staples import staple_definitions
from app.apps.rpg.rules.interactions import ammunition, gear_items
from app.apps.rpg.rules.survival import WATERSKIN

# The starter gear (``session/new_game.STARTER_GEAR_CATALOG``, ``DEFAULT_INVENTORY``, ``REQUIRED_STARTER_ITEMS``) and a
# future world's (``rules/player/player_progression_state._FUTURE_GEAR``), by the id the sheet's rows carry.
_KIT_ROWS: dict[str, dict[str, Any]] = {
    "travel_cloak": {"name": "Travel Cloak", "type": "clothing"},
    "iron_dagger": {"name": "Iron Dagger", "type": "weapon"},
    "trail_rations": {"name": "Trail Rations", "type": "food", "kcal": 2500},
    "torch": {"name": "Torch", "type": "tool"},
    "shortbow": {"name": "Shortbow", "type": "weapon"},
    "arrow_bundle": {"name": "Arrow Bundle", "type": "ammunition"},
    "bedroll": {"name": "Bedroll", "type": "camp"},
    "fine_cloak": {"name": "Fine Cloak", "type": "clothing"},
    "ledger_note": {"name": "Ledger Note", "type": "quest"},
    "hand_axe": {"name": "Hand Axe", "type": "weapon"},
    "field_kit": {"name": "Field Kit", "type": "tool"},
    "rope_coil": {"name": "Rope Coil", "type": "tool"},
    "field_journal": {"name": "Field Journal", "type": "tool"},
    "ink_kit": {"name": "Ink Kit", "type": "tool"},
    "old_map": {"name": "Old Map", "type": "tool"},
    "small_pouch": {"name": "Small Pouch", "type": "container"},
    "rain_cloak": {"name": "Rain Cloak", "type": "clothing"},
    "utility_knife": {"name": "Utility Knife", "type": "weapon"},
    "ration_bars": {"name": "Ration Bars", "type": "food", "kcal": 2500},
    "flashlight": {"name": "Flashlight", "type": "tool"},
}
KIT_LEVEL = 1
ARROWS = "kit:arrow-bundle"  # a starter label that is twenty arrows, not a thing of its own (ammunition.md, 5)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").casefold()).strip("-") or "thing"


def kit_id(row_id: str) -> str:
    return f"kit:{_slug(row_id)}"


def kit_definitions() -> dict[str, dict[str, Any]]:
    """The kit's definitions, by their ``kit:`` id, with their origin."""
    return {kit_id(row_id): {**row, "origin": "kit"} for row_id, row in _KIT_ROWS.items()}


def engine_definitions() -> dict[str, dict[str, Any]]:
    """Every definition the engine writes beside a world's items at launch: the kit and the staples."""
    return {**kit_definitions(), **staple_definitions()}


def with_definitions(world_model: Mapping[str, Any]) -> dict[str, Any]:
    """The world model with its items' kinds derived and the engine's definitions beside them."""
    return gear_items.with_gear(world_model, {**engine_definitions(), **ammunition.definitions(world_model)})


def _definition_id(world_model: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    row_id = str(row.get("id") or row.get("item_id") or "")
    own = next((item for item in world_model.get("items") or () if isinstance(item, Mapping) and item.get("id") == row_id), None)
    if _slug((own or row).get("name") or "").replace("-", "") == "waterskin":
        return WATERSKIN  # a world's own "Water Skin" is the game's: a hero had one that fills and one that didn't
    if own is not None:
        return row_id  # the world's own
    if row_id == WATERSKIN or row_id in staple_definitions():
        return row_id
    if row_id.startswith(("kit:", ammunition.PREFIX)):
        return row_id
    return kit_id(row_id or str(row.get("name") or ""))


def starting_pack(world_model: Mapping[str, Any], rows: Iterable[Mapping[str, Any]], *,
                  level: int = KIT_LEVEL) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(the world model, the hero's sheet rows as instances made at the kit's level, or at ``level``; a row's own
    ``level`` is the one it was made at, so that a good starting weapon grows with the hero up to it). A row the kit and
    the world do not know (a starter label of the player's own) gets a definition of its own, by its name and type."""
    world = dict(world_model)
    definitions = dict(world.get("item_definitions") or {})
    pack: list[dict[str, Any]] = []
    for row in rows:
        row = dict(row)
        definition_id = _definition_id(world, row)
        if definition_id == ARROWS:
            arrows = ammunition.types_of(world)["arrow"]
            definition_id, row = ammunition.definition_id(arrows.id), {
                "quantity": arrows.bundle * int(row.get("quantity") or 1)}
        if not gear_items.definition({"world_model": {**world, "item_definitions": definitions}}, definition_id):
            own = {"name": str(row.get("name") or definition_id), "type": str(row.get("type") or ""), "origin": "kit",
                   **{key: row[key] for key in ("kcal", "ml", "quality", "food_of") if row.get(key)}}
            definitions[definition_id] = {**own, "gear": gear_items.derived(world, own)}
        holder = {"world_model": {**world, "item_definitions": definitions}}
        made = gear_items.instance_row(holder, gear_items.definition(holder, definition_id),
                                       quantity=int(row.get("quantity") or 1), level=int(row.get("level") or level))
        kept = {key: row[key] for key in ("description", "kcal", "ml", "quality", "food_of") if row.get(key) and key not in made}
        sheet = {**kept, **{key: value for key, value in made.items() if key != "qty"}, "id": made["item_id"],
                 "quantity": made["qty"], "type": made["category"]}
        held = next((item for item in pack if item["id"] == sheet["id"]), None)
        if held is not None:
            held["quantity"] += sheet["quantity"]
        else:
            pack.append(sheet)
    world["item_definitions"] = definitions
    return world, pack


def outfitted(world_model: Mapping[str, Any], pack: Iterable[Mapping[str, Any]], abilities: Iterable[Mapping[str, Any]],
              *, level: int = KIT_LEVEL) -> list[dict[str, Any]]:
    """What is still missing from a hero's ``pack`` before their ``abilities`` and weapons can be used (ammunition.md, 4
    and 5): a plain shooting weapon for an ability that needs one when they own none, and a bundle for each shooting
    weapon whose shots they have none of. Sheet rows, as ``starting_pack`` makes them."""
    holder, held = {"world_model": world_model}, [dict(row) for row in pack]
    extra: list[dict[str, Any]] = []
    if any(needs_a_shooter(row) for row in abilities) and not any(ammunition.is_shooting(holder, row) for row in held):
        extra += starting_pack(world_model, [{"id": given_weapon(world_model, level)}], level=level)[1]
    has = {kind.id for row in held if (kind := ammunition.type_of(holder, row)) is not None}
    for row in [*held, *extra]:
        kind = ammunition.taken_by(holder, row)
        if kind is not None and kind.id not in has:
            has.add(kind.id)
            extra += starting_pack(world_model, [{"id": ammunition.definition_id(kind.id), "quantity": kind.bundle}])[1]
    return extra


def in_hand(worn: Iterable[Mapping[str, Any]], picked: Iterable[str], pack: Iterable[Mapping[str, Any]],
            ) -> list[dict[str, Any]]:
    """What a new hero wears (sheet rows of slot and name), with the first weapon they ``picked`` (the world's item ids)
    in the hand; what the opening gave them stays in the ``pack`` (instances)."""
    weapons = {str(row.get("definition_id")): str(row.get("name")) for row in pack
               if isinstance(row.get("gear"), Mapping) and row["gear"].get("slot") == "main_hand"}
    first = next((weapons[item_id] for item_id in picked if item_id in weapons), "")
    rows = [dict(row) for row in worn]
    if not first:
        return rows
    return [{"slot": "Weapon", "name": first}, *(row for row in rows if row.get("slot") != "Weapon")]


def starting_uniques(pack: Iterable[Mapping[str, Any]]) -> list[str]:
    """The unique definitions the starting pack holds (registered as made at launch)."""
    return [str(row.get("definition_id")) for row in pack
            if isinstance(row.get("gear"), Mapping) and row["gear"].get("unique") is True]


__all__ = ["ARROWS", "KIT_LEVEL", "engine_definitions", "in_hand", "kit_definitions", "kit_id", "outfitted", "starting_pack",
           "starting_uniques", "with_definitions"]
