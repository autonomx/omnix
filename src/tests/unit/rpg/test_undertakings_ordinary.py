"""Ordinary life's undertakings, step 6's first group (docs/rpg/design/undertakings.md, section 5): ``raise_coin``,
``employment``, ``collect``, ``learn``, ``help`` and ``make_peace``, whose troubles they answer and how each ends."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.coin_book import cash_of
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.occupation import work_of
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import bent, choose
from app.apps.rpg.rules.undertakings.bent import Bent
from app.apps.rpg.rules.undertakings.kinds import (
    collect,
    employment,
    help,
    learn,
    make_peace,
    raise_coin,
    talk,
)
from app.apps.rpg.rules.undertakings.troubles import troubles
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, MIRI, ORIK, TOMAS, _apply, _balanced, _document, _sim

DAY = 1440
U = "undertaking:1:0"
GUILD = "location:aurelia:wayfarer-guild"


def _character(**traits: int):
    return lambda *_: Bent({"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits})


def _trouble(who: str, kind: str, about: str = "", total: int = 0, tid: str = "trouble:0:t") -> dict:
    return {"id": tid, "who": who, "kind": kind, "about": about, "sum": total, "cause": {"from": "ordinary"},
            "since": 0}


def _begin(document: dict, module, npc: str, trouble: dict, trade: tuple) -> tuple[dict, dict]:
    document = _apply(document, [c.TroubleBegan(trouble=trouble)])
    record = module.begun(_sim(document), npc_id=npc, trouble=trouble, settlement=SQUARE, day=1, trade=trade,
                          undertaking_id=U)
    assert record is not None
    return _apply(document, [c.UndertakingBegan(undertaking=record)]), record


def _talked(document: dict, record: dict) -> dict:
    """Every talk kept: each step done at its hour."""
    return _apply(document, [c.StepTaken(undertaking_id=U, step_id=step["step"], state="done", minute=step["from"])
                             for step in record["steps"]])


def _live(document: dict) -> dict:
    return _sim(document)["undertakings"]["live"][U]


def _roll(monkeypatch, value: int) -> None:
    monkeypatch.setattr(talk, "roll", lambda *_: value)


def _ended(changes: list) -> c.UndertakingSettled:
    [settled] = [change for change in changes if isinstance(change, c.UndertakingSettled)]
    assert any(isinstance(change, c.UndertakingEnded) for change in changes)
    return settled


# -- the chooser: whose trouble each kind answers -----------------------------------------------------------------------

def test_a_debt_is_collected_by_the_one_owed_and_never_by_the_debtor_and_a_friend_helps_the_debtor() -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=DEBT),
                                    *ties.moved(_sim(_document()), MIRI, TOMAS, 0, "got_on", 0, to=2)])
    fit = choose._candidates(_sim(document), SQUARE, [ELARA, TOMAS, MIRI, ORIK], 1, never=set(), recent={})
    kinds = {(npc, module.KIND) for _, npc, trouble, module, _ in fit if trouble["id"] == DEBT["id"]}
    assert (ELARA, "collect") in kinds and (TOMAS, "collect") not in kinds
    assert (TOMAS, "raise_coin") in kinds and (ELARA, "raise_coin") not in kinds
    assert (MIRI, "help") in kinds and (ORIK, "help") not in kinds  # fond of him; a stranger isn't


def test_the_book_takes_every_kind_of_the_group() -> None:
    from app.apps.rpg.foundation.state import undertakings_book as book

    assert {"raise_coin", "employment", "collect", "learn", "help", "make_peace"} <= set(book.KINDS)
    assert set(choose.KINDS) == set(book.KINDS)


# -- collect --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("roll", "temper", "result", "how"), [
    (0, 3, "worked", "paid"), (35, 1, "worked", "forgiven"), (99, 5, "failed", "quarrel"), (99, 1, "failed", "")])
def test_asking_for_a_debt_is_paid_forgiven_given_more_time_or_a_quarrel(monkeypatch, roll, temper, result, how):
    monkeypatch.setattr(bent, "character_of", _character(temper=temper))
    _roll(monkeypatch, roll)
    document, record = _begin(_document(), collect, ELARA, DEBT, ("ask", []))
    assert record["steps"][0]["with"] == TOMAS and record["aim"]["from"] == TOMAS
    document = _talked(document, record)
    changes = collect.settled(_sim(document), _live(document), 4)
    assert _ended(changes).result == result
    settled = [change.how for change in changes if isinstance(change, c.TroubleSettled)]
    began = [change.trouble for change in changes if isinstance(change, c.TroubleBegan)]
    if how in ("paid", "forgiven"):
        assert settled == [how] and not began
    elif how == "quarrel":
        assert not settled and began[0]["kind"] == "quarrel" and began[0]["who"] == ELARA
        assert began[0]["about"] == TOMAS
    else:  # more time: the debt stays open, and collect isn't tried on it again
        after = _apply(document, changes)
        row = troubles(_sim(after))[DEBT["id"]]
        assert row["state"] == "open" and "collect" in row["tried"]
    assert all(not isinstance(change, (c.PurseChanged, c.MarketGoodsMoved)) for change in changes)  # no coin moves


def test_a_debt_paid_before_the_talk_is_dropped() -> None:
    document, record = _begin(_document(), collect, ELARA, DEBT, ("ask", []))
    document = _apply(_talked(document, record), [c.TroubleSettled(trouble_id=DEBT["id"], how="paid", day=3)])
    assert _ended(collect.settled(_sim(document), _live(document), 4)).result == "dropped"


# -- make_peace ------------------------------------------------------------------------------------------------------------

def _quarrel() -> tuple[dict, dict]:
    document = _document()
    simulation = _sim(document)
    cold = [*ties.moved(simulation, ELARA, TOMAS, 0, "argued", 0, to=-2, quarrel=True),
            *ties.moved(simulation, TOMAS, ELARA, 0, "argued", 0, to=-2, quarrel=True)]
    warm = [change for one, two in ((ELARA, MIRI), (MIRI, ELARA), (TOMAS, MIRI), (MIRI, TOMAS))
            for change in ties.moved(simulation, one, two, 0, "got_on", 0, to=1)]
    document = _apply(document, [*cold, *warm])
    quarrel = _trouble(ELARA, "quarrel", TOMAS)
    assert (TOMAS, [MIRI]) in make_peace.means(_sim(_apply(document, [c.TroubleBegan(trouble=quarrel)])), ELARA,
                                               SQUARE)
    return _begin(document, make_peace, ELARA, quarrel, (TOMAS, [MIRI]))


def test_a_go_between_mends_a_quarrel_whatever_the_week_or_it_goes_worse(monkeypatch) -> None:
    document, record = _quarrel()
    assert [(step["who"], step["with"]) for step in record["steps"]] == [(ELARA, MIRI), (MIRI, TOMAS)]
    document = _talked(document, record)
    _roll(monkeypatch, 0)
    mended = make_peace.settled(_sim(document), _live(document), 3)  # three days after the argument
    assert _ended(mended).result == "worked"
    assert sorted((change.npc_id, change.warmth) for change in mended if isinstance(change, c.TieMoved)) == sorted(
        [(ELARA, 0), (TOMAS, 0)])
    assert [change.how for change in mended if isinstance(change, c.TroubleSettled)] == ["forgiven"]
    _roll(monkeypatch, 99)
    worse = make_peace.settled(_sim(document), _live(document), 10)
    assert _ended(worse).result == "failed"
    assert sorted((change.npc_id, change.warmth) for change in worse if isinstance(change, c.TieMoved)) == sorted(
        [(ELARA, -3), (TOMAS, -3)])


# -- raise_coin ------------------------------------------------------------------------------------------------------------

def test_a_sum_is_raised_a_day_at_a_time_then_the_debt_is_paid_and_every_coin_accounted_for() -> None:
    document, record = _begin(_document(), raise_coin, TOMAS, DEBT, ("work", []))
    assert record["steps"][0]["does"] == "raise_sum" and record["aim"]["sum"] == 40
    for day in range(2, 40):
        changes = raise_coin.raised(_sim(document), _live(document), day)
        document = _apply(document, changes)
        assert _balanced(document)
        if any(change.state == "done" for change in changes if isinstance(change, c.StepTaken)):
            break
    else:
        pytest.fail("never raised")
    changes = raise_coin.settled(_sim(document), _live(document), day)
    assert _ended(changes).result == "worked"
    assert [change.how for change in changes if isinstance(change, c.TroubleSettled)] == ["paid"]
    document = _apply(document, changes)
    assert _balanced(document) and cash_of(market_trade.book_of(_sim(document)), f"pot:{U}") == 0


def test_a_sum_not_raised_in_time_leaves_the_debt_open_and_the_pot_goes_home() -> None:
    document, record = _begin(_document(), raise_coin, TOMAS, {**DEBT, "sum": 10**7}, ("work", []))
    for day in range(2, 40):
        document = _apply(document, raise_coin.raised(_sim(document), _live(document), day))
        if talk.failed(_live(document)):
            break
    changes = raise_coin.settled(_sim(document), _live(document), day)
    assert _ended(changes).result == "failed" and not any(isinstance(ch, c.TroubleSettled) for ch in changes)
    document = _apply(document, changes)
    assert _balanced(document) and troubles(_sim(document))[DEBT["id"]]["state"] == "open"


# -- employment ------------------------------------------------------------------------------------------------------------

def test_one_who_wants_out_is_taken_on_as_a_hand_in_the_keeper_s_hours_or_turned_away(monkeypatch) -> None:
    wants = _trouble(ELARA, "wants_out")
    trades = employment.means(_sim(_document()), ELARA, SQUARE)
    assert (GUILD, [MIRI]) in trades and employment.means(_sim(_document()), TOMAS, SQUARE) == []  # he keeps one
    document, record = _begin(_document(), employment, ELARA, wants, (GUILD, [MIRI]))
    document = _talked(document, record)
    _roll(monkeypatch, 0)
    changes = employment.settled(_sim(document), _live(document), 4)
    assert _ended(changes).result == "worked"
    [work] = [change for change in changes if isinstance(change, c.WorkChanged)]
    assert work.row["what"] == "hand" and work.row["where"] == GUILD and work.row["for"] == MIRI
    after = _apply(document, changes)
    assert work_of(_sim(after), ELARA).place == GUILD
    assert troubles(_sim(after))[wants["id"]]["state"] == "settled"
    _roll(monkeypatch, 99)
    refused = employment.settled(_sim(document), _live(document), 4)
    assert _ended(refused).cause == {"turned_away": MIRI}
    assert not any(isinstance(change, c.WorkChanged) for change in refused)


# -- learn ---------------------------------------------------------------------------------------------------------------

def test_a_keeper_agrees_to_teach_and_the_arrangement_is_kept_as_a_lesson_and_a_teaching_tie(monkeypatch) -> None:
    assert learn.able_in(_sim(_document()), MIRI) == {"shopkeeping"} and learn.able_in(_sim(_document()), ELARA) == set()
    wants = _trouble(ELARA, "wants_out")
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))  # a warm keeper will teach
    assert ("shopkeeping", [MIRI]) in learn.means(_sim(_document()), ELARA, SQUARE)
    document, record = _begin(_document(), learn, ELARA, wants, ("shopkeeping", [MIRI]))
    document = _talked(document, record)
    changes = learn.settled(_sim(document), _live(document), 4)
    assert _ended(changes).cause == {"agreed": MIRI, "trade": "shopkeeping"}
    [lesson] = [change.lesson for change in changes if isinstance(change, c.LessonsAgreed)]
    assert (lesson["teacher"], lesson["pupil"], lesson["trade"]) == (MIRI, ELARA, "shopkeeping")
    assert 3 <= len(lesson["weekdays"]) <= 6
    assert [(ch.trade, ch.level) for ch in changes if isinstance(ch, c.TradeLevelMoved)] == [("shopkeeping", "learning")]
    [kept] = [change for change in changes if isinstance(change, c.TieMoved)]
    assert kept.kept == "teaching"
    after = _apply(document, changes)
    assert "teaching" in ties.row_of(_sim(after), ELARA, MIRI)["kept"]
    assert troubles(_sim(after))[wants["id"]]["state"] == "open"  # learning isn't yet leaving
    monkeypatch.setattr(bent, "character_of", _character(warmth=2))  # not warm, no tie, no wish to pass it on: no
    assert _ended(learn.settled(_sim(document), _live(document), 4)).cause == {"refused": MIRI}


# -- help ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("total", "result"), [(1, "worked"), (10**6, "failed")])
def test_a_friend_s_help_settles_a_small_need_and_either_way_he_thinks_better_of_them(total, result) -> None:
    document = _apply(_document(), ties.moved(_sim(_document()), MIRI, TOMAS, 0, "got_on", 0, to=2))
    short = _trouble(TOMAS, "short", total=total)
    document, record = _begin(document, help, MIRI, short, ("hand", []))
    assert record["steps"][0]["with"] == TOMAS
    document = _talked(document, record)
    changes = help.settled(_sim(document), _live(document), 10)
    assert _ended(changes).result == result
    assert [(change.npc_id, change.other_id) for change in changes if isinstance(change, c.TieMoved)] == [
        (TOMAS, MIRI)]
    assert [change.how for change in changes if isinstance(change, c.TroubleSettled)] == (
        ["paid"] if result == "worked" else [])


def test_one_who_isn_t_fond_of_them_doesn_t_help() -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=_trouble(TOMAS, "short", total=5))])
    assert help.begun(_sim(document), npc_id=ORIK, trouble=_trouble(TOMAS, "short", total=5), settlement=SQUARE,
                      day=1, trade=("hand", []), undertaking_id=U) is None
