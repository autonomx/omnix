"""The world economy, phase 3 (docs/rpg/design/world-economy.md, sections 6, 10 and 20): roads and trade.

Routes between markets, self-sufficiency by size with towns buying what villages spare, goods received by route,
caravans' life (departure, arrival, scheduled loss, waiting and turning back, owners' will), conservation with a lost
caravan's purse sunk, catch-up equality with caravans, a caravan saved on the road, and a loaded hero as a target.
"""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.economy import caravans, markets, quotes, routes
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.economy import world as economy_world

FOOD = "goods:food"
CLOTH = "goods:cloth"


def _place(name: str, size: str = "", kind: str = "town", region: str = "vale", site: str = "") -> dict:
    land = {"kind": kind, **({"size": size} if size else {}), **({"site": site} if site else {}),
            **({"settlement": name} if kind == "town" else {})}
    return {"name": name.title(), "region_id": region, "land": land}


def _farmland() -> dict:
    """A town and two villages a day's road from it; a third village beyond the first, and a lone hamlet."""
    return {"locations": {"market": _place("market", "town"), "east": _place("east", "village"),
                          "west": _place("west", "village"), "far": _place("far", "village"),
                          "lone": _place("lone", "hamlet", region="isle"),
                          "ford": _place("ford", kind="site", site="ford")},
            "routes": [{"id": "road:east", "from": "market", "to": "east", "travel_time": "1 day"},
                       {"id": "road:west-a", "from": "market", "to": "ford", "travel_time": "20 hours"},
                       {"id": "road:west-b", "from": "ford", "to": "west", "travel_time": "8 hours"},
                       {"id": "road:far", "from": "east", "to": "far", "travel_time": "2 days"}]}


def _founded() -> tuple[dict, dict]:
    return markets.founded(_farmland(), {}, day=0, purse=0)


def _stands(model: dict, **danger: int) -> dict:
    return {key: {"danger": danger.get(key.split("|")[-1], 0), "open": True} for key in model["routes"]}


def test_routes_join_markets_along_roads_and_never_through_a_third() -> None:
    world, _ = _founded()
    found = world["economy"]["routes"]
    assert sorted(found) == ["route:east|far", "route:east|market", "route:market|west"]
    assert found["route:market|west"]["days"] == 2  # 28 hours of road: two started days
    assert found["route:market|west"]["roads"] == ["road:west-a", "road:west-b"]
    assert found["route:east|far"]["days"] == 2 and found["route:east|market"]["days"] == 1
    assert "lone" not in {end for row in found.values() for end in (row["a"], row["b"])}


