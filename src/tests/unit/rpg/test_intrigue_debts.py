"""A debt the watch collects, with a look worn (stealth-and-intrigue.md, section 7): it has to know whom it stops."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state import coin_book as E
from app.apps.rpg.rules.economy import crime, market_trade
from app.apps.rpg.rules.intrigue import debts, state as S
from .test_crime_reach import ALDRIC, TOMAS, TOWN, _at, _sim
from .test_intrigue_law import LOOK, _hooded, _of
from .test_world_economy_crime import _in_city, _purse


def test_bare_faced_it_collects_as_before() -> None:
    assert debts.collects(_sim(_at(present=(ALDRIC,)))) == (True, [])


def test_a_guard_who_doesnt_know_the_covered_face_collects_nothing_and_looks() -> None:
    known, looks = debts.collects(_sim(_hooded(_at(present=(ALDRIC,)), who=())))
    assert not known and [change.npc_id for change in looks] == [ALDRIC]


def test_a_guard_who_sees_who_it_is_collects_and_the_look_is_that_laws() -> None:
    doc = _hooded(_at(present=(ALDRIC, TOMAS)), seen=B.KNOWS)
    known, looks = debts.collects(_sim(doc))
    assert known
    tied = debts.named(_sim(doc), looks)
    assert tied and all(change.look == LOOK for change in _of(tied, c.GuiseTied))
    doc, _ = reduce(doc, [*looks, *tied])
    assert debts.collects(_sim(doc)) == (True, [])  # the law knows it now: nobody has to look


def test_nobody_on_duty_collects_nothing_from_a_covered_face() -> None:
    assert debts.collects(_sim(_hooded(_at(present=(TOMAS,)), who=()))) == (False, [])


def test_the_debt_stays_owed_while_the_face_is_covered() -> None:
    doc = _in_city()
    market = market_trade.market_here(_sim(doc))
    loan = {"lender": E.households_of(market), "lender_id": "", "borrower": E.HERO, "borrower_id": "",
            "principal": 10, "owed": 10, "remainder_k": 0, "rate_k": 40, "start": 0, "due": 28, "weeks": 4,
            "state": "defaulted", "told": "seizure", "market": market}
    doc, _ = reduce(doc, [c.LoanChanged(loan_id="loan:x", record=loan)])
    hooded = _hooded(doc, who=())
    assert S.worn(_sim(hooded)) == LOOK
    made, said = crime.law_turn(_sim(hooded))
    assert not said and not _of(made, c.PurseChanged)
    assert _of(crime.law_turn(_sim(doc))[0], c.PurseChanged) and _purse(doc) > 10 and TOWN
