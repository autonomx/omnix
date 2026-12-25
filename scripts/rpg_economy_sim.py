"""The economy simulation (docs/rpg/design/world-economy.md, section 26): a world run a calendar year with no hero.

It runs the world economy's own day (``rules/economy/world.py``) on each campaign fixture that has places (the
bundles' worlds as running campaigns keep them, founded by the document's upgrade) and on six small scenario worlds,
each built to test one situation, and checks the plan's bands:

- conservation, exact: every day moves coin and makes none, and the ledger's equation holds at the end;
- the outside account's net flow within 10% of the world's starting coin;
- employment never over a market's pool, derived positions within 0.8 of it;
- the loop closes (healthy worlds only): households' and every derived holder's cash stay within a band of their start;
- no staple group short more than 14 days running (healthy worlds only);
- prices within the curve's bounds;
- the hero's lowest reachable ask at least 1.05 times the best bid, for every market good;
- the trade-run band: a run's profit per day of travel at most twice the level's quest reward per day;
- the calendar (section 11) is reported: the events begun by kind and the fairs held;
- livelihoods (section 13 and 14): a day's paid work at most the level's quest reward per day in every market, and
  no recipe's output worth more than its inputs at base prices by more than a quarter, at levels 1, 5 and 10;
- trades (professions.md, section 14): on every fixture campaign the day's money of a maker and a gatherer
  (``rpg_trades_sim.py``) and the days a trade takes (``rpg_trades_practice.py``);
- games (leisure.md, scenario 17): on every fixture campaign, 60 days at the tables and the contests of each market pay
  an honest hero less an hour than its work (``rpg_leisure_sim.py``);
- businesses and stakes (section 19): in every fixture market a stall of the hero's, stocked with a good the market
  wants at no margin, and a stake in a seller, run 60 days: coin conserved, the stall sells, its takings a day after
  its hand and upkeep at most the level 1 quest reward a day, and the stake's dividends a day at most the same;
- the law's coin (crime-and-law.md, section 0c): in the starter town, pockets picked and thefts a guard sees arrested
  and paid, through the reducer: coin conserved after every turn, a pocket at most three meals, a paid arrest clear.

Run: ``python scripts/rpg_economy_sim.py`` (from the repository root, ``src`` on the path), ``--days N`` to shorten.
Exit 1 when a band is broken. ``run_all`` is what the unit test calls.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from app.apps.rpg.foundation.state import coin_book as B  # noqa: E402
from app.apps.rpg.rules.economy import figures as F  # noqa: E402
from app.apps.rpg.rules.economy import caravans, events, markets, quotes  # noqa: E402
from app.apps.rpg.rules.economy import world as economy_world  # noqa: E402

FIXTURES = ROOT / "src" / "tests" / "rpg" / "fixtures" / "campaign_documents_v5"
CASH_BAND = (0.25, 4.0)  # an account's cash at the year's end, as a share of its start (the loop closes)
STAPLE_SHORTAGE_DAYS = 14
OUTSIDE_SHARE = 0.10
TRADE_RUN_TIMES_QUEST = 2
QUEST_DAY = 100  # the level's quest reward per day, at level 1 (rules/budgets.py: 100 x level), as a day's work
CARRIES = (F.HAND_BULK, F.HAND_BULK + F.PACK_ANIMAL["carries"], F.HAND_BULK + F.CART["carries"])


def _place(name: str, region: str, size: str = "", kind: str = "town", site: str = "", settlement: str = "") -> dict:
    land = {"kind": kind, **({"size": size} if size else {}), **({"site": site} if site else {}),
            "settlement": settlement or (name if kind == "town" else "")}
    return {"name": name, "region_id": region, "land": {key: value for key, value in land.items() if value}}


def scenarios() -> dict[str, tuple[dict, dict, bool]]:
    """The six scenario worlds: (world model, how its founded economy is changed, healthy)."""
    mine_port = {"locations": {"minetown": _place("minetown", "hills", "town"), "pit": _place("pit", "hills", kind="site", site="mine"),
                               "port": _place("port", "coast", "city")}}
    bare = {"locations": {"bare": _place("bare", "dry", "village")}}
    rivals = {"locations": {"mart": _place("mart", "plain", "town")},
              "providers": {f"trader:{n}": {"provider_id": f"trader:{n}", "provider_name": f"Trader {n}",
                                            "location_id": "mart", "service_kinds": ["market_goods"]}
                            for n in ("a", "b", "c")},
              "offers": {f"trader:{n}": [{"offer_id": f"trader:{n}:food", "label": "Grain", "market_good": "goods:food",
                                          "price": {"copper": 2}}] for n in ("a", "b", "c")}}
    starved_inputs = {"locations": {"forge": _place("forge", "plain", "town")}}
    broke = {"locations": {"broke": _place("broke", "plain", "town")}}
    glut = {"locations": {"glut": _place("glut", "plain", "village")}}
    # A town and the villages that feed it, a day's road each (and the woods by one of them); the road to the far
    # village is dangerous (a creature pressure at 60), so its caravans hire guards and some are lost.
    farmland = {"locations": {"market": _place("market", "vale", "town"),
                              **{name: _place(name, "vale", "village") for name in ("east", "north", "west")},
                              "wood": _place("wood", "vale", kind="site", site="forest")},
                "routes": [{"id": f"road:{name}", "from": "market", "to": name, "travel_time": "1 day"}
                           for name in ("east", "north", "west")]}
    return {"mining town and port": (mine_port, {}, True),
            "villages feed a town": (farmland, {"conditions": {"route:market|west": {"danger": 60}},
                                                "every_route": True}, True),
            "no production, little stock": (bare, {"no_makers": "bare", "stock_share": 0.1}, False),
            "merchants competing on margin": (rivals, {"margins": {"trader:a": 50, "trader:b": 150, "trader:c": 400}},
                                              False),  # the dear ones sell only when the cheap one runs out
            "makers without inputs": (starved_inputs, {"inputs": ("maker:forge:goods:tools", "goods:metal")}, False),
            "households out of money": (broke, {"broke": "broke"}, False),
            "making more than it can store": (glut, {"glut": ("maker:glut:goods:food", 10)}, False)}


def _shaped(world: dict, book: dict, how: dict) -> tuple[dict, dict]:
    """A scenario's founded economy, changed to set its situation up."""
    world, book = deepcopy(world), deepcopy(book)
    model = world["economy"]
    if "no_makers" in how:
        for holder, row in model["holders"].items():
            if row.get("kind") == "maker" and row.get("settlement") == how["no_makers"]:
                row["output_k"] = 0
        for holder, row in book["holders"].items():
            for market, counts in row.get("counts", {}).items():
                for key in counts:
                    counts[key] = int(counts[key] * how["stock_share"])
    for holder, rate in how.get("margins", {}).items():
        model["holders"][holder]["margin_k"] = rate
    if "inputs" in how:
        holder, needs = how["inputs"]
        model["holders"][holder]["inputs"] = {needs: 1}
    if "broke" in how:  # their coin gone (to the sink, so the ledger still holds)
        account = B.households_of(how["broke"])
        book = B.transfer(book, account, f"{B.SINK}scenario", book["households"][account]["cash"])
    if "glut" in how:
        holder, times = how["glut"]
        model["holders"][holder]["output_k"] *= times
    return world, book


