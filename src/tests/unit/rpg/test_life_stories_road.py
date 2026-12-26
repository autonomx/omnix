"""A keeper short of coin because the road is choked (docs/rpg/design/life-stories.md, section 5; Q-986 and Q-1008)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.economy import access as roads
from app.apps.rpg.rules.economy import trade
from app.apps.rpg.rules.economy.trade import purse
from app.apps.rpg.rules.life_stories import road
from app.apps.rpg.rules.social import telling, view
from app.apps.rpg.rules.undertakings import day
from app.apps.rpg.rules import undertaking_figures as F
from app.apps.rpg.rules.undertakings.troubles import open_of, troubles
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_ending import U, _given, _plan
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _balanced, _document, _sim
from app.apps.rpg.foundation.state.causes_book import brought

KEEPERS = {SQUARE: {ELARA: SQUARE, TOMAS: SQUARE}}
MAY = {ELARA, TOMAS, MIRI}


@pytest.fixture()
def access(monkeypatch) -> dict:
    """How open the trade into the town is, for a test to move."""
    now = {"value": 20.0}
    monkeypatch.setattr(roads, "trade_access", lambda simulation, place: now["value"])
    monkeypatch.setattr(road, "keepers", lambda simulation: KEEPERS)
    monkeypatch.setattr(F, "ORDINARY_IN", 0)
    from app.apps.rpg.rules.undertakings import choose

    monkeypatch.setattr(choose, "active", lambda simulation: [SQUARE])
    return now


def _short(document: dict | None = None, on: int = 7) -> tuple[dict, dict]:
    document = _document() if document is None else document
    document = _apply(document, road.day_of(_sim(document), on, may=MAY))
    trouble, = (row for row in open_of(_sim(document)) if brought(row))
    return document, trouble


def _days(document: dict, first: int, last: int) -> dict:
    for today in range(first, last + 1):
        document = _apply(document, road.day_of(_sim(document), today, may=MAY))
    return document


# -- where trade is judged -----------------------------------------------------------------------------------------------

def _town(own: float | None) -> dict:
    """An inn in a town, a road out of it and a far hamlet no road leads to."""
    places = {"place:inn": ("town:a", "region:a"), "place:road": ("", "region:road"),
              "place:track": ("", "region:track"), "place:hamlet": ("town:b", "region:b")}
    return {
        "world_model": {
            "locations": {one: {"region_id": region, "land": {"settlement": town}}
                          for one, (town, region) in places.items()},
            "routes": [{"id": "r1", "from": "place:inn", "to": "place:road"},
                       {"id": "r2", "from": "place:track", "to": "place:inn"},
                       {"id": "r3", "from": "place:road", "to": "place:track"}]},
        "causal_world_runtime": {"state": {"cells": {
            "region:road": {"values": {"trade_access": 30}}, "region:track": {"values": {"trade_access": 45}},
            **({"region:a": {"values": {"trade_access": own}}} if own is not None else {})}}}}


def test_a_town_that_keeps_no_trade_of_its_own_is_judged_by_the_worst_road_out_of_it() -> None:
    assert roads.trade_into(_town(None), "place:inn") == 30
    assert roads.trade_into(_town(55.0), "place:inn") == 55
    assert roads.trade_into(_town(None), "place:hamlet") is None


def test_what_its_shops_charge_follows_the_same_roads() -> None:
    """The shop's own region kept no trade, so its prices never moved while its keeper ran short because of the road."""
    offer = {"offer_id": "offer:inn:rope", "price": {"copper": 100}}
    asked = {own: trade.price_of(_town(own), {"provider_id": "provider:inn", "location_id": "place:inn"}, offer)
             for own in (None, 55.0, 39.0)}
    assert asked == {None: (120, ["the roads choke trade"]), 55.0: (100, []), 39.0: (120, ["the roads choke trade"])}
    far = {"provider_id": "provider:hamlet", "location_id": "place:hamlet"}
    assert trade.price_of(_town(None), far, offer) == (100, [])


# -- how it begins -------------------------------------------------------------------------------------------------------

