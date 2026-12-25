"""The world's people and places as records (foundation/state/world_view.py)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state.reads import person_name, place_name
from app.apps.rpg.foundation.state.world_view import WorldView, world_view

WORLD = {
    "npcs": {"npc:b": {"name": "Bram", "location_id": "loc:mill", "dead": True}, "npc:a": {"location_id": None, "dead": "yes"},
             "npc:c": "not a row"},
    "locations": {"loc:mill": {"name": "The Mill", "region_id": "region:north"}, "loc:bare": {}},
}
SIMULATION = {"world_model": WORLD}


def test_a_person_is_read_by_name_place_and_whether_they_live() -> None:
    bram = world_view(SIMULATION).person("npc:b")
    assert (bram.id, bram.name, bram.place_id, bram.dead) == ("npc:b", "Bram", "loc:mill", True)
    assert bram.row is WORLD["npcs"]["npc:b"]


def test_a_place_is_read_by_name_and_region() -> None:
    mill = world_view(SIMULATION).place("loc:mill")
    assert (mill.id, mill.name, mill.region_id) == ("loc:mill", "The Mill", "region:north")


@pytest.mark.parametrize("npc_id", ["npc:a", "npc:c", "npc:nobody"])
def test_one_without_a_name_is_called_by_the_id_or_by_what_the_reader_says(npc_id: str) -> None:
    person = world_view(SIMULATION).person(npc_id)
    assert (person.name, person.place_id, person.dead) == ("", "", False)
    assert person.called() == npc_id == person_name(SIMULATION, npc_id)
    assert person.called("someone") == "someone"
    assert person.called("") == ""


def test_a_name_wins_over_the_readers_words() -> None:
    view = WorldView(WORLD)
    assert view.person("npc:b").called("someone") == "Bram"
    assert view.place("loc:mill").called("a place") == place_name(SIMULATION, "loc:mill") == "The Mill"


def test_everyone_and_every_place_come_in_the_worlds_own_order() -> None:
    view = world_view(SIMULATION)
    assert [person.id for person in view.people()] == ["npc:b", "npc:a", "npc:c"]
    assert [place.id for place in view.places()] == ["loc:mill", "loc:bare"]


@pytest.mark.parametrize("simulation", [{}, {"world_model": None}, {"world_model": {"npcs": [], "locations": None}}])
def test_a_simulation_without_a_world_has_nobody_and_nowhere(simulation: dict) -> None:
    view = world_view(simulation)
    assert not list(view.people()) and not list(view.places())
    assert view.person("npc:b").row == {} and view.place("loc:mill").called() == "loc:mill"
