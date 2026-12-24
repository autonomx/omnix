"""One inventory and one purse (RQ-1.1): the sheet's copies made to agree with the simulation's store.

Version 6's upgrade and the later ones that change goods (``world_economy.py``) use it, and the upgrade turn reads the
differences it finds.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _safe_dict
from app.apps.rpg.foundation.state import access as _sections


def _copper(purse: Any) -> int | None:
    if not isinstance(purse, dict):
        return None
    try:
        return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)
    except (TypeError, ValueError):
        return None


def _quantity(item: dict[str, Any]) -> int:
    try:
        return int(item.get("quantity", item.get("qty", 1)) or 0)
    except (TypeError, ValueError):
        return 0


def merge_inventories(document: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Make the sheet's inventory and every purse agree with the simulation's store; the differences found.

    The simulation's store (``player_state.inventory_state``) wins (owner decision Q-2). The purse it keeps
    is the one the turns write and the play screen shows, ``player_state.currency``; the store's own copy
    and the sheet's follow it. Before the first turn there is no store yet and nothing is merged.
    """
    simulation = _safe_dict(_sections.simulation_state_of(document))
    player_state = _safe_dict(_sections.player_state_of(simulation))
    store = _safe_dict(_sections.inventory_state_of(player_state))
    if not isinstance(store.get("items"), list):
        return document, []
    state = _safe_dict(document.get("state"))
    sheet = _safe_dict(state.get("player"))
    diffs: list[dict[str, Any]] = []

    sheet_items = [item for item in sheet.get("inventory") or () if isinstance(item, dict)]
    by_id = {str(item.get("item_id") or item.get("id") or item.get("name") or ""): item for item in sheet_items}
    projected = []
    for item in store["items"]:
        if not isinstance(item, dict):
            continue
        key = str(item.get("item_id") or item.get("id") or item.get("name") or "")
        previous = by_id.pop(key, None)
        quantity = _quantity(item)
        if previous is None:
            diffs.append({"field": "inventory", "item": str(item.get("name") or key), "sheet": 0, "simulation": quantity})
        elif _quantity(previous) != quantity:
            diffs.append({"field": "inventory", "item": str(item.get("name") or key),
                          "sheet": _quantity(previous), "simulation": quantity})
        public = dict(previous or {})
        public.update({name: value for name, value in item.items() if name != "qty"})
        public.setdefault("id", key)
        public.setdefault("type", item.get("category"))
        public["quantity"] = quantity
        projected.append(public)
    for key, item in by_id.items():
        diffs.append({"field": "inventory", "item": str(item.get("name") or key), "sheet": _quantity(item), "simulation": 0})
    if sheet or projected:
        sheet["inventory"] = projected

    purse = player_state.get("currency") if isinstance(player_state.get("currency"), dict) else store.get("currency")
    if isinstance(purse, dict):
        for name, holder in (("simulation_store", store), ("sheet", sheet), ("simulation", player_state)):
            if _copper(holder.get("currency")) != _copper(purse):
                diffs.append({"field": "purse", "copy": name, "was": _copper(holder.get("currency")), "now": _copper(purse)})
            holder["currency"] = dict(purse)

    player_state["inventory_state"] = store
    simulation["player_state"] = player_state
    document["simulation_state"] = simulation
    if sheet:
        state["player"] = sheet
        document["state"] = state
    return document, diffs
