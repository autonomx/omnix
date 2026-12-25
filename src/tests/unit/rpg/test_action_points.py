"""Action points, the sums of them (docs/rpg/design/action-points.md, 2, 3, 5 and 6; ``rules/action_points.py``), and the
hero's turn in a text fight: several actions, each paid for, and one end."""
from __future__ import annotations

import ast
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import TurnCounted
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import hero_turn
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fight import FightTurn
from tests.support.rpg_fights import fight
from tests.unit.rpg.test_fight import TROLL, _document

SOFT = {**TROLL, "defense": -20}


def _foe_document(foe: dict[str, Any] = SOFT, *, dexterity: int = 10, hp: int = 50) -> dict[str, Any]:
    document = _document(hp=hp)
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"]["creatures"]["creature:troll"] = foe
    simulation["player_state"]["stats"] = {"dexterity": dexterity}
    return document


def _do(document: dict[str, Any], action: str, key: str = "1", **more: Any) -> tuple[dict[str, Any], FightTurn]:
    turn = fight(document["simulation_state"], action=action, target_ref="troll", turn_key=key, **more)  # type: ignore[arg-type]
    assert turn is not None
    return (document if turn.refused else reduce(document, turn.changes)[0]), turn


def _combat(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]["combat_state"]


def _troll(document: dict[str, Any]) -> dict[str, Any]:
    return _combat(document)["participants"]["enemy:creature-troll:1"]


def _met(foe: dict[str, Any] = SOFT, **more: Any) -> dict[str, Any]:
    return _do(_foe_document(foe, **more), "confront", "0")[0]


# -- the sums ------------------------------------------------------------------------------------------------------------
def test_points_come_from_dexterity_between_eight_and_twelve_and_from_each_extra_once() -> None:
    assert [points.from_dexterity(modifier) for modifier in (-3, 0, 1, 2, 3, 4, 5)] == [8, 8, 9, 10, 11, 12, 12]
    assert points.heros(1) == [("base", 8), ("dexterity", 1)]
    assert points.heros(0, worn=3, augments=2, quickened=5) == [("base", 8), ("gear", 1), ("augments", 1), ("quickened", 2)]
    assert sum(amount for _, amount in points.heros(4, worn=1, augments=1, quickened=2)) == 14
    assert points.told(points.heros(1)) == "9 points: 8, and 1 from dexterity" and points.told(points.heros(0)) == "8 points"
    assert [points.foes({"points": given}) for given in (None, 3, 10, 40)] == [8, 6, 10, 14]


def test_a_price_is_the_authors_else_the_kinds_inside_the_bounds() -> None:
    assert [points.weapon_price(kind) for kind in ("knife", "blade", "rifle", "heavy", "")] == [2, 4, 5, 8, 3]
    assert [points.weapon_price("blade", given) for given in (1, 6, 12)] == [2, 6, 8]
    assert points.ability_price(None, strikes=True, weapon=8) == 8 and points.ability_price(None, strikes=False, weapon=8) == 4
    assert points.ability_price(None, strikes=True, weapon=8, powered=True) == 4 and points.ability_price(1, strikes=True, weapon=8) == 3


def test_a_blow_does_its_prices_share_once_rounded_and_what_comes_once_a_turn_whole() -> None:
    assert [points.damage(rolled=10, points=price) for price in range(2, 9)] == [5, 8, 10, 13, 15, 18, 20]
    assert points.damage(rolled=10, points=8, armour=4) == 16 and points.damage(rolled=5, points=2, armour=4) == 1
    assert points.damage(rolled=10, points=2, once=6, armour=1) == 10
    assert points.damage(rolled=10, points=4, armour=1, resisted=True) == 4
    assert points.drained(points.for_a_foe(7)) == 7
    assert [points.item_share(25, price) for price in (2, 4, 8)] == [12, 25, 50] and points.item_share(1, 2) == 1
    assert points.item_share(0, 4) == 0


def test_the_attacks_a_creature_uses_with_so_many_points() -> None:
    claws = {"attacks": [{"name": "bite", "points": 4, "a_turn": 1, "damage_max": 9}, {"name": "claw", "points": 2, "damage_max": 3}]}
    used = {left: [attack["name"] for attack in points.attacks_used(claws, left, shoots=False)] for left in (1, 2, 4, 6, 8)}
    assert used == {1: [], 2: ["claw"], 4: ["bite"], 6: ["bite", "claw"], 8: ["bite", "claw", "claw"]}
    assert points.attacks_used({}, 4, shoots=False) == [] and points.attacks_used({}, 5, shoots=False) == [{}] and points.attacks_used({}, 14, shoots=False) == [{}]
    assert points.least_blow(claws) == 2 and points.least_blow({}) == 5
    assert points.worst_turn(claws) == 15 and points.worst_turn({"damage_max": 7}) == 7
    cheap = {"points": 8, "attacks": [{"points": 5, "damage_max": 2}, {"points": 4, "a_turn": 1, "damage_max": 9}]}
    assert points.worst_turn(cheap) == 9  # with every point it makes the weaker one; with four left, the worse
    assert (points.run(6), points.run(10), points.comes_after(10)) == (16, 20, 40)


