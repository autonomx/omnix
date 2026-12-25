"""A plan that was stopped ends (docs/rpg/design/life-stories.md, section 4): for the 19 kinds and each way of stopping
one, with coin in the pot and without; a stall with a spoiled step fails; one that opens answers what it was for."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as book
from app.apps.rpg.foundation.state import undertakings_book as U_BOOK
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.trade import purse
from app.apps.rpg.rules.undertakings import day, ending, moves
from app.apps.rpg.rules.undertakings.kinds import raise_coin, venture
from app.apps.rpg.rules.undertakings.troubles import troubles
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, TOMAS, _apply, _balanced, _document, _sim
from app.apps.rpg.foundation.state.undertakings_book import busy, stake_of

DAY = 1440
U = "undertaking:1:0"
SERAPHINE = "npc:seraphine-valecourt"  # who doesn't sell yet
POT = f"pot:{U}"
STOPS = {"answered": {"need_answered": DEBT["id"]}, "talked out of it": {"turned": TOMAS}, "doubts": {"doubt": TOMAS}}


def _plan(kind: str = "raise_coin", total: int = 40, why: dict | None = None, steps: list | None = None,
          who: str = TOMAS) -> dict:
    return {"id": U, "kind": kind, "settlement": SQUARE, "since": 1, "stage": "getting_ready",
            "members": [{"npc_id": who, "role": "leader", "since": 1}], "why": why or {"trouble": DEBT["id"]},
            "aim": {"sum": total, "trade": "food", "deals": ["goods:food"], "market": SQUARE, "place": SQUARE},
            "steps": steps or [{"step": "s1", "does": "raise_sum", "who": TOMAS, "at": "", "from": 2 * DAY,
                                "to": 32 * DAY, "state": "under_way"}], "pot": POT}


def _begun(kind: str = "raise_coin", *, pot: int = 0, stake: int = 0, total: int = 40, **more) -> dict:
    """Its plan under way, ``pot`` raised from the town's households and ``stake`` put in by the hero."""
    document = _document()
    document = _apply(document, [c.PurseChanged(delta_copper=500, reason="found", counterparty="outside"),
                                 c.TroubleBegan(trouble={**DEBT, "sum": total}),
                                 c.UndertakingBegan(undertaking=_plan(kind, total, **more))])
    if pot:
        document = _apply(document, [c.MarketGoodsMoved(transfers=[{"from": book.households_of(SQUARE), "to": POT,
                                                                    "amount": pot, "why": "raised"}])])
    return _given(document, stake) if stake else document


def _given(document: dict, coins: int, on: int = 2) -> dict:
    return _apply(document, [c.PurseChanged(delta_copper=-coins, reason=f"stake:{U}", counterparty=POT),
                             c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=on,
                                               did={"move": "help", "step": "s1", "coins": coins})])


def _row(document: dict) -> dict:
    return _sim(document)["undertakings"]["live"][U]


def _stopped(document: dict, how: str, on: int = 6) -> dict:
    changes: list = [c.UndertakingSettled(undertaking_id=U, result="stopped", cause=STOPS[how], day=on)]
    if how == "answered":
        changes.insert(0, c.TroubleSettled(trouble_id=DEBT["id"], how="answered", day=on))
    if how == "talked out of it":
        changes.insert(0, c.MemberChanged(undertaking_id=U, npc_id=TOMAS, joined=False, day=on))
    return _apply(document, changes)


# -- the 19 kinds, each way of stopping, with coin and without ----------------------------------------------------------

