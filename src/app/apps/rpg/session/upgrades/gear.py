"""Version 31 (docs/rpg/design/gear-and-items.md, phase 1): items made from definitions, with snapshots and ids.

Everywhere an item lives in a running campaign gets the new gear, never weaker than today:

- the world model's items get their kind (``gear``), and the engine's definitions (the kit, the staples, and one for
  each row that names no definition, ``legacy:<slug>``) are written beside them in ``item_definitions``; an item
  invention's row in the lore layer gets its kind too;
- each row in the pack, on the ground and in a member's gear becomes an instance: its level its definition's
  authored level, else the greater of its own and the hero's; every row of its table raised to at least the numbers
  it fights with today (today's projection added 1 to a weapon's most, and filled a bare row's numbers from the
  engine's old catalog by its name); upgrade tiers kept; a legacy row with numbers of its own keeps them as a
  one-row table at the hero's level;
- rows that end with the same id have the same snapshot, so they merge; the equipment map follows the new ids;
- worn gear stays worn, unless its new kind is worn elsewhere or nowhere, or a two-handed weapon is worn beside a
  shield (the shield goes into the pack); nothing is lost;
- ``uniques_made`` is seeded with every unique held, wherever; a member's stored ``equipment_stats`` and the dead
  weight, durability and encumbrance fields go;
- a world item whose rarity the world model dropped takes it back from a held row that kept it;
- a row that is already an instance (a new campaign runs every upgrade) is kept as it was made: the floor is for gear
  made before this version, never for a new hero's kit.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.genesis.worlds.gear_kit import kit_definitions, kit_id, with_definitions
from app.apps.rpg.rules.economy.staples import staple_definitions
from app.apps.rpg.rules.interactions import gear, gear_items

# What the engine's old catalog (``rules/interactions/item_catalog.py``, removed) gave a worn row with no numbers of
# its own, by a word of its name, and the one-point most every weapon gained from the old projection's default.
_OLD_NUMBERS: dict[str, dict[str, int]] = {
    "dagger": {"damage_min": 1, "damage_max": 4, "accuracy_bonus": 0},
    "knife": {"damage_min": 1, "damage_max": 3, "accuracy_bonus": 1},
    "bow": {"damage_min": 1, "damage_max": 6, "accuracy_bonus": 1},
    "armor": {"armor": 1},
}
_OLD_FULL_NAMES = {"rusty dagger": "dagger", "small knife": "knife", "hunting bow": "bow", "padded armor": "armor"}
_OLD_DEFAULT_MOST = 1
_DEAD_FIELDS = ("unit_weight", "total_weight", "condition", "container", "max_stack", "stackable", "repair")
_KIT_IDS = {key.removeprefix("kit:").replace("-", "_"): key for key in kit_definitions()}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").casefold()).strip("-") or "thing"


def _today(row: Mapping[str, Any]) -> dict[str, int]:
    """The numbers a worn row fought with before this version: its own block's, else the old catalog's by its name,
    a weapon's most one higher (the old projection's default)."""
    stats = {key: int(value) for key, value in _d(_d(row.get("equipment")).get("stats")).items()
             if key in {"damage_min", "damage_max", "accuracy_bonus", "armor", "defense_bonus"}
             and isinstance(value, (int, float)) and not isinstance(value, bool)}
    if not stats:
        name = _s(row.get("name")).casefold().strip()
        word = _OLD_FULL_NAMES.get(name) or next((word for word in reversed(name.split()) if word in _OLD_NUMBERS), "")
        stats = dict(_OLD_NUMBERS.get(word, {}))
    if "damage_max" in stats:
        stats["damage_max"] += _OLD_DEFAULT_MOST
        stats["damage_min"] = max(1, int(stats.get("damage_min") or 0))
    return {key: value for key, value in stats.items() if value}


class _Upgrade:
    def __init__(self, simulation: dict[str, Any], world: dict[str, Any]) -> None:
        self.simulation = simulation
        self.world = world  # the campaign's world model, or (a campaign with none) the engine's definitions alone
        self.holder = {**simulation, "world_model": world}
        self.level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
        self.uniques: list[str] = []

    def definition_id(self, row: Mapping[str, Any]) -> str:
        """The definition a stored row was made from: a world item, the kit's, a staple, else a legacy one made for
        it (by its name and category)."""
        row_id = _s(row.get("definition_id")) or _s(row.get("item_id") or row.get("id"))
        if gear_items.definition(self.holder, row_id) and not row_id.startswith("legacy:"):
            return row_id
        if row_id in _KIT_IDS:
            return _KIT_IDS[row_id]
        legacy = f"legacy:{_slug(row_id or _s(row.get('name')))}"
        definitions = _d(self.world.get("item_definitions"))
        if legacy not in definitions:
            own = {"name": _s(row.get("name")) or row_id or legacy,
                   "type": _s(row.get("category") or row.get("type") or row.get("kind")), "origin": "legacy",
                   **({"equipment": _d(row.get("equipment"))} if _d(row.get("equipment")) else {}),
                   # what the row said of itself: its rarity, and what using it does (a legacy "Restores mana"
                   # potion restores mana, not health)
                   **{key: row[key] for key in ("kcal", "ml", "quality", "rarity", "effect", "description", "use")
                      if row.get(key)}}
            definitions[legacy] = {**own, "gear": gear_items.derived(self.world, own)}
            self.world["item_definitions"] = definitions
        return legacy

    def instance(self, row: Mapping[str, Any], wearer_level: int) -> dict[str, Any]:
        current = _d(row.get("gear"))
        if _s(row.get("definition_id")) and _s(current.get("definition_id")) == _s(row.get("definition_id")):
            # already an instance (a campaign launched by this code runs every upgrade): kept as it was made
            if current.get("unique") is True and row["definition_id"] not in self.uniques:
                self.uniques.append(_s(row["definition_id"]))
            return dict(row)
        row = {key: value for key, value in dict(row).items() if key not in _DEAD_FIELDS}
        definition_id = self.definition_id(row)
        definition = gear_items.definition(self.holder, definition_id)
        derived = _d(definition.get("gear"))
        kind = gear.kind_of(_s(derived.get("kind")))
        today = _today(row) if kind.slot else {}
        tiers = min(gear.MAX_TIERS, int(row.get("tier") or 0))
        level = int(derived.get("authored_level") or 0) or max(int(derived.get("level") or 1), wearer_level)
        legacy = definition_id.startswith("legacy:") and today and kind.family in {gear.WEAPON, gear.BODY,
                                                                                   gear.SHIELD, gear.HELM}
        computed = gear.numbers(kind.name, wearer_level, gear.position("common"), gear_items.band_of(self.holder))
        table = ({"from": 1, "to": max(level, kind.first_level), "stats": {
            **computed, **{key: max(int(computed.get(key, value)), value) for key, value in today.items()}}},
                 ) if legacy else ()
        made = gear_items.instance_row(self.holder, definition, quantity=int(row.get("qty", row.get(
            "quantity", 1)) or 1), level=level, tiers=0 if legacy else tiers, floor=today, table=table)
        if legacy and tiers:
            made["gear"] = {**made["gear"], "tiers": tiers}
            made["gear"]["fingerprint"] = gear.fingerprint(made["gear"])
            made["item_id"] = gear.instance_id(made["gear"])
        if made["gear"].get("unique") is True and definition_id not in self.uniques:
            self.uniques.append(definition_id)
        kept = {key: value for key, value in row.items()
                if key not in {"item_id", "id", "name", "qty", "quantity", "category", "type", "definition_id",
                               "gear", "equipment", "tier", "kind", "slot", "equipment_stats"}}
        # A thing that lies in a spot has its own key and text (finds-and-old-stories.md, 4.1), before its definition's.
        out = {**kept, **made, **{key: row[key] for key in ("clue", "reads") if row.get(key)}}
        if "quantity" in row:
            out["quantity"] = out["qty"]
        if "id" in row:
            out["id"] = out["item_id"]
        if "type" in row:
            out["type"] = out["category"]
        return out

    def stacks(self, rows: Any, wearer_level: int) -> tuple[list[dict[str, Any]], dict[str, str]]:
        """Rows as instances, merged where their ids meet; and each old id's new one."""
        out: list[dict[str, Any]] = []
        renamed: dict[str, str] = {}
        for row in _l(rows):
            if not isinstance(row, Mapping):
                continue
            old = _s(row.get("item_id") or row.get("id") or row.get("name"))
            made = self.instance(row, wearer_level)
            renamed[old] = made["item_id"]
            held = next((item for item in out if item["item_id"] == made["item_id"]), None)
            if held is None:
                out.append(made)
            else:  # the same snapshot: the same thing
                held["qty"] = int(held["qty"]) + int(made["qty"])
                if "quantity" in held:
                    held["quantity"] = held["qty"]
        return out, renamed

    def worn(self, items: list[dict[str, Any]], equipment: Mapping[str, Any], renamed: Mapping[str, str]) -> dict[str, str]:
        """The equipment map with the new ids; a piece whose kind is worn elsewhere or nowhere goes into the pack, and
        a shield beside a two-handed weapon."""
        by_id = {item["item_id"]: item for item in items}
        out: dict[str, str] = {}
        for slot, old in _d(equipment).items():
            new = renamed.get(_s(old), _s(old))
            item = by_id.get(new)
            if item is None or _s(_d(item.get("gear")).get("slot")) != _s(slot):
                continue
            out[_s(slot)] = new
        weapon = by_id.get(out.get("main_hand", ""))
        if weapon is not None and "two_handed" in _l(_d(weapon.get("gear")).get("handling")):
            out.pop("off_hand", None)
        return out


