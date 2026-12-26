"""The cards the grid sends, through the turn a card takes (docs/rpg/design/fight-tactics.md, 15): the foe chosen on the
grid is the one meant, also where two of a kind stand."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.foundation.state.party_book import member
from app.apps.rpg.session.turn import run
from app.apps.rpg.session.turn.planning import PlannedAction, plan_action
from app.apps.rpg.session.turn.roll_offer import offer_card, roll_first_scope
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import BACK, FRONT, ROOM, SHARP, T1, TOUGH, _by, _fight, _flanked, _turn
from tests.unit.rpg.test_foe_powers import MIRA
from tests.unit.rpg.test_grid_orders import _here, _with
from tests.unit.rpg.test_powers import _ability

T2 = "enemy:creature-troll:2"
DART = _ability("Fire Dart", range=12)
BURST = _ability("Fire Burst", range=12, shape="burst")


def _sent(play: GridFight, monkeypatch: pytest.MonkeyPatch, card: Mapping[str, Any], *abilities: Mapping[str, Any]) -> Any:
    """The turn that card takes: its plan, and what came of it."""
    _here(play, monkeypatch)
    seen: dict[str, Any] = {}
    monkeypatch.setattr(run, "run_planned_turn", lambda session, **kept: seen.update(kept) or {"ok": True})
    ctx = type("Ctx", (), {"session_id": "s", "player_input": "I do that.", "trace_id": "t"})()
    document = _with(play, *abilities)
    assert run.structured_turn(ctx, document, {"type": "card", "card": {"rolled": True, **card}}) == {"ok": True}
    return seen["planned"], seen["resolution"]


def _harmed(play: GridFight, resolution: Any) -> set[str]:
    after, _ = reduce(play.document, resolution.changes)
    now = after["simulation_state"]["combat_state"]["participants"]
    return {who for who in (T1, T2) if now[who]["hp"] < play.who(who)["hp"]}


def test_a_power_goes_at_the_one_chosen_of_two_of_a_kind(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (2, 4), {}, (5, 4), (8, 6), foe=TOUGH)
    for foe in (T2, T1):
        planned, turn = _sent(play, monkeypatch, {"family": "ability", "target_id": DART["ability_id"], "second_target_id": foe}, DART)
        assert planned.second_target_id == foe and _harmed(play, turn) == {foe}, turn.lines


def test_a_burst_that_would_catch_her_is_asked_about_and_then_goes_where_it_was_aimed(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (9, 6), "role": FRONT}}, (5, 2), (8, 6), foe=TOUGH)
    card = {"family": "ability", "target_id": BURST["ability_id"], "second_target_id": T2}
    _, asked = _sent(play, monkeypatch, card, BURST)
    go_on = next(one.action for one in asked.choices if one.label == "Use it anyway")
    assert go_on["second_target_id"] == T2 and go_on["catching"] == [MIRA]
    planned, turn = _sent(play, monkeypatch, go_on, BURST)
    assert planned.second_target_id == T2 and not turn.choices and T1 not in _harmed(play, turn)


def test_a_foe_who_is_down_or_was_never_there_is_not_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (2, 4), {}, (5, 4), (8, 6), foe=TOUGH)
    play.who(T2).update(hp=0, status="defeated")
    for foe in (T2, "enemy:creature-troll:7"):
        planned, _ = _sent(play, monkeypatch, {"family": "ability", "target_id": DART["ability_id"], "second_target_id": foe}, DART)
        assert not planned.second_target_id


def _told(play: GridFight, monkeypatch: pytest.MonkeyPatch, order: str, foe: str) -> list[str]:
    _, turn = _sent(play, monkeypatch, {"family": "order", "target_id": MIRA, "second_target_id": foe, "slots": {"order": order}})
    play.document, _ = reduce(play.document, turn.changes)
    return list(turn.lines)


def test_she_goes_round_the_one_named_and_keeps_to_them(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (4, 6), "role": FRONT}}, (5, 3), (6, 4), foe=TOUGH)
    assert _told(play, monkeypatch, "flank", T2) == ["Mira will go round the second Troll."]
    assert (member(play.document["simulation_state"], MIRA) or {})["flanks"]["foe"] == T2
    for _ in range(2):
        blows = [row for row in _by(_turn(play), MIRA) if "hit" in row]
        assert blows and {row["target_id"] for row in blows} == {T2} and _flanked(blows[0])
    assert _told(play, monkeypatch, "flank", "") == ["Mira will flank the foe."]
    assert "flanks" not in (member(play.document["simulation_state"], MIRA) or {})


def test_she_is_sent_at_the_one_named(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (5, 4), {MIRA: {"cell": (4, 6), "role": FRONT}}, (5, 3), (9, 6), foe=TOUGH)
    _told(play, monkeypatch, "strike", T2)
    assert {row["target_id"] for row in _by(_turn(play), MIRA) if "hit" in row} == {T2}


def test_what_the_player_confirmed_stays_confirmed_when_they_roll_it_themselves(monkeypatch: pytest.MonkeyPatch) -> None:
    """With "Click to roll" on, "Use it anyway" is offered as a roll; the Roll is not asked about again."""
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (9, 6), "role": FRONT}}, (5, 2), (8, 6), foe=TOUGH)
    card = {"family": "ability", "target_id": BURST["ability_id"], "second_target_id": T2}
    _, asked = _sent(play, monkeypatch, card, BURST)
    go_on = next(one.action for one in asked.choices if one.label == "Use it anyway")
    ctx = type("Ctx", (), {"session_id": "s", "player_input": "Use it anyway", "trace_id": "t"})()
    with roll_first_scope("1"):
        offered = run.structured_turn(ctx, _with(play, BURST), {"type": "card", "card": go_on})["roll_offer"]["card"]
        assert offered["rolled"] is True and offered["catching"] == [MIRA]
        _, turn = _sent(play, monkeypatch, offered, BURST)
    assert not turn.choices and any("Fire Burst" in line for line in turn.lines), turn.lines


def test_an_offered_roll_keeps_whose_reach_was_left_and_how_they_go() -> None:
    planned = PlannedAction(mechanic="fight", ticks=1, reason="attack")
    reading = IntentCandidate(family="attack", target_id=T2, confidence=1.0, reason="card")
    card = {"family": "attack", "target_id": T2, "leaving": [T1], "means": "walk", "label": "Go anyway"}
    assert offer_card(planned, reading, card) == {"family": "attack", "target_id": T2, "leaving": [T1], "means": "walk"}
    assert offer_card(planned, reading) == {"family": "attack", "target_id": T2}


def test_with_no_way_at_all_to_the_one_named_she_fights_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = ["#" * 14, *["#" + "." * 8 + "#" + "." * 3 + "#" for _ in range(6)], "#" * 14]
    play = _fight(rows, (3, 4), {MIRA: {"cell": (3, 6), "role": FRONT}}, (6, 3), (11, 3), foe=TOUGH)
    _told(play, monkeypatch, "flank", T2)
    rows_of = [_by(_turn(play), MIRA) for _ in range(3)]
    assert all({row["target_id"] for row in did if "hit" in row} == {T1} for did in rows_of), rows_of
    assert [row["target_id"] for did in rows_of for row in did if row.get("kind") == "no_way_round"] == [T2]


def test_one_who_keeps_back_and_is_cut_off_strikes_whoever_is_beside_them(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = ["#" * 14, *["#" + "." * 8 + "#" + "." * 3 + "#" for _ in range(6)], "#" * 14]
    play = _fight(rows, (1, 1), {MIRA: {"cell": (5, 5), "role": BACK}}, (6, 5), (11, 3), foe={**TOUGH, "moves": "hold"})
    _told(play, monkeypatch, "flank", T2)
    assert {row["target_id"] for row in _by(_turn(play), MIRA) if "hit" in row} == {T1}


def test_on_the_way_round_the_one_named_she_keeps_clear_of_the_others_where_she_can(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (12, 5), {MIRA: {"cell": (3, 4), "role": FRONT}}, (6, 4), (11, 4), foe={**SHARP, "moves": "hold"})
    _told(play, monkeypatch, "flank", T2)
    assert not [row for row in _by(_turn(play), T1) if row.get("target_id") == MIRA]
    assert play.who(MIRA)["cell"] == [10, 3]


@pytest.mark.parametrize(("hero", "she", "beside", "named"), [((17, 4), (4, 4), (5, 4), (18, 4)), ((5, 4), (5, 6), (6, 6), (10, 5))])
def test_on_open_floor_she_leaves_the_foe_beside_her_for_the_one_named(
        monkeypatch: pytest.MonkeyPatch, hero: Any, she: Any, beside: Any, named: Any) -> None:
    """Every way there costs her a blow, and there is a way: she isn't cut off."""
    play = _fight(["." * 24 for _ in range(9)], hero, {MIRA: {"cell": she, "role": FRONT}}, beside, named, foe={**TOUGH, "moves": "hold"})
    _told(play, monkeypatch, "flank", T2)
    did = [row for _ in range(3) for row in _by(_turn(play), MIRA)]
    assert {row["target_id"] for row in did if "hit" in row} == {T2} and T2 in play.who(MIRA)["reaches"]


def test_an_offered_check_keeps_what_it_is_about_and_an_offered_way_in_stays_as_said() -> None:
    claim = IntentCandidate(family="check", target_id="npc:orik", confidence=1.0, reason="check:deceive", slots=ReadingSlots(claim="belong"))
    planned = plan_action(claim)
    card = offer_card(planned, claim)
    assert card == {"family": "check", "check": "deceive", "target_id": "npc:orik", "slots": {"claim": "belong"}}
    sneaking = IntentCandidate(family="move", target_id="loc:house", target_kind="place", confidence=1.0, reason="check:sneak")
    assert offer_card(plan_action(sneaking), sneaking)["enter"] == "sneak"
