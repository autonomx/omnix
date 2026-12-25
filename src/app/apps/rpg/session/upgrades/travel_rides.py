"""Version 49, rides (docs/rpg/design/travel-modes.md, sections 3, 9, 14 and 15): a running campaign's rides.

- **Its travel definitions resolved** into the world model (``travel``): its world's era kit's rides (no bundle names
  rides yet) with their money in copper at the world's meal, plus today's two carriers, ``pack_animal`` and ``cart``,
  with their figures in copper as they were (``rides.resolved(legacy=True)``).
- **One row per ride**: today's pack animal and cart rows (hired or owned) become ``carry:<ride>:<n>`` rows, with the
  party; a row of quantity above 1 splits into one row each, numbered from 1. ``passage.next_ride_number`` is one past
  the rows made.
- **Its ride sellers re-derived** as markets derive them (``markets.derive``): the animal sellers' offers and the new
  vehicle sellers', their definitions; a seller the book does not hold yet is opened through the mint
  (``mint:ride_sellers``) with its working figure, so the book stays balanced.

- **Its lines** (section 10): a shipped world's lines (``world-bundles/*/play-sections.json`` and the starter's canon),
  each kept only when the campaign's world has its home, its stops and every road of its legs; their holders opened
  through the mint (``mint:lines``, ``markets.open_lines``).

Deterministic and idempotent: a document whose world model has ``travel`` is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book

RIDE_SELLERS_MINT = f"{_book.MINT}ride_sellers"


def _quantity(row: dict[str, Any]) -> int:
    for key in ("qty", "quantity"):
        value = row.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return max(1, value)
    return 1


def split_rows(items: list[Any], number: int) -> tuple[list[Any], int]:
    """The pack's rows with every legacy carrier row turned into rides, a row each, numbered from ``number``; the
    next number."""
    from app.apps.rpg.rules.rides import HIRED, LEGACY, RIDE_PREFIX, WITH_PARTY

    out: list[Any] = []
    for row in items:
        if not isinstance(row, dict):
            out.append(row)
            continue
        definition = _s(row.get("definition_id")) or _s(row.get("item_id"))
        ride = definition.removesuffix(HIRED).removeprefix(RIDE_PREFIX)
        if not definition.startswith(RIDE_PREFIX) or ride not in LEGACY:
            out.append(row)
            continue
        for _ in range(_quantity(row)):
            made = {key: value for key, value in row.items() if key not in ("qty", "quantity")}
            made.update({"item_id": f"{definition}:{number}", "definition_id": definition, "qty": 1, "ride": ride,
                         "place": WITH_PARTY})
            out.append(made)
            number += 1
    return out, number


def _sellers(world: dict[str, Any], simulation: dict[str, Any], genre: str) -> dict[str, Any]:
    """The world model with its ride sellers' holders, providers, offers and definitions derived afresh."""
    from app.apps.rpg.rules.economy.markets import (
        ECONOMY, TANK_FUEL, TANK_KIND, carrier_definitions, derive, market_providers, permit_definitions,
        tank_fuel_offers,
    )
    from app.apps.rpg.rules.economy_figures import ANIMALS_PREFIX, HOLDER_PREFIX, PERMITS_PREFIX, VEHICLES_PREFIX
    from app.apps.rpg.rules.interactions.gear_items import derived

    if not isinstance(world.get(ECONOMY), dict):
        return world
    prefixes = (ANIMALS_PREFIX, VEHICLES_PREFIX, PERMITS_PREFIX)
    fresh = derive(world, simulation, genre)
    model = dict(_d(world.get(ECONOMY)))
    holders = {key: value for key, value in _d(model.get("holders")).items() if not str(key).startswith(prefixes)}
    holders.update({key: value for key, value in _d(fresh.get("holders")).items() if str(key).startswith(prefixes)})
    model["holders"] = dict(sorted(holders.items()))
    out = {**world, ECONOMY: model}
    providers, offers = market_providers(out, model)
    out["providers"] = {**{key: value for key, value in _d(world.get("providers")).items()
                           if not str(key).startswith(prefixes)},
                        **{key: value for key, value in providers.items() if str(key).startswith(prefixes)}}
    out["offers"] = {**{key: value for key, value in _d(world.get("offers")).items()
                        if not str(key).startswith(prefixes)},
                     **{key: value for key, value in offers.items() if str(key).startswith(prefixes)}}
    for holder, rows in list(out["offers"].items()):  # tank fuel at each fuel stall, by its supply (section 15)
        if str(holder).startswith(HOLDER_PREFIX) and str(holder).endswith(":fuel"):
            kept = [row for row in _l(rows) if _s(_d(row).get("offer_key")) not in (TANK_KIND, f"{TANK_FUEL}_can")]
            out["offers"][holder] = [*kept, *tank_fuel_offers(out, str(holder),
                                                              _s(_d(_d(model.get("holders")).get(holder))
                                                                 .get("settlement")))]
    definitions = dict(_d(world.get("item_definitions")))
    for key, row in [*carrier_definitions(out).items(), *permit_definitions(out).items()]:
        definitions[key] = {**row, "gear": derived(out, row)}
    out["item_definitions"] = definitions
    return out


