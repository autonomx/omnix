"""The world's markets, derived from its world model (docs/rpg/design/world-economy.md, sections 5, 6, 9 and 23).

At launch and by the document's upgrade, with no model call, code reads each settlement (``staples.settlements``) and
derives what its economy is:

- **its profile:** size, wealth class (authored, else ``common``), region, households (a size's base times the
  region's ``population_index`` / 50), and its households' daily demand by group, counting only the groups its market
  can buy (in phase 2, what it makes);
- **its goods:** the world's trade goods (definitions of kind ``goods`` with a ``goods_group``), and for a group the
  world names none of, one derived good (``goods:<group>``), written into the world model's definitions;
- **its makers** (``maker:<settlement>:<definition>``): staples at 1.1 times demand (never below it, nothing can bring
  them in), a town's or a city's wares, and timber, metal and stone where a forest or a mine is in its region. In
  phase 2 a derived maker takes no inputs;
- **its retail holders** (``holder:<settlement>:<group>``), the market's stalls, each with its share of the market's
  target per definition; an authored provider whose offers name ``market_good`` deals in those too;
- **its positions** by the value each holder adds (section 6), within 0.8 of the labour pool, and its wage;
- **its other holders:** the provisions stall (owned by the settlement's treasury), the animal seller, and every
  other provider as a non-market holder keeping its offers' own stock.

The derived holders are also providers the hero trades with (``market_providers``). ``opening_book`` is the economy's
first state: households with ten days of wages, holders with their working capital, retail stock at the target, all
minted at the start, the hero's purse counted in as the ledger's base.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.sections import Purse, copper_in
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy.staples import STALL_PREFIX, is_stall, settlements

ECONOMY = "economy"  # the world model's economy profile
VERSION = 1
HOLDER_PREFIX = "holder:"
MAKER_PREFIX = "maker:"
ANIMALS_PREFIX = "animals:"
GOODS_PREFIX = "goods:"
MARKET_KIND = "market_goods"  # a market stall's offers' service kind
HIRE_KIND = "hire"

RETAIL, MAKER, STALL, SELLER = "retail", "maker", "stall", "seller"

# A derived good's plain name per group (generation gives the world's own words, section 25).
GOODS_NAMES = {"food": "Grain", "drink": "Drink", "fuel": "Fuel", "cloth": "Cloth", "metal": "Metal ingots",
               "timber": "Timber", "stone": "Stone", "tools": "Tools", "arms": "Arms", "armour": "Armour",
               "medicine": "Medicine", "luxury": "Fine goods", "livestock": "Livestock", "materials": "Materials"}
STALL_NAMES = {"food": "Food stall", "drink": "Drink stall", "fuel": "Fuel stall", "cloth": "Cloth stall",
               "metal": "Metal stall", "timber": "Timber yard", "stone": "Stone yard", "tools": "Tool stall",
               "arms": "Arms stall", "armour": "Armour stall", "medicine": "Medicine stall",
               "luxury": "Fine goods stall", "livestock": "Livestock pen", "materials": "Materials stall"}
ANIMALS_NAME = "Animal and cart seller"
CARRIERS = {"carry:pack_animal": ("Pack animal", F.PACK_ANIMAL), "carry:cart": ("Cart", F.CART)}
HIRED = "_hired"  # a hired carrier's definition: its owned one's id with this suffix, kept apart in the pack


def _int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return int(value)
    return default


def economy_of(world_model: Mapping[str, Any]) -> dict[str, Any]:
    """The world model's economy profile; {} for a campaign without one."""
    return _d(world_model.get(ECONOMY))


