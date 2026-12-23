"""The world's markets, derived from its world model (docs/rpg/design/world-economy.md, sections 5, 6, 9 and 23).

At launch and by the document's upgrade, with no model call, code reads each settlement (``staples.settlements``) and
derives what its economy is:

- **its profile:** size, wealth class and the wares it makes (authored, else ``common`` and all its size makes),
  region, households (a size's base times the region's ``population_index`` / 50), and its households' daily demand by
  group, counting only the groups its market can buy (what it makes, and what its routes bring);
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

import hashlib
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.sections import Purse, copper_in
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import laws as _laws
from app.apps.rpg.rules.economy import routes as _routes
from app.apps.rpg.rules.economy.staples import STALL_PREFIX, is_stall, settlements
from app.apps.rpg.rules.health.supplies import supply_definitions, supply_offers

ECONOMY = "economy"  # the world model's economy profile
VERSION = 1
WORLD_SEASONAL = "economy_seasonal"  # the world model's authored seasonal groups (section 11)
WORLD_FAIRS = "economy_fairs"  # and its fairs
WORLD_SETTLEMENTS = "economy_settlements"  # and what its settlements are to its trade: class, wares made (section 25)
HOLDER_PREFIX = "holder:"
MAKER_PREFIX = "maker:"
ANIMALS_PREFIX = "animals:"
GOODS_PREFIX = "goods:"
MARKET_KIND = "market_goods"  # a market stall's offers' service kind
HIRE_KIND = "hire"

RETAIL, MAKER, STALL, SELLER = "retail", "maker", "stall", "seller"

# A derived good's plain name per group (generation gives the world's own words, section 25).
# A trade good's name never reads as something served or used on the spot: "buy a drink" in an inn is the inn's drink,
# not a cask from the market (the production golden's turn bought the cask).
GOODS_NAMES = {"food": "Grain", "drink": "Cask of drink", "fuel": "Fuel", "cloth": "Cloth", "metal": "Metal ingots",
               "timber": "Timber", "stone": "Stone", "tools": "Tools", "arms": "Arms", "armour": "Armour",
               "medicine": "Crate of medicine", "luxury": "Fine goods", "livestock": "Livestock", "materials": "Materials"}
STALL_NAMES = {"food": "Food stall", "drink": "Drink stall", "fuel": "Fuel stall", "cloth": "Cloth stall",
               "metal": "Metal stall", "timber": "Timber yard", "stone": "Stone yard", "tools": "Tool stall",
               "arms": "Arms stall", "armour": "Armour stall", "medicine": "Medicine stall",
               "luxury": "Fine goods stall", "livestock": "Livestock pen", "materials": "Materials stall"}
ANIMALS_NAME = "Animal and cart seller"
VEHICLES_PREFIX = "vehicles:"  # a settlement's seller of rides that are not animals (travel-modes.md, section 15)
VEHICLES_NAME = "Vehicle dealer"
PERMITS_PREFIX = "permits:"  # a settlement's permit office: the permits sold there (travel-modes.md, phase 3)
PERMITS_NAME = "Permit office"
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
    return (provider_id.startswith((HOLDER_PREFIX, MAKER_PREFIX, ANIMALS_PREFIX, VEHICLES_PREFIX, PERMITS_PREFIX))
            or is_stall(provider_id))


def ride_catalogue(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The rides the campaign's sellers offer (travel-modes.md, sections 3 and 15): its resolved definitions, else
    (a world model resolved before rides) today's two carriers."""
    from app.apps.rpg.rules.rides import LEGACY

    rides = _d(_d(world_model.get("travel")).get("rides"))
    return {key: _d(row) for key, row in rides.items()} if rides else {key: dict(row) for key, row in LEGACY.items()}


def _sold_by(world_model: Mapping[str, Any], seller: str) -> list[dict[str, Any]]:
    return [row for _, row in sorted(ride_catalogue(world_model).items()) if _s(row.get("seller")) == seller]


