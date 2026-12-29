"""A counter that shuts early for want of coin (docs/rpg/design/life-stories-next.md, step 5; Q-1017): from when, by
how much, whose day it changes, that it ends with the shortage, and what is told of it."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules import occupation, rest, routines
from app.apps.rpg.rules.economy import early, trade, wares
from app.apps.rpg.rules.life_stories import bearing, chapters, events, learning, plain, record
from tests.unit.rpg.test_life_stories_record import Lives, _heard, _trouble
from tests.unit.rpg.test_occupation import ELARA, INN, ORIK, ROAD, SQUARE, TOMAS, _town
from tests.unit.rpg.test_story_quests import _sim
from tests.unit.rpg.test_undertakings_law import _apply, _at

SHORT = "trouble:7:elara-short"
DAY = 1440
FIRST = 1 + early.SHORT_DAYS  # the first day a shortage since day 1 shuts a counter early


def _apart(document: dict) -> dict:
    """The town with the hero in nobody's company, so everybody is where their day has them."""
    simulation = _sim(document)
    simulation["player_state"].update(location_id=ROAD, party_state={})
    simulation["present_npc_state"] = {"location_id": ROAD, "present_npc_ids": []}
    return document


def _short(npc: str = ELARA, *, since: int = 1, of: str = SHORT, document: dict | None = None) -> dict:
    return _apply(document or _apart(_town()), [_trouble(npc, of=of, kind="short", about="", total=90, since=since)])


def _on(document: dict, day: int, hour: int = 12) -> dict:
    """The campaign at an hour of a day, as the rules count days."""
    moved = _sim(_at(document, day * DAY + hour * 60))
    return _sim(_at(document, (2 * day - K.today(moved)) * DAY + hour * 60))


def _hours(simulation: dict, npc: str = ELARA, place: str = SQUARE) -> list[int]:
    day = routines.days_of(simulation)[npc]
    return [hour for hour in range(24) if (step := routines.step_at(day, hour * 60)).get("location_id") == place
            and step.get("state") != "asleep"]


def test_a_keeper_short_for_a_month_shuts_two_hours_sooner_and_not_a_day_before() -> None:
    document = _short()
    usual = [*range(7, 19), 23]
    assert _hours(_on(document, FIRST - 1)) == usual
    assert _hours(_on(document, FIRST)) == list(range(7, 18))  # the last hour before her night, and the one before it
    assert early.closing(_on(document, FIRST)) == {ELARA: {"place": SQUARE, "trouble": SHORT}}
    assert routines.usual_days(_on(document, FIRST))[ELARA] == routines.days_of(_on(document, FIRST - 1))[ELARA]


def test_in_those_hours_the_keeper_is_nowhere_and_everybody_else_as_they_were() -> None:
    document = _short()
    for hour in range(24):
        was, now = (routines.whereabouts(_on(document, day, hour), routines.clock(_on(document, day, hour)))
                    for day in (FIRST - 1, FIRST))
        assert {npc for npc in now if now[npc].location_id != was[npc].location_id} == ({ELARA} if hour in (18, 23) else set())
        if hour in (18, 23):
            assert (now[ELARA].location_id, now[ELARA].activity) == ("", "at home")


def test_it_ends_with_the_shortage_and_begins_anew_with_another() -> None:
    document = _short()
    row = document["simulation_state"]["undertakings"]["troubles"][SHORT]
    row["state"] = "ended"
    assert early.closing(_on(document, FIRST + 9)) == {}
    again = _short(of="trouble:9:again", since=FIRST, document=document)
    assert early.closing(_on(again, FIRST + early.SHORT_DAYS - 1)) == {}
    assert early.closing(_on(again, FIRST + early.SHORT_DAYS))[ELARA]["trouble"] == "trouble:9:again"


def test_only_a_shortage_and_only_who_keeps_a_counter() -> None:
    owes = _apply(_town(), [_trouble(ELARA, of=SHORT, kind="owes", about=TOMAS)])
    assert early.closing(_on(owes, FIRST + 5)) == {}
    for hand in (TOMAS, ORIK):  # works for Elara; a smith who sells nothing
        assert early.closing(_on(_short(hand), FIRST + 5)) == {}