def _land(place: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.survival import land_of

    return land_of(place)


def _measure(simulation: Mapping[str, Any], region: str, name: str) -> int:
    """A region's causal measure (0-100), 50 where the runtime keeps none."""
    cell = _d(_d(_d(_d(simulation.get("causal_world_runtime")).get("state")).get("cells")).get(region))
    value = _d(cell.get("values")).get(name)
    return max(0, min(100, int(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) \
        else F.NORMAL_MEASURE


def _definitions(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    rows = {_s(_d(row).get("id")): _d(row) for row in _l(world_model.get("items")) if _s(_d(row).get("id"))}
    for key, row in _d(world_model.get("item_definitions")).items():
        rows.setdefault(_s(key), {**_d(row), "id": _s(key)})
    return rows


def authored_goods(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's own trade goods: definitions of kind ``goods`` naming a group, by id (derived ones excluded)."""
    out: dict[str, dict[str, Any]] = {}
    for key, row in sorted(_definitions(world_model).items()):
        group = _s(row.get("goods_group"))
        if _s(row.get("kind")) == "goods" and group in F.GROUPS and not key.startswith(GOODS_PREFIX):
            out[key] = {"group": group, "base": max(1, copper_in(row.get("price")) or F.BASE[group]),
                        "bulk": max(0, _int(row.get("bulk"), F.BULK[group])),
                        "spoils_k": max(0, min(F.K, _int(row.get("spoils_per_day"))))}
    return out


def derived_good(group: str) -> dict[str, Any]:
    return {"group": group, "base": F.BASE[group], "bulk": F.BULK[group], "spoils_k": F.SPOILS_K.get(group, 0)}


def _nearby(world_model: Mapping[str, Any], region: str, sites: tuple[str, ...]) -> bool:
    """Whether a place of one of ``sites`` is in ``region`` (the settlement's: a day's walk, as near as phase 2 reads
    it)."""
    for row in _d(world_model.get("locations")).values():
        land = _land(_d(row))
        if _s(_d(row).get("region_id")) == region and (_s(land.get("site")) in sites
                                                       or (sites == F.FOREST_SITES and land.get("setting") == "forest")):
            return True
    return False


def _split(amount: int, keys: list[str]) -> dict[str, int]:
    """``amount`` shared equally over ``keys``, the units left by rounding down one at a time in key order."""
    if not keys:
        return {}
    each, left = divmod(amount, len(keys))
    return {key: each + (1 if index < left else 0) for index, key in enumerate(sorted(keys))}


def _shelf(world_model: Mapping[str, Any], provider_id: str) -> int:
    """What a non-market seller keeps in cash to work with: its offers' worth once over (its shelf), never market
    goods, which its counts hold."""
    total = 0
    for offer in _l(_d(world_model.get("offers")).get(provider_id)):
        offer = _d(offer)
        if _s(offer.get("market_good")) or offer.get("staple") is True:
            continue
        stock = offer.get("stock")
        total += copper_in(offer.get("price")) * (max(1, _int(stock)) if isinstance(stock, int) else 1)
    return total


def _settlement_of(world_model: Mapping[str, Any], provider: Mapping[str, Any]) -> str:
    own = _s(provider.get("settlement"))
    if own:
        return own
    place = _d(_d(world_model.get("locations")).get(_s(provider.get("location_id"))))
    return _s(_land(place).get("settlement"))


def _group_of(key: str, authored: Mapping[str, Any]) -> str:
    """A trade good's group: the world's own good's, or a derived good's by its id; "" for anything else."""
    if key in authored:
        return _s(_d(authored[key]).get("group"))
    group = key.removeprefix(GOODS_PREFIX) if key.startswith(GOODS_PREFIX) else ""
    return group if group in F.GROUPS else ""


def _authored_market_goods(world_model: Mapping[str, Any], goods: Mapping[str, Any]) -> dict[str, list[str]]:
    """Each authored provider's market goods: what its offers name as ``market_good`` that is a trade good (the world's
    own, or a derived one by its id)."""
    out: dict[str, list[str]] = {}
    for provider_id, rows in sorted(_d(world_model.get("offers")).items()):
        if _is_derived(provider_id):
            continue
        named = sorted(key for key in {_s(_d(offer).get("market_good")) for offer in _l(rows)} if _group_of(key, goods))
        if named:
            out[_s(provider_id)] = named
    return out


def _margin(provider: Mapping[str, Any]) -> int:
    """An authored holder's margin (section 6: 0.05 to 0.40), in thousandths; the default where it names none."""
    value = provider.get("margin")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(50, min(400, round(float(value) * F.K)))
    return F.MARGIN_K


def is_made_seller(provider_id: str) -> bool:
    """A town's made seller (population.md): a non-market holder funded by its households (section 5)."""
    from app.apps.rpg.rules.population import is_made

    return is_made(provider_id)


def _is_derived(provider_id: str) -> bool:
    return provider_id.startswith((HOLDER_PREFIX, MAKER_PREFIX, ANIMALS_PREFIX)) or is_stall(provider_id)


def derive(world_model: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's economy profile (``world_model.economy``), derived from its world model (pure)."""
    locations = _d(world_model.get("locations"))
    prior = economy_of(world_model)
    authored = authored_goods(world_model)
    by_group: dict[str, list[str]] = {}
    for key, row in authored.items():
        by_group.setdefault(row["group"], []).append(key)
    providers = _d(world_model.get("providers"))
    market_goods_of = _authored_market_goods(world_model, authored)
    goods: dict[str, dict[str, Any]] = dict(authored)
    places: dict[str, dict[str, Any]] = {}
    holders: dict[str, dict[str, Any]] = {}
    for sid, anchor in sorted(settlements(world_model).items()):
        land = _land(_d(locations.get(sid))) if sid in locations else {}
        size = _s(land.get("size")) if _s(land.get("size")) in F.SIZES else ("town" if sid in locations else "district")
        region = _s(_d(locations.get(anchor)).get("region_id"))
        wealth = _s(_d(_d(prior.get("settlements")).get(sid)).get("class"))
        wealth = wealth if wealth in F.CLASSES else F.DEFAULT_CLASS
        population = _measure(simulation, region, "population_index")
        access = _measure(simulation, region, "resource_access")
        households = max(1, F.HOUSEHOLDS[size] * population // F.NORMAL_MEASURE)
        made: list[str] = list(F.STAPLES)
        if size in F.TOWNS:
            made += [group for group in F.TOWN_WARES if group != "luxury" or F.LUXURY_K[wealth] > 0]
        extracted = []
        if _nearby(world_model, region, F.FOREST_SITES):
            extracted.append("timber")
        if _nearby(world_model, region, F.MINE_SITES):
            extracted += ["metal", "stone"]
        made += extracted
        # The definitions of each group made here: the world's own, else the derived good.
        defs: dict[str, list[str]] = {}
        for group in made:
            defs[group] = sorted(by_group.get(group) or [f"{GOODS_PREFIX}{group}"])
            for key in defs[group]:
                goods.setdefault(key, derived_good(group))
        # Authored providers here dealing in goods this market doesn't make: the market buys those too.
        dealers = {provider_id: named for provider_id, named in market_goods_of.items()
                   if _settlement_of(world_model, _d(providers.get(provider_id))) == sid}
        for named in dealers.values():
            for key in named:
                group = _group_of(key, authored)
                goods.setdefault(key, authored.get(key) or derived_good(group))
                if key not in defs.setdefault(group, []):
                    defs[group] = sorted([*defs[group], key])
        demand: dict[str, int] = {}
        for group in defs:
            per = F.LUXURY_K[wealth] if group == "luxury" else F.DEMAND_K.get(group, 0)
            if per:
                demand[group] = households * per
        accept = {group: sorted(keys) for group, keys in sorted(defs.items())}
        share_k: dict[str, int] = {}  # each definition's share of local daily demand, in thousandths of a unit
        for group, keys in accept.items():
            share_k.update(_split(demand.get(group, 0), keys))
        output_k: dict[str, int] = {}
        for group in made:
            want = demand.get(group, 0)
            if group in F.STAPLES:
                out = max(want * F.STAPLE_FLOOR_K // F.K, want * F.SELF_SUFFICIENCY_K * access // (F.K * F.NORMAL_MEASURE))
            elif group in F.TOWN_WARES:
                out = want * F.SELF_SUFFICIENCY_K * access // (F.K * F.NORMAL_MEASURE)
            else:
                out = F.EXTRACTED[size] * F.K * access // F.NORMAL_MEASURE
            made_here = [key for key in accept[group] if key in (by_group.get(group) or [f"{GOODS_PREFIX}{group}"])]
            output_k.update(_split(out, made_here))
        targets = {key: max(1, F.BUFFER_DAYS * (share_k.get(key) or output_k.get(key, 0)) // F.K)
                   for keys in accept.values() for key in keys}
        capacity = {group: max(F.STORAGE_FLOOR[size], F.STORAGE_TARGETS * sum(targets[key] for key in keys))
                    for group, keys in accept.items()}
        basket = sum(F.DEMAND_K.get(group, F.LUXURY_K[wealth] if group == "luxury" else 0)
                     * sum(goods[key]["base"] for key in accept[group]) // len(accept[group])
                     for group in demand)  # a household's day at base prices, in thousandths
        wage_k = max(1, basket * F.WAGE_K[wealth] // F.K)
        retail: dict[str, list[str]] = {f"{HOLDER_PREFIX}{sid}:{group}": list(keys) for group, keys in accept.items()
                                        if any(key in output_k for key in keys)}
        for provider_id, named in dealers.items():
            retail[provider_id] = list(named)
        shares: dict[str, dict[str, int]] = {holder: {} for holder in retail}
        for key, target in targets.items():
            dealing = sorted(holder for holder, keys in retail.items() if key in keys)
            for holder, part in _split(target, dealing).items():
                shares[holder][key] = part
        settled: dict[str, dict[str, Any]] = {}
        for holder, keys in sorted(retail.items()):
            rate = _margin(_d(providers.get(holder))) if holder in dealers else F.MARGIN_K
            spread = sum(share_k.get(key, 0) * shares[holder].get(key, 0) // max(1, targets[key])
                         * goods[key]["base"] * (F.K + rate - F.WHOLESALE_K) // F.K for key in keys)
            settled[holder] = {"kind": RETAIL, "settlement": sid, "owner": _book.households_of(sid),
                               "deals": sorted(keys), "share": dict(sorted(shares[holder].items())),
                               "margin_k": rate, "positions": spread * F.WAGE_SHARE_K // (F.K * wage_k)}
        for key, out in sorted(output_k.items()):
            sellable = min(out, share_k.get(key, 0))
            added = sellable * goods[key]["base"] * F.WHOLESALE_K // F.K
            settled[f"{MAKER_PREFIX}{sid}:{key}"] = {
                "kind": MAKER, "settlement": sid, "owner": _book.households_of(sid), "makes": key, "output_k": out,
                "inputs": {}, "positions": added * F.WAGE_SHARE_K // (F.K * wage_k),
                "staple": goods[key]["group"] in F.STAPLES}
        _within_pool(settled, households)
        for holder, row in settled.items():
            stock_worth = sum(part * goods[key]["base"] * F.WHOLESALE_K for key, part in _d(row.get("share")).items())
            row["working"] = (F.half_up(F.WORKING_DAYS * row["positions"] * wage_k, F.K) + F.half_up(stock_worth, F.K)
                              + (_shelf(world_model, holder) if holder in dealers else 0))
            row.pop("staple", None)
            holders[holder] = row
        holders[f"{STALL_PREFIX}{sid}"] = {"kind": STALL, "settlement": sid, "owner": _book.treasury_of(sid),
                                           "positions": 0, "working": 0}
        places[sid] = {"size": size, "class": wealth, "region": region, "anchor": anchor, "households": households,
                       "demand_k": dict(sorted(demand.items())), "accept": accept,
                       "shares_k": dict(sorted(share_k.items())),
                       "targets": dict(sorted(targets.items())), "capacity": dict(sorted(capacity.items())),
                       "wage_k": wage_k}
    for provider_id, provider in sorted(providers.items()):
        provider_id = _s(provider_id)
        if provider_id in holders or _is_derived(provider_id) or is_made_seller(provider_id):
            continue  # a made seller is opened from its households, keeping its profile in its record
        sid = _settlement_of(world_model, _d(provider))
        holders[provider_id] = {"kind": SELLER, "settlement": sid,
                                "owner": _book.households_of(sid) if sid in places else "", "positions": 0,
                                "working": _shelf(world_model, provider_id)}
    for sid in sorted(places):
        if places[sid]["size"] != "hamlet":
            holders[f"{ANIMALS_PREFIX}{sid}"] = {"kind": SELLER, "settlement": sid,
                                                 "owner": _book.households_of(sid), "positions": 0,
                                                 "working": sum(row["price"] for _, row in CARRIERS.values())}
    return {"version": VERSION, "goods": dict(sorted(goods.items())), "settlements": places,
            "holders": dict(sorted(holders.items()))}


def _within_pool(settled: dict[str, dict[str, Any]], households: int) -> None:
    """The labour invariant (section 6): the positions a market's derived holders need are at most 0.8 of its pool.
    Over it, every holder but the staple makers gives up positions in proportion (and a maker its output with them),
    rounded down; the staples' floor wins over the ceiling."""
    ceiling = households * F.LABOUR_CEILING_K // F.K
    total = sum(row["positions"] for row in settled.values())
    if total <= ceiling:
        return
    kept = sum(row["positions"] for row in settled.values() if row.get("staple"))
    others = total - kept
    room = max(0, ceiling - kept)
    for row in settled.values():
        if row.get("staple") or not others:
            continue
        before = row["positions"]
        row["positions"] = before * room // others
        if row["kind"] == MAKER and before:
            row["output_k"] = row["output_k"] * row["positions"] // before


def goods_definitions(world_model: Mapping[str, Any], model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The derived goods as the world model's definitions (kind ``goods``, gear-and-items.md section 24)."""
    from app.apps.rpg.rules.interactions.gear_items import derived

    rows: dict[str, dict[str, Any]] = {}
    for key, good in _d(model.get("goods")).items():
        if not key.startswith(GOODS_PREFIX):
            continue
        row = {"id": key, "name": GOODS_NAMES[good["group"]], "type": "goods", "kind": "goods",
               "goods_group": good["group"], "price": Purse.of_copper(good["base"]).model_dump(),
               "bulk": good["bulk"], "origin": "economy",
               **({"spoils_per_day": good["spoils_k"]} if good["spoils_k"] else {})}
        rows[key] = {**row, "gear": derived(world_model, row)}
    return rows


def market_providers(world_model: Mapping[str, Any], model: Mapping[str, Any]
                     ) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """The derived holders the hero trades with, as providers and their offers: each market stall (always there,
    anywhere in its settlement, like the provisions stall), and each animal seller."""
    definitions = _definitions(world_model)
    places = _d(model.get("settlements"))
    providers: dict[str, dict[str, Any]] = {}
    offers: dict[str, list[dict[str, Any]]] = {}
    for holder, row in _d(model.get("holders")).items():
        sid = _s(row.get("settlement"))
        anchor = _s(_d(places.get(sid)).get("anchor"))
        if holder.startswith(HOLDER_PREFIX):
            group = holder.rsplit(":", 1)[-1]
            providers[holder] = {"provider_id": holder, "provider_name": STALL_NAMES.get(group, "Market stall"),
                                 "location_id": anchor, "settlement": sid, "always_present": True,
                                 "service_kinds": [MARKET_KIND]}
            offers[holder] = [_market_offer(holder, key, definitions, model) for key in _l(row.get("deals"))]
        elif holder.startswith(ANIMALS_PREFIX):
            providers[holder] = {"provider_id": holder, "provider_name": ANIMALS_NAME, "location_id": anchor,
                                 "settlement": sid, "always_present": True, "service_kinds": ["shop_goods", HIRE_KIND],
                                 "buys": {"item_types": ["mount"], "price_fraction": 0.5}}
            offers[holder] = _animal_offers(holder)
    return providers, offers


def _market_offer(holder: str, key: str, definitions: Mapping[str, Any], model: Mapping[str, Any]) -> dict[str, Any]:
    good = _d(_d(model.get("goods")).get(key))
    name = _s(_d(definitions.get(key)).get("name")) or GOODS_NAMES.get(_s(good.get("group")), key)
    return {"offer_id": f"{holder}:{key}", "offer_key": key, "provider_id": holder, "label": name,
            "service_kind": MARKET_KIND, "market_good": key, "price": Purse.of_copper(_int(good.get("base"), 1)).model_dump(),
            "stock": None, "effects": {"items_added": [{"item_id": key, "name": name, "quantity": 1, "type": "goods"}]}}


def carrier_definitions() -> dict[str, dict[str, Any]]:
    """A pack animal and a cart (section 20): the hero's, never market goods, carrying trade goods' bulk."""
    rows: dict[str, dict[str, Any]] = {}
    for key, (name, row) in CARRIERS.items():
        rows[key] = {"id": key, "name": name, "type": "mount", "kind": "curio", "origin": "economy",
                     "carries": row["carries"], "upkeep": row["upkeep"],
                     "price": Purse.of_copper(row["price"]).model_dump()}
        rows[f"{key}{HIRED}"] = {"id": f"{key}{HIRED}", "name": f"Hired {name.casefold()}", "type": "mount",
                                 "kind": "curio", "origin": "economy", "carries": row["carries"]}
    return rows


def _animal_offers(holder: str) -> list[dict[str, Any]]:
    rows = []
    for key, (name, row) in CARRIERS.items():
        slug = key.split(":", 1)[1]
        added = {"item_id": key, "name": name, "quantity": 1, "type": "mount", "carries": row["carries"],
                 "upkeep": row["upkeep"]}
        rows.append({"offer_id": f"{holder}:{slug}", "offer_key": slug, "provider_id": holder, "label": name,
                     "service_kind": "shop_goods", "price": Purse.of_copper(row["price"]).model_dump(), "stock": 2,
                     "restock_per_day": 1, "effects": {"items_added": [added]}})
        rows.append({"offer_id": f"{holder}:hire_{slug}", "offer_key": f"hire_{slug}", "provider_id": holder,
                     "label": f"{name}, hired for a day", "service_kind": HIRE_KIND,
                     "price": Purse.of_copper(row["hire"]).model_dump(), "stock": None,
                     "effects": {"items_added": [{**added, "item_id": f"{key}{HIRED}",
                                                  "name": f"Hired {name.casefold()}"}]}})
    return rows


def opening_book(world_model: Mapping[str, Any], model: Mapping[str, Any], *, purse: int, day: int,
                 stock: Mapping[str, int] | None = None) -> dict[str, Any]:
    """The economy's first state (sections 9 and 23): every account's starting cash and every retail holder's stock
    at its share of the target, minted at the start; the hero's purse the ledger's base. A made seller (``pop:``)
    is opened from its households instead (``opening_for``). ``stock`` is what an authored market
    offer has left, by offer id, which its holder starts with in place of its share."""
    places = _d(model.get("settlements"))
    holders: dict[str, dict[str, Any]] = {}
    households: dict[str, dict[str, Any]] = {}
    treasuries: dict[str, dict[str, Any]] = {}
    started = 0
    for sid, place in sorted(places.items()):
        bill = sum(_int(row.get("positions")) for row in _d(model.get("holders")).values()
                   if _s(row.get("settlement")) == sid) * _int(place.get("wage_k"))
        cash = F.half_up(F.HOUSEHOLD_START_DAYS * bill, F.K)
        households[_book.households_of(sid)] = {_book.CASH: cash}
        treasuries[_book.treasury_of(sid)] = {_book.CASH: 0}  # phase 2: no positions, so 30 days of none
        started += cash
    left = dict(stock or {})
    for holder, row in sorted(_d(model.get("holders")).items()):
        cash = _int(row.get("working"))
        record: dict[str, Any] = {_book.CASH: cash}
        if row.get("kind") == RETAIL:
            sid = _s(row.get("settlement"))
            counts = {key: _int(left.get(f"{holder}:{key}"), part) if f"{holder}:{key}" in left else part
                      for key, part in sorted(_d(row.get("share")).items())}
            record[_book.COUNTS] = {sid: counts}
        holders[holder] = record
        started += cash
    return {_book.LAST_DAY: day, _book.HOLDERS: holders, _book.HOUSEHOLDS: households, _book.TREASURIES: treasuries,
            _book.COUNTERS: {}, _book.LEDGER: {_book.BASE: purse, _book.MINTED: {"start": started} if started else {},
                                                _book.SUNK: {}, _book.IN: 0, _book.OUT: 0, _book.MOVED: {},
                                                _book.DAYS: []},
            _book.NOTABLE: []}


def opening_for(world_model: Mapping[str, Any], book: Mapping[str, Any], holder: str, provider: Mapping[str, Any]
                ) -> tuple[dict[str, Any], str, int]:
    """A made or invented seller's profile, the households that fund it and how much (section 5): its shelf's worth,
    at most 2% of its households' cash."""
    sid = _settlement_of(world_model, provider)
    funder = _book.households_of(sid)
    have = _book.cash_of(book, funder) if _book.part_of(book, funder) else 0
    amount = min(_shelf(world_model, holder), have * F.SELLER_FUNDING_K // F.K)
    profile = {"kind": SELLER, "settlement": sid, "owner": funder if have or _book.part_of(book, funder) else "",
               "positions": 0, "working": _shelf(world_model, holder)}
    return profile, (funder if amount else ""), amount


def founded(world_model: Mapping[str, Any], simulation: Mapping[str, Any], *, day: int, purse: int,
            stock: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """The world model with its economy (its profile, the derived goods' and carriers' definitions, the market stalls
    and animal sellers as providers, made afresh) and the economy's first state, for a launch or the upgrade (Q-237).
    Pure and deterministic: the same document gives the same economy. ``stock`` is the campaign's offer stock
    (``trade.stock``): an authored market offer's left count is folded into its holder's. Made sellers are opened from
    their households."""
    from app.apps.rpg.rules.interactions.gear_items import derived

    world = dict(world_model)
    world["providers"] = {key: value for key, value in _d(world.get("providers")).items()
                          if not str(key).startswith((HOLDER_PREFIX, ANIMALS_PREFIX))}
    world["offers"] = {key: value for key, value in _d(world.get("offers")).items()
                       if not str(key).startswith((HOLDER_PREFIX, ANIMALS_PREFIX))}
    model = derive(world, simulation)
    world[ECONOMY] = model
    definitions = dict(_d(world.get("item_definitions")))
    definitions.update(goods_definitions(world, model))
    for key, row in carrier_definitions().items():
        definitions[key] = {**row, "gear": derived(world, row)}
    world["item_definitions"] = definitions
    providers, offers = market_providers(world, model)
    world["providers"] = {**world["providers"], **providers}
    world["offers"] = {**world["offers"], **offers}
    left = {}
    for offer_id, kept in _d(stock).items():
        if isinstance(kept, Mapping) and isinstance(kept.get("remaining"), int):
            left[str(offer_id)] = int(kept["remaining"])
        elif isinstance(kept, int) and not isinstance(kept, bool):
            left[str(offer_id)] = kept
    by_offer = {f"{provider_id}:{_s(_d(offer).get('market_good'))}": _s(_d(offer).get("offer_id"))
                for provider_id, rows in _d(world.get("offers")).items() for offer in _l(rows)
                if _s(_d(offer).get("market_good"))}
    folded = {key: left[offer_id] for key, offer_id in by_offer.items() if offer_id in left}
    book = opening_book(world, model, purse=purse, day=day, stock=folded)
    for provider_id, provider in sorted(_d(world.get("providers")).items()):
        if is_made_seller(str(provider_id)):
            book = open_seller(world, book, str(provider_id), _d(provider))
    return world, book


def open_seller(world_model: Mapping[str, Any], book: Mapping[str, Any], holder: str, provider: Mapping[str, Any]
                ) -> dict[str, Any]:
    """``book`` with a made seller's account opened and funded from its households (as ``HolderOpened`` does)."""
    if _book.part_of(book, holder):
        return dict(book)
    profile, funder, amount = opening_for(world_model, book, holder, provider)
    out = _book.with_record(book, _book.HOLDERS, holder, {"profile": profile, _book.CASH: 0})
    return _book.transfer(out, funder, holder, amount) if amount else out


__all__ = ["ANIMALS_PREFIX", "CARRIERS", "HIRED", "ECONOMY", "GOODS_NAMES", "GOODS_PREFIX", "HIRE_KIND", "HOLDER_PREFIX",
           "MAKER", "MAKER_PREFIX", "MARKET_KIND", "RETAIL", "SELLER", "STALL", "VERSION", "authored_goods",
           "carrier_definitions", "derive", "derived_good", "economy_of", "founded", "goods_definitions",
           "is_made_seller", "market_providers", "open_seller",
           "opening_book", "opening_for"]
