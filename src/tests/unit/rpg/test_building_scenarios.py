"""Scenarios of docs/rpg/design/building-and-places.md, section 16, that no one rule's tests cover, and what the code's
review found: works that end together, places outside every settlement, thin markets and thin treasuries, long waits,
and a district's buildings."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.economy import livelihood, property as own, works as W, world as economy_world
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy.works_day import Works
from app.apps.rpg.rules.places import (
    authored, condition as C, dealings as D, grounds, known as K, lying, midnight, raising, works as P,
)
from app.apps.rpg.rules.places.orders import OF_KIND
from app.apps.rpg.rules.word.world import places_word
from app.apps.rpg.session.campaign_state import CURRENT_SCHEMA_VERSION, upcast_campaign_document
from app.apps.rpg.world.map_atlas_assembler import INTERIOR_PREFIX, region_map_id
from app.apps.rpg.world.map_drawn import drawn_maps
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_aspirations_getting_there import _lesson
from tests.unit.rpg.test_building_bought import _bought
from tests.unit.rpg.test_building_dealings import _funded, _hurt, _played, _rich
from tests.unit.rpg.test_building_orders import LOTS, _act, _asking, _money, _ordered
from tests.unit.rpg.test_building_told import _begun, _there
from tests.unit.rpg.test_building_works import COUNCIL, FIRST, _opened, _with_work
from tests.unit.rpg.test_drawn_maps import CITY_LORE, _city
from tests.unit.rpg.test_world_economy import _founded
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import any_hurt, condition_of

TREASURY = f"treasury:{w.TOWN}"
MILL = "loc:t:mill"


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


# -- works that end together ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("extra", [200, 600, 1200])
def test_two_works_ended_by_one_fact_sell_to_a_seller_for_no_more_than_they_have(extra: int) -> None:
    doc, keys = w.document(), []
    for place in (w.BARN, w.HALL):
        doc = w.hurt(doc, place, "ruined")
    for place in (w.BARN, w.HALL):
        doc, key, _ = _opened(doc, TREASURY, place=place, scale_k=900)
        row = w.works(doc)[key]
        goods = {group: next(iter(row["base"][group].items())) for group in row["needs"]["goods"]}
        stock = {good: row["needs"]["goods"][group] // price for group, (good, price) in goods.items()}
        doc = w.made(doc, c.BuildingGiven(work_id=key, by=B.HERO, goods=dict(row["needs"]["goods"]), stock=stock))
        keys.append(key)
    seller = w.book(doc)["holders"][f"holder:{w.TOWN}:timber"]
    seller["cash"] = seller.get("cash", 0) + extra
    w.book(doc)["ledger"]["base"] += extra
    sound = [c.PlaceConditionChanged(place_id=place, condition="sound", cause="author", day=4) for place in (w.BARN, w.HALL)]
    doc = w.made(doc, *sound)
    changes, _ = P.answered(w.sim(doc), sound, 4)
    after = w.made(doc, *changes)  # it was refused: the second asked the same seller for coin they had just paid
    assert w.balanced(after) and [w.works(after)[key]["state"] for key in keys] == [W.ABANDONED] * 2


# -- what is remembered -----------------------------------------------------------------------------------------------
def test_a_place_the_hero_worked_on_stays_known_to_them() -> None:
    doc, key = _begun(TREASURY, 0)
    doc = w.made(doc, c.BuildingGiven(work_id=key, by=B.HERO, hours=3))
    assert w.BARN in K.known_unseen(w.sim(doc))
    doc = w.day_passed(doc, 13)[0]
    assert not w.works(doc)[key].get("helped") and w.BARN in K.known_unseen(w.sim(doc))
    ended = W.short({**w.works(doc)[key], "state": W.DONE, "closed": 13})
    w.book(doc)["works"][key] = ended
    assert w.BARN in K.known_unseen(w.sim(doc))
    other, _ = _begun(TREASURY, 20)
    assert w.BARN not in K.known_unseen(w.sim(other))


def _nothing_over(monkeypatch) -> None:
    monkeypatch.setattr(economy_world._Day, "treasury_surplus", lambda *_: 0)
    monkeypatch.setattr(economy_world._Day, "surplus", lambda *_: 0)


def test_a_clearing_that_waits_for_its_place_is_not_forgotten() -> None:
    done = {f"work:town:{n}": {"kind": W.REPAIR, "settlement": "town", "state": W.DONE, "closed": n} for n in range(1, 60)}
    done["work:town:1"]["kind"] = done["work:town:2"]["kind"] = W.CLEAR
    done["work:town:2"]["state"] = W.ABANDONED
    gone = W.dropped({B.WORKS: done}, 90)
    assert "work:town:1" not in gone and "work:town:2" in gone


def test_a_repair_the_hero_paid_for_is_said_without_naming_an_owner() -> None:
    doc, key = _begun(B.HERO, 0)
    doc = w.made(doc, c.PlaceConditionChanged(place_id=w.BARN, condition="sound", cause="repair", day=13))
    ended = {key: {**w.works(doc)[key], "state": W.DONE, "closed": 12, "given": {}}}
    changed = [c.PlaceConditionChanged(place_id=w.BARN, condition="sound", cause="repair", day=13)]
    made, _ = places_word(w.sim(doc), changed, ended, day=13)
    texts = [change.word["text"] for change in made if isinstance(change, c.WordMade)]
    assert texts and all("whole again" in text and "owner" not in text for text in texts)


def test_a_surplus_nobody_adds_to_runs_out(monkeypatch) -> None:
    model, book = _with_work("treasury:town")
    book, seen = {**book, B.SURPLUS: {"town": 40}, B.WORKS: {}}, [40]
    _nothing_over(monkeypatch)
    for day in range(1, 200):
        book = economy_world.advance(model, book, day, day, grounds=replace(COUNCIL, develop_k=100))
        seen.append(book[B.SURPLUS]["town"])
        if not seen[-1]:
            break
    assert seen[-1] == 0 and seen == sorted(seen, reverse=True)


# -- outside every settlement (scenario 26) ---------------------------------------------------------------------------
def _mill(open_path: bool = True) -> dict:
    """The hero with coin at a mill by itself, damaged, beside a grove no settlement has."""
    doc = _rich(w.document())
    world = w.sim(doc)["world_model"]
    row = world["locations"][w.GROVE]
    world["locations"][MILL] = {
        "name": "The Lone Mill", "description": "A mill by itself.", "services": [], "region_id": row.get("region_id"),
        "exits": [w.GROVE], "land": {"kind": "building", "setting": "plain", "terrain": "temperate"}}
    if open_path:
        row["exits"] = [*(row.get("exits") or []), MILL]
        world["routes"] = [*world["routes"], {"id": "route:mill", "from": w.GROVE, "to": MILL, "travel_time": "an hour",
                                              "bidirectional": True}]
    doc = w.hurt(w.at_minute(_there(doc, MILL), 4 * w.DAY + 600), MILL, "damaged")
    return w.made(doc, c.PlaceConditionKnown(places={MILL: {"condition": "damaged", "minute": 4 * w.DAY}}))


def _ordered_at_the_mill() -> tuple[dict, str]:
    doc = _mill()
    _, asked = _played(doc, f"{D.MEND}{MILL}")
    doc, done = _played(doc, f"{D.MEND}{MILL}", money=asked.choices[0].action["slots"]["money"])
    assert not done.refused
    return doc, next(iter(w.works(doc)))


def test_a_mill_by_itself_is_mended_from_the_nearest_town_and_given_up_half_way() -> None:
    doc, key = _ordered_at_the_mill()
    row = w.works(doc)[key]
    assert row["outside"] is True and row["settlement"] in w.sim(doc)["world_model"]["economy"]["settlements"]
    paid = row["paid"]
    for day in range(5, 60):
        doc = w.at_minute(w.day_passed(doc, day)[0], day * w.DAY + 600)
        if w.works(doc)[key]["done"] * 3 >= w.works(doc)[key]["needs"]["hands"]:
            break
    row = w.works(doc)[key]
    assert row["state"] == W.OPEN and 0 < row["cash"] < paid
    after, done = _played(doc, f"{D.STOP}{key}")
    back = copper_in(w.sim(after)["player_state"]["currency"]) - copper_in(w.sim(doc)["player_state"]["currency"])
    assert not done.refused and 0 < back <= paid and w.works(after)[key]["state"] == W.ABANDONED


def test_a_mill_no_road_leads_to_is_refused_and_one_whose_road_closes_later_is_finished() -> None:
    refused = _played(_mill(open_path=False), f"{D.MEND}{MILL}", money="50 silver")[1]
    assert refused.refused and "no town in reach" in " ".join(refused.lines)
    doc, key = _ordered_at_the_mill()
    world = w.sim(doc)["world_model"]
    world["routes"] = [road for road in world["routes"] if MILL not in (road["from"], road["to"])]
    for day in range(5, 160):
        doc = w.day_passed(doc, day)[0]
        assert w.balanced(doc)
        if w.works(doc)[key]["state"] != W.OPEN:
            break
    assert w.works(doc)[key]["state"] == W.DONE and condition_of(w.sim(doc), MILL) == "sound"


# -- thin markets and thin treasuries (scenarios 27, 35 and 37) ---------------------------------------------------------
@pytest.mark.parametrize("market", ["ham", "town"])
def test_a_house_is_done_within_its_sum_where_little_is_made(market: str) -> None:
    """A hamlet, and a town with neither a forest nor a mine: what isn't sold there is fetched."""
    world, book = _founded(purse=100)
    model = world["economy"]
    row = W.new_row(model, kind=W.BUILD, settlement=market, payer=B.HERO, needs=W.HOUSE, day=0, owner=B.HERO)
    cost = W.lacks(row)
    key = f"work:{market}:1"
    book = {**book, B.WORKS: {key: {**row, "cash": cost, "paid": cost}}, B.WORKS_OPENED: 1}
    book["ledger"]["base"] += cost
    targets = model["settlements"][market]["targets"]
    least = {good: targets[good] * W.FLOOR_K // F.K for good in ("goods:metal", "goods:stone") if good in targets}
    for day in range(1, 200):
        before = B.world_coin(book, 100)
        had = {good: _held(book, market, good) for good in least}
        book = economy_world.advance(model, book, day, day)
        assert B.world_coin(book, 100) == before and B.balanced(book, 100)
        assert all(_held(book, market, good) >= min(had[good], floor) for good, floor in least.items())
        if book[B.WORKS][key]["state"] != W.OPEN:
            break
    done = book[B.WORKS][key]
    assert done["state"] == W.DONE and done["given"][B.HERO] <= cost and day <= 60


def _held(book: dict, market: str, good: str) -> int:
    return sum(row.get("counts", {}).get(market, {}).get(good, 0) for row in book["holders"].values())


def test_a_council_on_two_copper_a_day_leaves_the_repair_to_a_bee_and_one_with_a_third_a_month_keeps_it(monkeypatch) -> None:
    def run(gift) -> tuple[dict, dict, int]:
        model, book = _with_work("treasury:town", scale_k=900)
        book["ledger"]["base"] -= book["treasuries"]["treasury:town"]["cash"]
        book["treasuries"]["treasury:town"]["cash"] = 0
        cost, seen = book[B.WORKS][FIRST]["cost"], {}
        _nothing_over(monkeypatch)
        for day in range(1, 400):
            row = book[B.WORKS][FIRST]
            if row["state"] != W.OPEN:
                break
            if row["payer"] == "treasury:town" and (coin := min(gift(day, cost), W.lacks(row))):
                book = deepcopy(book)
                book[B.WORKS][FIRST]["cash"] = row.get("cash", 0) + coin
                book[B.WORKS][FIRST]["paid"] = row.get("paid", 0) + coin
                book["ledger"]["base"] += coin
            book = economy_world.advance(model, book, day, day, grounds=COUNCIL)
            assert B.balanced(book, 100)
            seen[day] = (book[B.WORKS][FIRST]["payer"], bool(book[B.WORKS][FIRST].get("bee")))
        return book[B.WORKS][FIRST], seen, day

    row, seen, _ = run(lambda day, _cost: 2)
    bee_from = min(day for day, (_, bee) in seen.items() if bee)
    assert row["state"] == W.DONE and row["bee"] is True and 60 < bee_from <= 180
    row, seen, _ = run(lambda day, cost: -(-cost // 3) if day % 30 == 1 else 0)
    assert row["state"] == W.DONE and {payer for payer, _ in seen.values()} == {"treasury:town"}
    assert not any(bee for _, bee in seen.values())


def test_hours_worked_a_few_a_day_are_paid_what_they_are_paid_at_once() -> None:
    row = {"wage": 5 * F.K, "rest": 0}
    total, stepped = W.wages_for(row, 90)[0], 0
    for _ in range(30):
        coin, rest = W.wages_for(row, 3)
        stepped, row = stepped + coin, {**row, "rest": rest}
    assert stepped == total == 90 * 5 // W.HOURS
    assert W.wages_for({"wage": 5 * F.K}, 90)[0] <= W.cost_of({"hands": 90, "goods": {}}, 5 * F.K)


@pytest.mark.parametrize("rest", [0, 7000])
def test_the_hero_is_paid_by_the_hour_what_they_are_paid_for_the_day(monkeypatch, rest: int) -> None:
    monkeypatch.setattr(livelihood, "went", lambda *_: (F.K, "as usual", {}))
    ends = []
    for hours in (8, 1):
        doc, key = _begun(TREASURY, 0)
        doc = _funded(doc, key)
        doc = w.made(doc, c.BuildingRevised(work_id=key, row={**w.works(doc)[key], "rest": rest}))
        cash = w.works(doc)[key]["cash"]
        for _ in range(8 // hours):
            doc, done = _played(doc, f"{D.WORK}{key}", quantity=hours)
            assert not done.refused and w.balanced(doc)
        row = w.works(doc)[key]
        ends.append((cash - row["cash"], row["rest"], row["done"]))
    assert ends[0] == ends[1] and ends[0][0] > 0


def test_what_a_work_cannot_pay_of_a_good_day_waits_for_its_next_coin(monkeypatch) -> None:
    monkeypatch.setattr(livelihood, "went", lambda *_: (F.WORK_WELL_K, "well", {}))
    doc, key = _begun(TREASURY, 0)
    doc = _funded(doc, key)
    row = w.works(doc)[key]
    monkeypatch.setattr(D, "_free_cash", lambda _row: 3)
    after, done = _played(doc, f"{D.WORK}{key}", quantity=4)
    now = w.works(after)[key]
    paid = row["cash"] - now["cash"]
    unit = W.HOURS * F.K
    assert not done.refused and paid == 3 and now["rest"] > unit
    assert paid * unit + now["rest"] == W.HOURS * (row["wage"] // W.HOURS) * 4 * F.WORK_WELL_K // F.K


def test_what_was_given_while_it_was_being_fetched_is_not_paid_for() -> None:
    class Account(Works):
        def __init__(self) -> None:
            self.paid = 0

        def cash(self, _key: str) -> int:
            return 1000

        def pay(self, _payer: str, _payee: str, amount: int) -> None:
            self.paid += amount

    def row(brought: int) -> dict:
        return {"needs": {"goods": {"timber": 100}}, "base": {"timber": {"goods:timber": 5}}, "stock": {},
                "brought": {"timber": brought}, "fetching": {"timber": 10}}

    for brought, came in ((50, 10), (94, 6), (100, 0)):
        works, now = Account(), row(brought)
        assert works._arrived(FIRST, now, "town", "timber", False) is bool(came)
        assert now["brought"]["timber"] == brought + came and not now["fetching"]["timber"]
        assert works.paid == W.CEILING_K * came // F.K


# -- an outcome and the work on the same place (scenario 17) -----------------------------------------------------------
def test_a_place_an_author_makes_sound_ends_its_repair_and_the_hero_has_their_coin_back() -> None:
    doc = _hurt()
    _, asked = _played(doc, f"{D.MEND}{w.BARN}")
    begun, _ = _played(doc, f"{D.MEND}{w.BARN}", money=asked.choices[0].action["slots"]["money"])
    sound = c.PlaceConditionChanged(place_id=w.BARN, condition="sound", cause="author", day=4)
    begun = w.made(begun, sound)
    changes, _ = P.answered(w.sim(begun), [sound], 4)
    after = w.made(begun, *changes)
    assert w.balanced(after) and w.sim(after)["player_state"]["currency"] == w.sim(doc)["player_state"]["currency"]


# -- a building that goes (sections 6.1 and 9.4) ------------------------------------------------------------------------
def test_the_year_of_a_ruin_is_counted_from_the_day_it_fell() -> None:
    doc, _, place = _bought()
    year = lying._year(w.sim(doc))
    fell = 12 + year + 100
    doc = w.made(doc, c.PlaceConditionChanged(place_id=place, condition="ruined", cause="war", day=fell))
    assert lying.ruins_day(w.sim(doc), fell + 1, 0) == ([], [])
    assert not lying.warned(w.sim(doc), fell + year - lying.WARNED_DAYS - 1)
    assert lying.warned(w.sim(doc), fell + year - lying.WARNED_DAYS) == [place]
    assert not any(isinstance(one, c.BuildingOpened) for one in lying.ruins_day(w.sim(doc), fell + year - 1, 0)[0])
    assert any(isinstance(one, c.BuildingOpened) for one in lying.ruins_day(w.sim(doc), fell + year, 0)[0])


def _stall(*, coin: int = 0, units: int = 0) -> tuple[dict, str, str, str, str]:
    """The hero's stall with ``coin`` in its till and ``units`` of a good on it."""
    doc, key, place = _bought("stall")
    business = own.holdings(w.sim(doc))[key]["business"]
    if coin:
        doc = w.made(doc, c.PurseChanged(delta_copper=-coin, reason="its float", counterparty=business))
    holder, good = next((holder, good) for holder, row in sorted(w.book(doc)["holders"].items())
                        for good, count in sorted(row.get("counts", {}).get(w.TOWN, {}).items())
                        if holder != business and count >= max(1, units))
    if units:
        doc = w.made(doc, c.MarketGoodsMoved(moves=[
            {"holder": holder, "market": w.TOWN, "definition": good, "delta": -units},
            {"holder": business, "market": w.TOWN, "definition": good, "delta": units}]))
    return doc, key, place, business, good


def _cleared(doc: dict, place: str, payer: str, day: int = 13) -> tuple[dict, list, list[str]]:
    """The midnight after a clearing ``payer`` had done is over."""
    model = w.sim(doc)["world_model"]["economy"]
    row = W.new_row(model, kind=W.CLEAR, settlement=w.TOWN, payer=payer, needs=W.CLEARING, day=12, place_id=place)
    w.book(doc).setdefault("works", {})["work:t:clear"] = {**W.short({**row, "state": W.DONE, "closed": day}), "cash": 0}
    doc = w.at_minute(doc, day * w.DAY)
    _, changes, lines = midnight.take_down(w.sim(doc), day)
    return w.made(doc, *changes), changes, lines


def _purse(doc: dict) -> int:
    return copper_in(w.sim(doc)["player_state"]["currency"])


def test_a_stall_the_hero_has_taken_down_leaves_its_takings_and_stock_to_them() -> None:
    doc, key, place, business, good = _stall(coin=3000, units=1)
    after, changes, lines = _cleared(doc, place, B.HERO)
    left = w.book(after)["holders"][business]
    assert own.holdings(w.sim(after))[key]["state"] == own.ENDED and not raising.built_of(w.sim(after), place)
    assert not left["cash"] and not left["counts"][w.TOWN].get(good) and w.balanced(after)
    assert _purse(after) - _purse(doc) >= 3000 and "from its takings and stock" in lines[0]


def test_what_a_stall_that_is_taken_down_owes_is_paid_first_and_never_twice_from_one_purse() -> None:
    doc, _, place, business, _ = _stall(coin=10)
    w.book(doc)["holders"][business]["wage_owed"] = 25
    after, _, lines = _cleared(doc, place, B.HERO)
    assert _purse(doc) - _purse(after) == 15 and w.balanced(after) and "it owed for its hand" in lines[0]
    row = own.holdings(w.sim(doc))[next(iter(own.holdings(w.sim(doc))))]
    spent = {B.HERO: _purse(doc) - 4}  # nearly all of it went in the same midnight
    assert own.settled(w.sim(doc), row, spent)[1:] == (0, 4) and spent[B.HERO] == _purse(doc)


@pytest.mark.parametrize("left", [{"coin": 5}, {"units": 1}])
def test_nobody_else_clears_a_stall_with_takings_or_stock_in_it(left: dict) -> None:
    doc, key, place, _, _ = _stall(**left)
    after, changes, lines = _cleared(doc, place, TREASURY)
    assert not changes and own.holdings(w.sim(after))[key]["state"] == own.HELD and "things in it" in lines[0]
    doc = w.made(doc, c.PlaceConditionChanged(place_id=place, condition="ruined", cause="war", day=12))
    late = 12 + lying._year(w.sim(doc))
    assert not any(isinstance(one, c.BuildingOpened) for one in lying.ruins_day(w.sim(doc), late, 0)[0])


def test_an_empty_stall_is_cleared_by_the_council_and_nothing_is_paid() -> None:
    doc, key, place, _, _ = _stall()
    after, changes, _ = _cleared(doc, place, TREASURY)
    assert own.holdings(w.sim(after))[key]["state"] == own.ENDED and _purse(after) == _purse(doc)
    assert not any(isinstance(change, c.PurseChanged) for change in changes)


def test_a_public_work_that_is_wrong_twice_takes_no_other_with_it() -> None:
    village = {"kind": "town", "size": "village", "setting": "plain", "settlement": "loc:v"}
    world = {"locations": {"loc:v": {"name": "V", "land": village},
                           "loc:v:inn": {"name": "Inn", "land": {**village, "kind": "building"}}}}
    wrong = {"kind": "market_hall", "place_id": "loc:gone"}
    section = {"settlements": {"loc:v": {"public_works": [wrong, {"kind": "granary"}, {"kind": "watch_house"}]}}}
    kept = authored.held(section, world)["settlements"]["loc:v"]["public_works"]
    assert [row["kind"] for row in kept] == ["granary", "watch_house"]


def test_a_public_work_written_twice_or_put_at_the_town_itself_is_found_but_not_two_bridges() -> None:
    town = {"kind": "town", "size": "town", "setting": "plain", "settlement": "loc:v"}
    world = {"locations": {"loc:v": {"name": "V", "land": town}}}
    works = [{"kind": "granary"}, {"kind": "granary"}, {"kind": "watch_house", "place_id": "loc:v"},
             {"kind": "bridge", "road": "route:a"}, {"kind": "bridge", "road": "route:b"}]
    section = {"settlements": {"loc:v": {"public_works": works}}}
    found = authored.findings(section, world)
    assert found.count("play_section_work_twice:place_works:loc:v:granary") == 1
    assert "play_section_not_a_building:place_works:loc:v" in found and not any("twice" in one and "bridge" in one for one in found)
    assert [row["kind"] for row in authored.held(section, world)["settlements"]["loc:v"]["public_works"]] == ["granary"]


# -- names (scenario 30) ------------------------------------------------------------------------------------------------
def test_a_house_has_neither_a_name_that_is_taken_nor_one_somebody_took_meanwhile() -> None:
    doc = _asking()
    target = f"{OF_KIND['house']}{LOTS[0][0]}"
    exits = w.sim(doc)["world_model"]["locations"][w.TOWN].get("exits")
    taken = next(iter(exits)) if exits else "Starfall Village"
    _, done = _act(doc, target, money=_money(doc), named=(taken, ""))
    assert done.refused and not done.changes
    doc, key = _ordered(named=("Hearthstead", ""))
    other = raising.raised(w.sim(doc), kind="house", settlement=w.TOWN, name="Hearthstead", day=12, lot=None, hero=False)
    doc = w.made(doc, other)
    place, _ = raising.finished(w.sim(doc), key, w.works(doc)[key], 14)
    after = w.made(doc, place)
    names = [row["name"] for row in w.sim(after)["world_model"]["locations"].values() if "Hearthstead" in str(row.get("name"))]
    assert sorted(names) == ["Hearthstead", "Hearthstead, 2"]



# -- a lesson the evening the place burns (scenario 14) -----------------------------------------------------------------
def test_a_lesson_goes_on_in_the_square_the_evening_its_place_burns() -> None:
    lesson = _lesson(teacher=w.ORIK, pupil=w.BRINDLE).lesson
    doc = w.made(w.document(), c.LessonsAgreed(lesson={**lesson, "at": w.SMITHY}))
    evening = 7 * w.DAY + 19 * 60 + 20
    before = routines.whereabouts(w.sim(doc), evening)
    assert {before[who].location_id for who in (w.ORIK, w.BRINDLE)} == {w.SMITHY}
    after = routines.whereabouts(w.sim(w.hurt(doc, w.SMITHY, "shut")), evening)
    assert {after[who].location_id for who in (w.ORIK, w.BRINDLE)} == {w.TOWN}
    counted = [change for change in L.counted(w.sim(w.hurt(doc, w.SMITHY, "shut")), 8) if isinstance(change, c.LessonsCounted)]
    assert counted and counted == [change for change in L.counted(w.sim(doc), 8) if isinstance(change, c.LessonsCounted)]


# -- a district (scenario 36) --------------------------------------------------------------------------------------------
def test_a_workshop_in_a_district_stands_on_its_map_as_a_workshop_whatever_it_is_called() -> None:
    city = _city()
    for row in city["simulation_state"]["world_model"]["locations"].values():
        if row["region_id"]:
            row["land"] = {"kind": "building", "settlement": row["region_id"]}
    before = drawn_maps(city, lore=CITY_LORE)
    change = raising.raised(city["simulation_state"], kind="workshop", settlement="reg:sumps", name="The Old Mine", day=3)
    after = reduce(city, [change])[0]
    now = drawn_maps(after, lore=CITY_LORE)
    place = now.atlas.place(change.place_id)
    assert place is not None and (place.kind, place.role) != ("site", "mine")
    assert now.site_kind(change.place_id) == ""
    district = region_map_id("reg:sumps")
    was = {item.location_id: (item.x, item.y) for item in before.repository.get(district).objects if item.location_id}
    drawn = {item.location_id: item for item in now.repository.get(district).objects if item.location_id}
    assert all((drawn[key].x, drawn[key].y) == at for key, at in was.items())
    assert drawn[change.place_id].child_map_id == INTERIOR_PREFIX + change.place_id
    simulation = after["simulation_state"]
    assert settlement_at(simulation, change.place_id) == "reg:sumps"
    assert C.open_ground(simulation, "reg:sumps") in was  # never the hero's own
    hurt = reduce(after, [c.PlaceConditionChanged(place_id=change.place_id, condition="shut", cause="war", day=9)])[0]
    assert C.stand_in(hurt["simulation_state"], change.place_id) in was


def test_who_asks_for_sleep_a_few_doors_from_their_own_house_is_shown_the_way_there() -> None:
    """A home that is a building of its own, and the hero out in the town: "we sleep at home" had no word of the house,
    only of the inn's beds, and with no inn they lay down in the street (the Hollowmere playtest)."""
    from app.apps.rpg.rules.intent.reading import ReadingSlots
    from app.apps.rpg.session.turn.resting import rested

    doc = _there(w.document(), w.TOWN)
    doc = w.made(doc, *own.opened(w.sim(doc), "house", w.TOWN, 900, today=4))
    raised = raising.raised(w.sim(doc), kind="house", settlement=w.TOWN, name="Wren's house", day=3)
    (key, held), = own.holdings(w.sim(doc)).items()
    doc = w.made(doc, raised, c.HoldingChanged(holding_id=key, record={**held, "place_id": raised.place_id}))
    told = rested(doc, ReadingSlots(rest="sleep"))
    assert told.refused and "You can go to Wren's house, your house in Starfall Village." in told.lines[0], told.lines
    assert (told.choices[0].label, told.choices[0].action["family"], told.choices[0].action["target_id"]) == (
        "Go to Wren's house", "move", raised.place_id)
    assert not rested(doc, ReadingSlots(rest="camp")).refused  # the street is still theirs to choose
    assert "in Wren's house" in rested(_there(doc, raised.place_id), ReadingSlots(rest="sleep")).lines[0]


# -- an old campaign (scenario 12) ---------------------------------------------------------------------------------------
def test_an_old_campaigns_house_is_still_somewhere_in_the_town_and_works_as_before() -> None:
    doc = _there(w.document(), w.TOWN)
    doc = w.made(doc, *own.opened(w.sim(doc), "house", w.TOWN, 900, today=4))
    del w.sim(doc)["place_works"]
    doc["manifest"]["schema_version"] = 71
    now = upcast_campaign_document(doc)
    assert now["manifest"]["schema_version"] == CURRENT_SCHEMA_VERSION
    simulation = w.sim(now)
    assert simulation["place_works"] == {} and not any_hurt(simulation)
    (key, held), = own.holdings(simulation).items()
    assert held["kind"] == "house" and "place_id" not in held
    assert own.home_here(simulation) == "your house in Starfall Village" and own.home_place(simulation) == ""
    after, _, _ = w.day_passed(now, 5)
    assert w.balanced(after) and own.holdings(w.sim(after))[key]["state"] == held["state"]
    after = w.at_minute(after, 5 * w.DAY + 600)
    sold = own.act(w.sim(after), "sell", target_id=key)
    after = w.made(after, *sold.changes)
    assert not sold.refused and w.balanced(after) and own.home_here(w.sim(after)) == ""
