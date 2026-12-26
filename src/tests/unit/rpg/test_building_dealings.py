"""The hero's hand in a building work (docs/rpg/design/building-and-places.md, section 6.6): each choice from a reading
to its changes, the coin of it, and the deed."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy import livelihood, works as W
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.places import dealings as D, grounds
from app.apps.rpg.session.turn.building import building, building_cards
from app.apps.rpg.session.turn.planning import plan_action
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_told import _begun, _there
from tests.unit.rpg.test_building_works import _opened

PURSE = 60_000


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


def _rich(doc: dict, coin: int = PURSE) -> dict:
    return w.made(doc, c.PurseChanged(delta_copper=coin, reason="gift", counterparty=B.households_of(w.CITY)))


def _hurt(place: str = w.BARN, condition: str = "damaged") -> dict:
    doc = w.hurt(_rich(_there(w.document(), w.TOWN)), place, condition)
    return w.made(doc, c.PlaceConditionKnown(places={place: {"condition": condition, "minute": 3 * w.DAY}}))


def _played(doc: dict, target: str, second: str = "", **slots) -> tuple[dict, object]:
    """A reading played as the turn plays it: planned, resolved, and its changes reduced."""
    reading = IntentCandidate(family="build", target_id=target, target_kind="build", confidence=1.0, reason="model_reading",
                              second_target_id=second or None, slots=ReadingSlots(**slots))
    done = building(doc, plan_action(reading))
    after = w.made(doc, *done.changes)
    assert w.balanced(after)
    return after, done


def _bare() -> tuple[dict, str]:
    """The council's repair of the barn with nothing brought to it yet, and the hero in the village."""
    doc, key, _ = _opened(w.hurt(w.document(), w.BARN, "damaged"), "treasury:" + w.TOWN)
    return _there(w.at_minute(doc, 12 * w.DAY + 600), w.TOWN), key


def _pack(doc: dict, good: str, units: int) -> tuple[dict, str]:
    doc = w.made(doc, c.ItemAdded(item_id="goods:t", definition_id=good, name="Timber", quantity=units))
    return doc, "goods:t"


def _timber(doc: dict) -> str:
    goods = w.sim(doc)["world_model"]["economy"]["goods"]
    return next(good for good, row in sorted(goods.items()) if row.get("group") == "timber")


# -- the choices ------------------------------------------------------------------------------------------------------
def test_what_can_be_done_is_told_where_the_hero_is() -> None:
    doc, key = _begun("treasury:" + w.TOWN, 0)
    doc = _there(doc, w.TOWN)
    assert [target for target, _ in D.choices(w.sim(doc))] == [f"{D.WORK}{key}", f"{D.GIVE}{key}"]
    away = _there(doc, w.GROVE)
    assert not D.choices(w.sim(away))
    _, done = _played(away, f"{D.WORK}{key}")
    assert done.refused and "too far" in done.lines[0]


def test_a_hurt_place_is_offered_only_once_the_hero_knows_of_it() -> None:
    doc = w.hurt(_there(w.document(), w.TOWN), w.BARN, "damaged")
    unknown = w.made(doc, c.PlaceConditionKnown(places={}, seen_sound=(w.BARN,)))
    assert not D.choices(w.sim(unknown))
    assert [target for target, _ in D.choices(w.sim(_hurt()))] == [f"{D.MEND}{w.BARN}"]


def test_nothing_of_it_in_a_fight() -> None:
    reading = IntentCandidate(family="build", target_id=f"{D.WORK}x", target_kind="build", confidence=1.0,
                              reason="model_reading")
    planned = plan_action(reading, fighting=True)
    assert (planned.mechanic, planned.reason) == ("fight", "busy")


# -- a repair ordered -------------------------------------------------------------------------------------------------
def test_an_order_without_a_sum_is_answered_with_the_price() -> None:
    doc = _hurt()
    after, done = _played(doc, f"{D.MEND}{w.BARN}")
    assert done.refused and not w.works(after) and len(done.choices) == 2
    card = done.choices[0].action
    ordered, said = _played(doc, card["target_id"], money=card["slots"]["money"])
    row = next(iter(w.works(ordered).values()))
    assert not said.refused and row["payer"] == B.HERO and not row.get("for") and not W.lacks(row)
    assert row["paid"] == row[B.CASH]


