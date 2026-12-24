"""What a flood or a wildfire does to a settlement it reaches (docs/rpg/design/living-nature.md, section 4.6)."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state import changes as c, places_book as B
from app.apps.rpg.rules.nature import land
from app.apps.rpg.rules.places import causes, condition as C, telling
from app.apps.rpg.rules.places.causes import FIRE, FLOOD
from app.apps.rpg.rules.places.works import places_day
from app.apps.rpg.rules.word.world import places_word
from src.tests.unit.rpg.nature_country import DAY as MINUTES
from tests.unit.rpg import places_world as w

DAY = 12


def _reached(doc: dict, kind: str = "wildfire", day: int = DAY, seed: int | None = None, **row: object) -> dict:
    """The campaign with an event of ``kind`` on the grove's side of Starfall that reaches it on ``day``."""
    doc = deepcopy(doc)
    if seed is not None:
        doc["simulation_state"]["rng_seed"] = seed
    region, began = land.region_of(w.sim(doc), w.GROVE), DAY - 2
    return w.made(doc, c.NatureEventBegan(event={
        "id": f"{kind}|{region}|{began}", "kind": kind, "source": "season", "region_id": region, "origin": w.GROVE,
        "day": began, "sign_from": began * MINUTES, "high_from": (began + 1) * MINUTES,
        "after_from": (began + 4) * MINUTES, "ends": (began + 9) * MINUTES,
        "taken": [{"place_id": w.GROVE, "from": (began + 1) * MINUTES, "roads": []}],
        "reached": [{"settlement": w.TOWN, "day": day, **row}], "refuges": [], "known": {}}))


def _hurt(doc: dict, *places: str, condition: str = "damaged") -> dict:
    return w.made(doc, *(c.PlaceConditionChanged(place_id=place, condition=condition, cause="author", day=DAY - 5)
                         for place in places))


@pytest.mark.parametrize(("kind", "cause"), [("wildfire", FIRE), ("flood", FLOOD)])
def test_a_settlement_reached_has_a_building_damaged_or_shut_and_none_ruined(kind: str, cause: str) -> None:
    [hit] = causes.hits(w.sim(_reached(w.document(), kind)), DAY)
    assert (hit.settlement, hit.cause, hit.count, hit.worst) == (w.TOWN, cause, 1, B.SHUT)
    left = set()
    for seed in range(40):
        for doc in (_reached(w.document(), kind, seed=seed),
                    _reached(_hurt(w.document(), w.SMITHY, w.INN, w.HALL, w.BARN), kind, seed=seed)):
            changes = causes.damage(w.sim(doc), DAY)
            assert len(changes) <= 1 and {change.condition for change in changes} <= {B.DAMAGED, B.SHUT}
            left |= {change.condition for change in changes}
    assert left == {B.DAMAGED, B.SHUT}


def test_it_comes_on_its_one_day_and_one_shut_already_is_left_as_it_is() -> None:
    doc = _reached(w.document())
    assert causes.hits(w.sim(doc), DAY - 1) == causes.hits(w.sim(doc), DAY + 1) == []
    shut = _hurt(doc, *causes.candidates(w.sim(doc), w.TOWN, DAY), condition="shut")
    assert causes.damage(w.sim(shut), DAY) == []


def test_a_town_loses_two_buildings_and_one_fewer_where_the_hero_spared_one() -> None:
    doc = w.document()
    w.sim(doc)["world_model"]["locations"][w.TOWN].setdefault("land", {})["size"] = "town"
    [hit] = causes.hits(w.sim(_reached(doc)), DAY)
    [spared] = causes.hits(w.sim(_reached(doc, saved=1)), DAY)
    assert (hit.count, spared.count) == (2, 1)
    assert causes.hits(w.sim(_reached(w.document(), saved=1)), DAY) == []  # a village had only the one to lose


def test_no_fire_starts_in_the_economy_and_none_is_hit_twice_on_a_day_of_siege() -> None:
    doc = _reached(w.document())
    politics = w.sim(doc).setdefault("politics", {})
    politics["sieges"] = {"siege:x": {"by": "force:x", "place": w.TOWN, "since": DAY - 1 - causes.SIEGE_EVERY}}
    politics["forces"] = {"force:x": {"polity": "p"}}
    assert {hit.cause for hit in causes.hits(w.sim(doc), DAY)} == {causes.WAR, FIRE}
    for seed in range(20):
        w.sim(doc)["rng_seed"] = seed
        made, _ = places_day(w.sim(doc), DAY)
        hit = [change.place_id for change in made if change.type == "place_condition_changed"]
        assert len(hit) == len(set(hit)) == 2
        assert not [change for change in made if change.type == "economic_event_started"]


def test_what_the_water_did_is_told_as_the_waters() -> None:
    doc = w.document()
    for condition in ("damaged", "shut"):
        change = c.PlaceConditionChanged(place_id=w.SMITHY, condition=condition, cause="flood", day=DAY)
        after = w.made(doc, change)
        assert "water" in C.line_of(w.sim(after), w.SMITHY).lower()
        assert telling._WHY["flood"] == "the flood"
        [word], _ = places_word(w.sim(after), [change], {}, day=DAY)
        assert "water got into Gearwing's Smithy" in str(word)


def test_a_town_with_a_cistern_under_its_tavern_and_no_open_country_is_never_taken() -> None:
    doc = w.document()
    world = w.sim(doc)["world_model"]
    town = {"kind": "town", "setting": "plain", "terrain": "temperate", "settlement": "t"}
    world["locations"] = {
        "t": {"name": "Town", "region_id": "r", "land": town},
        "tavern": {"name": "The Tavern", "region_id": "r", "land": {**town, "kind": "building"}, "services": ["drink"]},
        "cistern": {"name": "The Cistern", "region_id": "r", "habitat_terrain": "water", "indoor": True,
                    "land": {"kind": "site", "site": "dungeon", "setting": "underground", "settlement": "t"}}}
    world["routes"] = [{"id": "lane", "from": "t", "to": "tavern"}, {"id": "stair", "from": "tavern", "to": "cistern"}]
    for kind in land.KINDS:
        assert land.ground(w.sim(doc), kind, "r") == []
