"""Something to do about a flood or a wildfire, the game master's cards that need one, and its own proposal of one
(docs/rpg/design/living-nature.md, 4.5; scenarios 11 and 13)."""
from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.reduce_writer import ChangeRejected
from app.apps.rpg.narration.chatter_lines import check, read_reply
from app.apps.rpg.narration.game_master import direction_call
from app.apps.rpg.rules import wayside
from app.apps.rpg.rules.economy import events as economy
from app.apps.rpg.rules.nature import course, known, proposed, situations
from app.apps.rpg.rules.nature.course import DAY
from app.apps.rpg.rules.undertakings.view import HIDDEN
from src.tests.unit.rpg.nature_country import FORD_ROADS, NOON, country, flood, with_flood
from src.tests.unit.rpg.test_chatter_lines import PLAN, WORLD
from src.tests.unit.rpg.test_nature_events import SUMMER_DAY, _country, _skies

FORD = {"kind": "situation", "title": "A flooded ford", "told": "The ford runs high and brown.", "check": "climb",
        "try": "Wade across", "success": "You find your footing and cross.", "failure": "The current takes you.",
        "hazard": True, "strangers": []}


def _flooded(here: str = "ford", *, reached: tuple[tuple[str, int], ...] = (), kind: str = "flood",
             **more: Any) -> dict[str, Any]:
    event = {**flood(*FORD_ROADS, kind=kind, opens=NOON + 3 * DAY, **more),
             "reached": [{"settlement": place, "day": day} for place, day in reached]}
    document = country(here=here)
    document["simulation_state"]["campaign_rules"]["settings"] = {"floods_and_wildfires": "normal"}
    return with_flood(document, event)


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _event(document: dict[str, Any]) -> dict[str, Any]:
    return course.events_of(_sim(document))[0]