def test_points_left_unspent_are_defence() -> None:
    assert [points.unspent(left, 8) for left in (0, 3, 4, 7, 8)] == [0, 0, 1, 1, 2]
    assert [points.unspent(left, 9) for left in (4, 5, 9)] == [0, 1, 2] and points.unspent(6, 12) == 1


def test_no_other_python_file_keeps_these_numbers() -> None:
    """The sums live in one place (section 9): no other file of the rules or the world assigns one of their names a
    number of its own."""
    root = Path(points.__file__).parents[3] / "rpg"
    names = {name for name in points.__all__ if name.isupper()} - {"MOST"}
    kept: list[str] = []
    for path in root.rglob("*.py"):
        if path == Path(points.__file__):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, int):
                kept += [f"{path.name}:{target.id}" for target in node.targets if isinstance(target, ast.Name) and target.id in names]
    assert kept == []


# -- the hero's turn -----------------------------------------------------------------------------------------------------
def test_a_turn_holds_as_many_blows_as_its_points_and_then_everyone_else_acts() -> None:
    document = _met(dexterity=14)  # ten points, and bare hands at three
    assert hero_turn.view(_combat(document)) == {"points_left": 10, "max_points": 10, "first": True, "end_defence": 2,
                                                 "from": "10 points: 8, and 2 from dexterity"}
    for count, left in enumerate((7, 4), 1):
        document, turn = _do(document, "attack", f"a{count}")
        assert turn.open and turn.minutes == 0 and not turn.report["other_turns"]
        assert hero_turn.left(_combat(document)) == left and turn.lines[-1].endswith("points left.")
        assert not any(isinstance(change, TurnCounted) for change in turn.changes)
    document, turn = _do(document, "attack", "a3")
    assert not turn.open and turn.minutes and turn.report["other_turns"]  # one point left pays for nothing in a text fight
    assert sum(line.startswith("You ") and "hit" in line for line in turn.lines) == 1  # three blows told as one
    assert hero_turn.left(_combat(document)) == 10 and not hero_turn.acted(_combat(document))


def test_each_blow_of_a_turn_rolls_its_own_dice_and_the_first_rolls_as_it_always_did() -> None:
    document = _met()
    document, first = _do(document, "attack", "a")
    document, second = _do(document, "attack", "b")
    log = [row for row in _combat(document)["combat_log"] if row["kind"] == "attack" and row["actor_id"] == "player"]
    assert len(log) == 2 and log[0]["attack_roll"] != log[1]["attack_roll"]


def test_keep_striking_is_the_same_blows_one_by_one() -> None:
    met = _met(dexterity=18)
    kept, turn = _do(deepcopy(met), "keep_striking", "k")
    one_by_one = met
    for count in range(4):
        one_by_one, last = _do(one_by_one, "attack", f"a{count}")
    assert not last.open and not turn.open
    assert _troll(kept) == _troll(one_by_one)
    assert [row for row in _combat(kept)["combat_log"]] == [row for row in _combat(one_by_one)["combat_log"]]


def test_to_keep_fighting_without_the_points_for_a_blow_ends_the_turn_and_only_that() -> None:
    met, _ = _do(_met(), "attack", "a")
    met, _ = _do(met, "attack", "b", costs=lambda _left: (1,))  # two left: something else could be done, but no blow
    before = _troll(met)["hp"]
    _, refused = _do(deepcopy(met), "attack", "c")
    assert refused.refused and refused.lines[0].startswith("That takes 3 points, and you have 2.")
    document, turn = _do(met, "keep_striking", "c")
    assert not turn.refused and not turn.open and turn.minutes and turn.report["other_turns"]
    assert _troll(document)["hp"] == before and any("so your turn ends" in line for line in turn.lines)
    assert hero_turn.left(_combat(document)) == 8


def test_to_keep_fighting_a_foe_out_of_reach_is_refused_while_there_are_points_to_get_to_it() -> None:
    document = _foe_document()
    document = _do(document, "confront", "0", seen_first=True)[0]
    _, refused = _do(document, "keep_striking", "a")
    assert refused.refused and "within your reach" in refused.lines[0]
    document, _ = _do(document, "pass", "b", cost=5, costs=lambda _left: (1,))
    _, turn = _do(document, "keep_striking", "c")
    assert not turn.refused and not turn.open and turn.report["other_turns"]


