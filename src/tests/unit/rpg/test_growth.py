"""How a settlement grows and shrinks (docs/rpg/design/building-and-places.md, section 10.5): the figures that go by its
households, the season's count and its judgement, and the overlay over the economy's model."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B, places_book as P
from app.apps.rpg.foundation.state.access import world_model_of
from app.apps.rpg.rules.economy import growth as G, market_trade as M, markets, works as W, world as economy_world
from app.apps.rpg.rules.places import grounds
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_world_economy import _toy

FIXTURES = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5"
LAST = 59  # the last day of the first season of a year of 360 days
OF_PLACE = {"households", "demand_k", "shares_k", "targets", "capacity", "guards", "start_cash"}
OF_HOLDER = {"share", "working", "positions", "output_k"}


def _populated(index: int) -> dict:
    cells = {region: {"values": {"population_index": index}} for region in ("r1", "r2")}
    return {"causal_world_runtime": {"state": {"cells": cells}}}


def _model(index: int = 50) -> dict:
    return markets.derive(_toy(), _populated(index))


def _sized(model: dict, k: int, *places: str) -> dict:
    return G.with_growth({B.GROWTH: {sid: {"k": k} for sid in places or model["settlements"]}}, model)


def _near(one: object, other: object, by: int) -> bool:
    if isinstance(one, dict):
        return isinstance(other, dict) and set(one) == set(other) and all(_near(one[key], other[key], by) for key in one)
    if isinstance(one, int) and isinstance(other, int):
        return abs(one - other) <= by
    return one == other


def _season(k: int = 1000, *, met: int = LAST, paid: int = LAST, days: int = LAST, at: int = LAST,
            events: dict | None = None, **asked: object) -> dict[str, dict]:
    """The town's row after the season's last day, the days before it as given."""
    model, book = _model(), markets.opening_book(_toy(), _model(), day=0, purse=0)
    book = {**book, B.GROWTH: {"town": {"k": k, "met": met, "paid": paid, "days": days}}, **({B.EVENTS: events} if events else {})}
    return economy_world.advance(_sized(model, k, "town"), book, at, at,
                                 grounds=W.Grounds(**{"develop_k": 100, **asked}))[B.GROWTH]["town"]


# -- the figures -----------------------------------------------------------------------------------------------------
def test_a_region_grown_by_a_tenth_is_what_it_would_have_been_derived_as() -> None:
    small, large = _model(), _model(55)
    grown = _sized(small, 1100)
    assert small["settlements"]["town"]["households"] == 300 and grown["settlements"]["town"]["households"] == 330
    for sid, row in large["settlements"].items():
        assert set(row) == set(grown["settlements"][sid])
        for name, value in row.items():  # every figure, so that one added to ``derive`` later can't be forgotten here
            assert _near(grown["settlements"][sid][name], value, 40 if name == "start_cash" else 2), (sid, name)
    for holder, row in large["holders"].items():
        for name, value in row.items():
            assert _near(grown["holders"][holder][name], value, 40 if name == "working" else 2), (holder, name)


def test_only_what_goes_by_households_changes_and_only_where_a_place_has_grown() -> None:
    model = _model()
    grown = _sized(model, 1200, "town")
    assert grown["settlements"]["ham"] is model["settlements"]["ham"]
    before, after = model["settlements"]["town"], grown["settlements"]["town"]
    assert {name for name in before if before[name] != after[name]} == OF_PLACE - {"guards"}  # 3.6 of them: 3
    for holder, row in model["holders"].items():
        changed = {name for name in row if row[name] != grown["holders"][holder][name]}
        assert changed <= OF_HOLDER and (changed or row["settlement"] != "town" or row["kind"] not in ("retail", "maker"))
    assert {key: grown[key] for key in grown if key not in ("settlements", "holders")} == {
        key: model[key] for key in model if key not in ("settlements", "holders")}


def test_what_is_dug_goes_by_size_and_not_by_households() -> None:
    grown = _sized(_model(), 1300)["holders"]
    assert grown["maker:ham:goods:metal"]["output_k"] == _model()["holders"]["maker:ham:goods:metal"]["output_k"]
    assert grown["maker:ham:goods:food"]["output_k"] > _model()["holders"]["maker:ham:goods:food"]["output_k"]


def test_a_settlement_at_the_worlds_size_is_the_same_model() -> None:
    model = _model()
    assert _sized(model, 1000) is model and G.with_growth({}, model) is model
    assert _sized(_sized(model, 1300), 1000)["settlements"]["town"]["households"] == 390  # laid over, not kept
    assert G.sizes({B.GROWTH: {"town": {"k": 9000}, "ham": {"k": 1}}}) == {"town": 1300, "ham": 700}


@pytest.mark.parametrize("name", ["aurelia", "vesper", "starter"])
def test_the_figures_read_back_from_a_campaign_are_its_own(name: str) -> None:
    doc = upcast_campaign_document(json.loads(gzip.decompress((FIXTURES / f"{name}.json.gz").read_bytes())))
    model = markets.economy_of(world_model_of(doc["simulation_state"]))
    for sid, place in model.get("settlements", {}).items():
        local = {holder: row for holder, row in model["holders"].items()
                 if row["settlement"] == sid and row["kind"] in ("retail", "maker")}
        assert G._resized(place, local, model["goods"], 1000) == (place, local)


def test_a_sellers_own_shelf_does_not_grow_with_the_town() -> None:
    def smith(stock: int) -> tuple[dict, dict]:
        world = _toy()
        world["offers"]["smith"] = [{**world["offers"]["smith"][0], "stock": stock},
                                    {"offer_id": "smith:tools", "label": "Tools", "market_good": "goods:tools"}]
        model = markets.derive(world, {})
        return model["holders"]["smith"], _sized(model, 1300)["holders"]["smith"]

    (few, few_grown), (many, many_grown) = smith(2), smith(200)
    assert few["kind"] == "retail" and many["working"] - few["working"] > 5000
    assert many_grown["working"] - many["working"] == few_grown["working"] - few["working"] > 0


# -- a season --------------------------------------------------------------------------------------------------------
def test_a_good_season_adds_a_fiftieth_and_starts_the_count_again() -> None:
    assert _season() == {"k": 1020, "met": 0, "paid": 0, "days": 0}
    assert _season(1290)["k"] == 1300 == _season(1300)["k"]


def test_slow_is_half_the_step_and_off_counts_nothing() -> None:
    assert _season(develop_k=50)["k"] == 1010
    assert _season(1100, develop_k=0) == {"k": 1100, "met": LAST, "paid": LAST, "days": LAST}


@pytest.mark.parametrize("asked", [{"met": 50}, {"paid": 50}, {"full": frozenset({"town"})}])
def test_a_middling_season_or_no_room_changes_nothing(asked: dict) -> None:
    assert _season(1100, **asked)["k"] == 1100


@pytest.mark.parametrize("asked", [{"met": 20}, {"losing": frozenset({"town"})}])
def test_a_season_of_shortage_or_war_takes_a_fiftieth(asked: dict) -> None:
    assert _season(**asked)["k"] == 980 and _season(705, **asked)["k"] == 700


def _plague(output: int | None, start: int, end: int, place: str = "town") -> dict:
    figures = {} if output is None else {"figures": {"output": {"*": output}, "demand": {"*": output}}}
    return {"event:p": {"kind": "plague", "scope": "settlement", "place": place, "start": start, "end": end,
                        "source": "game_master", **figures}}


def test_a_grave_plague_takes_people_and_a_light_one_does_not() -> None:
    assert _season(events=_plague(None, 30, 80))["k"] == 980 == _season(events=_plague(800, 30, 50))["k"]
    assert _season(events=_plague(900, 30, 80))["k"] == 1020 == _season(events=_plague(None, 30, 80, "ham"))["k"]


def test_the_count_is_judged_only_at_a_seasons_end_and_over_half_of_one() -> None:
    assert _season(at=30, met=30, paid=30, days=30) == {"k": 1000, "met": 31, "paid": 31, "days": 31}
    assert _season(met=20, paid=20, days=20) == {"k": 1000, "met": 0, "paid": 0, "days": 0}


def test_who_comes_brings_coin_and_who_leaves_takes_some() -> None:
    model = _model()
    people = B.households_of("town")

    def after(**grounds_: object) -> dict:
        book = markets.opening_book(_toy(), model, day=0, purse=0)
        book[B.GROWTH] = {"town": {"k": 1000, "met": LAST, "paid": LAST, "days": LAST}}
        return economy_world.advance(model, book, LAST, LAST, grounds=W.Grounds(develop_k=100, **grounds_))

    still, more, fewer = after(full=frozenset({"town"})), after(), after(losing=frozenset({"town"}))
    own = sum(row["working"] for row in model["holders"].values()
              if row["settlement"] == "town" and row["kind"] in ("retail", "maker"))
    brought = (model["settlements"]["town"]["start_cash"] + own) * 20 // 1000
    held = B.cash_of(still, people)
    assert B.cash_of(more, people) - held == brought == more["ledger"][B.IN] == more["ledger"][B.DAYS][-1]["in"] > 0
    assert held - B.cash_of(fewer, people) == held * 20 // 1000 == fewer["ledger"][B.OUT] - still["ledger"].get(B.OUT, 0)
    assert all(B.balanced(book, 0) for book in (still, more, fewer))


def test_seasons_end_as_the_worlds_calendar_says() -> None:
    year = {"days_per_year": 40, "season_days": [40, 0, 0, 0, 0, 0]}
    assert [day for day in range(100) if G.season_ends(day, year)] == [39, 79]
    assert G.season_begins(50, year) == 40 and G.season_begins(30, year) == 0
    assert G.spans(57, 62, {"days_per_year": 360}, daily=False, growing=True) == [(57, 59), (60, 62)]
    assert G.spans(57, 62, {"days_per_year": 360}, daily=False, growing=False) == [(57, 62)]
    assert G.spans(5, 7, {}, daily=True, growing=True) == [(5, 5), (6, 6), (7, 7)]


# -- in a campaign ---------------------------------------------------------------------------------------------------
def _counted(doc: dict, **row: int) -> dict:
    """The campaign on the eve of its season's last day, each settlement with a season behind it."""
    doc = copy.deepcopy(doc)
    model = M.model_of(w.sim(doc))
    last = next(day for day in range(500) if G.season_ends(day, model) and day > w.sim(doc)["world_economy"]["last_day"])
    count = last - G.season_begins(last, model)
    book = w.sim(doc)["world_economy"]
    book["last_day"] = last - 1
    book[B.GROWTH] = {sid: {"k": 1000, "met": count, "paid": count, "days": count, **row} for sid in model["settlements"]}
    return w.at_minute(doc, (last - 1) * w.DAY)


