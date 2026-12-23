"""What an ended trouble leaves behind it, and the day's chance whoever the hero follows has of their own
(docs/rpg/design/life-stories.md, section 4); and a plan that can't begin doesn't cost its town the day."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.core import determinism
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.life_stories import causes, events, learning, switch
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import choose, day, leaves, troubles
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings.kinds import collect, raise_coin
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_ending import U, _plan
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, MIRI, ORIK, TOMAS, _apply, _document, _sim

NEAR = [ELARA, MIRI, ORIK, TOMAS]
SHORT = {**DEBT, "id": "trouble:0:s", "kind": "short", "about": ""}


@pytest.fixture(autouse=True)
def _on(monkeypatch) -> None:
    monkeypatch.setattr(switch, "HOLD", True)
    monkeypatch.setattr(F, "LEAVES_IN", 100)


def _ended(trouble: dict, how: str, plan: str = "", leader: str = TOMAS, on: int = 5) -> dict:
    """``trouble`` settled on day ``on``, by a ``plan`` of ``leader``'s when one is named."""
    changes: list = [c.TroubleBegan(trouble=trouble)]
    if plan:
        changes += [c.UndertakingBegan(undertaking=_plan(plan, why={"trouble": trouble["id"]}, who=leader)),
                    c.UndertakingSettled(undertaking_id=U, result="worked", cause={}, day=on)]
    changes.append(c.TroubleSettled(trouble_id=trouble["id"], how=how, day=on,
                                    cause={"kind": causes.PLAN, "id": U} if plan else {}))
    return _apply(_document(), changes)


def _left(document: dict, on: int = 5) -> list[dict]:
    return [dict(change.trouble) for change in
            leaves.left_day(_sim(document), on, people={SQUARE: NEAR}, may=set(NEAR))]


@pytest.mark.parametrize("trouble,how,plan,leader,left", [
    (DEBT, "paid", "help", MIRI, (TOMAS, "owes", MIRI, 40)),
    (SHORT, "paid", "help", MIRI, (TOMAS, "owes", MIRI, 40)),
    (DEBT, "paid", "raise_coin", TOMAS, (TOMAS, "short", "", 20)),
    (DEBT, "paid", "collect", ELARA, (TOMAS, "short", "", 20)),
    (DEBT, "lapsed", "", "", (ELARA, "quarrel", TOMAS, 0)),
    (DEBT, "forgiven", "collect", ELARA, None),
    (DEBT, "paid", "burgle", TOMAS, None),
    (DEBT, "paid", "", "", None),  # the hero's own coin
    (SHORT, "answered", "", "", None),  # the road got better
    (SHORT, "lapsed", "", "", None)])
def test_how_a_trouble_ended_says_what_it_leaves(trouble, how, plan, leader, left) -> None:
    made = _left(_ended(trouble, how, plan, leader))
    assert [(row["who"], row["kind"], row["about"], row["sum"]) for row in made] == ([left] if left else [])
    if left:
        assert made[0]["cause"]["trouble"] == trouble["id"] and made[0]["cause"].get("undertaking", "") == (plan and U)
        _apply(_ended(trouble, how, plan, leader), [c.TroubleBegan(trouble=made[0])])  # and it can be written


def test_a_sum_raised_was_partly_borrowed_from_the_neighbour_they_are_fondest_of() -> None:
    document = _ended(SHORT, "paid", "raise_coin")
    document = _apply(document, [*ties.moved(_sim(document), TOMAS, ORIK, 0, "got_on", 0, to=3)])
    [row] = _left(document)
    assert (row["who"], row["kind"], row["about"], row["sum"]) == (TOMAS, "owes", ORIK, 20)


def test_it_leaves_one_once_the_day_it_ends_or_the_next_and_at_most_two_after_each_other(monkeypatch) -> None:
    document = _ended(DEBT, "paid", "raise_coin")
    assert _left(document, 5) and _left(document, 6) and not _left(document, 7)
    after = _apply(document, [c.TroubleBegan(trouble=_left(document)[0])])
    assert not _left(after, 6), "it has left one already"
    second = {**DEBT, "cause": {"from": leaves.AFTER, "trouble": "trouble:0:x", leaves.AFTER: F.LEAVES_MOST}}
    assert not _left(_ended(second, "paid", "raise_coin"))
    monkeypatch.setattr(F, "LEAVES_IN", 0)
    assert not _left(document)


