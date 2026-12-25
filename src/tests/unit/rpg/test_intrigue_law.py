"""The law by the coat (stealth-and-intrigue.md, section 8): a case of a look has no name on it, an arrest of a look
reads only what was done in it, and what puts the hero's name to it. On the starter town of the crime tests."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import access
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.crime import dealings, goods, law as L, reach, record as R, wanted
from app.apps.rpg.rules.crime.tick import law_tick
from app.apps.rpg.rules.intrigue import arrests, state as S, tie
from .test_crime_reach import ALDRIC, SQUARE, TOMAS, TOWN, _at, _key, _sim, _wanted

LOOK = "look:covered:hood"
OTHER = "look:covered:mask"
ROOT = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg"


def _of(changes: Any, kind: type) -> list[Any]:
    return [change for change in changes if isinstance(change, kind)]


def _hooded(doc: dict, *, seen: str = B.FOOLED, who: tuple[str, ...] = (ALDRIC,), look: str = LOOK) -> dict:
    today = L.today(_sim(doc))
    return reduce(doc, [
        c.GuiseMade(look=look, kind="covered", words="a stranger in a hood", passes_for=[], items=["hood"],
                    hold="strong", day=today, minute=1),
        c.GuiseWorn(look=look, name="", hold="strong", minute=1),
        *(c.GuiseLooked(npc_id=npc, look=look, seen=seen, day=today) for npc in who)])[0]


def _case(doc: dict, kind: str = "theft", value: int = 30, n: int = 0, look: str = LOOK, place: str = SQUARE) -> dict:
    """A case known under a look and nobody's name, its act kept."""
    sim = _sim(doc)
    act = c.ActCommitted(act_id=f"act:masked:{kind}:{n}", law_id=TOWN, kind=kind, place_id=place, victim_id=TOMAS,
                         value=value, day=L.today(sim), outcome="done", guise={"look": look, "name": ""})
    doc, _ = reduce(doc, [act])
    return reduce(doc, R.reported(_sim(doc), LB.act(L.state(_sim(doc)), act.act_id)))[0]


def _rich(doc: dict) -> dict:
    sim = _sim(doc)
    return reduce(doc, [c.PurseChanged(delta_copper=20_000, reason="found")])[0] if sim else doc


def _stopped(doc: dict) -> dict:
    opened = reach.law_first(_sim(doc), turn_key="t-stop")
    assert opened is not None
    return reduce(doc, opened[0])[0]


def _standing(doc: dict) -> int:
    return int(access.group_standing_of(_sim(doc)).get(L.group_of(TOWN)) or 0)


def test_a_case_reported_of_a_look_is_known_without_the_heros_name() -> None:
    doc = _case(_hooded(_at(present=(ALDRIC,))))
    [case] = L.cases(_sim(doc), TOWN).values()
    assert case["guise"]["look"] == LOOK and not case.get("identified")
    assert L.legal_status(_sim(doc), TOWN).warrant == "clear" and L.open_offences(_sim(doc), TOWN) == []


def test_identify_writes_nothing_for_a_case_with_a_look_unless_it_is_tied() -> None:
    doc = _case(_hooded(_at()))
    [incident] = L.cases(_sim(doc), TOWN)
    given = {"law_id": TOWN, "incident_id": incident, "kind": "theft", "how": "witness", "value": 30}
    assert R.identify(_sim(doc), **given) == [] and R.identify(_sim(doc), **given, tying=True)


def test_a_wanted_hero_whom_all_guards_take_for_another_is_not_stopped_and_no_stop_is_kept() -> None:
    doc = _hooded(_wanted(_at(present=(ALDRIC,))))
    assert reach.stop_due(_sim(doc)) == ("", []) and reach.law_first(_sim(doc), turn_key="t") is None


def test_a_guard_who_knows_a_wanted_hero_stops_them_and_the_look_is_tied_as_it_opens() -> None:
    doc = _case(_hooded(_wanted(_at(present=(ALDRIC,))), seen=B.KNOWS), kind="assault", value=0)
    after = _stopped(doc)
    assert tie.tied_to(_sim(after), LOOK) == [TOWN]
    assert {row["kind"] for row in L.open_offences(_sim(after), TOWN)} == {"theft", "assault"}
    assert not _sim(after)["combat_state"].get("guise")


