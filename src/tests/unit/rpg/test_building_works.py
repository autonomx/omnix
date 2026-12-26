"""Works on the world's buildings (docs/rpg/design/building-and-places.md, sections 6.2 to 6.4 and 7): what a repair
takes, its account in the coin book, the day of work, who pays and who has it next, and how it ends."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules.economy import market_trade, works as W, world as economy_world
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.environment import timeline
from app.apps.rpg.rules.places import grounds, works as P
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_world_economy import _founded
from app.apps.rpg.foundation.state.place_condition import condition_of

FIRST = "work:town:1"


def _row(model: dict, payer: str, **more) -> dict:
    return W.new_row(model, **{"kind": W.REPAIR, "settlement": "town", "payer": payer, "needs": W.WORKSHOP, "day": 0,
                               "place_id": "inn", "scale_k": 200, **more})


def _with_work(payer: str = "treasury:town", **more) -> tuple[dict, dict]:
    world, book = _founded()
    row = _row(world["economy"], payer, **more)
    book["treasuries"]["treasury:town"]["cash"] += 5000  # well over what it keeps for its watch
    book["ledger"]["base"] += 5000
    return world["economy"], {**book, B.WORKS: {FIRST: row}, B.WORKS_OPENED: 1}


COUNCIL = W.Grounds(councils=frozenset({"town"}))


# -- the sums ---------------------------------------------------------------------------------------------------------
def test_a_repair_takes_its_share_of_what_the_building_takes_whole() -> None:
    needs = W.needs_of(W.HOUSE, 4 * F.K, W.CONDITION_K["damaged"])
    assert needs == {"hands": 20 * W.HOURS, "goods": {"timber": 48, "stone": 28, "metal": 4}}  # a fifth of 100 days
    assert W.cost_of(needs, 4 * F.K) == 80 + 60 + 35 + 5  # its hands, and the ceiling on its materials


def test_the_work_never_gets_ahead_of_its_materials() -> None:
    row = {"needs": {"hands": 100, "goods": {"timber": 60, "stone": 40}}, "brought": {"timber": 20, "stone": 5}, "done": 10}
    assert W.allowed(row) == 15  # a quarter of the worth is there
    assert W.allowed({**row, "brought": {"timber": 90, "stone": 0}}) == 50  # more of one group isn't the other
    assert W.allowed(row, W.ahead_room(row)) == 15 + 2 * W.HOURS  # the hero's two days


def test_a_work_that_grew_keeps_what_was_done_and_brought() -> None:
    model, book = _with_work()
    row = {**W.rows(book)[FIRST], "done": 60, "brought": {"timber": 10}}
    grown = W.grown(row, W.WORKSHOP, W.CONDITION_K["ruined"], 9, kind=W.REBUILD)
    assert (grown["done"], grown["brought"], grown["kind"], grown["wage"]) == (60, {"timber": 10}, W.REBUILD, row["wage"])
    assert grown["needs"]["hands"] > row["needs"]["hands"] and grown["mark"]["day"] == 9
    assert W.grown(grown, W.WORKSHOP, W.CONDITION_K["damaged"], 10)["needs"] == grown["needs"]  # never less


# -- the day ----------------------------------------------------------------------------------------------------------
def test_a_councils_repair_is_done_with_the_coin_and_goods_of_the_town() -> None:
    model, book = _with_work()
    cost = W.rows(book)[FIRST]["cost"]
    for day in range(1, 60):
        before = B.world_coin(book, 100)
        book = economy_world.advance(model, book, day, day, grounds=COUNCIL)
        assert B.world_coin(book, 100) == before and B.balanced(book, 100)
        row = book[B.WORKS][FIRST]
        if row["state"] != W.OPEN:
            break
        assert row["done"] <= W.HOURS * W.CREW * day
    assert row["state"] == W.DONE and row["closed"] == day and "cash" not in row
    assert 3 <= day <= 30
    assert 0 < row["given"]["treasury:town"] <= cost  # what it was said to cost is the most it can



def test_n_days_at_once_equal_n_single_days_with_works_open() -> None:
    model, book = _with_work()
    book[B.WORKS] = {**book[B.WORKS], "work:ham:2": W.new_row(
        model, kind=W.REBUILD, settlement="ham", payer="households:ham", needs=W.HOUSE, day=0, scale_k=900, bee=True)}
    stepped = book
    for day in range(1, 41):
        stepped = economy_world.advance(model, stepped, day, day, grounds=COUNCIL)
    assert economy_world.advance(model, book, 1, 40, grounds=COUNCIL) == stepped


def test_a_bee_takes_no_coin_and_no_goods_from_anyone() -> None:
    model, book = _with_work("households:town", bee=True)
    plain = {key: value for key, value in book.items() if key not in (B.WORKS, B.WORKS_OPENED)}
    day = 0
    while W.open_rows(book):
        day += 1
        book = economy_world.advance(model, book, day, day)
        plain = economy_world.advance(model, plain, day, day)
        assert day < 200
    row = book[B.WORKS][FIRST]
    assert row["state"] == W.DONE and row["given"]["households:town"] > 0
    assert book["holders"] == plain["holders"] and book["households"] == plain["households"]


def test_no_work_is_done_on_an_idle_day_and_a_siege_stops_the_clock_too() -> None:
    model, book = _with_work()
    for why, day_of_mark in ((W.WEATHER, 0), (W.SIEGE, 1)):
        idle = W.Grounds(idle={1: {"town": why}}, councils=COUNCIL.councils)
        row = economy_world.advance(model, book, 1, 1, grounds=idle)[B.WORKS][FIRST]
        assert (row["done"], row["late_since"], row["late_for"]) == (0, 1, why)
        assert row["mark"]["day"] >= day_of_mark
    held = deepcopy(book)
    held[B.WORKS][FIRST]["late_since"] = 1
    row = economy_world.advance(model, held, 2, 2, grounds=COUNCIL)[B.WORKS][FIRST]
    assert "late_since" not in row and row["paid"] > 0


def _penniless(book: dict, account: str) -> dict:
    book = deepcopy(book)
    kind = "holders" if account in book["holders"] else "treasuries" if account.startswith("treasury:") else "households"
    book["ledger"]["base"] -= book[kind][account]["cash"]
    book[kind][account]["cash"] = 0
    return book


def test_a_holder_who_cannot_pay_leaves_it_to_the_council_after_sixty_days() -> None:
    for councils, payer, bee in ((COUNCIL.councils, "treasury:town", False), (frozenset(), "households:town", True)):
        model, book = _with_work("smith")
        book[B.WORKS][FIRST]["mark"]["day"] = -61
        book = _penniless(book, "smith")
        row = economy_world.advance(model, book, 1, 1, grounds=W.Grounds(councils=councils))[B.WORKS][FIRST]
        assert (row["payer"], bool(row.get("bee")), row["mark"]["day"]) == (payer, bee, 1)


def test_who_has_a_work_next_by_its_payer() -> None:
    row = {"kind": W.REPAIR, "settlement": "town", "for": ""}
    assert W.wait_of({**row, "payer": "treasury:town"}, 360) == (60, W.BEE)
    assert W.wait_of({**row, "payer": "households:town"}, 360) == (30, W.BEE)
    assert W.wait_of({**row, "payer": "households:town", "bee": True}, 360) == (0, "")
    assert W.wait_of({**row, "payer": "treasury:town", "kind": W.RAISE}, 360) == (180, W.ABANDONED)
    assert W.wait_of({**row, "payer": B.HERO, "for": B.HERO}, 360) == (0, "")  # their own waits as long as it takes
    assert W.wait_of({**row, "payer": B.HERO, "task": "smith"}, 360) == (30, "smith")
    assert W.wait_of({**row, "payer": B.HERO, "outside": True}, 360) == (90, W.ABANDONED)


def test_the_book_remembers_the_last_forty_works_and_every_public_one() -> None:
    done = {f"work:town:{n}": {"kind": W.REPAIR, "settlement": "town", "state": W.DONE, "closed": n} for n in range(1, 50)}
    done["work:town:1"]["kind"] = W.RAISE
    done["work:town:2"]["for"] = B.HERO
    assert W.dropped({B.WORKS: done}, 60) == [f"work:town:{n}" for n in range(3, 10)]


# -- the changes ------------------------------------------------------------------------------------------------------
def _opened(doc: dict, payer: str, place: str = w.BARN, **more) -> tuple[dict, str, dict]:
    """A repair opened, in a village whose council chest has a little in it."""
    doc = w.made(doc, c.PurseChanged(delta_copper=-20, reason="tax", counterparty=f"treasury:{w.TOWN}"))
    model = market_trade.model_of(w.sim(doc))
    number = int(w.book(doc).get(B.WORKS_OPENED) or 0) + 1
    row = W.new_row(model, **{"kind": W.REPAIR, "settlement": w.TOWN, "payer": payer, "needs": W.HOUSE, "day": 3,
                              "place_id": place, "scale_k": 200, **more})
    key = f"work:{w.TOWN}:{number}"
    return w.made(doc, c.BuildingOpened(work_id=key, row=row)), key, row


def test_a_work_opens_with_the_next_number_and_nothing_in_its_account() -> None:
    doc, key, row = _opened(w.document(), f"households:{w.TOWN}")
    assert w.works(doc) == {key: row} and w.balanced(doc)
    for wrong, spoilt in ((key, row), (f"work:{w.TOWN}:3", row), (f"work:{w.TOWN}:2", {**row, "cash": 5}),
                          (f"work:{w.TOWN}:2", {**row, "state": W.DONE})):
        with pytest.raises(ChangeRejected):
            w.made(doc, c.BuildingOpened(work_id=wrong, row=spoilt))


def test_coin_given_to_a_work_comes_out_of_an_account_or_the_heros_purse() -> None:
    doc, key, _ = _opened(w.document(), f"households:{w.TOWN}")
    treasury = f"treasury:{w.TOWN}"
    had = w.book(doc)["treasuries"][treasury]["cash"]
    after = w.made(doc, c.BuildingGiven(work_id=key, by=treasury, coin=7),
                   c.PurseChanged(delta_copper=-9, reason="building", counterparty=key),
                   c.BuildingGiven(work_id=key, by=B.HERO, coin=9, hours=5, worth=20))
    row = w.works(after)[key]
    assert (row["cash"], row["paid"], row["given"], row["done"]) == (16, 0, {B.HERO: 29, treasury: 7}, 5)
    assert w.book(after)["treasuries"][treasury]["cash"] == had - 7 and w.balanced(after)
    with pytest.raises(ChangeRejected):
        w.made(doc, c.BuildingGiven(work_id=key, by=treasury, coin=had + 1))


def test_a_work_given_up_gives_its_payer_back_no_more_than_they_put_in() -> None:
    doc, key, _ = _opened(w.document(), B.HERO)
    doc = w.made(doc, c.PurseChanged(delta_copper=-30, reason="building", counterparty=key),
                 c.BuildingGiven(work_id=key, by=B.HERO, coin=30),
                 c.BuildingGiven(work_id=key, by=f"treasury:{w.TOWN}", coin=5))
    changes = P.given_up(w.sim(doc), key, 4)
    after = w.made(doc, *changes)
    row = w.works(after)[key]
    assert (row["state"], row["closed"], row.get("cash", 0)) == (W.ABANDONED, 4, 0) and w.balanced(after)
    assert [change.delta_copper for change in changes if isinstance(change, c.PurseChanged)] == [30]  # not the council's 5
    with pytest.raises(ChangeRejected):
        w.made(after, c.BuildingGiven(work_id=key, by=B.HERO, hours=1))  # it is closed
    [closing] = [change for change in changes if isinstance(change, c.BuildingClosed)]
    with pytest.raises(ChangeRejected):
        w.made(doc, closing.model_copy(update={"back": 31}))


def test_goods_a_given_up_work_did_not_use_go_back_to_the_towns_sellers() -> None:
    doc, key, _ = _opened(w.document(), f"households:{w.TOWN}")
    doc = w.made(doc, c.BuildingGiven(work_id=key, by=B.HERO, stock={"goods:timber": 4, "goods:none": 2},
                                      goods={"timber": 8}, worth=8))
    [closing] = [change for change in P.given_up(w.sim(doc), key, 4) if isinstance(change, c.BuildingClosed)]
    after = w.made(doc, closing)
    assert w.balanced(after) and {sale["good"] for sale in closing.sold} <= {"goods:timber"}
    for sale in closing.sold:
        was, now = (_count(state, sale) for state in (doc, after))
        assert now - was == sum(other["units"] for other in closing.sold if other["holder"] == sale["holder"])


def _count(doc: dict, sale: dict) -> int:
    return w.book(doc)["holders"][sale["holder"]]["counts"].get(w.TOWN, {}).get(sale["good"], 0)


# -- who mends what (section 7) ---------------------------------------------------------------------------------------
def _hurt(condition: str = "damaged", *places: str) -> dict:
    doc = w.document()
    for place in places:
        doc = w.hurt(doc, place, condition)
    return doc


def test_a_damaged_shop_is_its_keepers_a_house_its_peoples_and_a_shut_shop_the_towns() -> None:
    doc = _hurt("damaged", w.INN, w.BARN)
    keeper = P.holder_at(w.sim(doc), w.INN)
    assert keeper and P.task_of(w.sim(doc), w.INN) == P.Task(keeper)
    assert P.task_of(w.sim(doc), w.BARN) == P.Task(f"households:{w.TOWN}")
    shut = w.sim(_hurt("shut", w.INN))
    assert P.task_of(shut, w.INN) == P.Task(f"households:{w.TOWN}", bee=True)  # a village with no council
    assert P.task_of(shut, w.INN, governed={w.TOWN}) == P.Task(f"households:{w.TOWN}", bee=True)  # one with no coin
    shut["world_economy"] = {**shut["world_economy"], "surplus": {w.TOWN: 5}}
    assert P.task_of(shut, w.INN, governed={w.TOWN}) == P.Task(f"treasury:{w.TOWN}", adds=keeper)


def test_a_station_takes_a_workshops_materials_and_an_inn_twice_as_much() -> None:
    sim = w.sim(_hurt("shut", w.SMITHY, w.INN, w.BARN))
    assert P.needs_at(sim, w.SMITHY, "shut")[1:] == (W.WORKSHOP, 500, W.CREW)
    assert P.needs_at(sim, w.INN, "shut")[1:] == (W.WORKSHOP, 1000, W.CREW_BIG)  # it has a hearth
    assert P.needs_at(sim, w.BARN, "ruined") == (W.REBUILD, W.HOUSE, 900, W.CREW)


def test_the_week_begins_with_the_last_inn_and_leaves_a_ruin_nobody_needs() -> None:
    doc = w.hurt(_hurt("shut", w.SMITHY, w.INN), w.BARN, "ruined")
    sim = w.sim(doc)
    town = P._Town(sim, w.TOWN)
    assert P.queue(sim, w.TOWN, [w.BARN, w.SMITHY, w.INN], town) == [w.INN, w.SMITHY]
    week = market_trade.week(sim)
    [opened] = P.ordered(sim, week * 2)
    assert (opened.row["place_id"], opened.row["bee"], opened.work_id) == (w.INN, True, f"work:{w.TOWN}:1")
    assert P.ordered(sim, week * 2 + 1) == []
    assert P.ordered(w.sim(w.made(doc, opened)), week * 3) == []  # a village has one open at a time


def test_a_warlord_has_the_walls_done_first_and_nothing_for_the_shrine(monkeypatch) -> None:
    doc = w.document()
    world = w.sim(doc)["world_model"]
    world["locations"][w.BARN]["name"] = "The East Gatehouse"
    world["locations"][w.HALL]["name"] = "The Old Shrine"
    doc = w.hurt(w.hurt(w.hurt(doc, w.INN, "shut"), w.BARN, "ruined"), w.HALL, "shut")
    sim = w.sim(doc)
    hurt, town = [w.BARN, w.HALL, w.INN], P._Town(sim, w.TOWN)
    monkeypatch.setattr(P, "_kit_of", lambda *_: "warlord")
    assert P.queue(sim, w.TOWN, hurt, town) == [w.BARN, w.INN]
    monkeypatch.setattr(P, "_kit_of", lambda *_: "civic")
    assert P.queue(sim, w.TOWN, hurt, town)[0] == w.INN


# -- the places' day (section 6.5) ------------------------------------------------------------------------------------
def test_a_villages_ruin_is_mended_by_its_neighbours_and_the_word_goes_round() -> None:
    doc, opened, whole, told = _hurt("shut", w.INN), None, None, None
    start = w.sim(doc)["environment"]["absolute_minutes"] // w.DAY
    for day in range(start + 1, start + 120):
        doc, changes, _ = w.day_passed(doc, day)
        assert w.balanced(doc)
        opened = opened or next((change for change in changes if isinstance(change, c.BuildingOpened)), None)
        if whole := next((change for change in changes if isinstance(change, c.PlaceConditionChanged)), None):
            told = [change.word["id"] for change in changes if isinstance(change, c.WordMade)]
            break
    assert opened.row["place_id"] == w.INN and (whole.place_id, whole.condition, whole.cause) == (w.INN, "sound", "repair")
    assert condition_of(w.sim(doc), w.INN) == "sound" and told == [f"place:whole:{w.INN}:{day}"]


def test_a_place_that_got_worse_needs_more_and_one_whole_again_needs_no_work() -> None:
    doc = w.hurt(w.document(), w.BARN, "damaged")
    [opening] = P._opened(w.sim(doc), market_trade.model_of(w.sim(doc)), w.book(doc), w.BARN,
                          P.Task(f"households:{w.TOWN}"), f"work:{w.TOWN}:1", w.TOWN, 3, P._Town(w.sim(doc), w.TOWN))
    doc = w.made(doc, opening)
    worse = c.PlaceConditionChanged(place_id=w.BARN, condition="ruined", cause="war", day=5)
    [revised], _ = P.answered(w.sim(w.made(doc, worse)), [worse], 5)
    assert revised.row["kind"] == W.REBUILD and revised.row["needs"]["hands"] == 90 * W.HOURS
    whole = c.PlaceConditionChanged(place_id=w.BARN, condition="sound", cause="author", day=5)
    [closed], lines = P.answered(w.sim(w.made(doc, whole)), [whole], 5)
    assert isinstance(closed, c.BuildingClosed) and lines == []  # none of the hero's


def test_a_campaign_s_first_days_have_weather_from_its_start_on() -> None:
    """Hours of a working day before the weather's own beginning count as fair, and none of them is asked for."""
    simulation = w.sim(w.document())
    first = grounds.WORK_FROM
    assert first < weather.since(simulation) < w.DAY
    with pytest.raises(timeline.BeforeAnchor):
        weather.fronts(simulation, weather.region_of(simulation, w.TOWN), first, w.DAY)
    assert [grounds.stormy(simulation, w.TOWN, day) for day in range(3)] == [False] * 3
