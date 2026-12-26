"""Gravely ill (disease-and-medicine.md, section 8): what is refused, the way to help that stays open, and companions
too ill to go on."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.health import day, healers
from app.apps.rpg.rules.party.join import leave
from app.apps.rpg.foundation.state.party_book import active_members, waiting_members
from app.apps.rpg.rules.party.orders import order
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.session.turn import bed
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.suggestions import suggestions, travel_means
from app.apps.rpg.session.turn.travel import resolve_travel
from tests.unit.rpg import test_travel_modes_passage as roads
from tests.unit.rpg.health_worlds import (
    DACE,
    FENN,
    INFIRMARY,
    INN,
    MIRA,
    MOOR,
    SQUARE,
    WEN,
    after,
    campaign,
    ill,
    member,
)

GRAVE = ill(grave_in=0)


def _go(target: str) -> PlannedAction:
    return PlannedAction(mechanic="travel", target_id=target, confirmed=True)


def test_the_settlements_healers_and_their_places() -> None:
    simulation = campaign()["simulation_state"]
    assert healers.healers_in(simulation, "Brack") == [WEN] and healers.healers_in(simulation, "Fenn") == []
    assert healers.places_in(simulation, "Brack") == [INFIRMARY]
    simulation["world_model"]["npcs"][WEN]["dead"] = True
    assert healers.healers_in(simulation, "Brack") == [] and healers.places_in(simulation, "Brack") == [INFIRMARY]


@pytest.mark.parametrize("planned", [
    PlannedAction(mechanic="fight", target_id=DACE), PlannedAction(mechanic="work"), PlannedAction(mechanic="craft"),
    PlannedAction(mechanic="steal", target_id=DACE), PlannedAction(mechanic="check", reason="climb"),
    PlannedAction(mechanic="explore"), PlannedAction(mechanic="provision", reason="gather")])
def test_what_exerts_is_refused_and_care_is_not(planned: PlannedAction) -> None:
    assert bed.refusal(campaign(GRAVE), planned) == bed.ABED
    assert bed.refusal(campaign(ill()), planned) == ""  # merely ill
    for reason in ("fill", "boil"):
        assert bed.refusal(campaign(GRAVE), PlannedAction(mechanic="provision", reason=reason)) == ""
    assert bed.refusal(campaign(GRAVE), PlannedAction(mechanic="rest")) == ""


def test_in_a_settlement_a_healers_place_and_a_bed_stay_open_and_the_rest_is_refused() -> None:
    document = campaign(GRAVE)
    assert bed.way_open(document) == bed.Way((INFIRMARY, INN))
    assert bed.refusal(document, _go(INFIRMARY)) == bed.refusal(document, _go(INN)) == ""
    refused = resolve_turn(_go(MOOR), document, "")
    assert refused.refused and [change.type for change in refused.changes] == ["turn_counted"]
    assert refused.lines == [bed.ABED + " You can get as far as The Infirmary or The Crow."]
    offered = {row.label for row in suggestions(document)}
    assert {"Go to The Infirmary", "Go to The Crow"} <= offered and "Go to The Moor" not in offered


def test_with_nobody_here_to_treat_one_journey_stays_open_to_the_nearest_known_to_have_a_healer() -> None:
    document = campaign(GRAVE, at=FENN)
    way = bed.way_open(document)
    assert (way.settlement, way.places) == ("Brack", ())
    assert bed.refusal(document, _go(way.place)) == "" and bed.refusal(document, _go(MOOR))
    # the town is named by the place its stall stands at, where most of its sellers and people are
    names = document["simulation_state"]["world_model"]["locations"]
    assert names[way.place]["name"] in bed.refusal(document, _go(MOOR)) and names[way.place]["land"]["settlement"] == "Brack"


def test_in_the_wild_the_way_is_to_the_nearest_settlement_and_none_is_refused_when_none_can_be_reached() -> None:
    document = campaign(GRAVE, at=MOOR)
    assert bed.way_open(document).settlement in {"Brack", "Fenn"}
    document["simulation_state"]["world_model"]["routes"] = []
    assert bed.way_open(document) == bed.Way(free=True) and bed.refusal(document, _go(FENN)) == ""


def test_a_companion_as_ill_holds_the_party_in_the_wild_until_told_to_wait() -> None:
    document = campaign(at=MOOR, members=(member(MIRA, GRAVE),))
    document["simulation_state"]["world_model"]["locations"]["loc:cairn"] = {"name": "The Cairn", "land": {"kind": "wild"}}
    assert "Mira can't go on like this" in bed.refusal(document, _go("loc:cairn"))
    assert bed.refusal(document, PlannedAction(mechanic="work")) == ""  # the hero is well
    left = after(document, order(document["simulation_state"], MIRA, "stay").changes)
    assert bed.way_open(left) is None


def test_in_a_settlement_a_companion_as_ill_is_made_to_wait_and_neither_comes_nor_is_sent_away() -> None:
    document = campaign(members=(member(MIRA, {**GRAVE, "told": 1}),))
    changes, lines = day.tell(document["simulation_state"])
    assert lines == ["Mira stays here, too ill to go on."]
    document = after(document, changes)
    simulation = document["simulation_state"]
    assert [row["waiting_at"] for row in waiting_members(simulation)] == [SQUARE]
    assert order(simulation, MIRA, "follow").refused and leave(simulation, MIRA).refused
    # going to the healer's takes them there, still waiting, and the card says so
    assert "Take Mira to The Infirmary" in {row.label for row in suggestions(document)}
    went = resolve_travel(_go(INFIRMARY), document)
    assert went.lines[-1] == "You help Mira there, and they stay."
    there = after(document, went.changes)["simulation_state"]
    assert [row["waiting_at"] for row in waiting_members(there)] == [INFIRMARY]
    # but no worse place does
    assert not [change for change in resolve_travel(_go(INN), after(document, went.changes)).changes
                if change.type == "companion_ordered"]


def test_the_journey_to_help_takes_along_a_companion_who_waits_past_a_full_party() -> None:
    waiting = member(MIRA, {**GRAVE, "told": 1}, waiting_at=FENN, waiting_since=0)
    document = campaign(at=FENN, members=(waiting, member(DACE)))
    document["simulation_state"]["player_state"]["party_state"]["max_size"] = 1
    went = resolve_travel(_go(INFIRMARY), document)
    assert not went.refused and went.lines[0] == "You take Mira with you, gravely ill."
    there = after(document, went.changes)["simulation_state"]
    assert {row["npc_id"] for row in active_members(there)} == {MIRA, DACE}
    assert not [change for change in resolve_travel(_go(MOOR), document).changes if change.type == "companion_returned"]


# -- lines (the reviews of the build): a gravely ill hero boarded the ferry to anywhere from the world map ---------------
SHIP = {**roads.BOAT, "services": [{"direction": "forward", "departs": 480}, {"direction": "back", "departs": 540}]}


def _harbour(*rows: dict, settled: tuple[str, ...] = (), copper: int = 9000, capacity: int = 10) -> dict:
    """Town with a coach to City, the ferry to Isle an hour from now, and a cab; ``settled``: the other settlements."""
    document = roads._campaign(roads.COACH, {**SHIP, "capacity": capacity}, roads.CAB, copper=copper)
    simulation = document["simulation_state"]
    for place in settled:
        simulation["world_model"]["locations"][place]["land"] = {"kind": "town", "size": "town", "settlement": place}
    simulation["player_state"]["conditions"] = list(rows)
    return document


def _by(line: str, stop: str, act: str) -> PlannedAction:
    return PlannedAction(mechanic="travel", target_id=stop, means="line", line_id=line, stop_id=stop, trip_act=act,
                         confirmed=True)


GRAVE_AT_SEVEN = ill(grave_in=-60, now=7 * 60)
RIDES = [("ferry", "isle", "board"), ("ferry", "isle", ""), ("coach", "city", "board"), ("cab", "mid", "call"),
         ("cab", "mid", "")]


@pytest.mark.parametrize(("line", "stop", "act"), RIDES)
def test_a_line_is_neither_boarded_nor_called_by_a_hero_too_ill_for_the_road(line: str, stop: str, act: str) -> None:
    assert bed.refusal(_harbour(), _by(line, stop, act)) == ""
    held = _harbour(GRAVE_AT_SEVEN)
    assert bed.refusal(held, _by(line, stop, act)).startswith(bed.ABED)
    assert travel_means(_harbour(), stop) and travel_means(held, stop) == []


def test_a_line_is_judged_by_the_stop_it_goes_to() -> None:
    held = _harbour(GRAVE_AT_SEVEN, settled=("city",), copper=0)  # the way open is to City
    assert bed.refusal(held, _by("coach", "city", "board")) == ""
    assert bed.refusal(held, _by("ferry", "isle", "board").model_copy(update={"target_id": "city"})).startswith(bed.ABED)


@pytest.mark.parametrize("act", ["go_on", "rejoin", "give_up"])
def test_a_passage_already_taken_goes_on_or_is_left(act: str) -> None:
    held = _harbour(GRAVE_AT_SEVEN)
    assert bed.refusal(held, _by("ferry", "isle", act)) == ""
    action = {"family": "move", "target_id": "isle", "stop_id": "isle", "means": "line", "trip_act": act}
    assert bed.still_open(held, action) and not bed.still_open(held, {**action, "trip_act": "board"})


def test_the_one_journey_to_help_may_be_by_a_line() -> None:
    held = _harbour(GRAVE_AT_SEVEN, settled=("isle", "city"))
    assert bed.way_open(held) == bed.Way(settlement="isle", place="isle", carried=True)  # hours by sea, days on foot
    assert bed.refusal(held, _by("ferry", "isle", "board")) == "" and bed.refusal(held, _by("coach", "city", "board"))
    assert [row.action["line_id"] for row in bed.cards(held)] == ["ferry"]  # no road goes there: no "Make for"
    assert travel_means(held, "isle")[0]["line_id"] == "ferry" and travel_means(held, "city") == []
    went = resolve_turn(_by("ferry", "isle", "board"), held, "")
    assert not went.refused and after(held, went.changes)["simulation_state"]["player_state"]["location_id"] == "isle"
    # A fare they can't pay is no way to help: the road is, a line that runs along it too.
    poor = bed.way_open(_harbour(GRAVE_AT_SEVEN, settled=("isle", "city"), copper=0))
    assert (poor.settlement, poor.carried) == ("city", False)


def _waits(document: dict, at: str = "town") -> dict:
    document["simulation_state"]["player_state"]["party_state"] = {
        "companions": [member(MIRA, GRAVE_AT_SEVEN, waiting_at=at)], "max_size": 3}
    return document


def _taken(card: object) -> PlannedAction:
    keys = {"target_id", "means", "line_id", "stop_id", "trip_act"}
    return PlannedAction(mechanic="travel", confirmed=True, **{k: v for k, v in card.action.items() if k in keys})


@pytest.mark.parametrize("rows", [(), (GRAVE_AT_SEVEN,)])  # the hero well, and as ill
def test_a_companion_who_waits_too_ill_is_taken_along_by_the_line_at_the_fare_the_card_says(rows: tuple) -> None:
    document = _waits(_harbour(*rows, settled=("isle",)))
    [card] = bed.help_cards(document)
    [shown] = [row for row in suggestions(document) if row.action and row.action.get("line_id") == "ferry"]
    assert card.label == shown.label == "Take The ferry to Isle (leaves 8:00, 1 silver, 2 copper), with Mira"
    assert "1 silver, 2 copper" in travel_means(document, "isle")[0]["label"]
    went = resolve_turn(_taken(card), document, "")
    assert not went.refused and went.lines[0] == "You take Mira with you, gravely ill."
    assert "You pay 1 silver, 2 copper for passage to Isle on The ferry." in went.lines


@pytest.mark.parametrize(("seats", "others", "copper", "fare"), [(10, (), 6, "6 copper"),
                                                               (4, (DACE, "ona", "pell"), 9000, "2 silver, 4 copper")])
def test_what_takes_the_hero_alone_is_their_way_when_nothing_takes_both(seats: int, others: tuple, copper: int, fare: str) -> None:
    """A fare too many, and a seat too few."""
    held = _waits(_harbour(GRAVE_AT_SEVEN, settled=("isle",), copper=copper, capacity=seats))
    held["simulation_state"]["player_state"]["party_state"]["companions"] += [member(who) for who in others]
    alone = bed.Way(settlement="isle", place="isle", carried=True, alone=True)
    assert bed.way_open(held) == alone and bed.help_cards(held) == []
    [card] = bed.cards(held)
    assert card.label == f"Take The ferry to Isle (leaves 8:00, {fare}), without Mira"
    assert fare in travel_means(held, "isle")[0]["label"]
    went = resolve_turn(_taken(card), held, "")
    assert not went.refused and went.lines[0] == "There is no passage for Mira too: they stay here, gravely ill."
    there = after(held, went.changes)["simulation_state"]
    assert there["player_state"]["location_id"] == "isle"
    assert [row["waiting_at"] for row in waiting_members(there)] == ["town"]


def test_a_well_hero_is_offered_no_way_to_help_that_leaves_the_companion() -> None:
    held = _waits(_harbour(settled=("isle",), copper=6))
    assert bed.help_cards(held) == [] and bed.way_open(held) is None
    went = resolve_turn(_by("ferry", "isle", "board"), held, "")
    assert not went.refused and went.lines[0].startswith("There is no passage for Mira too")


@pytest.mark.parametrize("rows", [(), (GRAVE_AT_SEVEN,)])  # the hero well, and as ill
@pytest.mark.parametrize(("copper", "waits"), [(6, ["town"]), (12, [])])
def test_from_a_stop_in_the_wild_the_companion_comes_when_there_is_passage_for_both(rows: tuple, copper: int, waits: list) -> None:
    document = _waits(_harbour(*rows, settled=("isle",), copper=copper))
    simulation = document["simulation_state"]
    simulation["world_model"]["locations"]["town"]["land"] = {"kind": "wild"}
    assert bed.nearest(document, healer=False).alone is bool(waits)
    assert settlement_of(simulation["world_model"], "town") == ""
    went = resolve_turn(_by("ferry", "isle", "board"), document, "")
    assert not went.refused
    there = after(document, went.changes)["simulation_state"]
    assert there["player_state"]["location_id"] == "isle"
    assert [row["waiting_at"] for row in waiting_members(there) if row["waiting_at"] == "town"] == waits


@pytest.mark.parametrize("at", ["town", "room"])
def test_the_walk_to_the_stop_never_closes_the_way(at: str) -> None:
    """The hero in a room with one fare, Mira at the stop or in the room with them."""
    held = _waits(_sickroom(_harbour(GRAVE_AT_SEVEN, settled=("isle",), copper=6)), at=at)
    assert [row.label for row in bed.cards(held)] == ["Go to Town"]
    walked = resolve_turn(_go("town"), held, "")
    at_stop = after(held, walked.changes)
    assert [row["waiting_at"] for row in waiting_members(at_stop["simulation_state"])] == [at]
    [card] = bed.cards(at_stop)
    went = resolve_turn(_taken(card), at_stop, "")
    assert not went.refused and after(at_stop, went.changes)["simulation_state"]["player_state"]["location_id"] == "isle"


@pytest.mark.parametrize(("place", "label"), [("town", "Take The ferry to Isle (leaves 8:00, 1 silver, 2 copper), with Mira"),
                                              ("room", "Take Mira to Town")])
def test_a_place_of_healing_without_its_healer_is_not_help(place: str, label: str) -> None:
    document = _sickroom(_harbour(settled=("isle",)))
    simulation = document["simulation_state"]
    simulation["world_model"]["locations"][place]["services"] = ["infirmary"]
    simulation["player_state"]["location_id"] = place
    assert healers.places_in(simulation, "town") == [place] and healers.healers_in(simulation, "town") == []
    assert [row.label for row in bed.help_cards(_waits(document, at=place))] == [label]


def _sickroom(document: dict) -> dict:
    """The hero, and who waits with them, in a room five minutes from the stop in the same town."""
    simulation = document["simulation_state"]
    model = simulation["world_model"]
    model["locations"]["room"] = {"name": "The Sickroom", "region_id": "r1", "land": dict(model["locations"]["town"]["land"])}
    model["routes"].append({"from": "town", "to": "room", "travel_time": "5 minutes"})
    simulation["player_state"]["location_id"] = "room"
    return document


def test_from_a_bed_away_from_the_stop_the_way_is_to_the_stop_and_then_the_line() -> None:
    document = _sickroom(_harbour(GRAVE_AT_SEVEN, settled=("isle",)))
    assert bed.way_open(document) == bed.Way(places=("town",), settlement="isle", place="isle", carried=True, quay="town")
    assert bed.refusal(document, _go("mid")) == bed.ABED + " The one journey you can make is to Isle, from Town."
    assert [row.label for row in bed.cards(document)] == ["Go to Town"]
    walked = resolve_turn(_go("town"), document, "")
    assert not walked.refused
    at_stop = after(document, walked.changes)
    assert bed.way_open(at_stop) == bed.Way(settlement="isle", place="isle", carried=True)
    # Too late for the day's boat from here, and the next a day off: it is no way yet.
    late = _sickroom(_harbour(GRAVE_AT_SEVEN, settled=("isle",)))
    late["simulation_state"]["environment"]["absolute_minutes"] = 8 * 60 - 1
    late["simulation_state"]["player_state"]["conditions"] = [ill(grave_in=-60, now=8 * 60 - 1)]
    assert bed.way_open(late) == bed.Way()


def test_a_companion_in_that_bed_is_taken_to_the_stop_and_then_aboard() -> None:
    document = _waits(_sickroom(_harbour(settled=("isle",))), at="room")
    [card] = bed.help_cards(document)
    assert card.label == "Take Mira to Town"
    walked = resolve_turn(_taken(card), document, "")
    assert walked.lines[-1] == "You help Mira there, and they stay."
    [aboard] = bed.help_cards(after(document, walked.changes))
    assert aboard.label.startswith("Take The ferry to Isle") and aboard.label.endswith(", with Mira")
