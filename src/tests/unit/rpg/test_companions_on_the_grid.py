"""Companions in a fight on the map (docs/rpg/design/fight-tactics.md, 5, 7 and 8): they go round a foe, stand guard, hold a
square, walk to mend, and leave a foe's reach only by an order or where their role lets them."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import replace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import access as _sections, reduce
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import afflictions, distance, walking
from app.apps.rpg.rules.combat.tactics import GUARD_DEFENCE, guard_of, steps_in
from app.apps.rpg.rules.party import orders
from app.apps.rpg.foundation.state.party_book import member
from tests.support.rpg_grid import GridFight, ground
from tests.unit.rpg.test_companion_powers import DART, HUSH, _heal
from tests.unit.rpg.test_foe_powers import BRAM, MIRA, SPARK, _hag, _met
from tests.unit.rpg.test_powers import SURE

T1, T2, T3 = (f"enemy:creature-troll:{index}" for index in (1, 2, 3))
ROOM = ["." * 24 for _ in range(9)]
TOUGH = {**SURE, "hp": 4000, "max_hp": 4000}  # always hit, never hitting, never falling
SHARP = {**TOUGH, "accuracy_bonus": 60, "tactics": "nearest"}  # and this one never misses
FRONT, BACK, KNIGHT = "soldier", "baker", "guard"
BOW = {"items": [{"item_id": "bow", "name": "Bow", "tags": ["ranged"], "quantity": 1}], "equipment": {"weapon": "bow"}}
MEND = _heal(range=3)
TOUCH = _heal("Laying on", range=1)


def _fight(rows: list[str], hero: tuple[int, int], party: Mapping[str, Mapping[str, Any]], *foes: tuple[int, int] | None,
           foe: Mapping[str, Any] = TOUGH, people: Mapping[str, tuple[int, int]] | None = None) -> GridFight:
    """The hero's turn in a fight on that ground, the party's turns before the foes'. ``party``: each one's ``cell``,
    ``role`` and whatever else their row has."""
    document = _met(dict(foe), *party, count=len(foes))
    simulation = document["simulation_state"]
    companions = simulation["player_state"]["party_state"]["companions"]
    for at, companion in enumerate(companions):
        row = {**(member(simulation, companion["npc_id"]) or {}), **deepcopy(
            {key: value for key, value in party[companion["npc_id"]].items() if key != "cell"})}
        companions[at] = row
        simulation["world_model"].setdefault("npcs", {})[row["npc_id"]] = {"name": row["name"], "role": row["role"]}
    simulation["combat_state"].pop("party_saw_first", None)
    order = simulation["combat_state"]["initiative_order"]
    order.sort(key=lambda one: one["actor_id"].startswith("enemy:"))
    standing = {**{one: party[one]["cell"] for one in party},
                **{f"enemy:creature-troll:{at}": cell for at, cell in enumerate(foes, 1)}}
    play = GridFight(document, rows, hero, standing)
    if people:
        play.field = ground(rows, hero, people=people)
        play.field.read(play.combat)
    return play


def _say(play: GridFight, who: str, stance: str, **more: Any) -> Any:
    """An order of the hero's in the middle of the fight; what was answered."""
    play.field.read(play.combat)
    given = orders.order(play.document["simulation_state"], who, stance, ground=play.field, **more)
    assert given is not None
    if not given.refused:
        play.document, _ = reduce(play.document, given.changes)
    return given


def _turn(play: GridFight, action: str = "end_turn", target: str = "") -> list[dict[str, Any]]:
    """The hero's turn, all of it, and what the others did."""
    turn = play.do(action, target)
    assert not turn.refused, turn.lines
    return _turn(play) if turn.open else turn.report["other_turns"]


def _by(rows: list[dict[str, Any]], actor: str) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("actor_id") == actor]


def _struck(rows: list[dict[str, Any]], actor: str) -> list[str]:
    """Whom somebody struck at, blow by blow."""
    return [row["target_id"] for row in _by(rows, actor) if "hit" in row]


