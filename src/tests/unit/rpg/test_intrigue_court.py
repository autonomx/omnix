"""The hero before a court (stealth-and-intrigue.md, section 13): who counts as a witness, bail, the moves, what is found
and what follows, a court that can't sit, and a lie that comes out. On the starter town of the crime tests, with a
bench in the inn's common room."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import access
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.crime import cells, court, court_moves, dealings, law as L, perjury, reach, record as R
from app.apps.rpg.rules.crime.court_card import hearing_card
from app.apps.rpg.rules.crime.tick import law_tick
from .test_crime_reach import ALDRIC, FLAGON, SQUARE, TOMAS, TOWN, _at, _purse, _sim

BRAN, MIRA, ELARA = "npc:bran", "npc:mira", "npc:elara"
DAY = L.MINUTES_PER_DAY


def _of(changes: Any, kind: type) -> list[Any]:
    return [change for change in changes if isinstance(change, kind)]


def _bench(doc: dict, *, judge: str = BRAN, place: str = FLAGON, **row: Any) -> dict:
    """The town's watch with a court: ``judge`` hears its cases in the inn."""
    for watch in _sim(doc)["world_model"]["watch"]:
        if watch["group_id"] == "faction:market-road:town-council":
            watch.update({"court_id": place, "judge_id": judge, **row})
    return doc


def _trust(doc: dict, npc: str, to: int) -> dict:
    return reduce(doc, [c.RegardChanged(npc_id=npc, name="Elara", delta=to, reason="gift:bread")])[0]


def _did(doc: dict, *saw: tuple[str, str], kind: str = "theft", value: int = 30, n: int = 0, how: str = "witness") -> dict:
    """An act of the hero's that each of ``saw`` (person, what they decided) noticed, known as theirs by ``how``."""
    sim = _sim(doc)
    act = c.ActCommitted(act_id=f"act:{kind}:{n}", law_id=TOWN, kind=kind, place_id=SQUARE, victim_id=TOMAS, value=value,
                         day=L.today(sim), minute=L.now(sim), outcome="done",
                         decisions=[{"npc_id": npc, "decision": what, "due": L.now(sim) + 60} for npc, what in saw])
    doc, _ = reduce(doc, [act])
    return reduce(doc, R.reported(_sim(doc), LB.act(L.state(_sim(doc)), act.act_id), how=how))[0]


def _jailed(doc: dict, *, asked: bool = False, quiet: bool = True) -> dict:
    changes, _ = cells.jail(_sim(doc), TOWN, went_quietly=quiet, asked=asked)
    assert changes
    return reduce(doc, changes)[0]


def _until(doc: dict, minute: int) -> tuple[dict, list[Any], list[str]]:
    """The law's tick to ``minute``, and the clock put there."""
    changes, told = law_tick(_sim(doc), before=L.now(_sim(doc)), after=minute)
    doc, _ = reduce(doc, changes)
    _sim(doc)["environment"]["absolute_minutes"] = minute
    return doc, changes, told


def _opened(doc: dict) -> tuple[dict, list[str]]:
    doc, _, told = _until(doc, int(court.hearing(_sim(doc))["minute"]))
    assert court.standing_for(_sim(doc)), told
    return doc, told


def _band(monkeypatch: pytest.MonkeyPatch, band: str) -> None:
    monkeypatch.setattr(checks, "check", lambda *args, **kwargs: checks.CheckOutcome(
        changes=[], lines=[], minutes=0, band=band, record={}, rolls=()))


def _does(doc: dict, choice: str, key: str = "t-court") -> tuple[dict, dealings.Dealt]:
    done = dealings.deal(_sim(doc), f"law:{choice}", turn_key=key)
    assert not done.refused, (done.lines, dealings.choices(_sim(doc)))
    return reduce(doc, done.changes)[0], done


def _inc(kind: str, n: int = 0) -> str:
    return R.incident_of(f"act:{kind}:{n}")


def _points(doc: dict) -> dict[str, int]:
    return court.points(_sim(doc), court.hearing(_sim(doc)))