def test_the_look_the_watch_looks_for_is_stopped_under_any_name_for_its_days_only() -> None:
    doc = _case(_hooded(_at(present=(ALDRIC,))))
    assert reach.stop_due(_sim(doc)) == (TOWN, [ALDRIC])
    doc, _ = reduce(doc, [c.GuiseWorn(look=LOOK, name="Tam Reeve", hold="strong", minute=2)])
    assert reach.stop_due(_sim(doc)) == (TOWN, [ALDRIC])
    _sim(doc)["environment"]["absolute_minutes"] += 29 * L.MINUTES_PER_DAY
    assert reach.stop_due(_sim(doc)) == ("", [])


def test_another_look_is_nobody_the_watch_looks_for() -> None:
    doc = _hooded(_case(_at(present=(ALDRIC,)), look=OTHER))
    assert reach.stop_due(_sim(doc)) == ("", [])


def test_an_arrest_of_a_look_asks_for_the_looks_offences_only() -> None:
    # wanted for a killing, stopped in a hood for a purse: asked for the purse
    doc = _case(_hooded(_wanted(_at(present=(ALDRIC,)), kind="killing", value=0)))
    after = _stopped(doc)
    combat = _sim(after)["combat_state"]
    assert combat["guise"] == LOOK and combat["law"] == TOWN
    assert combat["toll"] == R.fine_of(_sim(doc), TOWN, "theft", 30)[0] and "killing" not in str(combat.get("terms"))
    assert tie.tied_to(_sim(after), LOOK) == []


def test_a_killing_behind_the_mask_makes_the_watch_hostile_to_the_mask() -> None:
    after = _stopped(_case(_hooded(_at(present=(ALDRIC,))), kind="killing", value=0))
    combat = _sim(after)["combat_state"]
    assert combat["guise"] == LOOK and not combat.get("toll")


def test_paying_takes_down_the_name_before_a_coin_is_taken() -> None:
    doc = _rich(_stopped(_case(_hooded(_at(present=(ALDRIC,))))))
    paid = fight(_sim(doc), action="pay", turn_key="t-pay")
    assert paid is not None and not paid.refused, paid and paid.lines
    kinds = [change.type for change in paid.changes]
    assert kinds.index("guise_tied") < kinds.index("purse_changed")
    after, _ = reduce(doc, paid.changes)
    assert L.legal_status(_sim(after), TOWN).warrant == "clear" and tie.tied_to(_sim(after), LOOK) == [TOWN]
    assert not _sim(after)["combat_state"]["active"] and _standing(after) < _standing(doc)
    assert S.looked(_sim(after), ALDRIC, LOOK)["seen"] == B.KNOWS


def test_paying_with_a_killing_on_the_heros_own_name_takes_no_coin_and_leaves_no_terms() -> None:
    doc = _rich(_stopped(_case(_hooded(_wanted(_at(present=(ALDRIC,)), kind="killing", value=0)))))
    paid = fight(_sim(doc), action="pay", turn_key="t-pay")
    assert paid is not None
    after, _ = reduce(doc, paid.changes)
    combat = _sim(after)["combat_state"]
    assert not _of(paid.changes, c.PurseChanged) and combat["active"] and combat["payable"] is False
    assert fight(_sim(after), action="pay", turn_key="t-again").refused
    assert tie.tied_to(_sim(after), LOOK) == [TOWN]


def test_going_quietly_and_a_defeat_take_down_the_name_and_the_cells_hold_for_all_of_it() -> None:
    from app.apps.rpg.rules.combat.aftermath import taken_in

    doc = _stopped(_case(_hooded(_wanted(_at(present=(ALDRIC,)), value=5), seen=B.FOOLED)))
    went = fight(_sim(doc), action="go_quietly", turn_key="t-quiet")
    assert went is not None and _of(went.changes, c.GuiseTied) and _of(went.changes, c.Jailed)
    assert len(L.open_offences(_sim(reduce(doc, went.changes)[0]), TOWN)) == 2
    beaten, _, _ = taken_in(_sim(doc), dict(_sim(doc)["combat_state"]), {})
    assert _of(beaten, c.GuiseTied) and _of(beaten, c.Jailed)


