"""Creatures a flood or a wildfire drives out, and where they are met meanwhile (docs/rpg/design/living-nature.md, 3.3,
3.4; scenarios 2 and 21)."""
from __future__ import annotations

from collections import Counter
from random import Random
from typing import Any

import pytest

from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.combat.meetings import not_met_here
from app.apps.rpg.rules.nature import course, driven, ranges
from src.tests.unit.rpg.nature_country import DAY, NOON, country, flood, with_flood

FIRE = {"kind": "wildfire", "places": ("hill",)}


def _creature(name: str, *terrains: str, kind: str = "beast", **more: Any) -> dict[str, Any]:
    return {"definition_id": name, "name": name.title(), "kind": kind, "level": 1, "hp": 8,
            "habitats": {"terrains": list(terrains), "site_kinds": []}, **more}


def _creatures(*rows: dict[str, Any]) -> dict[str, Any]:
    return {row["definition_id"]: row for row in rows}


def _burning(*rows: dict[str, Any], here: str = "hill", known: tuple[str, ...] = (), quests: Any = (), minute: int = NOON,
             **event: Any) -> dict[str, Any]:
    """The country with a fire (or what ``event`` says) in it, its creatures' refuges worked out as a course does."""
    document = country(here=here, minute=minute)
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"] = {"creatures": _creatures(*rows)}
    simulation["quest_state"] = {"quests": list(quests)}
    record = flood(**{**FIRE, **event})
    record["refuges"] = driven.refuges(simulation, record, "seed")
    return with_flood(document, record, places=known)["simulation_state"]


def _where(simulation: dict[str, Any], name: str) -> set[str]:
    row = simulation["campaign_mechanics"]["creatures"][name]
    return {place for place in ("ford", "hill", "farm", "town", "city") if ecology.lives_at(simulation, row, place)}


def _hunt(name: str) -> dict[str, Any]:
    return {"id": "q", "status": "active", "progress": {"stage": 0}, "steps": [{"all_of": [{"defeat": name, "count": 3}]}]}


WOLF = _creature("wolf", "hills")


def test_a_fire_empties_its_ground_and_the_wolves_come_nearer():
    simulation = _burning(WOLF)
    assert _where(simulation, "wolf") == {"ford"}  # two roads off; the farm is three, and no wolf goes to the town
    before = _burning(WOLF, closes=NOON + DAY, opens=NOON + 3 * DAY, ends=NOON + 5 * DAY)
    assert _where(before, "wolf") == {"hill"}


@pytest.mark.parametrize(("days", "where"), [(1, {"ford"}), (driven.RETURN_DAYS - 1, {"ford"}),
                                             (driven.RETURN_DAYS + 1, {"hill"})])
def test_they_are_back_when_the_ground_has_been_quiet_a_while(days, where):
    ended = NOON - days * DAY
    assert _where(_burning(WOLF, closes=ended - 5 * DAY, opens=ended - 2 * DAY, ends=ended), "wolf") == where


def test_a_refuge_is_ground_the_whole_course_never_takes():
    simulation = _burning(WOLF, places=("hill", "ford"))
    assert _where(simulation, "wolf") == set()  # nowhere to go: simply gone
    simulation = _burning(_creature("deer", "hills", "fields"), places=("ford",), kind="flood")
    assert not simulation["nature"]["events"].popitem()[1]["refuges"]  # what doesn't live there has nothing to leave


def test_own_land_comes_first_and_no_more_than_two():
    document = country()["simulation_state"]
    model = document["world_model"]
    for name, land in (("moor", "hills"), ("fen", "swamp"), ("wood", "forest")):
        model["locations"][name] = {**model["locations"]["hill"], "name": name.title(), "habitat_terrain": land}
        model["routes"].append({"id": f"hill~{name}", "from": "hill", "to": name, "travel_time": "1 hour"})
    document["campaign_mechanics"] = {"creatures": _creatures(WOLF)}
    (row,) = driven.refuges(document, flood(**FIRE), "seed")
    assert row["place_id"] == "hill" and row["to"][0] == "moor" and len(row["to"]) == 2 and row["to"][1] in {"fen", "wood"}


@pytest.mark.parametrize("row", [
    _creature("wight", "hills", kind="undead"), _creature("golem", "hills", kind="construct"),
    _creature("ghost", "hills", kind="spirit"), _creature("old_grey", "hills", unique=True)])