def test_an_arrest_says_when_going_quietly_is_to_a_hearing_and_offers_one_otherwise() -> None:
    from app.apps.rpg.rules.crime.arrest import open_arrest

    from .test_crime_reach import ALDRIC as GUARD

    def offered(kind: str, *, bench: bool = True) -> dict[str, str]:
        doc = _at(SQUARE, present=(GUARD,))
        doc = _did(_bench(doc) if bench else doc, (MIRA, "report_later"), kind=kind)
        opened = open_arrest(_sim(doc), TOWN, [GUARD], turn_key="t-arrest")
        assert opened is not None
        return dict(dealings.choices(_sim(reduce(doc, opened[0])[0])))

    small, severe = offered("theft"), offered("assault")
    assert small["law:go_quietly"] == "Go quietly" and "law:ask_hearing" in small
    assert severe["law:go_quietly"] == "Go quietly, to a hearing" and "law:ask_hearing" not in severe
    assert offered("assault", bench=False)["law:go_quietly"] == "Go quietly"


def test_an_arrest_answered_by_asking_for_a_hearing_is_told_from_going_quietly() -> None:
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.crime.arrest import open_arrest

    def ended(kind: str, action: str) -> str:
        doc = _did(_bench(_at(SQUARE, present=(ALDRIC,))), (MIRA, "report_later"), kind=kind)
        opened = open_arrest(_sim(doc), TOWN, [ALDRIC], turn_key="t-arrest")
        assert opened is not None
        doc = reduce(doc, opened[0])[0]
        doc = reduce(doc, fight(_sim(doc), action=action, turn_key="t-answer").changes)[0]
        assert cells.held(_sim(doc))
        return str(access.combat_state_of(_sim(doc)).get("ended_reason"))

    assert ended("theft", "ask_hearing") == "asked_hearing" and ended("theft", "go_quietly") == "went_quietly"


# -- scenario 9: who saw it, and who says so --------------------------------------------------------------------------


def test_two_witnesses_one_paid_off_and_a_plain_speech_make_it_a_lesser_finding(monkeypatch) -> None:
    doc = _bench(_did(_at(), (MIRA, "report_later"), (ELARA, "report_later")))
    doc = _jailed(doc, asked=True)
    row = court.hearing(_sim(doc))
    assert sum(court.points(_sim(doc), row).values()) == 3
    before = L.fine_due(L.open_offences(_sim(doc), TOWN))
    doc, _ = reduce(doc, [c.DecisionSetAside(act_id="act:theft:0", npc_id=ELARA, why="hush")])
    doc, told = _opened(doc)
    assert _points(doc) == {_inc("theft"): 2} and any("Mira saw you do it" in line for line in told)
    assert not any("Elara" in line for line in told)
    _band(monkeypatch, "cost")
    doc, spoke = _does(doc, "speak:persuade")
    assert _points(doc) == {_inc("theft"): 2}
    doc, found = _does(doc, "finding")
    [closed] = _of(found.changes, c.HearingClosed)
    assert closed.how == "found" and closed.findings == {_inc("theft"): "lesser"}
    [case] = L.cases(_sim(doc), TOWN).values()
    assert case["fine"]["remitted"] == before // 2
    # the time waited, a day at the least, covers eight hours: served, once
    assert len(_of(found.changes, c.OffenceSettled)) == 1 and not cells.held(_sim(doc))


def test_a_friend_who_kept_quiet_is_named_beforehand_and_can_be_called_but_is_no_witness() -> None:
    doc = _trust(_bench(_did(_at(), (MIRA, "report_later"), (ELARA, "quiet")), place=SQUARE), ELARA, 40)
    doc = _jailed(doc, asked=True)
    [charge] = hearing_card(_sim(doc))["charges"]
    assert any("Mira and Elara saw it" in line and "you don't know" in line for line in charge["evidence"])
    assert "stands" not in charge
    doc, told = _opened(doc)
    assert _points(doc) == {_inc("theft"): 2} and not any("Elara" in line for line in told)
    assert ("law:call:npc:elara", "Call Elara to speak for you") in dealings.choices(_sim(doc))
    assert not any(key.startswith("law:call:npc:mira") for key, _ in dealings.choices(_sim(doc)))
    doc, _ = _does(doc, "call:npc:elara")
    assert _points(doc)[_inc("theft")] in {0, 1}
    doc, found = _does(doc, "finding")
    assert _of(found.changes, c.HearingClosed)[0].findings == {_inc("theft"): "acquitted"}