def test_a_bribe_taken_drops_the_case_unnamed_and_one_refused_is_of_the_look() -> None:
    doc = _case(_hooded(_at(present=(ALDRIC,))))
    _sim(doc)["world_model"]["watch"][0]["corrupt"] = True
    doc = _stopped(doc)
    _, taken = _key(lambda k: fight(_sim(doc), action="bribe", turn_key=k), lambda got: _of(got.changes, c.BribeTaken))
    after, _ = reduce(doc, taken.changes)
    [case] = L.cases(_sim(after), TOWN).values()
    assert case["status"] == "dropped" and not case.get("identified") and not _sim(after)["combat_state"]["active"]
    assert tie.tied_to(_sim(after), LOOK) == []
    _, refused = _key(lambda k: fight(_sim(doc), action="bribe", turn_key=k),
                      lambda got: not got.refused and not _of(got.changes, c.BribeTaken))
    after, _ = reduce(doc, refused.changes)
    bribery = next(row for row in L.cases(_sim(after), TOWN).values() if row["kind"] == "bribery")
    assert bribery["guise"]["look"] == LOOK and not bribery.get("identified")
    assert tie.tied_to(_sim(after), LOOK) == []


def test_breaking_away_is_resisting_of_the_look() -> None:
    doc = _stopped(_case(_hooded(_at(present=(ALDRIC,)))))
    _, went = _key(lambda k: fight(_sim(doc), action="flee", turn_key=k),
                   lambda got: any(change.kind == "resisting" for change in _of(got.changes, c.IncidentKnown)))
    after, _ = reduce(doc, went.changes)
    resisting = next(row for row in L.cases(_sim(after), TOWN).values() if row["kind"] == "resisting")
    assert resisting["guise"]["look"] == LOOK and not resisting.get("identified")
    assert L.legal_status(_sim(after), TOWN).warrant == "clear"


def test_a_warning_given_to_a_look_outlasts_the_tie() -> None:
    from app.apps.rpg.rules.crime.arrest import talked_down

    doc = _case(_hooded(_at()))
    remitted, _ = talked_down(tie.reading(_sim(doc), TOWN, LOOK), TOWN)
    warned = _of(remitted, c.FineRemitted)
    assert warned
    doc, _ = reduce(doc, warned)
    [case] = L.cases(_sim(doc), TOWN).values()
    assert case["warned"] == sum(change.coins for change in warned) and not case.get("identified")
    whole = R.fine_of(_sim(doc), TOWN, "theft", 30)[0]
    doc, _ = reduce(doc, tie.tie(_sim(doc), TOWN, LOOK))
    assert L.legal_status(_sim(doc), TOWN).fine_due == whole - case["warned"]


def test_a_witness_who_knew_the_hero_ties_every_case_of_the_look_after_the_tick() -> None:
    doc = _case(_case(_hooded(_at())), n=1)
    sim = _sim(doc)
    act = c.ActCommitted(act_id="act:seen:0", law_id=TOWN, kind="assault", place_id=SQUARE, victim_id=TOMAS,
                         day=L.today(sim), outcome="done", guise={"look": LOOK, "name": ""},
                         decisions=[{"npc_id": TOMAS, "decision": "report_later", "due": L.now(sim) + 5, "saw": "hero"}])
    doc, _ = reduce(doc, [act])
    changes, said = law_tick(_sim(doc), before=L.now(sim), after=L.now(sim) + 10)
    doc, _ = reduce(doc, changes)
    assert len(L.open_offences(_sim(doc), TOWN)) == 3 and tie.tied_to(_sim(doc), LOOK) == [TOWN]
    assert any("a stranger in a hood" in line and "3" in line for line in said)
    assert tie.due(_sim(doc)) == ([], [])


def test_a_later_case_of_a_tied_coat_is_the_heros() -> None:
    doc, _ = reduce(_hooded(_at()), [c.GuiseTied(look=LOOK, to=TOWN, how="tied", day=1)])
    doc = _case(doc)
    ties, _ = tie.due(_sim(doc))
    assert _of(ties, c.OffenceIdentified) and not _of(ties, c.GuiseTied)


def test_turning_oneself_in_confesses_what_was_done_in_the_look() -> None:
    doc = _case(_at(present=(ALDRIC,)))
    assert ("law:confess", "Turn yourself in") in dealings.choices(_sim(doc))
    dealt = dealings.deal(_sim(doc), "law:confess", turn_key="t1")
    assert [change.how for change in _of(dealt.changes, c.OffenceIdentified)] == ["confessed"]


