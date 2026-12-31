"""Rents and debts over days that pass (docs/rpg/design/after-hollowmere-plan.md, section 2): paid as they fall due, not to
be paid, or refused, in a town of the living economy."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import rest
from app.apps.rpg.rules.days import marks, payments
from app.apps.rpg.rules.economy import credit, market_trade, property as holdings
from app.apps.rpg.rules.undertakings import peace
from tests.unit.rpg.days_play import DAY, asked, labels, let_pass, minute
from tests.unit.rpg.test_world_economy_property import CITY, _at, _given, _lender, _purse, _spend_all, _with_an_inn

LENDER = "npc:lender"
ROOM = f"holding:room:{CITY}"


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _does(document: dict[str, Any], outcome: Any) -> dict[str, Any]:
    assert not outcome.refused, outcome.lines
    return reduce(document, outcome.changes)[0]


@pytest.fixture()
def city() -> dict[str, Any]:
    """The hero in the city with a full purse."""
    return _with_an_inn(_given(_at(), 94000))


@pytest.fixture()
def rented(city: dict[str, Any]) -> dict[str, Any]:
    """The same with a room rented for a week: paid until the end of the seventh day."""
    return _does(city, holdings.act(_sim(city), "rent_room"))


def _in_debt(document: dict[str, Any], money: str = "2 copper") -> dict[str, Any]:
    _lender(document)
    return _does(document, credit.act(_sim(document), "borrow", target_id=LENDER, money=money))


def _paid_to(document: dict[str, Any]) -> int:
    return holdings.holdings(_sim(document))[ROOM]["paid_to"]


def _row(document: dict[str, Any]) -> dict[str, Any]:
    """The room's own row in the document, to be changed by hand."""
    return market_trade.book_of(_sim(document))["holdings"][ROOM]


def _held(document: dict[str, Any]) -> bool:
    return holdings.holdings(_sim(document)).get(ROOM, {}).get("state") == holdings.HELD


def _loan(document: dict[str, Any]) -> dict[str, Any]:
    return next(iter(credit.loans(_sim(document)).values()))


def _lines(result: dict[str, Any]) -> str:
    return " ".join(result["result"]["outcome_lines"])


# -- a rent -----------------------------------------------------------------------------------------------------------

def test_a_rent_and_a_debt_inside_the_days_are_one_question_with_both_named(rented: dict[str, Any]) -> None:
    _planned, _reading, asks = asked(_in_debt(rented), days_until="far")
    said = " ".join(asks.lines)
    assert asks.refused and "the rent on your room" in said and "your debt to Orsolya" in said
    assert labels(asks) == ["Pay them as they fall due", "Stop the day before"]
    assert "rent" not in " ".join(asked(_in_debt(rented), days=2)[2].lines)  # neither falls in two days


def test_paid_as_they_fall_due_nothing_stops_the_days_and_nothing_is_told_as_unpaid(rented: dict[str, Any]) -> None:
    start = _in_debt(rented)
    result = let_pass(start, agreed=True, dues="pay", days_until="far")
    after = result["session"]
    assert minute(after) == minute(start) + 30 * DAY
    assert _held(after) and _paid_to(after) == _paid_to(start) + 4 * 7
    loan = _loan(after)
    assert loan["state"] != credit.OPEN and not loan["told"] and "Orsolya 2 copper; the debt is paid" in _lines(result)
    assert "for rent" in _lines(result) and "overdue" not in _lines(result)


def test_a_rent_not_to_be_paid_stops_them_the_day_before_and_asked_again_it_is_let_go(rented: dict[str, Any]) -> None:
    stopped = let_pass(rented, agreed=True, dues="stop", days_until="far")
    after = stopped["session"]
    assert minute(after) == (_paid_to(rented) - 1) * DAY and _held(after)
    assert "isn't paid. Unpaid, you give up your room" in _lines(stopped)
    assert ("rent", ROOM) in marks.kept(_sim(after))
    again = let_pass(after, agreed=True, pass_to=minute(after) + 5 * DAY)
    assert minute(again["session"]) == minute(after) + 5 * DAY and not _held(again["session"])


def test_a_rent_the_purse_wont_meet_stops_them_though_it_was_to_be_paid(rented: dict[str, Any]) -> None:
    poor = _spend_all(rented)
    _sim(poor)["survival"]["enabled"] = False
    stopped = let_pass(poor, agreed=True, dues="pay", days_until="far")
    assert minute(stopped["session"]) == (_paid_to(rented) - 1) * DAY
    assert "isn't paid: " in _lines(stopped) and _held(stopped["session"])


def test_a_rent_that_ends_tonight_is_said_before_any_time_passes(rented: dict[str, Any]) -> None:
    _row(rented)["paid_to"] = minute(rented) // DAY + 1
    result = let_pass(rented, agreed=True, dues="stop", days=3)
    assert minute(result["session"]) == minute(rented) and "you give up your room" in _lines(result)
    let_go = let_pass(result["session"], agreed=True, days=3)
    assert minute(let_go["session"]) == minute(rented) + 3 * DAY and not _held(let_go["session"])


