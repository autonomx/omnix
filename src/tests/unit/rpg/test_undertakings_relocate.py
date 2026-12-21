"""``relocate`` and where people live now (docs/rpg/design/lives-that-change.md, section 3; Q-726 to Q-728)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.homes import moved_to
from app.apps.rpg.rules.undertakings import people as P
from app.apps.rpg.rules.undertakings.kinds import relocate, talk
from app.apps.rpg.rules.word.reputation import person_settlement
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import VALECOURT, _steps, _talked
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _document, _sim

COUSIN, SERAPHINE = "npc:cousin", "npc:seraphine-valecourt"


def _kin_there(monkeypatch) -> None:
    real = P.residents

    def residents(simulation):
        return {**real(simulation), VALECOURT: [COUSIN]}

    monkeypatch.setattr(P, "residents", residents)
    monkeypatch.setattr(kinship, "close_kin", lambda _s, person: {COUSIN: "sibling"} if person == ELARA else {})


def test_one_who_wants_out_moves_to_kin_elsewhere_and_lives_there_from_then(monkeypatch) -> None:
    _kin_there(monkeypatch)
    monkeypatch.setattr(talk, "talks", _steps)
    trouble = {"id": "trouble:1:out", "who": ELARA, "kind": "wants_out", "about": "", "sum": 0,
               "cause": {"from": "ordinary"}, "since": 1}
    document = _apply(_document(), [c.TroubleBegan(trouble=trouble)])
    simulation = _sim(document)
    assert relocate.takes(simulation, trouble)
    [(place, [farewell])] = relocate.means(simulation, ELARA, SQUARE)
    assert place == VALECOURT and farewell != ELARA
    record = relocate.begun(simulation, npc_id=ELARA, trouble=trouble, settlement=SQUARE, day=2,
                            trade=(place, [farewell]), undertaking_id="undertaking:2:0")
    changes = relocate.settled(simulation, _talked(record), 4)
    [moved] = [change for change in changes if isinstance(change, c.HomeMoved)]
    assert (moved.settlement, moved.from_settlement) == (VALECOURT, SQUARE)
    assert [change.how for change in changes if isinstance(change, c.TroubleSettled)] == ["answered"]
    after = _sim(_apply(document, [c.UndertakingBegan(undertaking=record), *changes]))
    assert moved_to(after, ELARA) == VALECOURT == person_settlement(after, ELARA)
    assert ELARA not in P.residents(after)[SQUARE]
    assert {step["location_id"] for step in routines.days_of(after)[ELARA]} == {routines.HOME}  # work left behind
    assert market_trade.household_of_person(after, ELARA, "") == f"households:{VALECOURT}"
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 0)
    assert not relocate.may_leave(after, SERAPHINE, SQUARE, 20)  # one a month from a settlement
    assert relocate.may_leave(after, SERAPHINE, SQUARE, 34)
    assert not relocate.may_leave(after, MIRI, SQUARE, 34)  # who keeps a counter stays (no handover yet)


def test_the_limits_keep_a_town_s_people_and_a_wrong_needs_its_doer_here(monkeypatch) -> None:
    simulation = _sim(_document())
    wronged = {"id": "trouble:1:w", "who": ELARA, "kind": "wronged", "about": TOMAS, "sum": 0,
               "cause": {"from": "act"}, "since": 1}
    assert relocate.takes(simulation, wronged)
    assert not relocate.takes(simulation, {**wronged, "about": "hero"})
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 7)
    assert not relocate.may_leave(simulation, ELARA, SQUARE, 5)  # the town would fall below its least
