"""The cards the grid sends, through the turn a card takes (docs/rpg/design/fight-tactics.md, 15): the foe chosen on the
grid is the one meant, also where two of a kind stand."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.party.members import member
from app.apps.rpg.session.turn import run
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companions_on_the_grid import FRONT, ROOM, T1, TOUGH, _by, _fight, _flanked, _turn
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
    assert run._card_turn(ctx, document, {"type": "card", "card": {"rolled": True, **card}}) == {"ok": True}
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
    assert _told(play, monkeypatch, "flank", T2) == ["Mira will go round the Troll."]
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