@pytest.fixture
def always(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(situations, "CHANCE_K", 1000)


def _only(monkeypatch: pytest.MonkeyPatch, does: str) -> None:
    monkeypatch.setattr(situations, "_CARDS", {kind: tuple(card for card in cards if card.does == does)
                                               for kind, cards in situations._CARDS.items()})


def _met(document: dict[str, Any]) -> dict[str, Any]:
    card = wayside.due(_sim(document), turn_key="2")
    assert card is not None and card["nature"]
    return reduce(document, wayside.open_encounter(_sim(document), card, turn_key="2")[0])[0]


def _tried(document: dict[str, Any], monkeypatch: pytest.MonkeyPatch, difficulty: str = "trivial") -> tuple[dict[str, Any], Any]:
    monkeypatch.setattr(wayside, "SITUATION_DIFFICULTY", difficulty)
    acted = wayside.act(_sim(document), "try", turn_key="5")
    return reduce(document, acted.changes)[0], acted


# -- what an event brings ------------------------------------------------------------------------------------------------
@pytest.mark.usefixtures("always")
def test_an_event_brings_two_at_most_one_a_place_and_never_two_alike() -> None:
    document = _met(_flooded("ford"))
    first = _event(document)["situations"]
    assert [row["place_id"] for row in first] == ["ford"]
    assert wayside.encounter_of(_sim(document))["nature"]["event_id"] == _event(document)["id"]
    assert wayside.due(_sim(document), turn_key="2") is None  # its encounter stands here
    again = copy.deepcopy(document)
    _sim(again)["wayside"].pop("encounter")
    assert situations.due(_sim(again)) is None  # one a place
    for here in ("farm", "town"):
        moved = copy.deepcopy(again)
        _sim(moved)["location_id"] = _sim(moved)["player_state"]["location_id"] = here
        card = situations.due(_sim(moved))
        assert card is not None and card["nature"]["does"] != first[0]["does"]
    second = _met(moved)
    _sim(second)["wayside"].pop("encounter")
    _sim(second)["location_id"] = _sim(second)["player_state"]["location_id"] = "farm"
    assert len(_event(second)["situations"]) == 2 and situations.due(_sim(second)) is None


@pytest.mark.usefixtures("always")
def test_nobody_met_in_one_is_a_child_to_look_at() -> None:
    young = {"boy", "girl", "child", "son", "daughter", "kid", "lad", "lass", "baby", "infant"}
    for card in (*situations._FLOOD_CARDS, *situations._FIRE_CARDS):
        for name, *_ in card.people:
            assert not young & set(name.casefold().replace("'s", "").split()), name


def test_only_near_it_in_its_time_and_where_the_setting_brings_situations() -> None:
    assert situations.due(_sim(_flooded("hill"))) is None  # two roads off
    assert situations.due(_sim(_flooded("ford", closes=NOON - 4 * DAY, ends=NOON + 5 * DAY))) is not None
    late = _flooded("ford")
    _sim(late)["environment"]["absolute_minutes"] = NOON + 4 * DAY  # the height is over
    assert situations.due(_sim(late)) is None
    off = _flooded("ford")
    _sim(off)["campaign_rules"]["settings"]["situation_encounters"] = "off"
    assert situations.due(_sim(off)) is None
    assert situations.due(_sim(country(here="ford"))) is None


@pytest.mark.usefixtures("always")
def test_whoever_meets_one_knows_of_the_event_and_the_report_never_carries_its_course() -> None:
    document = _flooded("town")
    assert known.known_of(_event(document))["stage"] == ""
    met = _met(document)
    assert known.known_of(_event(met))["stage"] == course.HEIGHT
    assert c.NatureEventChanged in HIDDEN


# -- what a success does (scenario 13) -----------------------------------------------------------------------------------
@pytest.mark.usefixtures("always")
def test_a_height_ended_sooner_drops_what_it_would_have_come_to_after(monkeypatch) -> None:
    _only(monkeypatch, situations.SOONER)
    day = NOON // DAY
    document = _met(_flooded("ford", reached=(("town", day + 1), ("city", day + 3))))
    before = _event(document)
    after, acted = _tried(document, monkeypatch)
    now = _event(after)
    assert now["after_from"] == before["after_from"] - DAY and now["ends"] == before["ends"] - DAY
    assert [row["settlement"] for row in now["reached"]] == ["town"]
    assert now["situations"] == before["situations"] and now["known"] == before["known"]
    assert acted.changes[-1].type == "encounter_ended"


def test_shortened_drops_the_places_still_to_be_taken_and_their_refuges() -> None:
    event = {**flood(*FORD_ROADS), "refuges": [{"creature": "wolf", "place_id": "farm", "to": "hill"}]}
    event["taken"].append({"place_id": "farm", "from": event["after_from"] - 60, "roads": []})
    short = situations.shortened(event)
    assert [row["place_id"] for row in short["taken"]] == ["ford"] and short["refuges"] == []


@pytest.mark.usefixtures("always")
def test_a_settlement_it_has_still_to_come_to_can_be_spared_and_one_it_came_to_cannot(monkeypatch) -> None:
    _only(monkeypatch, situations.SPARED)
    day = NOON // DAY
    assert situations.due(_sim(_flooded("ford", reached=(("city", day),)))) is None
    document = _flooded("ford", reached=(("city", day), ("town", day + 1)))
    card = situations.due(_sim(document))
    assert card is not None and "Town" in card["told"] and card["nature"]["settlement"] == "town"
    after, _ = _tried(_met(document), monkeypatch)
    assert [row.get("saved") for row in _event(after)["reached"]] == [None, 1]


@pytest.mark.usefixtures("always")
def test_somebody_brought_out_remembers_it_and_a_failure_costs_what_a_hazard_does(monkeypatch) -> None:
    from app.apps.rpg.rules import checks

    monkeypatch.setitem(checks.DIFFICULTIES, "beyond", 40)
    _only(monkeypatch, situations.BROUGHT)
    document = _met(_flooded("ford"))
    before = _event(document)
    after, acted = _tried(document, monkeypatch)
    assert any(change.type == "regard_changed" for change in acted.changes), [change.type for change in acted.changes]
    assert _event(after) == before
    _, failed = _tried(document, monkeypatch, "beyond")
    assert any(change.type == "hp_changed" for change in failed.changes)


@pytest.mark.usefixtures("always")
def test_one_left_past_its_time_ends_untried(monkeypatch) -> None:
    _only(monkeypatch, situations.SOONER)
    document = _met(_flooded("ford"))
    _sim(document)["environment"]["absolute_minutes"] = NOON + 3 * DAY
    _, acted = _tried(document, monkeypatch)
    assert [change.type for change in acted.changes][-1] == "encounter_ended"
    assert not any(change.type in {"nature_event_changed", "hp_changed"} for change in acted.changes)


def test_an_event_changed_stays_the_one_it_is_and_keeps_what_the_hero_knows() -> None:
    document = with_flood(country(), flood(*FORD_ROADS), *FORD_ROADS)
    event = _event(document)
    after, _ = reduce(document, [c.NatureEventChanged(event_id=event["id"], event={**event, "known": {}, "ends": event["ends"] - 60})])
    assert _event(after)["known"] == event["known"] and _event(after)["ends"] == event["ends"] - 60
    with pytest.raises(ChangeRejected):
        reduce(document, [c.NatureEventChanged(event_id=event["id"], event={**event, "kind": "wildfire"})])


def test_a_height_ended_sooner_ends_its_goods_event_a_day_sooner_too() -> None:
    event, today = flood(*FORD_ROADS), NOON // DAY
    kept = economy.disaster_events({}, [event], today)
    end = next(iter(kept.values()))["end"]
    short = economy.disaster_events(kept, [situations.shortened(event)], today)
    assert [row["end"] for row in short.values()] == [end - 1]


# -- the game master's cards ---------------------------------------------------------------------------------------------
def _land(here: str = "town") -> dict[str, Any]:
    document = country(here=here)
    _sim(document)["campaign_rules"]["settings"] = {"floods_and_wildfires": "normal"}
    return document


def _folded(document: dict[str, Any], card: dict[str, Any]) -> Any:
    return wayside.fold_card(document, {"region_id": "vale", "card_id": "way:vale:0", "card": card})


def test_a_card_that_tells_of_a_flood_says_what_it_needs_and_is_drawn_only_then(monkeypatch) -> None:
    assert "a flood" in _folded(_land(), FORD).refused
    assert "needs nothing, or" in _folded(_land(), {**FORD, "needs": "a whale"}).refused
    document = _land("ford")
    folded = _folded(document, {**FORD, "needs": "high_water"})
    assert folded.changes, folded.refused
    dry = reduce(document, folded.changes)[0]
    monkeypatch.setattr(course, "flood_chance", lambda *_: 0)
    assert wayside.usable(_sim(dry), "vale") == [] and len(wayside.deck(_sim(dry), "vale")) == 1
    assert wayside.wanted(_sim(dry), "vale")["situation"] == 1  # it fills no place in the deck
    monkeypatch.setattr(wayside, "BASE_CHANCE", dict.fromkeys(wayside.BASE_CHANCE, 100))
    assert wayside.due(_sim(dry), turn_key="2") is None
    height = with_flood(dry, flood(*FORD_ROADS))
    assert [card["title"] for card in wayside.usable(_sim(height), "vale")] == ["A flooded ford"]
    monkeypatch.setattr(course, "flood_chance", lambda *_: 20)
    assert len(wayside.usable(_sim(dry), "vale")) == 1  # enough rain for one


def test_a_flood_card_needs_a_region_with_water_and_other_cards_nothing() -> None:
    document = _land()
    for place in _sim(document)["world_model"]["locations"].values():
        place["habitat_terrain"] = "hills"
    assert "no ground for a flood" in _folded(document, {**FORD, "needs": "high_water"}).refused
    assert _folded(_land(), {**FORD, "title": "A steep bank", "told": "The path has slipped into the stream."}).changes


# -- the game master's proposal (scenario 11) ----------------------------------------------------------------------------
def test_a_flood_in_a_dry_week_is_refused_as_a_proposal_and_as_an_economic_event(monkeypatch) -> None:
    dry = _country(setting="often")
    _skies(monkeypatch)
    simulation = _sim(dry)
    assert "flood" not in proposed.regions_for(simulation)
    assert proposed.proposed(simulation, kind="flood", region="region:vale")[0] == []
    assert "no flood can begin" in economy.fold_event(dry, {"kind": "flood", "place": "region:vale"}).refused
    assert "no flood can begin" in direction_call._economic_event_wrong(simulation, {"kind": "flood", "place": "region:vale"})


def test_after_rain_one_begins_tomorrow_once_a_week_and_never_with_the_setting_off(monkeypatch) -> None:
    document = _country()
    _skies(monkeypatch, rain=40)
    today = _sim(document)["environment"]["absolute_minutes"] // DAY
    payload = {"kind": "flood", "place": "region:vale"}
    assert "region:vale" in proposed.regions_for(_sim(document))["flood"]
    assert direction_call._economic_event_wrong(_sim(document), payload) == ""
    folded = economy.fold_event(document, payload)
    assert [change.type for change in folded.changes] == ["nature_event_began"], folded.refused
    event = folded.changes[0].event
    assert event["source"] == "game_master" and event["day"] == today + 1
    after = reduce(document, folded.changes)[0]
    assert "this week" in economy.fold_event(after, {"kind": "flood", "place": "region:elsewhere"}).refused
    off = _country(setting="off")
    assert proposed.regions_for(_sim(off)) == {} and economy.fold_event(off, payload).refused


def test_a_wildfire_is_proposed_in_a_dry_summer_only(monkeypatch) -> None:
    _skies(monkeypatch)
    assert list(proposed.regions_for(_sim(_country(SUMMER_DAY)))) == ["wildfire"]
    assert proposed.regions_for(_sim(_country())) == {}


# -- chatter -------------------------------------------------------------------------------------------------------------
def _said(text: str, **changed: Any) -> str:
    plan = replace(PLAN, **changed)
    return check(plan, read_reply(f"A: {text}\nB: Mm.", plan), world=WORLD)


def test_people_talk_of_a_flood_the_hero_knows_of_and_of_no_other() -> None:
    given = {"land": ("There is a flood at the Ford.",), "land_known": {"flood": True, "wildfire": False}}
    assert _said("The flood took half the road with it.", **given) == ""
    assert _said("The bridge washed out, I heard it go.", **given) == ""
    for text in ("The road is flooded again.", "The river has burst its banks.", "The forest is burning."):
        assert _said(text).startswith("event"), text
    assert _said("The forest is burning.", **given).startswith("event")
