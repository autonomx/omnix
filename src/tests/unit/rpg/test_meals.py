"""Eating and drinking by yourself (docs/rpg/design/after-hollowmere-plan.md, section 3; rules/meals, rules/larder.py):
who is fed, from what, in which of the two settings, and what is said of it."""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import MemberNeedsChanged, NeedsChanged, SettingsChanged
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.belief import taboos
from app.apps.rpg.rules.meals import feed as feeding
from app.apps.rpg.rules.meals.counter import served_here
from app.apps.rpg.rules.meals.feed import feed
from app.apps.rpg.rules.meals.told import told
from app.apps.rpg.rules.party.supplies import a_days
from app.apps.rpg.session.turn.body import lived_through
from app.apps.rpg.session.turn.suggestions import fed_cards
from tests.unit.rpg.test_needs_over_time import _campaign
from tests.unit.rpg.test_party_bond import _member

HOUR, DAY = 60, 1440
ON, OFF = "on", "off"
DACE, INES = "npc:dace", "npc:ines"
BREAD = {"item_id": "item:bread", "name": "Bread", "qty": 40, "category": "food"}  # 13 points
WATER = {"item_id": "item:waterskin", "name": "Waterskin", "qty": 1, "category": "gear"}
PIE = {"item_id": "item:pie", "name": "Venison pie", "qty": 6, "category": "food", "quality": "good"}


def _play(*, eat: str = ON, buy: str = ON, items: tuple = (), members: tuple[str, ...] = (), copper: int = 500,
          needs: dict[str, int] | None = None, **also: Any) -> dict[str, Any]:
    """The hero in Ashford (or ``here``), with these companions, whose hunger is ``needs``."""
    document = _campaign(items=items, settings={"auto_meals": eat, "auto_buy_meals": buy}, **also)
    sim = document["simulation_state"]
    purse = {"gold": 0, "silver": 0, "copper": copper}
    player = sim["player_state"]
    player["currency"], player["inventory_state"]["currency"] = dict(purse), dict(purse)
    player["party_state"] = {"companions": [_member(one) for one in members], "max_size": 3}
    for one in members:
        sim["world_model"]["npcs"][one] = {"name": one[4:].title(), "role": "scout", "location_id": player["location_id"]}
    hungry = [MemberNeedsChanged(npc_id=one, hunger=(needs or {}).get(one, 0)) for one in members if (needs or {}).get(one)]
    return reduce(document, hungry)[0]


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _coin(document: dict[str, Any]) -> int:
    return copper_in(_sim(document)["player_state"]["currency"])


def _hunger(document: dict[str, Any], who: str = "hero") -> int:
    if who == "hero":
        return int(survival.body_of(_sim(document))["hunger"])
    return next(needs["hunger"] for npc_id, _name, needs in survival.member_bodies(_sim(document)) if npc_id == who)


def _left(document: dict[str, Any], item_id: str) -> int:
    return sum(int(item.get("qty") or item.get("quantity") or 0)
               for item in _sim(document)["player_state"]["inventory_state"]["items"] if item["item_id"] == item_id)


def _fed(document: dict[str, Any], *, minutes: int = 2 * HOUR, now: int = 8 * HOUR, activity: str = "awake",
         **how: Any) -> dict[str, Any]:
    return reduce(document, feed(_sim(document), minutes=minutes, activity=activity, now=now, roll_key="t", **how).changes)[0]


