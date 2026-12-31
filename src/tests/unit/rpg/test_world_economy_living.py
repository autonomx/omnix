"""The world economy, phase 6 (docs/rpg/design/world-economy.md, sections 11 and 17): the living economy.

Seasons, market days and fairs derived for a world; events from pressures, long shortages and the game master, with
their effects (a fire's losses, a war levy's tax, a trade war's closed borders); the Economy activity setting; the
economy told to the writers as facts; shortage quests with their limits; price news carried by caravans and told as
the past; the narrator's market claims checked.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.economy import events, markets, market_trade, quotes, story, trade
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import world as economy_world
from app.apps.rpg.rules.interactions.gear_items import make
from app.apps.rpg.rules.quest.progress import _holds
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
CITY, VILLAGE = "location:aurelia:valecourt", "location:aurelia:starfall-village"


def _place(name: str, size: str = "", kind: str = "town", region: str = "vale") -> dict:
    land = {"kind": kind, **({"size": size} if size else {}), **({"settlement": name} if kind == "town" else {})}
    return {"name": name.title(), "region_id": region, "land": land}


def _farmland(**extra: object) -> dict:
    """A town and two villages a day's road from it (west in another region), and a village beyond the first."""
    return {"locations": {"market": _place("market", "town"), "east": _place("east", "village"),
                          "west": _place("west", "village", region="wilds"), "far": _place("far", "village")},
            "routes": [{"id": "road:east", "from": "market", "to": "east", "travel_time": "1 day"},
                       {"id": "road:west", "from": "market", "to": "west", "travel_time": "1 day"},
                       {"id": "road:far", "from": "east", "to": "far", "travel_time": "2 days"}],
            **extra}


def _founded(world: dict | None = None, genre: str = "") -> tuple[dict, dict, dict]:
    founded, book = markets.founded(world or _farmland(), {}, day=0, purse=0, genre=genre)
    model = founded["economy"]
    stands = {key: {"danger": 0, "open": True} for key in model["routes"]}
    return model, book, stands


def _with_event(book: dict, kind: str, scope: str, place: str, start: int) -> dict:
    key, row = events.record(kind, scope, place, start, "game_master")
    return {**book, B.EVENTS: {key: row}}


def _at(location: str) -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    return reduce(doc, [c.LocationChanged(location_id=location, location_name=location.rsplit(":", 1)[-1])])[0]


def _purse(doc: dict) -> int:
    return copper_in(doc["simulation_state"]["player_state"]["currency"])


# -- the calendar, derived ---------------------------------------------------------------------------------------------

def test_a_world_gets_seasons_market_days_and_fairs_unless_it_is_set_in_the_future() -> None:
    model, _, _ = _founded()
    assert model["seasonal"] == ["food"] and model["days_per_year"] == 360
    assert model["settlements"]["market"]["market_day"] in range(F.WEEK)
    assert all(model["settlements"][village].get("market_day") is None for village in ("east", "west", "far"))
    assert len(model["fairs"]) == 2 and {fair["place"] for fair in model["fairs"]} == {"market"}
    assert all(F.FAIR_DAYS <= fair["days"] <= F.FAIR_DAYS_MOST for fair in model["fairs"])
    future, _, _ = _founded(genre="sci-fi")
    assert future["seasonal"] == [] and not events.season_starts(future, 0)  # no harvests where nothing is grown


def test_the_seasons_swing_gently_and_a_year_stays_balanced() -> None:
    assert min(F.SEASONAL_K.values()) >= 900 and max(F.SEASONAL_K.values()) <= 1150
    model, book, stands = _founded()
    after = economy_world.advance(model, book, 1, 360, stands)
    assert B.balanced(after, 0)
    for row in after["ledger"]["days"]:
        assert row["before"] - row["sunk"] - row["out"] == row["after"]


# -- events -----------------------------------------------------------------------------------------------------------