def test_a_foe_with_nobody_in_reach_goes_for_the_hero_and_one_who_is_held_does_not() -> None:
    """Section 6, `nearest`: a companion a square nearer doesn't draw it; one beside it does."""
    near = _fight(ROOM, (4, 3), {MIRA: {"cell": (6, 6), "role": FRONT, "hp": 400, "max_hp": 400}}, (8, 4))
    _say(near, MIRA, "stay")
    assert set(_struck([*_turn(near), *_turn(near)], T1)) == {"player"}
    held = _fight(ROOM, (4, 3), {MIRA: {"cell": (7, 5), "role": FRONT, "hp": 400, "max_hp": 400}}, (8, 4))
    _say(held, MIRA, "stay")
    assert set(_struck(_turn(held), T1)) == {MIRA}


def test_a_foe_who_cannot_get_at_the_hero_by_its_next_turn_takes_the_nearest() -> None:
    far = _fight(ROOM, (1, 3), {MIRA: {"cell": (19, 4), "role": FRONT, "hp": 400, "max_hp": 400}}, (22, 4))
    _say(far, MIRA, "stay")
    assert set(_struck([*_turn(far), *_turn(far)], T1)) == {MIRA}


def _mended(rows: list[dict[str, Any]], actor: str) -> list[str]:
    return [row["target_id"] for row in _by(rows, actor) if row.get("healed")]


def _row(play: GridFight, who: str) -> dict[str, Any]:
    return member(play.document["simulation_state"], who) or {}


def _together(play: GridFight, one: str, other: str) -> bool:
    return other in distance.beside_own(play.combat, one)


def _flanked(row: Mapping[str, Any]) -> bool:
    return row.get("edge") == "advantage"


def _hurt(play: GridFight, share: int = 4) -> None:
    """The hero at a part of their health."""
    hero = _sections.simulation_state_of(play.document)["player_state"]
    hero.update(hp=400 // share, resources={"hp": {"current": 400 // share, "max": 400}})
    play.who("player")["hp"] = 400 // share


# -- round a foe ---------------------------------------------------------------------------------------------------------
def test_one_told_to_flank_goes_to_the_far_side_and_strikes_with_the_edge() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (4, 6), "role": FRONT}}, (6, 4))
    assert not _say(play, MIRA, "flank").refused
    assert [_flanked(row) for row in _by(_turn(play), MIRA) if "hit" in row] == [True] and play.who(MIRA)["cell"] == [7, 4]
    assert [_flanked(row) for row in _by(_turn(play), MIRA) if "hit" in row] == [True, False]  # the first of each turn


def test_with_a_wall_behind_the_foe_she_stands_beside_it_and_the_turn_says_so() -> None:
    """Scenario 4."""
    rows = ["#" * 12, *["." * 7 + "#" * 5 for _ in range(5)], "#" * 12]
    play = _fight(rows, (5, 3), {MIRA: {"cell": (4, 4), "role": FRONT}}, (6, 3))
    _say(play, MIRA, "flank")
    turn = play.do("end_turn")
    did = turn.report["other_turns"]
    assert distance.gets_to(play.combat, MIRA, T1) and _struck(did, MIRA)
    assert [row.get("kind") for row in _by(did, MIRA)].count("no_way_round") == 1
    assert not any(_flanked(row) for row in _by(did, MIRA) if "hit" in row)
    assert "Mira finds no way round the Troll." in turn.lines, turn.lines
    assert not [row for row in _turn(play) if row.get("kind") == "no_way_round"]  # said once


def test_one_who_shoots_is_not_told_to_flank() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (4, 6), "role": FRONT, "inventory": BOW}}, (9, 4))
    assert _say(play, MIRA, "flank").refused


# -- guarding ------------------------------------------------------------------------------------------------------------
def test_a_guard_takes_the_blow_only_from_beside_the_one_they_guard() -> None:
    """Scenario 5."""
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (5, 7), "role": FRONT}}, (6, 4), foe=SHARP)
    _say(play, MIRA, "guard")
    order = play.combat["initiative_order"]
    order.sort(key=lambda one: one["actor_id"] == MIRA)  # she acts after the foe
    rows = _turn(play)
    assert set(_struck(rows, T1)) == {"player"} and _together(play, MIRA, "player")
    assert set(_struck(_turn(play), T1)) == {MIRA}