def test_less_than_a_third_begins_nothing_and_the_rest_may_follow() -> None:
    doc = _hurt()
    _, done = _played(doc, f"{D.MEND}{w.BARN}")
    third = done.choices[1].action["slots"]["money"]
    _, less = _played(doc, f"{D.MEND}{w.BARN}", money="1 copper")
    assert less.refused and less.choices
    begun, _ = _played(doc, f"{D.MEND}{w.BARN}", money=third)
    key, row = next(iter(w.works(begun).items()))
    lacking = W.lacks(row)
    assert lacking
    asked, answer = _played(begun, f"{D.GIVE}{key}")
    assert answer.refused and answer.choices
    whole, _ = _played(begun, f"{D.GIVE}{key}", money=answer.choices[0].action["slots"]["money"])
    assert not W.lacks(w.works(whole)[key]) and w.works(whole)[key]["paid"] == row["paid"] + lacking


def test_an_open_repair_is_joined_as_a_gift() -> None:
    doc, key = _begun("treasury:" + w.TOWN, 0)
    doc = _rich(_there(doc, w.TOWN))
    after, done = _played(doc, f"{D.MEND}{w.BARN}", money="1 silver")
    assert not done.refused and len(w.works(after)) == 1 and w.works(after)[key]["given"][B.HERO] > 0


def test_a_sound_or_a_far_place_is_refused() -> None:
    doc = _there(w.document(), w.TOWN)
    assert _played(doc, f"{D.MEND}{w.BARN}")[1].refused
    assert _played(_there(_hurt(), w.GROVE), f"{D.MEND}{w.BARN}", money="50 silver")[1].refused


def test_giving_up_ones_own_gives_the_coin_back() -> None:
    doc = _hurt()
    _, asked = _played(doc, f"{D.MEND}{w.BARN}")
    begun, _ = _played(doc, f"{D.MEND}{w.BARN}", money=asked.choices[0].action["slots"]["money"])
    key = next(iter(w.works(begun)))
    after, done = _played(begun, f"{D.STOP}{key}")
    assert not done.refused and w.works(after)[key]["state"] == W.ABANDONED
    purse = w.sim(after)["player_state"]["currency"]
    assert purse == w.sim(doc)["player_state"]["currency"]
    other, key = _begun("treasury:" + w.TOWN, 0)
    assert _played(_there(other, w.TOWN), f"{D.STOP}{key}")[1].refused


# -- hours of work ----------------------------------------------------------------------------------------------------
def _funded(doc: dict, key: str) -> dict:
    """The work with coin in it, as the hero's gift."""
    return _played(_rich(_there(doc, w.TOWN)), f"{D.GIVE}{key}", money="100 silver")[0]


@pytest.mark.parametrize(("rate", "labour"), [(F.WORK_WELL_K, 6), (F.K, 4), (F.WORK_POORLY_K, 4)])
def test_paid_hours_come_out_of_the_works_own_account(monkeypatch, rate: int, labour: int) -> None:
    monkeypatch.setattr(livelihood, "went", lambda *_: (rate, "a roll", {}))
    doc, key = _begun("treasury:" + w.TOWN, 0)
    doc = _funded(doc, key)
    before = w.works(doc)[key]
    after, done = _played(doc, f"{D.WORK}{key}", quantity=4)
    row = w.works(after)[key]
    paid = before[B.CASH] - row[B.CASH]
    assert not done.refused and done.minutes == 240 and row["done"] - before["done"] == labour and paid > 0
    assert paid <= W.wages_for(before, labour)[0]
    assert livelihood.worked_today(w.sim(after)) == {key: 4}


