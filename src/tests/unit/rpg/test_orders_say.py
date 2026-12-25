"""What a companion told to guard or to hang back does, and what the hero is told of it (docs/rpg/design/fight-tactics.md, 7
and 8; docs/rpg/improvements-after-vesper-9.md, 6)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules.combat import afflictions, walking
from app.apps.rpg.rules.combat.others import member_role_of, placed_as
from app.apps.rpg.rules.party import orders
from app.apps.rpg.foundation.state.party_book import member
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import (
    BACK, BOW, FRONT, KNIGHT, ROOM, SHARP, T1, T2, _by, _fight, _row, _say, _struck, _together, _turn,
)
from tests.unit.rpg.test_foe_powers import BRAM, MIRA

HEALTHY = {"hp": 4000, "max_hp": 4000}


def _gap(play: GridFight, foe: str = T1) -> int:
    (x, y), (a, b) = play.who(MIRA)["cell"], play.who(foe)["cell"]
    return max(abs(x - a), abs(y - b))


def _told(play: GridFight, who: str = MIRA) -> str:
    return str(_row(play, who).get("stance"))


def _hit_her(play: GridFight, foe: str = T1) -> None:
    """That foe struck her a moment ago."""
    play.combat.setdefault("combat_log", []).append(
        {"kind": "attack", "round": 1, "actor_id": foe, "target_id": MIRA, "hit": True, "damage": 1})


# -- guarding ------------------------------------------------------------------------------------------------------------
def test_the_answer_says_what_a_guard_does() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 4), "role": FRONT}, BRAM: {"cell": (2, 5), "role": FRONT}}, (20, 4))
    assert _say(play, MIRA, "guard").lines == [
        "Mira will guard you. Beside you, Mira takes the blows meant for you and strikes whoever attacks you, or else "
        "whoever is in reach."]
    assert _say(play, MIRA, "guard", target=BRAM).lines == [
        "Mira stops guarding you and will guard Bram. Beside them, Mira takes the blows meant for Bram and strikes whoever "
        "attacks Bram, or else whoever is in reach."]


def test_a_guard_beside_her_ward_takes_the_blow_and_one_who_stands_apart_goes_to_them() -> None:
    beside = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 5), "role": KNIGHT, **HEALTHY}}, (5, 3), foe=SHARP)
    _say(beside, MIRA, "guard")
    assert set(_struck(_turn(beside), T1)) == {MIRA}
    apart = _fight(ROOM, (0, 4), {MIRA: {"cell": (23, 4), "role": KNIGHT, **HEALTHY}}, (1, 3), foe=SHARP)
    _say(apart, MIRA, "guard")
    assert set(_struck(_turn(apart), T1)) == {"player"} and _column(apart) < 23


def _column(play: GridFight) -> int:
    return int(play.who(MIRA)["cell"][0])


def test_a_guard_strikes_whoever_attacked_her_ward_first_and_else_whoever_is_in_reach() -> None:
    play = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 4), "role": FRONT}}, (6, 3), (5, 5))
    _say(play, MIRA, "guard")
    play.combat.setdefault("combat_log", []).append(
        {"kind": "attack", "round": 1, "actor_id": T2, "target_id": "player", "hit": False})
    assert set(_struck(_turn(play), MIRA)) == {T2}
    gone = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 4), "role": FRONT}}, (6, 4), (20, 4))
    _say(gone, MIRA, "guard")
    gone.combat.setdefault("combat_log", []).append(  # it struck the hero, and moved off
        {"kind": "attack", "round": 1, "actor_id": T2, "target_id": "player", "hit": False})
    assert set(_struck(_turn(gone), MIRA)) == {T1} and _together(gone, MIRA, "player")
    nobody = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 4), "role": FRONT}}, (6, 4))
    _say(nobody, MIRA, "guard")
    assert set(_struck(_turn(nobody), MIRA)) == {T1} and _together(nobody, MIRA, "player")


def test_a_guard_who_cannot_get_there_says_once_that_nobody_is_guarding() -> None:
    walled = [("." * 8 + "#" + "." * 15) for _ in range(9)]
    play = _fight(walled, (2, 4), {MIRA: {"cell": (12, 4), "role": FRONT}}, (20, 4))
    _say(play, MIRA, "guard")
    turn = play.do("end_turn")
    assert "Mira can't get to you. Nobody is guarding you." in turn.lines, turn.lines
    assert not [row for row in _turn(play) if row.get("kind") == "no_guard"]  # said once


def test_a_guard_who_is_held_says_it_too_and_not_that_nobody_guards_when_another_does() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (12, 4), "role": FRONT}, BRAM: {"cell": (3, 4), "role": FRONT}}, (20, 4))
    _say(play, MIRA, "guard")
    _say(play, BRAM, "guard")
    assert afflictions.land(play.combat, MIRA, "pinned", source_id=T1) == "landed"
    play.who(T1)["cell"] = [13, 4]  # somebody to strike, or the turn is lost to it
    turn = play.do("end_turn")
    assert [line for line in turn.lines if "can't get to" in line] == ["Mira can't get to you."], turn.lines


def test_a_guard_who_is_held_with_nobody_beside_her_says_once_that_nobody_is_guarding() -> None:
    """The build's review: with nobody in reach to strike her turn was passed over, and the hero was told nothing."""
    for foe in ((3, 4), (20, 4)):
        play = _fight(ROOM, (2, 4), {MIRA: {"cell": (12, 4), "role": FRONT}}, foe)
        _say(play, MIRA, "guard")
        assert afflictions.land(play.combat, MIRA, "pinned", source_id=T1) == "landed"
        turn = play.do("end_turn")
        assert turn.lines.count("Mira can't get to you. Nobody is guarding you.") == 1, turn.lines
        assert not [line for line in play.do("end_turn").lines if "can't get to" in line]


