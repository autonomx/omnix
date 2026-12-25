"""A festival's contest (docs/rpg/design/leisure.md, section 2.6; scenarios 11 to 16 and 19)."""
from __future__ import annotations

import copy
import json
from collections import Counter
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import leisure_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules import contests as K
from app.apps.rpg.rules import leisure, leisure_claims, routines
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.word import deeds as word_deeds
from app.apps.rpg.foundation.state import word_book as word_state
from app.apps.rpg.session.turn import plan_action
from app.apps.rpg.session.turn.run import TurnRequest, run_world_tick_turn
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.cut_short import expected_within
from tests.unit.rpg.crafts_world import balanced
from tests.unit.rpg.leisure_world import FAIR, HORN, MEDAL, MORNING, NOON, at, fair_city, moved

RICH = 40


def _sim(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["simulation_state"]


def _contest(doc: dict[str, Any]) -> K.Contest:
    contest = K.here(_sim(doc))
    assert contest is not None
    return contest


def _done(doc: dict[str, Any], played: leisure.Played) -> tuple[dict[str, Any], leisure.Played]:
    """The document after an act, its clock moved on as the turn would."""
    assert not played.refused, played.lines
    after, _ = reduce(doc, played.changes)
    after["simulation_state"]["environment"]["absolute_minutes"] = leisure.now(_sim(doc)) + played.minutes
    return after, played


def _entered(minute: int = NOON + 5, **about: Any) -> dict[str, Any]:
    about.setdefault("copper", RICH)
    doc = fair_city(**about)
    return at(_done(doc, K.enter(_sim(doc)))[0], minute)


def _one(played: leisure.Played, kind: type) -> Any:
    [found] = [change for change in played.changes if isinstance(change, kind)]
    return found


def _rigged(monkeypatch: pytest.MonkeyPatch, *, hero: int, others: int = 10) -> None:
    """The hero throws ``hero`` in every bout. Of two others the first by name goes on."""
    monkeypatch.setattr(K, "_die", lambda _s, _c, _t, who, again: hero if who == K.HERO else others - (0 if again else int(who[-1])))
    monkeypatch.setattr(leisure, "lead", lambda *_: leisure.Edge(0, ""))


def _cash(doc: dict[str, Any]) -> int:
    return leisure.cash_of(_sim(doc), K._account(_sim(doc), _contest(doc)))


# -- who takes part, and what is played (11, 12) -------------------------------------------------------------------------

@pytest.mark.parametrize("living,size", [(9, 8), (7, 8), (6, 4), (3, 4)])
def test_a_contest_is_of_eight_or_four_with_every_bout_once_and_one_winner(living: int, size: int) -> None:
    doc = _entered(count=living)
    result = _one(K.take_part(_sim(doc)), c.ContestResolved)
    assert len(result.entrants) == size == len(set(result.entrants)) and K.HERO in result.entrants
    assert Counter(bout.round for bout in result.bouts) == ({1: 4, 2: 2, 3: 1} if size == 8 else {1: 2, 2: 1})
    lost = [K.loser_of(bout) for bout in result.bouts]
    assert sorted([*lost, result.winner]) == sorted(result.entrants)  # everybody but one is beaten once
    assert result.second == K.loser_of(result.bouts[-1])


def test_too_few_people_are_no_contest() -> None:
    doc = fair_city(2)
    simulation = _sim(doc)
    assert K.announced(simulation) is None and K.cards(simulation) == [] and K.told(simulation) == []
    assert K.morning(simulation, leisure.today(simulation)) == "" and K.to_come(simulation) == ""
    assert K.enter(simulation).refused


def test_those_drawn_are_the_same_however_often_and_the_next_steps_in_for_one_who_dies() -> None:
    doc = fair_city(10)
    drawn = K.drawn(_sim(doc), _contest(doc))
    assert len(drawn) == 8 and drawn == K.drawn(_sim(at(doc, MORNING + 90)), _contest(doc))
    del _sim(doc)["world_model"]["npcs"][drawn[2]]
    again = K.drawn(_sim(doc), _contest(doc))
    assert again[:7] == [who for who in drawn if who != drawn[2]] and len(again) == 8 and again[7] not in drawn


def test_those_drawn_stand_at_the_fair_from_noon_and_go_back_after_it() -> None:
    doc = _entered()
    simulation = _sim(doc)
    drawn, day = K.others(simulation, _contest(doc), with_hero=True), leisure.today(simulation) * 1440

    def held(document: dict[str, Any], minute: int) -> list[str]:
        where = routines.whereabouts(_sim(document), day + minute)
        return sorted(who for who, place in where.items() if place.activity == K.ACTIVITY and place.location_id == FAIR)

    assert held(doc, NOON) == held(doc, NOON + 59) == sorted(drawn)
    assert held(doc, NOON - 1) == held(doc, NOON + 60) == []
    late = at(copy.deepcopy(doc), NOON + 20)
    decided, _ = _done(late, K.take_part(_sim(late)))
    assert leisure.now(_sim(decided)) % 1440 == NOON + 80
    assert held(decided, NOON + 79) == sorted(drawn) and held(decided, NOON + 80) == []


def test_too_few_by_noon_calls_it_off_and_the_fee_goes_back() -> None:
    doc = _entered(NOON - 15, count=3)
    purse, box = leisure.purse_of(_sim(doc)), _cash(doc)
    for who in K.drawn(_sim(doc), _contest(doc))[:2]:
        del _sim(doc)["world_model"]["npcs"][who]
    after, played = _done(doc, K.take_part(_sim(doc)))
    result = _one(played, c.ContestResolved)
    assert result.cancelled and result.paid == 1 and not result.bouts and "called off" in played.lines[0]
    assert leisure.purse_of(_sim(after)) == purse + 1 and _cash(after) == box - 1
    balanced(after)
    simulation = _sim(after)
    assert K.held_at(simulation, leisure.today(simulation) * 1440 + NOON) == {}
    assert not K.window_open(simulation, leisure.now(simulation)) and K.expected_at(simulation, leisure.now(simulation)) is None


def _shut(doc: dict[str, Any], minute: int) -> dict[str, Any]:
    """The fair's place burned out of use since the hero entered."""
    after, _ = reduce(doc, [c.PlaceConditionChanged(place_id=FAIR, condition="shut", cause="author",
                                                    day=leisure.today(_sim(doc)))])
    return at(after, minute)


@pytest.mark.parametrize("minute,place", [(MORNING + 60, FAIR), (NOON + 5, HORN), (NOON + 90, HORN)])
def test_a_place_that_shuts_calls_it_off_and_the_fee_goes_back(minute: int, place: str) -> None:
    from app.apps.rpg.edge.api.payloads.contest_view import contest_view

    doc = moved(_shut(_entered(MORNING), minute), place)
    simulation, now = _sim(doc), leisure.now(_sim(doc))
    assert K.expected_at(simulation, now) is None and not K.window_open(simulation, now)
    assert K.held_at(simulation, leisure.today(simulation) * 1440 + NOON) == {}
    shown = contest_view(doc)
    assert shown["said"].startswith("Called off") and [one["label"] for one in shown["actions"]] == ["Get your fee back"]
    assert K.told(simulation)[0].endswith("is called off.") and K.to_come(simulation) == ""
    assert K.enter(simulation).refused and K.watch(simulation).refused
    purse, box = leisure.purse_of(simulation), _cash(doc)
    after, played = _done(doc, K.take_part(simulation))
    fee = _one(played, c.ContestResolved).paid
    assert fee > 0 and "can't be used" in played.lines[0]
    assert leisure.purse_of(_sim(after)) == purse + fee and _cash(after) == box - fee
    balanced(after)
    assert K.cards(_sim(after)) == [] and K.take_part(_sim(after)).refused  # once
    assert K.told(_sim(after))[0].endswith("is called off.") and K.to_come(_sim(after)) == ""


def test_a_place_that_shuts_holds_no_time() -> None:
    free = _away(at(fair_city(copper=RICH), NOON + 10), 24)
    assert _away(_shut(_entered(MORNING), NOON + 10), 24) == free > 0


# -- coin (11, 15, 16) ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("pay_k", [250, 2400])
@pytest.mark.parametrize("living,size", [(9, 8), (3, 4)])
def test_the_winner_gets_more_than_the_second_and_neither_more_than_there_is(
        monkeypatch: pytest.MonkeyPatch, pay_k: int, living: int, size: int) -> None:
    from app.apps.rpg.rules.economy import livelihood

    monkeypatch.setattr(livelihood, "hourly_k", lambda *_: pay_k)
    doc = fair_city(living, copper=RICH)
    asked = K.terms(_sim(doc), _contest(doc))
    assert asked.fee >= 1 and asked.first > asked.second >= 0
    assert asked.first + asked.second <= asked.fee * size
    assert asked.first - asked.fee <= leisure.day_limit(_sim(doc), _contest(doc).market)


@pytest.mark.parametrize("throws,place", [(20, "first"), (1, "")])
def test_the_fee_and_the_prize_balance(monkeypatch: pytest.MonkeyPatch, throws: int, place: str) -> None:
    _rigged(monkeypatch, hero=throws)
    doc = fair_city(copper=RICH)
    before, asked = leisure.purse_of(_sim(doc)), K.terms(_sim(doc), _contest(doc))
    entered, _ = _done(doc, K.enter(_sim(doc)))
    assert leisure.purse_of(_sim(entered)) == before - asked.fee
    after, played = _done(at(entered, NOON), K.take_part(_sim(at(entered, NOON))))
    won = asked.first if place else 0
    assert leisure.purse_of(_sim(after)) == before - asked.fee + won
    assert B.net(leisure.part(_sim(after)), _contest(after).market, leisure.today(_sim(after))) == won - asked.fee
    balanced(after)
    assert played.lines[-1].startswith("You win the archery" if place else "You are out.")
    assert len(played.rolls) == (3 if place else 1)  # one row of dice for each bout of the hero's


def test_a_prize_the_households_no_longer_have_is_paid_as_far_as_it_goes(monkeypatch: pytest.MonkeyPatch) -> None:
    _rigged(monkeypatch, hero=20)
    doc = _entered()
    monkeypatch.setattr(leisure, "cash_of", lambda *_: 2)
    played = K.take_part(_sim(doc))
    assert _one(played, c.PurseChanged).delta_copper == 2 and _one(played, c.ContestResolved).short
    assert "less than was promised" in played.lines[-1]


def test_the_authors_prize_is_given_once(monkeypatch: pytest.MonkeyPatch) -> None:
    _rigged(monkeypatch, hero=20)
    doc = _entered(prize=MEDAL)
    next(row for row in _sim(doc)["world_model"]["items"] if row["id"] == MEDAL)["gear"]["unique"] = True
    after, played = _done(doc, K.take_part(_sim(doc)))
    assert _one(played, c.ContestResolved).thing == MEDAL and "the ribbon bow" in played.lines[-1].casefold()
    assert _contest(after).prize == ""  # made once: the next fair has none of it
    with pytest.raises(ChangeRejected):
        reduce(after, [_one(played, c.ContestResolved)])


def test_what_a_contest_pays_closes_the_table_for_coin(monkeypatch: pytest.MonkeyPatch) -> None:
    _rigged(monkeypatch, hero=20)
    doc = _entered()
    after, _ = _done(doc, K.take_part(_sim(doc)))
    simulation = _sim(after)
    market = _contest(after).market
    assert B.net(leisure.part(simulation), market, leisure.today(simulation)) >= leisure.day_limit(simulation, market)
    after = moved(after, HORN)
    [who, *_] = K.drawn(_sim(after), _contest(after))
    assert leisure.most(_sim(after), who)[0] == 0


def test_without_coin_wagers_only_what_was_owed_is_paid(monkeypatch: pytest.MonkeyPatch) -> None:
    _rigged(monkeypatch, hero=20)
    off = fair_city(prize=MEDAL, copper=RICH)
    _sim(off).setdefault("settings", {})
    late = _entered(prize=MEDAL)
    from app.apps.rpg.rules import settings

    monkeypatch.setattr(settings, "coin_wagers", lambda _s: False)
    assert K.terms(_sim(off), _contest(off)) == (0, 0, 0)
    after, _ = _done(off, K.enter(_sim(off)))
    played = K.take_part(_sim(at(after, NOON)))
    assert not [change for change in played.changes if isinstance(change, c.PurseChanged)]
    assert _one(played, c.ContestResolved).thing == MEDAL
    paid = K.take_part(_sim(late))  # entered before it was turned off: played for its prizes
    assert _one(paid, c.PurseChanged).delta_copper == K.terms(_sim(late), _contest(late)).first > 0


# -- when (13) -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("minute,waits", [(11 * 60 + 43, 10), (11 * 60 + 55, 10), (10 * 60, 120)])
def test_a_wait_stops_for_a_contest_entered(minute: int, waits: int) -> None:
    doc = _entered(minute)
    assert expected_within(doc, 240) == waits
    assert K.stage_of(_sim(at(doc, minute + waits)), _contest(doc)) == "open"
    assert expected_within(at(fair_city(copper=RICH), minute), 240) == 0  # who hasn't entered waits as ever


def _away(doc: dict[str, Any], hours: int) -> int:
    result = run_world_tick_turn(doc, request=TurnRequest(kind="world_tick", session_id="s:fair",
                                                          action={"elapsed_seconds": hours * 3600}))
    return leisure.now(_sim(result["session"])) - leisure.now(_sim(doc))


def test_time_away_does_not_pass_a_contest_entered() -> None:
    before = _entered(11 * 60 + 5)
    passed = _away(before, 24)
    assert 0 < passed and K.stage_of(_sim(at(before, 11 * 60 + 5 + passed)), _contest(before)) in {"entered", "open"}
    assert _away(_entered(NOON + 10), 24) == 0


def test_who_came_too_late_has_lost_the_place_and_the_fee() -> None:
    doc = _entered(NOON + 31)
    played = K.take_part(_sim(doc))
    assert played.refused and "forfeited, and the fee with it" in played.lines[0]
    assert K.cards(_sim(doc)) == [] and not K.window_open(_sim(doc), leisure.now(_sim(doc)))


def test_who_has_not_entered_by_noon_can_watch() -> None:
    doc = fair_city(minute=NOON + 5, copper=RICH)
    assert K.enter(_sim(doc)).refused and K.take_part(_sim(doc)).refused
    assert [card["play"] for card in K.cards(_sim(doc))] == ["watch"]
    after, played = _done(doc, K.watch(_sim(doc)))
    result = _one(played, c.ContestResolved)
    assert K.HERO not in result.entrants and len(result.entrants) == 8 and result.paid == 0 and not played.rolls
    assert leisure.name_of(_sim(after), result.winner) in played.lines[-1]
    assert K.stage_of(_sim(after), _contest(after)) == "decided" and K.watch(_sim(after)).refused


def test_the_contest_is_entered_at_the_fair() -> None:
    doc = at(moved(fair_city(copper=RICH), HORN), MORNING)
    assert K.cards(_sim(doc)) == []
    refused = K.enter(_sim(doc))
    assert refused.refused and "at noon" in refused.lines[0]
    wrong = K.enter(_sim(fair_city(copper=RICH)), "bones")
    assert wrong.refused and "archery" in wrong.lines[0]


def test_an_entry_needs_the_fee() -> None:
    doc = fair_city()
    had = leisure.purse_of(_sim(doc))
    if had:
        doc, _ = reduce(doc, [c.PurseChanged(delta_copper=-had, reason="for the test", counterparty="mint:found")])
    assert "haven't got it" in K.enter(_sim(doc)).lines[0]


# -- the record (14) -----------------------------------------------------------------------------------------------------

def test_saved_and_loaded_it_goes_the_same_way() -> None:
    doc = _entered()
    loaded = json.loads(json.dumps(doc))
    assert K.take_part(_sim(doc)) == K.take_part(_sim(loaded))


def test_a_contest_is_decided_once() -> None:
    doc = _entered()
    after, played = _done(doc, K.take_part(_sim(doc)))
    assert K.take_part(_sim(after)).refused
    with pytest.raises(ChangeRejected):
        reduce(after, [_one(played, c.ContestResolved)])


# -- the turn, and what is said of it (19) -------------------------------------------------------------------------------

def _turn(doc: dict[str, Any], play: str) -> Any:
    return resolve_turn(plan_action(IntentCandidate(family="game", confidence=1.0, slots=ReadingSlots(play=play))), doc, "I play")


def test_a_contest_in_the_turn_takes_until_one() -> None:
    doc = _entered(NOON - 10)
    done = _turn(doc, "take_part")
    assert not done.refused and done.minutes == 70 and done.rolls
    [passed] = [change for change in done.changes if isinstance(change, c.TimeAdvanced)]
    assert passed.minutes == 70


def test_word_of_a_contest_won_stays_in_the_settlement(monkeypatch: pytest.MonkeyPatch) -> None:
    _rigged(monkeypatch, hero=20)
    doc = _entered()
    after, played = _done(doc, K.take_part(_sim(doc)))
    crowd = [f"npc:t:{one}" for one in range(9)]
    made, _ = word_deeds.deeds(_sim(after), played.changes, seen={
        "place": FAIR, "day": leisure.today(_sim(after)), "minute": leisure.now(_sim(after)), "awake": crowd})
    told, _ = reduce(after, made)
    word_id = f"won:{_contest(after).id}"
    simulation = _sim(told)
    word = word_state.word(simulation, word_id)
    assert (word["act"], word["contest"], word["settlement"]) == ("won_contest", "the archery", FAIR)
    [sent] = word_state.transmissions(word)
    assert sent["weight"] == 1 and list(sent["reach"]) == [FAIR]


def test_the_party_remembers_it(monkeypatch: pytest.MonkeyPatch) -> None:
    _rigged(monkeypatch, hero=20)
    monkeypatch.setattr(routines, "companions", lambda _s: ["npc:t:8"])
    doc = _entered(count=10)
    [memory] = [change for change in K.take_part(_sim(doc)).changes if isinstance(change, c.MemoryNoted)]
    assert memory.text == "The hero won the archery while I watched."


def test_no_winner_is_known_of_a_contest_the_hero_had_no_part_in() -> None:
    doc = fair_city(minute=NOON - 60)
    assert "at noon" in K.told(_sim(doc))[0] and K.to_come(_sim(doc)) == ", with the archery at noon"
    assert "The archery is at noon" in K.morning(_sim(doc), leisure.today(_sim(doc)))
    [line] = K.told(_sim(at(doc, 14 * 60)))
    assert "isn't known" in line and K.to_come(_sim(doc)) == ""
    assert K.record_of(_sim(doc), _contest(doc).id) == {}


@pytest.mark.parametrize("throws,claim,refused", [
    (20, "You win the archery and the crowd roars.", False), (1, "You win the archery and the crowd roars.", True),
    (20, "You lost the contest.", True), (1, "You lost the contest.", False)])
def test_the_narrator_says_who_won(monkeypatch: pytest.MonkeyPatch, throws: int, claim: str, refused: bool) -> None:
    _rigged(monkeypatch, hero=throws)
    doc = _entered()
    told = K.take_part(_sim(doc)).lines
    assert bool(leisure_claims.claimed(claim, leisure_claims.facts(_sim(doc)), told)) is refused


def test_the_strip_shows_the_contest_as_it_stands(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.edge.api.payloads.contest_view import contest_view, with_contest

    _rigged(monkeypatch, hero=20)
    strip = {"shown": False, "threads": []}
    assert with_contest(strip, fair_city(2)) == strip
    offered = contest_view(fair_city(prize=MEDAL, copper=RICH))
    assert offered["stage"] == "enter" and offered["fee"] and "ribbon bow" in offered["first_prize"].casefold()
    assert [one["card"]["slots"]["play"] for one in offered["actions"]] == ["enter"]
    away = contest_view(moved(_entered(MORNING + 60), HORN))
    assert away["said"] == "You are entered: noon." and not away["actions"]
    doc = _entered()
    shown = contest_view(_done(doc, K.take_part(_sim(doc)))[0])
    assert [row["name"] for row in shown["rounds"]] == ["Round 1", "Round 2", "Final"]
    assert shown["rounds"][-1]["bouts"][0]["winner"] == "You" and shown["rounds"][-1]["bouts"][0]["score"].startswith("20 to")
