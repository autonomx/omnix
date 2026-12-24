"""What a flood or a wildfire does to trade: the routes no goods go by, and the goods a region makes less of
(docs/rpg/design/living-nature.md, section 4.3, scenarios 4 and 10)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.rules.economy import events as E, routes, story
from src.tests.unit.rpg.nature_country import DAY, FORD_ROADS, HILL_ROADS, HOUR, NOON, country, flood, with_flood

MODEL = {"settlements": {"town": {"region": "vale"}, "city": {"region": "vale"}, "far": {"region": "north"}}}
TODAY = NOON // DAY


def _open(document, *, day=None, events="truth") -> bool:
    world = document["simulation_state"]["world_model"]
    model = {**MODEL, "routes": routes.derive(world, {"town": {}, "city": {}})}
    row, = routes.conditions(document["simulation_state"], world, model, day=day, events=events).values()
    return row["open"]


def test_no_goods_go_by_a_road_under_water():
    event = flood(*FORD_ROADS)
    document = with_flood(country(), event)
    assert not _open(document)
    assert _open(document, events="known")  # nobody has told the hero
    assert not _open(with_flood(country(), event, "town~ford"), events="known")
    assert _open(with_flood(country(), flood(*HILL_ROADS)))  # the goods take the shorter road
    assert _open(with_flood(country(), {**event, "after_from": NOON - HOUR}))  # and go again once it is open


def test_a_day_with_a_closed_hour_in_it_is_a_day_without_a_caravan():
    document = with_flood(country(minute=NOON + 9 * DAY), flood(*FORD_ROADS, closes=NOON + HOUR, opens=NOON + DAY,
                                                              ends=NOON + 20 * DAY))
    assert [_open(document, day=TODAY + ahead) for ahead in (-1, 0, 1, 2)] == [True, False, False, True]


def test_goods_that_can_go_by_water_do():
    document = country()
    for route in document["simulation_state"]["world_model"]["routes"]:
        if route["id"] in FORD_ROADS:
            route["ways"] = ["road", "water"]
    assert _open(with_flood(document, flood(*FORD_ROADS)))


def _event(kind: str, source: str = "season") -> dict[str, dict]:
    key, row = E.record(kind, E.REGION, "vale", TODAY, source)
    return {key: row}


def test_the_same_fields_are_not_lost_twice():
    flooded, harvest, burnt, levy = _event("flood"), _event("bad_harvest"), _event("wildfire"), _event("plague")

    def made(*rows, group="food", market="town"):
        return E.effects(MODEL, {key: row for one in rows for key, row in one.items()}, market, TODAY).output(group)

    assert made(flooded, harvest) == min(made(flooded), made(harvest))
    assert made(flooded, burnt, group="livestock") == min(made(flooded, group="livestock"), made(burnt, group="livestock"))
    assert made(burnt, group="timber") < 1000 == made(flooded, group="timber")
    assert made(flooded, levy) == made(flooded) * made(levy) // 1000  # with everything else it multiplies
    assert made(flooded, market="far") == 1000


def test_a_disasters_event_runs_from_its_height_to_its_end():
    record = flood(*FORD_ROADS, closes=NOON, opens=NOON + 2 * DAY, ends=NOON + 4 * DAY)
    assert E.disaster_events({}, [record], TODAY - 1) == {}
    kept: dict = {}
    running = []
    for day in range(TODAY - 1, TODAY + 7):
        kept = E.disaster_events(kept, [record] if day <= TODAY + 4 else [], day)
        running.append([row["kind"] for row in E.running(kept, day).values()])
    assert running == [[], *[["flood"]] * 5, [], []]
    (row,) = kept.values()
    assert (row["place"], row["source"], row["end"]) == ("vale", "disaster", TODAY + 4)


def test_one_whose_record_is_gone_early_ends_with_it():
    kept = E.disaster_events({}, [flood(*FORD_ROADS, closes=NOON, ends=NOON + 9 * DAY)], TODAY)
    kept = E.disaster_events(kept, [], TODAY + 1)
    assert not E.running(kept, TODAY + 1)


@pytest.mark.parametrize("kind", E.OF_NATURE)
def test_no_pressure_begins_one_and_no_proposal_where_the_land_would_not(kind, monkeypatch):
    from app.apps.rpg.rules.economy import market_trade

    assert E.fitting({"name": f"The great {kind}", "summary": f"A {kind} on the plain"}) != kind
    monkeypatch.setattr(market_trade, "active", lambda simulation: True)
    folded = E.fold_event(country(), {"kind": kind, "place": "vale"})
    assert f"no {kind} can begin" in folded.refused


def test_the_writers_hear_only_of_a_flood_the_hero_knows(monkeypatch):
    from app.apps.rpg.rules.economy import market_trade

    event = flood(*FORD_ROADS)
    book = {"events": E.disaster_events({}, [event], TODAY)}
    world = country()["simulation_state"]["world_model"]
    model = {**MODEL, "routes": routes.derive(world, {"town": {}, "city": {}})}
    for name, value in {"active": lambda s: True, "model_of": lambda s, *a: model, "book_of": lambda s: book,
                        "market_name": lambda s, place: place.title(), "market_here": lambda s: ""}.items():
        monkeypatch.setattr(market_trade, name, value)
    assert SimpleNamespace(**story.facts(with_flood(country(), event)["simulation_state"])).events == []
    known = story.facts(with_flood(country(), event, *FORD_ROADS, places=("ford",))["simulation_state"])
    assert known["events"] == [{"what": "a flood", "where": "The Vale"}]
    assert known["closed_routes"] == ["City to Town"]
