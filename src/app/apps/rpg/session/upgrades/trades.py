"""Version 75 (docs/rpg/design/professions.md, 10.1): the hero's trades in a running campaign.

What is above common asks from now on for a pattern and a trade. What the hero could make until now stays theirs:

- the pattern of every thing above common, not unique and makeable, that they carry or that a shop of the settlement
  they are in sells is known ``before``;
- in the trades of those things, at most three (the most things first, then the list's order), they are ``able``.

Goods of the ground that weighed nothing so far weigh from now on (8.1): each such pack row gets its snapshot anew from
its definition, so old and new units lie in one pile. Nothing is taken from a hero who is over the limit by it.

A campaign with no turn played (a new one) starts with no trade and is told nothing. The first turn after says what has
changed (``untold``). Deterministic, and it adds nothing twice.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.foundation.state.settlements import settlement_of


def upgrade_trades(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    world = _sections.world_model_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(world, dict) or not world.get("locations") or _sections.crafts_of(simulation):
        return document
    if _sections.turn_count_of(document) <= 0:  # a new game runs every upgrade: it has made nothing yet, and starts plain
        return document
    from app.apps.rpg.rules.crafts import recipes, trades

    held: dict[str, str] = {}
    for definition_id in sorted(_carried(document, simulation) | _sold_here(simulation, world)):
        if definition_id in held or not recipes.is_makeable(simulation, definition_id):
            continue
        from app.apps.rpg.rules.interactions.gear_items import definition

        row = definition(simulation, definition_id)
        trade = trades.trade_of(simulation, definition_id, row)
        if trade and trades.rank(_s(_d(row.get("gear")).get("rarity"))) > 0:
            held[definition_id] = trade
    part: dict[str, Any] = {C.UNTOLD: True}
    if held:
        day, many = trades.today(simulation), Counter(held.values())
        first = sorted(many, key=lambda trade: (-many[trade], trades.TRADES.index(trade)))[:C.TRADES_MOST]
        part = {
            C.TRADES: {trade: {"level": C.ABLE, "practice": trades.ABLE_AT} for trade in sorted(first)},
            C.PATTERNS: {one: {"how": "before", "from": "", "at": day * 1440} for one in sorted(held)},
            **part,
        }
    simulation["crafts"] = part
    _weigh(simulation)
    return document


def _weigh(simulation: dict[str, Any]) -> None:
    """The pack's trade goods that no market of the world knows, written anew from their definitions."""
    from app.apps.rpg.rules.crafts.materials import count_of, definition_of
    from app.apps.rpg.rules.economy.carrying import good_of
    from app.apps.rpg.rules.economy.market_trade import model_of
    from app.apps.rpg.rules.interactions.gear_items import definition, instance_row

    store = _sections.inventory_state_of(_d(_sections.player_state_of(simulation)))
    if not isinstance(store, dict) or not isinstance(store.get("items"), list):
        return
    traded, out = _d(model_of(simulation).get("goods")), []
    piles: dict[str, dict[str, Any]] = {}
    for row in store["items"]:
        one = definition_of(_d(row))
        if not one or one in traded or not good_of(simulation, one):
            out.append(row)
            continue
        fresh = {**_d(row), **instance_row(simulation, definition(simulation, one), quantity=count_of(_d(row)))}
        if _s(_d(row).get("act_id")):  # a stolen one keeps its own id and its marks
            fresh["item_id"] = _s(_d(row).get("item_id"))
        elif fresh["item_id"] in piles:
            piles[fresh["item_id"]]["qty"] += fresh["qty"]
            continue
        else:
            piles[fresh["item_id"]] = fresh
        fresh.pop("quantity", None)
        if "id" in fresh:
            fresh["id"] = fresh["item_id"]
        out.append(fresh)
    store["items"] = out


def _carried(document: dict[str, Any], simulation: dict[str, Any]) -> set[str]:
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    rows = _l(store.get("items")) or _l(_d(_d(document.get("state")).get("player")).get("inventory"))
    return {definition_id_of(row) for row in map(_d, rows)} - {""}


def _sold_here(simulation: dict[str, Any], world: dict[str, Any]) -> set[str]:
    """What the shops of the settlement the hero is in sell; of the place alone where it is in none."""
    from app.apps.rpg.rules.economy.offers import offered

    here = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    town = settlement_of(world, here)

    def near(place: str) -> bool:
        return bool(place) and (place == here or bool(town) and settlement_of(world, place) == town)

    providers = _d(world.get("providers"))
    return {_s(added.get("definition_id") or added.get("item_id"))
            for who, _, added in offered(world) if near(_s(_d(providers.get(who)).get("location_id")))} - {""}


__all__ = ["upgrade_trades"]