def test_a_grave_pressure_raises_its_event_in_its_region_and_a_mild_one_does_not() -> None:
    model, book, stands = _founded()
    grave = [{"pressure_id": "p:plague", "region": "vale", "kind": "plague", "severity": 100}]
    after = economy_world.advance(model, book, 1, 90, stands, pressures=grave)
    raised = [row for row in after[B.EVENTS].values() if row["source"] == "pressure"]
    assert raised and {(row["kind"], row["scope"], row["place"]) for row in raised} == {("plague", "region", "vale")}
    mild = [{**grave[0], "severity": events.PRESSURE_THRESHOLD - 1}]
    calm = economy_world.advance(model, book, 1, 90, stands, pressures=mild)
    assert not [row for row in calm.get(B.EVENTS, {}).values() if row["source"] == "pressure"]
    assert B.balanced(after, 0)


def test_a_fire_burns_a_share_of_the_markets_stock_on_its_first_day() -> None:
    model, book, stands = _founded()
    plain = economy_world.advance(model, book, 1, 1, stands)
    burnt = economy_world.advance(model, _with_event(book, "fire", events.SETTLEMENT, "market", 1), 1, 1, stands)

    def stock(after: dict) -> int:
        return sum(int(count) for holder, row in after[B.HOLDERS].items() if holder.startswith("holder:market:")
                   for count in row.get(B.COUNTS, {}).get("market", {}).values())

    assert stock(burnt) < stock(plain) and B.balanced(burnt, 0)
    assert any(row["kind"] == "event_started" and row["what"] == "fire" for row in burnt[B.NOTABLE])


def test_a_war_levy_adds_to_the_tax_and_a_trade_war_shuts_its_regions_roads() -> None:
    model, book, stands = _founded()
    levy = _with_event(book, "war_levy", events.REGION, "vale", 1)[B.EVENTS]
    assert events.tax_add_k(model, levy, "market", 2) == 50 and events.tax_add_k(model, levy, "west", 2) == 0
    shut = _with_event(book, "trade_war", events.REGION, "wilds", 1)
    assert events.closed_regions(shut[B.EVENTS], 2) == {"wilds"}
    west = {route_id for route_id, route in model["routes"].items() if "west" in (route["a"], route["b"])}
    assert west
    crossed = lambda after: [row for row in after[B.CARAVANS].values() if row.get("route") in west]  # noqa: E731
    assert not crossed(economy_world.advance(model, shut, 1, 20, stands))  # none crosses while it lasts
    assert crossed(economy_world.advance(model, book, 1, 20, stands))


def test_the_economy_activity_setting_scales_the_caravans() -> None:
    model, book, stands = _founded()
    quiet = economy_world.advance(model, book, 1, 60, stands, activity_k=50)
    busy = economy_world.advance(model, book, 1, 60, stands, activity_k=150)
    moved = lambda after: int(after["ledger"]["moved"].get("holders>caravans") or 0)  # noqa: E731
    assert moved(quiet) <= moved(busy)
    assert B.balanced(quiet, 0) and B.balanced(busy, 0)



def test_an_event_placed_nowhere_is_the_worlds_even_beside_a_settlement_of_no_region() -> None:
    doc = _at(CITY)
    settlements = doc["simulation_state"]["world_model"]["economy"]["settlements"]
    settlements[sorted(settlements)[0]]["region"] = ""
    folded = events.fold_event(doc, {"kind": "war_levy", "place": ""})
    assert not folded.refused, folded.refused
    after, _ = reduce(doc, folded.changes)
    assert after["simulation_state"]["world_economy"][B.EVENTS][folded.changes[0].event_id]["scope"] == "world"