def _ran(doc: dict, to: int) -> tuple[dict, list]:
    found, _ = economy_world.economy_day(w.sim(doc), before=0, after=to * w.DAY)
    return w.made(doc, *found), found


def test_a_town_that_grew_wants_more_the_next_day_and_the_book_balances(monkeypatch) -> None:
    monkeypatch.setattr(grounds, "full", lambda *_: frozenset())
    doc = _counted(w.document())
    last = w.sim(doc)["world_economy"]["last_day"] + 1
    old = M.model_of(w.sim(doc))["settlements"][w.CITY]
    after, [change] = _ran(doc, last)
    assert isinstance(change, c.EconomyAdvanced) and change.growth[w.CITY]["k"] == 1020
    new = M.model_of(w.sim(after))["settlements"][w.CITY]
    assert new["households"] == old["households"] * 1020 // 1000 and new["size"] == old["size"]
    assert new["accept"] == old["accept"] and new["wage_k"] == old["wage_k"] and w.balanced(after)


def test_days_at_once_are_the_days_one_by_one_over_a_seasons_end(monkeypatch) -> None:
    monkeypatch.setattr(grounds, "full", lambda *_: frozenset())
    doc = _counted(w.document())
    first = w.sim(doc)["world_economy"]["last_day"] + 1
    at_once, _ = _ran(doc, first + 3)
    one = doc
    for day in range(first, first + 4):
        one, _ = _ran(one, day)
    assert w.book(at_once) == w.book(one)
    assert w.book(one)[B.GROWTH][w.CITY] == {"k": 1020, "met": 3, "paid": 3, "days": 3}