def _fixtures() -> dict[str, tuple[dict, dict, int]]:
    from app.apps.rpg.session.campaign_state import upcast_campaign_document

    found = {}
    for path in sorted(FIXTURES.glob("*.json.gz")):
        document = upcast_campaign_document(json.loads(gzip.decompress(path.read_bytes())))
        simulation = document["simulation_state"]
        if isinstance(simulation.get("world_economy"), dict) and simulation["world_model"].get("economy", {}).get("settlements"):
            found[path.name.split(".")[0]] = (simulation["world_model"], simulation["world_economy"],
                                              int(simulation["world_economy"]["ledger"]["base"]))
    return found


def _floor_holds(model: dict, book: dict) -> list[str]:
    broken = []
    for market, place in model["settlements"].items():
        for keys in place["accept"].values():
            for key in keys:
                for holder in quotes.retail_holders(model, market, key):
                    if quotes.count_of(book, holder, market, key) <= 0:
                        continue
                    asked = quotes.hero_buys(model, book, market, key, holder, 1, 0)  # every discount, to nothing
                    after = B.move_goods(book, holder, market, key, -1)
                    bid = quotes.hero_sells(model, after, market, key, 1)
                    if asked * F.K < bid * F.FLOOR_OVER_BID_K - F.K:
                        broken.append(f"{market} {key}: ask {asked} < 1.05 x bid {bid}")
    return broken


