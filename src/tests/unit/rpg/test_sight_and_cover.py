"""Shots in a fight on the map (docs/rpg/design/fight-tactics.md, 10): whoever shoots sees the one they shoot at or walks
to where they do, what stands before somebody covers them, and a creature with both strikes by hand beside somebody."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import MIRA, SHARP, T1, T2, TOUGH, _by, _fight, _struck, _turn
from tests.unit.rpg.test_foe_powers import Play, _met

ARCHER = {**TOUGH, "tags": ["ranged"]}
CLAW = {"name": "claw", "mode": "blow", "points": 4, "damage_min": 1, "damage_max": 1}
SPINE = {"name": "spine", "mode": "shot", "points": 4, "damage_min": 2, "damage_max": 2}
BOTH = {**SHARP, "attacks": [SPINE, CLAW]}
OPEN = ["." * 16 for _ in range(7)]


def _room(*marks: tuple[int, int, str]) -> list[str]:
    rows = [list(row) for row in OPEN]
    for x, y, mark in marks:
        rows[y][x] = mark
    return ["".join(row) for row in rows]


def _shot(play: GridFight, rows: list[dict[str, Any]]) -> dict[str, Any]:
    return next(row for row in _by(rows, T1) if "hit" in row)


@pytest.mark.parametrize(("mark", "cover"), [("c", 5), ("w", None), (".", None)])
def test_crates_before_the_hero_cover_them_and_a_pond_does_not(mark: str, cover: int | None) -> None:
    """Scenario 8."""
    play = _fight(_room((4, 3, mark)), (3, 3), {}, (12, 3), foe=ARCHER)
    open_ground = _fight(OPEN, (3, 3), {}, (12, 3), foe=ARCHER)
    turn = play.do("end_turn")
    struck, bare = _shot(play, turn.report["other_turns"]), _shot(open_ground, _turn(open_ground))
    assert struck.get("cover") == cover and struck["target_defense"] == bare["target_defense"] + (cover or 0)
    assert ("you behind cover" in " ".join(describe_combat_exchange(turn.report))) is bool(cover)


def test_a_shooter_without_sight_walks_to_where_it_has_it_and_shoots() -> None:
    play = _fight(_room(*((8, y, "#") for y in range(0, 5))), (3, 1), {}, (10, 2), foe=ARCHER)
    turn = play.do("end_turn")
    rows, turns = turn.report["other_turns"], 1
    assert (rows[0]["kind"], rows[0]["how"], rows[0]["target_id"]) == ("step", "to_see", "player")
    assert "moves to get you in sight" in " ".join(describe_combat_exchange(turn.report))
    while not _struck(rows, T1):
        rows, turns = _turn(play), turns + 1
    assert turns <= 3 and not distance.gets_to(play.combat, T1, "player")
    assert play.field.shot(play.combat, T1, "player") is not None


def test_two_archers_with_a_wall_between_them_come_to_shoot() -> None:
    """Scenario 21."""
    walls = _room(*((7, y, "#") for y in range(1, 6)))
    play = _fight(walls, (0, 3), {MIRA: {"cell": (3, 3), "role": "hunter", "shoots": True}}, (12, 3), foe=ARCHER)
    play.document["simulation_state"]["world_model"]["npcs"][MIRA].update(
        items=[{"item_id": "bow", "name": "Bow", "tags": ["ranged"], "quantity": 1}], equipment={"weapon": "bow"})
    shots: list[str] = []
    for _ in range(5):
        rows = _turn(play)
        shots += _struck(rows, MIRA) + _struck(rows, T1)
    assert shots


def test_a_shooter_goes_for_somebody_it_sees() -> None:
    walls = _room(*((5, y, "#") for y in range(0, 5)))
    play = _fight(walls, (3, 1), {MIRA: {"cell": (9, 5), "role": "baker"}}, (12, 1), foe={**ARCHER, "tactics": "weakest"})
    play.who("player")["hp"] = 1
    rows = _turn(play)
    assert {row["target_id"] for row in _by(rows, T1)} == {MIRA} and any("hit" in row for row in _by(rows, T1))


def test_a_creature_with_both_shoots_from_afar_and_uses_its_claws_beside_somebody() -> None:
    play = _fight(OPEN, (3, 3), {}, (9, 3), foe=BOTH)
    assert {row["damage_applied"] for row in _by(_turn(play), T1) if row.get("hit")} == {2}
    beside = _fight(OPEN, (3, 3), {}, (4, 3), foe=BOTH)
    blows = [row for row in _by(_turn(beside), T1) if row.get("hit")]
    assert {row["damage_applied"] for row in blows} == {1} and not any(row.get("edge") for row in blows)
    assert play.who(T1)["cell"] == [9, 3]


def test_the_authors_order_settles_among_those_that_fit() -> None:
    row = {"attacks": [SPINE, {**CLAW, "name": "bite", "a_turn": 1}, CLAW, {**SPINE, "name": "quill"}]}
    assert [one["name"] for one in points.attacks_used(row, 8, shoots=False)] == ["bite", "claw"]
    assert [one["name"] for one in points.attacks_used(row, 4, shoots=True)] == ["spine"]
    assert points.least_blow(row) == 4 and distance.ranged_foe(row) and distance.strikes_too(row)


def test_in_a_text_fight_it_uses_its_claws_on_whoever_it_is_engaged_with() -> None:
    play = Play(_met({**BOTH, "tactics": "weakest"}, MIRA))
    foe = next(one for one in play.combat["participants"] if one.startswith("enemy:"))
    play.combat["participants"][foe]["engaged"] = []
    struck = [row for row in play.turn()["other_turns"] if row.get("actor_id") == foe and row.get("hit")]
    assert {row["damage_applied"] for row in struck} == {2}
    play.combat["participants"][foe]["engaged"] = ["player"]
    play.combat["participants"][MIRA]["hp"] = 1  # whom its tactics would choose
    struck = [row for row in play.turn()["other_turns"] if row.get("actor_id") == foe and row.get("hit")]
    assert {row["target_id"] for row in struck} == {"player"} and {row["damage_applied"] for row in struck} == {1}


def test_the_grid_says_what_cover_each_square_gives_from_those_who_shoot() -> None:
    play = _fight(_room((4, 3, "c")), (3, 5), {}, (12, 3), None, foe=ARCHER)
    everywhere = [(x, y) for x in range(16) for y in range(7)]

    def marks() -> dict[tuple[int, int], str]:
        offered = play.field.choices(play.combat, most=8, blow=4, reach=1, shoots=False, seen=everywhere, known=everywhere)
        return {tuple(one["cell"]): one["cover"] for one in offered["squares"]}

    assert (marks()[3, 3], marks()[3, 1]) == ("full", "none")
    play.who(T1).pop("tags")
    assert set(marks().values()) == {"none"}  # nobody shoots
    assert T2 in play.combat["participants"]