def test_the_game_masters_event_is_checked_and_one_a_week() -> None:
    doc = _at(CITY)
    folded = events.fold_event(doc, {"kind": "fire", "place": CITY})
    assert not folded.refused and folded.changes[0].type == "economic_event_started"
    after, _ = reduce(doc, folded.changes)
    started = after["simulation_state"]["world_economy"][B.EVENTS][folded.changes[0].event_id]
    assert started["source"] == "game_master" and started["start"] == market_trade.today(doc["simulation_state"]) + 1
    assert "already" in events.fold_event(after, {"kind": "fire", "place": CITY}).refused
    assert "this week" in events.fold_event(after, {"kind": "boom", "place": VILLAGE}).refused
    assert events.fold_event(doc, {"kind": "flood", "place": CITY}).refused
    assert events.fold_event(doc, {"kind": "fire", "place": "nowhere"}).refused
    assert "does not happen" in events.fold_event(doc, {"kind": "trade_war", "place": CITY}).refused
    try:  # the reducer refuses the same event twice
        reduce(after, folded.changes)
    except Exception as error:  # noqa: BLE001
        assert "event" in str(error)
    else:
        raise AssertionError("an event started twice")


def test_the_direction_call_offers_economic_events_only_with_an_economy_and_drops_wrong_ones() -> None:
    from app.apps.rpg.narration.game_master import direction_call

    doc = _at(CITY)
    simulation = doc["simulation_state"]
    assert "gm_economic_event" in direction_call._kinds(simulation)
    told = direction_call._economy(simulation)
    assert told["event_kinds"] == sorted(set(events.KINDS) - set(events.OF_NATURE)) and told["regions"]
    kept, dropped = direction_call.checked(doc, [
        {"kind": "gm_economic_event", "payload": {"kind": "fire", "place": CITY, "told": "Smoke over the roofs."}},
        {"kind": "gm_economic_event", "payload": {"kind": "flood", "place": CITY}},
        {"kind": "gm_economic_event", "payload": {"kind": "fire", "place": "location:nowhere"}}])
    assert [row["payload"]["kind"] for row in kept] == ["fire"]
    assert dropped == ["gm_economic_event: no flood can begin there", "gm_economic_event: no such place in the economy"]
    bare = {**simulation, "world_economy": {}}
    assert "gm_economic_event" not in direction_call._kinds(bare) and direction_call._economy(bare) == {}


# -- the economic story -----------------------------------------------------------------------------------------------

def _short_of_grain(doc: dict, days: int = F.SHORT_QUEST_DAYS) -> dict:
    """The city short of grain ``days`` running, a baker in its square and its grain gone."""
    simulation = doc["simulation_state"]
    book, model = simulation["world_economy"], simulation["world_model"]["economy"]
    book.setdefault(B.COUNTERS, {}).setdefault(CITY, {})["shortage"] = {"food": days}
    simulation["world_model"]["npcs"]["npc:baker"] = {"name": "Bryn", "role": "baker", "location_id": CITY}
    for holder in quotes.retail_holders(model, CITY, "goods:food"):
        book[B.HOLDERS][holder][B.COUNTS].setdefault(CITY, {})["goods:food"] = 0
    return doc


def test_the_writers_hear_the_regions_shortages_events_and_closed_routes_as_facts() -> None:
    doc = _short_of_grain(_at(CITY))
    simulation = doc["simulation_state"]
    doc, _ = reduce(doc, events.fold_event(doc, {"kind": "boom", "place": CITY}).changes)
    later = {**doc["simulation_state"], "environment": {
        **doc["simulation_state"].get("environment", {}),
        "absolute_minutes": 24 * 60 * (market_trade.today(simulation) + 2)}}
    told = story.facts(later)
    assert {"good": "grain", "where": "Valecourt", "days": F.SHORT_QUEST_DAYS} in told["short"]
    assert {"what": "a boom", "where": "Valecourt"} in told["events"]
    assert CITY in told["places"] and "closed_routes" in told
    assert story.facts({**simulation, "world_economy": {}}) == {}


