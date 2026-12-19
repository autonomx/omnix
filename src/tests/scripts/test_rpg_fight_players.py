"""The fight simulation's players (scripts/rpg_fight_players.py): each habit plays, and its edge comes up."""
from __future__ import annotations

import pytest

from scripts import rpg_fight_players as players


@pytest.mark.parametrize("habit", list(players.HABITS))
def test_each_habit_plays_a_fight_to_its_end(habit: str) -> None:
    run = players.one_fight(habit, 4, 2, "creature:sky-manta", 1)
    assert run["rounds"] < players.MOST_ROUNDS and run["blows"]["foe"]


def test_a_habits_edge_is_counted_by_whose_roll_it_was() -> None:
    run = players.one_fight("every companion flanks", 4, 2, "creature:sky-manta", 1)
    assert run["edges"][("companion", "advantage")] == run["blows"]["companion"] > 0


def test_trying_again_is_harder_than_trying_once() -> None:
    table = players.tried_again(seeds=30)
    assert table["again, disadvantage"]["failure"] > table["first"]["failure"]
