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
    assert not relocate.may_leave(after, MIRI, SQUARE, 34)  # who keeps a counter stays: nobody of their household to take it


def test_the_limits_keep_a_town_s_people_and_a_wrong_needs_its_doer_here(monkeypatch) -> None:
    simulation = _sim(_document())
    wronged = {"id": "trouble:1:w", "who": ELARA, "kind": "wronged", "about": TOMAS, "sum": 0,
               "cause": {"from": "act"}, "since": 1}
    assert relocate.takes(simulation, wronged)
    assert not relocate.takes(simulation, {**wronged, "about": "hero"})
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 7)
    assert not relocate.may_leave(simulation, ELARA, SQUARE, 5)  # the town would fall below its least


def test_a_believer_who_moved_goes_to_service_where_they_live_now_and_keeps_their_creed(monkeypatch) -> None:
    from app.apps.rpg.rules.belief import creeds as C
    from app.apps.rpg.rules.belief import days as D
    from app.apps.rpg.rules.belief import world as W

    monkeypatch.setattr(C, "belief_of", lambda _s, person: ("creed:x", "observant"))
    monkeypatch.setattr(W, "primary_place", lambda _s, creed, settlement: f"shrine:{settlement}")
    document = _document()
    assert D.at_service(_sim(document), ELARA, ["creed:x"]) == f"shrine:{C.first_settlement(_sim(document), ELARA)}"
    moved = _apply(document, [c.HomeMoved(npc_id=ELARA, settlement=VALECOURT, from_settlement=SQUARE, day=3)])
    assert D.at_service(_sim(moved), ELARA, ["creed:x"]) == f"shrine:{VALECOURT}"


def test_a_counter_keeper_leaves_only_by_handing_the_counter_to_one_of_their_household(monkeypatch) -> None:
    from app.apps.rpg.rules import acquaintance
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.occupation import jobs_of, trades_from, traders_at

    monkeypatch.setattr(talk, "talks", _steps)
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 0)
    simulation = _sim(_document())
    assert N.keeps_counter(simulation, MIRI) and not relocate.may_leave(simulation, MIRI, SQUARE, 34)
    monkeypatch.setattr(acquaintance, "household", lambda _s, one, other: {one, other} == {MIRI, SERAPHINE})
    assert relocate.successor(simulation, MIRI, SQUARE) == SERAPHINE
    assert relocate.may_leave(simulation, MIRI, SQUARE, 34)
    trouble = {"id": "trouble:1:out", "who": MIRI, "kind": "wants_out", "about": "", "sum": 0,
               "cause": {"from": "ordinary"}, "since": 1}
    document = _apply(_document(), [c.TroubleBegan(trouble=trouble)])
    record = relocate.begun(_sim(document), npc_id=MIRI, trouble=trouble, settlement=SQUARE, day=34,
                            trade=(VALECOURT, [ELARA]), undertaking_id="undertaking:34:0")
    changes = relocate.settled(_sim(document), _talked(record), 35)
    [handed] = [change for change in changes if isinstance(change, c.WorkChanged)]
    counter = trades_from(_sim(document)["world_model"], MIRI)
    # A hand at the keeper's counter, for the keeper: not a stall of the heir's own making (section 3).
    assert (handed.npc_id, handed.row["what"], handed.row["where"], handed.row["for"]) == (SERAPHINE, "hand", counter,
                                                                                          MIRI)
    after = _sim(_apply(document, [c.UndertakingBegan(undertaking=record), *changes]))
    assert not N.keeps_counter(after, MIRI)  # the counter is another's now
    assert SERAPHINE not in traders_at(after["world_model"], counter, jobs_of(after))
    from app.apps.rpg.rules.economy import trade, ventures
    from app.apps.rpg.rules.occupation import handed as handed_to, keepers_at

    assert handed_to(after, MIRI) == SERAPHINE and keepers_at(after, counter) == [SERAPHINE]
    assert N.keeps_counter(after, SERAPHINE) and not ventures.own_stall(after, SERAPHINE)
    assert not relocate.may_leave(after, SERAPHINE, SQUARE, 70)  # who was handed a counter keeps it
    # The counter still sells, while the heir is there, and pays the heir.
    shop = {**after, "player_state": {**after["player_state"], "location_id": counter},
            "present_npc_state": {**after.get("present_npc_state", {}), "present_npc_ids": [SERAPHINE]}}
    assert MIRI in {row.get("provider_id") for row in trade.providers_here(shop)}
    away = {**shop, "present_npc_state": {"present_npc_ids": [ELARA]}}
    assert MIRI not in {row.get("provider_id") for row in trade.providers_here(away)}


def test_a_handed_counter_keeps_hours_the_jobs_book_takes(monkeypatch) -> None:
    from app.apps.rpg.foundation.state import jobs_book
    from app.apps.rpg.rules import occupation
    from app.apps.rpg.rules.undertakings.kinds import employment

    for hours in (((0, 24),), ((22, 25),)):  # a step with no hours written; a floor past midnight
        work = occupation.Work(npc_id=MIRI, what="stall", place="place:counter", hours=hours)
        monkeypatch.setattr(occupation, "trades_from", lambda _w, _npc: "place:counter")
        monkeypatch.setattr(occupation, "work_of", lambda _s, _npc, work=work: work)
        [change] = relocate._counter(_sim(_document()), MIRI, SERAPHINE, 35, "undertaking:34:0")
        hired = employment._row(_sim(_document()), ELARA, "place:counter", MIRI, 35, "undertaking:34:1")
        for npc, row in ((change.npc_id, change.row), (ELARA, hired)):  # the book takes both, nothing refused
            jobs_book.apply({}, c.WorkChanged(npc_id=npc, row=row))


