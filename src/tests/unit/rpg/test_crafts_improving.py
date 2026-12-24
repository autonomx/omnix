"""Improving a piece of one's own (docs/rpg/design/professions.md, section 7)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crafts import acts, improving
from app.apps.rpg.rules.economy import trade as seller
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.rules.interactions.gear_items import band_of
from app.apps.rpg.rules.interactions.items import pack_actions

from tests.unit.rpg.crafts_world import FINE, KNIFE, ONE, SMITH, SWORD, balanced, forge_city, give, goods, next_day, trade


def _pack(doc: dict[str, Any], item_id: str) -> dict[str, Any]:
    pack = A.inventory_state_of(A.player_state_of(doc["simulation_state"]))["items"]
    return next(row for row in pack if row["item_id"] == item_id)


def _improve(doc: dict[str, Any], item_id: str, agreed: tuple[str, ...] = ()):
    return acts.act(doc["simulation_state"], acts.IMPROVE, target_id=item_id, turn_key="t", now=0, agreed=agreed)


def _done(doc: dict[str, Any], item_id: str) -> tuple[dict[str, Any], str, Any]:
    """The campaign after an improvement that was asked and agreed to, the piece's new id, and the outcome."""
    asked = _improve(doc, item_id)
    assert asked.asks, asked.lines
    done = _improve(doc, item_id, tuple(asked.asks[0]["agreed"]))
    assert not done.refused, done.lines
    better = next(change for change in done.changes if change.type == "item_improved")
    return reduce(doc, done.changes)[0], better.new_item_id, done


def test_an_able_smith_improves_their_own_up_to_the_third_tier_and_not_the_fourth() -> None:
    doc = goods(forge_city(), metal=200, timber=200)
    trade(doc, level="able", practice=40)
    held = give(doc, FINE, level=12)
    value, purse = _pack(doc, held)["gear"]["value"], seller.purse(doc["simulation_state"])
    for tier in (1, 2, 3):
        doc, held, done = _done(doc, held)
        assert _pack(doc, held)["gear"]["tiers"] == tier and f"tier {tier} now" in done.lines[0]
        assert not done.rolls and [one.type for one in done.changes].count("item_removed") >= 1
        doc = next_day(doc)
    assert _pack(doc, held)["gear"]["value"] == value  # it sells for no more than it did
    assert seller.purse(doc["simulation_state"]) < purse and balanced(doc)  # the forge's rent
    fourth = _improve(doc, held)
    assert fourth.refused and not fourth.asks and "a master in smithing" in fourth.lines[0]
    assert "improve" not in pack_actions(doc["simulation_state"], _pack(doc, held))


def test_it_is_asked_first_with_what_it_takes_and_what_it_changes() -> None:
    doc = goods(forge_city(), metal=50, timber=50)
    trade(doc)
    held = give(doc, SWORD)
    asked = _improve(doc, held)
    assert asked.refused and not asked.changes and asked.asks[0]["agreed"] == [f"improve:{held}"]
    assert " to " in asked.lines[0] and "tier 1" in asked.lines[0] and "rented forge" in asked.lines[0]
    assert "improve" in pack_actions(doc["simulation_state"], _pack(doc, held))
    # agreeing to one piece says nothing about another
    assert _improve(doc, held, ("improve:item:other",)).asks


def test_who_does_not_know_the_trade_or_lacks_the_goods_is_told_so() -> None:
    doc = forge_city()
    held = give(doc, KNIFE)
    assert "haven't begun" in _improve(doc, held).lines[0]
    trade(doc)
    lacking = _improve(doc, held)
    assert lacking.lines[0].startswith("To improve Plain Knife you need") and not lacking.asks
    only = give(doc, ONE)
    assert _improve(doc, only).refused and "improve" not in pack_actions(doc["simulation_state"], _pack(doc, only))


def test_the_goods_are_worth_four_fifths_of_what_the_tier_adds_and_at_least_one_of_each() -> None:
    doc = goods(forge_city(), metal=200, timber=200)
    trade(doc, level="master", practice=200)
    for one in (KNIFE, FINE):
        simulation = doc["simulation_state"]
        item = _pack(doc, give(doc, one))
        plan = improving.considered(simulation, item)
        assert not plan["why"] and set(plan["units"]) == set(plan["shares"]) and min(plan["units"].values()) >= 1
        before, after, bands = item["gear"], plan["better"].after, band_of(simulation)
        added = (gear.value_at(before["slot"], before["level"], after["position"], bands)
                 - gear.value_at(before["slot"], before["level"], before["position"], bands))
        cost = sum(count * plan["bases"][group] for group, count in plan["units"].items())
        assert added * 8 // 10 <= cost <= added * 8 // 10 + sum(plan["bases"].values())


def test_the_hero_s_own_work_gives_the_piece_a_seller_would() -> None:
    doc = goods(forge_city(), metal=50, timber=50)
    trade(doc)
    held = give(doc, SWORD)
    simulation = doc["simulation_state"]
    offer = {"offer_id": "o", "label": "Better edge", "provider_id": SMITH, "price": {"copper": 10},
             "recipe": {"slots": ["main_hand"], "max_tier": 3}}
    bought = seller.improve(simulation, simulation["world_model"]["providers"][SMITH], offer, item_id=held)
    theirs = next(change for change in bought.changes if change.type == "item_improved")
    ours = next(change for change in _done(doc, held)[2].changes if change.type == "item_improved")
    assert ours == theirs
