"""Coin that is spoken for (docs/rpg/design/after-hollowmere-plan.md, section 3, rule 7; rules/dues.py): what must be paid
soon is what the economy then takes, and a meal bought unasked never leaves the purse short of it."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.dues import dues, looked_to
from app.apps.rpg.rules.economy import carrying, credit, market_trade, property as holdings
from app.apps.rpg.rules.family import home
from app.apps.rpg.rules.meals.counter import served_here
from app.apps.rpg.rules.meals.feed import feed
from app.apps.rpg.rules.meals.told import told
from app.apps.rpg.rules.party.upkeep import party_upkeep
from tests.unit.rpg.test_party_bond import _member
from tests.unit.rpg.test_world_economy_property import (
    CITY, DAY, _at, _given, _lender, _on_day, _purse, _spend_all, _with_an_inn, _with_person,
)

WEEK = 7
HAND = "npc:hand"
FIRST, LAST = 14, 20  # the first and the last day of a world's week


def _holding(act: str, day: int) -> dict:
    doc = _given(_on_day(_with_an_inn(_at()), day), 60_000)
    return reduce(doc, holdings.act(doc["simulation_state"], act).changes)[0]


def _hireling(day: int) -> dict:
    doc = _on_day(_with_person(_at(), HAND, "Ruk", "guard"), day)
    player = doc["simulation_state"]["player_state"]
    player["party_state"] = {"companions": [_member(HAND, kind="hireling", wage=30, joined_at=day * DAY)], "max_size": 3}
    return doc


def _household(day: int) -> dict:
    doc = _on_day(_with_person(_at(), HAND, "Fay", "weaver"), day)
    doc["simulation_state"]["family"] = {
        "home": {"place": CITY, "settlement": CITY, "kind": "own", "since": 1},
        "carers": {"carer:hand:1": {"wage": 40, "since": 1}}}
    return doc


def _debt(day: int) -> dict:
    doc = _on_day(_lender(_at()), day)
    return reduce(doc, credit.act(doc["simulation_state"], "borrow", target_id="npc:lender", money="30 copper").changes)[0]


def _horse(day: int) -> dict:
    doc = _on_day(_at(), day)
    doc["simulation_state"]["player_state"]["inventory_state"]["items"].append(
        {"item_id": "carry:riding_horse:1", "definition_id": "carry:riding_horse", "name": "Riding horse", "qty": 1,
         "category": "transport"})
    return doc


def _days(doc: dict, taken: Callable[[dict, int], list[Any]]) -> int:
    """What a rule takes from the purse, a day at a time, over the days that are looked to."""
    today, until = looked_to(doc["simulation_state"])
    paid = 0
    for day in range(today + 1, until + 1):
        changes = taken(_on_day(doc, day)["simulation_state"], day)
        paid -= sum(change.delta_copper for change in changes if isinstance(change, c.PurseChanged))
        doc = reduce(doc, changes)[0]
    return paid


def _asked(doc: dict) -> int:
    return sum(copper for _word, copper in dues(doc["simulation_state"]))


# -- what the forecast says and what is then taken ---------------------------------------------------------------------------

@pytest.mark.parametrize("day", [FIRST, LAST])
@pytest.mark.parametrize(("made", "taken"), [
    (_hireling, lambda sim, day: party_upkeep(sim, before=(day - 1) * DAY + 540, after=day * DAY + 540)[0]),
    (_household, lambda sim, day: [*home.household_day(sim, day)[0], *home.wages_day(sim, day)[0]]),
    (lambda day: _holding("buy_house", day), lambda sim, day: holdings.property_turn(sim)[0]),
    (_horse, lambda sim, day: carrying.daily(sim, from_day=day, to_day=day)[0]),
], ids=["wages", "household", "house", "horse"])
def test_what_is_looked_to_is_what_is_taken(made: Callable[[int], dict], taken: Callable, day: int) -> None:
    doc = _given(made(day), 20_000)
    asked = _asked(doc)
    assert asked > 0 and asked == _days(doc, taken)


def test_a_rent_running_out_and_a_debt_falling_due_are_looked_to_only_within_the_days() -> None:
    room = _holding("rent_room", FIRST)
    row = next(iter(holdings.holdings(room["simulation_state"]).values()))
    assert _asked(room) == row["rent"]  # a week paid ahead runs out on the seventh day
    loan = _debt(FIRST)
    due = next(iter(credit.loans(loan["simulation_state"]).values()))["due"]
    assert _asked(_on_day(loan, due - WEEK - 7)) == 0
    asked = _asked(_on_day(loan, due - WEEK))
    assert asked == credit.owed_now(next(iter(credit.loans(loan["simulation_state"]).values())), due, WEEK)[0] > 0
    assert _asked(_on_day(loan, due + 3)) >= asked  # overdue: still owed, with what it has grown by


def test_the_days_looked_to_are_a_week_or_to_the_week_s_end_whichever_is_longer() -> None:
    first, last = _on_day(_at(), FIRST)["simulation_state"], _on_day(_at(), LAST)["simulation_state"]
    assert market_trade.week(first) == WEEK
    assert looked_to(first) == (FIRST, FIRST + 7) and looked_to(last) == (LAST, LAST + 7)


# -- a purse that just covers it, and one a copper short -----------------------------------------------------------------------

@pytest.mark.parametrize("day", [FIRST, LAST])
@pytest.mark.parametrize(("made", "word"), [
    (_hireling, "your hirelings' wages"), (_household, "the household's week"),
    (lambda day: _holding("buy_house", day), "your rent and upkeep"),
    (lambda day: _holding("rent_room", day), "your rent and upkeep"), (_debt, "your debts"),
    (_horse, "the keep of your animals and rides"),
], ids=["wages", "household", "house", "room", "debt", "horse"])
def test_a_meal_is_bought_only_while_the_purse_still_covers_it(made: Callable[[int], dict], word: str, day: int) -> None:
    doc = made(day)
    if word == "your debts":
        doc = _on_day(doc, next(iter(credit.loans(doc["simulation_state"]).values()))["due"] - (day - FIRST) // 6 * 6 - 1)
    simulation = doc["simulation_state"]
    if word == "the household's week":  # the hero lives here too, but isn't in their own party's way
        simulation["player_state"].pop("party_state", None)
    settings = simulation.setdefault("campaign_rules", {}).setdefault("settings", {})
    settings.update(auto_meals="on", auto_buy_meals="on", hunger="normal")
    simulation["survival"] = {"enabled": True, "hunger": 50, "thirst": 0, "fatigue": 0}
    asked, price = _asked(doc), served_here(simulation, "hunger", spare=0).price
    assert asked > 0
    items = simulation["player_state"]["inventory_state"]["items"]
    items[:] = [item for item in items if item.get("category") != "food"]
    base = _spend_all(doc)

    covers = _given(base, asked + price)
    fed = reduce(covers, feed(covers["simulation_state"], minutes=60, activity="awake", now=day * DAY, roll_key="t").changes)[0]
    assert _purse(fed) == asked

    short = _given(base, asked + price - 1)
    assert feed(short["simulation_state"], minutes=60, activity="awake", now=day * DAY, roll_key="t").changes == []
    said = told(short["simulation_state"], now=day * DAY)
    assert said.lines == [f"You have no food left, and what coin you have is owed for {word}."]
    assert [one.act for one in said.offered] == ["buy"]