def test_hours_at_a_building_teach_masonry_and_the_trade_helps_the_roll() -> None:
    from app.apps.rpg.rules.crafts import trades as T

    doc, key = _begun("treasury:" + w.TOWN, 0)
    doc = w.at_minute(_funded(doc, key), 9 * 60 + 12 * w.DAY)
    short, _ = _played(doc, f"{D.WORK}{key}", quantity=3)
    assert not T.level(w.sim(short), T.MASONRY)
    after, done = _played(doc, f"{D.WORK}{key}", quantity=8)
    assert T.practice(w.sim(after), T.MASONRY) == 2 and "You have begun to learn masonry." in done.lines
    plain = done.rolls[0]["terms"]
    w.sim(doc)["crafts"] = {"trades": {T.CARPENTRY: {"level": "able", "practice": 50}, T.MASONRY: {"level": "learning", "practice": 4}}}
    _, helped = _played(doc, f"{D.WORK}{key}", quantity=8)
    assert [*plain, {"label": "Carpentry", "value": 2}] == helped.rolls[0]["terms"]
    # one who gave masonry up isn't made to begin it again by the next building; nor one with three trades
    for crafts in ({"left": [T.MASONRY]}, {"trades": {one: {"level": "learning", "practice": 2} for one in T.TRADES[:3]}}):
        w.sim(doc)["crafts"] = crafts
        again, _ = _played(doc, f"{D.WORK}{key}", quantity=8)
        assert not T.level(w.sim(again), T.MASONRY)


def test_work_for_nothing_is_a_gift_and_takes_no_coin(monkeypatch) -> None:
    monkeypatch.setattr(livelihood, "went", lambda *_: (F.K, "a roll", {}))
    doc, key = _begun("treasury:" + w.TOWN, 0)
    doc = _there(doc, w.TOWN)
    empty = w.works(doc)[key]
    assert not empty.get(B.CASH)
    _, refused = _played(doc, f"{D.WORK}{key}", quantity=8)
    assert refused.refused and refused.choices[0].action["slots"] == {"unpaid": True}
    after, _ = _played(doc, f"{D.WORK}{key}", quantity=8, unpaid=True)
    row = w.works(after)[key]
    assert row["done"] == 8 and row["given"][B.HERO] == empty["wage"] // F.K


def test_the_hero_gets_only_so_far_ahead_of_the_goods(monkeypatch) -> None:
    monkeypatch.setattr(livelihood, "went", lambda *_: (F.K, "a roll", {}))
    doc, key = _bare()
    room = D.labour_room(w.works(doc)[key])
    assert room == W.ahead_room(w.works(doc)[key])
    doc, _ = _played(doc, f"{D.WORK}{key}", quantity=10, unpaid=True)
    _, worn = _played(doc, f"{D.WORK}{key}", quantity=1, unpaid=True)
    assert worn.refused  # ten hours a day, wherever they are worked
    done = w.made(doc, c.BuildingGiven(work_id=key, by=B.HERO, hours=room - 10))
    done = w.at_minute(done, routines.clock(w.sim(done)) + w.DAY)
    _, stuck = _played(done, f"{D.WORK}{key}", unpaid=True)
    assert stuck.refused and "waits for" in stuck.lines[0]


def test_no_work_in_a_siege_or_a_storm(monkeypatch) -> None:
    doc, key = _begun("treasury:" + w.TOWN, 0)
    monkeypatch.setattr(grounds, "stormy", lambda *_: True)
    assert "storm" in _played(_there(doc, w.TOWN), f"{D.WORK}{key}", unpaid=True)[1].lines[0]


# -- goods ------------------------------------------------------------------------------------------------------------
def test_goods_are_sold_to_a_work_that_has_the_coin_and_given_to_one_that_has_none() -> None:
    doc, key = _bare()
    good = _timber(doc)
    doc, item = _pack(doc, good, 3)
    _, poor = _played(doc, f"{D.GIVE}{key}", item)
    assert poor.refused and poor.choices[0].action["slots"]["unpaid"]
    given, _ = _played(doc, f"{D.GIVE}{key}", item, unpaid=True, quantity=1)
    row, base = w.works(given)[key], w.works(doc)[key]["base"]["timber"][good]
    assert row["brought"]["timber"] == base and row["given"][B.HERO] == base and row["stock"][good] == 1
    funded = _funded(doc, key)
    sold, done = _played(funded, f"{D.GIVE}{key}", item, quantity=1)
    paid = w.works(funded)[key][B.CASH] - w.works(sold)[key][B.CASH]
    assert not done.refused and 0 < paid <= W.CEILING_K * base // F.K
    assert w.works(sold)[key]["given"] == w.works(funded)[key]["given"]  # a sale is no gift


