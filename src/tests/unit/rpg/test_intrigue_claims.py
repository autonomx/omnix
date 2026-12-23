"""A claim made to one person (stealth-and-intrigue.md, section 6)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import law as L, trespass
from app.apps.rpg.rules.dialogue.asks import ask_consequences
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.intrigue import claims, doors
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from .test_crime_places import HILDE, HOME, ORIK, SMITHY, SQUARE, _at, _of, _sim
from .test_intrigue_doors import dressed, go

WON = claims.WON


def say(doc: dict[str, Any], kind: str, npc: str = ORIK, line: str = "Hilde sent me", **slots: Any):
    result = resolve_turn(PlannedAction(mechanic="check", target_id=npc, reason="deceive",
                                        slots=ReadingSlots(claim=kind, **slots)), doc, line)
    return result, reduce(doc, result.changes)[0]


def _tried(doc: dict[str, Any], kind: str, wanted, npc: str = ORIK, **slots: Any):
    """The first day whose roll came to one of ``wanted``: the roll is seeded by the turn's count."""
    for turn in range(1, 200):
        now = reduce(doc, [c.TurnCounted(turn_count=turn)])[0]
        result, after = say(now, kind, npc, **slots)
        rolled = _of(result.changes, c.CheckResolved)
        if rolled and rolled[0].band in wanted:
            return result, after
    raise AssertionError(f"no {wanted} in 200 turns")


def _outside() -> dict[str, Any]:
    """Orik beside the hero at the square, by day; his house is a road away."""
    return _at(SQUARE, 10, (ORIK,))


def _inside() -> dict[str, Any]:
    """The hero in Orik's house of an evening, walked into openly, with Orik there and minded to report it."""
    doc = _at(SQUARE, 20)
    _, after = go(doc, HOME, entering="open")
    return after


def test_what_a_claim_to_belong_is_worth() -> None:
    use = claims.use(_sim(_outside()), ORIK, claims.BELONG)
    assert use is not None and (use.about, use.difficulty, use.inside) == (HOME, 16, False)
    dress = dressed(SQUARE, 10, home=False)
    assert claims.use(_sim(dress), ORIK, claims.BELONG).difficulty == 10
    assert claims.use(_sim(_outside()), "npc:aldric", claims.BELONG) is None  # he keeps no door
    assert claims.use(_sim(_at(SMITHY, 10, (HILDE,))), HILDE, claims.BELONG) is None  # a shop in its hours


def test_believed_the_door_is_open_once_and_for_two_hours() -> None:
    result, after = _tried(_outside(), claims.BELONG, WON)
    assert any("this once" in line for line in result.lines)
    now = L.now(_sim(after))
    assert claims.vouched(_sim(after), HOME) == ORIK and doors.counts(_sim(after), HOME)
    assert not claims.vouched(_sim(after), HOME, minute=now + 121)
    assert not claims.vouched(_sim(after), SMITHY)


def test_the_believer_lets_them_in_and_the_visit_is_an_impersonation_that_uses_it_up() -> None:
    doc = _outside()
    row = next(one for one in _sim(doc)["world_model"]["routines"] if one["npc_id"] == ORIK)
    row["schedule"] = [{"from_hour": 0, "to_hour": 6, "location_id": HOME, "activity": "asleep", "state": "asleep"},
                       {"from_hour": 6, "to_hour": 24, "location_id": HOME, "activity": "home", "state": "awake"}]
    _, after = _tried(_outside(), claims.BELONG, WON)
    _sim(after)["world_model"]["routines"] = _sim(doc)["world_model"]["routines"]
    went, inside = go(after)
    assert _sim(inside)["location_id"] == HOME, went.lines
    assert trespass.visit(_sim(inside))["manner"] == "guised" and trespass.visit(_sim(inside))["claim"] == ORIK
    assert _of(went.changes, c.ActCommitted)[0].kind == "impersonation"
    assert not claims.vouched(_sim(inside), HOME)


def test_on_a_bare_face_a_keeper_who_knows_the_hero_is_not_taken_in_by_anothers_belief() -> None:
    doc = _outside()
    assert claims.takes_it_so(_sim(doc), HILDE, ORIK).seen == B.FOOLED
    met, _ = reduce(doc, [c.RegardChanged(npc_id=HILDE, delta=30, reason="helped")])
    known = claims.takes_it_so(_sim(met), HILDE, ORIK)
    assert known.seen == B.KNOWS
    assert claims.takes_it_so(_sim(met), ORIK, ORIK).seen == B.FOOLED


def test_inside_uninvited_the_visit_is_put_right_with_them() -> None:
    doc = _inside()
    assert trespass.visit(_sim(doc))["manner"] == "open"
    result, after = _tried(doc, claims.BELONG, WON)
    visit = trespass.visit(_sim(after))
    assert (visit["manner"], visit["claim"]) == ("guised", ORIK)
    act = L.state(_sim(after))["acts"][visit["act_id"]]
    assert all(row.get("done") for row in act.get("decisions", []) if row["npc_id"] == ORIK)