def test_the_roll_is_the_troubles_own_and_the_same_on_either_day(monkeypatch) -> None:
    monkeypatch.setattr(F, "LEAVES_IN", 50)
    said = {bool(_left(_ended({**DEBT, "id": f"trouble:0:{n}"}, "paid", "raise_coin"))) for n in range(12)}
    assert said == {True, False}
    for n in range(6):
        document = _ended({**DEBT, "id": f"trouble:0:{n}"}, "paid", "raise_coin")
        assert bool(_left(document, 5)) == bool(_left(document, 6))


def test_it_falls_to_nobody_with_a_trouble_of_their_own_or_whom_none_may_fall_to() -> None:
    document = _ended(DEBT, "paid", "raise_coin")
    simulation = _sim(document)
    assert not leaves.left_day(simulation, 5, people={SQUARE: NEAR}, may=set(NEAR) - {TOMAS})
    busy = _apply(document, [c.TroubleBegan(trouble={**SHORT, "since": 5})])
    assert not _left(busy)


def test_the_day_leaves_one_and_nothing_while_the_rules_are_off(monkeypatch) -> None:
    simulation = _sim(_ended(DEBT, "paid", "raise_coin"))
    assert [change.trouble["kind"] for change in day.left_day(simulation, 5)] == ["short"]
    monkeypatch.setattr(switch, "HOLD", False)
    assert day.left_day(simulation, 5) == []


def test_what_it_leaves_is_an_event_that_names_the_trouble_before_it() -> None:
    before = _ended(DEBT, "lapsed")
    began = [c.TroubleBegan(trouble=_left(before)[0])]
    after = _apply(before, began)
    [event] = [row for row in events.made(_sim(before), _sim(after), began, {TOMAS, ELARA}) if row["kind"] == events.NEW]
    assert event["cause"] == {"kind": causes.TROUBLE, "id": DEBT["id"]} and DEBT["id"] in event["ids"]
    assert not learning.cause_known(event, _sim(after))
    told = _apply(after, [c.PrivateHeard(npc_id="hero", day=5, heard={
        "id": "private:1", "about": DEBT["id"], "what": "owes", "subject": TOMAS, "from": TOMAS, "first": TOMAS,
        "sure": "told", "day": 5, "knows": ["name"]})])
    assert learning.cause_known(event, _sim(told))


# -- the followed's own chance ---------------------------------------------------------------------------------------------

def _town(*troubles_: dict) -> dict:
    document = _apply(_document(), [c.SettlementWoke(settlement=SQUARE, day=0)])
    return _apply(document, [c.TroubleBegan(trouble=row) for row in troubles_])


def _rolls(monkeypatch, **by: int) -> None:
    """The day's roll of a town (``start``) and of the followed (``followed``), each fixed; every other draw as it is."""
    real = determinism.rng_for

    def rng_for(seed, turn, purpose, index=0):
        rng = real(seed, turn, purpose, index)
        name = purpose.removeprefix("undertakings:")
        if name in by:
            first, plain = [by[name]], rng.randrange
            rng.randrange = lambda *args: first.pop() if first and args == (100,) else plain(*args)
        return rng

    monkeypatch.setattr(choose, "rng_for", rng_for)


def _begun_of(document: dict, on: int = 1) -> list[tuple[str, str]]:
    return [(change.undertaking["members"][0]["npc_id"], change.undertaking["kind"]) for change in
            choose.choose(_sim(document), on, {SQUARE: NEAR}) if isinstance(change, c.UndertakingBegan)]


def test_whoever_is_followed_has_a_chance_of_their_own_at_the_towns_odds(monkeypatch) -> None:
    monkeypatch.setattr(switch, "FOLLOWED", frozenset({TOMAS}))
    document = _town(DEBT)
    _rolls(monkeypatch, start=99, followed=F.START_IN["standard"] - 1)
    assert _begun_of(document) in ([(TOMAS, "raise_coin")], [(ELARA, "collect")], [(MIRI, "help")], [(ORIK, "help")])
    _rolls(monkeypatch, start=99, followed=F.START_IN["standard"])
    assert _begun_of(document) == []


def test_nobody_else_has_one_and_it_is_only_for_what_is_theirs(monkeypatch) -> None:
    _rolls(monkeypatch, start=99, followed=0)
    assert _begun_of(_town(DEBT)) == []
    monkeypatch.setattr(switch, "FOLLOWED", frozenset({MIRI}))
    monkeypatch.setattr(choose, "KINDS", {raise_coin.KIND: raise_coin, collect.KIND: collect})
    assert _begun_of(_town(DEBT)) == [], "someone else's debt, and no plan of theirs"


