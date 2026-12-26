"""What the ground gives, and how much of it is carried (docs/rpg/design/professions.md, section 8)."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.trades_view import trades_view
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.crafts import materials as M, stands, trades as T
from app.apps.rpg.rules.economy import carrying, market_trade, trade as shops
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from app.apps.rpg.rules.interactions.items import drop_item, each_of, pick_up
from app.apps.rpg.session.upgrades.trades import upgrade_trades
from tests.unit.rpg.crafts_world import CITY, balanced, forge_city, goods, trade

WILD = "location:aurelia:moonroot-ruins"
NOON = 720


@pytest.fixture
def broad(monkeypatch: pytest.MonkeyPatch) -> None:
    """A hero who can carry whatever a go finds."""
    monkeypatch.setattr(F, "HAND_BULK", 1000)


def wild(site: str = "forest", **land: Any) -> dict[str, Any]:
    """The hero at a wild place of a kind of ground, at noon of their day."""
    doc = reduce(forge_city(), [c.LocationChanged(location_id=WILD, location_name="The wild")])[0]
    simulation = doc["simulation_state"]
    place = simulation["world_model"]["locations"][WILD]
    place["land"] = {**(place.get("land") or {}), "kind": "wild", "settlement": False, "site": site, **land}
    simulation["environment"]["absolute_minutes"] = 1440 * 100 + NOON
    return doc


def light(doc: dict[str, Any]) -> dict[str, Any]:
    world = doc["simulation_state"]["world_model"]
    world["items"].append({"id": "item:t:lamp", "name": "Lamp", "type": "tool", "gear": {"kind": "light", "rarity": "common"}})
    from tests.unit.rpg.crafts_world import give

    give(doc, "item:t:lamp")
    return doc


def go(doc: dict[str, Any], good: str = "", want=lambda found: found.changes[1:]) -> Any:
    """A go whose roll does what ``want`` asks."""
    simulation = doc["simulation_state"]
    for number in range(200):
        found = stands.gather(simulation, good, turn_key=f"t{number}", now=0 + simulation["environment"]["absolute_minutes"])
        if found.refused or want(found):
            return found
    raise AssertionError("no such roll in two hundred")


def natural(number: int):
    return lambda found: found.rolls[0]["natural"] == number


def usual(found: Any) -> bool:
    """A go that found something, and nothing besides."""
    return found.rolls[0]["natural"] != 20 and len(found.changes) > 1


def taken(found: Any) -> dict[str, int]:
    return {change.definition_id: change.quantity for change in found.changes if change.type == "item_added"}


def later(doc: dict[str, Any], days: int) -> dict[str, Any]:
    doc = deepcopy(doc)
    doc["simulation_state"]["environment"]["absolute_minutes"] += days * 1440
    return doc


def test_a_go_takes_from_the_stand_and_the_stand_comes_back(broad: None) -> None:
    doc = wild()
    simulation = doc["simulation_state"]
    assert stands.stands(simulation, WILD) == {"materials": 9, "medicine": 3, "timber": 24}
    found = go(doc, "timber", usual)
    assert not found.refused and found.minutes == F.GATHER_MINUTES, found.lines
    assert set(taken(found).values()) <= {6, 8}
    after = reduce(doc, found.changes)[0]
    left = stands.stands(after["simulation_state"], WILD)["timber"]
    assert left == 24 - sum(taken(found).values())
    assert after["simulation_state"]["crafts"]["hours"]["minutes"] == F.GATHER_MINUTES
    assert stands.stands(later(after, 3)["simulation_state"], WILD)["timber"] == left + 2  # two thirds of one a day
    assert stands.stands(later(after, 90)["simulation_state"], WILD)["timber"] == 24


def test_a_stand_worked_out_says_when_there_is_more(broad: None) -> None:
    doc = wild()
    simulation = doc["simulation_state"]
    day = T.today(simulation)
    simulation["crafts"] = {"stands": {WILD: {"timber": {"left": 90, "day": day}}}}
    found = go(doc, "timber", usual)
    assert sum(taken(found).values()) == 1
    assert any("That is all there is of it for now. Come back tomorrow." in line for line in found.lines), found.lines
    after = reduce(doc, found.changes)[0]
    none = go(after, "timber")
    assert none.refused and "Come back tomorrow." in none.lines[0] and not none.changes
    assert not go(after).refused  # another good of the same ground


def test_medicine_grows_by_the_season() -> None:
    doc = wild("lake")
    simulation = doc["simulation_state"]
    today = T.today(simulation)
    year = [stands._come_back(simulation, "medicine", day, day + 1) for day in range(today, today + 400)]
    assert set(year) == {0, 6, 12}
    # the days by themselves come to what the years by their sum do
    assert stands._come_back(simulation, "medicine", today, today + 400) == sum(year)


def test_a_mine_asks_for_a_light_and_a_forest_for_the_day() -> None:
    doc = wild("mine")
    refused = go(doc, "metal")
    assert refused.refused and "you need a light" in refused.lines[0]
    assert not go(light(doc), "metal").refused
    night = wild()
    night["simulation_state"]["environment"]["absolute_minutes"] += 14 * 60 - NOON + 720 - 60 * 13 + 60 * 11
    assert go(night).refused and "too dark" in go(night).lines[0]


def test_no_more_is_taken_than_there_is_room_for_and_none_is_refused_unspent() -> None:
    doc = wild()
    left = stands.room(doc["simulation_state"], "timber")
    assert 0 < left < 6
    found = go(doc, "timber", usual)
    assert sum(taken(found).values()) == left
    assert any("room for only" in line for line in found.lines)
    full = reduce(doc, found.changes)[0]
    refused = go(full, "timber")
    assert refused.refused and "no room" in refused.lines[0] and not refused.changes


def test_a_trade_finds_more_and_is_better_at_it(broad: None) -> None:
    doc = wild()
    plain = go(doc, "timber", lambda found: found.rolls[0]["natural"] == 19)
    trade(doc, "carpentry", "master", 200)
    able = go(doc, "timber", natural(19))
    assert able.rolls[0]["bonus"] == plain.rolls[0]["bonus"] + T.BONUS["master"]
    assert able.rolls[0]["terms"][-1]["value"] == T.BONUS["master"]
    assert sum(taken(plain).values()) == 8 and sum(taken(able).values()) == 12  # a third more, and two thirds more


def test_an_authors_yields_replace_what_the_kind_of_ground_bears() -> None:
    doc = wild()
    world = doc["simulation_state"]["world_model"]
    world["professions"] = {"yields": [{"place": WILD, "goods": [{"good": "metal", "rich": "poor"}]}]}
    assert stands.stands(doc["simulation_state"], WILD) == {"metal": 4}
    refused = go(doc, "timber")
    assert refused.refused and "This ground bears no" in refused.lines[0]
    # a settlement can be given one, and has none by itself
    assert stands.stands(doc["simulation_state"], CITY) == {}
    world["professions"]["yields"].append({"place": CITY, "goods": [{"good": "stone", "rich": "rich"}]})
    assert stands.stands(doc["simulation_state"], CITY) == {"stone": 80}


def _finds(doc: dict[str, Any], *things: dict[str, Any], **where: str) -> dict[str, Any]:
    world = doc["simulation_state"]["world_model"]
    world["professions"] = {"finds": [{**(where or {"place": WILD}), "things": list(things)}]}
    return doc


def test_a_natural_twenty_finds_a_thing_once(broad: None) -> None:
    doc = _finds(wild(), {"item_id": "item:t:sword", "weight": 1, "once": True}, ground="forest")
    found = go(doc, "timber", natural(20))
    assert taken(found).get("item:t:sword") == 1, found.lines
    after = reduce(doc, found.changes)[0]
    assert after["simulation_state"]["crafts"]["finds"] == ["forest:item:t:sword"]
    again = go(later(after, 1), "timber", natural(20))
    assert "item:t:sword" not in taken(again) and len(taken(again)) == 2  # another good of the ground instead


def test_a_find_there_is_no_room_for_lies_where_it_was_found() -> None:
    doc = _finds(wild(), {"item_id": "goods:timber", "weight": 1, "once": False})
    found = go(doc, "timber", natural(20))
    assert any("leave it lying here" in line for line in found.lines), found.lines
    after = reduce(doc, found.changes)[0]
    up = pick_up(after["simulation_state"], "goods:timber")
    assert up.refused and "no room" in up.lines[0]  # it lies there, and is too much still


def test_what_is_laid_down_is_taken_up_as_far_as_there_is_room() -> None:
    doc = goods(wild(), timber=12)
    simulation = doc["simulation_state"]
    row = next(row for row in M.pack(simulation) if definition_id_of(row) == M.good_for(simulation, "timber")[0])
    down = reduce(doc, drop_item(simulation, row["item_id"], everything=True).changes)[0]
    space = stands.room(down["simulation_state"], "timber")
    assert 0 < space < 12
    up = pick_up(down["simulation_state"], row["item_id"], everything=True)
    assert up.changes[0].quantity == space and f"the other {12 - space}" in up.lines[0], up.lines


def test_two_goods_taken_up_by_one_line_share_the_room_there_is() -> None:
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules.routines import clock

    doc = goods(wild(), timber=12, stone=12)
    for row in [row for row in M.pack(doc["simulation_state"]) if M.group_of(doc["simulation_state"], definition_id_of(row))]:
        doc = reduce(doc, drop_item(doc["simulation_state"], row["item_id"], everything=True).changes)[0]
    simulation = doc["simulation_state"]
    timber, stone = (M.good_for(simulation, group)[0] for group in ("timber", "stone"))
    room = carrying.room(simulation, clock(simulation) // 1440)
    both = each_of(pick_up, simulation, timber, ((stone, 12),), quantity=2)
    held = {change.item_id: change.quantity for change in both.changes}
    weight = {one: carrying.bulk_of(simulation, one) for one in (timber, stone)}
    assert held[timber] == 2 and 0 < held.get(stone, 0) < stands.room(simulation, "stone"), both.lines
    assert sum(weight[one] * many for one, many in held.items()) <= room
    full = each_of(pick_up, simulation, timber, ((stone, 12),), everything=True)
    assert sum(weight[change.item_id] * change.quantity for change in full.changes) <= room


def test_a_good_no_market_knows_is_sold_for_half_and_no_price_moves() -> None:
    doc = goods(forge_city(), stone=4)
    simulation = doc["simulation_state"]
    row = next(row for row in M.pack(simulation) if definition_id_of(row) == M.good_for(simulation, "stone")[0])
    assert definition_id_of(row) not in market_trade.model_of(simulation)["goods"]
    base = carrying.good_of(simulation, definition_id_of(row))["base"]
    sale = shops.sell(simulation, row["item_id"], quantity=4)
    assert sale.kind == "sold", sale.lines
    paid = next(change for change in sale.changes if change.type == "purse_changed")
    assert paid.delta_copper == max(1, 4 * base // 2)
    assert not any(change.type == "market_goods_moved" for change in sale.changes)
    assert balanced(reduce(doc, sale.changes)[0])


def test_the_page_says_what_the_ground_gives_and_gathers_it() -> None:
    doc = wild()
    rows = {row["good"]: row for row in trades_view(doc)["ground"]}
    assert set(rows) == {"materials", "medicine", "timber"}
    timber = rows["timber"]
    assert timber["units"] == 24 and timber["room"] == 3 and timber["take"]["why_not"] == ""
    assert timber["take"]["card"]["family"] == "provision" and timber["take"]["card"]["slots"] == {"provision": "gather", "good": "timber"}
    assert trades_view(forge_city())["ground"] == []


def test_goods_of_an_older_campaign_lie_in_one_pile_with_new_ones() -> None:
    doc = wild()
    simulation = doc["simulation_state"]
    one, name = M.good_for(simulation, "stone")
    pack = simulation["player_state"]["inventory_state"]["items"]
    pack += [{"item_id": "old:1", "name": name, "qty": 2, "definition_id": one, "category": "material", "gear": {}},
             {"item_id": "old:2", "name": name, "qty": 3, "definition_id": one},
             {"item_id": "old:3", "name": name, "qty": 1, "definition_id": one, "act_id": "act:1"}]
    del simulation["crafts"]
    upgrade_trades(doc)
    after = goods(doc, stone=1)
    rows = [row for row in M.pack(after["simulation_state"]) if definition_id_of(row) == one]
    assert sorted(row["qty"] for row in rows) == [1, 6]
    assert [row["item_id"] for row in rows if row.get("act_id")] == ["old:3"]
    assert all(carrying.bulk_of(after["simulation_state"], definition_id_of(row)) > 0 for row in rows)


@pytest.mark.parametrize("group", stands.GOODS)
def test_every_good_has_its_figures(group: str) -> None:
    assert len(stands.FULL[group]) == 3 and stands.PLAIN_GO[group] >= 1
    assert group == "medicine" or stands.A_DAY[group] > 0


def test_a_go_is_asked_for_through_the_provisioning_rule() -> None:
    doc = wild()
    found = survival.provision(doc["simulation_state"], "gather", turn_key="t", now=1440 * 100 + NOON, good="timber")
    assert not found.refused and found.minutes == F.GATHER_MINUTES