def test_told_to_guard_somebody_behind_a_long_wall_she_goes_round_and_gets_there() -> None:
    """Scenario 27: ten turns' walk off, round a U that opens the other way."""
    rows = ["." * 40 for _ in range(3)] + ["." * 4 + "#" * 32 + "." * 4] + ["." * 35 + "#" + "." * 4 for _ in range(4)] + [
        "." * 4 + "#" * 32 + "." * 4] + ["." * 40]
    play = _fight(rows, (38, 9), {MIRA: {"cell": (34, 5), "role": FRONT}, BRAM: {"cell": (37, 5), "role": BACK}}, (38, 0))
    assert not _say(play, MIRA, "guard", target=BRAM).refused
    left: list[int] = []
    for _ in range(14):
        _turn(play)
        assert play.who(MIRA)["guards"] == BRAM
        left.append(play.who(MIRA)["cell"][0])
        if _together(play, MIRA, BRAM):
            break
    assert _together(play, MIRA, BRAM) and min(left) < 6 and 3 < len(left)


def _taken(rows: list[dict[str, Any]], foe: str) -> list[tuple[str, int, int]]:
    """Who took each of a foe's blows, against what defence, and how much of that was from stepping in."""
    return [(row["target_id"], row["target_defense"], row.get("braced", 0)) for row in _by(rows, foe) if "hit" in row]


def test_a_guard_steps_in_once_a_round_and_is_ready_for_that_blow() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (5, 5), "role": FRONT, "hp": 400, "max_hp": 400}}, (6, 4), (4, 4), foe=SHARP)
    _say(play, MIRA, "guard")
    plain = int(play.who(MIRA)["defense"]) + int(play.who(MIRA).get("unspent") or 0)
    for _ in range(2):  # and again in the next round
        rows = _turn(play)
        took = [*_taken(rows, T1), *_taken(rows, T2)]
        assert [who for who, _, _ in took] == [MIRA, *["player"] * (len(took) - 1)] and len(took) > 1
        assert took[0][2] == GUARD_DEFENCE and took[0][1] >= plain + GUARD_DEFENCE
        assert not any(braced for _, _, braced in took[1:])


def test_two_guards_take_one_blow_each() -> None:
    party = {one: {"cell": cell, "role": FRONT, "hp": 400, "max_hp": 400} for one, cell in ((MIRA, (5, 5)), (BRAM, (5, 3)))}
    play = _fight(ROOM, (5, 4), party, (6, 4), (4, 4), (6, 5), foe=SHARP)
    for one in party:
        _say(play, one, "guard")
    rows = _turn(play)
    stood_in = [row["guarded_by"] for foe in (T1, T2, T3) for row in _by(rows, foe) if row.get("guarded_by")]
    assert sorted(stood_in) == [BRAM, MIRA]


def test_a_foes_power_is_the_one_blow_a_guard_takes_that_round() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (5, 5), "role": FRONT, "hp": 400, "max_hp": 400}}, (9, 4), (9, 5), foe=_hag(SPARK))
    _say(play, MIRA, "guard")
    rows = [row for row in _turn(play) if row.get("power") and "hit" in row]
    assert [(row["target_id"], row.get("braced", 0)) for row in rows[:2]] == [(MIRA, GUARD_DEFENCE), ("player", 0)]


def test_a_guard_beside_the_hero_goes_to_the_side_from_which_she_gets_at_a_foe() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (4, 4), "role": FRONT}}, (6, 4))
    _say(play, MIRA, "guard")
    rows = _turn(play)
    assert _together(play, MIRA, "player") and set(_struck(rows, MIRA)) == {T1}


def test_a_guard_does_not_leave_the_hero_for_a_foe_out_of_reach_from_there() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (4, 4), "role": FRONT}}, (15, 4), foe={**TOUGH, "moves": "hold"})
    _say(play, MIRA, "guard")
    rows = _turn(play)
    assert _together(play, MIRA, "player") and not _struck(rows, MIRA)


def test_the_hero_and_a_foe_who_guard_take_every_blow_as_before() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (5, 5), "role": FRONT}}, (6, 5), (6, 6))
    combat = play.combat
    play.who("player")["guards"], play.who(T2)["tactics"], play.who(T1)["level"] = MIRA, "protect", 9
    for guard, ward in (("player", MIRA), (T2, T1)):
        for _ in range(2):
            assert guard_of(combat, ward) == guard and steps_in(combat, guard) == 0


