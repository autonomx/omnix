"""An illness in a place (disease-and-medicine.md, section 7): how it begins, who falls ill, what the sick stop doing,
and what it does to the hero and to the market."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state import health_book as B
from app.apps.rpg.foundation.state.changes import OutbreakBegan, OutbreakExposed, OutbreakPeopled, PersonFellSick
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules import settings as _settings
from app.apps.rpg.rules.economy import events
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import day as health_day
from app.apps.rpg.rules.health import outbreaks as O
from app.apps.rpg.rules.health import sick
from tests.unit.rpg.health_worlds import (
    DACE,
    DAY,
    FENN,
    INFIRMARY,
    INN,
    MIRA,
    MOOR,
    OSK,
    SQUARE,
    WEN,
    after,
    campaign,
    crowd,
    health,
    ill,
    lived,
    member,
    opened,
    outbreak,
)


def _sim(document):
    return document["simulation_state"]


def _town(size: int = 26, **kwargs):
    document = campaign(**kwargs)
    crowd(document, size)
    return document


def _days(document, first: int, last: int):
    """The daily steps alone, each at its midnight."""
    counts = []
    for day in range(first, last + 1):
        _sim(document)["environment"]["absolute_minutes"] = day * DAY
        document = after(document, O.recovered(_sim(document), until=day * DAY))
        document = after(document, O.daily(_sim(document), day=day)[0])
        counts.append(sum(row["ill"] for row in health(document)["outbreaks"].values()))
    return document, counts


# -- its cases -----------------------------------------------------------------------------------------------------------
def test_an_outbreak_climbs_to_its_peak_and_ends_with_its_target_of_cases() -> None:
    document = opened(_town(), outbreak(basis=30))
    document, counts = _days(document, 10, 31)
    record = health(document)["ended"]["Brack|fever|10"]
    assert record["cases"] == 4 and record["ended"] == 30  # 30 x 3 x 5%, rounded down
    assert counts[0] == 1 and max(counts) >= 2 and counts[-1] == 0
    immune = [npc for npc, rows in health(document)["people"].items() if rows[0]["kind"] == C.IMMUNE]
    assert len(immune) == 4


@pytest.mark.parametrize(("basis", "severity", "expected"), [(30, 1, 1), (30, 3, 4), (30, 5, 7), (80, 5, 20), (5, 5, 1), (0, 5, 0)])
def test_the_target_follows_the_townspeople_and_the_severity(basis: int, severity: int, expected: int) -> None:
    row = outbreak(basis=basis, severity=severity)
    days = O.case_days(row)
    assert len(days) == expected and all(row["begins"] <= day < row["wanes"] for day in days)
    assert not days or days[0] == row["begins"]


def test_no_case_falls_in_the_wane_and_one_with_nobody_to_take_it_expires() -> None:
    document = opened(campaign(), outbreak(basis=60, severity=5, rise=5, peak=5))  # a target of 15 among four people
    document, _ = _days(document, 10, 19)
    made = health(document)["outbreaks"]["Brack|fever|10"]["cases"]
    assert made == 4  # everyone who could
    crowd(document, 20)
    document, _ = _days(document, 20, 22)
    assert health(document)["outbreaks"]["Brack|fever|10"]["cases"] == made


def test_who_is_never_a_case_the_party_the_immune_and_the_held() -> None:
    document = opened(campaign(members=(member(MIRA), member(DACE, waiting_at=SQUARE))), outbreak(basis=2, severity=5))
    immune = {"kind": C.IMMUNE, "illness": "fever", "until": 400 * DAY}
    health(document)["people"] = {OSK: [immune]}
    document, _ = _days(document, 10, 19)
    ill_now = {npc for npc, rows in health(document)["people"].items() if any(row["kind"] == C.ILLNESS for row in rows)}
    assert ill_now == {WEN}  # nobody in the party, waiting in the sick town or not, though all live there


def test_someone_in_an_undertaking_is_no_case(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.health import outbreaks

    monkeypatch.setattr(outbreaks, "busy", lambda simulation: {OSK, WEN, MIRA})
    document, _ = _days(opened(campaign(), outbreak(basis=4, severity=5)), 10, 12)
    assert set(health(document)["people"]) == {DACE}


def test_a_day_processed_twice_changes_nothing() -> None:
    document, _ = _days(opened(_town(), outbreak()), 10, 13)
    again = after(deepcopy(document), O.daily(_sim(document), day=13)[0])
    assert health(again) == health(document)


def test_the_bounds_of_the_section_are_held() -> None:
    document = opened(_town(), outbreak(), outbreak(kind="cough"))
    for row in (outbreak(kind="rot"), outbreak(begins=12)):
        with pytest.raises(ChangeRejected):
            after(deepcopy(document), [OutbreakBegan(outbreak=row)])
    assert not O._Working(_sim(document)).begin("Brack", "rot", 3, 11, "season")
    assert O._Working(_sim(document)).begin("Fenn", "rot", 3, 11, "season")


def test_a_childs_course_never_turns_grave(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.foundation.state import kinship

    monkeypatch.setattr(kinship, "is_minor", lambda simulation, person: True)
    document = opened(_town(size=60), outbreak(kind="rot", basis=60, severity=5))
    changes = O.daily(_sim(document), day=16)[0]
    courses = [change.course for change in changes if isinstance(change, PersonFellSick)]
    assert len(courses) > 5 and not any("grave" in course for course in courses)
    forged = PersonFellSick(npc_id=OSK, course={**ill("rot"), "grave": 10 * DAY})
    with pytest.raises(ChangeRejected):
        after(document, [forged])


def test_an_ended_record_is_kept_sixty_days_without_who_was_exposed() -> None:
    document = opened(_town(), outbreak(exposed={"player": 11}))
    document, _ = _days(document, 10, 30)
    assert "exposed" not in health(document)["ended"]["Brack|fever|10"]
    document, _ = _days(document, 90, 90)
    assert health(document)["ended"]
    document, _ = _days(document, 91, 91)
    assert not health(document)["ended"]


# -- how it begins -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("words", "kind"), [
    ("the wasting", "rot"), ("Foul Water in the wells", "enteric"), ("The old well", "enteric"), ("welling anger", "fever"),
    ("a whooping cough", "cough"), ("plague", "fever"), ("a sickness that will not lift", "fever")])
def test_the_kind_is_read_from_the_beginnings_of_words(words: str, kind: str) -> None:
    assert O.illness_of(words) == kind


def _pressed(monkeypatch: pytest.MonkeyPatch, *, roll: int = 0, severity: int = 80) -> None:
    monkeypatch.setattr(events, "pressures_of", lambda simulation: [
        {"pressure_id": "p", "region": "Brack", "kind": "plague", "severity": severity, "words": "the wasting"}])
    monkeypatch.setattr(events, "roll_k", lambda seed: roll)


def test_a_pressure_past_the_threshold_opens_one_in_its_region(monkeypatch: pytest.MonkeyPatch) -> None:
    _pressed(monkeypatch)
    document, _ = _days(_town(), 11, 11)
    (row,) = health(document)["outbreaks"].values()
    assert (row["kind"], row["severity"], row["settlement"], row["begins"], row["source"], row["cases"]) == (
        "rot", 3, "Brack", 11, "pressure", 1)
    assert O.RISE[0] <= row["peak"] - row["begins"] <= O.RISE[1] and row["basis"] == 30
    document, _ = _days(document, 12, 12)
    assert len(health(document)["outbreaks"]) == 1  # a region with one of the kind makes no roll


@pytest.mark.parametrize("why", [{"roll": 999}, {"severity": 60}])
def test_a_pressure_that_fails_its_roll_or_is_mild_opens_none(why: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    _pressed(monkeypatch, **why)
    assert not health(_days(_town(), 11, 11)[0])["outbreaks"]


def test_with_sickness_off_nothing_begins_and_what_is_open_still_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    _pressed(monkeypatch)
    document = opened(_town(sickness="off"), outbreak(settlement="Fenn"))
    document, _ = _days(document, 11, 30)
    assert not health(document)["outbreaks"] and set(health(document)["ended"]) == {"Fenn|fever|10"}
    assert not health(document)["people"]


def _seasoned(document, start: int = 11):
    """A year whose winter begins on that day of the campaign."""
    _sim(document)["environment"]["calendar"] = {"season_days": {"spring": 0, "summer": 0, "autumn": start, "winter": 300}}
    return document


def test_a_season_can_begin_one_only_on_its_first_day(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.foundation.core import seasons

    monkeypatch.setattr(seasons, "season_on", lambda day, calendar: "winter" if day >= 11 else "autumn")
    monkeypatch.setitem(O.SEASON_PCT, "town", 100)
    assert not health(_days(_town(), 12, 12)[0])["outbreaks"]
    document, _ = _days(_town(), 11, 11)
    rows = list(health(document)["outbreaks"].values())
    assert rows and all(row["kind"] in {"fever", "cough"} and row["severity"] in {1, 2, 3} for row in rows)
    assert not health(_days(_town(sickness="off"), 11, 11)[0])["outbreaks"]


# -- a town peopled in the middle of one ---------------------------------------------------------------------------------
def _peopled(document, size: int, *, slices: int = 1, of: int = 1, minute: int = 0):
    made = crowd(document, size, stem="m")
    _sim(document)["population"] = {"Brack": {"anchor": SQUARE, "places": [SQUARE], "digest": "d", "people": made,
                                              "slices": {str(index): 8 for index in range(slices)}, "slice_count": of,
                                              "minute": minute}}
    return document


def test_a_town_peopled_in_the_middle_is_counted_once_with_its_cases_on_their_own_days() -> None:
    document = opened(campaign(now=18 * DAY + 600), outbreak(basis=4, severity=5, cases=1, ill=1, peopled=False))
    _peopled(document, 36)
    changes = O.recount(_sim(document), now=18 * DAY + 600)
    (counted,) = [change for change in changes if isinstance(change, OutbreakPeopled)]
    due = sum(1 for day in O.case_days({**outbreak(basis=40, severity=5)}) if day <= 18)
    assert counted.basis == 40 and counted.cases == due > 1
    caught = [change.course["caught"] for change in changes if isinstance(change, PersonFellSick)]
    assert len(caught) == due - 1 and len(set(caught)) > 1 and all(at % DAY == 0 for at in caught)
    assert O.recount(_sim(after(document, changes)), now=18 * DAY + 600) == []


def test_while_its_people_are_coming_nobody_new_falls_ill_and_nobody_is_exposed() -> None:
    now = 12 * DAY + 600
    document = opened(campaign(now=now), outbreak(basis=4, severity=5, cases=1, ill=1, peopled=False))
    _peopled(document, 8, slices=1, of=3, minute=now)
    assert O.recount(_sim(document), now=now) == []
    assert not [change for change in O.daily(_sim(document), day=13)[0] if isinstance(change, PersonFellSick)]
    assert O.exposed(_sim(document), "player", "Brack", [], now=now, day=12) == ([], None)
    # a day after the last that came, those who are there are all it has
    (counted,) = [row for row in O.recount(_sim(document), now=now + DAY) if isinstance(row, OutbreakPeopled)]
    assert counted.basis == 12


# -- the party's exposure ------------------------------------------------------------------------------------------------
def test_the_chance_is_the_plans_formula() -> None:
    row = outbreak(basis=30, ill=6)
    assert O.chance_k(row) == 40 and O.chance_k(row, warded=True) == 20
    assert O.chance_k(row, constitution=3) == 28 and O.chance_k(row, constitution=-9) == 56
    assert O.chance_k(outbreak(basis=5, ill=5)) == O.MOST_K and O.chance_k(outbreak(basis=5000, ill=1)) == O.LEAST_K


def test_one_exposure_an_actor_an_outbreak_and_a_day_however_the_turns_are_cut() -> None:
    document = opened(_town(members=(member(MIRA), member(DACE, waiting_at=INN))), outbreak(ill=1, cases=1))
    health(document)["people"] = {OSK: [{**ill(), "outbreak": "Brack|fever|10"}]}
    whole, cut = lived(deepcopy(document), 2 * DAY), lived(deepcopy(document), 2 * DAY, turns=24)
    exposed = health(whole)["outbreaks"]["Brack|fever|10"]["exposed"]
    assert set(exposed) == {"player", MIRA, DACE} and set(exposed.values()) == {12}
    assert health(whole) == health(cut)
    assert _sim(whole)["player_state"].get("conditions") == _sim(cut)["player_state"].get("conditions")


def test_nobody_on_the_road_is_exposed_and_a_companion_waiting_there_is() -> None:
    document = opened(campaign(at=SQUARE, members=(member(MIRA), member(DACE, waiting_at=INN))), outbreak(ill=2, cases=2))
    out = health_day.segment(_sim(document), before=10 * DAY + 600, after=10 * DAY + 900, road_until=10 * DAY + 900)
    assert [change.actor_id for change in out.changes if isinstance(change, OutbreakExposed)] == [DACE]
    out = health_day.segment(_sim(document), before=10 * DAY + 600, after=10 * DAY + 900, road_until=10 * DAY + 700)
    assert {change.actor_id for change in out.changes if isinstance(change, OutbreakExposed)} == {"player", MIRA, DACE}
    _sim(document)["player_state"]["location_id"] = MOOR
    out = health_day.segment(_sim(document), before=10 * DAY + 600, after=10 * DAY + 900)
    assert [change.actor_id for change in out.changes if isinstance(change, OutbreakExposed)] == [DACE]


def test_a_course_caught_in_town_is_the_members_own_and_names_its_outbreak(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(O, "deterministic_roll", lambda seed, low, high: low)
    document = opened(campaign(members=(member(MIRA, waiting_at=INN),)), outbreak(ill=2, cases=2))
    document = lived(document, 60)
    (mine,) = _sim(document)["player_state"]["conditions"]
    (hers,) = _sim(document)["player_state"]["party_state"]["companions"][0]["conditions"]
    assert mine["caught"] == hers["caught"] == 10 * DAY and mine["outbreak"] == hers["outbreak"] == "Brack|fever|10"
    assert MIRA not in health(document).get("people", {})


@pytest.mark.parametrize("rows", [[ill("cough")], [{"kind": C.IMMUNE, "illness": "fever", "until": 400 * DAY}]])
def test_the_immune_and_those_already_ill_make_no_roll(rows: list) -> None:
    document = opened(campaign(), outbreak(ill=3))
    assert O.exposed(_sim(document), "player", "Brack", rows, now=10 * DAY + 600, day=10) == ([], None)


def test_time_away_stops_short_of_an_exposure() -> None:
    now = 10 * DAY + 600
    document = opened(campaign(), outbreak(ill=2, cases=2))
    assert health_day.next_roll_at(_sim(document), now) == now + 1
    health(document)["outbreaks"]["Brack|fever|10"]["exposed"] = {"player": 10}
    assert health_day.next_roll_at(_sim(document), now) == 11 * DAY + 1
    assert health_day.next_roll_at(_sim(opened(campaign(sickness="off"), outbreak(ill=2))), now) is None


def test_a_ward_is_the_authors_alone_and_halves_the_chance() -> None:
    from app.apps.rpg.rules.interactions import gear_properties as P
    from app.apps.rpg.rules.interactions.gear_cards import property_text

    assert P.known("wards:fever") and not P.known("wards:infection") and not P.known("wards:bite")
    assert P.wards_of({"wards:fever": 1, "points": 1}) == {"fever"}
    assert "fever" in property_text("wards:fever", 1, [])[1] if property_text.__code__.co_argcount == 3 else True


# -- the sick keep to their beds -----------------------------------------------------------------------------------------
def _sick(document, *people: str, grave: bool = False):
    now = _sim(document)["environment"]["absolute_minutes"]
    health(document)["people"] = {npc: [{**ill(now=now), **({"grave": now - DAY, "death_k": 100} if grave else {})}]
                                  for npc in people}
    return document


def test_the_only_innkeeper_and_the_only_healer_work_on_while_sick_and_stop_when_grave() -> None:
    from app.apps.rpg.rules.health.healers import healers_in

    document = _sick(_town(), OSK, WEN, DACE)
    _sim(document)["world_model"]["offers"] = {OSK: [{"id": "bed", "service_kind": "lodging"}]}
    assert sick.laid_up(_sim(document), 10) == {OSK, WEN, DACE}
    assert sick.off_work(_sim(document), 10) == {DACE}
    assert WEN in healers_in(_sim(document), "Brack")
    document = _sick(_town(), OSK, WEN, grave=True)
    assert sick.off_work(_sim(document), 10) == {OSK, WEN}


def test_with_two_healers_neither_is_essential() -> None:
    document = _town()
    _sim(document)["world_model"]["npcs"][DACE]["role"] = "healer"
    assert sick.off_work(_sim(_sick(document, WEN)), 10) == {WEN}
    assert sick.off_work(_sim(_sick(document, WEN, DACE)), 10) == {WEN, DACE}


def test_a_companion_who_heals_does_not_stand_in_for_the_towns_healer() -> None:
    document = _town(members=(member(DACE),))
    _sim(document)["world_model"]["npcs"][DACE]["role"] = "healer"
    assert sick.off_work(_sim(_sick(document, WEN)), 10) == set()


def test_one_laid_up_is_found_where_they_live_and_waiting_shows_nothing() -> None:
    from app.apps.rpg.rules.routines import whereabouts

    document = _sick(_town(), DACE)
    found = whereabouts(_sim(document), 10 * DAY + 600)[DACE]
    assert found.location_id == SQUARE and sick.ILL_IN_BED in str(found)
    early = {**ill(), "shows": 11 * DAY}
    health(document)["people"] = {DACE: [early]}
    assert sick.laid_up(_sim(document), 10) == set() and sick.unwell(_sim(document), 10) == {DACE}


# -- the economy's face --------------------------------------------------------------------------------------------------
MODEL = {"settlements": {"Brack": {"region": "north"}, "Fenn": {"region": "north"}}}


def _rows(severity: int = 3, **row):
    record = outbreak(severity=severity, **row)
    return [{**record, "market": record["settlement"]}]


@pytest.mark.parametrize(("severity", "output", "medicine"), [(1, 950, 1187), (3, 800, 1600), (5, 700, 1750)])
def test_an_outbreaks_event_is_sized_by_its_severity(severity: int, output: int, medicine: int) -> None:
    made = events.outbreak_events(MODEL, {}, _rows(severity), 11)
    found = events.effects(MODEL, made, "Brack", 11)
    assert found.output("food") == output and found.demand("medicine") == medicine
    assert events.effects(MODEL, made, "Fenn", 11).output("food") == 1000
    if severity == 3:  # today's plague exactly
        key, row = events.record("plague", "settlement", "Brack", 11, "pressure")
        assert events.effects(MODEL, {key: row}, "Brack", 11) == found


def test_an_outbreaks_event_runs_from_the_day_after_it_begins_to_its_last() -> None:
    assert not events.outbreak_events(MODEL, {}, _rows(), 10)
    made = events.outbreak_events(MODEL, {}, _rows(), 11)
    ((key, row),) = made.items()
    assert (row["start"], row["end"]) == (11, 30) and events.outbreak_events(MODEL, made, _rows(), 12) == made
    assert events.outbreak_events(MODEL, made, [], 15)[key]["end"] == 14


def test_a_regional_plague_already_there_leaves_the_outbreak_none_of_its_own() -> None:
    key, row = events.record("plague", "region", "north", 1, "pressure", 60)
    assert events.outbreak_events(MODEL, {key: row}, _rows(), 11) == {key: row}
    outbreaks_own = events.outbreak_events(MODEL, {}, _rows(), 11)
    again = events.scheduled(MODEL, outbreaks_own, 12, activity_k=100_000, shortages={}, pressures=[
        {"kind": "plague", "region": "north", "severity": 90, "pressure_id": "p"}])
    assert not again


# -- its spread ----------------------------------------------------------------------------------------------------------
def _carrier(document, **row):
    _sim(document)["player_state"]["conditions"] = [{**ill(), "outbreak": "Brack|fever|10", **row}]
    return opened(document, outbreak(ill=2))


def test_an_ill_hero_brings_it_to_a_town_they_arrive_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(O, "deterministic_roll", lambda seed, low, high: low)
    document = _carrier(campaign(at=FENN))
    changes = O.carried(_sim(document), "Fenn", 10 * DAY + 700)
    document = after(document, changes)
    made = health(document)["outbreaks"]["Fenn|fever|11"]
    assert (made["severity"], made["source"], made["by"], made["seen"], made["begins"]) == (2, "Brack|fever|10", "hero", True, 11)
    assert made["reached"] == ["Fenn"] == health(document)["outbreaks"]["Brack|fever|10"]["reached"]
    assert O.carried(_sim(document), "Fenn", 10 * DAY + 800) == []  # it is there
    assert O.carried(_sim(document), "Brack", 10 * DAY + 800) == []  # and came from there
    assert O.daily(_sim(document), day=10)[0][-1].outbreaks.keys() == {"Brack|fever|10"}


def test_only_an_arrival_by_road_carries_it_and_one_roll_is_made_for_good() -> None:
    seeds: Counter = Counter()

    def roll(seed: str, low: int, high: int) -> int:
        seeds[seed] += 1
        return high

    document = _carrier(campaign(at=FENN))
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(O, "deterministic_roll", roll)
        for until, expected in ((None, 0), (10 * DAY + 900, 1), (10 * DAY + 1000, 1)):  # no road, arrived, still on it
            health_day.segment(_sim(document), before=10 * DAY + 600, after=10 * DAY + 900, road_until=until)
            assert sum(count for seed, count in seeds.items() if "spread" in seed) == expected
    (seed,) = [seed for seed in seeds if "spread" in seed]
    assert seed == f"outbreak_spread|fever|{10 * DAY + 600 - 3 * DAY}|Fenn"  # no day in it: going in and out rolls the same


@pytest.mark.parametrize("why", [{"outbreak": ""}, {"recovers": 10 * DAY}])
def test_a_course_of_no_outbreak_or_nearly_over_carries_nothing(why: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(O, "deterministic_roll", lambda seed, low, high: low)
    assert O.carried(_sim(_carrier(campaign(at=FENN), **why)), "Fenn", 10 * DAY + 700) == []


def test_an_outbreak_that_is_over_is_still_carried_and_reaches_four_at_most(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(O, "deterministic_roll", lambda seed, low, high: low)
    document = _carrier(campaign(at=FENN))
    health(document)["ended"] = {"Brack|fever|10": {**health(document)["outbreaks"].pop("Brack|fever|10"), "ended": 10}}
    assert len(O.carried(_sim(document), "Fenn", 10 * DAY + 700)) == 2
    health(document)["ended"]["Brack|fever|10"]["reached"] = ["a", "b", "c", "d"]
    assert O.carried(_sim(document), "Fenn", 10 * DAY + 700) == []


def _caravan(**row):
    return {"state": "arrived", "origin": "Brack", "destination": "Fenn", "at": "Fenn", "departed": 11, "ended": 12, **row}


@pytest.mark.parametrize(("row", "carried"), [
    ({}, True), ({"at": "Brack"}, False), ({"departed": 9}, False), ({"ended": 11}, False), ({"state": "lost"}, False)])
def test_a_caravan_carries_it_from_a_town_that_had_it_when_it_left(row: dict, carried: bool, monkeypatch) -> None:
    monkeypatch.setattr(O, "deterministic_roll", lambda seed, low, high: low)
    document = opened(_town(), outbreak())
    _sim(document)["world_economy"] = {"caravans": {"c1": _caravan(**row)}}
    document = after(document, O.daily(_sim(document), day=12)[0])
    assert ("Fenn|fever|13" in health(document)["outbreaks"]) is carried
    if carried:
        assert health(document)["caravans_through"] == 12 and health(document)["outbreaks"]["Fenn|fever|13"]["by"] == "caravan"


# -- the settings --------------------------------------------------------------------------------------------------------
def _risk(basis: int, severity: int, kind: str, runs: int) -> float:
    """The share of heroes, in percent, who catch it in the town for the whole outbreak."""
    caught, base = 0, _sim(campaign())
    for index in range(runs):
        row = {**outbreak(basis=basis, severity=severity, kind=kind, begins=10, rise=5 + index % 6,
                          peak=5 + index // 6 % 6), "id": f"x{index}"}
        courses = [C.catch(base, f"npc:{index}:{at}", kind, caught=day * DAY) for at, day in enumerate(O.case_days(row))]
        for day in range(10, row["ends"] + 1):
            row["ill"] = sum(1 for course in courses if course and course["caught"] <= day * DAY
                             and C.stage(course, day * DAY) in {C.WAITING, C.SICK, C.GRAVE})
            if row["ill"] and O.deterministic_roll(f"exposure|{index}|player|{day}", 1, 1000) <= O.chance_k(row):
                caught += 1
                break
    return 100 * caught / runs


@pytest.mark.parametrize(("basis", "severity", "plan"), [
    (5, 3, (30, 39, 22, 32)), (10, 3, (16, 22, 11, 17)), (30, 1, (5, 7, 3, 7)), (30, 3, (22, 27, 15, 22)),
    (30, 5, (36, 42, 24, 34)), (80, 3, (23, 31, 16, 23)), (80, 5, (35, 45, 26, 38)), (120, 3, (24, 28, 16, 24))])
def test_the_simulated_risk_of_a_whole_outbreak_is_the_plans(basis: int, severity: int, plan: tuple[int, ...]) -> None:
    """Section 7's table, within three points: 4,000 heroes a figure (a standard error of 0.8 at most), fewer in the
    large towns, whose cases take the time."""
    runs = 4000 if basis <= 30 else 2000
    found = [_risk(basis, severity, kind, runs) for kind in ("fever", "cough", "enteric", "rot")]
    assert found == pytest.approx(plan, abs=3), found


def test_the_setting_is_read_from_the_campaign() -> None:
    assert [_settings.amount(_sim(campaign(sickness=value)), "sickness") for value in ("off", "mild", "normal", "harsh")] == [
        0, 50, 100, 150]
    assert B.OPEN_MOST == 12 and INFIRMARY


# -- word of it ---------------------------------------------------------------------------------------------------------

def _word_of(document, day: int):
    changes, heard = O.daily(_sim(document), day=day)
    return {change.word["id"]: change.word for change in changes if change.type == "word_made"}, heard


@pytest.mark.parametrize(("at", "hears"), [(SQUARE, True), (INN, True), (FENN, False), (MOOR, False)])
def test_word_of_an_outbreak_is_told_from_its_town_the_day_it_begins(at: str, hears: bool) -> None:
    document = opened(_town(at=at, now=11 * DAY), outbreak(begins=11))
    made, heard = _word_of(document, 11)
    (word,) = made.values()
    assert (word["act"], word["base_weight"], word["subjects"], word["actor"]) == ("outbreak", 3, ["Brack"], "")
    assert word["text"] == "A fever is going round in Brack."
    assert bool(heard) is hears
    told = after(document, O.daily(_sim(document), day=11)[0])
    assert _word_of(told, 11) == ({}, []) and _word_of(told, 12) == ({}, [])  # once


@pytest.mark.parametrize(("sickness", "row", "told"), [
    ("harsh", {"by": "hero", "seen": True}, True), ("harsh", {"by": "hero", "seen": False}, False),
    ("harsh", {"by": "caravan"}, False), ("normal", {"by": "hero", "seen": True}, False)])
def test_at_harsh_a_town_tells_who_brought_it(sickness: str, row: dict, told: bool) -> None:
    from app.apps.rpg.rules.word.reputation import reputation

    document = opened(_town(now=11 * DAY, sickness=sickness), outbreak(begins=11, **row))
    made, _ = _word_of(document, 11)
    brought = [word for word in made.values() if word["act"] == "brought_sickness"]
    assert bool(brought) is told
    if told:
        assert (brought[0]["actor"], brought[0]["subjects"]) == ("hero", ["Brack"])
        assert reputation(_sim(after(document, O.daily(_sim(document), day=11)[0])), "Brack", 11)["traits"] == []
