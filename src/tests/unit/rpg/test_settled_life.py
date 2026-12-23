"""A settled life and the wish that waits for it (docs/rpg/design/life-stories.md, section 4): what somebody with a
seat, or a part in a story still going, may have fall to them, begin and be asked into."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.arc import threads
from app.apps.rpg.rules.aspirations import day as wishes
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import nature, turns, view
from app.apps.rpg.rules.life_stories import switch
from app.apps.rpg.rules.undertakings import choose, day, ending, people, settled_life, steps, troubles
from app.apps.rpg.rules.undertakings import figures as F
from tests.unit.rpg.test_aspirations_getting_there import _ambitious, _wish
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, MIRI, ORIK, TOMAS, _apply, _document, _sim

DAY = 1440
U = "undertaking:1:0"
POT = f"pot:{U}"
HERE = [ELARA, MIRI, ORIK, TOMAS]


@pytest.fixture(autouse=True)
def _rules_on(monkeypatch) -> None:
    monkeypatch.setattr(switch, "HOLD", True)


def _seat(monkeypatch, *who: str) -> None:
    monkeypatch.setattr(settled_life, "seated", lambda simulation: set(who))


def _story(document: dict, *cast: str, status: str = "running") -> dict:
    document["simulation_state"].setdefault("arc", {})["threads"] = [
        {"id": "side-1", "status": status, "acts": [{"quest_id": "quest:done", "cast": list(cast)}]}]
    return document


def _plan(kind: str, who: str = ORIK, why: dict | None = None, **more) -> dict:
    return {"id": U, "kind": kind, "settlement": SQUARE, "since": 1, "stage": "getting_ready",
            "members": [{"npc_id": who, "role": "leader", "since": 1}], "why": why or {"trouble": DEBT["id"]},
            "aim": {"sum": 40, "trade": "food", "deals": ["goods:food"], "market": SQUARE, "place": SQUARE},
            "steps": [], "pot": POT, **more}


def _begun(plan: dict) -> dict:
    return _apply(_document(), [c.TroubleBegan(trouble=DEBT), c.UndertakingBegan(undertaking=plan)])


# -- who ----------------------------------------------------------------------------------------------------------------

def test_a_seat_or_a_part_in_a_story_still_going_makes_a_settled_life_and_a_finished_one_keeps_nobody(monkeypatch):
    _seat(monkeypatch, ORIK)
    going = _sim(_story(_document(), ELARA))
    assert settled_life.may_live(going) == {ORIK, ELARA}
    assert {ORIK, ELARA} <= people.never_picked(going, lawless=False)  # they stay on the list that hands out all
    over = _sim(_story(_document(), ELARA, status="resolved"))
    assert over["arc"]["threads"][0]["status"] not in threads.UNRESOLVED
    assert settled_life.may_live(over) == {ORIK}
    assert ELARA not in people.never_picked(over, lawless=False)
    monkeypatch.setattr(switch, "HOLD", False)
    assert settled_life.may_live(going) == set()
    assert ELARA in people.never_picked(over, lawless=False)  # as it was


def test_any_other_reason_still_keeps_them_out(monkeypatch) -> None:
    _seat(monkeypatch, MIRI)  # she keeps the guild's board too
    assert MIRI in people.otherwise_kept(_sim(_document()), lawless=False)
    assert settled_life.may_live(_sim(_document())) == set()


# -- an ordinary trouble ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["owes", "short", "wants_out"])
def test_where_everybody_has_a_settled_life_a_debt_or_a_sum_short_falls_and_wanting_out_never(monkeypatch, kind):
    monkeypatch.setattr(F, "ORDINARY_KINDS", ((kind, 1),))
    monkeypatch.setattr(F, "ORDINARY_IN", 100)
    simulation = _sim(_document())
    week = troubles._week(simulation)
    assert troubles.ordinary(simulation, week, SQUARE, HERE, fit=set()) == []
    fell = troubles.ordinary(simulation, week, SQUARE, HERE, fit=set(), settled=set(HERE))
    if kind == "wants_out":
        assert fell == []
        return
    [began] = fell
    assert (began.trouble["kind"], began.trouble["who"] in HERE) == (kind, True)
    assert (began.trouble["about"] in HERE) == (kind == "owes")


# -- what they may begin ------------------------------------------------------------------------------------------------

def _offered(document: dict, who: str, settled: set[str]) -> set[str]:
    return {module.KIND for _, npc, _, module, _ in choose._candidates(
        _sim(document), SQUARE, [who], 1, never=set(), recent={}, settled=settled) if npc == who}


def test_they_begin_one_of_the_six_for_a_trouble_and_nothing_for_a_wish() -> None:
    seller = "npc:seraphine-valecourt"
    short = _apply(_document(), [c.TroubleBegan(trouble={**DEBT, "who": seller, "about": "", "kind": "short"})])
    assert _offered(short, seller, set()) - set(settled_life.MAY)
    assert _offered(short, seller, {seller}) == {"raise_coin"}
    wishing = _apply(_ambitious(), [_wish(ELARA, "learn_trade", {"trade": "shopkeeping"})])
    assert _offered(wishing, ELARA, set())
    assert _offered(wishing, ELARA, {ELARA}) == set()


# -- a plan under way when it begins ------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", sorted(choose.KINDS))
def test_a_plan_they_lead_is_dropped_unless_it_is_one_of_the_six_for_a_trouble(monkeypatch, kind) -> None:
    document = _begun(_plan(kind))
    assert day.begun_day(_sim(document), 3) == []
    _seat(monkeypatch, ORIK)
    dropped = day.begun_day(_sim(document), 3)
    if kind in settled_life.MAY:
        assert dropped == []
        return
    document = _apply(document, dropped)
    row = _sim(document)["undertakings"]["live"][U]
    assert (row["end"]["result"], row["end"]["cause"]) == ("dropped", {"settled_life": ORIK})
    done = day.settle_day(_sim(document), 3)
    assert not [one for one in done if type(one).__name__ in ("StallOpened", "WorkChanged", "HomeMoved")]
    document = _apply(document, done)
    assert U not in _sim(document)["undertakings"]["live"]
    assert not ending.pot_holds(_sim(document), row)
    assert troubles.tried(troubles.troubles(_sim(document))[DEBT["id"]]) == set()  # the way isn't crossed off


def test_one_of_the_six_begun_for_a_wish_is_dropped_too(monkeypatch) -> None:
    _seat(monkeypatch, ORIK)
    document = _begun(_plan("raise_coin", why={"aspiration": f"aspiration:{ORIK}:1"}))
    [dropped] = day.begun_day(_sim(document), 3)
    assert (dropped.result, dropped.cause) == ("dropped", {"settled_life": ORIK})


def _step(name: str, does: str, who: str, **more) -> dict:
    return {"step": name, "does": does, "who": who, "at": SQUARE, "from": 5 * DAY, "to": 5 * DAY + 60,
            "state": "planned", **more}


def test_somebody_elses_burglary_they_leave_with_their_steps_and_a_meeting_to_ask_them_never_makes_them_one(
        monkeypatch) -> None:
    _seat(monkeypatch, ELARA)
    asked = _begun(_plan("burgle", steps=[_step("s1", "recruit", ORIK, **{"with": ELARA}),
                                          _step("s2", "look_over", ORIK)]))
    [called_off] = day.begun_day(_sim(asked), 3)
    assert (called_off.step_id, called_off.state) == ("s1", "failed")
    joined = _begun(_plan("burgle", steps=[_step("s2", "look_over", ELARA), _step("s3", "look_over", ORIK)]))
    joined = _apply(joined, [c.MemberChanged(undertaking_id=U, npc_id=ELARA, joined=True, day=1)])
    document = _apply(joined, day.begun_day(_sim(joined), 3))
    row = _sim(document)["undertakings"]["live"][U]
    assert [one["step"] for one in row["steps"] if one["state"] == "failed"] == ["s2"]
    assert ELARA not in [one["npc_id"] for one in row["members"] if one.get("in") is not False]


def test_a_meeting_agreed_long_ago_makes_nobody_with_a_settled_life_a_member(monkeypatch) -> None:
    met = _step("s1", "recruit", ORIK, **{"with": ELARA})
    asked = _sim(_begun(_plan("burgle", steps=[met])))
    _seat(monkeypatch, ELARA)
    [failed] = steps.take(asked, U, met, since=5 * DAY)
    assert (failed.step_id, failed.state) == ("s1", "failed")


def test_what_was_done_before_runs_out_its_days(monkeypatch) -> None:
    _seat(monkeypatch, ORIK)
    document = _begun(_plan("burgle"))
    document = _apply(document, [c.UndertakingSettled(undertaking_id=U, result="worked", cause={}, day=2)])
    assert day.begun_day(_sim(document), 3) == []


# -- a wish that waits --------------------------------------------------------------------------------------------------

def _wishing(**extra) -> dict:
    return _apply(_ambitious(), [_wish(ELARA, "learn_trade", {"trade": "shopkeeping"}, day=10, **extra)])


def _lived(document: dict, first: int, last: int) -> dict:
    for today in range(first, last + 1):
        document = _apply(document, [one for one in wishes.lives_day(_sim(document), today)
                                     if one.npc_id == ELARA])
    return document


def test_a_paused_wish_keeps_every_day_it_had_left(monkeypatch) -> None:
    tried = {"need": "teacher", "with": "npc:somebody", "cause": "refused", "day": 12, "undertaking": U}
    document = _apply(_wishing(), [_wish(ELARA, "learn_trade", {"trade": "shopkeeping"}, day=12, turn="tried", tried=tried),
                                   _wish(ELARA, "learn_trade", {"trade": "shopkeeping"}, day=13, turn="set_aside",
                                         state="set_aside", until=193)])
    before = nature.row_of(_sim(document), ELARA)
    _seat(monkeypatch, ELARA)
    waiting = _lived(document, 20, 219)
    row = nature.row_of(_sim(waiting), ELARA)
    assert (row["paused"], row["state"], row["until"]) == (20, "set_aside", 193)  # 193 came and went
    assert nature.paused(_sim(waiting), ELARA)
    _seat(monkeypatch)
    on = nature.row_of(_sim(_lived(waiting, 220, 220)), ELARA)
    assert "paused" not in on
    assert (on["since"], on["until"], on["tried"][0]["day"]) == (before["since"] + 200, 393, 212)
    assert nature.row_of(_sim(_lived(waiting, 220, 392)), ELARA)["state"] == "set_aside"
    assert nature.row_of(_sim(_lived(waiting, 220, 393)), ELARA)["state"] == "pursued"


def test_while_it_waits_nothing_uses_it(monkeypatch) -> None:
    document = _apply(_wishing(), [c.AspirationLearned(npc_id=ELARA, aspiration_id=f"aspiration:{ELARA}:1", how="told",
                                                       day=10)])
    assert A.candidates(_sim(document), ELARA, SQUARE, 20, choose.KINDS)
    _seat(monkeypatch, ELARA)
    document = _lived(document, 20, 20)
    simulation = _sim(document)
    assert A.candidates(simulation, ELARA, SQUARE, 21, choose.KINDS) == []
    assert view.known(simulation, ELARA)
    said, changed = turns.word(simulation, ELARA, turns.DISCOURAGE, 21)
    assert "changes nothing" in said and changed == []
    plan = _plan("learn", who=ELARA, why={"aspiration": f"aspiration:{ELARA}:1", "need": "teacher"})
    assert wishes.after_undertaking(simulation, plan, [], 21) == []
    assert [one for one in turns.events(simulation, 21) if one.npc_id == ELARA] == []


def test_a_death_ends_it_all_the_same(monkeypatch) -> None:
    _seat(monkeypatch, ELARA)
    document = _lived(_wishing(), 20, 20)
    monkeypatch.setattr("app.apps.rpg.foundation.state.kinship.alive", lambda simulation, who: who != ELARA)
    assert nature.row_of(_sim(_lived(document, 21, 21)), ELARA).get("state") == "unfulfilled"