def _sheet(document: dict[str, Any], items: list[dict[str, Any]], worn: Mapping[str, str]) -> None:
    """The play screen's projection of the pack and the worn gear, as the store now has them."""
    state = document.get("state")
    sheet = _d(state).get("player") if isinstance(state, dict) else None
    if not isinstance(sheet, dict):
        return
    if isinstance(sheet.get("inventory"), list):
        sheet["inventory"] = [{**{key: value for key, value in item.items() if key != "qty"}, "id": item["item_id"],
                               "quantity": int(item["qty"]), "type": item.get("category") or ""} for item in items]
    if isinstance(sheet.get("equipment"), list):
        names = {item["item_id"]: _s(item.get("name")).casefold() for item in items}
        kept = {names.get(item_id, "") for item_id in worn.values()}
        sheet["equipment"] = [row for row in sheet["equipment"]
                              if not isinstance(row, dict) or _s(row.get("name")).casefold() in kept]


def _held_rows(simulation: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Every stored row the hero, a member or the ground holds."""
    player = _d(_sections.player_state_of(simulation))
    rows = list(_l(_d(_sections.inventory_state_of(player)).get("items")))
    for companion in _l(_d(_sections.party_state_of(player)).get("companions")):
        rows.extend(_l(_d(_d(companion).get("inventory")).get("items")))
    for place_rows in _d(_d(simulation.get("world_items")).get("by_location")).values():
        rows.extend(_l(place_rows))
    return [row for row in rows if isinstance(row, Mapping)]


def _rarities_kept(world: dict[str, Any], simulation: Mapping[str, Any]) -> None:
    """A world item's rarity, where the world model dropped it and a held row of it kept it (the starting pack's rows
    carried the canon's rarity; the world model's items did not): so a unique stays one."""
    kept = {_s(row.get("item_id") or row.get("id")): _s(row.get("rarity")) for row in _held_rows(simulation)
            if _s(row.get("rarity"))}
    items = world.get("items")
    if not kept or not isinstance(items, list):
        return
    world["items"] = [{**row, "rarity": kept[_s(row.get("id"))]}
                      if isinstance(row, dict) and not _s(row.get("rarity")) and _s(row.get("id")) in kept else row
                      for row in items]


def upgrade_gear(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    world = _sections.world_model_of(simulation)
    if isinstance(world, dict):
        _rarities_kept(world, simulation)
        definitions = dict(_d(world.get("item_definitions")))
        definitions.update({key: value for key, value in {**kit_definitions(), **staple_definitions()}.items()
                            if key not in definitions})
        updated = with_definitions({**world, "item_definitions": {}})
        updated["item_definitions"] = {**{key: {**_d(value), "gear": _d(_d(value).get("gear")) or gear_items.derived(
            updated, _d(value))} for key, value in definitions.items()}}
        world.clear()
        world.update(updated)
        layer = _d(_sections.lore_layer_of(simulation))
        for entry in _d(layer.get("entries")).values():
            if isinstance(entry, dict) and entry.get("family") == "item" and isinstance(entry.get("row"), dict):
                entry["row"] = {**entry["row"], "gear": gear_items.derived(world, entry["row"])}
    upgrade = _Upgrade(simulation, world if isinstance(world, dict) else with_definitions({}))
    player = _sections.player_state_of(simulation)
    if isinstance(player, dict):
        store = _sections.inventory_state_of(player)
        if isinstance(store, dict) and isinstance(store.get("items"), list):
            items, renamed = upgrade.stacks(store["items"], upgrade.level)
            store["items"] = items
            store["equipment"] = upgrade.worn(items, _d(store.get("equipment")), renamed)
            for key in ("encumbrance_state", "capacity_weight", "total_weight", "equipment_stats"):
                store.pop(key, None)
            _sheet(document, items, store["equipment"])
        for companion in _l(_d(_sections.party_state_of(player)).get("companions")):
            held = _d(companion).get("inventory") if isinstance(companion, dict) else None
            if not isinstance(held, dict):
                continue
            items, renamed = upgrade.stacks(held.get("items"), max(1, int(companion.get("level") or upgrade.level)))
            held["items"] = items
            held["equipment"] = upgrade.worn(items, _d(held.get("equipment")), renamed)
            for key in ("equipment_stats", "encumbrance_state"):
                held.pop(key, None)
    ground = _d(_d(simulation.get("world_items")).get("by_location"))
    for place, rows in list(ground.items()):
        if isinstance(rows, list):
            ground[place] = upgrade.stacks(rows, upgrade.level)[0]
    if isinstance(player, dict) and upgrade.uniques:
        store = player.setdefault("inventory_state", {}) if isinstance(player.get("inventory_state", {}), dict) else None
        if store is not None:
            store["uniques_made"] = [*[_s(value) for value in _l(store.get("uniques_made"))],
                                     *(value for value in upgrade.uniques if value not in _l(store.get("uniques_made")))]
    return document


def upgrade_effect_amounts(document: dict[str, Any]) -> dict[str, Any]:
    """Version 32: each stored timed effect as ``kind``, ``expires_at`` and its ``amount`` when it has one (a boost's,
    gear-and-items.md section 8); nothing else changes."""
    survival = _sections.survival_of(_sections.simulation_state_of(document))
    if isinstance(survival, dict) and isinstance(survival.get("effects"), list):
        survival["effects"] = [
            {"kind": _s(row.get("kind")), "expires_at": max(0, int(row.get("expires_at") or 0)),
             **({"amount": int(row["amount"])} if isinstance(row.get("amount"), int) and row["amount"] > 0 else {})}
            for row in survival["effects"] if isinstance(row, dict) and _s(row.get("kind"))]
    return document


__all__ = ["kit_id", "upgrade_effect_amounts", "upgrade_gear"]