def test_a_guard_sent_at_a_foe_and_then_held_is_said_to_be_held() -> None:
    """The second review: her turn was lost, and nothing said why."""
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (12, 4), "role": FRONT}}, (3, 4))
    _say(play, MIRA, "guard")
    _say(play, MIRA, "strike", target=T1)
    assert afflictions.land(play.combat, MIRA, "pinned", source_id=T1) == "landed"
    turn = play.do("end_turn")
    assert [line for line in turn.lines if "Mira" in line and "pinned" in line], turn.lines


def test_one_who_is_no_fighter_strikes_while_told_to_guard_or_to_hold_a_place() -> None:
    """The build's review: "will guard you, and strikes whoever attacks you" was said of a baker who never struck."""
    idle = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 4), "role": BACK}}, (6, 4))
    assert not _struck(_turn(idle), MIRA)
    guard = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 4), "role": BACK}}, (6, 4))
    _say(guard, MIRA, "guard")
    assert set(_struck(_turn(guard), MIRA)) == {T1} and _together(guard, MIRA, "player")
    hold = _fight(ROOM, (4, 4), {MIRA: {"cell": (5, 4), "role": BACK}}, (6, 4))
    _say(hold, MIRA, "stay", cell=(5, 4))
    assert set(_struck(_turn(hold), MIRA)) == {T1} and hold.who(MIRA)["cell"] == [5, 4]


# -- hanging back --------------------------------------------------------------------------------------------------------
def test_told_to_hang_back_with_nobody_after_her_she_strikes_nobody_and_never_comes_nearer() -> None:
    play = _fight(ROOM, (6, 4), {MIRA: {"cell": (8, 4), "role": FRONT}}, (12, 4))
    assert _say(play, MIRA, "back").lines == [
        "Mira will hang back and keep away from the foes, striking only one who attacks them."]
    for _ in range(3):
        before = _gap(play)
        play.do("end_turn")
        mine = _by(play.combat["combat_log"], MIRA)
        assert not [row for row in mine if "hit" in row]
        assert _gap(play) >= min(before, 2)
    assert play.who(MIRA)["cell"][0] < 8


def test_with_every_way_past_a_foes_reach_she_stays_and_strikes_nobody() -> None:
    hall = ["#" * 12, "." * 12, "#" * 12]
    play = _fight(hall, (0, 1), {MIRA: {"cell": (11, 1), "role": FRONT}}, (10, 1))
    _say(play, MIRA, "back")
    play.do("end_turn")
    log = play.combat["combat_log"]
    first = next((at for at, row in enumerate(log) if row.get("target_id") == MIRA and "hit" in row), len(log))
    assert not _struck(log[:first], MIRA) and play.who(MIRA)["cell"] == [11, 1]


