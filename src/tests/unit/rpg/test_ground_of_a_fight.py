"""What a power leaves on the ground of a fight, and whom it sends back (docs/rpg/design/fight-tactics.md, 12)."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import CombatEnded
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import afflictions, companion_powers, foe_powers, leftovers
from app.apps.rpg.rules.powers.leavings import leaves_of
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import BACK, FRONT, ROOM, SHARP, T1, T2, TOUGH, _by, _fight, _say, _turn
from tests.unit.rpg.test_foe_powers import BRAM, MIRA
from tests.unit.rpg.test_powers import _ability, _hits

STAYS = {**TOUGH, "moves": "hold"}
HITTER = {**SHARP, "moves": "press"}


def _leaves(name: str, **leaves: Any) -> dict[str, Any]:
    return _ability(name, harm=None, carried_by=None, rolls_with=None, effect_ops=[], range=12, leaves=leaves)


WALL = _leaves("Wall of Ash", kind="barrier", turns=3, squares=2, health=10)
FIRE = _leaves("Bed of Coals", kind="hazard", turns=3, harm="heat", damage_min=2, damage_max=2)
WIDE = _leaves("Field of Coals", kind="hazard", turns=3, squares="burst", harm="heat", damage_min=2, damage_max=2)
SHOVE = _ability("Gust", harm="shock", pushes=2)


def _cast(play: GridFight, row: dict[str, Any], target: str = "", **more: Any) -> Any:
    return play.do("ability", target, ability=ability_use.in_fight(row), ability_name=row["name"], cost=4, **more)


def _on(play: GridFight) -> set[tuple[int, int]]:
    return {cell for row in leftovers.lying(play.combat) for cell in leftovers.cells(row)}


def _lit(play: GridFight, *cells: tuple[int, int], by: str = "player", **more: Any) -> None:
    """A hazard already there."""
    leaves = leaves_of({"leaves": {**FIRE["leaves"], **more}})
    assert leaves is not None
    leftovers.lay(play.combat, leaves, by=by, power="coals", name="Bed of Coals", on=cells)
    play.field.read(play.combat)


def _burnt(rows: list[dict[str, Any]], who: str) -> list[int]:
    return [row["damage_applied"] for row in _by(rows, who) if row.get("kind") == "ground_harm"]


# -- a barrier -----------------------------------------------------------------------------------------------------------
def test_a_barrier_shuts_a_doorway_and_fills_a_passage() -> None:
    """Scenario 37."""
    door = ["............", "............", "######.#####", "............", "............"]
    play = _fight(door, (6, 4), {}, (6, 0), foe=TOUGH)
    assert set(play.field.barrier_on(play.combat, (6, 2), 2, "across")) == {(6, 2)}
    two = ["............", "############", "............", "............", "############"]
    play = _fight(two, (2, 2), {}, (9, 2), foe=TOUGH)
    for middle in ((5, 2), (5, 3)):
        assert set(play.field.barrier_on(play.combat, middle, 2, "down")) == {(5, 2), (5, 3)}
    turn = _cast(play, WALL, to=(5, 3), turned="down")
    assert not turn.refused and _on(play) == {(5, 2), (5, 3)}
    assert any("Your Wall of Ash stands across 2 squares." in line for line in turn.lines), turn.lines


def test_a_barrier_grows_the_other_way_round_whoever_is_there_and_never_on_them() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (7, 4), "role": FRONT}}, (12, 4), foe=TOUGH)
    assert set(play.field.barrier_on(play.combat, (6, 4), 2, "across")) == {(5, 4), (6, 4)}
    left = play.left
    assert "isn't free" in _cast(play, WALL, to=(7, 4)).lines[0] and play.left == left and not play.combat.get("ground")


def test_the_hero_shields_where_they_name_no_square_and_nobody_with_a_foe_before_them() -> None:
    way = ["....#.......", "....#.......", "............", "............", "############"]
    play = _fight(way, (2, 2), {}, (8, 2), foe=TOUGH)
    assert not _cast(play, WALL).refused and _on(play) in ({(column, 2), (column, 3)} for column in range(3, 8))
    assert play.field.shut_out(play.combat, T1)
    play = _fight(ROOM, (2, 4), {}, (3, 4), foe=TOUGH)
    refused = _cast(play, WALL)
    assert refused.refused and "a foe is before you already" in refused.lines[0]


def test_a_foe_shut_out_strikes_the_barrier_until_it_gives_way() -> None:
    """Scenarios 16 and 25."""
    lane = ["############", "............", "############"]
    play = _fight(lane, (1, 1), {}, (6, 1), foe={**HITTER, "damage_min": 6, "damage_max": 6})
    assert not _cast(play, WALL, to=(3, 1), turned="down").refused and _on(play) == {(3, 1)}
    assert play.combat["participants"][T1].get("cut_off") or play.field.shut_out(play.combat, T1)
    did, turns = _turn(play), 1
    struck = [row for row in _by(did, T1) if row.get("kind") == "barrier_struck"]
    assert struck and struck[0]["damage_applied"] == 6 and not [row for row in _by(did, T1) if "target_id" in row and "hit" in row]
    while _on(play):
        did, turns = _turn(play), turns + 1
    assert any(row.get("gone") for row in _by(did, T1)) and turns == 2
    assert not play.field.shut_out(play.combat, T1)


def test_what_lies_there_goes_after_its_rounds_and_a_new_one_takes_the_olds_place() -> None:
    play = _fight(ROOM, (2, 4), {}, (20, 4), foe=STAYS)
    began = play.combat["round"]
    assert not _cast(play, WALL, to=(10, 4)).refused
    _turn(play)
    assert not _cast(play, WALL, to=(10, 7)).refused and {row for _, row in _on(play)} == {7}
    again = play.combat["round"]
    while _on(play):
        did = _turn(play)
    assert play.combat["round"] == again + 3 > began and [row for row in did if row.get("kind") == "ground_gone"]


def test_a_companion_told_to_use_a_wall_shields_the_one_named_and_never_does_by_herself() -> None:
    party = {MIRA: {"cell": (2, 6), "role": BACK, "level": 7, "powers": [deepcopy(WALL)]}}
    play = _fight(ROOM, (2, 4), party, (9, 4), foe=STAYS)
    assert companion_powers.chosen(play.document["simulation_state"], play.combat, MIRA, "stands", T1, 8, ground=play.field) is None
    given = _say(play, MIRA, f"power:{WALL['ability_id']}")
    assert "before you" in " ".join(given.lines)
    did = _turn(play)
    assert [row["lies"] for row in _by(did, MIRA) if row.get("kind") == "ground_laid"] == ["barrier"] and len(_on(play)) == 2
    near = _fight(ROOM, (2, 4), party, (3, 4), foe=STAYS)
    refused = near.document["simulation_state"]
    assert _say(near, MIRA, f"power:{WALL['ability_id']}").refused and refused is near.document["simulation_state"]


# -- a hazard ------------------------------------------------------------------------------------------------------------
def test_whoever_begins_their_turn_in_it_is_harmed_once_and_steps_out_to_where_they_strike_from() -> None:
    """Scenario 38."""
    play = _fight(ROOM, (2, 1), {MIRA: {"cell": (8, 5), "role": FRONT}}, (10, 5), foe=STAYS)
    _lit(play, (8, 5), by=T1)
    did = _turn(play)
    assert _burnt(did, MIRA) == [2] and tuple(play.who(MIRA)["cell"]) != (8, 5)
    assert [row for row in _by(did, MIRA) if "hit" in row], "she strikes from beside it"
    corner = [".........", ".........", "#######.#", "#######..", "#######.#", "........."]
    held = _fight(corner, (2, 1), {MIRA: {"cell": (7, 3), "role": FRONT}}, (8, 3), foe=STAYS)
    _lit(held, *((7, row) for row in range(2, 5)), by=T1)
    assert _burnt(_turn(held), MIRA) == [2] and tuple(held.who(MIRA)["cell"]) == (7, 3)  # out of it is out of its reach
    told = _fight(ROOM, (2, 1), {MIRA: {"cell": (8, 5), "role": FRONT}}, (14, 5), foe=STAYS)
    _lit(told, (8, 5), by=T1)
    _say(told, MIRA, "stay")
    assert _burnt(_turn(told), MIRA) == [2] and tuple(told.who(MIRA)["cell"]) == (8, 5)


def test_a_foe_in_the_heros_fire_is_harmed_twice_over_two_turns_and_comes_out_of_it() -> None:
    play = _fight(ROOM, (2, 4), {}, (12, 4), foe=HITTER)
    assert not _cast(play, FIRE, T1).refused and _on(play) == {(12, 4)}
    did = _turn(play)
    assert _burnt(did, T1) == [4]  # what is written as a number and harms a foe is doubled
    assert tuple(play.who(T1)["cell"]) != (12, 4) and not _burnt(_turn(play), T1)
    lane = _fight(["############", "............", "############"], (1, 1), {}, (2, 1), foe=STAYS)
    _lit(lane, *((x, 1) for x in range(2, 12)))
    assert [_burnt(_turn(lane), T1), _burnt(_turn(lane), T1)] == [[4], [4]]


def test_one_untouched_by_it_takes_nothing_and_one_resisting_half() -> None:
    def harm(**row: Any) -> list[int]:
        play = _fight(ROOM, (2, 4), {}, (12, 4), foe={**STAYS, **row})
        _lit(play, (12, 4), damage_min=4, damage_max=4)
        return _burnt(_turn(play), T1)

    assert harm() == [8] and harm(harm={"untouched": ["heat"]}) == [] and harm(harm={"resists": ["heat"]}) == [4]


def test_the_heros_fire_under_one_of_their_own_asks_first() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (8, 4), foe=TOUGH)
    asked = _cast(play, WIDE, to=(8, 4))
    assert asked.refused and asked.catching == (MIRA,) and not play.combat.get("ground")
    assert not _cast(play, WIDE, to=(8, 4), confirmed=(MIRA,)).refused and len(_on(play)) == 9


def test_the_hero_walks_through_a_fire_and_is_harmed_once() -> None:
    play = _fight(["############", "............", "############"], (1, 1), {}, (11, 1), foe=STAYS)
    _lit(play, (3, 1), (4, 1), by=T1)
    before = play.who("player")["hp"]
    turn = play.do("step", to=(6, 1))
    assert [row.get("kind") for row in turn.report["hero_did"]].count("ground_harm") == 1
    assert play.who("player")["hp"] == before - 2 and any("Bed of Coals takes 2 from you" in line for line in turn.lines), turn.lines


def test_a_companion_lays_a_hazard_by_herself_but_not_where_it_would_take_her_own() -> None:
    def chosen(bram: tuple[int, int]) -> Any:
        party = {MIRA: {"cell": (3, 6), "role": BACK, "level": 7, "powers": [deepcopy(WIDE)]}, BRAM: {"cell": bram, "role": FRONT}}
        play = _fight(ROOM, (2, 4), party, (8, 4), foe=STAYS)
        return companion_powers.chosen(play.document["simulation_state"], play.combat, MIRA, "stands", T1, 8, ground=play.field)

    assert chosen((14, 8)) is not None and chosen((8, 5)) is None


# -- pushing -------------------------------------------------------------------------------------------------------------
def test_a_blow_pushes_whoever_it_hits_into_the_fire_and_not_one_that_is_bigger() -> None:
    play = _fight(ROOM, (2, 4), {}, (3, 4), foe=STAYS)
    _lit(play, (4, 4))
    turn = _cast(play, SHOVE, T1)
    kinds = [row.get("kind") for row in turn.report["hero_did"] if row.get("kind") in {"pushed", "ground_harm"}]
    assert tuple(play.who(T1)["cell"]) == (5, 4) and kinds == ["pushed", "ground_harm"], turn.lines
    assert not any(row.get("free") for row in turn.report["hero_did"])
    big = _fight(ROOM, (2, 4), {}, (3, 4), foe={**STAYS, "size": 2})
    _cast(big, SHOVE, T1)
    assert tuple(big.who(T1)["cell"]) == (3, 4)
    wall = _fight([".....", ".....", "....#", ".....", "....."], (2, 2), {}, (3, 2), foe=STAYS)
    _cast(wall, SHOVE, T1)
    assert tuple(wall.who(T1)["cell"]) == (3, 2)


def test_a_burst_sends_everyone_it_hits_straight_away_from_its_middle() -> None:
    blast = _ability("Blast", shape="burst", harm="blast", pushes=2)
    play = _fight(ROOM, (2, 4), {}, (9, 4), (7, 4), foe=STAYS)
    _cast(play, blast, to=(8, 4))
    assert tuple(play.who(T1)["cell"]) == (11, 4) and tuple(play.who(T2)["cell"]) == (5, 4)


# -- where there are no squares ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", [WALL, FIRE])
def test_with_no_squares_it_is_refused_and_nothing_is_paid(row: dict[str, Any]) -> None:
    play = _fight(ROOM, (2, 4), {}, (8, 4), foe=TOUGH)
    play.combat.pop("on_grid")
    left = play.left
    from app.apps.rpg.rules.combat.fight import fight

    turn = fight(play.document["simulation_state"], action="ability", target_ref=T1, turn_key="t", field=None,
                 ability=ability_use.in_fight(row), ability_name=row["name"], cost=4)
    assert turn is not None and turn.refused and turn.lines == [f"There is no ground marked out in this fight for {row['name']} to lie on."]
    assert play.left == left


def test_the_map_lost_takes_what_lay_on_it_and_says_so() -> None:
    """Scenario 14."""
    from app.apps.rpg.rules.combat.fight import fight

    play = _fight(ROOM, (2, 4), {}, (8, 4), foe=TOUGH)
    assert not _cast(play, WALL, to=(5, 4)).refused
    turn = fight(play.document["simulation_state"], action="end_turn", turn_key="t", field=None)
    assert turn is not None and "The fight moves on, and what Wall of Ash had left on the ground is behind you." in turn.lines
    document, _ = reduce(play.document, turn.changes)
    assert "ground" not in document["simulation_state"]["combat_state"]


def test_nothing_lies_there_once_the_fight_is_over() -> None:
    play = _fight(ROOM, (2, 4), {}, (8, 4), foe=TOUGH)
    _cast(play, WALL, to=(5, 4))
    document, _ = reduce(play.document, [CombatEnded(outcome="victory")])
    assert "ground" not in document["simulation_state"]["combat_state"]


# -- the foes' -----------------------------------------------------------------------------------------------------------
def test_a_foes_wide_hazard_is_prepared_on_squares_it_marks_and_lies_there_when_it_comes() -> None:
    coals = {**{key: WIDE[key] for key in ("ability_id", "name", "power", "leaves")}, "range": 12, "points": 4}
    play = _fight(ROOM, (2, 4), {}, (8, 4), foe={**STAYS, "powers": [coals]})
    assert foe_powers.begins(play.combat, play.field, T1, "player") is not None
    foe_powers.begin(play.combat, play.field, T1, "player", 0)
    marked = {tuple(cell) for cell in play.who(T1)["preparing"]["squares"]}
    assert (2, 4) in marked
    did = _turn(play)
    assert [row["lies"] for row in _by(did, T1) if row.get("kind") == "ground_laid"] == ["hazard"] and _on(play) == marked


def test_afflicted_so_that_they_cant_move_they_stay_in_it() -> None:
    play = _fight(ROOM, (2, 1), {MIRA: {"cell": (8, 5), "role": FRONT}}, (14, 5), foe=STAYS)
    _lit(play, (8, 5), by=T1)
    assert afflictions.land(play.combat, MIRA, "pinned", source_id=T1) == "landed"
    assert _burnt(_turn(play), MIRA) == [2] and tuple(play.who(MIRA)["cell"]) == (8, 5)


def test_it_hits_as_any_other_and_leaves_its_fire_under_the_one_struck() -> None:
    bolt = _ability("Meteor", leaves=FIRE["leaves"])
    play = _fight(ROOM, (2, 4), {}, (8, 4), foe=STAYS)
    turn = _cast(play, bolt, T1)
    assert [row["target_id"] for row in _hits(turn)] == [T1] and _on(play) == {(8, 4)}
