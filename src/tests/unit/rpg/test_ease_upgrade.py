"""A running campaign gets the coarse ration on every provisions stall, and its stalls keep all they had
(docs/rpg/improvements-after-vesper-9.md, section 3)."""
from __future__ import annotations

import copy

from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.pricing import STAPLE_SHARES
from app.apps.rpg.rules.economy.staples import COARSE_RATION, with_stalls
from app.apps.rpg.rules.survival import nourishment
from app.apps.rpg.session.upgrades.ease import upgrade_ease

TOWN = "loc:town"


def _world() -> dict:
    return with_stalls({
        "locations": {TOWN: {"location_id": TOWN, "name": TOWN, "land": {"settlement": TOWN, "kind": "town"}}},
        "providers": {}, "offers": {}, "item_definitions": {},
    })


def _running() -> dict:
    """A campaign from before the coarse ration, whose stall has sold some of what it keeps."""
    world = _world()
    world["offers"] = {provider: [{**row, "sold": 3} for row in rows if row.get("offer_key") != "coarse_ration"]
                       for provider, rows in world["offers"].items()}
    world["item_definitions"] = {key: row for key, row in world["item_definitions"].items() if key != COARSE_RATION}
    return {"simulation_state": {"world_model": world}}


def test_the_coarse_ration_joins_every_stall_and_the_rest_stays_as_it_was() -> None:
    before = _running()
    after = upgrade_ease(copy.deepcopy(before))
    rows = after["simulation_state"]["world_model"]["offers"][f"stall:{TOWN}"]
    assert rows[:-1] == before["simulation_state"]["world_model"]["offers"][f"stall:{TOWN}"]
    assert rows[-1]["offer_key"] == "coarse_ration"
    made = next(row for row in _world()["offers"][f"stall:{TOWN}"] if row["offer_key"] == "coarse_ration")
    assert rows[-1] == made  # what a new campaign's stall sells
    assert after["simulation_state"]["world_model"]["item_definitions"][COARSE_RATION]["quality"] == "poor"
    assert upgrade_ease(copy.deepcopy(after)) == after


def test_a_campaign_with_no_world_model_is_left_alone() -> None:
    assert upgrade_ease({"simulation_state": {}}) == {"simulation_state": {}}


def test_it_costs_half_a_travel_ration_and_feeds_three_quarters_as_well() -> None:
    assert STAPLE_SHARES["coarse_ration"] * 2 == STAPLE_SHARES["ration"]
    coarse, travel = (nourishment({}, {"category": "food", "kcal": 2500, "quality": quality})
                      for quality in ("poor", "plain"))
    assert coarse["points"] == travel["points"] * 75 // 100


def test_it_never_costs_more_than_half_a_days_work_where_it_is_sold() -> None:
    """A world whose meals are dear priced the poor's food out of the reach of the hands it is for."""
    model = {"settlements": {TOWN: {"wage_k": 16_000}, "loc:poor": {"wage_k": 800}}}  # 20 and 1 for ten hours' work
    assert [market_trade._coarse_most(model, TOWN, level) for level in (600, 1000, 1200, 2000)] == [7, 7, 8, 10]
    assert market_trade._coarse_most(model, "loc:poor", 1000) == 1


def test_nobody_buys_a_staple_for_more_than_a_share_of_what_a_stall_asks_today(monkeypatch) -> None:
    """The coarse ration cost 4 where its cap holds and was written as 20, so a keeper paid 10 for it: endless coin."""
    from app.apps.rpg.rules.economy.trade import sell

    place = "loc:market"
    world = with_stalls({
        "locations": {place: {"location_id": place, "name": place, "land": {"settlement": place, "kind": "town"}}},
        "providers": {"npc:keeper": {"provider_id": "npc:keeper", "provider_name": "Keeper", "location_id": place,
                                     "service_kinds": ["shop_goods"]}},
        "offers": {"npc:keeper": []}, "item_definitions": {}})
    simulation = {
        "world_model": world, "present_npc_state": {"present_npc_ids": ["npc:keeper"]},
        "player_state": {"location_id": place, "inventory_state": {"currency": {"copper": 0}, "items": [
            {"item_id": COARSE_RATION, "definition_id": COARSE_RATION, "name": "Coarse ration", "category": "food",
             "qty": 1}]}}}
    monkeypatch.setattr(market_trade, "stall_price", lambda simulation, stall, key, price: 4)
    sale = sell(simulation, COARSE_RATION, "npc:keeper")
    assert sale is not None and sale.kind == "sold"
    assert [change.delta_copper for change in sale.changes if hasattr(change, "delta_copper")] == [2]  # half of 4, not of the 6 written
