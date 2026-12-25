"""An area on the map catches whoever of the fight stands in it, whichever side they are on (docs/rpg/design/fight-tactics.md,
11): what the hero is asked first, what companions and foes let be, and who gets out of the squares marked."""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import afflictions, aims, companion_powers, foe_powers, foe_warnings
from app.apps.rpg.rules.intent.reading import ReadingSlots, SceneView
from app.apps.rpg.session.turn.fighting import asks_first
from app.apps.rpg.session.turn.intent_rows import _slots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.powers import use_ability as resolved
from app.apps.rpg.session.turn.suggestions import card
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companion_powers import BURST
from tests.unit.rpg.test_companions_on_the_grid import BACK, FRONT, ROOM, SHARP, T1, T2, TOUGH, _by, _fight, _say, _turn
from tests.unit.rpg.test_foe_powers import BRAM, MIRA, STORM
from tests.unit.rpg.test_grid_orders import _here, _with
from tests.unit.rpg.test_powers import _ability, _hits

BALL = _ability(shape="burst", power="magic")
LINE = _ability("Lance", shape="line")
STILL = {**TOUGH, "moves": "hold"}  # it stays where it is
CASTER = {**SHARP, "tactics": "nearest", "moves": "hold", "powers": [{**STORM, "damage_min": 12, "damage_max": 12}]}


def _cast(play: GridFight, target: str = "", row: dict[str, Any] = BALL, **more: Any) -> Any:
    return play.do("ability", target, ability=ability_use.in_fight(row), ability_name=row["name"], cost=4, **more)


# -- the hero's ----------------------------------------------------------------------------------------------------------
def test_the_heros_area_with_a_companion_in_it_asks_and_then_takes_her_by_half() -> None:
    """Scenario 11."""
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (7, 4), foe=TOUGH)
    left, hers = play.left, play.who(MIRA)["hp"]
    asked = _cast(play, T1)
    assert asked.refused and asked.catching == (MIRA,) and asked.lines == ["Mira is standing in it. Use it anyway?"]
    assert play.left == left and play.who(MIRA)["hp"] == hers  # refused, nothing is paid
    sent = _cast(play, T1, confirmed=(MIRA,))
    hits = {row["target_id"]: row for row in _hits(sent)}
    assert set(hits) == {T1, MIRA} and hits[MIRA]["aside"] and "aside" not in hits[T1]
    assert play.left == left - 4


def test_a_square_named_by_hand_catches_two_foes_and_her_and_one_on_it_nobody_of_hers() -> None:
    """Scenario 45."""
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (7, 3), (9, 3), foe=TOUGH)
    asked = _cast(play, to=(8, 4))
    assert asked.refused and asked.catching == (MIRA,)
    assert not _cast(deepcopy(play), to=(8, 2)).refused  # one square on, nobody of theirs stands in it
    hits = {row["target_id"]: row for row in _hits(_cast(play, to=(8, 4), confirmed=(MIRA,)))}
    assert set(hits) == {T1, T2, MIRA} and all(row["aside"] for row in hits.values())
    on_her = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (7, 5), foe=TOUGH)
    hits = {row["target_id"]: row for row in _hits(_cast(on_her, to=(8, 5), confirmed=(MIRA,)))}
    assert hits[MIRA]["aside"]  # it is never aimed at one of theirs: half, even in the middle


def test_somebody_else_in_it_by_then_is_asked_about_again() -> None:
    party = {MIRA: {"cell": (8, 5), "role": FRONT}, BRAM: {"cell": (8, 3), "role": FRONT}}
    play = _fight(ROOM, (2, 4), party, (7, 4), foe=TOUGH)
    asked = _cast(play, T1, confirmed=(MIRA,))
    assert asked.refused and set(asked.catching) == {MIRA, BRAM}
    assert asked.lines == ["Mira and Bram are standing in it. Use it anyway?"]


def test_the_question_comes_with_the_card_that_answers_it(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (7, 3), (9, 3), foe=TOUGH)
    document = _with(play, BALL)
    _here(play, monkeypatch)
    planned = PlannedAction(mechanic="ability", target_id=BALL["ability_id"], slots=ReadingSlots(square="8,4"))
    asked = resolved(planned, document, document["simulation_state"], "I throw it.")
    assert asked is not None and asked.refused and len(asked.choices) == 1
    go_on = asked.choices[0]
    assert go_on.label == "Use it anyway" and go_on.command == "I throw it."
    assert go_on.action["catching"] == [MIRA] and go_on.action["slots"]["square"] == "8,4"
    sent = resolved(planned.model_copy(update={"catching": (MIRA,)}), document, document["simulation_state"], "I throw it.")
    assert sent is not None and not sent.refused