def _live(document: dict[str, Any], *, days: int, step: int = 10) -> tuple[dict[str, Any], int, list[str], list[Any]]:
    """Days lived in short turns, a night's sleep in each: the campaign after, the highest hunger or thirst of the
    hero, what was said, and the changes."""
    now, highest, said, made = 6 * HOUR, 0, [], []
    for turn in range(days * DAY // step):
        awake = 6 * HOUR <= now % DAY < 22 * HOUR
        lived = lived_through(document, minutes=step, stepped=0, needs="standard_turn" if awake else "sleep", changes=[],
                              now=now, turn_key=f"t{turn}")
        rested = [NeedsChanged(fatigue=-100)] if now % DAY == 6 * HOUR else []
        document = reduce(document, [*lived.changes, *rested])[0]
        now += step
        body = survival.body_of(_sim(document))
        highest = max(highest, body["hunger"], body["thirst"])
        said += [*lived.lines, *lived.notices]
        made += lived.changes
    return document, highest, said, made


def _meals(changes: list[Any]) -> list[int]:
    return [-change.delta_copper for change in changes if change.type == "purse_changed"]


def _told(document: dict[str, Any], now: int = 8 * HOUR) -> tuple[dict[str, Any], Any]:
    said = told(_sim(document), now=now)
    return reduce(document, said.changes)[0], said


# -- a hero who is fed, and one who can't be -----------------------------------------------------------------------------

def test_a_week_in_town_is_three_plain_meals_a_day_and_nothing_is_said() -> None:
    start = _play()
    after, highest, said, made = _live(start, days=7)
    price = served_here(_sim(start), "hunger", spare=500).price
    assert highest < survival.NEED_WARNING_AT and said == []
    meals = _meals(made)
    assert set(meals) == {price} and 19 <= len(meals) <= 25  # three a day, now and then a fourth
    assert _coin(start) - _coin(after) == sum(meals)
    days = [change for change in made if change.type == "meals_noted" and change.what == "day"]
    assert len(days) == 6 and all(2 * price <= day.copper <= 4 * price for day in days)  # one line for each day over


def _a_weeks_meals(document: dict[str, Any], mouths: int) -> int:
    plain = served_here(_sim(document), "hunger", spare=99_999)
    return -(-int(7 * a_days(_sim(document), "hunger") * mouths) // plain.fed["points"]) * plain.price


@pytest.mark.parametrize("members", [(), (DACE, INES)], ids=["alone", "with two"])
def test_a_purse_that_would_not_pay_a_week_of_plain_meals_has_the_coarse_ration(members: tuple[str, ...]) -> None:
    week = _a_weeks_meals(_play(members=members), 1 + len(members))
    means, small = _play(members=members, hunger=50, copper=week), _play(members=members, hunger=50, copper=week - 1)
    plain, coarse = (served_here(_sim(one), "hunger", spare=_coin(one)) for one in (means, small))
    assert (plain.coarse, coarse.coarse) == (False, True)
    assert coarse.price * plain.fed["points"] < plain.price * coarse.fed["points"]  # it feeds more for its price
    assert _coin(_fed(means)) == week - plain.price and _coin(_fed(small)) == week - 1 - coarse.price
    assert _hunger(_fed(small)) < _hunger(_fed(means))
    assert not [item for item in _sim(_fed(small))["player_state"]["inventory_state"]["items"] if "ration" in item["name"].lower()]


def test_a_hero_of_small_means_has_a_week_of_coarse_rations_for_little() -> None:
    start = _play(copper=60)
    after, highest, said, made = _live(start, days=7)
    assert highest < survival.NEED_WARNING_AT and said == [] and 7 <= len(_meals(made)) <= 12
    document = _play(eat=ON, buy=OFF, hunger=50, copper=60)
    said = _told(document)[1]
    assert any("sells a coarse ration" in line for line in said.lines)
    assert [card.label for card in fed_cards(said.offered)] == ["Buy a coarse ration"]


def test_with_no_coin_the_pack_feeds_them_and_with_neither_it_is_said_once() -> None:
    packed, highest, said, made = _live(_play(copper=0, items=(BREAD,)), days=2)
    assert highest < survival.NEED_WARNING_AT and said == [] and _meals(made) == [] and _left(packed, "item:bread") < 40
    after, highest, said, _ = _live(_play(copper=0), days=2)
    assert highest >= survival.NEED_WARNING_AT
    assert [line for line in said if "a meal here costs more than you have" in line] == [
        "You have no food left, and a meal here costs more than you have."]
    assert after["simulation_state"]["survival"]["meals"]["none"]


def test_what_a_quest_needs_is_never_eaten_nor_offered() -> None:
    document = _play(copper=0, hunger=50, items=({**BREAD, "quest_item": True},))
    fed = _fed(document)
    assert _left(fed, "item:bread") == 40 and _hunger(fed) == 50
    assert _told(document)[1].offered == []


def test_stolen_food_is_left_told_of_once_and_offered_with_one_press() -> None:
    taken = {**BREAD, "qty": 2, "stolen_from": "loc:ash"}
    document = _play(copper=0, hunger=50, items=(taken,))
    assert _left(_fed(document), "item:bread") == 2
    after, said = _told(document)
    assert said.lines == ["All that is left to eat is the bread you took from Ashford."]
    assert [(one.act, one.target_id) for one in said.offered] == [("eat", "item:bread")]
    reloaded = json.loads(json.dumps(after))
    assert _told(reloaded)[1].lines == []  # once, and not again after a reload
    # with other food it is forgotten, so it can be said again
    stocked = deepcopy(reloaded)
    _sim(stocked)["player_state"]["inventory_state"]["items"].append({**BREAD, "item_id": "item:loaf", "qty": 1})
    cleared, said = _told(stocked)
    assert said.lines == [] and "left" not in survival.body_of(_sim(cleared)).get("meals", {})


def test_a_good_dish_is_eaten_last_gives_what_it_gives_and_is_named() -> None:
    document = _play(copper=0, hunger=50, items=(PIE, {**BREAD, "qty": 1}))
    first = _fed(document)
    assert _left(first, "item:bread") == 0 and _left(first, "item:pie") == 6
    document = _play(copper=0, hunger=50, items=(PIE,))
    changes = feed(_sim(document), minutes=HOUR, activity="awake", now=8 * HOUR, roll_key="t").changes
    eaten = next(change for change in changes if change.type == "meals_eaten")
    assert eaten.dishes == ("Venison pie",) and eaten.copper == 0
    assert any(change.type == "effect_gained" for change in changes)  # well fed, as when the player asks for it


def test_nobody_eats_what_their_creed_forbids(monkeypatch: pytest.MonkeyPatch) -> None:
    """For the hero and for a companion, in a town and on the road; each by their own creed."""
    monkeypatch.setattr(taboos, "forbidden", lambda _sim, eater, _need, _goods: eater == "player")
    for road in (False, True):
        fed = _fed(_play(buy=OFF, hunger=50, items=(BREAD,), members=(DACE,), needs={DACE: 60}), road=road)
        assert _hunger(fed) == 50 and _hunger(fed, DACE) < 50
    monkeypatch.setattr(taboos, "forbidden", lambda _sim, eater, _need, _goods: eater == DACE)
    for road in (False, True):
        fed = _fed(_play(buy=OFF, hunger=50, items=(BREAD,), members=(DACE,), needs={DACE: 60}), road=road)
        assert _hunger(fed) < 45 and _hunger(fed, DACE) == 60
    monkeypatch.setattr(taboos, "forbidden", lambda _sim, eater, _need, _goods: eater == "player")
    assert _told(_play(buy=OFF, hunger=50, items=(BREAD,)))[1].lines == [
        "All that is left to eat is the bread, which is forbidden to you."]


def test_a_fasting_hero_eats_nothing_and_is_not_told_of_it(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.meals import told as telling

    for module in (feeding, telling):
        monkeypatch.setattr(module, "fasting", lambda _sim, _now: True)
    document = _play(hunger=50, thirst=50, items=(BREAD,), members=(DACE,), needs={DACE: 60})
    fed = _fed(document)
    assert _hunger(fed) == 50 and _hunger(fed, DACE) < 50  # the fast is the hero's
    assert survival.body_of(_sim(fed))["thirst"] < 50
    assert _told(_play(copper=0, hunger=50))[1].lines == []


# -- the table of the two settings ---------------------------------------------------------------------------------------

@pytest.mark.parametrize(("eat", "buy", "road", "hero_eats", "pays", "from_pack"), [
    (ON, ON, False, True, True, False),
    (ON, ON, True, True, False, True),
    (ON, OFF, False, True, False, True),
    (ON, OFF, True, True, False, True),
    (OFF, ON, False, False, False, True),  # the companion's bread; Buy is not read while Eat is off
    (OFF, OFF, False, False, False, True),
    (OFF, ON, True, True, False, True),
    (OFF, OFF, True, True, False, True),
])
def test_each_row_of_the_two_settings(eat: str, buy: str, road: bool, hero_eats: bool, pays: bool, from_pack: bool) -> None:
    document = _play(eat=eat, buy=buy, hunger=62, items=(BREAD,), members=(DACE,), needs={DACE: 62})
    fed = _fed(document, road=road)
    assert (_hunger(fed) < 60) is hero_eats
    assert _hunger(fed, DACE) < 50  # a companion is fed whatever the settings say
    assert (_coin(fed) < _coin(document)) is pays
    assert (_left(fed, "item:bread") < 40) is from_pack


@pytest.mark.parametrize("eat", [ON, OFF])
def test_days_passed_feed_the_hero_whatever_the_settings(eat: str) -> None:
    """Days passed have no today to keep to: with Eat off they go by the road's rule, and drink where water is free."""
    document = _play(eat=eat, hunger=62, thirst=62, draughts=0, items=(BREAD,))
    fed = _fed(document, passing=True)
    assert _hunger(fed) < 60 and survival.body_of(_sim(fed))["thirst"] < 60
    assert survival.body_of(_sim(fed))["waterskin"]["draughts"] == (0 if not _left(document, "item:waterskin") else 5)
    assert (_coin(fed) < _coin(document)) is (eat == ON)


def test_with_buying_off_a_month_never_moves_the_purse_and_the_seller_is_named_once() -> None:
    start = _play(buy=OFF, items=({**BREAD, "qty": 20},))
    after, _highest, said, made = _live(start, days=14, step=30)
    assert _meals(made) == [] and _coin(after) == _coin(start) and _left(after, "item:bread") == 0
    assert [line for line in said if "sells" in line] == ["You have no food left. The provisions stall sells a plain meal."]


def test_buy_keeps_its_value_while_eat_is_off() -> None:
    document = _play(buy=OFF, hunger=50, items=(BREAD,))
    away = reduce(document, [SettingsChanged(settings={"auto_meals": OFF})])[0]
    back = reduce(away, [SettingsChanged(settings={"auto_meals": ON})])[0]
    fed = _fed(back)
    assert _coin(fed) == _coin(document) and _left(fed, "item:bread") < 40


# -- with Eat off: as before but for three things --------------------------------------------------------------------------

def test_with_eating_off_the_old_marks_stand() -> None:
    """The hero on the road keeps below 60, companions keep below 50, and in a town the hero eats when told to."""
    document = _play(eat=OFF, items=(BREAD,), members=(DACE,), hunger=54, needs={DACE: 40})
    road = _fed(document, road=True)
    assert _hunger(road) == 54 and _hunger(road, DACE) == 40 and _left(road, "item:bread") == 40
    assert _hunger(_fed(_play(eat=OFF, hunger=90, items=(BREAD,)))) == 90
    assert _hunger(_fed(_play(eat=ON, hunger=46, items=(BREAD,)), road=True)) < 45  # and with it on, sooner


def test_a_hungry_companion_beside_a_stall_never_makes_a_purchase_with_eating_off() -> None:
    document = _play(eat=OFF, buy=ON, members=(DACE,), needs={DACE: 90})
    fed = _fed(document)
    assert _coin(fed) == _coin(document) and _hunger(fed, DACE) == 90


@pytest.mark.parametrize("eat", [ON, OFF])
def test_when_there_is_too_little_the_hungriest_eat_first_however_they_are_listed(eat: str) -> None:
    """Two loaves for a party of four, on the road (Q-1150); it was the hero, then as they were listed."""
    needs = {DACE: 70, INES: 90, "npc:abe": 60}
    eaten = []
    for order in ((DACE, INES, "npc:abe"), ("npc:abe", INES, DACE)):
        fed = _fed(_play(eat=eat, buy=OFF, hunger=65, items=({**BREAD, "qty": 2},), members=order, needs=needs), road=True)
        eaten.append((_hunger(fed), {one: _hunger(fed, one) for one in sorted(needs)}))
    assert eaten[0] == eaten[1] == (65, {"npc:abe": 60, DACE: 70, INES: 64})  # both to the one who needs them most


def test_at_equal_need_the_hero_eats_first() -> None:
    document = _play(buy=OFF, hunger=70, items=({**BREAD, "qty": 1},), members=(DACE,), needs={DACE: 70})
    fed = _fed(document, road=True)
    assert _hunger(fed) == 57 and _hunger(fed, DACE) == 70


@pytest.mark.parametrize("eat", [ON, OFF])
def test_companions_leave_stolen_food_alone_too(eat: str) -> None:
    taken = {**BREAD, "stolen_from": "loc:ash"}
    fed = _fed(_play(eat=eat, buy=OFF, items=(taken,), members=(DACE,), needs={DACE: 80}), road=True)
    assert _left(fed, "item:bread") == 40 and _hunger(fed, DACE) == 80


# -- when they eat --------------------------------------------------------------------------------------------------------

def test_a_night_is_eaten_for_before_it() -> None:
    document = _play(items=(BREAD,), members=(DACE,), hunger=40, needs={DACE: 45})
    lived = lived_through(document, minutes=8 * HOUR, stepped=0, needs="sleep", changes=[], now=22 * HOUR, turn_key="n")
    after = reduce(document, lived.changes)[0]
    fed = [index for index, change in enumerate(lived.changes)
           if change.type in ("needs_changed", "member_needs_changed") and (change.hunger or 0) < 0]
    slept = next(index for index, change in enumerate(lived.changes)
                 if change.type == "needs_changed" and (change.hunger or 0) > 0)
    assert fed and max(fed) < slept
    assert _hunger(after) < 60 and _hunger(after, DACE) < 60


def test_nobody_is_fed_in_a_cell(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feeding, "in_a_cell", lambda _sim: True)
    assert feed(_sim(_play(hunger=90, items=(BREAD,))), minutes=HOUR, activity="awake", now=0, roll_key="t").changes == []


def test_a_town_s_water_is_drunk_for_nothing_and_fills_the_skins() -> None:
    fed = _fed(_play(thirst=50, draughts=1, items=(WATER,)))
    body = survival.body_of(_sim(fed))
    assert body["thirst"] < 10 and body["waterskin"]["draughts"] == survival.WATERSKIN_DRAUGHTS
    off = _fed(_play(eat=OFF, thirst=50, draughts=1, items=(WATER,)))
    assert survival.body_of(_sim(off))["thirst"] == 50  # as before: when the player says so


# -- the word given ---------------------------------------------------------------------------------------------------------

def test_the_first_bought_meal_of_an_older_campaign_is_told_once() -> None:
    older = _play(hunger=50)
    _sim(older)["survival"]["meals"] = {"untold": True}
    after, said = _told(_fed(older))
    assert len(said.notices) == 1 and "Buy food and drink by yourself" in said.notices[0]
    assert _told(json.loads(json.dumps(after)))[1].notices == []
    assert _told(_fed(_play(hunger=50)))[1].notices == []  # a campaign begun with the settings isn't


def test_a_campaign_with_no_needs_at_all_is_left_alone() -> None:
    document = _play(hunger=50)
    _sim(document).pop("survival")
    assert _told(document)[1].lines == []
    disabled = _play(hunger=90)
    _sim(disabled)["survival"]["enabled"] = False
    assert feed(_sim(disabled), minutes=HOUR, activity="awake", now=0, roll_key="t").changes == []