def _offices(world_model: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The settlements with a permit office, each with the road permits it sells: those that sell any, and those that sell
    a watch's licences (powers.md, section 9), which are offered only while their law is in force."""
    from app.apps.rpg.rules.crime import licences

    found = _permits_by_settlement(world_model)
    return {**{sid: [] for sid in licences.offices(world_model)}, **found}


def _permits_by_settlement(world_model: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The world's resolved permits by the settlement that sells them (``permits.resolved``)."""
    found: dict[str, list[dict[str, Any]]] = {}
    for row in _l(_d(world_model.get("travel")).get("permits")):
        if _s(_d(row).get("id")) and _s(_d(row).get("sold_in")):
            found.setdefault(_s(_d(row).get("sold_in")), []).append(_d(row))
    return found


def derive(world_model: Mapping[str, Any], simulation: Mapping[str, Any], genre: str = "") -> dict[str, Any]:
    """The world's economy profile (``world_model.economy``), derived from its world model (pure); ``genre``, the
    campaign's, for its seasons' default (section 11)."""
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
    basics = _basics(world_model, simulation, prior)
    routes = _routes.derive(world_model, basics)
    near = {sid: _routes.neighbours(routes, sid) for sid in basics}
    outputs = _outputs(basics, near)
    laws = _laws.derive(world_model, basics)
    lawbook = {"laws": laws, "settlements": basics}  # the laws read against the places as they are derived
    for sid, first in basics.items():
        anchor, size, wealth, region = first["anchor"], first["size"], first["class"], first["region"]
        households, made = first["households"], list(first["made"])
        # Groups its neighbours make and its households use come by caravan (section 10).
        received = sorted({group for other in near[sid] for group in basics[other]["made"]
                           if group not in made and _per(group, wealth)})
        defs: dict[str, list[str]] = {}
        for group in [*made, *received]:
            defs[group] = sorted(by_group.get(group) or [f"{GOODS_PREFIX}{group}"])
            for key in defs[group]:
                goods.setdefault(key, derived_good(group))
        # What it receives, its households buy only as far as what it sends pays for (its trade balances).
        paid_k = _affordable(basics, near, outputs, sid, received, {group: _base_of(goods, keys)
                                                                    for group, keys in defs.items()})
        for group in received:
            if _per(group, wealth) * paid_k // F.K <= 0:
                defs.pop(group)
        received = [group for group in received if group in defs]

        def use(group: str) -> int:
            return _per(group, wealth) * (paid_k if group in received else F.K) // F.K
        # Authored providers here dealing in goods this market doesn't make: the market buys those too.
        dealers = {provider_id: named for provider_id, named in market_goods_of.items()
                   if _settlement_of(world_model, _d(providers.get(provider_id))) == sid}
        for named in dealers.values():
            for key in named:
                group = _group_of(key, authored)
                goods.setdefault(key, authored.get(key) or derived_good(group))
                if key not in defs.setdefault(group, []):
                    defs[group] = sorted([*defs[group], key])
        for group in list(defs):  # what is banned here is not traded here (section 12)
            defs[group] = [key for key in defs[group] if not _laws.is_banned(lawbook, sid, group, key)]
            if not defs[group]:
                defs.pop(group)
        made = [group for group in made if group in defs]
        received = [group for group in received if group in defs]
        demand = {group: households * use(group) for group in defs if use(group)}
        accept = {group: sorted(keys) for group, keys in sorted(defs.items())}
        share_k: dict[str, int] = {}  # each definition's share of local daily demand, in thousandths of a unit
        for group, keys in accept.items():
            share_k.update(_split(demand.get(group, 0), keys))
        output_k: dict[str, int] = {}
        for group in made:
            made_here = [key for key in accept[group] if key in (by_group.get(group) or [f"{GOODS_PREFIX}{group}"])]
            output_k.update(_split(outputs[sid][group], made_here))
        targets = {key: max(1, F.BUFFER_DAYS * (share_k.get(key) or output_k.get(key, 0)) // F.K)
                   for keys in accept.values() for key in keys}
        capacity = {group: max(F.STORAGE_FLOOR[size], F.STORAGE_TARGETS * sum(targets[key] for key in keys))
                    for group, keys in accept.items()}
        basket = sum(use(group) * sum(goods[key]["base"] for key in accept[group]) // len(accept[group])
                     for group in demand)  # a household's day at base prices, in thousandths
        wage_k = max(1, basket * F.WAGE_K[wealth] // F.K)
        retail: dict[str, list[str]] = {f"{HOLDER_PREFIX}{sid}:{group}": list(keys) for group, keys in accept.items()
                                        if group in received or any(key in output_k for key in keys)}
        for provider_id, named in dealers.items():
            retail[provider_id] = [key for key in named if any(key in keys for keys in accept.values())]
        for group, keys in accept.items():  # a monopoly: only its holder sells the good here
            for key in keys:
                sole = _laws.monopolist(lawbook, sid, group, key)
                if sole in retail:
                    retail = {holder: [k for k in dealt if k != key or holder == sole] for holder, dealt in retail.items()}
        retail = {holder: keys for holder, keys in retail.items() if keys}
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
        # The treasury's watch and clerks, where it levies a tax (section 12): paid from what it raises.
        tax_k = _laws.tax_k(lawbook, sid)
        guards = households * F.GUARDS_K // F.K if tax_k else 0
        bill = (sum(row["positions"] for row in settled.values()) + guards) * wage_k
        places[sid] = {"size": size, "class": wealth, "region": region, "anchor": anchor, "households": households,
                       "faction": _laws.faction_of(world_model, sid, anchor), "tax_k": tax_k, "guards": guards,
                       "start_cash": F.half_up(F.HOUSEHOLD_START_DAYS * bill, F.K), "received": received,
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
    animals, vehicles = _sold_by(world_model, "animals"), _sold_by(world_model, "vehicles")
    for sid in sorted(places):
        if places[sid]["size"] != "hamlet":
            if animals:  # its working figure, the seller's own rides (travel-modes.md, section 15)
                holders[f"{ANIMALS_PREFIX}{sid}"] = {"kind": SELLER, "settlement": sid,
                                                     "owner": _book.households_of(sid), "positions": 0,
                                                     "working": sum(_int(row.get("price")) for row in animals)}
            if vehicles:  # enough to buy back its dearest ride twice at half its price
                holders[f"{VEHICLES_PREFIX}{sid}"] = {"kind": SELLER, "settlement": sid,
                                                      "owner": _book.households_of(sid), "positions": 0,
                                                      "working": max(_int(row.get("price")) for row in vehicles)}
    for sid, sold in sorted(_offices(world_model).items()):
        if sid in places:  # its permit office, the permits sold there: enough to sell one back of each
            holders[f"{PERMITS_PREFIX}{sid}"] = {"kind": SELLER, "settlement": sid,
                                                 "owner": _book.households_of(sid), "positions": 0,
                                                 "working": sum(_int(row.get("price")) for row in sold)}
    per_year = _days_per_year(simulation)
    own = _world_calendar(simulation)  # a world's own year (weather-and-seasons.md, 2.7), only when it has one
    for sid in sorted(places):  # a town's weekly market day (section 11): the world's, else from its id
        if places[sid]["size"] in F.TOWNS:
            places[sid]["market_day"] = _digest(f"market_day|{sid}") % F.week(own)
    return {"version": VERSION, "goods": dict(sorted(goods.items())), "settlements": places,
            "holders": dict(sorted(holders.items())), "routes": routes, "laws": laws,
            "seasonal": _seasonal(world_model, genre, goods), "days_per_year": per_year,
            "fairs": _fairs(world_model, places, per_year), **own}


def _world_calendar(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The calendar's own figures the economy reads, as a world authored them: its seasons' lengths, its opening day
    and its week ({} for the engine's year)."""
    calendar = _calendar(simulation)
    return {key: calendar[key] for key in ("season_days", "opening_day", "days_per_week") if key in calendar}


def _calendar(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state.access import environment_of

    return _d(_d(environment_of(simulation)).get("calendar"))


def _digest(seed: str) -> int:
    return int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16)


def _days_per_year(simulation: Mapping[str, Any]) -> int:
    """The year the weather and the roads read too (``foundation/core/seasons.calendar_figures``)."""
    from app.apps.rpg.foundation.core.seasons import calendar_figures

    return calendar_figures(_calendar(simulation))["days_per_year"]


def _seasonal(world_model: Mapping[str, Any], genre: str, goods: Mapping[str, Any]) -> list[str]:
    """The groups whose making follows the seasons (section 11, Q-238): the world's ``economy.seasonal``, else its
    genre's default: food, except in a world to come (no fields to harvest)."""
    from app.apps.rpg.rules.player.player_progression_state import genre_kind

    authored = world_model.get(WORLD_SEASONAL)
    groups = {_s(_d(row).get("group")) for row in goods.values()}
    if isinstance(authored, list):
        return sorted({_s(group) for group in authored if _s(group) in groups})
    return [] if genre_kind(genre) == "future" or "food" not in groups else ["food"]


def _fairs(world_model: Mapping[str, Any], places: Mapping[str, Any], per_year: int) -> list[dict[str, Any]]:
    """The year's fairs (section 11): the world's ``economy.fairs``, else two in each city (in the largest town where
    there is none), half a year apart, on days from its id."""
    authored = world_model.get(WORLD_FAIRS)
    if isinstance(authored, list):
        return [{"place": _s(_d(row).get("place")), "day_of_year": max(1, min(per_year, _int(_d(row).get("day_of_year"), 1))),
                 "days": max(1, min(F.FAIR_DAYS_MOST, _int(_d(row).get("days"), F.FAIR_DAYS)))}
                for row in authored if _s(_d(row).get("place")) in places]
    cities = [sid for sid in sorted(places) if places[sid]["size"] == "city"]
    if not cities:
        towns = sorted((sid for sid in places if places[sid]["size"] in F.TOWNS),
                       key=lambda sid: (-_int(places[sid].get("households"), 0), sid))
        cities = towns[:1]
    half = max(1, per_year // 2)
    fairs = []
    for sid in cities:
        first = 1 + _digest(f"fair|{sid}") % half
        fairs += [{"place": sid, "day_of_year": first, "days": F.FAIR_DAYS},
                  {"place": sid, "day_of_year": first + half, "days": F.FAIR_DAYS}]
    return fairs


def _base_of(goods: Mapping[str, Any], keys: list[str]) -> int:
    return sum(_int(_d(goods.get(key)).get("base"), 1) for key in keys) // max(1, len(keys))


def _affordable(basics: Mapping[str, Mapping[str, Any]], near: Mapping[str, list[str]],
                outputs: Mapping[str, Mapping[str, int]], sid: str, received: list[str], base: Mapping[str, int]
                ) -> int:
    """The share of its households' use of what a village or a hamlet receives that it can pay for, in thousandths:
    ``TRADE_BALANCE_K`` of the worth of the staples it can spare to the towns it reaches, over the worth of what it
    would receive (section 6). A town or a city receives at its full use."""
    first = basics[sid]
    if first["size"] in F.TOWNS or not received:
        return F.K
    if not any(basics[other]["size"] in F.TOWNS for other in near[sid]):
        return 0
    spare = sum(max(0, outputs[sid].get(group, 0) - first["households"] * _per(group, first["class"])) * base[group]
                for group in F.STAPLES if group in base)
    wanted = sum(first["households"] * _per(group, first["class"]) * base[group] for group in received)
    return min(F.K, spare * F.TRADE_BALANCE_K // max(1, wanted))


def _per(group: str, wealth: str) -> int:
    """A household's daily use of ``group``, in thousandths of a unit: luxury by its class."""
    return F.LUXURY_K[wealth] if group == "luxury" else F.DEMAND_K.get(group, 0)


def _basics(world_model: Mapping[str, Any], simulation: Mapping[str, Any], prior: Mapping[str, Any]
            ) -> dict[str, dict[str, Any]]:
    """Each settlement's place, size, class, region, households, resource access and the groups it makes, by id."""
    locations = _d(world_model.get("locations"))
    authored = {_s(_d(row).get("settlement")): _d(row) for row in _l(world_model.get(WORLD_SETTLEMENTS))}
    out: dict[str, dict[str, Any]] = {}
    for sid, anchor in sorted(settlements(world_model).items()):
        own = _d(authored.get(sid))
        land = _land(_d(locations.get(sid))) if sid in locations else {}
        size = _s(land.get("size")) if _s(land.get("size")) in F.SIZES else ("town" if sid in locations else "district")
        region = _s(_d(locations.get(anchor)).get("region_id"))
        wealth = _s(own.get("wealth")) or _s(_d(_d(prior.get("settlements")).get(sid)).get("class"))
        wealth = wealth if wealth in F.CLASSES else F.DEFAULT_CLASS
        population = _measure(simulation, region, "population_index")
        made: list[str] = list(F.STAPLES)
        if size in F.TOWNS:
            wares = _l(own.get("makes")) if isinstance(own.get("makes"), list) else F.TOWN_WARES
            made += [group for group in F.TOWN_WARES
                     if group in wares and (group != "luxury" or "makes" in own or F.LUXURY_K[wealth] > 0)]
        if _nearby(world_model, region, F.FOREST_SITES):
            made.append("timber")
        if _nearby(world_model, region, F.MINE_SITES):
            made += ["metal", "stone"]
        out[sid] = {"anchor": anchor, "size": size, "class": wealth, "region": region,
                    "households": max(1, F.HOUSEHOLDS[size] * population // F.NORMAL_MEASURE),
                    "access": _measure(simulation, region, "resource_access"), "made": made}
    return out


def _outputs(basics: Mapping[str, Mapping[str, Any]], near: Mapping[str, list[str]]) -> dict[str, dict[str, int]]:
    """What each settlement makes of each group it makes, a day in thousandths (section 6).

    - staples: a settlement with no route makes 1.1 times its own demand, never less than it (nothing can bring them
      in); with routes, by its size (a hamlet 1.5 times, a village 1.3, a town 0.6, a city 0.3), times its region's
      ``resource_access`` / 50, and a town or a city never less than its demand less what its smaller neighbours can
      spare it (each sharing its surplus among the towns it reaches), so it buys all they spare;
    - a town's wares: 1.1 times its own demand and its share of its routed neighbours' who don't make them, times
      ``resource_access`` / 50;
    - timber, metal and stone: by size, times ``resource_access`` / 50."""
    def demand(sid: str, group: str) -> int:
        return basics[sid]["households"] * _per(group, basics[sid]["class"])

    def scaled(amount: int, sid: str) -> int:
        return amount * basics[sid]["access"] // F.NORMAL_MEASURE

    out: dict[str, dict[str, int]] = {sid: {} for sid in basics}
    towns = {sid for sid in basics if basics[sid]["size"] in F.TOWNS}
    for sid in sorted(set(basics) - towns):  # villages and hamlets first: the towns read what they spare
        for group in basics[sid]["made"]:
            if group in F.STAPLES:
                out[sid][group] = _staples(demand(sid, group), basics[sid]["access"], basics[sid]["size"],
                                           bool(near[sid]))
            else:
                out[sid][group] = scaled(F.EXTRACTED[basics[sid]["size"]] * F.K, sid)
    for sid in sorted(towns):
        size = basics[sid]["size"]
        for group in basics[sid]["made"]:
            want = demand(sid, group)
            if group in F.STAPLES:
                own = _staples(want, basics[sid]["access"], size, bool(near[sid]))
                spared = sum(max(0, out[other].get(group, 0) - demand(other, group))
                             // max(1, sum(1 for town in near[other] if town in towns))
                             for other in near[sid] if other not in towns)
                out[sid][group] = max(own, want - spared) if near[sid] else own
            elif group in F.TOWN_WARES:
                served = sum(demand(other, group) // max(1, sum(1 for town in near[other]
                                                                 if group in basics[town]["made"]))
                             for other in near[sid] if group not in basics[other]["made"])
                out[sid][group] = scaled((want + served) * F.SELF_SUFFICIENCY_K // F.K, sid)
            else:
                out[sid][group] = scaled(F.EXTRACTED[size] * F.K, sid)
    return out


def _staples(want: int, access: int, size: str, routed: bool) -> int:
    if not routed:
        return max(want * F.STAPLE_FLOOR_K // F.K, want * F.SELF_SUFFICIENCY_K * access // (F.K * F.NORMAL_MEASURE))
    return want * F.SELF_SUFFICIENCY_BY_SIZE_K[size] * access // (F.K * F.NORMAL_MEASURE)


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
    """The derived holders the hero trades with, as providers and their offers: each market stall and each animal
    seller, standing at its settlement's market place (``stands``: there with no one present, and only there; the
    provisions stall is the one that serves anywhere in the settlement)."""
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
                                 "location_id": anchor, "settlement": sid, "stands": True,
                                 "service_kinds": [MARKET_KIND]}
            offers[holder] = [_market_offer(holder, key, definitions, model) for key in _l(row.get("deals"))]
            if group == "fuel":  # tank fuel, its own offer and stock beside the staple (travel-modes.md, 8 and 15)
                offers[holder] += tank_fuel_offers(world_model, holder, sid)
            if group == "medicine":  # bandages, splints and remedies, as tank fuel is (disease-and-medicine.md, 5)
                offers[holder] += supply_offers({**world_model, ECONOMY: model}, holder)
        elif holder.startswith((ANIMALS_PREFIX, VEHICLES_PREFIX)):
            animals = holder.startswith(ANIMALS_PREFIX)
            providers[holder] = {"provider_id": holder, "provider_name": ANIMALS_NAME if animals else VEHICLES_NAME,
                                 "location_id": anchor, "settlement": sid, "stands": True,
                                 "service_kinds": ["shop_goods", HIRE_KIND],
                                 "buys": {"item_types": ["mount"], "price_fraction": 0.5}}
            offers[holder] = _ride_offers(holder, _sold_by(world_model, "animals" if animals else "vehicles"))
        elif holder.startswith(PERMITS_PREFIX):
            providers[holder] = {"provider_id": holder, "provider_name": PERMITS_NAME, "location_id": anchor,
                                 "settlement": sid, "stands": True, "service_kinds": ["shop_goods"]}
            offers[holder] = [permit_offer(holder, row) for row in _permits_by_settlement(world_model).get(sid, [])]
    return providers, offers


def permit_offer(holder: str, permit: Mapping[str, Any]) -> dict[str, Any]:
    """A permit to buy (phase 3, Q-338), or a licence: kept, never used up; the office never runs out."""
    permit_id = _s(permit.get("id"))
    return {"offer_id": f"{holder}:{permit_id}", "offer_key": permit_id, "provider_id": holder,
            "label": _s(permit.get("name")), "service_kind": "shop_goods",
            "price": Purse.of_copper(_int(permit.get("price"), 1)).model_dump(), "stock": None,
            "effects": {"items_added": [{"item_id": permit_id, "name": _s(permit.get("name")), "quantity": 1,
                                         "type": "credential", "permit": permit_id}]}}


def permit_definitions(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The permits' item definitions (phase 3): each carried, its ``permit`` the access it gives."""
    return {_s(row.get("id")): {"id": _s(row.get("id")), "name": _s(row.get("name")), "type": "credential",
                                "origin": "economy", "permit": _s(row.get("id")),
                                "description": _s(row.get("description")),
                                "price": Purse.of_copper(_int(row.get("price"), 1)).model_dump()}
            for rows in _permits_by_settlement(world_model).values() for row in rows}


TANK_KIND = "tank_fuel"  # an offer that fills a ride's tank (travel-modes.md, section 8)
TANK_FUEL = "tank_fuel"  # tank fuel in cans: the pack's item (``carrying.TANK_FUEL``)
SUPPLY_STOCK = {"plenty": 40, "some": 10, "scarce": 2}  # a fuel stall's tank fuel a day, by supply (section 15)
SUPPLY_PRICE_K = {"plenty": 300, "some": 500, "scarce": 1500}  # a unit's price in thousandths of the world's meal


def fuel_supply(world_model: Mapping[str, Any], settlement: str) -> str:
    """A settlement's tank fuel supply (section 15): authored for it or its region, else the world's or kit's;
    ``none`` sells none."""
    fuel = _d(_d(world_model.get("travel")).get("fuel"))
    if not _s(fuel.get("name")):
        return "none"
    by_place = _d(fuel.get("by_place"))
    place = _d(_d(world_model.get("locations")).get(settlement))
    found = _s(by_place.get(settlement)) or _s(by_place.get(_s(place.get("region_id"))))
    supply = found or _s(fuel.get("supply")) or "none"
    return supply if supply in SUPPLY_STOCK else "none"


def tank_fuel_offers(world_model: Mapping[str, Any], holder: str, settlement: str) -> list[dict[str, Any]]:
    """The fuel stall's tank fuel (section 8): into a tank, or in cans, from one stock a day by supply; none where
    the supply is ``none``."""
    from app.apps.rpg.rules.economy.pricing import median_meal

    supply = fuel_supply(world_model, settlement)
    if supply == "none":
        return []
    name = _s(_d(_d(world_model.get("travel")).get("fuel")).get("name"))
    price = Purse.of_copper(max(1, F.half_up(median_meal(world_model) * SUPPLY_PRICE_K[supply], F.K))).model_dump()
    stock = SUPPLY_STOCK[supply]
    return [{"offer_id": f"{holder}:{TANK_KIND}", "offer_key": TANK_KIND, "provider_id": holder,
             "label": f"{name}, into a tank", "service_kind": TANK_KIND, "price": price, "stock": stock,
             "restock_per_day": stock},
            {"offer_id": f"{holder}:{TANK_FUEL}_can", "offer_key": f"{TANK_FUEL}_can", "provider_id": holder,
             "label": f"{name}, a can", "service_kind": "shop_goods", "price": price, "stock": stock,
             "restock_per_day": stock,
             "effects": {"items_added": [{"item_id": TANK_FUEL, "name": f"{name} (can)", "quantity": 1,
                                          "type": "goods"}]}}]


def good_name(world_model: Mapping[str, Any], model: Mapping[str, Any], key: str) -> str:
    """A trade good's name: the world's definition's, else its group's plain one."""
    return (_s(_d(_d(world_model.get("item_definitions")).get(key)).get("name"))
            or GOODS_NAMES.get(_s(_d(_d(model.get("goods")).get(key)).get("group")), key))


def _market_offer(holder: str, key: str, definitions: Mapping[str, Any], model: Mapping[str, Any]) -> dict[str, Any]:
    good = _d(_d(model.get("goods")).get(key))
    name = _s(_d(definitions.get(key)).get("name")) or GOODS_NAMES.get(_s(good.get("group")), key)
    return {"offer_id": f"{holder}:{key}", "offer_key": key, "provider_id": holder, "label": name,
            "service_kind": MARKET_KIND, "market_good": key, "price": Purse.of_copper(_int(good.get("base"), 1)).model_dump(),
            "stock": None, "effects": {"items_added": [{"item_id": key, "name": name, "quantity": 1, "type": "goods"}]}}


def market_offer(world_model: Mapping[str, Any], holder: str, key: str, model: Mapping[str, Any]) -> dict[str, Any]:
    """A market good's offer from ``holder``, as a market stall's: a person's stall sells so (undertakings.md, 5)."""
    return _market_offer(holder, key, _definitions(world_model), model)


def carrier_definitions(world_model: Mapping[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """The rides' item definitions (travel-modes.md, section 9; world-economy.md, section 20): the hero's, never
    market goods. ``carry:<ride id>``, and its hired one beside it."""
    rows: dict[str, dict[str, Any]] = {}
    fuel = _s(_d(_d((world_model or {}).get("travel")).get("fuel")).get("name"))
    if fuel:  # tank fuel in cans, bulk 1 a unit (travel-modes.md, section 8)
        rows[TANK_FUEL] = {"id": TANK_FUEL, "name": f"{fuel} (can)", "type": "goods", "kind": "curio",
                           "origin": "economy", "bulk": 1, "tank_fuel": True}
    for ride_id, ride in ride_catalogue(world_model or {}).items():
        key, name = f"carry:{ride_id}", _s(ride.get("name")) or ride_id
        rows[key] = {"id": key, "name": name, "type": "mount", "kind": "curio", "origin": "economy",
                     "ride": ride_id, "carries": _int(ride.get("cargo")), "upkeep": _int(ride.get("feed")),
                     "price": Purse.of_copper(_int(ride.get("price"))).model_dump(),
                     **({"description": _s(ride.get("description"))} if _s(ride.get("description")) else {})}
        rows[f"{key}{HIRED}"] = {"id": f"{key}{HIRED}", "name": f"Hired {name.casefold()}", "type": "mount",
                                 "kind": "curio", "origin": "economy", "ride": ride_id,
                                 "carries": _int(ride.get("cargo"))}
    return rows


def _ride_offers(holder: str, rides: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A ride seller's offers: each of its rides to buy (two in stock, one more a day) and to hire for a day."""
    rows = []
    for ride in rides:
        slug = _s(ride.get("id"))
        key, name = f"carry:{slug}", _s(ride.get("name")) or slug
        added = {"item_id": key, "name": name, "quantity": 1, "type": "mount", "carries": _int(ride.get("cargo")),
                 "upkeep": _int(ride.get("feed"))}
        rows.append({"offer_id": f"{holder}:{slug}", "offer_key": slug, "provider_id": holder, "label": name,
                     "service_kind": "shop_goods", "price": Purse.of_copper(_int(ride.get("price"))).model_dump(),
                     "stock": 2, "restock_per_day": 1, "effects": {"items_added": [added]}})
        rows.append({"offer_id": f"{holder}:hire_{slug}", "offer_key": f"hire_{slug}", "provider_id": holder,
                     "label": f"{name}, hired for a day", "service_kind": HIRE_KIND,
                     "price": Purse.of_copper(_int(ride.get("hire"))).model_dump(), "stock": None,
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
        cash = _int(place.get("start_cash"))
        households[_book.households_of(sid)] = {_book.CASH: cash}
        # a treasury starts with its watch's wages for a while (section 12)
        kept = F.half_up(F.TREASURY_START_DAYS * _int(place.get("guards")) * _int(place.get("wage_k")), F.K)
        treasuries[_book.treasury_of(sid)] = {_book.CASH: kept}
        started += cash + kept
    for treasury in _laws.faction_treasuries(model):  # what customs raise for the factions
        treasuries.setdefault(treasury, {_book.CASH: 0})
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
            _book.CARAVANS: {}, _book.COUNTERS: {}, _book.LEDGER: {_book.BASE: purse, _book.MINTED: {"start": started} if started else {},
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
            stock: Mapping[str, Any] | None = None, genre: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
    """The world model with its economy (its profile, the derived goods' and carriers' definitions, the market stalls
    and animal sellers as providers, made afresh) and the economy's first state, for a launch or the upgrade (Q-237).
    Pure and deterministic: the same document gives the same economy. ``stock`` is the campaign's offer stock
    (``trade.stock``): an authored market offer's left count is folded into its holder's. Made sellers are opened from
    their households."""
    from app.apps.rpg.rules.interactions.gear_items import derived

    world = dict(world_model)
    world["providers"] = {key: value for key, value in _d(world.get("providers")).items()
                          if not str(key).startswith((HOLDER_PREFIX, ANIMALS_PREFIX, VEHICLES_PREFIX,
                                                      PERMITS_PREFIX))}
    world["offers"] = {key: value for key, value in _d(world.get("offers")).items()
                       if not str(key).startswith((HOLDER_PREFIX, ANIMALS_PREFIX, VEHICLES_PREFIX,
                                                   PERMITS_PREFIX))}
    model = derive(world, simulation, genre)
    world[ECONOMY] = model
    definitions = dict(_d(world.get("item_definitions")))
    definitions.update(goods_definitions(world, model))
    for key, row in carrier_definitions(world).items():
        definitions[key] = {**row, "gear": derived(world, row)}
    for key, row in {**permit_definitions(world), **supply_definitions(world)}.items():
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
    return world, open_lines(world, book)


LINES_MINT = f"{_book.MINT}lines"
LINE_OPENING_FARES = 10  # a line's holder opens with ten fares of its longest journey (travel-modes.md, section 15)
CAB_HOP_MINUTES = 60  # a cab's longest journey: an hour's walk for each hop of its range


def open_lines(world_model: Mapping[str, Any], book: Mapping[str, Any]) -> dict[str, Any]:
    """``book`` with each line's holder (``line:<id>``) it does not hold yet opened through the mint with ten fares of
    the line's longest journey for one. A line's holder is inert: it takes no part in market days; it receives fares
    and pays only its meals and refunds (travel-modes.md, section 15)."""
    from app.apps.rpg.rules.lines import fare, holder_of, walking_minutes

    out = dict(book)
    for line in sorted((_d(row) for row in _l(_d(world_model.get("travel")).get("lines"))), key=lambda row: _s(row.get("id"))):
        holder = holder_of(line)
        if not _s(line.get("id")) or _book.part_of(out, holder):
            continue
        out = _book.with_record(out, _book.HOLDERS, holder, {_book.CASH: 0})
        longest = (int(line.get("range") or 1) * CAB_HOP_MINUTES if line.get("service") == "on_demand"
                   else walking_minutes([[_d(edge) for edge in _l(leg)] for leg in _l(line.get("legs"))]))
        out = _book.transfer(out, LINES_MINT, holder, LINE_OPENING_FARES * fare(line, longest, 1))
    return out


def open_seller(world_model: Mapping[str, Any], book: Mapping[str, Any], holder: str, provider: Mapping[str, Any]
                ) -> dict[str, Any]:
    """``book`` with a made seller's account opened and funded from its households (as ``HolderOpened`` does)."""
    if _book.part_of(book, holder):
        return dict(book)
    profile, funder, amount = opening_for(world_model, book, holder, provider)
    out = _book.with_record(book, _book.HOLDERS, holder, {"profile": profile, _book.CASH: 0})
    return _book.transfer(out, funder, holder, amount) if amount else out


__all__ = ["ANIMALS_PREFIX", "VEHICLES_PREFIX", "ride_catalogue", "HIRED", "ECONOMY", "GOODS_NAMES", "GOODS_PREFIX", "HIRE_KIND", "HOLDER_PREFIX",
           "good_name",
           "MAKER", "MAKER_PREFIX", "MARKET_KIND", "RETAIL", "SELLER", "STALL", "VERSION", "authored_goods",
           "carrier_definitions", "derive", "derived_good", "economy_of", "founded", "goods_definitions",
           "is_made_seller", "market_offer", "market_providers", "open_lines", "open_seller",
           "opening_book", "opening_for", "PERMITS_NAME", "PERMITS_PREFIX", "permit_definitions"]
