"""Buildings bought, sold and left lying (docs/rpg/design/building-and-places.md, sections 9.2 and 9.4; scenarios 21, 23, 25,
29 and 39)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B, places_book as P
from app.apps.rpg.rules.economy import property as own, works as W
from app.apps.rpg.rules.places import (
    bought, grounds, lying, midnight, orders as O, owned, raising, rooms,
)
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_orders import LOTS, _act, _asking, _done
from app.apps.rpg.foundation.state.place_condition import condition_of, out_of_use


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


def _own(doc: dict, action: str, *, refused: bool = False, **more) -> tuple[dict, object]:
    done = own.act(w.sim(doc), action, lots=LOTS, **more)
    assert done.refused is refused, done.lines
    after = w.made(doc, *done.changes)
    assert w.balanced(after)
    return after, done


def _bought(kind: str = "house", place: str = w.HALL) -> tuple[dict, str, str]:
    """The hero with a building of ``kind`` they have just bought: its holding and its place."""
    doc = _on(w.day_passed(_asking(place), 12)[0], 12)  # the economy's days up to this one, first
    doc, _ = _own(doc, f"buy_{kind}")
    key = next(key for key, row in own.holdings(w.sim(doc)).items() if row["kind"] == kind and row["tenure"] == own.OWN)
    return doc, key, own.holdings(w.sim(doc))[key].get("place_id", "")


def _on(doc: dict, day: int) -> dict:
    return w.at_minute(doc, day * w.DAY + 600)


def _raised(doc: dict) -> dict:
    return w.sim(doc)["place_works"]["raised"]


def _held_rows(doc: dict, place: str) -> list[dict]:
    return [row for row in own.holdings(w.sim(doc)).values() if row.get("place_id") == place]


def test_a_bought_house_stands_there_at_once_on_a_free_lot() -> None:
    doc, key, place = _bought()
    assert place in _raised(doc) and raising.is_heros(w.sim(doc), place)
    built = raising.built_of(w.sim(doc), place)
    assert built["lot"] == LOTS[0][0] and not built["work"]
    assert not w.works(doc)
    assert own.holdings(w.sim(doc))[key]["price"] == own.price_of(w.sim(doc), "house", w.TOWN)


def test_with_no_free_lot_it_is_a_record_as_before_and_can_be_found_later() -> None:
    doc = _asking()
    done = own.act(w.sim(doc), "buy_house", lots=[])
    doc = w.made(doc, *done.changes)
    key, row = next(iter(bought.findable(w.sim(doc))))
    assert not done.refused and not row.get("place_id")
    assert f"{bought.FIND}{key}" in dict(O.choices(w.sim(doc), LOTS))
    assert _act(doc, f"{bought.FIND}{key}", lots=[])[1].refused
    after, found = _act(doc, f"{bought.FIND}{key}")
    assert not found.refused and own.holdings(w.sim(after))[key]["place_id"] in _raised(after)
    assert w.sim(after)["world_economy"]["holders"] == w.sim(doc)["world_economy"]["holders"]
    assert not bought.findable(w.sim(after))


def test_bought_sold_and_bought_again_it_is_one_place_with_its_room() -> None:
    """Scenario 21."""
    doc, key, place = _bought()
    doc, _ = _act(doc, f"{rooms.ROOM}{key}:stable", money="90000 copper")
    work = next(work for work, row in w.works(doc).items() if row["kind"] == W.EXTEND)
    done = _done(doc, work)
    doc, lines = done[0], done[2]
    assert any("a stable" in line for line in lines), lines
    assert rooms.by_place(w.sim(doc)) == {place: ["stable"]}
    doc = _on(doc, 15)
    doc, _ = _own(doc, "sell", target_id=key)
    assert not raising.is_heros(w.sim(doc), place) and bought.empty(w.sim(doc), "house", w.TOWN) == place
    doc, _ = _own(_on(doc, 16), "buy_house")
    assert list(_raised(doc)) == [place] and raising.is_heros(w.sim(doc), place)
    assert [row["state"] for row in sorted(_held_rows(doc, place), key=lambda row: row["since"])] == [own.SOLD, own.HELD]
    assert rooms.rooms_of(own.holding_at(w.sim(doc), place)[1]) == ["stable"]
    assert rooms.stables(w.sim(doc)) == {w.TOWN}


def test_a_ruin_left_lying_a_year_is_cleared_by_the_council() -> None:
    """Scenario 23."""
    doc, key, place = _bought()
    doc, _ = _own(_on(doc, 15), "sell", target_id=key)
    doc, _ = _own(_on(doc, 16), "buy_house")
    second = own.holding_at(w.sim(doc), place)[0]
    doc = w.hurt(doc, place, P.RUINED)
    year = lying._year(w.sim(doc))
    since = 16
    assert not lying.warned(w.sim(doc), since + year - lying.WARNED_DAYS - 1)
    doc = _on(doc, since + year - 5)
    assert lying.keepable(w.sim(doc)) == [place]
    changes, _ = lying.ruins_day(w.sim(doc), since + year - 5, 0)
    assert ["cleared away" in one.word["text"] for one in changes if isinstance(one, c.WordMade)] == [True]
    assert not any(isinstance(one, c.BuildingOpened) for one in changes)
    doc = w.made(doc, *changes)
    assert lying.ruins_day(w.sim(doc), since + year - 4, 0) == ([], [])  # said once
    kept = w.made(doc, *O.act(w.sim(doc), f"{lying.KEEP}{place}", lots=LOTS).changes)
    assert not lying.warned(w.sim(kept), since + year)
    changes, _ = lying.ruins_day(w.sim(doc), since + year, 0)
    opened = next(one for one in changes if isinstance(one, c.BuildingOpened))
    assert opened.row["kind"] == W.CLEAR and opened.row["payer"] != B.HERO
    doc = w.made(doc, opened)
    assert _own(doc, "sell", target_id=second, refused=True)[1].lines == ["It is being cleared away; nobody would buy it."]
    row = w.works(doc)[opened.work_id]
    w.sim(doc)["world_economy"]["works"][opened.work_id] = {**row, "state": W.DONE, "closed": since + year}
    doc = w.at_minute(doc, (since + year) * w.DAY)
    _, changes, _ = midnight.take_down(w.sim(doc), since + year)
    after = w.sim(w.made(doc, *changes))
    states = {key: row["state"] for key, row in own.holdings(after).items()}
    assert states[key] == own.SOLD and states[second] != own.HELD
    assert not raising.built_of(after, place) and place in after["place_works"]["cleared"]


def _in_repair(put: int = 80) -> tuple[dict, str, str, str]:
    doc, key, place = _bought()
    doc = w.hurt(doc, place, "damaged")
    doc = _mended(doc, place, put)
    work = next(work for work, row in w.works(doc).items() if row["kind"] == W.REPAIR)
    return doc, key, place, work


def _mended(doc: dict, place: str, put: int) -> dict:
    row = W.new_row(w.sim(doc)["world_model"]["economy"], kind=W.REPAIR, settlement=w.TOWN, payer=B.HERO,
                    needs=W.Needs(30, 30, (800, 100, 100)), day=12, place_id=place, owner=B.HERO)
    work_id = f"{B.WORK_PREFIX}{w.TOWN}:{int(w.book(doc).get(B.WORKS_OPENED) or 0) + 1}"
    after = w.made(doc, c.BuildingOpened(work_id=work_id, row=row),
                   c.PurseChanged(delta_copper=-put, reason="building", counterparty=work_id),
                   c.BuildingGiven(work_id=work_id, by=B.HERO, coin=put))
    assert w.balanced(after)
    return after


def test_a_house_sold_in_the_middle_of_its_repair_takes_the_coin_with_it() -> None:
    """Scenario 25, the first run and the third."""
    doc, key, place, work = _in_repair()
    asked = _own(doc, "sell", target_id=key, refused=True)[1]
    assert [card.slots for card in asked.cards] == [(("holding", "sell"), ("everything", True)), ()]
    sold, _ = _own(doc, "sell", target_id=key, everything=True)
    row = w.works(sold)[work]
    assert row["payer"] == B.households_of(w.TOWN) and row["paid"] == 0 and row["given"][B.HERO] == 80
    from app.apps.rpg.rules.places.works import given_up

    later = given_up(w.sim(sold), work, 13)
    assert not any(isinstance(one, c.PurseChanged) for one in later) and w.balanced(w.made(sold, *later))
    again, _ = _own(_on(sold, 13), "buy_house", everything=True)
    row = w.works(again)[work]
    assert row["payer"] == B.HERO and row["paid"] == 0 and row["cash"] == w.works(sold)[work]["cash"]


def test_given_up_first_what_is_left_of_the_coin_comes_back() -> None:
    """Scenario 25, the second run."""
    doc, key, _, work = _in_repair()
    target = _own(doc, "sell", target_id=key, refused=True)[1].cards[1].target
    from app.apps.rpg.rules.places import dealings

    done = dealings.act(w.sim(doc), target)
    after = w.made(doc, *done.changes)
    assert not done.refused and w.balanced(after)
    assert sum(one.delta_copper for one in done.changes if isinstance(one, c.PurseChanged)) == 80
    assert not _own(after, "sell", target_id=key)[1].refused


def test_a_house_taken_for_a_debt_hands_its_repair_on_as_a_sale_does() -> None:
    doc, key, place, work = _in_repair()
    row = own.holdings(w.sim(doc))[key]
    after = w.made(doc, *own.ended(w.sim(doc), key, row, own.SEIZED, owner=B.households_of(w.TOWN)))
    assert w.balanced(after) and w.works(after)[work]["payer"] == B.households_of(w.TOWN)
    assert not raising.is_heros(w.sim(after), place)


def test_a_damaged_building_costs_and_fetches_less_by_its_repair() -> None:
    doc, key, place = _bought()
    sound = own.act(w.sim(doc), "sell", target_id=key).lines[0]
    hurt = w.hurt(doc, place, "damaged")
    assert own.act(w.sim(hurt), "sell", target_id=key).lines[0] != sound
    cost = bought.repair_cost(w.sim(hurt), place)
    assert cost > 0
    sold, _ = _own(hurt, "sell", target_id=key)
    asked = _own(_on(sold, 14), "buy_house", refused=True)[1]
    assert "is damaged" in asked.lines[0] and asked.cards[0].slots[1] == ("everything", True)
    before = w.sim(sold)["player_state"]["inventory_state"]["currency"]
    again, _ = _own(_on(sold, 14), "buy_house", everything=True)
    assert again and before != w.sim(again)["player_state"]["inventory_state"]["currency"]


def test_a_stall_bought_back_has_a_business_again() -> None:
    """Scenario 29."""
    doc, key, place = _bought("stall")
    business = own.holdings(w.sim(doc))[key]["business"]
    assert business in w.book(doc)["holders"]
    shut = w.hurt(doc, place, P.SHUT)
    assert out_of_use(w.sim(shut), place)
    doc, _ = _own(_on(doc, 13), "sell", target_id=key)
    doc, _ = _own(_on(doc, 14), "buy_stall")
    now, row = own.holding_at(w.sim(doc), place)
    assert now != key and row["business"] != business and row["business"] in w.book(doc)["holders"]


def test_upkeep_isnt_owed_for_a_building_out_of_use() -> None:
    doc, key, place = _bought()
    hurt = w.hurt(doc, place, P.SHUT)

    def after(one: dict) -> dict:
        for day in range(13, 34):
            one = w.made(_on(one, day), *own.property_turn(w.sim(_on(one, day)))[0])
        return one

    purse = lambda one: w.sim(one)["player_state"]["inventory_state"]["currency"]  # noqa: E731
    assert purse(after(hurt)) == purse(hurt) and purse(after(doc)) != purse(doc)
    assert own.holdings(w.sim(after(hurt)))[key]["state"] == own.HELD


def test_the_screen_says_what_can_be_asked_about_a_holding() -> None:
    doc, key, place = _bought()
    row = owned.holdings(w.sim(doc))[0]
    assert [card.target for card in row["cards"]] == [f"{rooms.ROOM}{key}:{room}" for room in rooms.ROOMS][:len(row["cards"])]
    assert "rooms" not in row


def test_households_go_on_with_a_repair_they_took_over_and_the_hero_buys_it_back_half_way(monkeypatch) -> None:
    """Scenario 39."""
    monkeypatch.setattr(W, "HOUSEHOLDS_K", 0)  # people here have nothing to spare
    doc, key, place, work = _in_repair()
    doc, _ = _own(doc, "sell", target_id=key, everything=True)
    for day in range(13, 120):
        doc = w.day_passed(_on(doc, day), day)[0]
        row = w.works(doc)[work]
        if row.get("bee") and row["done"] * 3 >= row["needs"]["hands"]:
            break
    else:
        pytest.fail(f"never a bee: {row}")
    assert day > 12 + W.BEE_WAIT and row["state"] == W.OPEN
    lacked, done, brought = W.lacks({**row, "bee": False}), row["done"], dict(row["brought"])
    doc, _ = _own(doc, "buy_house", everything=True)
    row = w.works(doc)[work]
    assert row["payer"] == B.HERO and not row.get("bee") and (row["done"], row["brought"]) == (done, brought)
    assert W.lacks(row) == lacked and row["given"][B.households_of(w.TOWN)] > 0
    from app.apps.rpg.rules.places import dealings

    doc = w.made(doc, *dealings.act(w.sim(doc), f"{dealings.GIVE}{work}", money=f"{lacked} copper").changes)
    paid = w.works(doc)[work]["paid"]
    assert 0 < paid <= lacked
    households = w.book(doc)["households"][B.households_of(w.TOWN)]["cash"]
    for later in range(day + 1, day + 40):
        doc = w.day_passed(_on(doc, later), later)[0]
        assert w.balanced(doc)
        if w.works(doc)[work]["state"] == W.DONE:
            break
    assert w.works(doc)[work]["state"] == W.DONE and condition_of(w.sim(doc), place) == P.SOUND
    assert w.book(doc)["households"][B.households_of(w.TOWN)]["cash"] > households