def test_a_shortage_raises_a_quest_with_its_limits_and_bringing_the_goods_pays_from_the_seller() -> None:
    doc = _short_of_grain(_at(CITY))
    assert story.shortage_offers(_short_of_grain(_at(CITY), days=1)["simulation_state"]) == ([], [])  # not yet
    changes, lines = story.shortage_offers(doc["simulation_state"])
    # the shortage is also an open opportunity a broker's board may list (guilds-and-fixers.md, 5)
    assert [change.type for change in changes] == ["opportunity_registered", "quest_offered"] and "Bryn" in lines[0]
    quest = changes[1].quest
    asked = quest[story.SOURCE]
    assert quest["giver_id"] == "npc:baker" and asked["group"] == "food" and 0 < asked["units"] <= F.SHORT_QUEST_MOST
    doc, _ = reduce(doc, changes)
    assert story.shortage_offers(doc["simulation_state"]) == ([], [])  # one open in the region
    simulation = doc["simulation_state"]
    added = make(simulation, asked["definition"], quantity=asked["units"],
                 fallback={**markets.derived_good("food"), "type": "goods"})
    doc, _ = reduce(doc, [added])
    step = quest["steps"][0]["all_of"]
    assert _holds(step[1], doc["simulation_state"], [], {}) and step[0] == {"talk": "npc:baker"}
    book = doc["simulation_state"]["world_economy"]
    cash, start = B.cash_of(book, asked["owner"]), _purse(doc)
    settled, said = story.supplied(doc["simulation_state"], quest)
    doc, _ = reduce(doc, settled)
    book = doc["simulation_state"]["world_economy"]
    paid = _purse(doc) - start
    assert paid > 0 and B.cash_of(book, asked["owner"]) == cash - paid and "paid" in said
    assert quotes.count_of(book, asked["owner"], CITY, asked["definition"]) == asked["units"]
    assert B.balanced(book, _purse(doc))


def test_an_untaken_shortage_quest_lapses_and_the_market_waits_a_week_to_ask_again() -> None:
    doc = _short_of_grain(_at(CITY))
    doc, _ = reduce(doc, story.shortage_offers(doc["simulation_state"])[0])
    simulation = doc["simulation_state"]
    later = {**simulation, "environment": {**simulation.get("environment", {}),
                                           "absolute_minutes": 24 * 60 * (market_trade.today(simulation) + 1)}}
    lapsed, _ = story.shortage_offers(later)
    assert [change.status for change in lapsed] == ["expired"]
    doc, _ = reduce(doc, lapsed)
    assert story.shortage_offers(doc["simulation_state"]) == ([], [])  # the market and group cool down


def test_price_news_is_told_as_the_past_with_its_age_and_forgotten_in_time() -> None:
    doc = _at(CITY)
    simulation = doc["simulation_state"]
    today = market_trade.today(simulation)
    simulation["world_economy"].setdefault(B.COUNTERS, {})[story.NEWS] = {CITY: {VILLAGE: {
        "day": today - 8, "teller": "a carter for the food stall", "prices": {"goods:food": 3},
        "levels": {"goods:food": 700}}}}
    line = story.news_line(simulation, CITY)
    assert line.startswith("Word from Starfall Village, brought by a carter for the food stall a week ago:")
    assert "was cheap there" in line
    outcome = trade.buy(simulation)
    assert outcome is not None and any(text.startswith("Word from") for text in outcome.lines)
    simulation["world_economy"][B.COUNTERS][story.NEWS][CITY][VILLAGE]["day"] = today - F.NEWS_KEPT_DAYS - 1
    assert story.news_line(simulation, CITY) == ""


