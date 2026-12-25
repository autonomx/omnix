"""How each one in a fight on the map likes to stand and move (docs/rpg/design/fight-tactics.md, 6 and 15)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state.reduce_encounters import _noted
from app.apps.rpg.genesis.forge.world_forge_dossiers import _fallback_sections
from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon
from app.apps.rpg.rules.combat import foe_warnings, habits
from app.apps.rpg.rules.combat.fighters import person_foe
from app.apps.rpg.rules.combat.told import fight_told
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import (
    BOW, FRONT, ROOM, SHARP, T1, T2, T3, _by, _fight, _flanked, _say, _struck, _turn,
)
from tests.unit.rpg.test_foe_powers import MIRA

STAYING = {"role": FRONT, "hp": 4000, "max_hp": 4000}
WOLF = {**SHARP, "moves": "surround", "tactics": "weakest"}
SOLDIER = {**SHARP, "moves": "hold"}
SNIPER = {**SHARP, "moves": "keep_away", "attacks": [
    {"name": "bow", "points": 5, "damage_min": 1, "damage_max": 1, "mode": "shot"}]}
# The same ground with a wall along its top.
WALLED = ["#" * 24, *ROOM[:6]]
# A way through a wall two squares deep, the hero on its left.
DOOR = ["....##......", "....##......", "............", "....##......", "....##......"]
IN_THE_DOOR = {(4, 2), (5, 2)}


def _cells(play: GridFight, *who: str) -> set[tuple[int, int]]:
    return {tuple(play.who(one)["cell"]) for one in who}


def _kinds(rows: list[dict[str, Any]], actor: str) -> list[str]:
    return [row.get("how") or row.get("kind") or "blow" for row in _by(rows, actor)]


# -- surrounding -------------------------------------------------------------------------------------------------------
def test_a_pack_takes_somebody_from_two_sides_along_a_wall() -> None:
    """Scenario 3: the hero is far off, and she has a wall behind her."""
    play = _fight(WALLED, (1, 5), {MIRA: {"cell": (10, 1), **STAYING}}, (14, 3), (14, 4), (14, 2), foe=WOLF)
    _say(play, MIRA, "stay")
    assert set(_struck(_turn(play), T1)) == {MIRA}
    rows = [*_turn(play), *_turn(play)]
    assert {(9, 1), (11, 1)} <= _cells(play, T1, T2, T3) and play.who(MIRA)["cell"] == [10, 1]
    assert [row for row in rows if row.get("opposite")] and [row for row in rows if _flanked(row)]
    told = [row["flanked_with"] for row in rows if row.get("flanked_with")]
    assert len(told) == 1  # said as it begins, not at each blow


def test_with_the_hero_in_the_fallen_ones_square_a_wall_leaves_no_two_sides() -> None:
    """Scenario 3, its second half: against the wall there is one pair of squares, in the open there are four."""
    for rows, row, flanked in (WALLED, 1, False), (ROOM, 4, True):
        play = _fight(rows, (11, row), {MIRA: {"cell": (10, row), **STAYING}}, (9, row), (10, row + 1), foe=WOLF)
        _say(play, MIRA, "stay")
        did = [*_turn(play), *_turn(play)]
        assert _struck(did, T1) == _struck(did, T2) == [MIRA, MIRA]
        assert any(_flanked(blow) for blow in did if blow.get("target_id") == MIRA) is flanked


# -- holding -----------------------------------------------------------------------------------------------------------
def _at_the_door(*, struck: str = "", rows: list[str] = DOOR, **soldiers: Any) -> GridFight:
    """Two soldiers and their captain, who stood beside the hero while the fight was told in text, as it comes to the
    map."""
    play = _fight(rows, (1, 2), {}, None, None, None, foe=SOLDIER)
    play.who(T3).update(moves="press", leads=True, tactics="nearest")
    for foe in (T1, T2):
        play.who(foe).update(soldiers)
    for foe in (T1, T2, T3):
        play.who(foe)["engaged"] = ["player"]
    assert play.field.enter(play.combat, struck=struck)
    play.combat["on_grid"] = True
    play.field.read(play.combat)
    return play


def test_soldiers_hold_the_door_before_their_captain_and_come_when_nobody_does() -> None:
    """Scenario 6."""
    play = _at_the_door()
    assert _cells(play, T1, T2) == IN_THE_DOOR and play.who(T3)["cell"][0] > 5
    changes, lines = foe_warnings.announced(play.document["simulation_state"])
    assert changes and lines == [f"The {which} Troll takes its stand, and holds its place." for which in ("first", "second")]
    play.who(T3).update(moves="hold", post=play.who(T3)["cell"], idle=-9)  # the captain waits behind them
    assert not _by(_turn(play), T1) and not _by(_turn(play), T2) and _cells(play, T1, T2) == IN_THE_DOOR
    came = _turn(play)
    assert _kinds(came, T1)[0] == _kinds(came, T2)[0] == "leaves_place" and not _cells(play, T1, T2) & IN_THE_DOOR
    assert play.who(T1)["moves"] == "press" and "post" not in play.who(T1)


def test_shot_at_from_where_it_gets_at_nobody_one_that_holds_comes_on_its_next_turn() -> None:
    play = _at_the_door()
    play.combat["combat_log"].append({"kind": "attack", "actor_id": "player", "target_id": T1, "hit": True, "damage_applied": 4})
    rows = _turn(play)
    assert _kinds(rows, T1)[0] == "leaves_place" and _struck(rows, T1) == ["player"]
    assert not _by(rows, T2) and tuple(play.who(T2)["cell"]) in IN_THE_DOOR


def test_the_one_the_hero_struck_by_hand_holds_beside_them() -> None:
    play = _at_the_door(struck=T1)
    beside = play.who(T1)["cell"]
    assert max(abs(beside[0] - 1), abs(beside[1] - 2)) == 1 and play.who(T1)["post"] == beside
    assert tuple(play.who(T2)["cell"]) in IN_THE_DOOR
    struck = _at_the_door(struck=T3)  # with their captain struck at, there is nobody to hold it for
    assert struck.who(T1)["moves"] == struck.who(T2)["moves"] == "press" and not _cells(struck, T1, T2) & IN_THE_DOOR


def test_it_strikes_whoever_comes_and_goes_back_to_its_place() -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (1, 1), **STAYING}}, (6, 4), foe=SOLDIER)
    play.who(T1).update(post=[8, 4], watched=0)
    assert _struck(_turn(play), T1)  # the hero is beside it, away from its place: it strikes from where it stands
    play = _fight(ROOM, (5, 4), {}, (12, 4), foe=SOLDIER)
    play.who(T1).update(post=[14, 4], watched=0)
    assert _kinds(_turn(play), T1) == ["to_place"] and play.who(T1)["cell"] == [14, 4]


# -- keeping away ------------------------------------------------------------------------------------------------------
def test_a_sniper_steps_from_the_one_beside_it_every_other_turn_and_not_from_two() -> None:
    """Scenario 7."""
    play = _fight(ROOM, (8, 4), {}, (9, 4), foe=SNIPER)
    turn = play.do("end_turn")
    rows = turn.report["other_turns"]
    assert _kinds(rows, T1)[0] == "away" and _struck(rows, T1) == ["player"]
    assert [row for row in rows if row.get("actor_id") == "player" and row.get("target_id") == T1]  # the blow for leaving
    assert not play.field.beside(play.field.body(play.combat, T1), (play.field.hero,))
    play.who(T1)["cell"] = [9, 4]
    assert "away" not in _kinds(_turn(play), T1)
    assert _kinds(_turn(play), T1)[0] == "away"
    two = _fight(ROOM, (8, 4), {MIRA: {"cell": (10, 4), **STAYING}}, (9, 4), foe=SNIPER)
    assert "away" not in _kinds(_turn(two), T1) and two.who(T1)["cell"] == [9, 4]


def test_a_companion_who_shoots_steps_away_from_one_foe_and_not_from_two() -> None:
    """Scenario 23."""
    archer = {"role": "archer", "inventory": BOW, "hp": 4000, "max_hp": 4000}
    play = _fight(ROOM, (1, 1), {MIRA: {"cell": (9, 4), **archer}, "npc:bram": {"cell": (8, 4), **STAYING}}, (10, 4), foe=SHARP)
    rows = _turn(play)
    assert _kinds(rows, MIRA)[0] == "away" and _struck(rows, MIRA)
    assert [row for row in _by(rows, T1) if row.get("target_id") == MIRA]
    two = _fight(ROOM, (1, 1), {MIRA: {"cell": (9, 4), **archer}}, (10, 4), (8, 4), foe=SHARP)
    assert "away" not in _kinds(_turn(two), MIRA)


# -- where a habit comes from ------------------------------------------------------------------------------------------
def test_a_person_known_to_shoot_keeps_away_and_one_whose_calling_guards_holds() -> None:
    """Scenario 24, what this step has of it."""
    archer = person_foe("npc:sela", {"name": "Sela", "role": "archer"})
    assert habits.fitted(archer)["moves"] == "keep_away"
    guard = person_foe("npc:tarn", {"name": "Tarn", "role": "guard"})
    assert habits.fitted(guard)["moves"] == "hold"
    assert habits.fitted(guard, alone=True)["moves"] == habits.fitted(guard, comes_for=True)["moves"] == "press"
    told = person_foe("npc:tarn", {"name": "Tarn", "role": "guard", "moves": "hold"})
    assert habits.fitted(told, alone=True, comes_for=True)["moves"] == "hold"


@pytest.mark.parametrize(("definition", "moves"), [
    ({"archetype": "ranged"}, "press"), ({"archetype": "guardian"}, "hold"), ({"archetype": "skirmisher"}, "surround"),
    ({"archetype": "brute"}, "press"), ({"archetype": "guardian", "moves": "surround"}, "surround")])
def test_a_creatures_habit_is_its_authors_else_its_archetypes(definition: dict[str, Any], moves: str) -> None:
    assert habits.fitted({**SHARP, **habits.of_creature(definition)})["moves"] == moves


def test_a_phase_that_names_only_how_it_moves_leaves_the_rest() -> None:
    row = {"moves": "hold", "tactics": "protect", "pace": "slow", "post": [1, 1]}
    habits.takes_up(row, moves="press")
    assert row["moves"] == "press" and row["tactics"] == "protect" and row["pace"] == "slow" and "post" not in row


# -- what the hero knows of it -----------------------------------------------------------------------------------------
def _keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(map(str, value)).union(*map(_keys, value.values()))
    return set().union(*map(_keys, value)) if isinstance(value, (list, tuple)) else set()


def test_how_one_fights_is_told_only_once_it_was_seen() -> None:
    """Scenario 41, in the fight: and no square of anybody's goes with it."""
    play = _fight(ROOM, (8, 4), {}, (9, 4), (20, 8), foe=SNIPER)
    before = fight_told(play.combat)
    assert "habit" not in _keys(before)
    _turn(play)
    after = fight_told(play.combat)
    assert after["participants"][T1]["habit"] == "keep_away" and "habit" not in after["participants"][T2]
    assert not _keys(after) & {"cell", "path", "post", "moves", "shown", "archetype", "size", "reach", "pace", "tactics"}


