"""The fight simulation with rooms and companions (scripts/rpg_tactics_sim.py; docs/rpg/design/fight-tactics.md, 14)."""
from __future__ import annotations

import pytest

from scripts import rpg_points_sim, rpg_tactics_sim as sim


@pytest.mark.parametrize("room", list(sim.ROOMS))
def test_a_standard_fight_is_played_to_its_end_in_each_room(room: str) -> None:
    row = sim.band_row(("stand and strike", room, 1, 2, 2, 1))
    assert row["foe_blows"] and row["longest"] < rpg_points_sim.MOST_ROUNDS


@pytest.mark.parametrize("room", list(sim.ROOMS))
def test_every_foe_and_the_hero_stand_on_free_ground(room: str) -> None:
    rows = sim.ROOMS[room]
    assert all(rows[y][x] == "." for x, y in (sim.HERO_AT, *sim.FOES_AT))


def test_the_best_habit_is_the_one_that_wins_most_and_then_the_one_that_keeps_most_health() -> None:
    row = {"room": "open", "level": 1, "members": 0, "foes": 1, "won": 0.5, "left": 0.2}
    rows = [{**row, "habit": "a"}, {**row, "habit": "b", "left": 0.3}, {**row, "habit": "c", "won": 0.4, "left": 0.9}]
    assert [found["habit"] for found in sim.best(rows).values()] == ["b"]