def test_goods_that_gave_the_hero_away_stand_without_a_witness() -> None:
    doc = _bench(_did(_at(), (ELARA, "quiet"), how="recognized"))
    doc, told = _opened(_jailed(doc, asked=True))
    assert _points(doc) == {_inc("theft"): 3}
    assert not any("saw you do it" in line for line in told) and any("was known for what it was" in line for line in told)
    row = court.hearing(_sim(doc))
    assert row["witnesses"] == {_inc("theft"): []}


# -- scenario 10: bail ------------------------------------------------------------------------------------------------


def _bailed(doc: dict) -> dict:
    doc = reduce(doc, [c.PurseChanged(delta_copper=20_000, reason="found")])[0]
    doc, done = _does(_jailed(_bench(doc), asked=True), "bail")
    assert done.minutes == 10 and not cells.held(_sim(doc))
    return doc


def test_bail_is_half_the_fine_and_lost_with_the_hearing_missed() -> None:
    doc = _did(_at(), (MIRA, "report_later"))
    due = L.fine_due(L.open_offences(_sim(doc), TOWN))
    start = _purse(doc)
    doc = _bailed(doc)
    row = court.hearing(_sim(doc))
    assert row["bail"] == due // 2 and _purse(doc) == start + 20_000 - due // 2
    assert L.legal_status(_sim(doc), TOWN).warrant == "bailed" and reach.stop_due(_sim(doc)) == ("", [])
    doc, _ = reduce(doc, [c.LocationChanged(location_id=SQUARE, location_name="Square")])
    waited, changes, _ = _until(doc, int(row["minute"]) + 60)
    assert court.hearing(_sim(waited)) and not _of(changes, c.HearingClosed)  # they wait for the hero a while
    doc, changes, told = _until(doc, int(row["minute"]) + court.GRACE)
    [closed] = _of(changes, c.HearingClosed)
    assert closed.how == "missed" and not _of(changes, c.PurseChanged) and "bail is lost" in " ".join(told)
    assert [case["kind"] for case in L.open_offences(_sim(doc), TOWN)] == ["theft", "escape"]
    assert L.legal_status(_sim(doc), TOWN).warrant == "wanted"


def test_the_hero_who_comes_has_their_bail_back_and_is_heard() -> None:
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    row, purse = court.hearing(_sim(doc)), _purse(doc)
    doc, _ = reduce(doc, [c.LocationChanged(location_id=FLAGON, location_name="Inn")])
    _sim(doc)["environment"]["absolute_minutes"] = int(row["minute"]) - 30
    assert ("law:appear", dealings.COURT_CHOICES["appear"]) in dealings.choices(_sim(doc))
    came = dealings.deal(_sim(doc), "law:appear", turn_key="t")
    assert came.minutes == 30
    doc, _, told = _until(doc, int(row["minute"]))
    assert court.standing_for(_sim(doc)) and _purse(doc) == purse + row["bail"], told
    assert not hearing_card(_sim(doc)).get("bail")


def test_no_bail_for_a_killing() -> None:
    doc = reduce(_did(_at(), (MIRA, "report_later"), kind="killing", value=0),
                 [c.PurseChanged(delta_copper=90_000, reason="found")])[0]
    doc = _jailed(_bench(doc))
    assert court.can_bail(_sim(doc)) == 0 and "no bail for a killing" in hearing_card(_sim(doc))["bail"]
    assert not any(key == "law:bail" for key, _ in dealings.choices(_sim(doc)))


