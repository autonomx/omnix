"""The balance run of buildings and works (docs/rpg/design/building-and-places.md, section 16): worlds run two years with
no hero, day by day as the world's tick has it (the economy's day, the political close, then the places'), once with
their works, those the councils choose included, and once with the same fires and nobody mending or raising anything and
no settlement growing.

The worlds are the campaign fixtures that have an economy and a test world of ten settlements with six buildings each or
more. A world with few buildings passes without having been tried, so each says how many it has and how many were hit;
the test world decides, and is run with several seeds. Its city, a town and three smaller places of the north are ruled by
a council, and the towns of the south have a treasury and no polity. The bands:

- conservation, exact: every day the coin book balances;
- no settlement (none is at war here) has more than a tenth of its buildings shut or ruined on more than 100 days in
  1,000;
- no settlement's staples are short on more days than without the works and the growth, but for one day in a hundred, and its wages
  are within 5% of that run's;
- in the test world, between two and six public works are opened a year;
- a settlement grows and shrinks between 700 and 1,300 thousandths of its size, and in the test world over a year and
  more they don't all end at the same one.

Run: ``python scripts/rpg_places_sim.py`` from the repository root, ``--days N`` to shorten, ``--world NAME`` for one.
Exit 1 when a band is broken.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.apps.rpg.foundation.state import changes as c, coin_book  # noqa: E402
from app.apps.rpg.foundation.state.reducer import reduce  # noqa: E402
from app.apps.rpg.foundation.state.sections import copper_in  # noqa: E402
from app.apps.rpg.genesis.worlds.published_opening_state import _politics  # noqa: E402
from app.apps.rpg.rules.economy import growth, market_trade, markets, works as W
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy.world import economy_day  # noqa: E402
from app.apps.rpg.rules.places import condition as C  # noqa: E402
from app.apps.rpg.rules.places import public_works, works as places  # noqa: E402
from app.apps.rpg.rules.politics.day import close  # noqa: E402
from app.apps.rpg.foundation.state.place_condition import conditions, out_of_use

FIXTURES = ROOT / "src" / "tests" / "rpg" / "fixtures" / "campaign_documents_v5"
DAY, YEAR = 1440, 360
SEEDS = (977, 1954, 2931, 3908)
OUT_SHARE_K, OUT_DAYS_K = 100, 100
WAGES_WITHIN_K = 50
PUBLIC_A_YEAR = (2, 6)
SIZES = {"hamlet": 2, "village": 4, "town": 3, "city": 1}
# What stands in every settlement of the test world, and in the towns besides: a name and what is given there.
STANDING = (("Inn", ("lodging", "meal")), ("Smithy", ("repair",)), ("Moot Hall", ()), ("Mill", ("shop_goods",)),
            ("Weaver's House", ()), ("Farrier's House", ()))
IN_TOWNS = (("Infirmary", ("healing",)), ("Chandlery", ("shop_goods",)), ("Shrine", ()), ("Tannery", ("shop_goods",)),
            ("Mason's House", ()), ("Cooper's House", ()))


def _loaded(path: Path) -> dict[str, Any]:
    from app.apps.rpg.session.campaign_state import upcast_campaign_document

    return upcast_campaign_document(json.loads(gzip.decompress(path.read_bytes())))


def ten_settlements() -> dict[str, Any]:
    """The test world: a city, three towns, four villages and two hamlets on roads a day apart, in a campaign's
    document (Aurelia's, whose own world is taken out)."""
    document = _loaded(FIXTURES / "aurelia.json.gz")
    simulation = document["simulation_state"]
    locations: dict[str, Any] = {}
    providers: dict[str, Any] = {}
    people: dict[str, Any] = {}
    offers: dict[str, Any] = {}
    named = [(size, f"{size}-{n + 1}") for size, count in SIZES.items() for n in range(count)]
    for size, name in named:
        region = f"region:{'north' if name[-1] in '13' else 'south'}"
        town = f"loc:{name}"
        locations[town] = {"name": name.title(), "region_id": region,
                           "land": {"kind": "town", "size": size, "setting": "plain", "settlement": town}}
        for what, services in STANDING + (IN_TOWNS if size in {"town", "city"} else ()):
            place = f"{town}:{what.lower().replace(' ', '-').replace(chr(39), '')}"
            locations[place] = {"name": f"{name.title()} {what}", "region_id": region, "exits": [town],
                                "services": list(services),
                                "land": {"kind": "building", "setting": "plain", "settlement": town}}
            if not services:
                continue
            npc = f"npc:{place.removeprefix('loc:')}"
            people[npc] = {"id": npc, "name": f"Keeper of {name.title()} {what}", "location_id": place, "role": "keeper"}
            providers[npc] = {"provider_id": npc, "provider_name": people[npc]["name"], "location_id": place,
                              "service_kinds": list(services), "npc_id": npc}
            offers[npc] = [{"offer_id": f"{npc}:offer", "label": what, "service_kind": services[0], "price": {"copper": 6},
                            "provider_id": npc, "availability": "available"}]
    towns = [f"loc:{name}" for _, name in named]
    routes = [{"id": f"road:{index}", "from": towns[(index - 1) // 2], "to": towns[index], "travel_time": "1 day"}
              for index in range(1, len(towns))]
    old = simulation["world_model"]
    world = {**{key: old[key] for key in ("schema_version", "source", "world_id", "world_revision") if key in old},
             "locations": locations, "providers": providers, "npcs": people, "offers": offers, "routes": routes,
             "items": [], "knowledge": {}, "pressures": [], "routines": [], "start_location_id": towns[-1],
             "item_definitions": {}}
    day = int(simulation["environment"]["absolute_minutes"]) // DAY
    simulation["world_model"], simulation["world_economy"] = markets.founded(
        world, simulation, day=day, purse=copper_in(simulation["player_state"]["currency"]))
    _politics(simulation, {"factions": [{"id": "faction:north", "name": "the Northern Council", "polity": {
        "kit": "civic", "form": "council", "ground": ["region:north"], "seat": towns[0]}}]}, day=day)
    simulation["location_id"] = simulation["current_location_id"] = towns[-1]
    simulation["player_state"]["location_id"] = towns[-1]
    simulation["quest_state"] = {}
    return document


def worlds() -> dict[str, dict[str, Any]]:
    found = {}
    for path in sorted(FIXTURES.glob("*.json.gz")):
        document = _loaded(path)
        if market_trade.model_of(document["simulation_state"]).get("settlements"):
            found[path.name.split(".")[0]] = document
    for seed in SEEDS:
        found[f"ten settlements {seed}"] = document = ten_settlements()
        document["simulation_state"]["rng_seed"] = seed
    return found


def run(document: dict[str, Any], days: int, *, works: bool) -> dict[str, Any]:
    """One world run ``days``: what was hit and mended, and how each settlement did."""
    if not works:
        with (mock.patch.object(places, "ordered", lambda simulation, day: []),
              mock.patch.object(growth.Growth, "grow", lambda *_: None),
              mock.patch.object(public_works, "councils_choose", lambda simulation, day, ahead=0: []),
              mock.patch.object(public_works, "pick", lambda *_: ("", "", ""))):
            return run(document, days, works=True)
    document = deepcopy(document)
    simulation = document["simulation_state"]
    first = int(simulation["environment"]["absolute_minutes"]) // DAY + 1
    towns = {market: C.buildings_of(simulation, market) for market in market_trade.model_of(simulation)["settlements"]}
    out: dict[str, int] = dict.fromkeys(towns, 0)
    short: dict[str, int] = dict.fromkeys(towns, 0)
    wages: dict[str, int] = dict.fromkeys(towns, 0)
    hits: dict[str, int] = {}
    public: dict[str, int] = {}
    took: list[int] = []
    opened = unbalanced = 0
    for day in range(first, first + days):
        moved, _ = economy_day(document["simulation_state"], before=(day - 1) * DAY, after=day * DAY)
        environment = {**document["simulation_state"]["environment"], "absolute_minutes": day * DAY}
        document, _ = reduce(document, [*moved, c.WorldTicked(simulation={"environment": environment})], owned=True)
        sat, _ = close(document["simulation_state"], day=day - 1)
        document, _ = reduce(document, sat, owned=True)
        made, _ = places.places_day(document["simulation_state"], day)
        document, _ = reduce(document, made, owned=True)
        changes = [*sat, *made]
        simulation = document["simulation_state"]
        book, model = market_trade.book_of(simulation), market_trade.model_of(simulation)
        unbalanced += not coin_book.balanced(book, copper_in(simulation["player_state"]["currency"]))
        for change in changes:
            if isinstance(change, c.PlaceConditionChanged) and change.condition != "sound":
                hits[change.condition] = hits.get(change.condition, 0) + 1
            opened += isinstance(change, c.BuildingOpened)
            if isinstance(change, c.BuildingOpened) and change.row["kind"] == W.RAISE:
                kind = change.row["plan"]["building"]
                public[kind] = public.get(kind, 0) + 1
        took += [int(row["closed"]) - int(row["opened"]) for row in W.rows(book).values()
                 if row.get("closed") == day and row.get("state") == W.DONE]
        for market, stands in towns.items():
            shut = sum(out_of_use(simulation, place) for place in stands)
            out[market] += bool(stands) and shut * F.K > len(stands) * OUT_SHARE_K
            shortage = (book.get("counters") or {}).get(market, {}).get("shortage") or {}
            short[market] += any(shortage.get(group) for group in F.STAPLES)
            wages[market] += int(model["settlements"][market].get("wage_k") or 0)
    return {"buildings": sum(map(len, towns.values())), "hits": hits, "opened": opened, "public": public, "done": len(took),
            "days_each": round(sum(took) / len(took), 1) if took else 0, "unbalanced": unbalanced,
            "left": len(conditions(document["simulation_state"])), "waiting": len(W.open_rows(book)),
            "grown_k": growth.sizes(market_trade.book_of(document["simulation_state"])),
            "out_k": {market: count * F.K // days for market, count in out.items() if count},
            "short": short, "wages": wages}


def judged(name: str, document: dict[str, Any], days: int) -> dict[str, Any]:
    with_works, without = (run(document, days, works=works) for works in (True, False))
    broken = [f"{market}: over a tenth of its buildings out of use on {share} days in 1,000"
              for market, share in with_works["out_k"].items() if share > OUT_DAYS_K]
    for report in (with_works, without):
        if report["unbalanced"]:
            broken.append(f"conservation: the book does not balance on {report['unbalanced']} days")
    for market, short in with_works["short"].items():
        if short > without["short"][market] + days // 100:
            broken.append(f"{market}: staples short on {short} days, {without['short'][market]} without")
        if abs(with_works["wages"][market] - without["wages"][market]) * F.K > without["wages"][market] * WAGES_WITHIN_K:
            broken.append(f"{market}: wages more than 5% from the run without")
    sizes = with_works["grown_k"]
    broken += [f"{market}: grown to {k}" for market, k in sizes.items() if not growth.LEAST_K <= k <= growth.MOST_K]
    if name.startswith("ten") and days >= YEAR and len({sizes.get(market, F.K) for market in with_works["short"]}) == 1:
        broken.append(f"every settlement came to the same size: {sizes}")
    if name.startswith("ten") and days >= YEAR:
        raised = sum(with_works["public"].values())
        if not PUBLIC_A_YEAR[0] * days <= raised * YEAR <= PUBLIC_A_YEAR[1] * days:
            broken.append(f"{raised} public works in {days} days: outside {PUBLIC_A_YEAR} a year")
    shown = {key: value for key, value in with_works.items() if key not in {"short", "wages", "unbalanced"}}
    return {"name": name, "days": days, "settlements": len(with_works["short"]), **shown,
            "short_days": [sum(with_works["short"].values()), sum(without["short"].values())], "broken": broken}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=720)
    parser.add_argument("--world", default="")
    args = parser.parse_args()
    failed = False
    for name, document in worlds().items():
        if args.world not in name:
            continue
        report = judged(name, document, args.days)
        broken = report.pop("broken")
        failed = failed or bool(broken)
        print(("BROKEN " if broken else "ok     ") + json.dumps(report), flush=True)
        for line in broken:
            print(f"    - {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