def _handed_over(monkeypatch, hired_before: str = "") -> tuple[dict, str, dict]:
    """Miri hands her counter to Seraphine and moves away; ``hired_before`` was taken on there before she went."""
    from app.apps.rpg.rules import acquaintance
    from app.apps.rpg.rules.occupation import trades_from

    monkeypatch.setattr(talk, "talks", _steps)
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 0)
    monkeypatch.setattr(acquaintance, "household", lambda _s, one, other: {one, other} == {MIRI, SERAPHINE})
    counter = trades_from(_sim(_document())["world_model"], MIRI)
    document = _document()
    if hired_before:
        row = {"what": "hand", "where": counter, "for": MIRI, "hours": [8, 17], "since": 10, "undertaking": "u:10:0"}
        document = _apply(document, [c.WorkChanged(npc_id=hired_before, row=row)])
    trouble = {"id": "trouble:1:out", "who": MIRI, "kind": "wants_out", "about": "", "sum": 0,
               "cause": {"from": "ordinary"}, "since": 1}
    document = _apply(document, [c.TroubleBegan(trouble=trouble)])
    record = relocate.begun(_sim(document), npc_id=MIRI, trouble=trouble, settlement=SQUARE, day=34,
                            trade=(VALECOURT, [ELARA]), undertaking_id="undertaking:34:0")
    changes = relocate.settled(_sim(document), _talked(record), 35)
    document = _apply(document, [c.UndertakingBegan(undertaking=record), *changes])
    return _sim(document), counter, document


def test_the_heir_is_who_was_handed_the_counter_not_a_hand_hired_before(monkeypatch) -> None:
    from app.apps.rpg.rules.occupation import handed, handed_from, keepers_at

    after, counter, _ = _handed_over(monkeypatch, hired_before=TOMAS)
    assert handed(after, MIRI) == SERAPHINE and handed_from(after, SERAPHINE) == MIRI
    assert not handed_from(after, TOMAS) and keepers_at(after, counter) == [SERAPHINE]


def test_the_heir_keeps_the_counter_opens_it_and_is_paid_for_it(monkeypatch) -> None:
    from app.apps.rpg.rules import meeting_places
    from app.apps.rpg.rules.economy import market_trade, trade
    from app.apps.rpg.rules.undertakings.kinds import employment, venture

    after, counter, _ = _handed_over(monkeypatch)
    # No other work takes the heir from it: not hired elsewhere, no stall of their own
    assert employment.means(after, SERAPHINE, SQUARE) == [] and venture.means(after, SERAPHINE, SQUARE) == []
    assert trade.paid_to(after, {"provider_id": MIRI}) == market_trade.household_of_person(after, SERAPHINE, "")
    minute = 40 * 1440 + 12 * 60
    awake = {SERAPHINE: True, MIRI: True}
    monkeypatch.setattr(meeting_places, "serves_guests", lambda _place: True)  # an inn's counter: open while its keeper is up
    from app.apps.rpg.rules.crime import places as P

    monkeypatch.setattr(P, "access", lambda _w, _p: "public")
    assert meeting_places.open_for(after, counter, minute, awake=awake)
    assert not meeting_places.open_for(after, counter, minute, awake={SERAPHINE: False, MIRI: True})


def test_the_heir_keeps_the_counter_when_its_keeper_moves_on_again(monkeypatch) -> None:
    from app.apps.rpg.rules.occupation import handed, handed_from, keepers_at

    _, counter, document = _handed_over(monkeypatch, hired_before=TOMAS)
    home = moved_to(_sim(document), MIRI)
    third = "settlement:further-on"  # any town other than the two
    again = _apply(document, [c.HomeMoved(npc_id=MIRI, settlement=third, from_settlement=home, day=80)])  # moved on
    assert handed(_sim(again), MIRI) == SERAPHINE and handed_from(_sim(again), SERAPHINE) == MIRI
    assert keepers_at(_sim(again), counter) == [SERAPHINE]


def test_a_stall_that_is_always_there_is_not_left_behind(monkeypatch) -> None:
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.occupation import trades_from

    monkeypatch.setattr(N, "keeps_counter", lambda _s, _npc: True)
    monkeypatch.setattr(relocate, "successor", lambda _s, _npc, _town: SERAPHINE)  # an heir there: only no counter stops
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 0)
    simulation = _sim(_document())
    assert relocate.may_leave(simulation, MIRI, SQUARE, 34)  # a keeper of a counter, with an heir, may go
    assert not trades_from(simulation["world_model"], ELARA)
    assert not relocate.may_leave(simulation, ELARA, SQUARE, 34)  # a seller with no counter to hand on stays


def test_the_latest_handover_counts_and_never_to_one_who_left(monkeypatch) -> None:
    from app.apps.rpg.rules.occupation import HANDED, handed

    _, counter, document = _handed_over(monkeypatch)
    home = moved_to(_sim(document), MIRI)
    old = {"what": "hand", "where": counter, "for": MIRI, "hours": [8, 17], "since": 5, "undertaking": f"{HANDED}u:5:0"}
    earlier = _apply(document, [c.WorkChanged(npc_id=ELARA, row=old)])  # an older mark, sorting first
    assert handed(_sim(earlier), MIRI) == SERAPHINE
    gone = _apply(document, [c.HomeMoved(npc_id=SERAPHINE, settlement=home, from_settlement=SQUARE, day=90)])
    assert handed(_sim(gone), MIRI) == ""  # the heir left the town: nobody keeps it