def test_a_good_of_the_ground_that_no_market_trades_can_be_built_with() -> None:
    doc, key = _bare()
    group = next(group for group in W.GROUPS if W.missing(w.works(doc)[key], group))
    economy = w.sim(doc)["world_model"]["economy"]
    economy["goods"] = {good: row for good, row in economy["goods"].items() if row.get("group") != group}
    doc = w.made(doc, c.ItemAdded(item_id="goods:g", definition_id=f"goods:{group}", name=group.capitalize(), quantity=1))
    given, done = _played(doc, f"{D.GIVE}{key}", "goods:g", unpaid=True)
    assert not done.refused and w.works(given)[key]["brought"][group] > 0


def test_what_a_work_has_no_use_for_is_refused() -> None:
    doc, key = _begun("treasury:" + w.TOWN, 0)
    doc = w.made(_there(doc, w.TOWN), c.ItemAdded(item_id="x", name="Odd Stone"))
    assert "no use" in _played(doc, f"{D.GIVE}{key}", "x")[1].lines[0]
    assert _played(doc, f"{D.GIVE}{key}", "not-carried")[1].refused


def test_a_bee_wants_hands_and_goods_and_no_coin() -> None:
    doc, key = _begun("households:" + w.TOWN, 0, bee=True)
    doc = _rich(_there(doc, w.TOWN))
    assert _played(doc, f"{D.GIVE}{key}", money="1 silver")[1].refused
    after, done = _played(doc, f"{D.WORK}{key}", quantity=2)
    assert not done.refused and w.works(after)[key]["given"][B.HERO] > 0


# -- the cards and the deed -------------------------------------------------------------------------------------------
def test_at_most_two_cards_the_heros_own_first() -> None:
    doc = _hurt()
    _, asked = _played(doc, f"{D.MEND}{w.BARN}")
    begun, _ = _played(doc, f"{D.MEND}{w.BARN}", money=asked.choices[1].action["slots"]["money"])
    cards = building_cards(w.sim(begun))
    assert [card.label for card in cards] == ["Work on the repairs to The Old Barn", "Give to the repairs to The Old Barn"]


def test_the_work_at_hand_is_listed_with_what_it_lacks_and_its_buttons() -> None:
    from app.apps.rpg.edge.api.payloads.places_view import with_places

    doc = _hurt()
    (asked,) = with_places(doc, w.sim(doc), {})["works_here"]
    assert asked["far"] == "nobody is mending it" and asked["offers"][0]["card"]["target_id"] == f"{D.MEND}{w.BARN}"
    doc, key = _bare()
    (row,) = with_places(doc, w.sim(doc), {})["works_here"]
    assert row["pays"] == "the council" and row["coin"] and "timber" in row["goods"]
    assert [one["card"]["target_id"] for one in row["offers"]] == [f"{D.WORK}{key}", f"{D.GIVE}{key}"]
    assert "works_here" not in with_places(doc, w.sim(_there(doc, w.GROVE)), {})


def test_a_repair_the_hero_paid_for_is_told_as_their_deed_once() -> None:
    doc = _hurt()
    _, asked = _played(doc, f"{D.MEND}{w.BARN}")
    doc, _ = _played(doc, f"{D.MEND}{w.BARN}", money=asked.choices[0].action["slots"]["money"])
    key = next(iter(w.works(doc)))
    told = []
    first = routines.clock(w.sim(doc)) // w.DAY + 1
    for day in range(first, first + 90):
        doc, changes, _ = w.day_passed(doc, day)
        told += [change.word["act"] for change in changes
                 if isinstance(change, c.WordMade) and change.word.get("actor") == B.HERO]
    assert w.works(doc)[key]["state"] == W.DONE and told == ["repaired"]