def test_foes_who_would_strike_as_the_hero_goes_are_answered_by_a_card_too() -> None:
    turn = SimpleNamespace(catching=(), asks=(T1,))
    document = _fight(ROOM, (2, 4), {}, (3, 4), foe=TOUGH).document
    go_on, clear = asks_first(document, turn, card("Go anyway", "I go anyway.", "attack", fight_move="fall_back"))
    assert go_on.action["leaving"] == [T1] and go_on.action["slots"] == {"fight_move": "fall_back"}
    assert clear.action["slots"] == {"fight_move": "step_clear"}


def test_a_square_in_a_models_answer_is_read_as_if_it_had_none() -> None:
    raw = {"family": "ability", "slots": {"square": "8,4"}}
    assert not _slots(raw, target="ab:ball", scene=SceneView(()), choices=None).square


# -- big bodies ----------------------------------------------------------------------------------------------------------
def test_a_big_one_half_inside_a_burst_is_harmed_once() -> None:
    """Scenario 25."""
    play = _fight(ROOM, (2, 4), {}, (8, 3), foe={**TOUGH, "size": 2})
    turn = _cast(play, to=(7, 5))  # takes 6-8 by 4-6: one of its four squares
    assert [row["target_id"] for row in _hits(turn)] == [T1] and _hits(turn)[0]["aside"]


def test_a_line_finds_a_big_one_by_any_of_its_squares() -> None:
    play = _fight(ROOM, (2, 4), {}, (5, 3), foe={**TOUGH, "size": 2})
    assert [row["target_id"] for row in _hits(_cast(play, T1, LINE))] == [T1]
    crooked = _fight(ROOM, (2, 4), {}, (5, 5), foe={**TOUGH, "size": 1})
    assert "straight or slantwise" in _cast(crooked, T1, LINE).lines[0]


# -- the party's ---------------------------------------------------------------------------------------------------------
def test_a_companion_lets_an_area_be_that_would_catch_one_of_theirs() -> None:
    def chosen(bram: tuple[int, int]) -> Any:
        play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 6), "role": BACK, "level": 7, "powers": [deepcopy(BURST)]},
                                     BRAM: {"cell": bram, "role": FRONT}}, (8, 4), (8, 5), foe=TOUGH)
        return companion_powers.chosen(play.document["simulation_state"], play.combat, MIRA, "stands", T1, 8, ground=play.field)

    assert chosen((14, 8)) is not None and chosen((9, 5)) is None and chosen((7, 4)) is None


# -- the foes' -----------------------------------------------------------------------------------------------------------
def _gathers(play: GridFight, target: str = "player") -> set[tuple[int, int]]:
    foe_powers.begin(play.combat, play.field, T1, target, 0)
    return {tuple(cell) for cell in play.who(T1)["preparing"]["squares"]}


def test_a_foe_begins_no_area_over_its_own_and_whoever_is_in_it_by_then_is_caught() -> None:
    play = _fight(ROOM, (2, 4), {}, (6, 4), (3, 5), foe=CASTER)
    assert foe_powers.begins(play.combat, play.field, T1, "player") is None
    play.who(T2)["cell"] = [12, 4]
    play.field.read(play.combat)
    assert foe_powers.begins(play.combat, play.field, T1, "player") == 0
    _gathers(play)
    play.who(T2)["cell"] = [3, 5]  # pushed there, say
    assert foe_powers.struck_when_it_comes(play.combat, play.field, T1) == [("player", False), (T2, True)]


def test_its_fellows_stop_in_none_of_the_squares_it_marked() -> None:
    play = _fight(ROOM, (2, 4), {}, (8, 4), (9, 5), foe=CASTER)
    cells = _gathers(play)
    ways = play.field.ways_of(play.combat, T2)
    assert (4, 4) in ways and not cells & set(ways) and cells <= foe_powers.locked(play.combat, T2)
    assert foe_powers.locked(play.combat, T1) == set() == foe_powers.locked(play.combat, "player")


