"""The things a power asks for (docs/rpg/design/powers.md, section 3): its **tool**, carried and never used up; its
**supply**, used up, so many a use; or one use of a **device**, whose uses all come back at dawn. Each is named exactly,
as a kind of thing (``rules/interactions/gear.py``) or a thing of the world by its id, never by an item's name. A device
never stacks, and its row keeps its own count, whoever carries it.

A companion's tool and device may be their own or the party's; what is used up is the party's. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import DeviceUsed, ItemRemoved, StateChange
from app.apps.rpg.rules.interactions import gear, gear_items
from app.apps.rpg.rules.powers import bond, contract
from app.apps.rpg.rules.routines import clock

DAY, DAWN = 24 * 60, 6 * 60


def dawn_after(simulation: Mapping[str, Any]) -> int:
    """The minute of the campaign the next dawn comes."""
    return clock(simulation) + DAY - (clock(simulation) - DAWN) % DAY


def is_it(row: Mapping[str, Any], named: str) -> bool:
    """Whether a carried thing is what a power names: its kind, the thing of the world it was made from, or itself."""
    return bool(named) and named in {gear_items.definition_id_of(row), _s(row.get("item_id")), _s(row.get("id")),
                                     _s(_d(row.get("gear")).get("kind"))}


def called(holder: Mapping[str, Any], named: str) -> str:
    """What to call a thing a power names: the world's name for it, or its kind."""
    if named in gear.KINDS:
        return named.replace("_", " ")
    return _s(gear_items.definition(holder, named).get("name")) or named.rsplit(":", 1)[-1].replace("_", " ").replace("-", " ")


def _quantity(row: Mapping[str, Any]) -> int:
    return int(row.get("qty", row.get("quantity", 1)) or 0)


def _id(row: Mapping[str, Any]) -> str:
    return _s(row.get("item_id") or row.get("id") or row.get("name"))


def _held(simulation: Mapping[str, Any], named: str, npc_id: str = "") -> list[tuple[str, dict[str, Any]]]:
    """Every carried thing that is ``named``, with whose it is: a companion's own first ("" for the pack)."""
    from app.apps.rpg.rules.interactions.items import inventory_items
    from app.apps.rpg.rules.party.members import member

    own = [_d(row) for row in _l(_d(_d(member(simulation, npc_id) or {}).get("inventory")).get("items"))] if npc_id else []
    return [*((npc_id, row) for row in own if is_it(row, named)), *(("", row) for row in inventory_items(simulation) if is_it(row, named))]


def uses_left(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """The uses a device has left now: all of them once its dawn has come."""
    return max(0, (contract.number(row.get("device_uses")) or 0) - _gone(simulation, row))


def _gone(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    kept = _d(row.get("device"))
    return (contract.number(kept.get("gone")) or 0) if (contract.number(kept.get("back_at")) or 0) > clock(simulation) else 0


def carried(simulation: Mapping[str, Any], ability: Mapping[str, Any], npc_id: str = "") -> dict[str, Any]:
    """What a power asks for beside what of it is to hand, as its card shows it; {} for one that asks for nothing."""
    tool, (supply, count), device = contract.tool_of(ability), contract.supply_of(ability), contract.device_of(ability)
    return {**({"tool": called(simulation, tool), "has_tool": bool(_held(simulation, tool, npc_id))} if tool else {}),
            **({"supply": called(simulation, supply), "takes": count,
                "supply_left": sum(_quantity(row) for _whose, row in _held(simulation, supply))} if supply else {}),
            **({"device": called(simulation, device), "has_device": bool(_held(simulation, device, npc_id)),
                "device_left": sum(uses_left(simulation, row) for _whose, row in _held(simulation, device, npc_id))} if device else {})}


def missing(simulation: Mapping[str, Any], ability: Mapping[str, Any], npc_id: str = "") -> str:
    """The first thing a power asks for that is not to hand, in the game's words; "" when nothing is wanting."""
    unlent = bond.refusal(simulation, ability, npc_id)  # a faith's or a patron's, while the bond doesn't hold
    if unlent:
        return unlent
    has, name = carried(simulation, ability, npc_id), _s(ability.get("name"))
    if has.get("has_tool") is False:
        return f"{name} needs something you don't have: {has['tool']}."
    if "supply" in has and has["supply_left"] < has["takes"]:
        return f"{name} uses up {has['takes']} {has['supply']}; you have {has['supply_left'] or 'none'}."
    if has.get("has_device") is False:
        return f"{name} needs something you don't have: {has['device']}."
    if "device" in has and not has["device_left"]:
        return f"{name} has nothing left to draw on: the uses of your {has['device']} come back at dawn."
    return ""


def payment(simulation: Mapping[str, Any], ability: Mapping[str, Any], npc_id: str = "", *, supplies: int | None = None) -> list[StateChange]:
    """What a use of it takes of the things carried, all of it to hand (``missing``): its supply, or ``supplies`` of it,
    and one use of its device."""
    (supply, count), device, paid = contract.supply_of(ability), contract.device_of(ability), list[StateChange]()
    owed = count if supplies is None else min(count, supplies)
    for _whose, row in _held(simulation, supply) if supply else ():
        taken = min(owed, _quantity(row))
        if taken > 0:
            paid.append(ItemRemoved(item_id=_id(row), quantity=taken, definition_id=gear_items.definition_id_of(row)))
            owed -= taken
    whose, row = next(((whose, row) for whose, row in _held(simulation, device, npc_id) if uses_left(simulation, row)), ("", {})) if device else ("", {})
    if row:
        paid.append(DeviceUsed(item_id=_id(row), npc_id=whose, name=_s(row.get("name")), gone=_gone(simulation, row) + 1,
                               back_at=dawn_after(simulation)))
    return paid


def last_of_it(simulation: Mapping[str, Any], ability: Mapping[str, Any]) -> bool:
    """Whether using it would leave the party none of what it uses up."""
    has = carried(simulation, ability)
    return "supply" in has and has["supply_left"] <= has["takes"]


__all__ = ["DAWN", "DAY", "called", "carried", "dawn_after", "is_it", "last_of_it", "missing", "payment", "uses_left"]
