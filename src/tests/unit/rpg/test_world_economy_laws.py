"""The world economy, phase 4 (docs/rpg/design/world-economy.md, section 12): law and public finances.

The derived market tax and a treasury's watch; the tax on every retail sale, passed to the treasury, and the treasury
spending over its reserve on repairs; authored laws checked against the markets; bans, monopolies and embargoes in
the markets and on the roads; customs on caravans and on the hero; the hero's tax and licence; and the world's
``economy.laws`` section.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections
from app.apps.rpg.rules.economy import carrying, laws, markets, trade
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import world as economy_world
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
CITY = "location:aurelia:valecourt"


def _place(name: str, size: str = "", kind: str = "town", region: str = "vale", site: str = "") -> dict:
    land = {"kind": kind, **({"size": size} if size else {}), **({"site": site} if site else {}),
            **({"settlement": name} if kind == "town" else {})}
    return {"name": name.title(), "region_id": region, "land": land}


def _farmland(**extra: object) -> dict:
    """A town and two villages a day's road from it (west in another region), and a village beyond the first."""
    return {"locations": {"market": _place("market", "town"), "east": _place("east", "village"),
                          "west": _place("west", "village", region="wilds"), "far": _place("far", "village")},
            "routes": [{"id": "road:east", "from": "market", "to": "east", "travel_time": "1 day"},
                       {"id": "road:west", "from": "market", "to": "west", "travel_time": "1 day"},
                       {"id": "road:far", "from": "east", "to": "far", "travel_time": "2 days"}],
            **extra}


def _year(world: dict, days: int = 120, **danger: int) -> tuple[dict, dict, dict]:
    founded, book = markets.founded(world, {}, day=0, purse=0)
    model = founded["economy"]
    stands = {key: {"danger": danger.get(key.split("|")[-1], 0), "open": True} for key in model["routes"]}
    return model, book, economy_world.advance(model, book, 1, days, stands)


def _moved(book: dict, key: str) -> int:
    return int(book["ledger"]["moved"].get(key) or 0)


# -- the derived laws and the treasury --------------------------------------------------------------------------------

def test_a_world_with_no_laws_taxes_its_towns_and_pays_a_watch_from_it() -> None:
    founded, book = markets.founded(_farmland(), {}, day=0, purse=0)
    model = founded["economy"]
    assert [row["id"] for row in model["laws"]] == ["law:market_tax:market"]
    town, village = model["settlements"]["market"], model["settlements"]["east"]
    assert town["tax_k"] == F.MARKET_TAX_K and village["tax_k"] == 0
    assert town["guards"] == town["households"] * F.GUARDS_K // F.K > 0 and village["guards"] == 0
    kept = F.half_up(F.TREASURY_START_DAYS * town["guards"] * town["wage_k"], F.K)
    assert B.cash_of(book, B.treasury_of("market")) == kept and B.cash_of(book, B.treasury_of("east")) == 0
    assert B.balanced(book, 0)


def test_every_retail_sale_pays_the_tax_and_the_treasury_spends_over_its_reserve() -> None:
    model, _, after = _year(_farmland())
    assert B.balanced(after, 0)
    for row in after["ledger"]["days"]:
        assert row["before"] - row["sunk"] - row["out"] == row["after"]
    assert _moved(after, "holders>treasuries") > 0  # the sellers pass the tax on
    assert _moved(after, "treasuries>households") > 0  # its watch's wages, and repairs over its reserve
    reserve = F.half_up(F.TREASURY_RESERVE_DAYS * model["settlements"]["market"]["guards"]
                        * model["settlements"]["market"]["wage_k"], F.K)
    assert B.cash_of(after, B.treasury_of("market")) <= reserve


def test_a_taxed_buyer_gets_fewer_units_for_the_same_cash() -> None:
    founded, book = markets.founded(_farmland(), {}, day=0, purse=0)
    model = founded["economy"]
    free = dict(model, settlements={**model["settlements"], "market": {**model["settlements"]["market"], "tax_k": 0}})
    taxed_run, free_run = economy_world._Day(model, book), economy_world._Day(free, book)
    for run in (taxed_run, free_run):
        refs = run.references("market")
        run.book["households"][B.households_of("market")]["cash"] = 200
        run.buy(B.households_of("market"), "market", ["goods:food"], 10_000, refs, keep=False)
    assert taxed_run.cash(B.treasury_of("market")) > B.cash_of(book, B.treasury_of("market"))
    assert free_run.cash(B.treasury_of("market")) == B.cash_of(book, B.treasury_of("market"))


# -- authored laws ----------------------------------------------------------------------------------------------------