@pytest.mark.parametrize("how", sorted(STOPS))
@pytest.mark.parametrize("coin", [0, 30])
@pytest.mark.parametrize("kind", sorted(U_BOOK.KINDS))
def test_every_stopped_plan_ends_with_its_pot_emptied_and_its_person_free(kind, coin, how) -> None:
    if coin and kind in ("revenge", "sabotage"):
        pytest.skip("it raises nothing and takes nothing: it has no pot")
    document = _begun(kind, pot=coin, stake=coin // 2)
    before = purse(_sim(document))
    document = _stopped(document, how)
    if kind in ending.ENDS_ITSELF:
        assert ending.over(_sim(document), _row(document), 7) == []  # what follows it is its own to end
        for today in range(7, 30):
            document = _apply(document, day.settle_day(_sim(document), today))
    else:
        document = _apply(document, day.settle_day(_sim(document), 7))
    sim = _sim(document)
    assert U not in sim["undertakings"]["live"] and TOMAS not in busy(sim)
    assert POT not in market_trade.book_of(sim)[book.POTS] and _balanced(document)
    trouble = troubles(sim)[DEBT["id"]]
    assert not trouble.get("answering")
    if coin and kind in ending.ENDS_ITSELF:
        return  # a haul, shared out by its own rule
    assert (trouble["state"], kind in (trouble.get("tried") or ())) == (
        ("settled", False) if how == "answered" else ("open", True))
    if kind not in ending.ENDS_ITSELF:
        assert purse(sim) - before == coin // 2  # nothing of theirs was needed: all of it is theirs again


def test_a_plan_under_way_and_a_haul_being_kept_are_left_alone() -> None:
    assert ending.over(_sim(_begun(pot=9)), _row(_begun(pot=9)), 7) == []


# -- what the pot was part of -------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("found", "back"), [(10, 0), (30, 20), (100, 90), (None, 90)])
def test_what_came_in_beyond_the_sum_goes_back_to_the_hero_up_to_their_stake(found, back) -> None:
    document = _begun(stake=90, total=100)
    before = purse(_sim(document))
    document = _stopped(document, "answered")
    if found is not None:
        _sim(document)["undertakings"]["troubles"][DEBT["id"]]["found"] = found
    document = _apply(document, day.settle_day(_sim(document), 7))
    assert purse(_sim(document)) - before == back and _balanced(document)


def test_a_plan_that_outlived_its_trouble_says_itself_how_much_it_was_for() -> None:
    document = _stopped(_begun(pot=5, stake=20), "answered")
    del _sim(document)["undertakings"]["troubles"][DEBT["id"]]  # only the last settled ones are kept
    before = purse(_sim(document))
    document = _apply(document, day.settle_day(_sim(document), 300))
    assert purse(_sim(document)) - before == 20 and _balanced(document)
    assert U not in _sim(document)["undertakings"]["live"]


def test_a_stall_and_a_plan_for_a_wish_give_the_whole_stake_back() -> None:
    for kind, why in (("venture", None), ("raise_coin", {"aspiration": "aspiration:1", "need": "coin"})):
        document = _begun(kind, stake=30, why=why)
        before = purse(_sim(document))
        document = _apply(_stopped(document, "talked out of it"), [])
        document = _apply(document, day.settle_day(_sim(document), 7))
        assert purse(_sim(document)) - before == 30


def test_giving_what_was_needed_through_the_move_ends_the_plan_the_next_day() -> None:
    document = _begun(pot=12, stake=8)
    document = _apply(document, [c.UndertakingLearned(undertaking_id=U, fact="why", value=DEBT["id"], how="told",
                                                      source=TOMAS, day=2)])
    simulation = _sim(document)
    simulation["world_model"]["npcs"][TOMAS]["location_id"] = SQUARE
    at = replace(moves._at(simulation, U, "turn:9"), here=(TOMAS,))
    made = moves.answer_need(at, TOMAS)
    assert made.changes[0].delta_copper == -(40 - 12 - 8)  # what the pot holds counts toward it, the hero's stake too
    document = _apply(document, made.changes)
    before = purse(_sim(document))
    assert _row(document)["end"]["cause"] == {"need_answered": DEBT["id"], "gift": f"gift:{DEBT['id']}:turn:9"}
    document = _apply(document, day.settle_day(_sim(document), 7))
    assert U not in _sim(document)["undertakings"]["live"] and purse(_sim(document)) == before


# -- the hero's coin is never forgotten ---------------------------------------------------------------------------------

def test_coin_the_hero_put_in_stays_on_the_list_however_much_else_they_do() -> None:
    document = _begun(stake=5)
    did = {"move": "ask_about", "with": ELARA}
    for n in range(20):
        document = _apply(document, [c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=3,
                                                       did={**did, "fact": str(n)})])
    document = _given(_given(document, 7, on=4), 6, on=4)
    kept = _row(document)["hero"]["did"]
    assert [one["coins"] for one in kept if one["move"] == "help"] == [5, 13]  # one entry a day, where it first stood
    assert [one["fact"] for one in kept if one["move"] == "ask_about"] == [str(n) for n in range(4, 20)]
    assert kept[0]["coins"] == 5 and stake_of(_row(document)) == 18


# -- a stall ------------------------------------------------------------------------------------------------------------

def _stall(*states: str, kind: str = "short") -> dict:
    steps = [{"step": f"s{n}", "does": does, "who": SERAPHINE, "at": SQUARE, "from": 2 * DAY + n * 60,
              "to": 2 * DAY + n * 60 + 60} for n, does in enumerate(("find_place", "raise_sum", "get_tool"), start=1)]
    document = _begun("venture", pot=40, stake=10, steps=steps, who=SERAPHINE)
    _sim(document)["undertakings"]["troubles"][DEBT["id"]]["kind"] = kind
    return _apply(document, [c.StepTaken(undertaking_id=U, step_id=f"s{n}", state=state, minute=3 * DAY,
                                         by_hero=state == "spoiled")
                             for n, state in enumerate(states, start=1) if state != "planned"])


def test_a_stall_with_a_spoiled_step_fails_once_nothing_is_left_to_do() -> None:
    waiting = _stall("spoiled", "done", "planned")
    assert venture.settled(_sim(waiting), _row(waiting), 4) == []
    document = _stall("spoiled", "done", "done")
    before = purse(_sim(document))
    made = day.settle_day(_sim(document), 4)
    [settled] = [one for one in made if isinstance(one, c.UndertakingSettled)]
    assert (settled.result, settled.cause) == ("failed", {"spoiled": ["s1"]})
    document = _apply(document, made)
    assert purse(_sim(document)) - before == 10 and _balanced(document)
    assert troubles(_sim(document))[DEBT["id"]]["state"] == "open" and SERAPHINE not in busy(_sim(document))


def test_a_stall_that_opens_answers_what_it_was_for_and_isnt_noted_as_a_way_that_failed() -> None:
    document = _stall("done", "done", "done")
    document = _apply(document, venture.settled(_sim(document), _row(document), 4))
    trouble = troubles(_sim(document))[DEBT["id"]]
    assert (trouble["state"], trouble["settled"]["how"]) == ("settled", "answered") and not trouble.get("tried")
    settled_before = _apply(_stall("done", "done", "done"),
                            [c.TroubleSettled(trouble_id=DEBT["id"], how="paid", day=3)])
    made = venture.settled(_sim(settled_before), _row(settled_before), 4)
    assert not any(isinstance(one, c.TroubleSettled) for one in made)  # a meeting had settled it already


def test_raising_a_sum_still_ends_as_it_did() -> None:
    document = _begun(pot=40)
    document = _apply(document, [c.StepTaken(undertaking_id=U, step_id="s1", state="done", minute=5 * DAY)])
    made = raise_coin.settled(_sim(document), _row(document), 5)
    assert [change.type for change in made] == ["trouble_settled", "undertaking_settled", "market_goods_moved",
                                                "undertaking_ended"]