def _opened(book: dict[str, Any], world: dict[str, Any]) -> dict[str, Any]:
    """The book with every ride seller it does not hold yet opened through the mint with its working figure."""
    from app.apps.rpg.rules.economy.markets import ECONOMY
    from app.apps.rpg.rules.economy_figures import ANIMALS_PREFIX, PERMITS_PREFIX, VEHICLES_PREFIX

    for holder, row in sorted(_d(_d(world.get(ECONOMY)).get("holders")).items()):
        if (not str(holder).startswith((ANIMALS_PREFIX, VEHICLES_PREFIX, PERMITS_PREFIX))
                or _book.part_of(book, str(holder))):
            continue
        book = _book.with_record(book, _book.HOLDERS, str(holder), {_book.CASH: 0})
        working = int(_d(row).get("working") or 0)
        if working > 0:
            book = _book.transfer(book, RIDE_SELLERS_MINT, str(holder), working)
    return book


# The shipped worlds whose lines are in their play sections; the starter's are in its canon.
_PLAY_SECTION_BUNDLES = ("aurelia-echoes-beyond-the-gate", "vesper-9-city-of-borrowed-minds")


def _bundle_lines() -> list[dict[str, Any]]:
    import json

    from app.apps.rpg.genesis.worlds.builtin_worlds import BUNDLES_DIR, STARTER, world_source
    from app.runtime.paths import resources_root

    canon = _d(_d(world_source(STARTER).get("revision")).get("canon"))
    rows = [_d(row) for row in _l(_d(canon.get("travel")).get("lines"))]
    for bundle in _PLAY_SECTION_BUNDLES:
        path = resources_root().joinpath(*BUNDLES_DIR, bundle, "play-sections.json")
        if path.is_file():
            rows += [_d(row) for row in _l(_d(_d(json.loads(path.read_text(encoding="utf-8"))).get("travel")).get("lines"))]
    return rows


def lines_for(world: dict[str, Any]) -> list[dict[str, Any]]:
    """The shipped worlds' lines this campaign's world can carry: its home and stops are the world's places, every
    road of its legs the world's."""
    from app.apps.rpg.rules.lines import routes_of

    places, routes = _d(world.get("locations")), routes_of(world)
    kept = []
    for line in _bundle_lines():
        legs = [route for leg in _l(line.get("legs")) for route in (_l(_d(leg).get("routes")) if isinstance(leg, dict)
                                                                     else _l(leg))]
        if (_s(line.get("home")) in places and all(_s(stop) in places for stop in _l(line.get("stops")))
                and all(_s(route) in routes for route in legs)):
            kept.append(line)
    return kept


def upgrade_rides(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.rides import resolved

    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    world = _sections.world_model_of(simulation)
    if not isinstance(world, dict) or not world or isinstance(world.get("travel"), dict):
        return document
    genre = _s(_d(document.get("setup_payload")).get("genre"))
    source = {key: world.get(key) for key in ("period", "time_period", "setting_period", "setting") if key in world}
    world = {**world, "travel": resolved({**source, "genre": genre, "travel": {"lines": lines_for(world)}}, world,
                                         legacy=True)}
    if world.get("locations"):
        world = _sellers(world, simulation, genre)
    simulation["world_model"] = world
    book = _sections.world_economy_of(simulation)
    if isinstance(book, dict) and book:
        from app.apps.rpg.rules.economy.markets import open_lines

        simulation["world_economy"] = open_lines(world, _opened(book, world))
    player = _sections.player_state_of(simulation)
    inventory = _sections.inventory_state_of(player) if isinstance(player, dict) else None
    passage = _d(_sections.passage_of(simulation))
    number = max(1, int(passage.get("next_ride_number") or 1))
    if isinstance(inventory, dict) and isinstance(inventory.get("items"), list):
        inventory["items"], number = split_rows(_l(inventory.get("items")), number)
    simulation["passage"] = {**passage, "next_ride_number": number}
    return document


__all__ = ["RIDE_SELLERS_MINT", "split_rows", "upgrade_rides"]
