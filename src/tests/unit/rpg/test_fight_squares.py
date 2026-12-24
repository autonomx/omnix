"""Squares for everybody in a fight on the map (docs/rpg/design/fight-tactics.md, 3 to 5): the party, the road's guards
and what was summoned stand somewhere, each walks as their own turn comes, and a text fight goes as it always did."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.combat.fighters import ALLY
from app.apps.rpg.session.upgrades.fight_squares import upgrade_fight_squares
from tests.support.rpg_grid import ground
from tests.unit.rpg.test_fight_on_the_grid import T1, T2, _grid
from tests.unit.rpg.test_foe_powers import HAG, MIRA, Play, _met

OPEN = ["." * 24 for _ in range(9)]
GUARD = "way:guard"
CLAWS = {"attacks": [{"name": "claw", "points": 4, "damage_min": 1, "damage_max": 2}]}


def _guard(play: Any, cell: tuple[int, int] | None = None, **row: Any) -> dict[str, Any]:
    """One who fights beside the hero for a turn of the road, last in the order."""
    guard = {"actor_id": GUARD, "side": ALLY, "name": "Tarn", "kind": "person", "hp": 60, "max_hp": 60, "defense": 5, "armor": 0,
             "accuracy_bonus": 60, "damage_min": 2, "damage_max": 3, "initiative_bonus": 0, "status": "active",
             "status_effects": [], "role": "guard", **row, **({"cell": list(cell)} if cell else {})}
    play.combat["participants"][GUARD] = guard
    play.combat["initiative_order"].append({"actor_id": GUARD, "initiative": -50, "roll": 1, "bonus": 0})
    return guard


def _struck_by(turn: Any, actor: str) -> list[dict[str, Any]]:
    return [row for row in turn.report["other_turns"] if row.get("actor_id") == actor and "hit" in row]


# -- a fight in text goes as it did --------------------------------------------------------------------------------------
def _told(play: Play, turns: int) -> str:
    said = []
    for _ in range(turns):
        if play.combat.get("active") is not True:
            break
        report = play.turn("attack")
        said.append([[row.get(name) for name in ("kind", "actor_id", "target_id", "roll", "damage_applied", "hit")]
                     for row in report["other_turns"]])
    return hashlib.sha256(json.dumps(said, sort_keys=True).encode()).hexdigest()[:16]


@pytest.mark.parametrize(("guards", "told"), [(False, "9859cba912f18173"), (True, "00e8ea34339154c9")])
def test_a_fight_in_text_rolls_as_it_did_before_there_were_squares(guards: bool, told: str) -> None:
    """The lines were taken from the engine as it was before this plan (scenarios 15 and 29)."""
    play = Play(_met({**HAG, **CLAWS}, MIRA, count=3))
    if guards:
        _guard(play)
    assert _told(play, 8) == told


# -- everybody has a square ----------------------------------------------------------------------------------------------
def test_a_guard_with_a_bow_shoots_from_where_they_stand_and_one_with_a_sword_walks_up() -> None:
    play = _grid((2, 4), (12, 4))
    archer = _guard(play, (3, 6), name="Archer", tags=["ranged"])
    turn = play.do("end_turn")
    shots = _struck_by(turn, GUARD)
    assert shots and archer["cell"] == [3, 6] and shots[0]["target_id"] == T1
    play = _grid((2, 4), (12, 4))
    _guard(play, (3, 6))
    turn = play.do("end_turn")
    assert distance.gets_to(play.combat, GUARD, T1) and _struck_by(turn, GUARD)


def test_those_who_have_no_square_get_one_and_nobody_loses_a_turn() -> None:
    """A fight on the map open since before everybody had squares: the companions come to stand as the next command
    begins (scenario 13)."""
    play = _grid((2, 4), (12, 4))
    _guard(play)
    play.do("end_turn")
    assert play.who(GUARD).get("cell") and "attack" in {row["kind"] for row in play.combat["combat_log"] if row.get("actor_id") == GUARD}


def test_with_room_for_one_the_other_waits_and_comes_as_its_turn_does() -> None:
    """Scenario 28: the hero fells the only foe with a square, and the fight stays where it is."""
    play = _grid((0, 0), (1, 0), None, rows=[".."])
    assert distance.waiting(play.combat, T2)
    play.who(T1).update(hp=1)
    turn = play.do("attack", T1)
    assert not turn.refused and turn.open and play.who(T1)["status"] == "defeated" and "cell" not in play.who(T1)
    assert distance.on_the_grid(play.combat) and play.field.hero == (0, 0)
    play.do("end_turn")
    assert play.who(T2)["cell"] == [1, 0] and distance.on_the_grid(play.combat)
    # With no room even then, it leaves the map as the turn ends.
    play = _grid((0, 0), (1, 0), None, rows=[".."])
    play.who(T1)["hp"] = 1
    shut = ground([".."], (0, 0), people={"npc:by": (1, 0)})
    play.do("attack", T1)
    play.field = shut
    play.do("end_turn")
    assert play.combat["off_grid"] is True and "on_grid" not in play.combat


def test_a_fight_that_leaves_the_map_keeps_who_was_beside_whom_and_nothing_the_squares_gave() -> None:
    """Scenario 19."""
    play = _grid((5, 4), (6, 4))
    _guard(play, (7, 4))
    play.who(T1).update(post=[6, 4], idle=1, stooping=True)
    play.field.read(play.combat)
    assert play.who(T1)["opposite"] == [["player", GUARD]] and play.who(T1)["engaged"] == ["player", GUARD]
    distance.leave_the_grid(play.combat)
    for row in play.combat["participants"].values():
        assert not set(row) & set(distance.SQUARE_KEYS)
    assert play.who(T1)["engaged"] == ["player", GUARD]
    before = play.field.hero
    for _ in range(2):
        play.do("defend")
        assert not distance.on_the_grid(play.combat) and play.field.hero == before
    assert not any("cell" in row for row in play.combat["participants"].values())


def test_through_ones_own_and_never_through_the_other_side() -> None:
    """Scenario 10: a corridor one square wide."""
    corridor = ["#######", ".......", "#######"]
    play = _grid((0, 1), (6, 1), rows=corridor)
    _guard(play, (2, 1))
    ways = play.field.ways_of(play.combat, "player")
    assert (3, 1) in ways and (2, 1) not in ways and ways.way((3, 1)).path == ((0, 1), (1, 1), (2, 1), (3, 1))
    assert (1, 1) not in play.field.ways_of(play.combat, T1)
    assert play.do("step", to=(2, 1)).refused
    assert not play.do("step", to=(3, 1)).refused


def test_the_ground_between_the_hero_and_a_foe_is_what_bars_their_way() -> None:
    """Scenario 32: with a chasm between them it can't bar the hero, though it can get to somebody else."""
    rows = ["..#...", "..#...", "..#..."]
    play = _grid((0, 1), (4, 1), rows=rows)
    _guard(play, (5, 0))
    play.field.read(play.combat)
    assert distance.walled_off(play.combat, T1) and not distance.cut_off(play.combat, T1)
    play.who(T1)["no_escape"] = True
    left = play.do("flee")
    assert not left.refused