def test_a_worlds_own_wares_by_place_are_what_its_towns_trade() -> None:
    """The Vesper-9 playthrough: five districts of one city made every ware alike, so each held the same stock at the
    same price, and no caravan ever set out. A world says what each place makes and how rich it is (section 25)."""
    from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections

    towns = {"locations": {name: _place(name, "town") for name in ("market", "east")},
             "routes": [{"id": "road:east", "from": "market", "to": "east", "travel_time": "1 day"}]}
    model, book, stands = _founded(towns)
    assert not economy_world.advance(model, book, 1, 90, stands).get(B.CARAVANS)
    sections, findings = parse_play_sections({"economy": {"settlements": [
        {"settlement": "market", "makes": ["cloth", "luxury"]},
        {"settlement": "east", "wealth": "poor", "makes": ["tools", "medicine"]},
        {"settlement": "east", "makes": ["swords"]}]}})
    assert [finding.split(":")[1] for finding in findings] == ["economy.settlements[2]"]
    rows = [row.model_dump(mode="json", exclude_none=True) for row in sections.settlements]
    model, book, stands = _founded({**towns, markets.WORLD_SETTLEMENTS: rows})
    market, east = model["settlements"]["market"], model["settlements"]["east"]
    assert market["received"] == ["medicine", "tools"] and "maker:market:goods:tools" not in model["holders"]
    assert (market["class"], east["class"], east["received"]) == ("common", "poor", ["cloth"])  # the poor buy no luxury
    after = economy_world.advance(model, book, 1, 90, stands)
    assert after["ledger"][B.LEDGER_TRIPS]["caravan_arrived"] > 0 and after[B.COUNTERS][story.NEWS]


def test_a_trader_can_say_what_the_market_makes_and_what_its_neighbours_buy_in() -> None:
    simulation = _at(CITY)["simulation_state"]
    market_trade.model_of(simulation)["routes"] = {f"route:{VILLAGE}|{CITY}": {"a": VILLAGE, "b": CITY, "days": 2}}
    told = " ".join(story.trade_told(simulation))
    assert "(costs " in told and ", sells for " in told
    assert told.startswith("Trade goods in ") and "Made here: " in told and "Starfall Village, 2 days off by caravan, makes " in told
    assert "No caravan has brought word of prices elsewhere lately." in told
    assert story.trade_told(_at("location:nowhere")["simulation_state"]) == ["There is no market here to trade in."]
    book = market_trade.book_of(simulation)
    book[B.CARAVANS] = {"caravan:1": {"state": "travelling", "origin": CITY, "destination": VILLAGE, "load": {"goods:cloth": 6},
                                      "departed": market_trade.today(simulation)}}
    assert "A caravan left here for Starfall Village today with 6 " in " ".join(story.trade_told(simulation))
    assert story.goods_priced(simulation, "What does cloth sell for here?") == ("goods:cloth",)
    for text in ("What do you know of cloth?", "I sell the cloth here.", "How much for a cloth cap?"):
        assert story.goods_priced(simulation, text) == (), text
    [line] = story.trade_told(simulation, only=("goods:cloth",))
    assert "cloth (" in line and "sells for" in line and "Made here" not in line
    alone = story.trade_told(simulation, caravans=True)  # "Are there any caravans on the road?" got every price too
    assert len(alone) == 2 and alone[0].startswith("A caravan left here for Starfall Village today with 6 ")
    book[B.CARAVANS] = {}
    assert story.trade_told(simulation, caravans=True)[0] == "No caravan is on the road to or from here today."
    assert story.asked_of_caravans("Are there any caravans on the road?") and story.asked_of_caravans("When is the next caravan due?")
    assert not story.asked_of_caravans("What goods could I send by caravan for a profit?")
    for text in ("Which caravans run through here?", "What goods are cheap here that I could sell for a profit in another district?",
                 "Which trade goods does the next town want?"):
        assert story.asked_of_trade(text), text
    for text in ("I sell the goods in the next town.", "Do you sell food?", "What do you know of the other district?"):
        assert not story.asked_of_trade(text), text