def test_a_house_rented_elsewhere_cant_be_paid_from_here(rented: dict[str, Any]) -> None:
    _row(rented)["settlement"] = "location:aurelia:elsewhere"
    refused = holdings.rent_again(_sim(rented), ROOM)
    assert refused.refused and "is paid there, not here" in refused.lines[0]
    [affair] = payments.affairs(_sim(rented), 99)
    assert "is paid there, not here" in payments.why_not([_sim(rented)], affair)


# -- a debt -----------------------------------------------------------------------------------------------------------

def test_a_debt_three_weeks_late_is_paid_the_first_day_and_costs_no_more_regard(city: dict[str, Any]) -> None:
    document = _in_debt(city)
    loan = _loan(document)
    today = minute(document) // DAY
    loan["due"], loan["told"] = today - 21, "second_notice"
    [affair] = [row for row in payments.affairs(_sim(document), today, overdue=True) if row.kind == payments.DEBT]
    assert affair.overdue and "overdue" in payments.said(_sim(document), affair)
    result = let_pass(document, agreed=True, dues="pay", days=2, rest="camp")
    assert _loan(result["session"])["state"] != credit.OPEN and minute(result["session"]) == minute(document) + 2 * DAY


@pytest.mark.parametrize("due", [1, 2])
@pytest.mark.parametrize("coin", [130, 150, 190])
def test_a_debt_that_is_to_be_paid_is_left_out_of_the_coin_for_meals_once(city: dict[str, Any], due: int, coin: int) -> None:
    """It was taken off twice, so that the days stopped for coin that was there."""
    document = _in_debt(city)
    _sim(document).setdefault("settings", {}).update(auto_meals="on", auto_buy_meals="on")
    _loan(document).update(due=minute(document) // DAY + due, owed=100)
    for purse in (_sim(document)["player_state"], _sim(document)["player_state"]["inventory_state"]):
        purse["currency"] = {"gold": 0, "silver": 0, "copper": coin}
    after = let_pass(document, agreed=True, days=2, dues="pay", rest="camp")
    assert minute(after["session"]) - minute(document) == 2 * DAY, _lines(after["result"])
    assert next(iter(credit.loans(_sim(after["session"])).values()))["owed"] == 0


def test_a_debt_larger_than_the_purse_leaves_the_purse_alone(city: dict[str, Any]) -> None:
    document = _in_debt(city)
    loan = _loan(document)
    loan["due"], loan["owed"] = minute(document) // DAY + 2, _purse(document) + 500
    _sim(document)["survival"]["enabled"] = False  # with this owed no meal is bought unasked, which stops them first
    before = _purse(document)
    unpaid = credit.repaid_in_full(_sim(document), next(iter(credit.loans(_sim(document)))))
    assert unpaid.refused and not unpaid.changes and "You owe Orsolya" in unpaid.lines[0]
    result = let_pass(document, agreed=True, dues="pay", days=6, rest="camp")
    assert minute(result["session"]) == (loan["due"] - 1) * DAY and _loan(result["session"])["state"] == credit.OPEN
    assert "you owe Orsolya" in _lines(result)
    assert _purse(result["session"]) == before


def test_a_debt_let_go_stops_them_again_only_at_its_next_step(city: dict[str, Any]) -> None:
    document = _in_debt(city)
    loan = _loan(document)
    loan["due"] = minute(document) // DAY + 2
    first = let_pass(document, agreed=True, dues="stop", days=6, rest="camp")["session"]
    assert minute(first) == (loan["due"] - 1) * DAY and marks.kept(_sim(first))
    until = (loan["due"] + 12) * DAY
    second = let_pass(first, agreed=True, dues="stop", pass_to=until, rest="camp")["session"]
    assert (loan["due"]) * DAY < minute(second) < until  # past the day it fell due, stopped before the first notice
    assert max(marks.kept(_sim(second)).values()) == 1


# -- the rules' own questions ------------------------------------------------------------------------------------------

def test_the_next_thing_an_unpaid_loan_brings() -> None:
    assert credit.next_step({"told": "", "due": 10}) == (0, 10)
    assert credit.next_step({"told": "due", "due": 10}) == (1, 17)
    assert credit.next_step({"told": "seizure", "due": 10}) is None


def test_a_rent_paid_again_is_another_week(rented: dict[str, Any]) -> None:
    after = _does(rented, holdings.rent_again(_sim(rented), ROOM))
    assert _paid_to(after) == _paid_to(rented) + 7 and _purse(after) < _purse(rented)


def test_the_beds_let_in_a_town_and_a_meeting_that_isnt_set(rented: dict[str, Any]) -> None:
    assert rest.beds_let(_sim(rented), "location:aurelia:nowhere") == ()
    assert peace.expected_at(_sim(rented), minute(rented)) is None