def test_authored_laws_are_checked_against_the_markets() -> None:
    places = {"market": {"size": "town", "region": "vale"}}
    good, why = laws.checked({"kind": "market_tax", "place": "market", "rate": 0.1}, places)
    assert not why and good["rate_k"] == 100
    assert laws.checked({"kind": "market_tax", "place": "market", "rate": 0.9}, places)[0]["rate_k"] == F.LAW_RATE_MOST_K
    for row, refused in (({"kind": "tithe", "place": "market"}, "no law kind"),
                         ({"kind": "ban", "place": "nowhere", "group": "arms"}, "no market"),
                         ({"kind": "customs", "place": "market", "rate": 0.1}, "for a faction"),
                         ({"kind": "licence", "place": "market"}, "with a price"),
                         ({"kind": "ban", "place": "market"}, "names a group"),
                         ({"kind": "monopoly", "place": "market", "group": "food"}, "one holder"),
                         ({"kind": "embargo", "place": "market"}, "names a faction")):
        assert refused in laws.checked(row, places)[1], row
    # a world that writes laws plays them, and no default tax beside them
    written = laws.derive({"economy_laws": [{"kind": "licence", "place": "market", "price": 50}]}, places)
    assert [row["kind"] for row in written] == ["licence"]


def test_a_ban_takes_the_good_out_of_the_market() -> None:
    world = _farmland(economy_laws=[{"kind": "ban", "place": "east", "group": "cloth"},
                                    {"kind": "market_tax", "place": "market", "rate": 0.05}])
    founded, _ = markets.founded(world, {}, day=0, purse=0)
    model = founded["economy"]
    assert "cloth" not in model["settlements"]["east"]["accept"]
    assert "holder:east:cloth" not in model["holders"]
    assert "cloth" in model["settlements"]["west"]["accept"]


def test_a_monopoly_keeps_others_caravans_from_selling_the_good_there() -> None:
    plain = _year(_farmland(), days=60)[2]
    carried = {caravan["destination"] for caravan in plain["caravans"].values() if "goods:food" in caravan["load"]}
    assert "market" in carried  # the villages feed the town
    world = _farmland(economy_laws=[{"kind": "monopoly", "place": "market", "group": "food",
                                     "holder": "holder:market:food"},
                                    {"kind": "market_tax", "place": "market", "rate": 0.05}])
    _, _, after = _year(world, days=60)
    assert not [row for row in after["caravans"].values()
                if row["destination"] == "market" and "goods:food" in row["load"]]
    assert B.balanced(after, 0)


def test_an_embargo_stops_caravans_between_the_factions_markets() -> None:
    watch = [{"location_id": "market", "npc_ids": ["guard"], "group_id": "group:guild"}]
    world = _farmland(watch=watch, economy_laws=[{"kind": "embargo", "place": "east", "faction": "group:guild"},
                                                 {"kind": "market_tax", "place": "market", "rate": 0.05}])
    model, _, after = _year(world, days=60)
    assert model["settlements"]["market"]["faction"] == "group:guild"
    routes_used = after["ledger"]["caravans"]["routes"]
    assert "route:east|market" not in routes_used and routes_used.get("route:market|west")


def test_customs_on_a_caravan_go_to_the_factions_treasury_and_back_to_its_markets() -> None:
    watch = [{"location_id": "west", "npc_ids": ["reeve"], "group_id": "group:lord"}]
    world = _farmland(watch=watch, economy_laws=[
        {"kind": "customs", "region": "wilds", "faction": "group:lord", "rate": 0.1},
        {"kind": "market_tax", "place": "market", "rate": 0.05}])
    _, book, after = _year(world, days=60)
    assert B.treasury_of("group:lord") in book["treasuries"]
    paid = [row for row in after["caravans"].values() if row.get("customs")]
    assert paid and all(row["origin"] != "west" for row in paid)  # paid entering the wilds, not leaving them
    assert _moved(after, "holders>treasuries") > 0
    assert B.cash_of(after, B.treasury_of("group:lord")) == 0  # spent on its markets' households the same day
    assert B.balanced(after, 0)


def test_a_town_treasury_pays_the_guards_of_its_caravans_on_a_dangerous_road() -> None:
    _, _, after = _year(_farmland(), days=120, west=60)
    assert _moved(after, "treasuries>caravans") > 0
    assert B.balanced(after, 0)


# -- the hero ---------------------------------------------------------------------------------------------------------

def _in_city(tax_k: int | None = None) -> dict:
    """The hero in Aurelia's city, with the fixture's purse (16 silver); ``tax_k`` the city market's tax."""
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    doc = reduce(doc, [c.LocationChanged(location_id=CITY, location_name="Valecourt")])[0]
    if tax_k is not None:
        doc["simulation_state"]["world_model"]["economy"]["settlements"][CITY]["tax_k"] = tax_k
    return doc