# -- scenario 16: two offences ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("both", [True, False])
def test_what_is_done_once_counts_for_each_offence_it_belongs_to(monkeypatch, both: bool) -> None:
    doc = _did(_at(), (MIRA, "report_later"), (ELARA, "report_later"))
    doc = _did(doc, (MIRA, "report_later"), (BRAN, "report_later"), kind="vandalism", value=20, n=1)
    doc = _jailed(_bench(doc, judge=ALDRIC), asked=True)
    away = [("act:theft:0", MIRA), *([("act:vandalism:1", MIRA)] if both else [])]
    doc, _ = reduce(doc, [c.DecisionSetAside(act_id=act, npc_id=npc, why="hush") for act, npc in away])
    doc, _ = _opened(doc)
    _band(monkeypatch, "success")
    doc, _ = _does(doc, "speak:recall_lore")
    assert _points(doc) == {_inc("theft"): 1, _inc("vandalism", 1): 1 if both else 2}
    _, found = _does(doc, "finding")
    assert _of(found.changes, c.HearingClosed)[0].findings == {
        _inc("theft"): "acquitted", _inc("vandalism", 1): "acquitted" if both else "lesser"}


# -- scenario 18: a court that can't sit ------------------------------------------------------------------------------


def _jail_lost(doc: dict) -> dict:
    for watch in _sim(doc)["world_model"]["watch"]:
        if watch["group_id"] == "faction:market-road:town-council":
            watch["jail_id"] = ""
    return doc


def test_with_the_jail_lost_the_hero_waiting_is_let_go_and_nothing_is_settled() -> None:
    doc = _jail_lost(_jailed(_bench(_did(_at(), (MIRA, "report_later"))), asked=True))
    doc, changes, told = _until(doc, L.now(_sim(doc)) + 60)
    assert not cells.held(_sim(doc)) and not court.hearing(_sim(doc)), told
    assert _of(changes, c.HearingClosed)[0].how == "dropped" and _of(changes, c.HeldReturned)
    assert not _of(changes, c.OffenceSettled) and [row["kind"] for row in L.open_offences(_sim(doc), TOWN)] == ["theft"]


def test_with_the_jail_lost_bail_comes_back() -> None:
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    bail, purse = court.hearing(_sim(doc))["bail"], _purse(doc)
    doc, _, told = _until(_jail_lost(doc), L.now(_sim(doc)) + 60)
    assert _purse(doc) == purse + bail and not court.hearing(_sim(doc)) and "Your bail comes back to you." in told


def test_a_dead_judge_sits_no_more_and_the_hero_serves_as_without_a_court() -> None:
    doc = _jailed(_bench(_did(_at(), (MIRA, "report_later"))), asked=True)
    doc, _ = reduce(doc, [c.PersonDied(npc_id=BRAN, day=L.today(_sim(doc)))])
    doc, changes, _ = _until(doc, L.now(_sim(doc)) + 60)
    assert _of(changes, c.HearingClosed)[0].how == "dropped" and cells.held(_sim(doc)).get("heard")


# -- scenario 24: two laws --------------------------------------------------------------------------------------------


def test_a_hearing_is_one_laws_and_the_others_offences_wait_for_their_own() -> None:
    other = "faction:faction:market-road:northern-watch"
    doc = _did(_at(), (MIRA, "report_later"))
    sim = _sim(doc)
    doc, _ = reduce(doc, [R.known(other, "inc:other:0", "theft", place_id=SQUARE, day=L.today(sim), value=30),
                          *R.identify(sim, law_id=other, incident_id="inc:other:0", kind="theft", how="witness", value=30)])
    doc = _jailed(_bench(doc), asked=True)
    assert court.hearing(_sim(doc))["incidents"] == [_inc("theft")]
    doc, _ = _opened(doc)
    doc, _ = _does(doc, "finding")
    assert not court.hearing(_sim(doc)) and len(L.open_offences(_sim(doc), other)) == 1
    for watch in _sim(doc)["world_model"]["watch"]:
        if watch["group_id"] == "faction:market-road:northern-watch":
            watch.update({"court_id": watch["location_id"], "judge_id": "npc:marta"})
    if cells.held(_sim(doc)):
        doc, _ = reduce(doc, cells.released(_sim(doc))[0])
    changes, _ = cells.jail(_sim(doc), other, went_quietly=True, asked=True)
    assert _of(changes, c.HearingSet)[0].incident_ids == ["inc:other:0"]