def test_a_siege_a_storming_and_ruins_cost_people() -> None:
    doc = w.document()
    model = M.model_of(w.sim(doc))
    assert grounds.losing(w.sim(doc), model, LAST) == frozenset()
    fought = copy.deepcopy(doc)
    w.sim(fought).setdefault("politics", {})["wars"] = {"war:1": {"stormed": {w.CITY: LAST - 5}}}
    assert grounds.losing(w.sim(fought), model, LAST) == {w.CITY}
    assert grounds.losing(w.sim(fought), model, LAST + 60) == frozenset()  # the season before
    held = copy.deepcopy(doc)
    w.sim(held).setdefault("politics", {})["sieges"] = {"siege:1": {"place": w.CITY, "since": 50}}
    assert grounds.losing(w.sim(held), model, LAST) == {w.CITY}
    assert grounds.losing(w.sim(w.hurt(doc, w.SMITHY, P.RUINED)), model, LAST) == {w.TOWN}
    assert grounds.losing(w.sim(w.hurt(doc, w.SMITHY, P.SHUT)), model, LAST) == frozenset()


def test_a_ruin_nobody_rebuilds_drives_nobody_away() -> None:
    doc = w.document()
    model = M.model_of(w.sim(doc))
    ruin = w.hurt(doc, w.SMITHY, P.RUINED)
    left = copy.deepcopy(ruin)
    w.sim(left)["world_model"].setdefault("place_works", {}).setdefault("places", {})[w.SMITHY] = {"no_repair": True}
    empty = copy.deepcopy(ruin)
    world = w.sim(empty)["world_model"]
    for part in ("providers", "npcs"):
        world[part] = {key: row for key, row in world[part].items() if row.get("location_id") != w.SMITHY}
    world["locations"][w.SMITHY] = {**world["locations"][w.SMITHY], "services": []}
    assert grounds.losing(w.sim(ruin), model, LAST) == {w.TOWN}
    assert grounds.losing(w.sim(left), model, LAST) == frozenset() == grounds.losing(w.sim(empty), model, LAST)


def test_no_growth_with_the_setting_off(monkeypatch) -> None:
    from app.apps.rpg.rules import settings

    monkeypatch.setattr(settings, "amount", lambda simulation, key: 0 if key == "settlements_develop" else 100)
    doc = _counted(w.document(), k=1100)
    after, [change] = _ran(doc, w.sim(doc)["world_economy"]["last_day"] + 1)
    assert not change.growth and w.book(after)[B.GROWTH] == w.book(doc)[B.GROWTH]