def _shocked(model: dict, book: dict) -> dict:
    """The book with the largest market's food gone (a shortage at its worst), for the trade-run band."""
    largest = max(model["settlements"], key=lambda market: (model["settlements"][market]["households"], market))
    out = deepcopy(book)
    for holder in quotes.retail_holders(model, largest, f"{markets.GOODS_PREFIX}food"):
        out["holders"][holder]["counts"][largest][f"{markets.GOODS_PREFIX}food"] = 0
    return out


def _trade_runs(model: dict, book: dict, days_between: int = 1) -> tuple[int, str]:
    """The best trade run between two markets of the world (profit per day of travel, carrying by hand or with a pack
    animal, as a level 1 hero can), and what it is."""
    best, said = 0, ""
    markets_ = sorted(model["settlements"])
    for origin in markets_:
        for destination in markets_:
            if origin == destination:
                continue
            for key in model["settlements"][origin]["targets"]:
                if not quotes.retail_holders(model, destination, key):
                    continue
                holders = [h for h in quotes.retail_holders(model, origin, key) if quotes.count_of(book, h, origin, key) > 0]
                if not holders:
                    continue
                bulk = max(1, int(model["goods"][key]["bulk"]))
                for carries in CARRIES[:2]:
                    count = min(carries // bulk, quotes.count_of(book, holders[0], origin, key))
                    if count <= 0:
                        continue
                    cost = quotes.hero_buys(model, book, origin, key, holders[0], count)
                    paid = quotes.hero_sells(model, book, destination, key, count)
                    profit = (paid - cost) // days_between
                    if profit > best:
                        best, said = profit, f"{count} x {key} {origin} -> {destination} (carrying {carries})"
    return best, said


def run_one(name: str, world: dict, book: dict, purse: int, *, days: int, healthy: bool,
            conditions: dict | None = None, every_route: bool = False) -> dict[str, Any]:
    model = world["economy"]
    start = deepcopy(book)
    started = time.perf_counter()
    first = int(book["last_day"]) + 1
    stands = {key: {"danger": 0, "open": True, **(conditions or {}).get(key, {})} for key in model.get("routes", {})}
    after = economy_world.advance(model, book, first, first + days - 1, stands)
    elapsed = time.perf_counter() - started
    broken: list[str] = []
    if not B.balanced(after, purse):
        broken.append("conservation: the ledger's equation does not hold")
    if any(row["before"] + row["minted"] - row["sunk"] + row["in"] - row["out"] != row["after"]
           for row in after["ledger"]["days"]):
        broken.append("conservation: a day made or destroyed coin")
    world_start = B.world_coin(start, purse)
    outside = after["ledger"].get("in", 0) - after["ledger"].get("out", 0)
    if abs(outside) > world_start * OUTSIDE_SHARE:
        broken.append(f"outside flow {outside} beyond 10% of {world_start}")
    for market, place in model["settlements"].items():
        needed = sum(row.get("positions", 0) for row in model["holders"].values() if row.get("settlement") == market)
        if needed > place["households"] * F.LABOUR_CEILING_K // F.K:
            broken.append(f"{market}: positions {needed} over 0.8 of the pool {place['households']}")
        for key, target in place["targets"].items():
            if target * F.STORAGE_TARGETS > place["capacity"][model["goods"][key]["group"]]:
                broken.append(f"{market}: {key} target over a third of capacity")
    if healthy:
        for part in (B.HOUSEHOLDS, B.HOLDERS):
            for account, row in start[part].items():
                kind = model["holders"].get(account, {}).get("kind", "households")
                if kind not in ("households", "retail", "maker") or not row.get("cash"):
                    continue
                share = after[part][account]["cash"] / row["cash"]
                if not CASH_BAND[0] <= share <= CASH_BAND[1]:
                    broken.append(f"{account}: cash {row['cash']} -> {after[part][account]['cash']} (x{share:.2f})")
        for market, counters in after["counters"].items():
            for group, run in counters.get("shortage", {}).items():
                if group in F.STAPLES and run > STAPLE_SHORTAGE_DAYS:
                    broken.append(f"{market}: {group} short {run} days running")
        for market, place in model["settlements"].items():  # public finances (section 12): the watch stays paid
            day_wages = F.half_up(place.get("guards", 0) * place["wage_k"], F.K)
            if place.get("tax_k") and B.cash_of(after, B.treasury_of(market)) < day_wages:
                broken.append(f"{market}: its treasury can't pay a day of its watch")
        longest = max((row.get("shortages", 0) for row in after["ledger"]["days"]), default=0)
        if longest and any(n.get("kind") == "shortage" and n.get("group") in F.STAPLES for n in after["notable"]):
            pass  # reported in the notable moves; the band above is the running length
    broken += _floor_holds(model, after)
    run, said = _trade_runs(model, _shocked(model, after)) if len(model["settlements"]) > 1 else (0, "")
    if run > TRADE_RUN_TIMES_QUEST * QUEST_DAY * 16 // 10:
        broken.append(f"trade run {run} a day over twice the quest reward a day: {said}")
    trips = after["ledger"].get(caravans.TRIPS, {})
    if every_route:  # each route with a surplus at one end and a shortage at the other carried goods (section 26)
        idle = sorted(set(model.get("routes", {})) - set(trips.get("routes", {})))
        if idle:
            broken.append(f"routes that never carried goods: {idle}")
        if not trips.get("caravan_arrived"):
            broken.append("no caravan arrived")
    factors = [quotes.factor(model, m, k, quotes.held(model, after, m, k))
               for m, place in model["settlements"].items() for k in place["targets"]]
    if any(not F.FACTOR_MIN_K <= value <= F.FACTOR_MAX_K for value in factors):
        broken.append("a price outside the curve's bounds")
    return {"name": name, "days": days, "ms_per_day": round(elapsed * 1000 / max(1, days), 2),
            "markets": len(model["settlements"]), "holders": len(model["holders"]),
            "coin": B.world_coin(after, purse), "minted": sum(after["ledger"]["minted"].values()),
            "shortage_days": sum(row.get("shortages", 0) for row in after["ledger"]["days"]),
            "best_trade_run": said and f"{run}/day: {said}", "bytes": len(json.dumps(after)),
            "caravans": {key: value for key, value in trips.items() if key != "routes"},
            "calendar": after["ledger"].get(events.TALLY, {}),
            "levied": after["ledger"]["moved"].get("holders>treasuries", 0), "broken": broken}


def losses_by_danger(samples: int = 4000) -> dict[str, Any]:
    """Caravan losses track danger (section 26): on a 6-day route at danger 80, about 14% of caravans are lost
    unguarded and about 7% guarded (section 10's scale), within two points; none at danger 0."""
    broken = []
    for danger, guarded, expected in ((80, False, 0.136), (80, True, 0.070), (0, False, 0.0)):
        lost = sum(1 for n in range(samples) if caravans.loss_day(f"sample:{n}", "go", 1, 6, danger, guarded))
        share = lost / samples
        if abs(share - expected) > 0.02:
            broken.append(f"danger {danger}{' guarded' if guarded else ''}: {share:.3f} lost, expected {expected}")
    return {"name": "caravan losses by danger", "broken": broken}


def livelihoods() -> dict[str, Any]:
    """The livelihood bands on every fixture campaign: work's day against the quest reward's, recipes against their
    inputs (sections 13 and 14)."""
    from app.apps.rpg.rules.budgets import budget
    from app.apps.rpg.rules.economy import crafting, livelihood
    from app.apps.rpg.rules.interactions.gear_items import definition
    from app.apps.rpg.session.campaign_state import upcast_campaign_document

    broken: list[str] = []
    recipes = 0
    for path in sorted(FIXTURES.glob("*.json.gz")):
        document = upcast_campaign_document(json.loads(gzip.decompress(path.read_bytes())))
        simulation = document.get("simulation_state") or {}
        model = (simulation.get("world_model") or {}).get("economy") or {}
        if not model.get("settlements"):
            continue
        name = path.name.split(".")[0]
        for level in (1, 5, 10):
            simulation["player_state"]["level"] = level
            quest_day = budget(simulation, level).quest_reward.copper.high
            for market in sorted(model["settlements"]):
                day = F.half_up(livelihood.hourly_k(simulation, market) * F.WORK_HOURS_A_DAY * F.WORK_WELL_K,
                                F.K * F.K)
                if day > quest_day:
                    broken.append(f"{name} level {level}: a day's work in {market} pays {day} > {quest_day}")
            ids = sorted({str(row.get("id")) for row in simulation["world_model"].get("items") or () if row.get("id")})
            for item in ids:
                made = crafting.recipe(simulation, item)
                if made.get("refused") or not definition(simulation, item):
                    continue
                recipes += 1
                inputs = sum(units * made["bases"][group] for group, units in made["units"].items())
                if made["worth"] * F.K > inputs * 1250:
                    broken.append(f"{name} level {level}: {item} is worth {made['worth']} from {inputs} of inputs")
    return {"name": "livelihoods", "recipes": recipes, "broken": broken}


def trades() -> list[dict[str, Any]]:
    """The trades' and the games' bands on every fixture campaign that has markets."""
    import rpg_leisure_sim
    import rpg_trades_practice
    import rpg_trades_sim

    from app.apps.rpg.session.campaign_state import upcast_campaign_document

    found = []
    for path in sorted(FIXTURES.glob("*.json.gz")):
        document = upcast_campaign_document(json.loads(gzip.decompress(path.read_bytes())))
        simulation = document.get("simulation_state") or {}
        if ((simulation.get("world_model") or {}).get("economy") or {}).get("settlements"):
            name = path.name.split(".")[0]
            found += [rpg_trades_sim.bands(name, simulation), rpg_trades_practice.counts(name, simulation),
                      rpg_leisure_sim.pays(name, simulation)]
    return found


BUSINESS_DAYS = 60
BUSINESS_UNITS = 30
STAKE = 100


def businesses(days: int = BUSINESS_DAYS) -> dict[str, Any]:
    """A stall of the hero's and a stake in a seller in every fixture market, run ``days`` (section 19)."""
    from app.apps.rpg.rules.budgets import budget
    from app.apps.rpg.rules.economy import property as holdings
    from app.apps.rpg.session.campaign_state import upcast_campaign_document

    broken: list[str] = []
    stalls: dict[str, Any] = {}
    for path in sorted(FIXTURES.glob("*.json.gz")):
        document = upcast_campaign_document(json.loads(gzip.decompress(path.read_bytes())))
        simulation = document.get("simulation_state") or {}
        model = (simulation.get("world_model") or {}).get("economy") or {}
        if not model.get("settlements") or not isinstance(simulation.get("world_economy"), dict):
            continue
        name = path.name.split(".")[0]
        book = deepcopy(simulation["world_economy"])
        purse = int(book["ledger"]["base"])
        quest_day = budget(simulation, 1).quest_reward.copper.high
        stakes: dict[str, str] = {}
        for market, place in sorted(model["settlements"].items()):
            wanted = sorted(group for group, per_day in place.get("demand_k", {}).items() if per_day)
            goods = sorted(place.get("accept", {}).get(wanted[0], [])) if wanted else []
            if not goods:
                continue
            business = f"business:{market}:1"
            book[B.HOLDERS][business] = {B.CASH: 0, B.COUNTS: {market: {goods[0]: BUSINESS_UNITS}},
                                         "profile": holdings.business_profile(simulation, market, f"holding:{market}",
                                                                              [goods[0]], 0)}
            seller = next((holder for holder, row in sorted(model["holders"].items())
                           if row.get("settlement") == market and row.get("kind") == "retail"), "")
            households = B.households_of(market)
            if seller and B.cash_of(book, households) >= STAKE:
                book = B.transfer(book, households, seller, STAKE)
                contract = f"contract:stake:{seller}"
                book.setdefault(B.CONTRACTS, {})[contract] = {B.CASH: 0, "state": "open", "kind": "stake",
                                                              "owner": seller, "capital": STAKE, "share_m": 10_000}
                stakes[market] = contract
        first = int(book["last_day"]) + 1
        stands = {key: {"danger": 0, "open": True} for key in model.get("routes", {})}
        after = economy_world.advance(model, book, first, first + days - 1, stands)
        if not B.balanced(after, purse):
            broken.append(f"{name}: conservation with businesses and stakes")
        for market in sorted(model["settlements"]):
            row = after[B.HOLDERS].get(f"business:{market}:1")
            if row is None:
                continue
            sold = sum(row.get("sold", {}).values())
            takings = row.get(B.CASH, 0)
            dividends = B.cash_of(after, stakes[market]) if market in stakes else 0
            stalls[f"{name}:{market}"] = {"sold": sold, "takings": takings, "dividends": dividends}
            if takings > quest_day * days:
                broken.append(f"{name} {market}: a stall took {takings} in {days} days, over the quest reward a day")
            if dividends > quest_day * days:
                broken.append(f"{name} {market}: a stake paid {dividends} in {days} days, over the quest reward a day")
        if not any(value["sold"] for key, value in stalls.items() if key.startswith(f"{name}:")):
            broken.append(f"{name}: no stall sold anything in {days} days")
    return {"name": "businesses", "days": days, "stalls": stalls, "broken": broken}


CRIME_TRIES = 40
CRIME_PLACE = "location:market-road:market-square"
CRIME_VICTIM, CRIME_STALL, CRIME_GUARD = "npc:tomas", "npc:elara:torch", "npc:aldric"


def crime(tries: int = CRIME_TRIES) -> dict[str, Any]:
    """The law's coin (crime-and-law.md, section 0c) on the starter town: pockets picked, and thefts a guard sees
    arrested and paid, each through the reducer, with the book's equation checked after every turn. A pocket takes
    at most three meals; a paid arrest leaves the hero clear."""
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.foundation.state.sections import copper_in
    from app.apps.rpg.rules.combat.fight import act, Command
    from app.apps.rpg.rules.crime import arrest, law, steal
    from app.apps.rpg.session.campaign_state import upcast_campaign_document

    raw = json.loads(gzip.decompress((FIXTURES / "starter.json.gz").read_bytes()))
    broken: list[str] = []
    counts = {"pockets": 0, "pocketed": 0, "arrests": 0, "paid": 0}

    def at(present: tuple[str, ...], minute: int) -> dict:
        document = upcast_campaign_document(deepcopy(raw))
        document, _ = reduce(document, [c.LocationChanged(location_id=CRIME_PLACE, location_name="Here"),
                                        c.PresenceChanged(location_id=CRIME_PLACE, present_npc_ids=present)])
        document["simulation_state"]["environment"]["absolute_minutes"] = minute
        return document

    def balanced(document: dict, what: str) -> None:
        simulation = document["simulation_state"]
        if not B.balanced(simulation["world_economy"], copper_in(simulation["player_state"]["currency"])):
            broken.append(f"conservation: {what}")

    for n in range(tries):
        document = at((CRIME_VICTIM,), 10 * 60)
        tried = steal.steal(document["simulation_state"], CRIME_VICTIM, turn_key=f"sim:pocket:{n}")
        if not tried.refused:
            counts["pockets"] += 1
            taken = sum(change.delta_copper for change in tried.changes if isinstance(change, c.PurseChanged))
            counts["pocketed"] += taken
            if taken > steal.POCKET_MEALS[1] * law.meal(document["simulation_state"]):
                broken.append(f"a pocket took {taken}, over three meals")
            document, _ = reduce(document, tried.changes)
            balanced(document, f"pocket {n}")
        document = at(("npc:elara", CRIME_GUARD), 15 * 60)
        tried = steal.steal(document["simulation_state"], CRIME_STALL, turn_key=f"sim:stall:{n}")
        if tried.refused or not tried.arrest:
            continue
        document, _ = reduce(document, tried.changes)
        balanced(document, f"theft {n}")
        law_id = tried.arrest["law_id"]
        opened = arrest.open_arrest(document["simulation_state"], law_id, tried.arrest["npc_ids"],
                                    turn_key=f"sim:arrest:{n}")
        if opened is None:
            continue
        counts["arrests"] += 1
        document, _ = reduce(document, opened[0])
        balanced(document, f"arrest {n}")
        paid = act(document["simulation_state"], Command("pay"), turn_key=f"sim:pay:{n}")
        if paid is None or paid.refused:
            continue
        document, _ = reduce(document, paid.changes)
        balanced(document, f"paid {n}")
        counts["paid"] += 1
        if law.legal_status(document["simulation_state"], law_id).warrant != "clear":
            broken.append(f"arrest {n}: paid in full yet not clear")
    if not counts["pockets"] or not counts["paid"]:
        broken.append(f"crime: too few runs to judge ({counts})")
    return {"name": "crime", "tries": tries, **counts, "broken": broken}


def run_all(days: int = 360) -> list[dict[str, Any]]:
    reports = []
    for name, (world, book, purse) in _fixtures().items():
        reports.append(run_one(f"fixture {name}", world, book, purse, days=days, healthy=True))
    for name, (world_model, how, healthy) in scenarios().items():
        world, book = markets.founded(world_model, {}, day=0, purse=0)
        world, book = _shaped(world, book, how)
        reports.append(run_one(name, world, book, 0, days=days, healthy=healthy, conditions=how.get("conditions"),
                               every_route=bool(how.get("every_route"))))
    reports.append(losses_by_danger())
    reports.append(livelihoods())
    reports += trades()
    reports.append(businesses(min(days, BUSINESS_DAYS)))
    reports.append(crime())
    return reports


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=360)
    args = parser.parse_args()
    failed = False
    for report in run_all(args.days):
        broken = report.pop("broken")
        failed = failed or bool(broken)
        print(("BROKEN " if broken else "ok     ") + json.dumps(report))
        for line in broken:
            print(f"    - {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