def test_where_a_thing_is_sold_or_hired_names_who_here_has_it() -> None:
    simulation = _at(CITY)["simulation_state"]
    cloth = trade.where_sold(simulation, "Where can I buy some cloth?")
    assert cloth and all("cloth" in offer for offer in cloth)
    assert "offers: Cloth (" in " ".join(trade.offers_told(simulation, cloth))
    mule = trade.where_sold(simulation, "Who hires out a pack mule for a day?")
    assert all("hire" in offer for offer in mule)
    arms = trade.where_sold(simulation, "Where can I buy a better weapon?")  # its seller stood a few steps away, unsaid
    assert arms and set(arms) == set(trade.where_sold(simulation, "Who sells weapons here?"))
    told = " ".join(trade.offers_told(simulation, arms))
    assert "damage" in told and "Jerkin" not in told
    for text in ("Where can I hire some cloth?", "I buy some cloth.", "Where can I find a dragon?", "Is the cloth good?"):
        assert trade.where_sold(simulation, text) == (), text


def test_caravans_carry_the_word_of_their_origins_prices() -> None:
    model, book, stands = _founded()
    after = economy_world.advance(model, book, 1, 120, stands)
    word = after[B.COUNTERS][story.NEWS]
    assert word and all(row["teller"] and row["prices"] and len(row["prices"]) <= F.NEWS_MOST
                        for heard in word.values() for row in heard.values())
    for heard in word.values():
        for row in heard.values():
            assert all(level <= F.NEWS_CHEAP_K or level >= F.NEWS_DEAR_K for level in row["levels"].values())


def test_the_narrators_market_claims_are_checked_by_the_good_named() -> None:
    words = {"short": ["food", "grain"], "plenty": ["timber"], "steady": ["cloth"]}
    assert story.wrong_claims("Grain is scarce this week.", words) == []
    assert story.wrong_claims("Cloth is hard to come by.", words) == ["cloth is not short here"]
    assert story.wrong_claims("There is plenty of grain on the stalls.", words) == ["grain is short here"]
    assert story.wrong_claims("Timber is piled high by the gate.", words) == []
    assert story.wrong_claims("A short walk to the well.", words) == []  # no good named
    assert story.wrong_claims("Your food is running low; you should eat soon.", words) == []  # the hero's own
    assert story.wrong_claims("Cloth is running low at the stalls.", words) == ["cloth is not short here"]
    assert story.wrong_claims("Timber is cheap in town, but cloth is scarce.", words) == ["cloth is not short here"]
    assert story.wrong_claims("Timber is cheap, cloth scarce at the market.", words) == ["cloth is not short here"]
    assert story.wrong_claims("The stalls are short of cloth.", words) == ["cloth is not short here"]
    listed = {"short": ["grain"], "plenty": [], "steady": ["salt", "cloth", "wine"]}
    assert story.wrong_claims("The market is short of salt, cloth and wine.", listed) == [
        "cloth is not short here", "salt is not short here", "wine is not short here"]
    assert story.wrong_claims("Grain, cloth and salt are scarce at the stalls.", listed) == [
        "cloth is not short here", "salt is not short here"]
    for denied in ("Cloth is no longer scarce at the market.", "The merchant is not short of cloth."):
        assert story.wrong_claims(denied, words) == [], denied
    contrast = {"short": ["cloth"], "plenty": ["grain"], "steady": ["bread"]}
    for right in ("The stalls are short of cloth, plenty of grain.", "The stalls are short of cloth and plenty of grain."):
        assert story.wrong_claims(right, contrast) == [], right
    assert story.wrong_claims("Bread is scarce at the stalls, and the baker won't say why.", contrast) == [
        "bread is not short here"]
    for ordinary in ("You are running low on food here.", "You are in want of water; the well here is dry.",
                     "Your pack's food is running low, and the stalls are closing.",
                     "Here, the townsfolk have plenty to say about the grain."):
        assert story.wrong_claims(ordinary, words) == [], ordinary
    doc = _short_of_grain(_at(CITY))
    told = story.market_words(doc["simulation_state"])
    assert "grain" in told["short"] and "grain" not in told["steady"]