def test_what_no_fire_drives_out_stays(row):
    assert _where(_burning(row), row["definition_id"]) == {"hill"}


def test_what_lives_in_the_water_stays_in_a_flood_and_a_den_is_never_emptied():
    simulation = _burning(_creature("pike", "water"), _creature("heron", "water", kind="beast"), places=("ford",),
                          kind="flood")
    assert _where(simulation, "pike") == {"ford"}
    den = _creature("bear", "swamp")
    den["habitats"]["site_kinds"] = ["cave"]
    document = _burning(den, here="hill")
    document["world_model"]["locations"]["hill"]["site_kind"] = "cave"
    assert ecology.lives_at(document, den, "hill")


def test_a_quest_never_loses_its_wolves():
    refuge = _burning(WOLF, quests=[_hunt("wolf")])
    assert _where(refuge, "wolf") == {"ford"}  # its refuge stands in for its ground
    nowhere = _burning(WOLF, quests=[_hunt("wolf")], places=("hill", "ford"))
    assert _where(nowhere, "wolf") == {"hill"}  # none: they stay, burnt ground or not (scenario 21)


def test_a_place_that_lives_through_the_year_is_never_said_to_be_a_refuge():
    simulation = _burning(WOLF)
    row = simulation["campaign_mechanics"]["creatures"]["wolf"]
    assert ecology.lives_at(simulation, row, "hill", anytime=True)
    assert not ecology.lives_at(simulation, row, "ford", anytime=True)


def test_the_driven_weigh_half_and_together_no_more_than_those_who_live_there():
    pack = [_creature(name, "hills", encounter_weight=10) for name in ("wolf", "boar", "fox")]
    otter = _creature("otter", "water", encounter_weight=6)

    def weights(*rows, **more):
        simulation = _burning(*rows, **more)
        usual = {row["definition_id"]: ecology.weight_of(row) * ranges.WHOLE for row in rows}
        return driven.shares(simulation, simulation["campaign_mechanics"]["creatures"], usual, "ford")

    assert weights(WOLF) == {"wolf": 3000}  # nothing lives there to hold them to
    assert weights(WOLF, otter) == {"wolf": 3000, "otter": 6000}
    crowd = weights(*pack, otter)
    assert crowd["otter"] == 6000 and crowd["wolf"] == crowd["boar"] == crowd["fox"] == 2000
    wanted = weights(*pack, otter, quests=[_hunt("wolf")])
    assert wanted["wolf"] == 5000 and wanted["boar"] == wanted["fox"] == 500
    met = Counter(ecology.chosen_here(_burning(*pack, otter), "ford", Random(seed)) for seed in range(300))
    assert 110 < met["otter"] < 190 and all(met[name] for name in ("wolf", "boar", "fox"))


def test_what_the_hero_is_told_doesnt_give_a_fire_away():
    simulation = _burning(WOLF, here="farm")
    row = simulation["campaign_mechanics"]["creatures"]["wolf"]
    assert ecology.whereabouts(simulation, row) == "It keeps to the hills; you know of The Hill."
    told = _burning(WOLF, here="farm", known=("hill",))
    assert ecology.whereabouts(told, row) == "It keeps to the hills; you know of The Ford."
    # nor why they are gone, until the hero knows of the fire or stands on what it burnt
    assert not_met_here(_burning(WOLF), row) == "No Wolf is here now."
    assert not_met_here(_burning(WOLF, known=("hill",)), row) == "No Wolf is here now. The fire drove them off."
    ended = NOON - DAY
    ashes = _burning(WOLF, closes=ended - 5 * DAY, opens=ended - 2 * DAY, ends=ended)
    ashes["nature"]["burnt"] = {"hill": ended // DAY}
    assert not_met_here(ashes, row) == "No Wolf is here now. The fire drove them off."


def test_a_course_keeps_its_refuges():
    simulation = _burning(WOLF)
    simulation["nature"] = {}
    events = [event for day in range(60, 90)
              if (event := course.worked_out(simulation, "wildfire", "vale", day, source="season", burnt={}))]
    rows = [row for event in events for row in event["refuges"]]
    assert rows and all(row["creature"] == "wolf" and row["place_id"] == "hill" for row in rows)
    assert all(not set(row["to"]) & {taken["place_id"] for taken in event["taken"]}
               for event in events for row in event["refuges"])