# -- what the hero learns, and what they are never told beforehand -------------------------------------------------------
def test_a_kind_s_note_keeps_how_it_fights_when_its_weakness_is_learned_later() -> None:
    """Scenario 36."""
    first = _noted({}, {"met": 1, "rank": "normal"})
    seen = _noted(first, {"habit": "keep_away"})
    later = _noted(seen, {"met": 1, "beaten": 1, "learned": "fire"})
    assert (first["habit"], seen["habit"], later["habit"]) == ("", "keep_away", "keep_away")
    assert (later["met"], later["beaten"], later["learned"]) == (2, 1, "fire")


def test_a_kind_already_seen_is_known_as_it_joins_and_only_by_what_it_does() -> None:
    simulation = {"ecology": {"bestiary": {"creature:sniper": {"met": 1, "habit": "keep_away"}}}}
    sniper = {"definition_id": "creature:sniper", "moves": "keep_away"}
    assert habits.known(habits.recalled(simulation, sniper)) == "keep_away"
    assert not habits.known(habits.recalled(simulation, {**sniper, "moves": "press"}))
    assert not habits.known(habits.recalled(simulation, {**sniper, "definition_id": "creature:wolf"}))


OF_FIGHTING = {"moves": "keep_away", "tactics": "weakest", "size": 2, "reach": 2, "pace": "quick", "archetype": "artillery",
               "behaviour": "ambushes", "group": "solitary", "fights_from": "distance", "build": "large", "pace_word": "quick",
               "creature_archetype": "artillery", "creature_behaviour": "ambushes"}


def test_the_page_about_a_creature_has_no_word_of_how_it_fights() -> None:
    """Scenario 41: the hero reads of snipers before meeting one."""
    canon = {"bestiary": [{"id": "creature:sniper", "name": "Quarry Sniper", "description": "They keep to the old quarry.",
                        "habitat": "the quarry's rim", **OF_FIGHTING}]}
    pages = project_published_canon(canon, campaign_id="c", canon_revision=1)["documents"]
    told = " ".join(str(page) for page in pages if "Sniper" in str(page))
    assert "the quarry" in told
    assert not [word for word in ("keep_away", "Keep Away", "weakest", "Weakest", "artillery", "Artillery", "ambushes", "Ambushes", "quick",
                                  "Quick", "Fights", "Reach", "Pace") if word in told]


def test_a_world_forge_page_of_one_section_has_no_word_of_it_either() -> None:
    sections = _fallback_sections({"id": "thr:sniper", "name": "Quarry Sniper", "habitat": "the rim", **OF_FIGHTING}, card_type="threat",
                                  content={}, entity_id="thr:sniper", short_summary="They keep to the old quarry.")
    assert "the rim" in str(sections)
    assert not [word for word in ("keep_away", "artillery", "ambushes", "distance") if word in str(sections)]
