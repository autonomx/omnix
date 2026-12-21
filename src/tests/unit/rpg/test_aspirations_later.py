"""The later aspirations, step 5 (docs/rpg/design/npc-lives.md): ``be_forgiven``, carried by ``make_peace`` from the
side of the one who did the wrong, and ``mastery``, by lessons from a master."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.aspirations import day as D
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations import nature, turns, view
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import bent
from app.apps.rpg.rules.undertakings.kinds import make_peace
from app.apps.rpg.rules.undertakings.troubles import troubles
from tests.unit.rpg.test_aspirations_changing import _Always
from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, GUILD, ORIK, _ambitious, _character, _lesson, _wish
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _sim
from tests.unit.rpg.test_undertakings_ordinary import U, _ended, _live, _roll, _talked

WRONG = {"id": "trouble:5:w", "who": TOMAS, "kind": "wronged", "about": ELARA, "sum": 0,
         "cause": {"from": "act"}, "since": 5}


def _wronged() -> dict:
    document = _apply(_ambitious(), [c.TroubleBegan(trouble=WRONG)])
    warm = [change for one, two in ((ELARA, MIRI), (MIRI, ELARA), (TOMAS, MIRI), (MIRI, TOMAS))
            for change in ties.moved(_sim(document), one, two, 0, "got_on", 0, to=1)]
    return _apply(document, warm)


def test_a_warm_one_who_did_a_wrong_may_want_to_be_forgiven_and_a_cold_one_never(monkeypatch) -> None:
    monkeypatch.setattr(nature, "roll", lambda *_a, **_k: _Always())
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    document = _wronged()
    [turned] = [one for one in turns.events(_sim(document), 6) if one.npc_id == ELARA]
    assert (turned.wants, turned.of, turned.cause) == ("be_forgiven", {"with": TOMAS}, {"from": "wronged"})
    assert view.words(_sim(_apply(document, [turned])), turned.model_dump()).startswith("to be forgiven by ")
    monkeypatch.setattr(bent, "character_of", _character(warmth=3))
    assert [one for one in turns.events(_sim(document), 6) if one.npc_id == ELARA] == []


def test_amends_through_a_go_between_forgive_the_wrong_and_reach_it(monkeypatch) -> None:
    document = _apply(_wronged(), [_wish(ELARA, "be_forgiven", {"with": TOMAS})])
    simulation = _sim(document)
    row = nature.row_of(simulation, ELARA)
    assert A.next_need(simulation, ELARA, row) == ("go_between", "make_peace", TOMAS)
    asked = {"id": "", "who": ELARA, "kind": "be_forgiven", "about": TOMAS, "sum": 0, "state": "open",
             "aspiration": row["id"], "need": "go_between", "wish": row}
    record = make_peace.begun(simulation, npc_id=ELARA, trouble=asked, settlement=SQUARE, day=6, trade=(TOMAS, [MIRI]),
                              undertaking_id=U)
    document = _apply(document, [c.UndertakingBegan(undertaking=record)])
    assert record["aim"]["amends"] is True
    document = _talked(document, record)
    _roll(monkeypatch, 0)
    mended = make_peace.settled(_sim(document), _live(document), 8)
    assert _ended(mended).result == "worked"
    assert [(change.trouble_id, change.how) for change in mended if isinstance(change, c.TroubleSettled)] == [
        (WRONG["id"], "forgiven")]
    assert _live(document)["why"] == {"aspiration": row["id"], "need": "go_between"}
    [reached] = D.after_undertaking(_sim(document), _live(document), mended, 8)
    assert (reached.state, reached.cause) == ("reached", {"mended": True})
    assert U in _sim(document)["undertakings"]["live"]


def test_a_wrong_let_go_some_other_way_ends_it_given_up_and_nobody_says_they_were_forgiven() -> None:
    document = _apply(_wronged(), [_wish(ELARA, "be_forgiven", {"with": TOMAS})])
    assert troubles(_sim(document))[WRONG["id"]]["state"] == "open"
    assert not [one for one in D.lives_day(_sim(document), 7) if one.npc_id == ELARA and one.turn == "given_up"]
    lapsed = _apply(document, [c.TroubleSettled(trouble_id=WRONG["id"], how="lapsed", day=30)])
    [gone] = [one for one in D.lives_day(_sim(lapsed), 31) if one.npc_id == ELARA]
    assert (gone.state, gone.cause) == ("given_up", {"passed": True})


# -- mastery -------------------------------------------------------------------------------------------------------------

def _level(npc: str, level: str) -> c.TradeLevelMoved:
    return c.TradeLevelMoved(npc_id=npc, trade="masonry", level=level, why={}, day=1)


def test_one_already_able_learns_more_only_from_a_master_and_sixty_more_days_make_them_one(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    able = _apply(_ambitious(), [_level(BRINDLE, "able")])
    assert not L.will_teach(_sim(able), ORIK, BRINDLE, "masonry")  # Orik is only able himself
    masters = _apply(able, [_level(ORIK, "master")])
    assert L.will_teach(_sim(masters), ORIK, BRINDLE, "masonry")
    row = L.arrangement(_sim(masters), teacher=ORIK, pupil=BRINDLE, trade="masonry", place=GUILD, day=5,
                        lesson_id="lesson:m", to="master")
    assert row is not None and row["to"] == "master"
    nearly = _apply(masters, [_lesson(days=L.TO_MASTER - 2)])
    nearly["simulation_state"]["aspirations"]["lessons"]["lesson:x"]["to"] = "master"
    assert not [ch for ch in L.counted(_sim(nearly), 8) if isinstance(ch, c.TradeLevelMoved)]
    nearly["simulation_state"]["aspirations"]["lessons"]["lesson:x"]["days"] = L.TO_MASTER - 1
    learned = L.counted(_sim(nearly), 8)
    assert [(ch.trade, ch.level) for ch in learned if isinstance(ch, c.TradeLevelMoved)] == [("masonry", "master")]


def test_mastery_is_of_a_trade_a_master_here_has_its_teacher_is_that_master_and_it_is_reached_by_the_level(
        monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    able = _apply(_ambitious(), [_level(BRINDLE, "able")])
    assert nature.of_for(_sim(able), BRINDLE, "mastery", {}, 5) == {}  # no master of it here
    masters = _apply(able, [_level(ORIK, "master")])
    assert nature.of_for(_sim(masters), BRINDLE, "mastery", {}, 5) == {"trade": "masonry"}
    document = _apply(masters, [_wish(BRINDLE, "mastery", {"trade": "masonry"})])
    simulation = _sim(document)
    wish = nature.row_of(simulation, BRINDLE)
    assert A.next_need(simulation, BRINDLE, wish) == ("teacher", "learn", "masonry")
    assert A.ways(simulation, BRINDLE, SQUARE, "teacher", "learn", "masonry", wish, None, 5) == [
        ("masonry", [ORIK])]
    assert view.words(simulation, wish) == "to master masonry"
    assert not D.reached(simulation, BRINDLE, wish, 5)
    assert D.reached(_sim(_apply(document, [_level(BRINDLE, "master")])), BRINDLE, wish, 5)
