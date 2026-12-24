"""The fight on the hero's map (docs/rpg/design/action-points.md, 4 and 6; edge-reactions-and-sustain.md, 3): who stands
beside whom by the squares, what a way costs, the blows of a foe left behind, stepping clear, closing and charging, and how
foes walk, run and take the field (``world/tactical_field.py``)."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import HpChanged
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.fighters import hero_hp
from tests.support.rpg_grid import GridFight, ground
from tests.unit.rpg.test_fight import TROLL, _document
from tests.unit.rpg.test_fight_distance import ARROWS

T1, T2 = "enemy:creature-troll:1", "enemy:creature-troll:2"
OPEN = ["." * 24 for _ in range(9)]
# Sure to hit and barely to hurt, so what is counted is who strikes.
SOFT = {**TROLL, "defense": -20, "accuracy_bonus": 60}
SPEAR = {"item_id": "item:spear", "name": "Ash Spear", "equipment": {"slot": "main_hand", "stats": {
    "damage_min": 1, "damage_max": 6, "range": 2}}, "gear": {"definition_id": "def:ash_spear", "kind": "polearm",
    "slot": "main_hand", "table": [{"from": 1, "to": 20, "stats": {"damage_min": 1, "damage_max": 6, "range": 2}}]}}
BOW = {"item_id": "item:bow", "name": "Hunting Bow", "tags": ["weapon", "ranged"], "equipment": {"slot": "main_hand"},
       "gear": {"definition_id": "def:hunting_bow", "kind": "bow", "slot": "main_hand", "handling": ["two_handed", "ranged"],
                "table": [{"from": 1, "to": 20, "stats": {"damage_min": 1, "damage_max": 6, "range": 4}}]}}


def _grid(hero: tuple[int, int], *cells: tuple[int, int] | None, rows: list[str] = OPEN, foe: dict[str, Any] = SOFT,
          dexterity: int = 10, holding: dict[str, Any] | None = None, hp: int = 50) -> GridFight:
    document = _document(hp=hp)
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"]["creatures"]["creature:troll"] = foe
    simulation["player_state"]["stats"] = {"dexterity": dexterity}
    if holding:
        simulation["player_state"]["inventory_state"].update(items=[deepcopy(holding), deepcopy(ARROWS)],
                                                             equipment={"main_hand": holding["item_id"]})
    met = fight(simulation, action="confront", target_ref="troll", turn_key="0")
    assert met is not None
    document, _ = reduce(document, met.changes)
    combat = document["simulation_state"]["combat_state"]
    for index in range(2, len(cells) + 1):  # more of the same beside it
        row = {**deepcopy(combat["participants"][T1]), "actor_id": f"enemy:creature-troll:{index}"}
        combat["participants"][row["actor_id"]] = row
        combat["initiative_order"].append({"actor_id": row["actor_id"], "initiative": -index, "roll": 1, "bonus": 0})
    return GridFight(document, rows, hero, {f"enemy:creature-troll:{index}": cell for index, cell in enumerate(cells, 1)})


def _blows(turn: Any, kind: str = "") -> list[dict[str, Any]]:
    rows = [*turn.report.get("hero_did", ()), *turn.report["other_turns"]]
    return [row for row in rows if row.get("target_id") == "player" and "hit" in row and (not kind or row.get(kind))]


# -- beside, and in reach ------------------------------------------------------------------------------------------------
def test_who_stands_beside_the_hero_is_what_the_squares_say() -> None:
    play = _grid((5, 4), (6, 5), (8, 4))
    play.do("step", to=(5, 3))  # the first foe's reach is left at (5, 3): asked about
    turn = play.do("step", to=(6, 4))
    assert turn.open and play.who(T1)["engaged"] == ["player"] and play.who(T2)["engaged"] == []
    assert play.left == 7  # one square


def test_a_walls_corner_keeps_two_squares_apart() -> None:
    rows = ["....", ".#..", "..#.", "...."]  # (1, 2) and (2, 1) touch only over two walls' corner
    drawn = ground(rows, (1, 2))
    assert not drawn.touches((1, 2), (2, 1)) and not drawn.sees((1, 2), (2, 1))
    open_corner = ground(["....", "....", "..#.", "...."], (1, 2))
    assert open_corner.touches((1, 2), (2, 1))  # one open side is enough


def test_a_foe_out_of_reach_is_not_struck_and_a_spear_reaches_two_squares() -> None:
    refused = _grid((5, 4), (7, 4)).do("attack")
    assert refused.refused and "reach" in refused.lines[0]
    struck = _grid((5, 4), (7, 4), holding=SPEAR).do("attack")
    assert not struck.refused and struck.report["hit"] is not None


def test_a_shot_needs_sight_and_range_and_is_less_true_beside_a_foe() -> None:
    wall = ["......", "..#...", "......"]
    assert _grid((0, 1), (4, 1), rows=wall, holding=BOW).do("attack").refused
    assert "reaches 4" in _grid((0, 4), (9, 4), holding=BOW).do("attack").lines[0]
    shot = _grid((0, 4), (4, 4), holding=BOW).do("attack")
    assert not shot.refused
    pressed = _grid((3, 4), (4, 4), holding=BOW).do("attack")
    assert {"label": "Engaged", "value": -2} in pressed.report["rolls"][0]["terms"]


# -- a way, and what it costs --------------------------------------------------------------------------------------------
def test_a_square_costs_a_point_and_difficult_ground_two_and_a_diagonal_no_more() -> None:
    rows = ["......", "..~~..", "......"]
    drawn = ground(rows, (0, 1))
    assert drawn.way_to({"participants": {}}, (1, 2)).cost == 1
    assert drawn.ways((1, 1), most=8).cost((2, 1)) == 2
    assert drawn.way_to({"participants": {}}, (4, 1)).cost == 4  # round the mud by the corners, not through it


def test_a_way_never_cuts_a_corner_or_goes_over_someone() -> None:
    rows = [".....", "..#..", "....."]
    way = ground(rows, (1, 1)).way_to({"participants": {}}, (3, 1))
    assert way.cost == 4 and (2, 1) not in way.path and len(way.path) == 5
    corridor = ground(["#####", ".....", "#####"], (0, 1))
    standing = {"participants": {"enemy:x": {"side": "enemy", "hp": 5, "cell": [2, 1]}}}
    assert corridor.way_to(standing, (4, 1)) is None


def test_a_walk_the_points_do_not_pay_for_is_refused_with_its_price() -> None:
    play = _grid((2, 4), (20, 4))
    before = deepcopy(play.document)
    refused = play.do("step", to=(12, 4))
    assert refused.refused and "That takes 10 points, and you have 8" in refused.lines[0] and play.document == before


# -- walking away, and stepping clear ------------------------------------------------------------------------------------
def test_leaving_a_foes_reach_is_asked_first_and_draws_its_next_turns_blow() -> None:
    play = _grid((5, 4), (6, 4))
    asked = play.do("step", to=(2, 4))
    assert asked.refused and asked.asks == (T1,) and asked.lines == ["The Troll will strike as you go. Go anyway?"]
    went = play.do("step", to=(2, 4), confirmed=(T1,))
    assert len(_blows(went, "early")) == 1 and went.open and play.left == 5
    assert play.who(T1)["struck_early"] is True
    ended = play.do("end_turn")
    assert not _blows(ended)  # it closed in, and its blow was spent
    assert play.who(T1)["engaged"] == ["player"] and "struck_early" not in play.who(T1)
    assert len(_blows(play.do("end_turn"))) == 1  # and the turn after that it strikes


def test_a_foe_of_many_attacks_makes_them_all_as_the_hero_leaves() -> None:
    claws = {**SOFT, "attacks": [{"name": "claw", "points": 2, "damage_min": 1, "damage_max": 1}]}
    play = _grid((5, 4), (6, 4), foe=claws)
    assert len(_blows(play.do("step", to=(2, 4), confirmed=(T1,)), "early")) == 4
    assert len(_blows(play.do("end_turn"))) == 0


def test_a_step_within_a_foes_reach_draws_nothing_and_leaving_twice_draws_one() -> None:
    play = _grid((5, 4), (6, 4), dexterity=14)
    assert not _blows(play.do("step", to=(5, 5)))
    assert len(_blows(play.do("step", to=(4, 5), confirmed=(T1,)))) == 1
    play.do("step", to=(5, 5))
    again = play.do("step", to=(4, 5))
    assert not again.refused and not _blows(again)


def test_a_hero_brought_down_as_they_leave_lies_where_they_were() -> None:
    play = _grid((5, 4), (6, 4), foe={**SOFT, "damage_min": 90, "damage_max": 90})
    fell = play.do("step", to=(2, 4), confirmed=(T1,))
    assert fell.ended == "defeat" and len(fell.path) <= 1


@pytest.mark.parametrize(("action", "asked"), [("step", {"to": (6, 4)}), ("close_in", {"target": T2}), ("charge", {"target": T2})])
def test_a_hero_brought_down_with_a_companion_standing_does_no_more_and_the_rest_fight_on(action: str, asked: dict) -> None:
    """They walk no farther and strike no one; the fight is played to its end without them, and they come round."""
    play = _grid((8, 4), (9, 4), (4, 4), foe={**SOFT, "damage_min": 90, "damage_max": 90})
    simulation = play.document["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:ally": {"name": "Ash", "role": "guard"}}
    simulation["player_state"]["party_state"] = {"companions": [{"npc_id": "npc:ally", "name": "Ash", "hp": 9000, "max_hp": 9000}]}
    play.combat["participants"]["npc:ally"] = {
        "actor_id": "npc:ally", "side": "party", "name": "Ash", "hp": 9000, "max_hp": 9000, "armor": 0, "defense": 10,
        "initiative_bonus": 0, "status": "active", "status_effects": [], "member": True}
    play.combat["initiative_order"].append({"actor_id": "npc:ally", "initiative": -9, "roll": 1, "bonus": 0})
    fell = play.do(action, confirmed=(T1,), **asked)
    mine = [row for row in fell.report["hero_did"] if row.get("actor_id") == "player"]
    assert not fell.open and not mine and len(fell.path) <= 1
    assert fell.ended in {"victory", "foe_fled", "fled"} and "You come round, wounded." in fell.lines
    after = play.document["simulation_state"]
    assert hero_hp(after)[0] == 1 and [row["kind"] for row in after["player_state"]["conditions"]] == ["wounded"]


def test_a_fight_no_one_can_end_over_a_fallen_hero_is_left(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.combat import others

    monkeypatch.setattr(others, "_turn_of", lambda *_, **__: "")  # both sides miss for ever
    play = _grid((5, 4), (9, 4))
    play.document, _ = reduce(play.document, [HpChanged(delta=-50)])
    play.combat["participants"]["npc:ally"] = {"actor_id": "npc:ally", "side": "party", "name": "Ash", "hp": 5, "max_hp": 5,
                                               "status": "active", "status_effects": []}
    troll = play.who(T1)
    troll.update(recovers=0.0, hp=3)
    left = play.do("attack")  # a fight saved with the hero down is played on too, whatever is asked
    assert left.ended == "fled" and "Your companions carry you out of the fight." in left.lines
    assert play.combat["left"] == {"creature:troll": troll["hp"]}  # a boss that regains nothing is kept as it was left


def test_stepping_clear_draws_no_blow_and_takes_the_turn() -> None:
    play = _grid((5, 4), (6, 4))
    clear = play.do("step_clear")
    assert not clear.open and not _blows(clear, "early") and clear.lines[0].startswith("You step clear")
    assert len(clear.path) == 2  # the nearest square out of reach
    assert len(_blows(clear)) == 1  # it catches up over one square and strikes: as standing and fighting
    far = _grid((5, 4), (6, 4))
    went = far.do("step_clear", to=(1, 4))  # four points' squares: past where it can walk and strike
    assert not _blows(went)
    late = _grid((5, 4), (6, 4))
    late.do("attack")
    assert late.do("step_clear").refused


# -- what the hero's grid marks (action-points.md, 8) -------------------------------------------------------------------
def _marked(play: GridFight, *, seen=None, most: int | None = None, **how: Any) -> tuple[dict[tuple[int, int], dict[str, Any]], list[str]]:
    every = set(play.field.ground)
    marked = play.field.choices(play.combat, most=play.left if most is None else most, seen=every if seen is None else seen,
                                known=every, **{"blow": 4, "reach": 1, "shoots": False, **how})
    return {tuple(row["cell"]): row for row in marked["squares"]}, marked["targets"]


def test_the_grid_marks_each_square_with_its_price_a_blow_from_it_and_the_blows_it_draws() -> None:
    play = _grid((5, 4), (6, 4))
    squares, targets = _marked(play)
    assert targets == [T1] and (5, 4) not in squares and (6, 4) not in squares
    assert squares[(5, 5)] == {"cell": [5, 5], "cost": 1, "strikes": True, "blows": 0, "cover": "none", "leaves_guard": [], "harm": 0}  # still beside it
    assert squares[(2, 4)] == {"cell": [2, 4], "cost": 3, "strikes": False, "blows": 1, "cover": "none", "leaves_guard": [], "harm": 0}
    for cell, row in squares.items():  # what it says is what the fight does
        asked = _grid((5, 4), (6, 4)).do("step", to=cell)
        assert len(asked.asks) == row["blows"] and (asked.asks or not asked.refused)
    assert not any(row["strikes"] for row in _marked(play, most=4)[0].values())  # nothing left for the blow
    assert max(row["cost"] for row in squares.values()) <= play.left


def test_the_grid_marks_nothing_for_a_foe_out_of_sight_and_for_a_shot_what_the_shot_gets_to() -> None:
    play = _grid((2, 4), (8, 4))
    assert _marked(play)[1] == [] and _marked(play, shoots=True, reach=0)[1] == [T1]
    assert _marked(play, shoots=True, reach=4)[1] == []
    assert _marked(play, shoots=True, reach=4)[0][(4, 4)]["strikes"] is True
    assert not any(row["strikes"] for row in _marked(play, seen=set(), shoots=True, reach=0)[0].values())


# -- closing in and charging ---------------------------------------------------------------------------------------------
def test_closing_in_goes_as_far_as_the_points_and_stops_where_the_foe_can_be_struck() -> None:
    play = _grid((2, 4), (7, 4))
    near = play.do("close_in")
    assert near.open and play.left == 4 and near.path[-1] == (6, 4) and play.who(T1)["engaged"] == ["player"]
    far = _grid((0, 4), (20, 4))
    assert far.do("close_in").path[-1] == (8, 4)


def test_a_charge_goes_six_squares_at_most_and_puts_every_point_in_blows() -> None:
    charged = _grid((0, 4), (7, 4)).do("charge")  # six squares to beside it
    mine = [row for row in charged.report["hero_did"] if row.get("actor_id") == "player" and "hit" in row]
    assert charged.path[-1] == (6, 4) and len(mine) == 2 and not charged.open
    assert _grid((0, 4), (8, 4)).do("charge").refused
    beside = _grid((6, 4), (7, 4))
    ordinary = beside.do("charge")
    assert not ordinary.refused and ordinary.open and beside.left == 5  # an ordinary blow
    assert _grid((0, 4), (4, 4), holding=BOW).do("charge").refused


# -- the foes ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("apart", "strikes", "lands_at"), [(1, 1, 1), (4, 1, 1), (5, 0, 1), (17, 0, 1), (20, 0, 4)])
def test_a_foe_walks_up_and_strikes_or_runs(apart: int, strikes: int, lands_at: int) -> None:
    """Eight points and a blow of five: three squares and a strike; past that a run of sixteen squares, and none."""
    play = _grid((0, 4), (apart, 4))
    turn = play.do("end_turn")
    assert len(_blows(turn)) == strikes
    assert max(abs(play.who(T1)["cell"][0]), abs(play.who(T1)["cell"][1] - 4)) == lands_at


def test_several_foes_with_one_way_to_the_hero_never_share_a_square() -> None:
    corridor = ["#######", ".......", "#######"]
    play = _grid((0, 1), (3, 1), (5, 1), rows=corridor)
    play.do("end_turn")
    cells = [tuple(play.who(foe)["cell"]) for foe in (T1, T2)]
    assert len(set(cells)) == 2 and (1, 1) in cells


def test_a_foe_shut_off_from_the_hero_holds_and_does_not_bar_their_way() -> None:
    walled = ["..#..", "..#..", "..#.."]
    play = _grid((0, 1), (4, 1), rows=walled)
    turn = play.do("end_turn")
    assert not _blows(turn) and play.who(T1)["cell"] == [4, 1] and play.who(T1)["cut_off"] is True


def test_a_foe_that_lost_a_turn_comes_after_the_hero_and_strikes_for_nothing_paid() -> None:
    for apart, strikes in ((17, 1), (20, 1), (33, 1), (36, 0)):  # two runs of sixteen
        play = _grid((0, 4), (apart, 4), rows=["." * 40 for _ in range(9)])
        play.who(T1)["owed_a_turn"] = True
        assert len(_blows(play.do("end_turn"))) == strikes, apart


def test_those_who_join_take_a_square_out_of_reach_and_one_the_fight_counts_beside_stands_beside() -> None:
    play = _grid((10, 4), None, None)
    play.who(T1)["engaged"] = ["player"]
    combat = deepcopy(play.combat)
    assert play.field.enter(combat)
    one, two = (combat["participants"][foe]["cell"] for foe in (T1, T2))
    assert max(abs(one[0] - 10), abs(one[1] - 4)) == 1
    assert max(abs(two[0] - 10), abs(two[1] - 4)) == 5  # four squares' walk and a blow of five: it can't strike at once
    assert not play.field.enter(combat)  # everyone has a square


def test_one_that_finds_no_square_waits_and_with_no_room_at_all_the_fight_leaves_the_map() -> None:
    shut = ["###", "#.#", "###"]
    play = _grid((1, 1), None, rows=shut)
    combat = deepcopy(play.combat)
    assert not play.field.enter(combat) and "off_grid" not in combat  # it stays on the map till the hero's turn is done
    assert play.field.enter(combat, leaving=True) and combat["off_grid"] is True
    narrow = _grid((0, 0), (1, 0), None, rows=[".."])
    combat = deepcopy(narrow.combat)
    assert not narrow.field.enter(combat) and "cell" not in combat["participants"][T2]
    refused = narrow.do("attack", T2)
    assert refused.refused


def test_the_turn_ends_by_itself_only_when_nothing_is_left_to_do() -> None:
    play = _grid((5, 4), (12, 4))
    turn = play.do("step", to=(12 - 8, 4 - 1))  # one square away
    assert turn.open and play.left == 7
    for cell in ((3, 4), (4, 3), (3, 4), (4, 3), (3, 4), (4, 3)):
        turn = play.do("step", to=cell)
        assert turn.open
    assert play.left == 1 and not play.do("step", to=(3, 4)).open


def test_of_two_foes_alike_the_words_mean_the_one_in_reach_and_an_id_means_itself() -> None:
    play = _grid((5, 4), (10, 4), (6, 4))
    assert play.do("attack", "troll").report["target_id"] == T2
    assert play.do("attack", T1).refused


# -- the hero's own reaction ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("holding", "free_blows"), [(None, 1), (BOW, 0)])
def test_a_foe_that_flees_from_beside_the_hero_is_struck_once_as_it_goes(holding: dict[str, Any] | None, free_blows: int) -> None:
    play = _grid((5, 4), (6, 4), (5, 5), holding=holding)
    for foe in (T1, T2):
        play.who(foe)["breaking"] = True
    turn = play.do("end_turn")
    mine = [row for row in turn.report["other_turns"] if row.get("reaction")]
    assert len(mine) == free_blows  # one reaction between the hero's turns, and none with a weapon that shoots
    assert all(row["actor_id"] == "player" for row in mine)
