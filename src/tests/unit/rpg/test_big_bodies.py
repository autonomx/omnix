"""Creatures of more squares than one, with a longer reach or another pace (docs/rpg/design/fight-tactics.md, 9)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.combat.habits import fitted, of_creature
from app.apps.rpg.world.tactical_spatial import fighters_on_grid
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import FRONT, ROOM, SHARP, T1, _by, _fight, _flanked, _struck, _turn
from tests.unit.rpg.test_foe_powers import MIRA

OGRE = {**SHARP, "moves": "press", "size": 2, "reach": 2}
#        012345678901234567
DOOR = ["......##..........", "......##..........", "..................", "......##..........", "......##..........", "......##.........."]


def _squares(play: GridFight, who: str = T1) -> set[tuple[int, int]]:
    return set(play.field.body(play.combat, who))


def _stooped(play: GridFight) -> tuple[list[dict[str, Any]], tuple[int, int]]:
    """The turns up to the one it stoops in, and where it then stands."""
    for _ in range(4):
        did = _turn(play)
        if play.who(T1).get("stooping"):
            return did, tuple(play.who(T1)["cell"])
    raise AssertionError("it never stooped")


def test_at_a_narrow_door_a_big_one_stoops_and_stands_up_beyond_it() -> None:
    """Scenario 9."""
    ways = set()
    for _ in range(3):
        play = _fight(DOOR, (1, 4), {}, (9, 0), foe=OGRE)
        did, cell = _stooped(play)
        assert [row["kind"] for row in _by(did, T1) if row.get("kind") == "stoops"] == ["stoops"]
        assert len(_squares(play)) == 1
        ways.add(cell)
    assert len(ways) == 1
    _turn(play)
    assert not play.who(T1).get("stooping") and len(_squares(play)) == 4
    assert all(cell[0] < 6 for cell in _squares(play))


def test_a_blow_at_one_that_stoops_has_an_edge() -> None:
    play = _fight(ROOM, (5, 4), {}, (6, 4), foe=OGRE)
    play.who(T1)["stooping"] = True
    play.field.read(play.combat)
    turn = play.do("attack", T1)
    assert _flanked(turn.report)


def test_it_strikes_two_squares_off_who_shoots_back_unhindered_and_when_they_step_away() -> None:
    play = _fight(ROOM, (4, 4), {}, (6, 4), foe=OGRE)
    assert distance.gets_to(play.combat, T1, "player") and not distance.gets_to(play.combat, "player", T1)
    assert play.who(T1)["engaged"] == []  # so a shot of the hero's has no disadvantage
    assert _struck(_turn(play), T1)[:1] == ["player"] and tuple(play.who(T1)["cell"]) == (6, 4)
    assert play.field.leaves(play.combat, [(4, 4), (3, 4)]) == [(T1,)]
    turn = play.do("step", to=(3, 4), confirmed=(T1,))
    assert [row["target_id"] for row in turn.report["hero_did"] if row.get("early")] == ["player"]


def test_a_companion_beside_any_of_its_squares_is_beside_it() -> None:
    play = _fight(ROOM, (1, 1), {MIRA: {"cell": (8, 5), "role": FRONT}}, (6, 4), foe=OGRE)
    assert MIRA in play.who(T1)["engaged"]


@pytest.mark.parametrize("pace, squares", [("", 6), ("quick", 12), ("slow", 3)])
def test_a_quick_one_goes_twice_as_far_and_a_slow_one_half(pace: str, squares: int) -> None:
    play = _fight(["." * 40] * 3, (1, 1), {}, (35, 1), foe={**SHARP, "moves": "press", **({"pace": pace} if pace else {})})
    most = distance.at_pace(pace, 6)
    assert most == squares
    ways = play.field.ways_of(play.combat, T1, most=6)
    assert min(cell[0] for cell in ways) == 35 - squares


def test_only_what_is_not_usual_is_written_on_its_row() -> None:
    assert not {"size", "reach", "pace"} & set(fitted(of_creature({"size": 1, "reach": 1, "pace": "ordinary"})))
    big = fitted(of_creature({"size": 3}))
    assert (big["size"], big["reach"]) == (3, 2)
    assert "reach" not in fitted(of_creature({"size": 2, "reach": 1}))
    assert fitted(of_creature({"archetype": "skirmisher"}))["pace"] == "quick"
    assert "pace" not in fitted(of_creature({"archetype": "skirmisher", "pace": "ordinary"}))


def test_the_map_shows_its_whole_body_and_one_square_as_it_stoops() -> None:
    play = _fight(ROOM, (1, 1), {}, (6, 4), foe=OGRE)
    (ogre,) = [actor for actor in fighters_on_grid(play.field.snapshot, play.combat).actors if actor.actor_id == T1]
    assert (ogre.footprint_width, ogre.footprint_height) == (2, 2)
    play.who(T1)["stooping"] = True
    (ogre,) = [actor for actor in fighters_on_grid(play.field.snapshot, play.combat).actors if actor.actor_id == T1]
    assert (ogre.footprint_width, ogre.footprint_height) == (1, 1)