# -- holding a square ----------------------------------------------------------------------------------------------------
def test_each_square_that_cant_be_held_has_its_reason_and_costs_nothing() -> None:
    """Scenario 22."""
    rows = ["." * 12, "." * 12, "." * 12, "#" * 12, "." * 12]
    play = _fight(rows, (2, 1), {MIRA: {"cell": (3, 1), "role": FRONT}}, (10, 1))
    play.field = replace(play.field, known=frozenset((x, y) for x in range(12) for y in range(5)))
    _say(play, MIRA, "guard")
    kept = deepcopy(_row(play, MIRA))
    said = []
    for cell in ((10, 1), (2, 1), (4, 3), (40, 40), (4, 4)):
        given = _say(play, MIRA, "stay", cell=cell)
        assert given.refused and given.minutes == 0 and _row(play, MIRA) == kept
        said.append(given.lines[0])
    assert len(set(said)) == 5 and "wall" in said[2], said


def test_a_free_square_is_walked_to_in_two_turns_and_kept_until_another_order() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 4), "role": FRONT}}, (22, 4))
    assert not _say(play, MIRA, "stay", cell=(12, 4)).refused
    _turn(play)
    assert play.who(MIRA)["cell"] not in ([3, 4], [12, 4])
    play.who(T1)["cell"] = [22, 4]
    _turn(play)
    assert play.who(MIRA)["cell"] == [12, 4]
    play.who(T1)["cell"] = [16, 4]
    _turn(play)
    assert play.who(MIRA)["cell"] == [12, 4]
    assert "hold here" not in str(_row(play, MIRA).get("orders"))  # the party's own standing order is as it was
    _say(play, MIRA, "follow")
    _turn(play)
    _turn(play)
    assert _together(play, MIRA, "player")


def test_with_somebody_on_the_square_she_stops_beside_it_and_takes_it_when_it_is_free() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 4), "role": FRONT}}, (22, 8))
    _say(play, MIRA, "stay", cell=(8, 4))
    play.field = ground(ROOM, (2, 4), people={"npc:bystander": (8, 4)})
    _turn(play)
    x, y = play.who(MIRA)["cell"]
    assert max(abs(x - 8), abs(y - 4)) == 1
    play.field = ground(ROOM, (2, 4))
    _turn(play)
    assert play.who(MIRA)["cell"] == [8, 4]


def test_sent_from_her_post_at_a_foe_she_goes_back_the_turn_after() -> None:
    """Scenario 26."""
    play = _fight(ROOM, (2, 1), {MIRA: {"cell": (6, 4), "role": FRONT, "powers": [HUSH]}}, (10, 4), foe=TOUGH)
    _say(play, MIRA, "stay")
    assert not _struck(_turn(play), MIRA) or play.who(MIRA)["cell"] == [6, 4]
    play.who(T1)["cell"] = [10, 4]
    _say(play, MIRA, "strike", target=T1)
    assert T1 in _struck(_turn(play), MIRA) and play.who(MIRA)["cell"] != [6, 4]
    play.who(T1)["cell"] = [20, 8]
    _turn(play)
    assert play.who(MIRA)["cell"] == [6, 4]


def test_a_power_that_strikes_is_used_from_the_post_or_not_at_all() -> None:
    dart = {**DART, "range": 4}
    play = _fight(ROOM, (2, 1), {MIRA: {"cell": (6, 4), "role": FRONT, "powers": [dart]}}, (9, 4))
    _say(play, MIRA, "stay")
    assert not _say(play, MIRA, f"power:{dart['ability_id']}", target=T1).refused
    rows = _turn(play)
    assert any(row.get("power") for row in _by(rows, MIRA)) and play.who(MIRA)["cell"] == [6, 4]
    play = _fight(ROOM, (2, 1), {MIRA: {"cell": (6, 4), "role": FRONT, "powers": [dart]}}, (20, 4))
    _say(play, MIRA, "stay")
    before = deepcopy(_row(play, MIRA))
    refused = _say(play, MIRA, f"power:{dart['ability_id']}", target=T1)
    assert refused.refused and "too far" in refused.lines[0] and _row(play, MIRA) == before


def test_a_holder_stays_though_the_hero_is_hurt_and_told_to_mend_goes_and_comes_back() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (9, 4), "role": FRONT, "powers": [MEND]}}, (20, 4))
    _say(play, MIRA, "stay")
    _hurt(play)
    assert not _mended(_turn(play), MIRA) and play.who(MIRA)["cell"] == [9, 4]
    assert not _say(play, MIRA, f"power:{MEND['ability_id']}", target="player").refused
    assert _mended(_turn(play), MIRA) == ["player"] and play.who(MIRA)["cell"] != [9, 4]
    _turn(play)
    assert play.who(MIRA)["cell"] == [9, 4]


