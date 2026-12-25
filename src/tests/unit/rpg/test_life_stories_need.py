"""What is still needed of a sum, and coin given or lent for a trouble (docs/rpg/design/life-stories.md, section 4)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules import deeds
from app.apps.rpg.rules.economy import credit
from app.apps.rpg.rules.economy.trade import purse
from app.apps.rpg.rules.undertakings import day, giving, moves, need
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings.kinds import raise_coin, venture
from app.apps.rpg.rules.undertakings.troubles import tried, troubles
from tests.unit.rpg.test_intrigue_law import _hooded
from tests.unit.rpg.test_undertakings_ending import U, _begun, _plan
from tests.unit.rpg.test_undertakings_law import DEBT, TOMAS, _apply, _balanced, _document, _sim

GIVEN = {"trouble_id": DEBT["id"], "target": TOMAS, "turn_key": "turn:9"}


@pytest.fixture(autouse=True)
def _on(monkeypatch) -> None:
    monkeypatch.setattr(giving, "_here", lambda simulation: {TOMAS})
    monkeypatch.setattr(credit, "_present", lambda simulation: [TOMAS])


def _heard(document: dict) -> dict:
    """The hero has been told of the debt, by its person."""
    return _apply(document, [c.PrivateHeard(npc_id="hero", day=1, heard={
        "id": "private:1", "about": DEBT["id"], "what": "owes", "subject": TOMAS, "from": TOMAS, "first": TOMAS,
        "sure": "told", "day": 1, "knows": ["name"]})])


def _owing(total: int = 40) -> dict:
    """The debt with no plan for it, told to a hero with coin."""
    return _heard(_apply(_document(), [
        c.PurseChanged(delta_copper=500, reason="found", counterparty="outside"),
        c.TroubleBegan(trouble={**DEBT, "sum": total})]))


def _known(document: dict) -> dict:
    """The hero knows what the plan is for."""
    return _apply(document, [c.UndertakingLearned(undertaking_id=U, fact="why", value=DEBT["id"], how="told",
                                                  source=TOMAS, day=2)])


def _at(document: dict) -> moves._At:
    return replace(moves._at(_sim(document), U, "turn:9"), here=(TOMAS,))


def _trusted(document: dict) -> dict:
    _sim(document).setdefault("relationship_state", {})[TOMAS] = {"trust": 80}
    return document


def _debt(document: dict) -> dict:
    return troubles(_sim(document))[DEBT["id"]]


def _made(document: dict, name: str, **more) -> tuple[dict, moves.Moved]:
    made = giving.move(_sim(document), name, **{**GIVEN, **more})
    assert not made.refused, made.lines
    return _apply(document, made.changes), made


# -- a gift --------------------------------------------------------------------------------------------------------------

def test_a_part_given_is_noted_and_the_rest_is_what_is_still_needed_until_it_is_covered() -> None:
    document = _owing()
    before = purse(_sim(document))
    document, made = _made(document, "gift", money="15 copper")
    assert (_debt(document)["found"], _debt(document)["state"]) == (15, "open")
    assert need.still_needed(_sim(document), _debt(document)) == 25 and "still needed" in made.lines[-1]
    document, _ = _made(document, "gift", money="all of it", turn_key="turn:10")
    settled = _debt(document)
    assert settled["state"] == "settled" and settled["settled"]["how"] == "answered"
    assert settled["settled"]["cause"] == {"kind": "gift", "id": f"gift:{DEBT['id']}:turn:10"}
    assert before - purse(_sim(document)) == 40 and _balanced(document)


def test_more_than_is_needed_is_never_taken() -> None:
    document = _owing()
    before = purse(_sim(document))
    document, _ = _made(document, "gift", money="90 copper")
    assert before - purse(_sim(document)) == 40


def test_no_sum_named_moves_no_coin_and_says_how_much_would_do() -> None:
    for name in giving.MOVES:
        made = giving.move(_sim(_trusted(_owing())), name, **GIVEN)
        assert made.refused and not made.changes and "How much?" in made.lines[0]


def test_what_the_hero_never_heard_of_or_whose_person_is_away_cannot_be_given_for(monkeypatch) -> None:
    unheard = _apply(_document(), [c.PurseChanged(delta_copper=500, reason="found", counterparty="outside"),
                                   c.TroubleBegan(trouble=DEBT)])
    assert giving.offers(_sim(unheard)) == []
    assert giving.move(_sim(unheard), "gift", money="5 copper", **GIVEN).refused
    monkeypatch.setattr(giving, "_here", lambda simulation: set())
    assert giving.offers(_sim(_owing())) == []
    assert giving.move(_sim(_owing()), "gift", money="5 copper", **GIVEN).refused


def test_it_is_offered_with_its_price_as_a_choice_of_the_scene_and_made_by_it() -> None:
    simulation = _sim(_trusted(_owing()))
    offers = giving.offers(simulation)
    assert [offer["move"] for offer in offers] == ["gift", "lend_for"] and all("4 silver" in o["cost"] for o in offers)
    choice = next(one for one, _ in moves.choices(simulation) if "gift" in one)
    made = moves.chosen(simulation, choice, turn_key="turn:9", money="10 copper")
    assert next(change for change in made.changes if isinstance(change, c.TroubleEased)).coins == 10


def test_typed_words_give_coin_for_a_trouble_by_the_same_move() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn.planning import plan_action

    simulation = _sim(_trusted(_owing()))
    for name in ("gift", "lend_for"):
        choice = next(one for one, _ in moves.choices(simulation) if one.startswith(f"um|{name}|"))
        planned = plan_action(IntentCandidate(family="undertaking", target_id=choice, confidence=0.9))
        assert (planned.mechanic, planned.target_id, planned.reason) == ("undertaking", choice, name)
        made = moves.chosen(simulation, planned.target_id, turn_key="turn:9", money="ten copper", days=10)
        assert not made.refused
        assert next(change for change in made.changes if isinstance(change, c.TroubleEased)).coins == 10


def test_ninety_raised_and_ten_given_is_all_of_a_hundred_and_the_plan_stops() -> None:
    document = _heard(_begun(pot=60, stake=30, total=100))
    assert need.still_needed(_sim(document), _debt(document)) == 10
    before = purse(_sim(document))
    document, _ = _made(document, "gift", money="10 copper")
    assert _debt(document)["state"] == "settled"
    assert _sim(document)["undertakings"]["live"][U]["end"]["cause"]["need_answered"] == DEBT["id"]
    document = _apply(document, day.settle_day(_sim(document), 7))
    assert U not in _sim(document)["undertakings"]["live"] and _balanced(document)
    assert before - purse(_sim(document)) == 10  # their thirty went into what was paid


def test_a_part_given_while_a_plan_raises_the_sum_leaves_less_to_raise_and_the_plan_goes_on(monkeypatch) -> None:
    document = _heard(_begun(pot=20, total=40))
    document, _ = _made(document, "gift", money="12 copper")
    simulation = _sim(document)
    monkeypatch.setattr(venture, "saved", lambda simulation, settlement, most: most)
    step, = raise_coin.raised(simulation, simulation["undertakings"]["live"][U], 3)
    assert (step.state, step.coins) == ("done", 8)


def test_a_plan_begun_after_a_part_was_found_raises_only_the_rest() -> None:
    document, _ = _made(_owing(), "gift", money="12 copper")
    record = raise_coin.begun(_sim(document), npc_id=TOMAS, trouble=_debt(document), settlement="s", day=3,
                              trade=("", []), undertaking_id=U)
    assert record["aim"]["sum"] == 28


def test_answering_the_whole_need_asks_only_for_what_is_missing() -> None:
    known = document = _known(_begun(pot=12, stake=8))
    before = purse(_sim(document))
    made = moves.answer_need(_at(document), TOMAS)
    document = _apply(document, made.changes)
    assert before - purse(_sim(document)) == 20 and _debt(document)["state"] == "settled"
    assert [one.kind for one in deeds.read(_sim(known), made.changes)].count("need_answered") == 1


# -- a loan --------------------------------------------------------------------------------------------------------------

def test_a_loan_for_the_whole_sum_ends_the_trouble_and_names_itself() -> None:
    document, _ = _made(_trusted(_owing(30)), "lend_for", money="30 copper", days=20)
    (loan_id, loan), = credit.loans(_sim(document)).items()
    assert (loan["trouble"], loan["owed"]) == (DEBT["id"], 30)
    assert _debt(document)["settled"]["cause"] == {"kind": "loan", "id": loan_id} and _balanced(document)


def test_a_part_loan_repaid_still_counts_toward_the_need() -> None:
    document, _ = _made(_trusted(_owing()), "lend_for", money="15 copper")
    assert _debt(document)["found"] == 15
    (loan_id, loan), = credit.loans(_sim(document)).items()
    document = _apply(document, [c.LoanChanged(loan_id=loan_id, record={**loan, "owed": 0, "state": "paid"})])
    assert need.still_needed(_sim(document), _debt(document)) == 25


def test_a_loan_for_anything_else_changes_no_trouble() -> None:
    simulation = _sim(_trusted(_owing(30)))
    made = credit.act(simulation, "lend", target_id=TOMAS, money="30 copper")
    assert not made.refused, made.lines
    assert not any(isinstance(change, (c.TroubleEased, c.TroubleSettled)) for change in made.changes)
    assert all("trouble" not in change.record for change in made.changes if isinstance(change, c.LoanChanged))


def test_one_who_would_not_borrow_is_offered_only_the_gift() -> None:
    document = _owing()
    _sim(document).setdefault("relationship_state", {})[TOMAS] = {"trust": -10}
    assert [offer["move"] for offer in giving.offers(_sim(document))] == ["gift"]


@pytest.mark.parametrize(("line", "read"), [
    ("I'll lend you twenty copper to pay that debt, and you pay me back in ten days.", "lend_for"),
    ("Take twenty copper as a loan.", "lend_for"), ("Here's twenty copper, repay me when you can.", "lend_for"),
    ("No trouble, I'll lend you twenty.", "lend_for"),
    ("Here's twenty copper toward the debt.", "gift"), ("Twenty copper, and no need to pay me back.", "gift"),
    ("Twenty copper. It's a gift, not a loan.", "gift"), ("Here, twenty copper. You don\u2019t have to repay me.", "gift")])
def test_words_of_a_loan_are_never_a_gift(line: str, read: str) -> None:
    assert giving.meant(f"um|gift|{DEBT['id']}|{TOMAS}", line) == f"um|{read}|{DEBT['id']}|{TOMAS}"


def test_a_loan_offered_to_one_who_would_not_borrow_moves_no_coin() -> None:
    document = _owing()
    _sim(document).setdefault("relationship_state", {})[TOMAS] = {"trust": -10}
    made = moves.chosen(_sim(document), giving.meant(f"um|gift|{DEBT['id']}|{TOMAS}", "I'll lend you ten copper."),
                        money="ten copper")
    assert made.refused and made.lines and not made.changes


def test_a_gift_is_one_deed_and_a_loan_is_none_of_that_kind() -> None:
    before = _sim(_trusted(_owing()))
    for name, count in (("gift", 1), ("lend_for", 0)):
        _, made = _made(_trusted(_owing()), name, money="15 copper")
        assert [one.kind for one in deeds.read(before, made.changes)].count("need_answered") == count


# -- coin toward a step --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("money", "paid"), [("7 copper", 7), (None, 28), ("all of it", 28), ("", None), ("some", None),
                                             ("9000 copper", None)])
def test_coin_toward_a_plan_is_the_sum_named_or_all_that_is_wanted(money, paid) -> None:
    """The card's button (None) says what it gives; a typed line that names no sum is asked how much."""
    document = _apply(_known(_begun(pot=12)), [c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=2)])
    made = moves.help_step(_at(document), "s1", money)
    given = [-change.delta_copper for change in made.changes if isinstance(change, c.PurseChanged)]
    assert given == ([] if paid is None else [paid]) and made.refused is (paid is None)