def test_it_takes_nobodys_place_and_stands_one_above_the_towns_cap_and_no_more(monkeypatch) -> None:
    monkeypatch.setattr(switch, "FOLLOWED", frozenset({TOMAS}))
    _rolls(monkeypatch, start=0, followed=0)
    monkeypatch.setattr(F, "CAPS", {"standard": 0})
    assert len(_begun_of(_town(DEBT))) == 1
    monkeypatch.setattr(F, "CAPS", {"standard": -1})
    assert _begun_of(_town(DEBT)) == []


def test_when_the_town_has_begun_theirs_today_there_is_no_second(monkeypatch) -> None:
    monkeypatch.setattr(switch, "FOLLOWED", frozenset({TOMAS}))
    _rolls(monkeypatch, start=0, followed=0)
    assert len(_begun_of(_town(DEBT))) == 1


# -- a plan that can't begin -------------------------------------------------------------------------------------------------

def test_one_who_cant_act_doesnt_cost_the_town_its_day(monkeypatch) -> None:
    other = {**SHORT, "who": ORIK}
    monkeypatch.setattr(choose, "KINDS", {raise_coin.KIND: raise_coin})
    _rolls(monkeypatch, start=0)
    [(first, _kind)] = _begun_of(_town(DEBT, other))
    real = raise_coin.begun
    monkeypatch.setattr(raise_coin, "begun", lambda simulation, *, npc_id, **more: None if npc_id == first else
                        real(simulation, npc_id=npc_id, **more))
    assert _begun_of(_town(DEBT, other)) == [({TOMAS, ORIK}.difference({first}).pop(), "raise_coin")]


# -- no rest before what the last trouble left, and a way out ----------------------------------------------------------------

def _rested(document: dict, on: int = 0) -> dict:
    book = _sim(document)["undertakings"]
    simulation = {**_sim(document), "undertakings": {**book, "rested": {TOMAS: on}}}
    return {**document, "simulation_state": simulation}


def test_nobody_rests_before_they_answer_what_the_last_trouble_left(monkeypatch) -> None:
    monkeypatch.setattr(choose, "KINDS", {raise_coin.KIND: raise_coin})
    _rolls(monkeypatch, start=0)
    left = {**SHORT, "cause": {"from": leaves.AFTER, "trouble": "trouble:0:u", leaves.AFTER: 1}}
    assert _begun_of(_rested(_town(SHORT))) == []
    assert _begun_of(_rested(_town(left))) == [(TOMAS, "raise_coin")]
    monkeypatch.setattr(switch, "FRESH", False)
    assert _begun_of(_rested(_town(left))) == []


def test_only_someone_with_a_way_out_comes_to_want_out_of_their_work(monkeypatch) -> None:
    monkeypatch.setattr(F, "ORDINARY_IN", 100)
    monkeypatch.setattr(F, "ORDINARY_KINDS", (("wants_out", 100),))
    simulation, week = _sim(_document()), troubles._week(_sim(_document()))

    def fallen(able: set[str]) -> list[tuple[str, str]]:
        monkeypatch.setattr(choose, "way_out", lambda _simulation, npc, *_: npc in able)
        return [(change.trouble["who"], change.trouble["kind"]) for day_ in range(week, week * 9, week)
                for change in troubles.ordinary(simulation, day_, SQUARE, NEAR, fit={MIRI, TOMAS}, settled={ELARA})]

    assert fallen({MIRI}) == [(MIRI, "wants_out")] * 8
    none = fallen(set())
    assert {kind for _, kind in none} == {"short"} and {who for who, _ in none} <= {MIRI, TOMAS, ELARA}
    monkeypatch.setattr(switch, "HOLD", False)
    assert {kind for _, kind in fallen(set())} == {"wants_out"}, "off, it falls to anybody, as it did"


def test_a_way_out_is_one_that_could_begin_today() -> None:
    simulation = _sim(_document())
    wanting = {**SHORT, "kind": "wants_out", "sum": 0}
    able = {npc: choose.way_out(simulation, npc, {**wanting, "who": npc}, SQUARE, 1) for npc in NEAR}
    for npc, may in able.items():
        ways = [module for module in choose.KINDS.values() if "wants_out" in module.ANSWERS]
        began = [module.KIND for module in ways for trade in module.means(simulation, npc, SQUARE)
                 if module.begun(simulation, npc_id=npc, trouble={**wanting, "who": npc}, settlement=SQUARE, day=1,
                                 trade=trade, undertaking_id=U)]
        assert may == bool(began), npc
    assert any(able.values())