def test_what_takes_a_whole_turn_can_only_be_the_first_thing() -> None:
    document, _ = _do(_met(), "attack", "a")
    before = deepcopy(document)
    for action in ("flee", "fall_back"):
        document, refused = _do(document, action, "b")
        assert refused.refused and "whole turn" in refused.lines[0] and refused.minutes == 0
    assert document == before


def test_an_action_the_points_do_not_pay_for_says_its_price() -> None:
    document, _ = _do(_met(), "attack", "a")  # five left
    document, refused = _do(document, "ability", "b", ability=FightEffect(strikes=True), ability_name="Smash", cost=6)
    assert refused.refused and refused.lines == ["That takes 6 points, and you have 5. You could do something smaller, or "
                                                 "end your turn."]


def test_one_ability_that_strikes_and_one_weakness_a_turn() -> None:
    document = _met({**SOFT, "vulnerabilities": [{"trigger_tag": "fire", "condition": "stunned"}]}, dexterity=18)
    smash = FightEffect(strikes=True, damage_bonus=2)
    document, _ = _do(document, "ability", "a", ability=smash, ability_name="Smash", cost=3)
    document, refused = _do(document, "ability", "b", ability=smash, ability_name="Crush", cost=3)
    assert refused.refused and "strikes" in refused.lines[0]
    document, turn = _do(document, "attack", "c", weakness="fire")
    assert turn.report["weakness"]["effect"] == "stun"
    document, again = _do(document, "attack", "d", weakness="fire")
    assert "weakness" not in again.report and again.report["hit"] is not None  # a plain blow


def test_points_held_back_guard_the_hero_until_their_next_turn() -> None:
    def struck_at(document: dict[str, Any], key: str) -> int:
        document, turn = _do(document, "end_turn", key)
        return next(row for row in turn.report["other_turns"] if row.get("target_id") == "player" and "hit" in row)["target_defense"]

    met = _met(dexterity=14)
    half, _ = _do(deepcopy(met), "attack", "a")  # seven of ten left
    less, _ = _do(deepcopy(half), "attack", "b")  # four of ten left
    whole = struck_at(met, "e")
    assert (struck_at(half, "e"), struck_at(less, "e")) == (whole - 1, whole - 2)


def test_a_fight_that_ends_in_the_middle_of_a_turn_ends_there() -> None:
    document = _met({**SOFT, "hp": 1, "xp_value": 5})
    document, turn = _do(document, "keep_striking", "k")
    assert turn.ended == "victory" and not turn.open and turn.minutes and not turn.report["other_turns"]
    assert "hero_turn" not in _combat(document)


def test_the_player_may_have_their_turns_ended_for_them() -> None:
    for chosen, ends in (("no", [False, False, False]), ("after_a_blow", [True]), ("no_more_blows", [False, False, True])):
        document = _met(dexterity=14)  # ten points, bare hands' three for a blow: one is left after three
        document["simulation_state"]["campaign_rules"]["settings"] = {"end_turn": chosen}
        for number, over in enumerate(ends):
            document, turn = _do(document, "attack", f"a{number}", costs=lambda _left: (1,))  # and something to do with the one
            assert turn.open is not over, chosen


def test_foes_have_twice_the_health_in_a_fight_and_their_definition_does_not_change() -> None:
    document = _met({**SOFT, "hp": 11})
    assert (_troll(document)["hp"], _troll(document)["max_hp"]) == (22, 22)
    assert document["simulation_state"]["campaign_mechanics"]["creatures"]["creature:troll"]["hp"] == 11


def test_the_game_does_the_same_again_from_the_same_place() -> None:
    document = _met()
    first, second = _do(deepcopy(document), "attack", "x"), _do(deepcopy(document), "attack", "y")
    assert _troll(first[0]) == _troll(second[0])  # undone and done again: the same dice, whatever the command is called


@pytest.mark.parametrize(("foe", "blows"), [
    ({**SOFT, "attacks": [{"name": "claw", "points": 2, "damage_min": 1, "damage_max": 1}]}, 4),
    ({**SOFT, "points": 6, "attacks": [{"name": "claw", "points": 2, "damage_min": 1, "damage_max": 1}]}, 3),
    (SOFT, 1),
])
def test_a_creature_strikes_as_often_as_its_attacks_and_points_allow(foe: dict[str, Any], blows: int) -> None:
    _, turn = _do(_met(foe), "end_turn", "e")
    assert len([row for row in turn.report["other_turns"] if row.get("kind", "attack") == "attack" and "hit" in row]) == blows
