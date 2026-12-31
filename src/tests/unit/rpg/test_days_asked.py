"""What is said and asked before days pass (docs/rpg/design/after-hollowmere-plan.md, section 2): how long may be asked for,
where it can be, what the nights, the food and the promises ask, all in one question, and that a refusal changes nothing."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.rules.days import provisions
from app.apps.rpg.rules.meals import feed
from app.apps.rpg.session.turn import cut_short

from tests.unit.rpg.days_play import DAY, DUNES, MIRA, TOWN, WOOD, asked, labels, let_pass, minute, stay
from tests.unit.rpg.test_needs_over_time import RATION, SKIN
from tests.unit.rpg.test_party_bond import _member


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _refusal(document: dict[str, Any], **slots: Any) -> tuple[str, list[str]]:
    resolution = asked(document, **slots)[2]
    assert resolution.refused
    return " ".join(resolution.lines), labels(resolution)


# -- how long ----------------------------------------------------------------------------------------------------------

def test_more_than_a_week_with_nothing_to_wait_for_is_offered_as_a_week() -> None:
    said, cards = _refusal(stay(), days=9, rest="camp")
    assert "seven is the most" in said and cards == ["Let seven days pass"]


def test_what_is_further_off_than_thirty_days_is_said_and_thirty_offered() -> None:
    said, cards = _refusal(stay(), days_until="summer", rest="camp")
    assert "until Summer, and no more than 30 can pass at once" in said and cards == ["Let 30 days pass"]


@pytest.mark.parametrize("what, said", [("hearing", "No court has called you"), ("contest", "no contest"),
                                        ("meeting", "no meeting"), ("undertaking", "nothing going"), ("birth", "No child")])
def test_what_nobody_has_set_cant_be_waited_for(what: str, said: str) -> None:
    refusal, cards = _refusal(stay(), days_until=what, rest="camp")
    assert said in refusal and not cards


def test_a_hearing_forty_five_days_off_is_waited_for_a_month_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    at = 45 * DAY + 10 * 60
    monkeypatch.setattr(cut_short, "awaited", lambda _simulation, now: [("hearing", at)] if at > now else [])
    document = stay()
    said, cards = _refusal(document, days_until="hearing", rest="camp")
    assert "45 days until your hearing" in said and cards == ["Let 30 days pass"]
    month = let_pass(document, agreed=True, days_until="far", rest="camp")["session"]
    assert minute(month) == minute(document) + 30 * DAY
    after = let_pass(month, agreed=True, days_until="hearing", rest="camp")
    assert minute(after["session"]) == at and "time for your hearing" in " ".join(after["result"]["outcome_lines"])


def test_the_birth_is_waited_for_until_its_day_ends() -> None:
    document = stay()
    _sim(document)["family"] = {"expecting": {"expecting:npc:mira:3": {
        "id": "expecting:npc:mira:3", "parents": ["hero", "npc:mira"], "day": 0, "due": 12}}}
    resolution = asked(document, agreed=True, days_until="birth", rest="camp")[2]
    assert resolution.days.end == 13 * DAY and resolution.days.said == "until the birth"


# -- where -------------------------------------------------------------------------------------------------------------

def test_no_bed_is_said_with_sleeping_rough_as_a_press() -> None:
    said, cards = _refusal(stay(), days=3)
    assert "no bed here" in said and cards == ["Sleep rough and let them pass"]


def test_not_in_a_fight() -> None:
    document = stay()
    _sim(document)["combat_state"] = {"active": True}
    assert "in a fight" in _refusal(document, days=2, rest="camp")[0]


def test_a_camp_in_the_wild_is_told_that_it_may_be_come_upon() -> None:
    assert "may be come upon in the night" in _refusal(stay(here=WOOD), days=2)[0]
    assert not asked(stay(), days=2, rest="camp")[2].refused  # in a town nothing has to be said


def test_a_room_is_told_as_a_sum_and_paid_by_the_night() -> None:
    document = stay()
    world = _sim(document)["world_model"]
    world["providers"][MIRA] = {"provider_id": MIRA, "provider_name": "Mira", "location_id": TOWN, "service_kinds": ["lodging"]}
    world["offers"][MIRA] = [{"offer_id": "offer:room", "provider_id": MIRA, "service_kind": "lodging",
                              "label": "A plain room", "price": {"silver": 2}}]
    said, cards = _refusal(document, days=3)
    assert "2 silver a night today: about 6 silver for three nights" in said and cards == ["Let the days pass"]
    before = _sim(document)["player_state"]["currency"]
    after = let_pass(document, agreed=True, days=3)
    assert "6 silver for" in " ".join(after["result"]["outcome_lines"]) or "6 silver went out" in " ".join(
        after["result"]["outcome_lines"])
    assert before["gold"] == 5 and _sim(after["session"])["player_state"]["currency"] != before
    poor = deepcopy(document)
    for purse in (_sim(poor)["player_state"], _sim(poor)["player_state"]["inventory_state"]):
        purse["currency"] = {"gold": 0, "silver": 4, "copper": 5}
    said, cards = _refusal(poor, days=3)
    assert "enough for two of the three nights" in said and cards[0] == "Stay for two nights"


def test_nights_already_paid_for_cost_nothing_more() -> None:
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.economy.trade import buy

    document = _with_a_room(52, start=20 * 60)
    for _ in range(2):
        document = reduce(document, buy(_sim(document), "offer:room", MIRA).changes)[0]
    paid = asked(document, days=2)[2]
    assert not any("night" in line for line in paid.lines), paid.lines
    assert "about 2 silver for one night" in " ".join(asked(_rich(document), days=3)[2].lines)


def _rich(document: dict[str, Any]) -> dict[str, Any]:
    rich = deepcopy(document)
    for purse in (_sim(rich)["player_state"], _sim(rich)["player_state"]["inventory_state"]):
        purse["currency"] = {"gold": 5, "silver": 0, "copper": 0}
    return rich


def _with_a_room(coin: int, *, start: int) -> dict[str, Any]:
    """Bought meals, a room at 2 silver a night, ``coin`` copper, and nothing to eat in the pack."""
    document = stay(days_food=0, settings={"auto_meals": "on", "auto_buy_meals": "on"}, hunger=40)
    world = _sim(document)["world_model"]
    world["providers"][MIRA] = {"provider_id": MIRA, "provider_name": "Mira", "location_id": TOWN, "service_kinds": ["lodging"]}
    world["offers"][MIRA] = [{"offer_id": "offer:room", "provider_id": MIRA, "service_kind": "lodging",
                              "label": "A plain room", "price": {"silver": 2}}]
    for purse in (_sim(document)["player_state"], _sim(document)["player_state"]["inventory_state"]):
        purse["currency"] = {"gold": 0, "silver": 0, "copper": coin}
    _sim(document)["environment"]["absolute_minutes"] = start
    return document


@pytest.mark.parametrize("start", [8 * 60, 20 * 60])
@pytest.mark.parametrize("coin", [25, 30, 40, 50, 60, 80])
def test_the_coming_nights_room_never_costs_a_meal_nobody_spoke_of(start: int, coin: int) -> None:
    from app.apps.rpg.rules.survival import NEED_CRITICAL_AT

    document = _with_a_room(coin, start=start)
    after = let_pass(document, agreed=True, days=2)["session"]
    begun = minute(after) > minute(document)
    assert _sim(after)["survival"]["hunger"] <= (feed.hero_mark(_sim(document)) if begun else NEED_CRITICAL_AT)


def test_a_purse_too_small_for_the_rooms_and_the_food_is_said_before_the_days() -> None:
    said, cards = _refusal(_with_a_room(50, start=20 * 60), days=2)
    assert "Once the nights are paid for, what you carry and can still buy is food for" in said
    assert "can still buy" not in _refusal(_with_a_room(900, start=20 * 60), days=2)[0]


# -- food and drink ----------------------------------------------------------------------------------------------------

def test_without_food_for_the_first_day_no_time_passes_and_asking_again_changes_nothing() -> None:
    document = stay(days_food=0)
    for agreed in (False, True):
        before = deepcopy(document)
        document = let_pass(document, agreed=agreed, days=3, rest="camp")["session"]
        assert minute(document) == minute(before)
        assert _sim(document).get("days") == _sim(before).get("days")
        assert "isn't enough food left" in " ".join(asked(document, agreed=agreed, days=3, rest="camp")[2].lines)


def test_how_long_the_food_lasts_is_said_beforehand_and_the_days_stop_when_it_is_gone() -> None:
    said, _cards = _refusal(stay(days_food=3), days=7, rest="camp")
    assert "The food you carry lasts" in said and "you buy nothing unasked" in said
    result = let_pass(stay(days_food=3), agreed=True, days=7, rest="camp")
    assert 2 * DAY <= minute(result["session"]) < 6 * DAY
    assert "isn't enough food left for another day" in " ".join(result["result"]["outcome_lines"])
    assert _sim(result["session"])["survival"]["hunger"] < 85


def test_with_hunger_switched_off_nothing_is_asked_of_the_pack() -> None:
    document = stay(items=(), draughts=0, here=TOWN)
    _sim(document)["survival"]["enabled"] = False
    assert minute(let_pass(document, agreed=True, days=7, rest="camp")["session"]) == minute(document) + 7 * DAY


def _week(here: str, *, skins: int, draughts: int, thirst: int = 0) -> dict[str, Any]:
    return stay(here=here, items=({**RATION, "qty": 9}, {**SKIN, "qty": skins}), draughts=draughts, thirst=thirst)


def _thirst(document: dict[str, Any]) -> int:
    return int(_sim(document)["survival"]["thirst"])


def test_a_week_away_from_water_stops_before_anyone_is_parched() -> None:
    from app.apps.rpg.rules.survival import NEED_CRITICAL_AT

    start = _week(WOOD, skins=1, draughts=5)
    stopped = let_pass(start, agreed=True, days=7)["session"]
    assert minute(start) < minute(stopped) <= 2 * DAY and _thirst(stopped) < NEED_CRITICAL_AT
    longer = let_pass(_week(WOOD, skins=3, draughts=15), agreed=True, days=7)["session"]
    assert minute(longer) > minute(stopped) and _thirst(longer) < NEED_CRITICAL_AT


@pytest.mark.parametrize(("skins", "companions", "ill"), [(3, 2, False), (3, 0, True), (1, 2, False)])
def test_a_party_or_a_fever_needs_more_and_nobody_is_parched(skins: int, companions: int, ill: bool) -> None:
    from app.apps.rpg.rules.survival import NEED_CRITICAL_AT, member_bodies

    start = _week(WOOD, skins=skins, draughts=5 * skins)
    player = _sim(start)["player_state"]
    player.setdefault("party_state", {})["companions"] = [_member("npc:mira"), _member("npc:tam")][:companions]
    if ill:
        player["conditions"] = [{"kind": "illness", "illness": "enteric", "caught": 0, "shows": 0, "recovers": 30 * DAY,
                                 "ends": 32 * DAY}]
    alone = minute(let_pass(_week(WOOD, skins=skins, draughts=5 * skins), agreed=True, days=7, rest="camp")["session"])
    after = let_pass(start, agreed=True, days=7, rest="camp")["session"]
    assert minute(after) < alone and _thirst(after) < NEED_CRITICAL_AT
    assert all(needs["thirst"] < NEED_CRITICAL_AT for _npc, _name, needs in member_bodies(_sim(after)))
    if skins == 1:
        assert minute(after) == minute(start)  # one skin for three: refused before it begins


def test_the_same_week_beside_a_river_doesnt_stop() -> None:
    start = _week(WOOD, skins=1, draughts=5)
    _sim(start)["world_model"]["locations"][WOOD]["land"].update(site="", setting="river")
    assert minute(let_pass(start, agreed=True, days=7)["session"]) == minute(start) + 7 * DAY


def test_the_desert_takes_more_water_than_the_wood() -> None:
    days = {here: provisions.runs_out(_sim(_week(here, skins=3, draughts=15)), 7)["thirst"][0] for here in (WOOD, DUNES)}
    assert days[DUNES] <= days[WOOD]


# -- promises ----------------------------------------------------------------------------------------------------------

def _promised(document: dict[str, Any], *, days: int) -> dict[str, Any]:
    _sim(document)["quest_state"]["quests"].append({
        "quest_id": "quest:well", "title": "The Dry Well", "status": "active", "accepted_at_minute": 8 * 60,
        "deadline_hours": 24 * days})
    return document


def test_a_promise_that_runs_out_inside_the_days_is_named_and_stopping_before_it_offered() -> None:
    document = _promised(stay(), days=4)
    said, cards = _refusal(document, days=7, rest="camp")
    assert "The Dry Well" in said and cards == ["Let the days pass", "Stop the day before"]
    before = let_pass(document, days=7, rest="camp", dues="stop")
    assert minute(before["session"]) == 4 * DAY  # the midnight before its last hours
    assert "The Dry Well" in " ".join(before["result"]["outcome_lines"])
    assert minute(let_pass(document, agreed=True, days=7, rest="camp")["session"]) == minute(document) + 7 * DAY


@pytest.mark.parametrize("hours", [10, 16])  # this evening, and the very minute the day ends
def test_a_promise_that_runs_out_today_has_no_day_before_it_and_no_day_begins(hours: int) -> None:
    document = _promised(stay(), days=1)
    _sim(document)["quest_state"]["quests"][-1]["deadline_hours"] = hours
    said, cards = _refusal(document, days=3, rest="camp")
    assert "The Dry Well" in said and cards == ["Let the days pass"]
    stopped = let_pass(document, days=3, rest="camp", dues="stop")
    assert minute(stopped["session"]) == minute(document) and "The Dry Well" in " ".join(stopped["result"]["outcome_lines"])
    assert _sim(stopped["session"])["quest_state"]["quests"][-1]["status"] == "active"
    said, cards = _refusal(document, days=3, rest="camp", dues="stop")
    assert cards == ["Let the days pass all the same"]
    after = let_pass(stopped["session"], agreed=True, days=3, rest="camp", dues="stop")["session"]
    assert minute(after) == minute(document) + 3 * DAY  # said twice: the player lets it go by


def test_the_days_that_are_left_pass_without_the_same_promise_stopping_them_again() -> None:
    before = let_pass(_promised(stay(), days=4), days=7, rest="camp", dues="stop")["session"]
    rest = let_pass(before, agreed=True, pass_to=7 * DAY + 8 * 60, rest="camp")["session"]
    assert minute(rest) == 7 * DAY + 8 * 60