def test_the_party_falls_back_and_only_who_couldnt_get_clear_is_caught() -> None:
    """Scenario 35."""
    rows = ["........................", ".#######................", ".#.....#................", ".#.....#................",
            ".#######................", *["." * 24 for _ in range(4)]]
    play = _fight(rows, (10, 6), {MIRA: {"cell": (11, 7), "role": FRONT}, BRAM: {"cell": (9, 7), "role": FRONT}}, (16, 6), foe=CASTER)
    cells = _gathers(play)
    assert {(11, 7), (9, 7), (10, 6)} <= cells
    assert afflictions.land(play.combat, MIRA, "pinned", source_id=T1) == "landed"
    did = _turn(play, "end_turn")
    came = [row for row in _by(did, T1) if row.get("power")]
    assert {row["target_id"] for row in came} == {"player", MIRA}, came
    assert [row["how"] for row in _by(did, BRAM) if row.get("how") == "out"] == ["out"]
    assert tuple(play.who(BRAM)["cell"]) not in cells


def test_a_companion_walks_out_of_it_unless_told_to_stay() -> None:
    def after(order: str) -> tuple[int, int]:
        play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 5), "role": FRONT}}, (8, 4), foe=CASTER)
        cells = _gathers(play)
        if order:
            _say(play, MIRA, order)

        did = _turn(play, "end_turn")
        assert bool([row for row in _by(did, MIRA) if row.get("how") == "out"]) is not bool(order), (order, cells)
        return tuple(play.who(MIRA)["cell"])

    after("")
    assert after("stay") == (3, 5)


def test_an_ally_who_gathers_a_power_loses_it_to_what_hurts_them() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 5), "role": FRONT}}, (8, 4), foe=CASTER)
    row = play.who(MIRA)
    row.update(powers=[deepcopy(STORM)], max_hp=100, hp=100)
    foe_powers.begin(play.combat, play.field, MIRA, T1, 0)
    foe_powers.struck(play.combat, MIRA, {"damage_applied": 90})
    assert not foe_powers.preparing(row)


# -- what is told, and what the grid marks ---------------------------------------------------------------------------------
def test_what_is_told_names_whom_it_gathers_around() -> None:
    def said(target: str) -> str:
        play = _fight(ROOM, (2, 4), {MIRA: {"cell": (4, 7), "role": FRONT}}, (8, 4), foe=CASTER)
        _gathers(play, target)
        return " ".join(foe_warnings.announced(play.document["simulation_state"])[1])

    assert "marked around you" in said("player") and "spare you" in said("player") and "raised guard" in said("player")
    hers = said(MIRA)
    assert "marked around Mira" in hers and "whoever is out of those squares by then is spared" in hers and "raised guard" not in hers


def test_the_grid_shows_what_a_burst_would_take_and_whom_and_the_turn_agrees() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (7, 3), (9, 3), foe=TOUGH)
    document, every = _with(play, BALL, LINE), set(play.field.ground)
    shown = aims.on_the_grid(document, play.field, every)
    assert {row["id"]: row["wants"] for row in shown["powers"]} == {BALL["ability_id"]: "square", LINE["ability_id"]: "somebody"}
    aim = aims.on_the_grid(document, play.field, every, BALL["ability_id"])["aim"]
    squares = {tuple(row["cell"]): row for row in aim["squares"]}
    assert squares[(8, 4)]["party"] == [MIRA] and squares[(8, 4)]["catches"].endswith("by half; Mira is standing in it")
    assert squares[(8, 2)]["party"] == [] and [7, 1] in squares[(8, 2)]["covers"] and len(squares[(8, 2)]["covers"]) == 9
    assert (2, 4) not in squares  # it catches nobody there
    for cell, row in squares.items():
        assert list(_cast(deepcopy(play), to=cell).catching) == row["party"], cell
    unseen = aims.on_the_grid(document, play.field, every - {(9, 3)}, BALL["ability_id"])["aim"]["squares"]
    assert [10, 3] not in [row["cell"] for row in unseen]  # a foe out of sight isn't given away


def test_the_grid_shows_the_squares_a_line_at_a_foe_takes() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (4, 4), "role": FRONT}}, (6, 4), (5, 6), foe=TOUGH)
    aim = aims.on_the_grid(_with(play, LINE), play.field, set(play.field.ground), LINE["ability_id"])["aim"]
    assert aim["reaches"] == [T1] and [row["cell"] for row in aim["squares"]] == [[6, 4]]
    assert aim["squares"][0]["party"] == [MIRA] and [8, 4] in aim["squares"][0]["covers"]