# -- scenario 27: not proved ------------------------------------------------------------------------------------------


def test_an_acquittal_is_an_end_and_never_an_earlier_offence() -> None:
    doc = _bench(_did(_at(), (ELARA, "quiet")))
    lost = -int(access.group_standing_of(_sim(doc)).get(L.group_of(TOWN)) or 0)
    doc, _ = _opened(_jailed(doc, asked=True))
    doc, done = _does(doc, "finding")
    assert not cells.held(_sim(doc)) and _of(done.changes, c.HeldReturned)
    after = -int(access.group_standing_of(_sim(doc)).get(L.group_of(TOWN)) or 0)
    assert after == lost - lost // 2
    [case] = L.cases(_sim(doc), TOWN).values()
    assert case["status"] == "acquitted" and R.count_of(_sim(doc), TOWN, "theft") == 0
    again = R.reported(_sim(doc), LB.act(L.state(_sim(doc)), "act:theft:0"))  # a witness who speaks up later
    assert L.open_offences(_sim(reduce(doc, again)[0]), TOWN) == []
    late = L.now(_sim(doc)) + 60 * DAY
    _sim(doc)["environment"]["absolute_minutes"] = late
    doc, _, _ = _until(doc, late + 7 * DAY)
    assert not L.cases(_sim(doc), TOWN) and R.count_of(_sim(doc), TOWN, "theft") == 0


# -- scenario 31: getting out before it -------------------------------------------------------------------------------


def _tries(doc: dict, won: bool) -> tuple[dict, cells.Cells]:
    for n in range(300):
        tried = cells.escape(_sim(doc), "pick_lock", turn_key=f"t{n}")
        if bool(_of(tried.changes, c.Jailed)) is not won:
            return reduce(doc, tried.changes)[0], tried
    raise AssertionError("no such roll")


def test_an_escape_closes_the_hearing_and_the_next_arrest_sets_another() -> None:
    doc = _jailed(_bench(_did(_at(), (MIRA, "report_later"))), asked=True)
    doc, tried = _tries(doc, won=True)
    assert _of(tried.changes, c.HearingClosed)[0].how == "dropped" and not court.hearing(_sim(doc))
    assert [row["kind"] for row in L.open_offences(_sim(doc), TOWN)].count("escape") == 1
    doc = _jailed(doc, asked=True)
    assert set(court.hearing(_sim(doc))["incidents"]) == {
        row["incident_id"] for row in L.open_offences(_sim(doc), TOWN)}


def test_a_failed_try_adds_no_day_and_one_point() -> None:
    doc = _jailed(_bench(_did(_at(), (MIRA, "report_later"))), asked=True)
    until = cells.held(_sim(doc))["until"]
    doc, _ = _tries(doc, won=False)
    stay = cells.held(_sim(doc))
    assert stay["until"] == until and stay["awaiting"] and court.hearing(_sim(doc))["tried"]
    doc, told = _opened(doc)
    assert _points(doc) == {_inc("theft"): 3} and any("tried to get out of the cells" in line for line in told)


# -- the moves --------------------------------------------------------------------------------------------------------


def test_waiting_in_the_cells_ends_before_the_court_and_time_waited_counts() -> None:
    doc = _bench(_did(_at(), (MIRA, "report_later"), (ELARA, "report_later")))
    doc = _jailed(doc, asked=True)
    start = L.now(_sim(doc))
    done = dealings.deal(_sim(doc), "law:serve", turn_key="t")
    assert _of(done.changes, c.HearingMoved)[0].move == "opened" and done.minutes == cells.left_to_serve(_sim(doc))
    row = court.hearing(_sim(doc))
    assert row["minute"] % DAY == court.HOUR and DAY <= row["minute"] - start <= 3 * DAY
    doc, _ = _opened(doc)
    doc, _ = _does(doc, "plead")  # everything pleaded to: the finding falls with it
    [case] = L.cases(_sim(doc), TOWN).values()
    assert not court.hearing(_sim(doc)) and case["fine"]["remitted"] > 0
    assert case["status"] == "served" and not cells.held(_sim(doc))