def _purse(doc: dict) -> int:
    return copper_in(doc["simulation_state"]["player_state"]["currency"])


def test_the_hero_pays_the_city_markets_tax_and_the_seller_passes_it_on() -> None:
    doc = _in_city(tax_k=400)  # grain is cheap: a high tax shows on a few units
    book = doc["simulation_state"]["world_economy"]
    treasury = B.treasury_of(CITY)
    outcome = trade.buy(doc["simulation_state"], "goods:food", quantity=3)
    assert outcome is not None and outcome.kind == "bought", outcome
    moved = next(change for change in outcome.changes if change.type == "market_goods_moved")
    tax = moved.transfers[0]["amount"]
    paid = -next(change for change in outcome.changes if change.type == "purse_changed").delta_copper
    assert moved.transfers[0]["to"] == treasury and tax == laws.tax_on(paid - tax, 400) > 0
    assert "the market's tax" in outcome.lines[0]
    after, _ = reduce(doc, outcome.changes)
    assert B.cash_of(after["simulation_state"]["world_economy"], treasury) == B.cash_of(book, treasury) + tax
    assert B.balanced(after["simulation_state"]["world_economy"], _purse(after))


def _licensed(doc: dict, price: int) -> dict:
    profile = doc["simulation_state"]["world_model"]["economy"]
    profile["laws"] = [*profile["laws"], {"id": "law:licence:city", "kind": "licence", "place": CITY, "region": "",
                                          "price": price}]
    return doc


def test_a_licence_is_bought_with_the_first_trade_and_refused_when_the_purse_is_short() -> None:
    poor = _licensed(_in_city(), 500)
    refused = trade.buy(poor["simulation_state"], "goods:food", quantity=1)
    assert refused is not None and refused.refused and "needs its licence" in refused.lines[0]
    doc = _licensed(_in_city(), 50)
    outcome = trade.buy(doc["simulation_state"], "goods:food", quantity=1)
    assert outcome is not None and outcome.kind == "bought", outcome
    assert outcome.lines[0].startswith("You buy the market's licence")
    assert [change.type for change in outcome.changes][:2] == ["purse_changed", "licence_bought"]
    after, _ = reduce(doc, outcome.changes)
    assert after["simulation_state"]["world_economy"]["licences"] == [CITY]
    assert B.balanced(after["simulation_state"]["world_economy"], _purse(after))
    again = trade.buy(after["simulation_state"], "goods:food", quantity=1)
    assert again is not None and again.kind == "bought" and "licence" not in " ".join(again.lines)


def test_the_hero_pays_customs_on_the_goods_carried_into_a_region() -> None:
    doc = _in_city()
    bought = trade.buy(doc["simulation_state"], "goods:food", quantity=5)
    doc, _ = reduce(doc, bought.changes)
    simulation = doc["simulation_state"]
    locations = simulation["world_model"]["locations"]
    region = locations[CITY]["region_id"]
    away = next(key for key, row in sorted(locations.items()) if row.get("region_id") not in ("", None, region))
    profile = simulation["world_model"]["economy"]
    profile["laws"] = [*profile["laws"], {"id": "law:customs:x", "kind": "customs", "place": "", "faction": "group:x",
                                          "region": locations[away]["region_id"], "rate_k": 100}]
    simulation["world_economy"]["treasuries"][laws.treasury_of_faction("group:x")] = {"cash": 0}
    changes, lines = laws.hero_customs(simulation, CITY, away)
    assert len(changes) == 1 and changes[0].delta_copper == -F.share(carrying.worth(simulation), 100) and "customs" in lines[0]
    assert laws.hero_customs(simulation, away, away) == ([], [])  # within one region: nothing
    after, _ = reduce(doc, changes)
    assert B.balanced(after["simulation_state"]["world_economy"], _purse(after))


# -- authoring --------------------------------------------------------------------------------------------------------

def test_the_worlds_economy_laws_section_is_parsed_and_a_bad_row_named() -> None:
    sections, findings = parse_play_sections({"economy": {"laws": [
        {"kind": "market_tax", "place": "market", "rate": 0.08}, {"kind": "tithe", "place": "market"},
        {"kind": "ban", "group": "arms"}]}})
    assert [row.kind for row in sections.laws] == ["market_tax"]
    assert any(finding.startswith("play_section_invalid:economy.laws[1]") for finding in findings)
    assert any(finding.startswith("play_section_invalid:economy.laws[2]") for finding in findings)