def test_an_owner_who_is_fooled_sees_their_thing_on_a_masked_stranger() -> None:
    doc = _at(present=(TOMAS,))
    act = c.ActCommitted(act_id="act:ring", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=TOMAS, value=20,
                         day=L.today(_sim(doc)), outcome="done", taken=[{"item_id": "ring!act:ring", "quantity": 1}])
    doc, _ = reduce(doc, [act])
    item = {"item_id": "ring!act:ring", "name": "Ring", "act_id": "act:ring", "stolen_from": TOMAS}
    fooled = goods.recognized(_sim(_hooded(doc, who=(TOMAS,))), item, by=TOMAS)
    assert _of(fooled, c.IncidentKnown)[0].guise["look"] == LOOK and not _of(fooled, c.OffenceIdentified)
    knows = goods.recognized(_sim(_hooded(doc, seen=B.KNOWS, who=(TOMAS,))), item, by=TOMAS)
    assert _of(knows, c.OffenceIdentified)[0].how == "recognized"
    # known through a masked stranger first, then seen on the bare face: named, and no look is tied by it
    doc, _ = reduce(_hooded(doc, who=(TOMAS,)), [*fooled, c.GuiseDropped(look=LOOK, reason="taken_off")])
    bare = goods.recognized(_sim(doc), item, by=TOMAS)
    assert _of(bare, c.OffenceIdentified)[0].how == "recognized"


def test_the_board_says_whom_the_watch_looks_for_and_puts_no_price_on_a_coat() -> None:
    doc = _case(_hooded(_at(present=(ALDRIC,))))
    assert any("a stranger in a hood" in line for line in wanted.board(_sim(doc)))
    assert L.legal_status(_sim(doc), TOWN).bounty == "inactive"
    assert arrests.seen_names(_sim(doc)) == ["a stranger in a hood"]


# Every caller of `record.reported` and `record.identify`, as section 8 lists them: a new one needs a row there.
CALLERS = {
    "rules/crime/acts.py", "rules/crime/arrest.py", "rules/crime/bribe.py", "rules/crime/cells.py",
    "rules/crime/court.py", "rules/crime/dealings.py", "rules/crime/goods.py", "rules/crime/perjury.py", "rules/crime/steal.py", "rules/crime/tick.py",
    "rules/crime/trespass.py", "rules/dialogue/threats.py", "rules/economy/crime.py", "rules/politics/acts.py",
    "rules/politics/government.py", "rules/politics/resistance.py", "rules/powers/trail.py",
    "rules/intrigue/tie.py",
}


def test_every_caller_of_reported_and_identify_is_in_the_designs_table() -> None:
    found = set()
    for path in sorted(ROOT.rglob("*.py")):
        if "/legacy/" in path.as_posix() or path.name == "record.py":
            continue
        source = path.read_text(encoding="utf-8")
        if "reported" not in source and "identify" not in source:
            continue
        tree = ast.parse(source)
        from_record = {alias.asname or alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                       and (node.module or "").endswith("crime.record") for alias in node.names}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            called = node.func
            if not node.args and not node.keywords:  # a change's own `reported()`: what the browser is told
                continue
            if (isinstance(called, ast.Attribute) and called.attr in {"reported", "identify"}) or (
                    isinstance(called, ast.Name) and called.id in {"reported", "identify"} & from_record):
                found.add(path.relative_to(ROOT).as_posix())
    assert found == CALLERS


@pytest.mark.parametrize("how", ["named", "caught", "confessed"])
def test_a_ward_a_trail_a_search_and_a_confession_name_the_hero_whatever_they_wear(how: str) -> None:
    doc = _hooded(_at())
    act = c.ActCommitted(act_id="act:x", law_id=TOWN, kind="trespass", place_id=SQUARE, day=L.today(_sim(doc)),
                         outcome="done", guise={"look": LOOK, "name": ""})
    doc, _ = reduce(doc, [act])
    changes = tie.at_once(_sim(doc), LB.act(L.state(_sim(doc)), "act:x"), how=how)
    assert [change.how for change in _of(changes, c.OffenceIdentified)] == [how] and _of(changes, c.GuiseTied)


def test_the_card_says_what_the_look_worn_is_looked_for_here_and_no_other_look() -> None:
    from app.apps.rpg.rules.intrigue.view import guise_card

    doc = _case(_hooded(_at(present=(ALDRIC,))))
    assert any("theft" in one for one in guise_card(_sim(doc))["wanted"])
    assert "wanted" not in guise_card(_sim(_hooded(_at(present=(ALDRIC,)))))
    assert "wanted" not in guise_card(_sim(_case(_hooded(_at(present=(ALDRIC,))), look=OTHER)))