def test_a_hearing_asked_for_costs_a_quarter_more_when_it_is_proved() -> None:
    doc = _bench(_did(_at(), (MIRA, "report_later"), (ELARA, "report_later"), value=400))
    owed = L.fine_due(L.open_offences(_sim(doc), TOWN))
    doc, _ = _opened(_jailed(doc, asked=True))
    _, done = _does(doc, "finding")
    assert _of(done.changes, c.HearingClosed)[0].findings == {_inc("theft"): "proved"}
    assert _of(done.changes, c.FineRaised)[0].coins == owed // 4
    doc, _ = reduce(doc, done.changes)
    stay = cells.held(_sim(doc))
    assert stay["heard"] == [_inc("theft")] and not stay.get("awaiting") and not cells.may_ask(_sim(doc))
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=90_000, reason="found")])
    doc, _ = _does(doc, "pay")
    assert not cells.held(_sim(doc)) and L.open_offences(_sim(doc), TOWN) == []


def test_a_question_takes_a_witness_away_or_makes_it_worse(monkeypatch) -> None:
    base, _ = _opened(_jailed(_bench(_did(_at(), (MIRA, "report_later"), (ELARA, "report_later"))), asked=True))
    for band, left in (("success", 2), ("failure", 4)):
        _band(monkeypatch, band)
        doc, _ = _does(base, "question:notice:npc:mira")
        assert _points(doc) == {_inc("theft"): left}
        assert not any(key.startswith("law:question") for key, _ in dealings.choices(_sim(doc)))


def test_a_judge_who_can_be_paid_is_paid_and_one_who_can_t_makes_it_an_offence(monkeypatch) -> None:
    from app.apps.rpg.rules.crime import bribe

    doc = _bench(_did(_at(), (MIRA, "report_later"), (ELARA, "report_later")), corrupt=True)
    doc, _ = _opened(_jailed(doc, asked=True))
    doc, _ = reduce(doc, [c.PurseChanged(delta_copper=90_000, reason="found")])
    cost = court_moves.judge_price(_sim(doc), court.hearing(_sim(doc)))
    assert cost == 2 * L.fine_due(L.open_offences(_sim(doc), TOWN))
    purse = _purse(doc)
    monkeypatch.setattr(bribe, "would_take", lambda *args, **kwargs: True)
    paid, _ = _does(doc, "pay_judge")
    assert _points(paid) == {_inc("theft"): 0} and _purse(paid) == purse - cost
    monkeypatch.setattr(bribe, "would_take", lambda *args, **kwargs: False)
    refused, _ = _does(doc, "pay_judge")
    assert _points(refused) == {_inc("theft"): 3} and _purse(refused) == purse
    assert [row["kind"] for row in L.open_offences(_sim(refused), TOWN)] == ["theft", "bribery"]
    refused, done = _does(refused, "finding")
    assert list(_of(done.changes, c.HearingClosed)[0].findings) == [_inc("theft")]  # bribery waits for the next arrest
    assert "bribery" in {row["kind"] for row in L.open_offences(_sim(refused), TOWN)}


def test_no_move_is_made_twice_and_four_are_the_most(monkeypatch) -> None:
    doc = _trust(_bench(_did(_at(), (MIRA, "report_later"), (BRAN, "report_later")), judge=TOMAS, place=SQUARE), ELARA, 40)
    doc = _did(doc, (MIRA, "report_later"), kind="vandalism", value=20, n=1)
    doc, _ = _opened(_jailed(doc, asked=True))
    _band(monkeypatch, "cost")
    for choice in ("speak:persuade", "question:intimidate:npc:mira", "call:npc:elara"):
        doc, _ = _does(doc, choice)
        assert dealings.deal(_sim(doc), f"law:{choice}", turn_key="t").refused
    assert hearing_card(_sim(doc))["moves_left"] == 1
    doc, last = _does(doc, f"plead:{_inc('vandalism', 1)}")
    assert _of(last.changes, c.HearingClosed)[0].findings[_inc("vandalism", 1)] == "lesser"
    assert not court.hearing(_sim(doc))