# -- causes, and ways tried again ---------------------------------------------------------------------------------------

def test_a_trouble_a_plan_settled_says_which_plan(monkeypatch) -> None:
    document = _begun(pot=40)
    row = _sim(document)["undertakings"]["live"][U]
    row["steps"][0]["state"] = "done"
    document = _apply(document, day.settle_day(_sim(document), 7))
    assert _debt(document)["settled"]["cause"] == {"kind": "plan", "id": U}


@pytest.mark.parametrize(("cause", "back"), [({"turned": TOMAS}, True), ({"more_time": True}, True),
                                             ({"doubt": TOMAS}, False)])
def test_a_way_only_talked_out_of_or_put_off_may_be_tried_again_and_no_other(cause, back) -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=DEBT), c.UndertakingBegan(undertaking=_plan()),
                                    c.UndertakingSettled(undertaking_id=U, result="stopped", cause=cause, day=5),
                                    c.UndertakingEnded(undertaking_id=U, day=5)])
    row = _debt(document)
    assert "raise_coin" in tried(row) and "raise_coin" in tried(row, 5 + F.AGAIN_DAYS - 1)
    assert ("raise_coin" not in tried(row, 5 + F.AGAIN_DAYS)) is back


def test_nobody_takes_coin_for_a_trouble_from_whoever_they_take_the_hero_for() -> None:
    masked = _sim(_hooded(_trusted(_owing()), who=(TOMAS,)))
    assert giving.offers(masked) == []
    for name in giving.MOVES:
        made = giving.move(masked, name, money="5 copper", **GIVEN)
        assert made.refused and "They only know" in made.lines[0]
    knowing = _sim(_hooded(_trusted(_owing()), who=(TOMAS,), seen=B.KNOWS))
    assert [offer["move"] for offer in giving.offers(knowing)] == ["gift", "lend_for"]
    assert not giving.move(knowing, "gift", money="5 copper", **GIVEN).refused