# -- walking away ---------------------------------------------------------------------------------------------------------
def test_a_foe_that_flees_draws_a_blow_from_each_who_reaches_it() -> None:
    """Scenario 33: of the hero and the guard beside it, in the fight's order from whoever comes next, until it falls."""
    play = _grid((5, 4), (6, 4), None)
    _guard(play, (7, 4))
    play.who(T1).update(breaking=True, hp=500, max_hp=500)
    play.combat["participants"].pop(T2)
    play.field.read(play.combat)
    turn = play.do("end_turn")
    assert [row["actor_id"] for row in turn.report["other_turns"] if "hit" in row] == [GUARD, "player"]


# -- the upgrade ----------------------------------------------------------------------------------------------------------
def _open_fight(**combat: Any) -> dict[str, Any]:
    foe = {"side": "enemy", "hp": 5, "cell": [3, 3], "in_reach": True, "engaged": []}
    return {"simulation_state": {"combat_state": {"active": True, "participants": {
        "enemy:a:1": foe, "npc:mira": {"side": "party", "hp": 5}}, **combat}}}


def test_the_upgrade_says_which_fights_are_on_the_map_and_changes_nothing_twice() -> None:
    once = upgrade_fight_squares(_open_fight())
    combat = once["simulation_state"]["combat_state"]
    assert combat["on_grid"] is True and combat["participants"]["enemy:a:1"]["cell"] == [3, 3]
    assert "cell" not in combat["participants"]["npc:mira"] and "in_reach" not in combat["participants"]["enemy:a:1"]
    assert upgrade_fight_squares(deepcopy(once)) == once
    assert "on_grid" not in upgrade_fight_squares(_open_fight(off_grid=True))["simulation_state"]["combat_state"]
    assert "on_grid" not in upgrade_fight_squares(_open_fight(active=False))["simulation_state"]["combat_state"]


def test_no_row_keeps_the_heros_reach_any_more() -> None:
    engine = Path(__file__).parents[3] / "app" / "apps" / "rpg"
    # The two others are functions of places and of wards.
    named = [path.name for path in engine.rglob("*.py") if '"in_reach"' in path.read_text(encoding="utf-8")]
    assert sorted([name for name in named if name != "distance.py"]) == ["fight_squares.py", "meeting_places.py", "wards.py"]



# -- what the screen is told (15) -----------------------------------------------------------------------------------------
def test_a_turn_tells_the_screen_no_square_and_no_way_of_fighting() -> None:
    from app.apps.rpg.rules.combat.told import ROW_PRIVATE, fight_told

    play = _grid((5, 4), (6, 4), None)
    _guard(play, (7, 4))
    play.who(T1).update(moves="press", preparing={"name": "Roar", "squares": [[5, 4]]}, powers=[{"name": "Roar"}],
                        phases=[{"at": 0.5, "moves": "surround"}], attacks=[{"name": "Slam"}])
    play.field.read(play.combat)
    play.combat["ground"] = [{"id": "fire", "cells": [[1, 1]]}]
    play.combat["combat_log"] = [{"kind": "step", "actor_id": T1, "path": [[1, 1], [2, 1]]}]
    told = fight_told(play.combat)
    for row in told["participants"].values():
        assert not ROW_PRIVATE & row.keys()
    assert not {"phases", "powers", "attacks"} & told["participants"][T1].keys()  # how it will fight later is not told
    assert told["participants"][T1]["preparing"] == {"name": "Roar"} and "ground" not in told
    assert told["combat_log"] == [{"kind": "step", "actor_id": T1}]
    assert play.who(T1)["cell"] == [6, 4]  # and the fight itself is as it was
    assert told["participants"][T1]["engaged"]  # who is beside whom is no square, and the text says it too


def test_the_grid_is_told_who_is_on_the_heros_side_and_whose_hand_gets_to_them() -> None:
    from app.apps.rpg.world.tactical_spatial import grid_turn_summary

    play = _grid((5, 4), (6, 4), (0, 0))
    _guard(play, (7, 4))
    play.field.read(play.combat)
    told = grid_turn_summary(play.document["simulation_state"], "c1", "player:c1")
    assert told["ally_actor_ids"] == [GUARD] and told["beside"] == [T1]
    assert sorted(told["hostile_actor_ids"]) == sorted([T1, T2]) and told["actor_names"][GUARD]