def test_the_stall_somebody_opened_is_a_counter_and_the_one_they_left_is_not() -> None:
    def job(what: str, keeper: str) -> c.WorkChanged:
        return c.WorkChanged(npc_id=ELARA, row={"what": what, "where": ROAD, "for": keeper, "hours": [8, 18], "since": 2,
                                                "undertaking": "", "replaces": [], "left": []})

    stall, hand = _apply(_short(), [job("stall", ELARA)]), _apply(_short(), [job("hand", TOMAS)])
    assert early.closing(_on(stall, FIRST))[ELARA]["place"] == ROAD
    assert _hours(_on(stall, FIRST), place=ROAD) == list(range(8, 16))
    assert early.closing(_on(hand, FIRST)) == {}


@pytest.mark.parametrize("schedule, gone", [
    ([(6, 24)], [23, 22]),  # an inn that never shuts but at night
    ([(8, 13)], [12]),  # never fewer than four hours
    ([(8, 12)], []), ([(9, 11)], []), ([], []),
    ([(18, 3)], [2, 1]),  # a night bar
    ([(7, 12), (14, 19)], [18, 17]),  # shut at noon as well
    ([(0, 24)], [23, 22]),
])
def test_the_hours_before_the_night_are_the_ones_lost(schedule, gone) -> None:
    day = [{"from_hour": start, "to_hour": end, "location_id": SQUARE, "kind": "work"} for start, end in schedule]
    before = copy.deepcopy(day)
    assert early.cut(day, SQUARE) == gone
    kept = [hour for hour in range(24) if routines.step_at(early.shortened(day, SQUARE), hour * 60).get("location_id") == SQUARE]
    assert len(kept) == len([hour for hour in range(24) if routines.step_at(day, hour * 60)]) - len(gone)
    assert day == before


def test_who_comes_to_buy_is_told_that_the_counter_shuts_early_and_not_why() -> None:
    document = _short()
    world = _sim(document)["world_model"]
    world["providers"][ELARA]["provider_name"] = "Elara"
    world["offers"] = {ELARA: [{"offer_id": "cloth", "label": "Cloth", "price": {"copper": 10}}]}

    def told(day: int, hour: int, *present: str) -> str:
        simulation = _on(document, day, hour)
        simulation["player_state"]["location_id"] = SQUARE
        simulation["present_npc_state"] = {"location_id": SQUARE, "present_npc_ids": list(present)}
        return trade._away(simulation, "cloth", ELARA)

    for hour in (18, 20, 23, 0, 6):  # until she is up, though she sleeps above the stall
        assert told(FIRST, hour) == told(FIRST, hour, TOMAS) == told(FIRST, hour, ELARA) == SHUT
    assert told(FIRST - 1, 20, TOMAS) == "Elara is not here now: their day here begins at 23:00."
    assert told(FIRST, 12, ELARA) == told(FIRST - 1, 18, ELARA) == ""  # at the stall, selling


def test_at_a_counter_handed_on_it_is_who_keeps_it_now_that_shuts_early(monkeypatch) -> None:
    simulation = _on(_short(), FIRST, 20)
    simulation["player_state"]["location_id"] = SQUARE
    simulation["present_npc_state"] = {"location_id": SQUARE, "present_npc_ids": [TOMAS]}
    monkeypatch.setattr(occupation, "handed", lambda _simulation, keeper: TOMAS if keeper == ELARA else "")
    monkeypatch.setattr(early, "shut_now", lambda _simulation: {TOMAS: 6})
    name = simulation["world_model"]["npcs"][TOMAS]["name"]
    assert trade._away(simulation, "cloth", ELARA) == \
        f"{name} shuts early these days, and sells nothing now: they open again at 06:00."


def test_nobody_sells_at_a_counter_that_is_shut_in_an_empty_room_either() -> None:
    document = _short()

    def sellers(day: int, hour: int, present: list[str]) -> list[str]:
        simulation = _on(document, day, hour)
        simulation["player_state"]["location_id"] = SQUARE
        simulation["present_npc_state"] = {"location_id": SQUARE, "present_npc_ids": present}
        return [_["provider_id"] for _ in wares.providers_here(simulation)]

    assert sellers(FIRST - 1, 18, []) == [ELARA] == sellers(FIRST, 17, [])
    for hour in (*range(18, 24), *range(7)):  # till it opens again, not for the lost hours alone
        assert sellers(FIRST, hour, []) == sellers(FIRST, hour, [TOMAS]) == sellers(FIRST, hour, [ELARA]) == [], hour
    assert sellers(FIRST, 7, [ELARA]) == sellers(FIRST, 7, []) == [ELARA]