# -- orders that lapse ---------------------------------------------------------------------------------------------------
def test_an_order_for_a_foe_that_stepped_away_lapses_and_is_told() -> None:
    dart = {**DART, "range": 4}
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 4), "role": FRONT, "powers": [dart]}}, (6, 4))
    assert not _say(play, MIRA, f"power:{dart['ability_id']}", target=T1).refused
    play.who(T1)["cell"] = [20, 4]
    turn = play.do("end_turn")
    rows = _by(turn.report["other_turns"], MIRA)
    assert [row for row in rows if row.get("kind") == "order_lapsed"] and not any(row.get("power") for row in rows)
    assert any("Mira" in line and "Fire Dart" in line for line in turn.lines), turn.lines
    assert play.who(MIRA)["cell"] != [3, 4] and not _row(play, MIRA).get("power_order")


# -- mending -------------------------------------------------------------------------------------------------------------
def test_one_who_mends_walks_to_the_hero_and_mends_in_the_same_turn() -> None:
    """Scenario 30."""
    party = {MIRA: {"cell": (7, 4), "role": FRONT, "powers": [TOUCH]}}
    play = _fight(ROOM, (2, 4), party, (22, 0))
    _hurt(play)
    assert _mended(_turn(play), MIRA) == ["player"] and _together(play, MIRA, "player")
    play = _fight(ROOM, (2, 4), party, (8, 4))  # with a foe beside her she stays and strikes
    _hurt(play)
    rows = _turn(play)
    assert not _mended(rows, MIRA) and _struck(rows, MIRA) == [T1] * len(_struck(rows, MIRA)) != []
    play = _fight(ROOM, (2, 4), {MIRA: {**party[MIRA], "cell": (21, 4)}}, (22, 0))
    _hurt(play)
    assert not _mended(_turn(play), MIRA) and play.who(MIRA)["cell"] == [5, 4]  # a run


def _on_her_way(**order: Any) -> GridFight:
    """Mira told to mend, two turns' walk off, after the first of them."""
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (21, 4), "role": FRONT, "powers": [TOUCH]}}, (23, 8))
    _hurt(play)
    assert not _say(play, MIRA, f"power:{TOUCH['ability_id']}", **order).refused
    assert not _mended(_turn(play), MIRA)
    assert play.who(MIRA)["cell"] == [5, 4] and _row(play, MIRA)["power_order"]["target"] == "player"
    assert not play.who(MIRA).get("powers_used")
    return play


@pytest.mark.parametrize("order", [{"target": "player"}, {}])
def test_an_order_to_mend_two_turns_off_is_carried_out_on_the_second(order: dict[str, Any]) -> None:
    play = _on_her_way(**order)
    assert _mended(_turn(play), MIRA) == ["player"] and not _row(play, MIRA).get("power_order")


@pytest.mark.parametrize("order", [{"target": "player"}, {}])
def test_told_to_strike_on_the_second_turn_she_does_and_mends_nobody(order: dict[str, Any]) -> None:
    play = _on_her_way(**order)
    cell = play.who(MIRA)["cell"]
    play.who(T1)["cell"] = [cell[0] + 2, cell[1]]
    assert not _say(play, MIRA, "strike", target=T1).refused
    rows = _turn(play)
    assert not _mended(rows, MIRA) and set(_struck(rows, MIRA)) == {T1} and not _row(play, MIRA).get("power_order")


def test_silenced_on_her_way_the_order_is_gone_and_in_the_next_fight_too() -> None:
    play = _on_her_way(target="player")
    afflictions.land(play.combat, MIRA, "silenced", source_id=T1)
    rows = _turn(play)
    assert not _mended(rows, MIRA) and not _row(play, MIRA).get("power_order")
    play = _on_her_way(target="player")
    play.combat["encounter_id"] = "encounter:another"
    play.who(MIRA)["cell"] = [3, 7]
    _hurt(play, share=1)
    assert not _mended(_turn(play), MIRA)