# -- a lie that comes out ---------------------------------------------------------------------------------------------


def _lied(monkeypatch: pytest.MonkeyPatch, *saw: tuple[str, str]) -> dict:
    doc, _ = _opened(_jailed(_bench(_did(_at(), *saw)), asked=True))
    _band(monkeypatch, "strong")
    doc, done = _does(doc, "speak:deceive")
    assert "perjury" in " ".join(done.lines)
    doc, _ = _does(doc, "finding")
    assert perjury.lies(_sim(doc), TOWN) == [_inc("theft")]
    return doc


def test_a_lie_to_the_court_confessed_is_perjury_and_the_finding_stays(monkeypatch) -> None:
    doc = _lied(monkeypatch, (MIRA, "report_later"))
    doc, _ = reduce(doc, [c.LocationChanged(location_id=SQUARE, location_name="Square"),
                          c.PresenceChanged(location_id=SQUARE, present_npc_ids=(ALDRIC,))])
    assert ("law:confess", dealings.POST_CHOICES["confess"]) in dealings.choices(_sim(doc))
    doc, _ = _does(doc, "confess")
    assert [row["kind"] for row in L.open_offences(_sim(doc), TOWN)] == ["perjury"] and not perjury.lies(_sim(doc))
    assert L.cases(_sim(doc), TOWN)[_inc("theft")]["status"] == "acquitted"


def test_a_lie_is_forgotten_after_its_days(monkeypatch) -> None:
    from app.apps.rpg.foundation.state import intrigue_book as B

    doc = _lied(monkeypatch, (MIRA, "report_later"))
    _sim(doc)["environment"]["absolute_minutes"] += (B.SWORN_DAYS + 2) * DAY
    assert perjury.lies(_sim(doc)) == [] and perjury.comes_out(_sim(doc), _inc("theft")) == []


# -- scenario 30: a killing in a mask ---------------------------------------------------------------------------------


def test_a_killing_in_a_mask_has_no_bail_and_a_lesser_finding_is_seven_days_less_those_waited(monkeypatch) -> None:
    from app.apps.rpg.rules.combat.aftermath import taken_in
    from app.apps.rpg.rules.intrigue import tie

    from .test_intrigue_law import LOOK, _case, _hooded, _stopped

    doc = _bench(_case(_hooded(_at(present=(ALDRIC,))), kind="killing", value=0))
    bare, _ = reduce(doc, [c.GuiseDropped(look=LOOK)])
    assert reach.law_first(_sim(bare), turn_key="t-bare") is None  # nobody knows it was the hero
    doc = _stopped(doc)
    beaten, _, _ = taken_in(_sim(doc), dict(_sim(doc)["combat_state"]), {})
    [jailed] = _of(beaten, c.Jailed)
    doc, _ = reduce(doc, beaten)
    assert jailed.awaiting and tie.tied_to(_sim(doc), LOOK) == [TOWN] and court.can_bail(_sim(doc)) == 0
    doc, _ = _opened(doc)
    monkeypatch.setattr(court, "points", lambda sim, row: {key: 2 for key in row["incidents"]})
    opened = L.now(_sim(doc))
    doc, _ = _does(doc, "finding")
    left = (int(cells.held(_sim(doc))["until"]) - opened) / DAY
    assert 4 <= left < 7  # the days waited, one to three, come off


def test_the_narrator_is_given_the_courts_own_list_while_it_sits() -> None:
    from app.apps.rpg.rules.intrigue.telling import before_the_court

    doc = _jailed(_bench(_did(_at(), (MIRA, "report_later"))), asked=True)
    assert before_the_court(_sim(doc)) == {}
    told = before_the_court(_sim(_opened(doc)[0]))
    assert told["judge"] == "Bran" and told["charges"][0]["evidence"] == ["Mira saw you do it."]
    assert "stands" not in told["charges"][0]


# -- on bail ----------------------------------------------------------------------------------------------------------