def _day(*steps: tuple[int, int, str, str], place: str = SQUARE) -> list[dict]:
    """A day of (from, to, kind, what they do); somebody asleep is so in their step."""
    return [{"from_hour": start, "to_hour": end, "location_id": place, "kind": kind, "activity": does,
             "state": "asleep" if does == "asleep" else "awake"} for start, end, kind, does in steps]


def test_the_hours_lost_are_hours_of_work_though_the_evening_is_spent_at_the_counter() -> None:
    clinic = _day((0, 6, "home", "asleep"), (7, 20, "work", "seeing patients"), (22, 24, "leisure", "drinking tea"))
    assert early.cut(clinic, SQUARE) == [19, 18] and early.night(clinic, SQUARE) == (18, 7)
    kept = early.shortened(clinic, SQUARE)
    assert [routines.step_at(kept, hour * 60).get("activity") for hour in (17, 18, 19, 20, 22, 3)] == [
        "seeing patients", "at home", "at home", None, "drinking tea", "asleep"]


def test_a_keepers_rest_by_day_is_not_the_night() -> None:
    inn = _day((0, 6, "home", "asleep"), (6, 14, "work", "keeping the tavern"), (14, 17, "leisure", "at the hearth"),
               (17, 24, "work", "keeping the tavern"))
    assert early.cut(inn, SQUARE) == [23, 22] and early.night(inn, SQUARE) == (22, 6)


def test_duty_is_not_given_up_for_a_shut_counter() -> None:
    watch = _day((8, 14, "duty", "on the wall"), (14, 19, "duty", "drilling the guard"))
    assert early.night(watch, SQUARE) == (17, 8)
    assert routines.step_at(early.shortened(watch, SQUARE), 17 * 60)["activity"] == "drilling the guard"


@pytest.mark.parametrize("steps", [[], [(8, 12, "work", "selling")]])
def test_a_counter_with_no_hour_to_spare_does_not_shut_early(steps) -> None:
    document = _short()
    next(row for row in _sim(document)["world_model"]["routines"] if row["npc_id"] == ELARA)["schedule"] = _day(*steps)
    after = _on(document, FIRST)
    assert early.closing(after) == {} == early.shut_now(after)
    assert not [one for one in events.made(_on(document, FIRST - 1), after, []) if one["kind"] == events.HOURS]


def test_who_asks_for_a_bed_is_told_when_the_counter_opens_not_when_its_keeper_is_there() -> None:
    document = _short()
    world = _sim(document)["world_model"]
    world["offers"] = {ELARA: [{"offer_id": "cot", "label": "A cot", "service_kind": "lodging", "price": {"copper": 10}}]}

    def told(day: int) -> str:
        simulation = _on(document, day, 21)
        simulation["player_state"]["location_id"] = SQUARE
        simulation["present_npc_state"] = {"location_id": SQUARE, "present_npc_ids": [TOMAS]}
        return wares._by_day(simulation, "beds")

    assert told(FIRST) == "At other hours: Liora Fen (from 07:00)."
    assert told(FIRST - 1) == "At other hours: Liora Fen (from 23:00)."


def test_a_bed_that_was_paid_for_stays_the_heros() -> None:
    document = _short()
    _sim(document)["world_model"]["providers"][ELARA]["service_kinds"] = ["lodging"]
    simulation = _on(document, FIRST, 23)
    simulation["active_services"] = [{"status": "active", "service_kind": "lodging", "provider_id": ELARA, "label": "A cot"}]
    assert rest.room_paid_for(simulation, SQUARE)["label"] == "A cot"


def test_the_work_itself_stays_what_the_world_wrote_so_the_lost_hours_are_not_planned_over() -> None:
    document = _short()
    was, now = _on(document, FIRST - 1), _on(document, FIRST)
    assert occupation.work_of(was, ELARA) == occupation.work_of(now, ELARA)
    assert occupation.free_hours(now, ELARA) == occupation.free_hours(was, ELARA)