def test_a_choked_road_leaves_one_keeper_short_on_the_week_s_turn_with_the_road_as_its_cause(access) -> None:
    assert road.day_of(_sim(_document()), 6, may=MAY) == []
    document, trouble = _short()
    assert trouble["who"] in (ELARA, TOMAS) and trouble["kind"] == "short" and trouble["sum"] > 0
    assert trouble["cause"] == {"from": "road", "place": SQUARE}
    assert [one for one in road.day_of(_sim(document), 14, may=MAY)] == []  # one of them at a time


def test_only_where_the_road_is_choked_and_only_who_may_have_a_trouble(access) -> None:
    assert road.day_of(_sim(_document()), 7, may=set()) == []
    for value in (roads.CHOKED_TRADE, None):
        access["value"] = value
        assert road.day_of(_sim(_document()), 7, may=MAY) == []


def test_it_comes_through_the_day_of_troubles_and_nobody_gets_two_that_day(access, monkeypatch) -> None:
    monkeypatch.setattr(F, "ORDINARY_IN", 100)
    monkeypatch.setattr(F, "ORDINARY_KINDS", (("short", 1),))
    began = [change.trouble["who"] for change in day.troubles_day(_sim(_document()), 7)
             if isinstance(change, c.TroubleBegan)]
    assert len(began) == len(set(began)) and set(began) & {ELARA, TOMAS}


# -- how the road ends it ------------------------------------------------------------------------------------------------

def test_seven_days_of_open_road_in_a_row_end_it_and_a_choked_day_begins_the_count_again(access) -> None:
    document, trouble = _short()
    access["value"] = 60.0
    document = _days(document, 8, 12)
    assert troubles(_sim(document))[trouble["id"]]["road_open"] == 8
    access["value"] = 30.0
    document = _days(document, 13, 13)
    assert "road_open" not in troubles(_sim(document))[trouble["id"]]
    access["value"] = 60.0
    document = _days(document, 15, 21)
    assert troubles(_sim(document))[trouble["id"]]["state"] == "open"
    document = _days(document, 22, 22)
    assert troubles(_sim(document))[trouble["id"]]["settled"] == {
        "how": "answered", "day": 22, "cause": {"kind": "road", "id": SQUARE}}


def test_a_plan_that_raised_the_coin_stops_that_day_and_all_the_hero_put_in_is_theirs_again(access) -> None:
    document, trouble = _short()
    plan = _plan(why={"trouble": trouble["id"]}, total=trouble["sum"], who=trouble["who"])
    document = _apply(document, [c.PurseChanged(delta_copper=500, reason="found", counterparty="outside"),
                                 c.UndertakingBegan(undertaking=plan)])
    before = purse(_sim(document))
    document = _given(document, 9)
    access["value"] = 60.0
    document = _days(document, 8, 15)
    assert _sim(document)["undertakings"]["live"][U]["end"]["cause"] == {"no_longer_needed": True}
    document = _apply(document, day.settle_day(_sim(document), 15))
    assert U not in _sim(document)["undertakings"]["live"]
    assert purse(_sim(document)) == before and _balanced(document)


def test_the_same_keeper_is_not_left_short_again_for_sixty_days(access) -> None:
    kept = {SQUARE: {ELARA: SQUARE}}
    road_keepers, road.keepers = road.keepers, lambda simulation: kept
    try:
        document, _ = _short()
        access["value"] = 60.0
        document = _days(document, 8, 15)
        access["value"] = 20.0
        assert _sim(document)["undertakings"]["roads"] == {ELARA: 15}
        assert road.day_of(_sim(document), 70, may=MAY) == []  # 55 days
        assert road.day_of(_sim(document), 77, may=MAY)
    finally:
        road.keepers = road_keepers


# -- what is said of it --------------------------------------------------------------------------------------------------

def test_whoever_tells_of_it_says_why(access) -> None:
    document, trouble = _short()
    who = trouble["who"]
    document = _apply(document, [c.PrivateHeard(npc_id="hero", day=8, heard={
        "id": "private:1", "about": trouble["id"], "what": "short", "subject": who, "from": who, "first": who,
        "sure": "told", "day": 8, "knows": ["name"]})])
    said, = view.heard_of(_sim(document), who)
    assert said["text"].endswith("now that the roads choke trade.")
    item = {"about": trouble["id"], "what": "short", "subject": who, "knows": ["name"]}
    assert telling.statement(item, {}, who, telling.roads(_sim(document))) == (
        "I am short of coin, now that the roads choke trade")
    assert telling.statement(item, {}, who) == "I am short of coin"