def test_bail_comes_back_at_the_hearing_of_a_hero_taken_again_meanwhile() -> None:
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    bail, purse = court.hearing(_sim(doc))["bail"], _purse(doc)
    doc = _jailed(_did(doc, (ELARA, "report_later"), kind="vandalism", value=20, n=1))
    doc, told = _opened(doc)
    assert _purse(doc) == purse + bail and any("bail comes back" in line for line in told)
    assert not court.hearing(_sim(doc))["bail"]


def test_bail_is_lost_with_an_escape_after_it_and_that_is_said() -> None:
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    purse = _purse(doc)
    doc, tried = _tries(_jailed(_did(doc, (ELARA, "report_later"), kind="vandalism", value=20, n=1)), won=True)
    assert _purse(doc) == purse and "The bail you had paid is lost." in tried.lines


def test_a_journey_that_ends_past_the_hour_s_grace_misses_the_hearing() -> None:
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    minute = int(court.hearing(_sim(doc))["minute"])
    doc, _ = reduce(doc, [c.LocationChanged(location_id=FLAGON, location_name="Inn")])
    late, _ = court.due(_sim(doc), before=minute - 60, after=minute + 540, road_until=minute + 540)
    assert _of(late, c.HearingClosed)[0].how == "missed"
    came, _ = court.due(_sim(doc), before=minute - 60, after=minute + 60, road_until=minute + 60)
    assert _of(came, c.HearingMoved)[0].move == "opened"


def test_a_wait_stops_at_the_hearing_s_hour() -> None:
    from app.apps.rpg.session.turn.resolution import _expected_within

    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    minute = int(court.hearing(_sim(doc))["minute"])
    _sim(doc)["environment"]["absolute_minutes"] = minute - 120
    assert _expected_within(doc, 480) == 120 and _expected_within(doc, 60) == 0


@pytest.mark.parametrize(("free_at", "moved"), [(-DAY - 60, False), (-730, True), (170, True), (420, True), (2 * DAY, True)])
def test_another_laws_cells_past_the_hour_put_the_hearing_off_with_a_day_to_come_to_it(free_at: int, moved: bool) -> None:
    other, place = "faction:faction:market-road:northern-watch", "location:market-road:northern-watch"
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    minute = court.hearing(_sim(doc))["minute"]
    _sim(doc)["environment"]["absolute_minutes"] = minute - 2 * DAY
    doc, _ = reduce(doc, [c.Jailed(law_id=other, place_id=place, until=minute + free_at, went_quietly=True, hours=9)])
    served = cells.serve(_sim(doc), all_of_it=True)
    after = _sim(reduce(doc, served.changes)[0])
    row = court.hearing(after)
    assert not cells.held(after) and row["bail"] and bool(row.get("put_off")) is moved
    assert row["minute"] == minute if not moved else minute + free_at + DAY <= row["minute"] <= minute + free_at + 2 * DAY


@pytest.mark.parametrize("dead", [False, True])
def test_a_stay_and_a_hearing_that_fall_in_one_tick_are_settled_once(dead: bool) -> None:
    other, place = "faction:faction:market-road:northern-watch", "location:market-road:northern-watch"
    doc = _bailed(_did(_at(), (MIRA, "report_later")))
    row = court.hearing(_sim(doc))
    _sim(doc)["environment"]["absolute_minutes"] = row["minute"] - 6
    doc, _ = reduce(doc, [c.Jailed(law_id=other, place_id=place, until=row["minute"] + 4, went_quietly=True, hours=1)])
    if dead:  # the court can't sit any more
        _sim(doc)["world_model"]["npcs"][row["judge_id"]]["dead"] = True
    changes, lines = law_tick(_sim(doc), before=row["minute"] - 6, after=row["minute"] + 4)
    after = _sim(reduce(doc, changes)[0])
    assert len([change for change in changes if isinstance(change, c.HearingMoved)]) == (0 if dead else 1)
    assert not cells.held(after)
    assert len([line for line in lines if "put off" in line]) == (0 if dead else 1)
    assert bool(court.hearing(after)) is not dead