# -- in a life story ----------------------------------------------------------------------------------------------------

def _story(*, heard: bool, at: str = SQUARE) -> tuple[Lives, dict]:
    """Elara's shutting early, on the day it begins, with the hero in ``at``."""
    lives = Lives(_trouble(ELARA, of=SHORT, kind="short", about="", total=90, since=1),
                  *([_heard(SHORT, ELARA, "short")] if heard else []))
    lives.document["simulation_state"]["world_model"]["routines"] = _sim(_town())["world_model"]["routines"]
    lives.document["simulation_state"]["world_model"]["providers"][ELARA] = {"provider_id": ELARA, "location_id": SQUARE}
    if heard:
        lives.turn(follow=ELARA, on=2)
    lives.document["simulation_state"]["player_state"]["location_id"] = at
    lives.turn(on=FIRST - 1)
    before = copy.deepcopy(lives.document)
    lives.document["simulation_state"]["environment"]["absolute_minutes"] = FIRST * DAY + 600
    lives.day, after = FIRST, lives.sim
    lives.book = record.kept_after(lives.book, _sim(before), after, [], day=FIRST)  # the turn that crosses midnight
    made = [one for one in events.made(_sim(before), after, []) if one["kind"] == events.HOURS]
    assert [(one["of"], one["how"], one["trouble"]) for one in made] == [(ELARA, "shorter", SHORT)]
    assert not [one for one in events.made(after, after, []) if one["kind"] == events.HOURS]  # once
    return lives, made[0]


def test_it_is_a_turning_point_of_the_story_about_the_shortage_for_who_stands_at_the_counter() -> None:
    lives, _ = _story(heard=True)
    assert ("hours", "shorter") in [one for row in lives.told for one in row]
    told = next(one for row in lives.open["chapters"] for one in row["told"] if one["kind"] == events.HOURS)
    assert told["means"] == bearing.BACK
    assert plain.told_lines(lives.sim, told, ELARA)[0].endswith("shuts up early these days, for want of coin.")


def test_from_elsewhere_the_hero_hears_nothing_of_it_until_they_come_to_the_counter() -> None:
    lives, one = _story(heard=True, at=INN)
    assert ("hours", "shorter") not in [one for row in lives.told for one in row]
    assert (learning.learned(one, lives.sim), learning.way(one)) == ("", learning.COULD)
    lives.document["simulation_state"]["player_state"]["location_id"] = SQUARE
    lives.turn(on=FIRST + 3)
    assert ("hours", "shorter") in [one for row in lives.told for one in row]


def test_of_a_keeper_who_travels_with_the_hero_nobody_sees_the_counter_shut_early() -> None:
    lives, one = _story(heard=True, at=INN)
    simulation = lives.document["simulation_state"]
    simulation["player_state"]["location_id"] = SQUARE
    assert learning.learned(one, lives.sim) == learning.SAW
    simulation["player_state"]["party_state"] = {"companions": [{"npc_id": ELARA, "status": "active"}]}
    assert routines.with_hero(lives.sim) == [ELARA]
    assert learning.learned(one, lives.sim) == ""


def test_who_knows_of_no_shortage_is_told_nothing_of_what_the_hours_are_for() -> None:
    lives, one = _story(heard=False)
    assert learning.learned(one, lives.sim) == learning.SAW
    assert not learning.named(one, lives.sim, frozenset()) and learning.named(one, lives.sim, frozenset({SHORT}))
    looked = {**one, "learned": {"day": FIRST, "how": learning.SAW}, "means": bearing.BACK}
    assert not bearing.clear(looked, frozenset()) and not chapters.tells(looked)
    assert bearing.clear({**looked, "named": True}, frozenset({SHORT}))


def _at_the_stall(document: dict, day: int, hour: int) -> dict:
    """The hero at Elara's stall, and she there too."""
    simulation = _on(document, day, hour)
    simulation["player_state"]["location_id"] = SQUARE
    simulation["present_npc_state"] = {"location_id": SQUARE, "present_npc_ids": [ELARA]}
    return simulation


SHUT = "Liora Fen shuts early these days, and sells nothing now: they open again at 07:00."


