"""What a flood or a fire leaves behind: burnt ground, and word of it (docs/rpg/design/living-nature.md, 4.3, 4.4)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import hero_knowledge, survival
from app.apps.rpg.rules.crafts import stands
from app.apps.rpg.rules.nature import burnt, known, news
from app.apps.rpg.rules.word import records as words, travel
from app.apps.rpg.foundation.state import word_book as word_state
from app.apps.rpg.world.environment_snapshot import weather_doing
from app.apps.rpg.world.nature_map import on_the_map
from app.apps.rpg.rules import weather
from src.tests.unit.rpg.nature_country import DAY, FORD_ROADS, HILL_ROADS, HOUR, NOON, country, flood, with_flood

LATE = NOON + 200 * DAY  # a day with room before it for a fire long out
TODAY = LATE // DAY


def _burnt(days_ago: int, place: str = "hill") -> dict[str, Any]:
    document, _ = reduce(country(here=place, minute=LATE), [c.GroundBurnt(day=TODAY - days_ago, places=(place,))])
    return document["simulation_state"]


def _target(simulation: dict[str, Any], how: str) -> int:
    told = survival.provision(simulation, how, turn_key="t", now=LATE)
    assert not told.refused, told.lines
    return int(told.rolls[0]["against"] if isinstance(told.rolls[0], dict) else told.rolls[0].against)


@pytest.mark.parametrize(("ago", "shift"), [(0, 2), (59, 2), (60, -2), (149, -2), (150, 0)])
def test_burnt_ground_is_poorer_then_richer(ago: int, shift: int) -> None:
    before = _target(country(here="hill", minute=LATE)["simulation_state"], "forage_food")
    assert _target(_burnt(ago), "forage_food") == before + shift
    assert burnt.forage(_burnt(ago), "hill", LATE) == shift
    assert burnt.forage(_burnt(ago), "farm", LATE) == 0  # its own ground alone


def test_what_grows_is_gathered_by_the_same_mark_and_stone_is_not(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(stands.BEARS, "plain", ("medicine", "stone", "timber"))

    def against(simulation: dict[str, Any], good: str) -> int:
        roll = stands.gather(simulation, good, turn_key="t", now=LATE)
        assert not roll.refused, roll.lines
        return int(roll.rolls[0]["against"] if isinstance(roll.rolls[0], dict) else roll.rolls[0].against)

    plain, scorched = country(here="hill", minute=LATE)["simulation_state"], _burnt(5)
    for good, shift in (("medicine", 2), ("timber", 2), ("stone", 0)):
        assert against(scorched, good) == against(plain, good) + shift, good


def test_the_page_says_why() -> None:
    simulation = _burnt(5)
    said = weather_doing(simulation, weather.here(simulation, "hill", LATE), "hill", LATE)
    assert "Foraging is harder (+2): this ground is burnt." in said
    grown = _burnt(100)
    assert any("new growth" in line for line in weather_doing(grown, weather.here(grown, "hill", LATE), "hill", LATE))


def test_ground_that_still_burns_is_poor() -> None:
    simulation = with_flood(country(here="hill", minute=LATE), flood(places=("hill",), kind="wildfire", closes=LATE - DAY, opens=LATE + DAY, ends=LATE + 3 * DAY))["simulation_state"]
    assert burnt.forage(simulation, "hill", LATE) == 2


# -- the map -----------------------------------------------------------------------------------------------------------
def test_the_map_draws_what_the_hero_knows_and_the_way_round() -> None:
    event = flood(*FORD_ROADS)
    assert on_the_map(with_flood(country(), event)["simulation_state"]) == {}  # nobody has told them
    drawn = on_the_map(with_flood(country(), event, FORD_ROADS[0], places=("ford",))["simulation_state"])
    assert drawn["places"]["ford"]["stage"] == "height" and "burnt" not in drawn
    (road,) = drawn["roads"]
    assert road["text"] == ("The road between Town and the Ford is under water. The way round is by the Hill.")
    # with the long way closed too, as far as they know, there is none
    both = on_the_map(with_flood(country(), flood(*FORD_ROADS, *HILL_ROADS), *FORD_ROADS, *HILL_ROADS)["simulation_state"])
    assert all(row["text"].endswith("You know no way round.") for row in both["roads"])


def test_burnt_ground_is_drawn_where_the_hero_knows_of_it() -> None:
    simulation = _burnt(5)
    assert list(on_the_map(simulation)["burnt"]) == ["hill"]
    elsewhere = country(here="town", minute=LATE)
    document, _ = reduce(elsewhere, [c.GroundBurnt(day=TODAY - 5, places=("hill",))])
    assert on_the_map(document["simulation_state"]) == {}
    fire = flood(places=("hill",), kind="wildfire", closes=LATE - 9 * DAY, opens=LATE - 6 * DAY, ends=LATE - 5 * DAY)
    knows = with_flood(document, fire, places=("hill",), minute=LATE - 8 * DAY)["simulation_state"]
    assert list(on_the_map(knows)["burnt"]) == ["hill"]


def test_the_map_names_no_place_the_hero_never_heard_of(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hero_knowledge, "known_entries", lambda _simulation: {"town"})  # heard of, never been to
    document = country(here="hill")
    simulation = document["simulation_state"]
    simulation["visited_locations"] = ["hill"]
    event = flood("ford~farm", "town~ford", places=("ford", "farm"))
    knows = with_flood(document, event, "ford~farm", "town~ford", places=("ford", "farm"))["simulation_state"]
    assert known.road_ends(knows, {"from": "ford", "to": "farm"}) == []
    assert known.road_ends(knows, {"from": "town", "to": "ford"}) == ["town"]
    assert on_the_map(knows) == {}
    text = " ".join(known.about(knows))
    assert "Ford" not in text and "Farm" not in text
    route = {"from": "ford", "to": "farm"}
    assert known.road_said(knows, "flood", "height", route) == "a road in these parts is under water"
    assert known.road_said(knows, "flood", "height", {"from": "town", "to": "ford"}) == "the road out of Town is under water"
    assert known.road_said(knows, "flood", "height", route, told=True) == "the road between the Ford and the Farm is under water"


def test_burnt_ground_stays_known_for_as_long_as_it_is_burnt() -> None:
    ended = LATE - 5 * DAY
    fire = flood(places=("hill",), kind="wildfire", closes=ended - 4 * DAY, opens=ended - DAY, ends=ended)
    document, _ = reduce(country(here="town", minute=LATE), [c.GroundBurnt(day=ended // DAY, places=("hill",))])
    document = with_flood(document, fire, places=("hill",), minute=LATE - 8 * DAY)
    changes, _ = known.seen(document["simulation_state"], document["simulation_state"])
    marked = [change for change in changes if change.type == "ground_burnt"]
    assert [(change.places, change.day, change.known) for change in marked] == [(("hill",), ended // DAY, True)]
    document, _ = reduce(document, [*marked, c.NatureEventForgotten(event_id=fire["id"])])  # off the record, still burnt
    simulation = document["simulation_state"]
    assert list(on_the_map(simulation)["burnt"]) == ["hill"]
    assert not [change for change in known.seen(simulation, simulation)[0] if change.type == "ground_burnt"]  # once
    again, _ = reduce(document, [c.GroundBurnt(day=TODAY, places=("hill",))])  # another fire, which nobody told them of
    assert on_the_map(again["simulation_state"]) == {}
    with pytest.raises(Exception, match="no fire burnt"):
        reduce(document, [c.GroundBurnt(day=TODAY, places=("farm",), known=True)])


def test_smoke_seen_over_a_place_doesnt_say_that_it_burnt() -> None:
    ended = LATE - 5 * DAY
    fire = flood(places=("hill",), kind="wildfire", closes=ended - 4 * DAY, opens=ended - DAY, ends=ended)
    row = {"stage": "sign", "minute": ended - 5 * DAY}
    document, _ = reduce(country(here="town", minute=LATE), [
        c.GroundBurnt(day=ended // DAY, places=("hill",)), c.NatureEventBegan(event=fire),
        c.NatureEventKnown(event_id=fire["id"], known={**row, "how": "saw", "places": {"hill": row}, "roads": {}})])
    simulation = document["simulation_state"]
    assert known.burnt_known(simulation, "town") == {} and on_the_map(simulation) == {}
    assert not [change for change in known.seen(simulation, simulation)[0] if change.type == "ground_burnt"]
    assert known.burnt_known(simulation, "hill") == {"hill": ended // DAY}  # who stands there sees it


# -- word --------------------------------------------------------------------------------------------------------------
WORD_DAY = NOON // DAY
HIGH = flood(*FORD_ROADS, closes=WORD_DAY * DAY - 6 * HOUR, opens=(WORD_DAY + 2) * DAY - 6 * HOUR, ends=(WORD_DAY + 5) * DAY - 6 * HOUR)


def _day(document: dict[str, Any], day: int) -> tuple[dict[str, Any], list[Any]]:
    changes, lines = news.daily(document["simulation_state"], day=day)
    assert not lines
    return reduce(document, changes)[0], changes


def test_the_height_and_its_end_are_told_once_each() -> None:
    document = with_flood(country(), HIGH)
    document, made = _day(document, WORD_DAY)
    row = made[0].word
    assert row["text"] == ("There is high water at the Ford, and the roads between the Ford and City and "
                           "between Town and the Ford are closed.")
    assert _day(document, WORD_DAY + 1)[1] == []
    document, made = _day(document, WORD_DAY + 2)
    assert made[0].word["text"] == "The water is going down at the Ford, and the roads are open again."
    assert _day(document, WORD_DAY + 3)[1] == [] and _day(document, WORD_DAY + 8)[1] == []


def test_word_goes_on_from_the_far_ends_and_round_the_water() -> None:
    document, made = _day(with_flood(country(), HIGH), WORD_DAY)
    reach = {item["origin"]: item["reach"] for item in made[0].word["transmissions"]}
    assert reach["town"]["town"] == WORD_DAY and reach["city"]["city"] == WORD_DAY
    # word of anything else takes the long way, for the ford is shut
    assert travel._minutes_from(document["simulation_state"], {"town"}, NOON)["city"] == 4 * HOUR
    assert travel._minutes_from(country()["simulation_state"], {"town"}, NOON)["city"] == 2 * HOUR


def _hear(document: dict[str, Any], what: str, day: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """The hero hears the word on ``day``: (the campaign before that turn, and after its changes)."""
    simulation = document["simulation_state"]
    row = word_state.word(simulation, news.word_id(HIGH["id"], what))
    changes, line = words.hear(simulation, row, settlement="town", day=day, how="overheard")
    assert line and changes
    after, _ = reduce(document, changes)
    after["simulation_state"]["environment"]["absolute_minutes"] = day * DAY + 12 * HOUR
    return simulation, after["simulation_state"]


def test_a_word_teaches_what_it_was_told_with() -> None:
    document, _ = _day(with_flood(country(), HIGH), WORD_DAY)
    before, after = _hear(document, "height", WORD_DAY)
    assert known.believed(before, NOON) == []
    (learned,), lines = known.seen(before, after)
    assert not lines and learned.known["how"] == "heard"
    held = known.belief({**HIGH, "known": learned.known}, NOON)
    assert held is not None and dict(held.roads) == dict.fromkeys(sorted(FORD_ROADS), "height") and dict(held.places) == {"ford": "height"}


def test_old_news_changes_nothing_and_a_late_end_ends_it() -> None:
    document, _ = _day(with_flood(country(), HIGH), WORD_DAY)
    before, after = _hear(document, "height", WORD_DAY + 6)  # a flood lasts five days at most
    assert known.seen(before, after) == ([], [])
    document, _ = _day(document, WORD_DAY + 2)
    before, after = _hear(document, "after", WORD_DAY + 2)
    (learned,), _ = known.seen(before, after)
    assert learned.known["stage"] == "after" and {row["stage"] for row in learned.known["roads"].values()} == {"after"}
    # what they know of its going down isn't undone by the older word
    knows, _ = reduce(document, [learned])
    before, after = _hear(knows, "height", WORD_DAY + 2)
    assert known.seen(before, after) == ([], [])
    before, after = _hear(document, "after", WORD_DAY + 7)
    (learned,), _ = known.seen(before, after)
    assert learned.known["stage"] == known.OVER
