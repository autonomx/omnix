"""Floods and wildfires: where one can begin, its course, one look ahead for a whole turn, and what the hero comes to know
of it (docs/rpg/design/living-nature.md, 4.1, 4.2, 4.4, 7; scenarios 6, 12, 13 and 25)."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, nature_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows
from app.apps.rpg.genesis.worlds.nature_checks import uses_nature, water_findings
from app.apps.rpg.genesis.worlds.published_places import _road_weather
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.nature import course, known, land
from app.apps.rpg.rules.nature.claims import claimed, facts, telling
from app.apps.rpg.rules.nature.course import DAY, HEIGHT, SIGN, Ahead
from app.apps.rpg.rules.nature.day import daily
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE
from tests.unit.rpg.test_enemy_habitats import _place, _sim
from tests.unit.rpg.test_nature_ranges import _on

SPRING_DAY, SUMMER_DAY = 70, 140
PLACES = {"loc:ford": ("The Ford", "water"), "loc:reach": ("Long Reach", "water"), "loc:mere": ("Grey Mere", "swamp"),
          "loc:heath": ("Dry Heath", "hills"), "loc:copse": ("Ash Copse", "forest")}
ROADS = [("loc:town", "loc:ford"), ("loc:ford", "loc:reach"), ("loc:reach", "loc:mere"), ("loc:ford", "loc:meadow"),
         ("loc:wood", "loc:heath"), ("loc:heath", "loc:copse"), ("loc:wood", "loc:town"), ("loc:meadow", "loc:waste")]


def _country(day: int = SPRING_DAY, *, here: str = "loc:wood", setting: str = "often", seed: int = 7) -> dict[str, Any]:
    document = _on(day, here=here)
    sim = _sim(document)
    for place, (name, terrain) in PLACES.items():
        sim["world_model"]["locations"][place] = {**_place(name, "region:vale", kind="site", site="landmark",
                                                           setting="plain", terrain="temperate"), "habitat_terrain": terrain}
    sim["world_model"]["routes"] = [{"id": f"route:{a[4:]}-{b[4:]}", "from": a, "to": b, "travel_time": {"amount": 1, "unit": "hour"}}
                                    for a, b in ROADS]
    sim["rng_seed"] = seed
    sim["environment"]["weather_since"] = 0
    sim["campaign_rules"] = {"settings": {"floods_and_wildfires": setting}}
    return document


def _skies(monkeypatch, *, rain: int = 0, conditions: tuple[str, ...] = ()) -> None:
    """Every sky the same: ``rain`` minutes of each hour catchable, and the named conditions somewhere in any window."""
    monkeypatch.setattr(weather, "rain_minutes", lambda _s, _r, first, last: (last - first) * rain // 60)
    monkeypatch.setattr(weather, "fronts", lambda _s, _r, first, last: [
        {"start": first, "end": last, "condition": condition, "intensity": "moderate"} for condition in conditions or ("clear",)])


def _began(document: dict[str, Any], days: int) -> list[dict[str, Any]]:
    return Ahead(document).new((weather.now(_sim(document)) // DAY + days) * DAY)


def _with(document: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    return reduce(document, [c.NatureEventBegan(event=event)])[0]


def _at(document: dict[str, Any], minute: int, here: str = "") -> dict[str, Any]:
    after = copy.deepcopy(document)
    sim = _sim(after)
    sim["environment"]["absolute_minutes"] = minute
    if here:
        sim["location_id"] = sim["player_state"]["location_id"] = here
    return after


def _flood(document: dict[str, Any], day: int = SPRING_DAY + 1, kind: str = FLOOD) -> dict[str, Any]:
    event = course.worked_out(_sim(document), kind, "region:vale", day, source="season", burnt={})
    assert event is not None
    return event


# -- where one can begin --------------------------------------------------------------------------------------------------
def test_only_open_country_floods_or_burns() -> None:
    sim = _sim(_country())
    assert land.ground(sim, FLOOD, "region:vale") == ["loc:ford", "loc:mere", "loc:reach"]
    assert land.ground(sim, WILDFIRE, "region:vale") == ["loc:copse", "loc:heath", "loc:meadow", "loc:wood"]
    assert land.ground(sim, FLOOD, "region:marsh") == ["loc:fen"]


@pytest.mark.parametrize("marked", [
    {"site_id": "loc:tomb"}, {"land": {"kind": "building", "settlement": "loc:town"}}, {"habitat_terrain": "underground"},
    {"environment": {"exposure": "indoor"}}, {"environment": {"controlled": True}}, {"floods": False}])
def test_nothing_with_a_roof_or_a_no_from_its_author_floods(marked) -> None:
    sim = _sim(_country())
    sim["world_model"]["locations"]["loc:ford"].update(marked)
    assert not land.flood_ground(sim, "loc:ford")


def test_the_author_marks_a_quay_in_a_town_and_an_openings_inside_never_counts() -> None:
    sim = _sim(_country())
    places = sim["world_model"]["locations"]
    places["loc:quay"] = {**_place("The Quay", "region:vale", kind="site", site="storehouse", setting="river",
                                   settlement="loc:town"), "services": ["shop_goods"]}
    assert not land.flood_ground(sim, "loc:quay")
    places["loc:quay"]["floods"] = True
    assert land.flood_ground(sim, "loc:quay") and not land.fire_ground(sim, "loc:quay")
    places["loc:heath:interior"] = {**places["loc:heath"]}
    assert not land.fire_ground(sim, "loc:heath:interior")


def test_a_lane_of_one_settlement_is_no_country_road() -> None:
    sim = _sim(_country())
    sim["world_model"]["locations"]["loc:square"] = _place("Square", "region:vale", kind="district", settlement="loc:town")
    assert not land.country_road(sim, {"id": "r", "from": "loc:town", "to": "loc:square"})
    assert not land.country_road(sim, {"id": "r", "from": "loc:wood", "to": "loc:cave"})  # one end underground
    assert not land.country_road(sim, {"id": "r", "from": "loc:town", "to": "loc:ford", "ways": ["water"]})
    assert land.country_road(sim, {"id": "r", "from": "loc:town", "to": "loc:ford"})


# -- when -----------------------------------------------------------------------------------------------------------------
def test_rain_brings_floods_and_dry_weeks_of_summer_fires(monkeypatch) -> None:
    _skies(monkeypatch, rain=30)
    assert {event["kind"] for event in _began(_country(), 40)} == {FLOOD}
    _skies(monkeypatch)
    assert {event["kind"] for event in _began(_country(SUMMER_DAY), 40)} == {WILDFIRE}
    assert _began(_country(SPRING_DAY), 40) == []  # dry, and not the season for it


def test_the_chance_grows_with_the_rain_and_a_thaw_brings_water_too(monkeypatch) -> None:
    sim, minute = _sim(_country()), SPRING_DAY * DAY
    for rain, chance in ((0, 0), (19, 0), (20, 60), (30, 100), (60, 200)):  # of each hour of the three days before
        _skies(monkeypatch, rain=rain)
        assert course.flood_chance(sim, "region:vale", minute) == chance, rain
    _skies(monkeypatch, rain=5, conditions=("snow",))
    assert course.flood_chance(_sim(_country(20)), "region:vale", 20 * DAY) == course.FLOOD_K
    assert course.flood_chance(sim, "region:vale", minute) == 0  # snow and little rain, past the thaw


def test_a_campaigns_first_week_has_no_wildfire_and_wind_doubles_the_chance(monkeypatch) -> None:
    _skies(monkeypatch)
    sim = _sim(_country(SUMMER_DAY))
    assert course.fire_chance(sim, "region:vale", SUMMER_DAY * DAY) == course.FIRE_K
    _skies(monkeypatch, conditions=("windy",))
    assert course.fire_chance(sim, "region:vale", SUMMER_DAY * DAY) == 2 * course.FIRE_K
    sim["environment"]["weather_since"] = (SUMMER_DAY - 6) * DAY
    assert course.fire_chance(sim, "region:vale", SUMMER_DAY * DAY) == 0


def test_the_setting_off_means_none_and_other_regions_never_roll(monkeypatch) -> None:
    _skies(monkeypatch, rain=30)
    assert _began(_country(setting="off"), 200) == []
    assert {event["region_id"] for event in _began(_country(), 200)} == {"region:vale"}  # the marsh is no road away
    assert _began(_country(here="loc:canopy"), 200) == []


def test_a_region_rests_after_one_and_the_world_has_two_at_most(monkeypatch) -> None:
    _skies(monkeypatch, rain=30)
    events = _began(_country(), 300)
    assert len(events) > 2
    for one, two in zip(events, events[1:], strict=False):
        assert two["day"] * DAY >= one["ends"] + course.QUIET_DAYS * DAY
    held = [{"region_id": f"region:{n}", "ends": 50 * DAY} for n in range(2)]
    assert not course.has_room(held, "region:vale", 49 * DAY) and course.has_room(held, "region:vale", 50 * DAY)


# -- the course -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", [FLOOD, WILDFIRE])
def test_the_whole_course_is_worked_out_as_it_begins(monkeypatch, kind) -> None:
    _skies(monkeypatch)
    for seed in range(40):
        document = _country(seed=seed)
        event = _flood(document, kind=kind)
        first, last = course.HEIGHT_DAYS[kind]
        assert event["high_from"] - event["sign_from"] == DAY and event["sign_from"] % DAY // 60 in range(6, 21)
        assert first * DAY <= event["after_from"] - event["high_from"] <= last * DAY
        assert event["ends"] - event["after_from"] == course.AFTER_DAYS[kind] * DAY
        taken = [row["place_id"] for row in event["taken"]]
        assert taken[0] == event["origin"] and len(set(taken)) == len(taken) <= course.TAKEN_MOST
        assert all(event["high_from"] <= row["from"] < event["after_from"] for row in event["taken"])
        assert all(land.takes(_sim(document), kind, place) for place in taken)
        roads = [road for row in event["taken"] for road in row["roads"]]
        assert len(set(roads)) == len(roads)
        for row in event["taken"]:  # half its roads, rounded up, those closed from the other end among them
            here = {route["id"] for route in land.country_roads(_sim(document), row["place_id"])}
            assert len(here & set(roads)) >= (len(here) + 1) // 2
        assert event == _flood(document, kind=kind)
        nature_book.apply({}, c.NatureEventBegan(event=event))


def test_the_authors_road_closes_first_and_the_water_runs_where_the_author_says(monkeypatch) -> None:
    _skies(monkeypatch)
    spread = set()
    for seed in range(60):
        document = _country(seed=seed)
        world = _sim(document)["world_model"]
        next(route for route in world["routes"] if route["id"] == "route:ford-meadow")["floods"] = True
        world["locations"]["loc:ford"]["downstream"] = "loc:mere"  # no road joins them
        event = _flood(document)
        for row in event["taken"]:
            if row["place_id"] == "loc:ford":
                assert "route:ford-meadow" in row["roads"]
        if event["origin"] == "loc:ford" and len(event["taken"]) > 1:
            spread.add(event["taken"][1]["place_id"])
    assert spread == {"loc:mere"}


def test_heavy_rain_puts_a_fire_out_though_not_on_its_first_day(monkeypatch) -> None:
    _skies(monkeypatch, rain=60, conditions=("rain",))
    event = _flood(_country(), kind=WILDFIRE)
    assert event["after_from"] - event["high_from"] == DAY and len(event["taken"]) == 1


def test_burnt_ground_doesnt_burn_again_for_two_months(monkeypatch) -> None:
    _skies(monkeypatch)
    sim, dry = _sim(_country(SUMMER_DAY)), ("loc:copse", "loc:heath", "loc:meadow", "loc:wood")
    burnt = dict.fromkeys(dry, SUMMER_DAY)
    early = course.worked_out(sim, WILDFIRE, "region:vale", SUMMER_DAY + 59, source="season", burnt=burnt)
    assert early is None
    assert course.worked_out(sim, WILDFIRE, "region:vale", SUMMER_DAY + 60, source="season", burnt=burnt)


# -- one look ahead for the whole turn ------------------------------------------------------------------------------------
def _lived(document: dict[str, Any], days: int, step: int) -> dict[str, Any]:
    """The days turned over in turns of ``step`` days each, every turn with a look ahead of its own."""
    first = weather.now(_sim(document)) // DAY
    for begins in range(first, first + days, step):
        ahead = Ahead(document)
        for day in range(begins + 1, begins + step + 1):
            document = _at(document, day * DAY)
            document = reduce(document, daily(_sim(document), day=day, ahead=ahead)[0])[0]
    return document


def test_a_turn_of_ten_days_finds_what_ten_turns_of_one_do(monkeypatch) -> None:
    _skies(monkeypatch, rain=30)
    for seed in (3, 7, 11):
        one, ten = (_sim(_lived(_country(seed=seed), 60, step))["nature"] for step in (1, 10))
        assert one == ten and one[nature_book.EVENTS]


def test_everyone_in_the_turn_gets_the_same_rows_however_they_ask(monkeypatch) -> None:
    _skies(monkeypatch, rain=30)
    document = _country()
    whole, stepped = Ahead(document), Ahead(document)
    for day in range(SPRING_DAY, SPRING_DAY + 41):
        stepped.until(day * DAY)
    end = (SPRING_DAY + 40) * DAY
    assert whole.until(end) == stepped.until(end) and whole.until(end)
    assert whole.new(SPRING_DAY * DAY) == []  # an earlier minute asked for later still says only what had begun


def test_the_days_part_keeps_marks_and_forgets(monkeypatch) -> None:
    _skies(monkeypatch)
    document = _country(SUMMER_DAY)
    event = _flood(document, SUMMER_DAY + 1, WILDFIRE)
    document = _with(document, event)
    ended, quiet = -(-event["ends"] // DAY), -(-event["ends"] // DAY) + course.QUIET_DAYS
    nothing = Ahead(_country(SUMMER_DAY, setting="off"))
    assert daily(_sim(document), day=ended - 1, ahead=nothing)[0] == []
    (mark,), _ = daily(_sim(document), day=ended, ahead=nothing)
    assert mark.places == tuple(row["place_id"] for row in event["taken"]) and mark.day == event["ends"] // DAY
    document = reduce(document, [mark])[0]
    assert daily(_sim(document), day=ended + 1, ahead=nothing)[0] == []
    assert daily(_sim(document), day=quiet, ahead=nothing)[0] == [c.NatureEventForgotten(event_id=event["id"])]


# -- the book -------------------------------------------------------------------------------------------------------------
def test_the_book_refuses_what_is_no_course(monkeypatch) -> None:
    _skies(monkeypatch)
    event = _flood(_country())
    for wrong in ({"after_from": event["ends"] + 1}, {"taken": []}, {"origin": "loc:mere", "taken": [{"place_id": "loc:x"}]},
                  {"source": ""}, {"ends": None}):
        with pytest.raises(nature_book.NatureRefused):
            nature_book.apply({}, c.NatureEventBegan(event={**event, **wrong}))
    part = nature_book.apply({}, c.NatureEventBegan(event=event))
    for change in (c.NatureEventBegan(event=event), c.NatureEventKnown(event_id="x", known={"stage": SIGN, "minute": 1}),
                   c.NatureEventKnown(event_id=event["id"], known={"stage": "soon", "minute": 1}),
                   c.NatureEventForgotten(event_id="x")):
        with pytest.raises(nature_book.NatureRefused):
            nature_book.apply(part, change)


# -- what the hero knows --------------------------------------------------------------------------------------------------
def _seen(document: dict[str, Any], minute: int, here: str) -> tuple[dict[str, Any], list[str]]:
    after = _at(document, minute, here)
    changes, lines = known.seen(_sim(document), _sim(after))
    return reduce(after, changes)[0], lines


def test_the_sign_is_seen_in_the_region_the_height_only_where_it_is(monkeypatch) -> None:
    _skies(monkeypatch)
    document = _country()
    event = _flood(document)
    document = _with(document, event)
    _sim(document)["visited_locations"] = [event["origin"]]
    far, lines = _seen(document, event["sign_from"], "loc:waste")
    assert lines == [] and known.believed(_sim(far)) == []
    document, (line,) = _seen(document, event["sign_from"], "loc:wood")
    name = PLACES[event["origin"]][0]
    assert line.lower() == f"the water is rising at {name}.".lower()
    assert _seen(document, event["sign_from"] + 60, "loc:wood")[1] == []  # once
    later, lines = _seen(document, event["high_from"] + 60, "loc:wood")
    assert lines == [] and known.believed(_sim(later))[0].stage == SIGN  # they haven't been to look
    there, (line,) = _seen(document, event["high_from"] + 60, event["origin"])
    assert "high water" in line and known.believed(_sim(there))[0].places[event["origin"]] == HEIGHT
    gone, (line,) = _seen(there, event["ends"], event["origin"])
    assert "gone" in line and known.believed(_sim(gone)) == []


def test_what_was_seen_is_believed_no_longer_than_it_could_last(monkeypatch) -> None:
    _skies(monkeypatch)
    document = _country()
    event = _flood(document)
    at = event["high_from"] + 60
    document, _ = _seen(_with(document, event), at, event["origin"])
    lasts = course.HEIGHT_DAYS[FLOOD][1] * DAY
    assert known.believed(_sim(document), at + lasts - 1) and not known.believed(_sim(document), at + lasts)


def test_a_sign_that_came_and_went_in_a_long_turn_is_told_all_the_same(monkeypatch) -> None:
    _skies(monkeypatch)
    document = _country()
    event = _flood(document)
    after, (line,) = _seen(_with(document, event), event["high_from"] + 60, "loc:wood")
    assert line.startswith("Meanwhile the water has begun to rise") and known.believed(_sim(after))[0].stage == SIGN


def test_the_narrator_hears_what_the_hero_knows_and_no_more(monkeypatch) -> None:
    _skies(monkeypatch)
    document = _with(_country(), event := _flood(_country()))
    assert telling(_sim(_at(document, event["high_from"]))) == []
    there, _ = _seen(document, event["high_from"] + 60, event["origin"])
    (told,) = telling(_sim(there))
    assert "high water" in told and not any(word in told for word in ("day", "until", "will"))
    assert facts(_sim(there)) == {FLOOD: True, WILDFIRE: False}
    assert facts(_sim(document)) == {FLOOD: False, WILDFIRE: False}


@pytest.mark.parametrize(("text", "wrong"), [
    ("The river has burst its banks.", ["a flood"]), ("The lower road is under water.", ["a flood"]),
    ("A wildfire eats the ridge.", ["a wildfire"]), ("The woods are on fire.", ["a wildfire"]),
    ("A flood of light fills the hall.", []), ("The fire in the hearth burns low.", []),
    ("If the river bursts its banks, we go.", []), ("The river runs quietly by.", [])])
def test_a_flood_nobody_knows_of_is_a_false_claim(text, wrong) -> None:
    unknown = {FLOOD: False, WILDFIRE: False}
    assert claimed(text, unknown) == wrong
    assert claimed(text, {FLOOD: True, WILDFIRE: True}) == []


# -- what a world may say -------------------------------------------------------------------------------------------------
def test_a_worlds_words_about_water_are_checked() -> None:
    rows = [{"id": "a", "floods": True, "downstream": "b"}, {"id": "b", "downstream": "a"}, {"id": "c", "floods": "yes"},
            {"id": "d", "downstream": "z"}]
    assert set(water_findings(rows, [{"id": "r", "floods": "often"}])) == {
        "place_downstream_runs_round:locations:a", "place_downstream_runs_round:locations:b",
        "place_floods_is_yes_or_no:locations:c", "place_downstream_unknown:locations:d:z", "road_floods_is_yes_or_no:routes:r"}
    assert water_findings([{"id": "a", "floods": True, "downstream": "b"}, {"id": "b", "floods": False}],
                          [{"id": "r", "floods": True}]) == []


def test_an_authors_word_reaches_the_worlds_rows() -> None:
    entities = [{"id": "loc:a", "kind": "location", "name": "A", "floods": False, "downstream": "loc:b"},
                {"id": "loc:b", "kind": "location", "name": "B", "floods": True}]
    one, two = lore_location_rows({"entities": entities}, {})
    assert one["floods"] is False and one["downstream"] == "loc:b" and two["floods"] is True
    assert _road_weather({"floods": True}) == {"floods": True} and _road_weather({"floods": "yes"}) == {}
    assert not uses_nature({"locations": [{"id": "loc:a"}]}) and uses_nature({"routes": [{"id": "r", "floods": True}]})
    assert all(uses_nature({"locations": [{"id": "loc:a", **row}]}) for row in ({"floods": False}, {"downstream": "loc:b"}))