def test_struck_by_a_foe_in_reach_she_strikes_that_one_only_and_does_not_follow_it() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (10, 4), "role": FRONT}}, (11, 4), (10, 5))
    _say(play, MIRA, "back")
    _hit_her(play, T2)
    assert set(_struck(_turn(play), MIRA)) == {T2}
    off = _fight(ROOM, (2, 4), {MIRA: {"cell": (10, 4), "role": FRONT}}, (18, 4))
    _say(off, MIRA, "back")
    _hit_her(off)
    off.do("end_turn")
    assert not _struck(off.combat["combat_log"], MIRA) and _column(off) <= 10


def test_a_shooter_told_to_hang_back_does_not_shoot_and_strikes_for_one_turn_when_sent() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 4), "role": FRONT, "inventory": BOW}}, (16, 4))
    _say(play, MIRA, "back")
    assert not _struck(_turn(play), MIRA)
    play.who(T1)["cell"] = [16, 4]
    assert not _say(play, MIRA, "strike", target=T1).refused
    assert set(_struck(_turn(play), MIRA)) == {T1} and _told(play) == "back"
    play.who(T1)["cell"] = [16, 4]
    play.combat["combat_log"] = [row for row in play.combat["combat_log"] if row.get("target_id") != MIRA]
    assert not _struck(_turn(play), MIRA)


def test_one_who_hangs_back_gives_no_free_blow_at_a_foe_that_did_not_strike_her() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (10, 4), "role": FRONT}}, (11, 4))
    _say(play, MIRA, "back")
    simulation = play.document["simulation_state"]
    play.who(MIRA)["holds_back"] = True
    assert walking.reacts(simulation, play.combat, {}, MIRA, T1) is None
    _hit_her(play)
    assert walking.reacts(simulation, play.combat, {}, MIRA, T1)


def test_told_to_hang_back_by_name_of_a_foe_she_is_not_sent_at_it() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 4), "role": FRONT}}, (12, 4))
    _say(play, MIRA, "strike", target=T1)
    _say(play, MIRA, "back", target=T1)
    assert _told(play) == "back" and not _row(play, MIRA).get("strike_at")


def test_one_told_beforehand_is_placed_at_the_back() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 4), "role": FRONT}}, (12, 4))
    simulation = play.document["simulation_state"]
    assert placed_as(simulation, MIRA) == member_role_of(simulation, MIRA) == "front"
    _say(play, MIRA, "back")
    assert placed_as(play.document["simulation_state"], MIRA) == "keeps_back"


def test_told_to_hold_a_square_she_no_longer_hangs_back() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (10, 4), "role": FRONT}}, (11, 4))
    _say(play, MIRA, "back")
    assert _say(play, MIRA, "stay").lines == ["Mira stops hanging back and will hold where they stand."]
    assert _told(play) == "follow" and set(_struck(_turn(play), MIRA)) == {T1}


# -- one order in place of another ---------------------------------------------------------------------------------------
def test_an_order_that_replaces_another_says_which() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 4), "role": FRONT}, BRAM: {"cell": (2, 5), "role": FRONT}}, (20, 4))

    def said(stance: str, **more: Any) -> str:
        return str(_say(play, MIRA, stance, **more).lines[0])

    said("guard", target=BRAM)
    assert said("back").startswith("Mira leaves Bram's side and will hang back")
    assert said("back").startswith("Mira will hang back")  # the same again
    assert said("follow") == "Mira stops hanging back and comes to your side."
    assert said("guard").startswith("Mira will guard you.")
    assert said("stay", cell=(8, 4)) == "Mira leaves your side and will go there and hold it."
    assert said("flank").startswith("Mira leaves the place they held and ")
    assert said("strike", target=T1).startswith("Mira will go for ")
    assert said("follow").startswith("Mira gives up the flank and ")


def test_with_no_fight_on_the_order_stands_for_the_next_one() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (3, 4), "role": FRONT}}, (20, 4))
    document = play.document
    document["simulation_state"]["combat_state"] = {}
    given = orders.order(document["simulation_state"], MIRA, "back")
    assert given and given.lines == [
        "Mira will hang back in a fight and keep away from the foes, striking only one who attacks them."]
    document, _ = reduce(document, given.changes)
    assert (member(document["simulation_state"], MIRA) or {})["stance"] == "back"
