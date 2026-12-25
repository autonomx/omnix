"""What powers ask to have to hand, at launch (docs/rpg/design/powers.md, section 9, Q-768). A path that relies on a tool or a
device sets out with it, and the stall of the starting settlement always sells a plain one of every tool, supply and device
the world's powers name, so a lost one can be replaced.

A power names a thing of the world by its id, or a kind. For a kind it is the world's cheapest common thing of that kind; a
world that has none gets a plain one of the engine's (``kit:plain-<kind>``). Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.genesis.worlds.gear_kit import starting_pack
from app.apps.rpg.rules import permits
from app.apps.rpg.rules.economy.staples import STAPLES_KIND
from app.apps.rpg.rules.economy_figures import STALL_PREFIX
from app.apps.rpg.rules.interactions import gear, gear_items
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.powers import contract, things

PLAIN = "kit:plain-"  # a plain thing's definition id, before its kind
PLAIN_USES = 3  # what a plain device holds in a day


def _common(world: Mapping[str, Any], kind: str, *, device: bool) -> str:
    """The world's cheapest common thing of a kind, by its id among equals; "" when it has none."""
    holder, found = {"world_model": world}, []
    for item in map(_d, _l(world.get("items"))):
        row = gear_items.definition(holder, _s(item.get("id")))
        derived = _d(row.get("gear"))
        if (derived.get("kind") == kind and _s(derived.get("rarity")) in {"", "common"} and derived.get("unique") is not True
                and (not device or contract.number(row.get("device_uses")))):
            made = gear_items.instance_row(holder, row, level=1)
            found.append((int(_d(made.get("gear")).get("value") or 0), _s(row.get("id"))))
    return min(found)[1] if found else ""


def _plain(world: Mapping[str, Any], kind: str, *, device: bool) -> dict[str, Any]:
    family = gear.KINDS[kind].family
    row = {"id": f"{PLAIN}{'device-' if device else ''}{kind}", "name": f"Plain {kind.replace('_', ' ').title()}", "kind": kind,
           "type": "tool" if family == gear.TOOL else kind, "origin": "kit", **({"device_uses": PLAIN_USES} if device else {})}
    return {**row, "gear": gear_items.derived(world, row)}


def _things_of(ability: Mapping[str, Any]) -> list[tuple[str, bool, bool]]:
    """(what it names, whether that is a device, whether it is kept) for what an ability asks for."""
    rows = [(contract.tool_of(ability), False, True), (contract.device_of(ability), True, True), (contract.supply_of(ability)[0], False, False)]
    return [row for row in rows if row[0]]


def with_things(world_model: Mapping[str, Any], tree: Mapping[str, Any], *, path_id: str, known: Iterable[Mapping[str, Any]],
                pack: Iterable[Mapping[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(the world model with the starting stall selling what its powers ask for, what the hero sets out with beside ``pack``).
    The hero gets the tools and devices of their path's powers and of those they know, not the supplies."""
    world, asked = dict(world_model), dict[tuple[str, bool], str]()
    abilities = growth_tree.abilities(tree)
    for ability in abilities.values():
        for named, device, _kept in _things_of(ability):
            if (named, device) in asked:
                continue
            thing = named
            if named in gear.KINDS:
                thing = _common(world, named, device=device)
                if not thing:
                    plain = _plain(world, named, device=device)
                    thing = plain["id"]
                    world["item_definitions"] = {**_d(world.get("item_definitions")), thing: plain}
            if gear_items.definition({"world_model": world}, thing):
                asked[(named, device)] = thing
    if not asked:
        return world, []
    stall = STALL_PREFIX + permits.nearest_settlement(world, [_s(world.get("start_location_id"))], permits.open_from_start(world))
    if stall in _d(world.get("providers")):
        offers = dict(_d(world.get("offers")))
        held = {_s(_d(row).get("offer_key")) for row in _l(offers.get(stall))}
        new = [_offer(world, stall, thing) for thing in dict.fromkeys(asked.values()) if thing not in held]
        world["offers"] = {**offers, stall: [*_l(offers.get(stall)), *new]}
    theirs = [row for row in abilities.values() if path_id and _s(row.get("path_id")) == path_id]
    held_rows, given = [dict(row) for row in pack], list[dict[str, Any]]()
    for ability in [*theirs, *map(_d, known)]:
        for named, device, kept in _things_of(ability):
            if kept and (named, device) in asked and not any(
                    things.is_it(row, named) and (not device or contract.number(row.get("device_uses"))) for row in [*held_rows, *given]):
                world, made = starting_pack(world, [{"id": asked[(named, device)]}])
                given += made
    return world, given


def _offer(world: Mapping[str, Any], stall: str, thing: str) -> dict[str, Any]:
    holder = {"world_model": world}
    row = gear_items.definition(holder, thing)
    made = gear_items.instance_row(holder, row, level=1)
    return {"offer_id": f"{stall}:{thing}", "offer_key": thing, "provider_id": stall, "label": made["name"], "service_kind": STAPLES_KIND,
            "staple": True, "quality": "plain", "stock": None,
            "price": Purse.of_copper(max(1, gear_items.value_of(holder, made))).model_dump(),
            "effects": {"items_added": [{"item_id": thing, "name": made["name"], "quantity": 1, "type": made["category"],
                                         **({"device_uses": row["device_uses"]} if row.get("device_uses") else {})}]}}


__all__ = ["PLAIN", "PLAIN_USES", "with_things"]