def test_a_failure_makes_them_wary_and_no_second_story_is_heard_that_day() -> None:
    result, after = _tried(_outside(), claims.BELONG, {"failure"})
    assert claims.doubted(_sim(after), ORIK)
    again, _ = say(after, claims.BELONG)
    assert not _of(again.changes, c.CheckResolved) and any("wary" in line for line in again.lines)
    _sim(after)["environment"]["absolute_minutes"] += 1440
    assert not claims.doubted(_sim(after), ORIK)


def test_one_who_knows_the_hero_under_the_coat_believes_nothing() -> None:
    doc = reduce(dressed(SQUARE, 10, home=False, knows=(ORIK,)), [
        c.PresenceChanged(location_id=SQUARE, present_npc_ids=(ORIK,))])[0]
    result, _ = say(doc, claims.BELONG)
    assert not _of(result.changes, c.CheckResolved)
    assert any("knows you under it" in line for line in result.lines)


def _errand() -> dict[str, Any]:
    """Orik works for Hilde, and keeps something back until he trusts whoever asks."""
    doc = _outside()
    world = _sim(doc)["world_model"]
    world["groups"]["group:forge"] = {"name": "The Forge", "leader": HILDE}
    world["npcs"][ORIK]["group_id"] = "group:forge"
    world["knowledge"] = [{"npc_id": ORIK, "facts": [
        {"fact_id": "fact:ore", "text": "The ore comes from the old mine.", "topics": ["ore"],
         "shares": "when_trusted", "trust_needed": 60}]}]
    return doc


def test_who_they_answer_to_goes_by_name_or_by_what_they_are() -> None:
    sim = _sim(_errand())
    assert HILDE in claims.answers_to(sim, ORIK)
    assert claims.named(sim, ORIK, "Hilde") == claims.named(sim, ORIK, "the leader") == HILDE
    assert claims.named(sim, ORIK, "Aldric") == claims.named(sim, ORIK, "the") == ""


def test_i_come_from_somebody_they_do_not_answer_to_is_only_talk() -> None:
    assert claims.use(_sim(_errand()), ORIK, claims.SENT_BY, name="Aldric", topics=("fact:ore",)) is None


@pytest.mark.parametrize("wanted,told", [(WON, True), ({"failure"}, False)])
def test_sent_by_somebody_they_answer_to_they_tell_what_they_keep_for_people_they_trust(wanted, told) -> None:
    doc = _errand()
    use = claims.use(_sim(doc), ORIK, claims.SENT_BY, name="Hilde", topics=("fact:ore",))
    assert use is not None and use.difficulty == 16
    result, after = _tried(doc, claims.SENT_BY, wanted, claim_name="Hilde", topics=("fact:ore",))
    made, said = ask_consequences(_sim(after), result.changes, revision=5)
    kinds = [type(change).__name__ for change in made]
    assert ("AskMet" in kinds) is told, (kinds, said)
    if not told:
        assert not kinds


@pytest.fixture
def seen_theft() -> dict[str, Any]:
    """Orik, not wary, means to report the hero's trespass when he can."""
    from app.apps.rpg.foundation.state import law_book as LB

    doc = _inside()
    acts = L.state(_sim(doc))[LB.ACTS]
    act = next(iter(acts.values()))
    act["decisions"] = [{"npc_id": ORIK, "decision": "report_later", "due": L.now(_sim(doc)) + 60, "done": False}]
    return doc


def test_it_was_not_me_puts_a_report_off_by_a_day_and_only_once(seen_theft) -> None:
    from app.apps.rpg.foundation.state import law_book as LB

    result, after = _tried(seen_theft, claims.NOT_ME, WON)
    delayed = _of(result.changes, c.DecisionDelayed)
    assert len(delayed) == 1 and delayed[0].minutes == 1440
    before = next(iter(L.state(_sim(seen_theft))[LB.ACTS].values()))["decisions"][0]["due"]
    row = next(iter(L.state(_sim(after))[LB.ACTS].values()))["decisions"][0]
    assert row["due"] == before + 1440 and row["put_off"]
    assert claims.use(_sim(after), ORIK, claims.NOT_ME) is None


def test_a_sender_the_line_does_not_name_is_no_claim() -> None:
    result, _ = say(_errand(), claims.SENT_BY, line="I was sent", claim_name="Hilde", topics=("fact:ore",))
    assert not _of(result.changes, c.CheckResolved)


@pytest.mark.parametrize("row,family,claim", [
    ({"family": "check", "check": "deceive"}, "check", "belong"),
    ({"family": "talk"}, "check", "belong"),  # a claim read as talk is tested all the same
    ({"family": "talk", "asks": True}, "talk", ""),
    ({"family": "check", "check": "persuade"}, "check", ""),
])
def test_a_reading_with_a_claim_is_a_lie_told_to_a_person(row, family, claim) -> None:
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.scene import scene_view

    read = valid_readings([{**row, "target_id": ORIK, "confidence": 1.0, "slots": {"claim": "belong"}}],
                          scene_view(_sim(_outside())))
    assert (read[0].family, read[0].slots.claim) == (family, claim)


def test_a_claim_with_no_use_is_only_talk() -> None:
    result, _ = say(_at(SQUARE, 10, ("npc:aldric",)), claims.BELONG, "npc:aldric")
    assert not _of(result.changes, c.CheckResolved)