def test_the_heros_own_mending_wants_range_and_sight_but_for_themselves() -> None:
    rows = ["." * 12, "." * 12, "#" * 12, "." * 12]
    mend: dict[str, Any] = {"ability": ability_use.in_fight(MEND), "ability_name": "Mend", "cost": 4}
    for cell, refused in (((4, 1), False), ((9, 1), True), ((3, 3), True)):
        play = _fight(rows, (3, 1), {MIRA: {"cell": cell, "role": FRONT}}, (11, 0))
        play.who(MIRA)["hp"] = 10
        _hurt(play)
        turn = play.do("ability", MIRA, **mend)
        assert turn.refused is refused, (cell, turn.lines)
        if refused:
            assert not turn.changes and play.do("ability", "", **mend).refused is False


# -- standing guard, and falling back ------------------------------------------------------------------------------------
def test_the_hero_goes_to_the_one_they_defend_and_takes_the_next_blow_at_her() -> None:
    """Scenario 31."""
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (9, 4), "role": FRONT}}, (10, 4), foe=SHARP)
    rows = _turn(play, "defend", MIRA)
    assert _together(play, "player", MIRA) and set(_struck(rows, T1)) == {"player"}
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (15, 4), "role": FRONT}}, (16, 4), foe=SHARP)
    left = deepcopy(play.document)
    refused = play.do("defend", MIRA)
    assert refused.refused and not refused.changes and play.document == left


def test_the_party_falls_back_and_goes_at_them_again() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (6, 5), "role": FRONT}}, (6, 4))
    rows = _turn(play, "fall_back")
    x, y = play.who(MIRA)["cell"]
    assert [x, y] != [6, 5] and not _struck(rows, MIRA)
    assert play.who(T1)["cell"] == [5, 4]  # it has moved up to the hero, who gave ground in no other way
    _turn(play)
    assert T1 in distance.in_hand(play.combat, MIRA)


# -- whom each role leaves -----------------------------------------------------------------------------------------------
def test_one_in_front_strikes_who_is_beside_her_unless_she_is_sent() -> None:
    """Scenario 33."""
    play = _fight(ROOM, (3, 4), {MIRA: {"cell": (9, 4), "role": FRONT}}, (4, 4), (10, 4), foe=SHARP)
    assert set(_struck(_turn(play, "attack", T1), MIRA)) == {T2} and play.who(MIRA)["cell"] == [9, 4]
    _say(play, MIRA, "strike", target=T1)
    rows = _turn(play)
    kinds = [(row.get("actor_id"), row.get("target_id")) for row in rows if "hit" in row]
    assert kinds.index((T2, MIRA)) < kinds.index((MIRA, T1))


@pytest.mark.parametrize(("beside", "goes"), [(1, True), (2, False)])
def test_a_protector_goes_to_their_ward_past_one_foe_and_not_past_two(beside: int, goes: bool) -> None:
    play = _fight(ROOM, (4, 4), {MIRA: {"cell": (10, 4), "role": KNIGHT}}, (3, 4), *((11, 4), (10, 5))[:beside], foe=TOUGH)
    _turn(play)
    assert _together(play, MIRA, "player") is goes


def test_a_wolf_that_runs_takes_a_blow_from_each_it_was_beside() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (7, 4), "role": FRONT}, BRAM: {"cell": (6, 5), "role": FRONT}}, (6, 4), (22, 0))
    blows = walking.as_it_flees(play.document["simulation_state"], play.combat, {}, T1)
    assert {row["actor_id"] for row in blows if "hit" in row} == {"player", MIRA, BRAM}





def test_one_with_only_a_bow_has_no_free_blow_by_hand() -> None:
    for held, strikes in (({"inventory": BOW}, False), ({}, True)):
        play = _fight(ROOM, (1, 1), {MIRA: {"cell": (8, 4), "role": FRONT, **held}}, (9, 4))
        assert distance.gets_to(play.combat, MIRA, T1)
        assert bool(walking.reacts(play.document["simulation_state"], deepcopy(play.combat), {}, MIRA, T1)) is strikes


def test_the_party_goes_in_the_order_of_the_fight_however_its_rows_are_kept() -> None:
    play = _fight(ROOM, (1, 1), {MIRA: {"cell": (8, 4), "role": FRONT}, BRAM: {"cell": (8, 6), "role": FRONT}}, (9, 4))
    said = [row["actor_id"] for row in play.combat["initiative_order"] if row["actor_id"] in (MIRA, BRAM)]
    rows = play.combat["participants"]
    for kept in (rows, dict(reversed(rows.items()))):
        assert distance.for_the_hero({**play.combat, "participants": kept}) == ["player", *said]