def test_who_would_sell_to_a_keeper_who_is_there_hears_of_the_hours_not_of_another_place() -> None:
    document = _short()
    _sim(document)["world_model"]["providers"][ELARA].update(
        service_kinds=["shop_goods"], buys={"price_fraction": 0.5}, provider_name="Liora Fen")
    _sim(document)["player_state"]["inventory_state"] = {"items": [{"item_id": "cup", "name": "Tin Cup", "qty": 1,
                                                                   "value": {"copper": 40}}]}
    shut = trade.sell(_at_the_stall(document, FIRST, 20), "cup", ELARA)
    assert (shut.lines, shut.refused, shut.kind) == ([SHUT], True, trade.ABSENT)
    assert not trade.sell(_at_the_stall(document, FIRST, 12), "cup", ELARA).refused
    assert trade.sell(_at_the_stall(document, FIRST, 20), "cup").lines == [SHUT]  # nobody named: the one who would buy it
    met = _at_the_stall(document, FIRST, 20)  # met elsewhere, it is where they trade that is told
    met["player_state"]["location_id"] = met["present_npc_state"]["location_id"] = ROAD
    assert "trades at" in trade.sell(met, "cup", ELARA).lines[0]


def test_no_bed_is_offered_that_would_be_refused() -> None:
    document = _short()
    world = _sim(document)["world_model"]
    world["providers"][ELARA].update(service_kinds=["lodging"], provider_name="Elara")
    world["offers"] = {ELARA: [{"offer_id": "cot", "label": "A cot", "service_kind": "lodging", "price": {"copper": 10}}]}
    assert rest._rooms_for_rent(_at_the_stall(document, FIRST, 12), SQUARE)[0]
    evening = _at_the_stall(document, FIRST, 20)
    assert rest._rooms_for_rent(evening, SQUARE) == ([], SHUT, ())
    assert rest.rest(evening, "sleep").lines == [f"You have no room here to sleep in. {SHUT} You can also sleep rough."]


def test_when_it_opens_is_not_promised_for_a_keeper_who_is_held(monkeypatch) -> None:
    from app.apps.rpg.rules.intrigue import captives

    evening = _at_the_stall(_short(), FIRST, 20)
    assert early.told(evening, ELARA) == SHUT and early.told(evening, TOMAS) == early.told(evening, "") == ""
    monkeypatch.setattr(captives, "held", lambda _simulation: {ELARA: object()})
    assert early.told(evening, ELARA) == ""
    evening["present_npc_state"]["present_npc_ids"] = []
    assert trade._away(evening, "", ELARA).endswith("is not here now.")


def test_when_it_opens_is_not_promised_for_a_counter_closed_for_something_else(monkeypatch) -> None:
    from app.apps.rpg.rules import consequences

    evening = _at_the_stall(_short(), FIRST, 20)
    monkeypatch.setattr(consequences, "closed_providers", lambda _simulation: {ELARA})
    assert early.told(evening, ELARA) == ""


def test_a_fence_who_keeps_the_counter_buys_nothing_there_either(monkeypatch) -> None:
    from app.apps.rpg.rules.economy import crime

    monkeypatch.setattr(crime, "fences_here", lambda _simulation: [ELARA])
    monkeypatch.setattr(crime, "is_contraband", lambda *_: True)
    document = _short()
    assert crime.fence_sale(_at_the_stall(document, FIRST, 12), {"item_id": "rope", "name": "Rope"}, "", 1) is not None
    assert crime.fence_sale(_at_the_stall(document, FIRST, 20), {"item_id": "rope", "name": "Rope"}, "", 1) is None


def test_asked_what_they_sell_a_keeper_knows_that_their_counter_is_shut() -> None:
    from app.apps.rpg.rules.dialogue.plan import WARES, build_plan

    document = _short()
    _sim(document)["world_model"]["offers"] = {ELARA: [{"offer_id": "cloth", "label": "Cloth", "price": {"copper": 10}}]}

    def right_now(hour: int, *topics: str) -> str:
        plan = build_plan(_at_the_stall(document, FIRST, hour), ELARA, text="What do you sell?", topics=topics)
        assert plan is not None
        return plan.right_now

    assert SHUT in right_now(20, WARES)
    assert SHUT not in right_now(12, WARES) and SHUT not in right_now(20)