def test_villages_feed_the_town_and_a_lone_hamlet_still_feeds_itself() -> None:
    world, _ = _founded()
    model = world["economy"]
    output = {holder: row["output_k"] for holder, row in model["holders"].items() if row.get("kind") == "maker"}
    village_food = model["settlements"]["east"]["demand_k"]["food"]
    assert output["maker:east:goods:food"] == village_food * 1300 // F.K  # a village makes 1.3 times its food
    town_food = model["settlements"]["market"]["demand_k"]["food"]
    spared = (output["maker:east:goods:food"] - village_food) + (output["maker:west:goods:food"] - village_food)
    # east also reaches far, a village: it spares to one town; the town makes its food less what both spare it
    assert output["maker:market:goods:food"] == max(town_food * 600 // F.K, town_food - spared)
    lone = model["settlements"]["lone"]["demand_k"]["food"]
    assert output["maker:lone:goods:food"] == lone * F.SELF_SUFFICIENCY_K // F.K  # no road: phase 2's rule


def test_a_village_buys_the_towns_wares_only_as_far_as_its_spare_food_pays() -> None:
    world, _ = _founded()
    model = world["economy"]
    east, lone = model["settlements"]["east"], model["settlements"]["lone"]
    assert "cloth" in east["received"] and "holder:east:cloth" in model["holders"]
    assert east["demand_k"]["cloth"] < east["households"] * F.DEMAND_K["cloth"]  # bounded by its trade
    assert "cloth" not in lone["accept"] and not lone["received"]  # a hamlet with no road receives nothing
    far = model["settlements"]["far"]
    assert not far["received"]  # far reaches only a village, which makes no wares and buys no food


def _short_town(world: dict, book: dict) -> dict:
    """The town's food gone, and east's food maker holding a surplus well above east's target."""
    out = deepcopy(book)
    for holder in quotes.retail_holders(world["economy"], "market", FOOD):
        out["holders"][holder]["counts"]["market"][FOOD] = 0
    target = quotes.target(world["economy"], "east", FOOD)
    out["holders"]["maker:east:goods:food"]["counts"] = {"east": {FOOD: target * 3}}
    return out


def test_a_caravan_carries_a_surplus_to_a_shortage_and_coin_is_conserved() -> None:
    world, book = _founded()
    model, book = world["economy"], _short_town(*_founded())
    day = book["last_day"] + 1
    after = economy_world.advance(model, book, day, day, _stands(model))
    sent = {key: row for key, row in after["caravans"].items() if row["origin"] == "east" and FOOD in row["load"]}
    assert len(sent) == 1
    caravan_id, row = next(iter(sent.items()))
    assert caravan_id == f"caravan:holder:east:food:east:market:{day}" and row["state"] == "travelling"
    assert row["arrives"] == day + 1 and row["owner"] == "holder:east:food"
    assert B.balanced(after, 0)
    later = economy_world.advance(model, after, day + 1, day + 1, _stands(model))
    assert later["caravans"][caravan_id]["state"] == "arrived"
    assert quotes.held(model, later, "market", FOOD) > 0
    assert later["ledger"]["caravans"]["caravan_arrived"] >= 1 and B.balanced(later, 0)
    assert all(row["before"] - row["sunk"] - row["out"] == row["after"] for row in later["ledger"]["days"])


def test_a_lost_caravan_sinks_its_purse_and_its_owner_waits_before_sending_again() -> None:
    world, book = _founded()
    model = world["economy"]
    book = _short_town(world, book)
    day = book["last_day"] + 1
    stands = _stands(model, market=100)  # every route to the town at the worst danger: guards hired, some lost
    caravan_id = f"caravan:holder:east:food:east:market:{day}"
    loss = caravans.loss_day(caravan_id, "go", day + 1, 1, 100, True)
    after = economy_world.advance(model, book, day, day + 1, stands)
    row = after["caravans"][caravan_id]
    assert row["guards"] == F.GUARD_PER_DAY
    assert B.balanced(after, 0)
    if loss is None:  # the seeded schedule spared it: it arrived, and guards were paid to east's households
        assert row["state"] == "arrived"
        return
    assert row["state"] == "lost" and after["ledger"]["sunk"]["caravan_lost"] == F.GUARD_PER_DAY
    assert any(note["kind"] == "caravan_lost" for note in after["notable"])
    assert not caravans.willing(after, "holder:east:food", "route:east|market", day + 2)


def test_a_loss_is_scheduled_at_departure_and_tracks_danger() -> None:
    assert caravans.loss_day("x", "go", 5, 6, 0, False) is None
    lost = [caravans.loss_day(f"x{n}", "go", 5, 6, 80, False) for n in range(3000)]
    share = sum(1 for day in lost if day is not None) / 3000
    assert 0.11 < share < 0.16 and all(day is None or 5 <= day <= 10 for day in lost)
    guarded = sum(1 for n in range(3000) if caravans.loss_day(f"x{n}", "go", 5, 6, 80, True) is not None) / 3000
    assert 0.05 < guarded < 0.09
    assert lost == [caravans.loss_day(f"x{n}", "go", 5, 6, 80, False) for n in range(3000)]  # seeded


def test_on_a_closed_road_a_caravan_waits_three_days_then_brings_its_load_home() -> None:
    world, book = _founded()
    model = world["economy"]
    book = _short_town(world, book)
    day = book["last_day"] + 1
    west = {key: {"danger": 0, "open": key != "route:east|market"} for key in model["routes"]}
    departed = economy_world.advance(model, book, day, day, _stands(model))
    caravan_id = f"caravan:holder:east:food:east:market:{day}"
    assert departed["caravans"][caravan_id]["load"][FOOD] > 0
    waited = economy_world.advance(model, departed, day + 1, day + 3, west)
    assert waited["caravans"][caravan_id]["state"] == "waiting"
    back = economy_world.advance(model, waited, day + 4, day + 5, west)
    row = back["caravans"][caravan_id]
    if row["state"] == "lost":  # its waiting or the way back may be scheduled to lose it (danger 0: never)
        pytest.fail("a road without danger loses no caravan")
    assert row["state"] == "arrived" and row["at"] == "east" and row["sold"] == 0  # home, the load back in its stall
    assert any(note["kind"] == "caravan_home" and note["caravan"] == caravan_id for note in back["notable"])
    assert quotes.count_of(back, "holder:east:food", "market", FOOD) == 0  # none of it reached the town
    assert B.balanced(back, 0)


def test_n_days_at_once_equal_n_single_days_with_caravans_on_the_road() -> None:
    world, book = _founded()
    model, book = world["economy"], _short_town(world, book)
    stands = _stands(model, market=70, far=40)
    first = book["last_day"] + 1
    at_once = economy_world.advance(model, book, first, first + 29, stands)
    one_by_one = book
    for day in range(first, first + 30):
        one_by_one = economy_world.advance(model, one_by_one, day, day, stands)
    assert at_once == one_by_one and at_once["ledger"].get("caravans")


def test_a_caravan_saved_on_the_road_is_spared_and_its_owner_pays() -> None:
    world, book = _founded()
    book = _short_town(world, book)
    day = book["last_day"] + 1
    after = economy_world.advance(world["economy"], book, day, day, _stands(world["economy"]))
    caravan_id = next(key for key, row in after["caravans"].items() if row["origin"] == "east")
    after["caravans"][caravan_id]["loss_day"] = day + 1
    simulation = {"world_model": world, "world_economy": after, "player_state": {"currency": {"copper": 0}}}
    assert caravans.on_the_road(simulation, "vale")[0] == caravan_id
    saved, lines = caravans.rescued(simulation, caravan_id)
    spared, paid = saved[0], saved[1:]
    assert isinstance(spared, c.CaravanSpared)
    reward = after["caravans"][caravan_id]["basis"] * F.RESCUE_REWARD_K // F.K
    assert [(p.delta_copper, p.counterparty) for p in paid] == ([(reward, "holder:east:food")] if reward else [])
    assert lines[0] == "The caravan's goods go on their way."



def _a_caravan_east() -> tuple[dict, dict, int, str]:
    world, book = _founded()
    book = _short_town(world, book)
    day = book["last_day"] + 1
    after = economy_world.advance(world["economy"], book, day, day, _stands(world["economy"]))
    caravan_id = next(key for key, row in after["caravans"].items() if row["origin"] == "east")
    return world, after, day, caravan_id


def _closed(model: dict, route: str) -> dict:
    return {**_stands(model), route: {"danger": 0, "open": False}}


def test_a_caravan_that_waited_out_a_closed_road_on_its_last_day_arrives_when_it_opens() -> None:
    world, book, day, caravan_id = _a_caravan_east()
    model, route = world["economy"], book["caravans"][caravan_id]["route"]
    assert book["caravans"][caravan_id]["arrives"] == day + 1
    book = economy_world.advance(model, book, day + 1, day + 1, _closed(model, route))
    assert book["caravans"][caravan_id]["state"] == "waiting"
    book = economy_world.advance(model, book, day + 2, day + 2, _stands(model))
    assert book["caravans"][caravan_id]["state"] == "arrived"


def test_a_waiting_caravan_meets_only_the_waitings_dangers_and_its_road_loss_moves_on() -> None:
    world, book, day, caravan_id = _a_caravan_east()
    model, route = world["economy"], book["caravans"][caravan_id]["route"]
    book["caravans"][caravan_id].update(arrives=day + 5, loss_day=day + 2)
    book = economy_world.advance(model, book, day + 1, day + 2, _closed(model, route))
    assert book["caravans"][caravan_id]["state"] == "waiting"  # the road's loss day passed while it waited
    book = economy_world.advance(model, book, day + 3, day + 3, _stands(model))
    row = book["caravans"][caravan_id]
    assert row["state"] == "travelling" and row["loss_day"] == day + 4 and row["arrives"] == day + 7


def test_a_caravan_saved_once_is_not_set_upon_or_saved_again() -> None:
    world, book, day, caravan_id = _a_caravan_east()
    doc = {"simulation_state": {"world_model": world, "world_economy": book,
                                "player_state": {"currency": {"copper": 0}}}}
    doc, _ = reduce(doc, [c.CaravanSpared(caravan_id=caravan_id)])
    simulation = doc["simulation_state"]
    assert caravans.on_the_road(simulation, "vale") == ("", {})
    assert caravans.rescued(simulation, caravan_id) == ([], [])


def test_the_reducer_spares_a_caravan_under_way_and_refuses_one_that_ended() -> None:
    doc = {"simulation_state": {"world_economy": {"caravans": {
        "caravan:a": {"cash": 0, "state": "travelling", "loss_day": 9},
        "caravan:b": {"cash": 0, "state": "arrived"}}}}}
    after, _ = reduce(doc, [c.CaravanSpared(caravan_id="caravan:a")])
    assert after["simulation_state"]["world_economy"]["caravans"]["caravan:a"]["loss_day"] is None
    with pytest.raises(ChangeRejected):
        reduce(doc, [c.CaravanSpared(caravan_id="caravan:b")])


def test_a_routes_danger_and_whether_it_is_open_come_from_the_world() -> None:
    world, _ = _founded()
    model = world["economy"]
    world["routes"][0]["status"] = "blocked"  # the story closed the road to east
    simulation = {"causal_world_runtime": {
        "pressure_plan": {"pressures": [{"pressure_id": "wolves", "levers": [{"action": "defeat:wolf"}],
                                         "next_tick_delta": {"target_id": "vale"}}]},
        "state": {"cells": {"wolves": {"values": {"pressure_severity": 95.4}},
                            "vale": {"values": {"trade_access": 25}}}}}}
    stands = routes.conditions(simulation, world, model)
    assert stands["route:east|market"]["open"] is False
    assert stands["route:market|west"] == {"danger": 95, "open": False, "journeys": {"market": 1, "west": 1}}
    simulation["causal_world_runtime"]["state"]["cells"]["wolves"]["values"]["pressure_severity"] = 60
    assert routes.conditions(simulation, world, model)["route:market|west"]["open"] is True
