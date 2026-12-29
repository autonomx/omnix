"""Games for nothing and for coin (docs/rpg/design/leisure.md, scenarios 1 to 9 and 18)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import leisure_book as B
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules import leisure
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn import plan_action
from app.apps.rpg.session.turn.intent import valid_readings
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.scene import scene_view
from tests.unit.rpg.crafts_world import balanced
from tests.unit.rpg.leisure_world import ARM, BOW, CARDS, DICE, HORN, ORIK, TOVA, at, gaming_city

WIN, LOSE, TIE = {"hero": 12, "other": 2}, {"hero": 2, "other": 12}, {"hero": 7, "other": 7}


def _sim(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["simulation_state"]


def _rigged(monkeypatch: pytest.MonkeyPatch, *turns: dict[str, int]) -> None:
    """Every throw is what it says here, round by round, the last for all that follow; the hero has no lead."""
    monkeypatch.setattr(leisure, "_throw", lambda _s, _k, _g, turn, side: turns[min(turn, len(turns) - 1)][side])
    monkeypatch.setattr(leisure, "lead", lambda *_: leisure.Edge(0, ""))


def _sit(doc: dict[str, Any], who: str = ORIK, *, game: str = "bones", money: str = "") -> tuple[dict, leisure.Played]:
    done = leisure.play(_sim(doc), who, game_words=game, money=money)
    assert not done.refused, done.lines
    after, _ = reduce(doc, done.changes)
    return at(after, leisure.now(_sim(doc)) % 1440 + done.minutes), done


def _coin(doc: dict[str, Any], amount: int) -> str:
    return leisure.said(_sim(doc), amount)


def _cash(doc: dict[str, Any], who: str = ORIK) -> int:
    return leisure.cash_of(_sim(doc), leisure.account_of(_sim(doc), who))


def _net(doc: dict[str, Any]) -> int:
    simulation = _sim(doc)
    return B.net(leisure.part(simulation), leisure.market_here(simulation), leisure.today(simulation))


def _brings(doc: dict[str, Any], who: str, had: int, left: int) -> None:
    _sim(doc).setdefault("leisure", {}).setdefault("purses", {})[who] = {
        "day": leisure.today(_sim(doc)), "had": had, "left": left}


@pytest.mark.parametrize("thrown,sign,result", [(WIN, 1, "won"), (LOSE, -1, "lost")])
def test_a_sitting_for_coin_moves_the_same_sum_both_ways(monkeypatch, thrown, sign, result) -> None:
    _rigged(monkeypatch, thrown)
    doc = gaming_city(copper=500)
    _brings(doc, ORIK, 6, 4)
    after, done = _sit(doc, money=_coin(doc, 2))
    assert done.minutes == 60 and next(one for one in done.changes if one.type == "game_played").result == result
    assert leisure.purse_of(_sim(after)) == leisure.purse_of(_sim(doc)) + 2 * sign
    assert _cash(after) == _cash(doc) - 2 * sign
    assert balanced(after) and _net(after) == 2 * sign


@pytest.mark.parametrize("game,turns,counted", [
    ("bones", (TIE,), 1), ("crowns", (WIN, LOSE, TIE), 3), ("arm-wrestling", (TIE,), 3)])
def test_a_tie_moves_no_coin_and_counts(monkeypatch, game, turns, counted) -> None:
    _rigged(monkeypatch, *turns)
    doc = gaming_city(copper=500)
    _brings(doc, ORIK, 6, 6)
    after, done = _sit(doc, game=game, money=_coin(doc, 2))
    played = next(one for one in done.changes if one.type == "game_played")
    assert played.result == "tie" and len(played.rolls) == counted
    assert not any(one.type == "purse_changed" for one in done.changes)
    assert _sim(after)["leisure"]["sittings"][ORIK]["count"] == 1 and _net(after) == 0


def test_two_rounds_won_end_the_game(monkeypatch) -> None:
    _rigged(monkeypatch, WIN)
    _, done = _sit(gaming_city(), game="crowns")
    assert len(done.rolls) == 2 and "You win." in done.lines[-1]
    assert all(row["contested"] for row in done.rolls)


def test_a_stake_too_high_is_refused_with_the_most() -> None:
    doc = gaming_city(copper=500)
    _brings(doc, ORIK, 6, 6)
    top = leisure.highest_stake(_sim(doc), leisure.market_here(_sim(doc)))
    done = leisure.play(_sim(doc), ORIK, game_words="bones", money=_coin(doc, top + 1))
    assert done.refused and not done.changes and not done.minutes
    assert _coin(doc, top) in done.lines[0] and "more than that a game" in done.lines[0]
    assert [ask["money"] for ask in done.asks] == [_coin(doc, top), ""]


def test_ahead_by_the_limit_there_is_no_more_coin_here_today() -> None:
    doc = gaming_city(copper=500)
    simulation = _sim(doc)
    market, day = leisure.market_here(simulation), leisure.today(simulation)
    limit = leisure.day_limit(simulation, market)
    simulation["leisure"] = {"winnings": {market: {"day": day, "net": limit}}}
    _brings(doc, ORIK, 6, 6)
    assert leisure.most(simulation, ORIK) == (0, "You've had your luck out of us today.")
    done = leisure.play(simulation, ORIK, game_words="bones", money=_coin(doc, 1))
    assert done.refused and "for nothing" in done.lines[0]
    assert not leisure.play(simulation, ORIK, game_words="bones").refused
    # in another market, or on another day, there is coin again; and losing opens it here
    simulation["leisure"]["winnings"] = {"market:elsewhere": {"day": day, "net": limit}}
    assert leisure.most(simulation, ORIK).amount > 0
    simulation["leisure"]["winnings"] = {market: {"day": day - 1, "net": limit}}
    assert leisure.most(simulation, ORIK).amount > 0
    simulation["leisure"]["winnings"] = {market: {"day": day, "net": limit}}
    lost = c.GamePlayed(game="d", name="d", who=TOVA, market=market, day=day, minute=1, stake=1, result="lost",
                        brought=3)
    assert leisure.most(_sim(reduce(doc, [lost])[0]), ORIK).amount == 1


def test_the_hero_can_lose_all_they_carry_and_no_more(monkeypatch) -> None:
    _rigged(monkeypatch, LOSE)
    doc = gaming_city(copper=500)
    purse = leisure.purse_of(_sim(doc))
    doc = reduce(doc, [c.PurseChanged(delta_copper=3 - purse, reason="for the test", counterparty="mint:found")])[0]
    _brings(doc, ORIK, 6, 6)
    doc, _ = _sit(doc, money=_coin(doc, 2))
    assert leisure.most(_sim(doc), ORIK) == (1, "It is all the coin you have.")
    doc, _ = _sit(doc, money=_coin(doc, 1))
    assert leisure.purse_of(_sim(doc)) == 0
    assert leisure.most(_sim(doc), ORIK) == (0, "You have no coin.")


def test_who_brought_nothing_has_nothing_all_day() -> None:
    doc = gaming_city(copper=500)
    day = leisure.today(_sim(doc))
    told = c.GamePlayed(game="d", name="d", who=ORIK, market=leisure.market_here(_sim(doc)), day=day, minute=1, stake=0,
                        result="won", brought=0)
    assert _sim(reduce(doc, [told])[0])["leisure"]["purses"][ORIK] == {"day": day, "had": 0, "left": 0}
    unasked = told.model_copy(update={"brought": None})  # a game for nothing: nobody turned out their purse
    assert ORIK not in _sim(reduce(doc, [unasked])[0])["leisure"].get("purses", {})


def test_who_plays_for_nothing_alone(monkeypatch) -> None:
    doc = gaming_city(copper=500)
    simulation = _sim(doc)
    _brings(doc, ORIK, 4, 0)
    assert leisure.most(simulation, ORIK) == (0, "Orik has nothing left to lose today.")
    _brings(doc, ORIK, 4, 1)
    done = leisure.play(simulation, ORIK, game_words="bones", money=_coin(doc, 2))
    assert done.refused and _coin(doc, 1) in done.lines[0] and "left to lose" in done.lines[0]
    simulation["world_model"]["npcs"][TOVA]["age_band"] = "child"
    assert "too young" in leisure.most(simulation, TOVA).why
    assert not leisure.play(simulation, TOVA, game_words="bones").refused
    monkeypatch.setattr(leisure, "account_of", lambda *_: "")
    assert "no coin to play for" in leisure.most(simulation, ORIK).why
    monkeypatch.setattr(leisure, "account_of", lambda *_: "house:x")
    monkeypatch.setattr(leisure, "cash_of", lambda *_: 0)
    _brings(doc, ORIK, 4, 4)
    assert leisure.most(simulation, ORIK) == (0, "Orik's household has no coin.")


def test_coin_wagers_off_leaves_the_games() -> None:
    doc = gaming_city(copper=500)
    _sim(doc).setdefault("campaign_rules", {}).setdefault("settings", {})["coin_wagers"] = "off"
    assert leisure.most(_sim(doc), ORIK).amount == 0
    assert leisure.play(_sim(doc), ORIK, game_words="bones", money=_coin(doc, 1)).refused
    assert not leisure.play(_sim(doc), ORIK, game_words="bones").refused


def test_who_does_not_sit_down_and_why(monkeypatch) -> None:
    doc = gaming_city()
    simulation = _sim(doc)
    day = leisure.today(simulation)
    simulation["leisure"] = {"sittings": {ORIK: {"day": day, "count": 3, "cheated": False}}}
    assert "enough with you for one day" in leisure.not_with(simulation, ORIK)
    simulation["leisure"] = {"barred": {ORIK: day + 1}}
    assert "won't play with you" in leisure.not_with(simulation, ORIK)
    simulation["leisure"] = {"barred": {ORIK: day}}
    assert not leisure.not_with(simulation, ORIK)
    enemy = reduce(doc, [c.RegardChanged(npc_id=ORIK, name="Orik", delta=-30, reason="theft")])[0]
    assert "wants nothing to do with you" in leisure.not_with(_sim(enemy), ORIK)
    simulation["jobs"] = {TOVA: {"what": "barkeeper", "where": HORN, "hours": [10, 22]}}
    assert leisure.not_with(simulation, TOVA) == "Tova is at work now."
    monkeypatch.setattr(leisure, "stall_shut", lambda _sim, who, _day: who == TOVA)  # their creed's day of rest
    assert not leisure.not_with(simulation, TOVA)
    assert "isn't here" in leisure.not_with(simulation, "npc:brenna")


def test_a_fight_leaves_no_time_for_a_game() -> None:
    from app.apps.rpg.session.turn.planning import _NOT_IN_A_FIGHT

    assert "game" in _NOT_IN_A_FIGHT


def _won_two(monkeypatch, doc: dict[str, Any]) -> dict[str, Any]:
    _rigged(monkeypatch, WIN)
    _brings(doc, ORIK, 6, 6)
    return _sit(doc, money=_coin(doc, 2))[0]


def test_a_stake_given_back_at_once_and_only_once(monkeypatch) -> None:
    doc = _won_two(monkeypatch, gaming_city(copper=500))
    back = leisure.give_back(_sim(doc))
    assert not back.refused and back.minutes == 0
    after, _ = reduce(doc, back.changes)
    assert _net(after) == 0 and _sim(after)["leisure"]["purses"][ORIK]["left"] == 6 and balanced(after)
    # the evening gave 1 already, and a week gives 2 at the most
    assert [one.delta for one in back.changes if one.type == "regard_changed"] == [1]
    assert leisure.give_back(_sim(after)).refused
    late = at(doc, 15 * 60 + 10)
    assert leisure.give_back(_sim(late)).refused


def test_a_second_stake_given_back_that_week_gives_no_more_regard(monkeypatch) -> None:
    doc = _won_two(monkeypatch, gaming_city(copper=500))
    doc = reduce(doc, leisure.give_back(_sim(doc)).changes)[0]
    doc, again = _sit(doc, money=_coin(doc, 2))
    assert not any(one.type in {"regard_changed", "memory_noted"} for one in again.changes)
    back = leisure.give_back(_sim(doc))
    assert not back.refused and not any(one.type == "regard_changed" for one in back.changes)
    # eight days on there is a new week, and an evening is worth something again
    monkeypatch.setattr(leisure, "not_with", lambda *_: "")
    later = at(doc, 14 * 60, days=8)
    assert any(one.type == "regard_changed" for one in leisure.play(_sim(later), ORIK, game_words="bones").changes)


def test_a_stake_of_the_evening_comes_off_the_evenings_winnings(monkeypatch) -> None:
    monkeypatch.setattr(leisure, "not_with", lambda *_: "")
    doc = at(gaming_city(copper=500), 23 * 60 + 30)
    _rigged(monkeypatch, WIN)
    _brings(doc, ORIK, 6, 6)
    day, market = leisure.today(_sim(doc)), leisure.market_here(_sim(doc))
    done = leisure.play(_sim(doc), ORIK, game_words="bones", money=_coin(doc, 2))
    doc = at(reduce(doc, done.changes)[0], 30, days=1)
    after = reduce(doc, leisure.give_back(_sim(doc)).changes)[0]
    assert _sim(after)["leisure"]["winnings"] == {market: {"day": day, "net": 0}}


def test_the_reducer_takes_back_no_other_stake(monkeypatch) -> None:
    doc = _won_two(monkeypatch, gaming_city(copper=500))
    for wrong in (c.StakeReturned(who=TOVA, amount=2), c.StakeReturned(who=ORIK, amount=3)):
        with pytest.raises(ChangeRejected):
            reduce(doc, [wrong])


def test_the_same_sitting_asked_for_again_throws_the_same() -> None:
    doc = gaming_city()
    first, again = (leisure.play(_sim(doc), ORIK, game_words="crowns") for _ in range(2))
    assert first == again
    after, _ = _sit(doc, game="crowns")
    second = leisure.play(_sim(at(after, 14 * 60)), ORIK, game_words="crowns")
    assert [row["natural"] for row in second.rolls] != [row["natural"] for row in first.rolls]


def _weapon(doc: dict[str, Any], *words: str) -> dict[str, Any]:
    from app.apps.rpg.rules.combat.fighters import hero_of

    hero_of(_sim(doc))["skills"] = {"skill:t": {"name": "Arms", "role": "weapon", "level": 1, "words": list(words),
                                                "ranks": [{"rank": 1, "effects": [{"effect": "hit", "amount": 2}]}]}}
    return doc


def test_archery_asks_for_skill_with_a_bow() -> None:
    sword, bow = (_weapon(gaming_city(), *words) for words in (("sword", "blade"), ("bow", "arrow")))
    assert leisure.hero_side(_sim(sword), BOW)[1] == 0
    assert leisure.hero_side(_sim(bow), BOW)[1] == 2
    assert leisure.hero_side(_sim(bow), ARM)[1] == 0


def test_the_lead_is_never_more_than_three_and_says_why(monkeypatch) -> None:
    doc = gaming_city()
    monkeypatch.setattr(leisure, "hero_side", lambda *_: (5, 4))
    monkeypatch.setattr(leisure, "side_of", lambda *_: 0)
    edge = leisure.lead(_sim(doc), ORIK, BOW)
    assert edge.value == 3 and "skill with a bow" in edge.why
    monkeypatch.setattr(leisure, "hero_side", lambda *_: (-1, 0))
    monkeypatch.setattr(leisure, "side_of", lambda *_: 5)
    assert leisure.lead(_sim(doc), ORIK, CARDS) == (-3, "Orik is good at it, and your intelligence is no help")
    assert leisure.lead(_sim(doc), ORIK, DICE) == (0, "")


def test_a_world_without_games_has_dice() -> None:
    assert [row["name"] for row in leisure.games(_sim(gaming_city(games=[])))] == ["dice"]


def test_a_game_of_one_place_is_played_there_alone() -> None:
    doc = gaming_city(games=[DICE, {**CARDS, "places": ["location:t:elsewhere"]}])
    done = leisure.play(_sim(doc), ORIK, game_words="crowns")
    assert done.refused and "isn't played here" in done.lines[0]
    assert not leisure.play(_sim(doc), ORIK).refused  # the only one played here needs no naming


# --- the turn -------------------------------------------------------------------------------------------------------

def _row(target: str = "", **slots: Any) -> dict[str, Any]:
    return {"family": "game", "target_id": target, "confidence": 0.9, "slots": slots}


def _turn(doc: dict[str, Any], target: str = ORIK, **slots: Any):
    reading = IntentCandidate(family="game", target_id=target or None, target_kind="person" if target else None,
                              confidence=1.0, slots=ReadingSlots(**slots))
    return resolve_turn(plan_action(reading), doc, "I play")


def test_a_reading_of_a_game_is_aimed_at_a_person_only() -> None:
    doc = gaming_city()
    scene = scene_view(_sim(doc), doc.get("runtime_state") or {}, [])
    assert valid_readings([_row(ORIK, play="play")], scene)[0].target_id == ORIK
    assert valid_readings([_row(HORN, play="play")], scene)[0].target_id is None


def test_a_game_in_the_turn_takes_an_hour_and_a_refusal_none() -> None:
    doc = gaming_city(copper=500)
    asked = _turn(doc)
    assert asked.refused and asked.minutes == 0 and [card.action["slots"]["game"] for card in asked.choices] == [
        row["id"] for row in (DICE, CARDS, ARM, BOW)]
    whom = _turn(doc, "", game="bones")
    assert whom.refused and whom.lines == ["Whom do you want to play with?"]
    assert {card.action["target_id"] for card in whom.choices} == {ORIK, TOVA}
    done = _turn(doc, game="bones")
    assert not done.refused and done.minutes == 60 and done.rolls
    assert [one.type for one in done.changes].count("game_played") == 1


def test_a_game_asked_of_nobody_by_name_is_not_only_for_whom_the_hero_was_talking_with() -> None:
    """"Do any of you play?" in a full square was answered only with the captain's being at work, the last one spoken to
    (the Hollowmere playtest). Whoever would sit down is offered; one asked by name answers for themselves."""
    doc = gaming_city()
    doc.setdefault("runtime_state", {})["dialogue_focus"] = {"target_id": TOVA}
    _sim(doc)["jobs"] = {TOVA: {"what": "barkeeper", "where": HORN, "hours": [10, 22]}}
    asked = _turn(doc, "", game="bones")
    assert asked.refused and asked.lines == ["Tova is at work now. Whom do you want to play with?"]
    assert [card.action["target_id"] for card in asked.choices] == [ORIK]
    assert _turn(doc, TOVA, game="bones").lines == ["Tova is at work now."]


# --- what the screen offers and what may be told ---------------------------------------------------------------------

def test_the_stake_just_won_can_be_given_back_from_a_card(monkeypatch) -> None:
    from app.apps.rpg.session.turn.suggestions import suggestions

    doc = _won_two(monkeypatch, gaming_city(copper=500))
    card = next(row for row in suggestions(doc) if row.label == "Give the stake back")
    assert card.action["family"] == "game" and card.action["slots"]["play"] == "give_back"
    late = at(doc, 15 * 60 + 10)
    assert not any(row.label == "Give the stake back" for row in suggestions(late))


def test_the_menu_offers_what_can_be_played_for() -> None:
    from app.apps.rpg.edge.api.feature_routes.rpg_games_routes import RpgGamesResponse
    from app.apps.rpg.edge.api.payloads.games_view import games_view, stakes_up_to

    doc = gaming_city(copper=500)
    _brings(doc, ORIK, 6, 2)
    _sim(doc)["leisure"]["barred"] = {TOVA: leisure.today(_sim(doc)) + 3}
    page = RpgGamesResponse(ok=True, **games_view(doc))
    people = {row.npc_id: row for row in page.people}
    orik = people[ORIK]
    assert not orik.why_not and orik.most and [row.name for row in orik.games] == [
        "bones", "a hand of crowns", "arm-wrestling", "archery"]
    assert orik.games[0].stakes[0].label == "Nothing" and orik.games[0].stakes[-1].label == orik.most
    assert "caught you cheating" in people[TOVA].why_not and not people[TOVA].games
    slots = orik.games[1].stakes[-1].card["slots"]
    done = _turn(doc, game=slots["game"], money=slots["money"])
    assert not done.refused and next(one for one in done.changes if one.type == "game_played").stake > 0
    assert stakes_up_to(0) == [] and stakes_up_to(3) == [1, 2, 3] and stakes_up_to(20) == [4, 8, 12, 16, 20]


@pytest.mark.parametrize("text,told,refused", [
    ("You won the game, and Orik laughs.", ["Bones: you 4, Orik 9. Orik wins."], True),
    ("You win the hand of crowns.", ["A hand of crowns: Nobody wins."], True),
    ("You lost the hand of crowns.", ["A hand of crowns: Nobody wins, and both stakes go back."], True),
    ("You lost the game to him.", ["Bones: you 9, Orik 4. You win, and 2 copper from Orik."], True),
    ("You win the game.", ["Bones: you 9, Orik 4. You win."], False),
    ("You won the first round, and lost the next two.", ["Orik wins."], False),
    ("“You won the game,” Orik lies.", ["Orik wins."], False),
    ("You could have won the game.", ["Orik wins."], False),
    ("The pot is yours.", ["You walk to the well."], True),
    ("You take the pot.", ["Bones: you 4, Orik 9. Orik wins."], True),
    ("You quickly won the game.", ["Bones: you 4, Orik 9. Orik wins."], True),
    ("You take the dice, shake them, and throw.", ["Bones: you 4, Orik 9. Orik wins."], False),
    ("You take the dice and throw.", ["Bones: Nobody wins, and both stakes go back."], False),
    ("You take the bet with a nod.", ["Bones: you 4, Orik 9. Orik wins."], False),
    ("You take the pot of stew from the fire.", ["You walk to the well."], False),
    ("You nearly win the game.", ["Bones: you 4, Orik 9. Orik wins."], False),
])
def test_a_win_that_did_not_happen_is_refused(text, told, refused) -> None:
    from app.apps.rpg.rules.leisure_claims import claimed, facts

    assert bool(claimed(text, facts(_sim(gaming_city())), told)) is refused


def test_a_win_of_today_may_be_spoken_of_later(monkeypatch) -> None:
    from app.apps.rpg.rules.leisure_claims import claimed, facts

    doc = _won_two(monkeypatch, gaming_city(copper=500))
    assert claimed("You won the game an hour ago.", facts(_sim(doc)), ["You walk out."]) == []


def test_the_result_is_a_fact_of_the_turn(monkeypatch) -> None:
    from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts

    _rigged(monkeypatch, WIN)
    doc = gaming_city()
    after, done = _sit(doc)
    facts = [row for row in outcome_facts(done.changes, after) if row.kind == "game"]
    assert [(row.text, row.tone) for row in facts] == [("Bones with Orik: you won", "gain")]


def test_a_saved_game_from_before_games_gets_the_empty_section_and_keeps_one_it_has() -> None:
    from app.apps.rpg.session.campaign_state import UPCASTERS

    step = dict(UPCASTERS)[79]
    assert step({"simulation_state": {}})["simulation_state"] == {"leisure": {}}
    played = {"simulation_state": {"leisure": {"barred": {ORIK: 3}}}}
    assert step(played) == {"simulation_state": {"leisure": {"barred": {ORIK: 3}}}}
