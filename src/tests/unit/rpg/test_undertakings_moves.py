"""Taking part, step 4 (docs/rpg/design/undertakings.md, sections 9 and 10): the moves and their needs, the hero's part,
doubts told on and acted on a step a day (the rule of warning), and what the window makes of what the hero did."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.undertakings import card, doubts, finding, moves, view, window
from tests.unit.rpg.test_undertakings_finding import U, _begun, _rolled
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, GUILD, MIRI, ORIK, TOMAS, _apply, _sim

DAY = 1440
CAPTAIN = "npc:captain-rhea-sunward"
GROVE = "location:aurelia:arrival-grove"
LOOK = {"step": "s2", "does": "look_over", "who": ORIK, "at": GUILD, "from": 3 * DAY + 1200, "to": 3 * DAY + 1260}
TOOL = {"step": "s4", "does": "get_tool", "who": ORIK, "at": GUILD, "from": 3 * DAY + 1300, "to": 3 * DAY + 1360}


def _knows(document: dict, *facts: tuple) -> dict:
    return _apply(document, [c.UndertakingLearned(undertaking_id=U, fact=fact, value=value, how=how, source=source,
                                                  day=2) for fact, value, how, source in facts])


def _trust(document: dict, npc: str, trust: int) -> dict:
    document["simulation_state"].setdefault("relationship_state", {})[npc] = {"trust": trust}
    return document


def _there(document: dict, npc: str, place: str = GUILD) -> dict:
    sim = document["simulation_state"]
    sim["world_model"]["npcs"][npc]["location_id"] = place
    sim["npc_index"].setdefault(npc, {})["location_id"] = place
    return document


def _row(document: dict) -> dict:
    return _sim(document)["undertakings"]["live"][U]


def _move(document: dict, name: str, **made) -> moves.Moved:
    return moves.move(_sim(document), name, undertaking_id=U, turn_key="turn:9", **made)


def _in(document: dict, npc: str = ORIK) -> dict:
    return _apply(document, [c.HeroPartChanged(undertaking_id=U, part="taking_part", by=npc, day=2)])


def _out(document: dict) -> dict:
    """The hero no longer in it (step 5: one still in it and away is waited for to the window's end)."""
    return _apply(document, [c.HeroPartChanged(undertaking_id=U, part="left", day=3)])


WHAT = ("what", "burgle", "overheard", MIRI)
WHO = ("who", ORIK, "seen", "")


# -- the book ------------------------------------------------------------------------------------------------------------

def test_a_member_acts_one_step_further_a_day_at_most_and_never_skips_the_sign() -> None:
    document = _apply(_begun(), [c.DoubtRaised(undertaking_id=U, npc_id=MIRI, what="seen_with_law", event="e:1",
                                               weight=3, day=2)])
    with pytest.raises(ChangeRejected):  # nothing lands before the sign
        _apply(document, [c.DoubtActed(undertaking_id=U, npc_id=MIRI, level=2, act="false_day", day=3)])
    asked = _apply(document, [c.DoubtActed(undertaking_id=U, npc_id=MIRI, level=1, act="asked", day=3)])
    with pytest.raises(ChangeRejected):  # and never two steps in a day
        _apply(asked, [c.DoubtActed(undertaking_id=U, npc_id=MIRI, level=2, act="false_day", day=3)])
    again = _apply(asked, [c.DoubtRaised(undertaking_id=U, npc_id=MIRI, what="seen_with_law", event="e:1", weight=3,
                                         day=4)])
    assert doubts.held(_row(again), MIRI) == 3  # told twice is told once
    with pytest.raises(ChangeRejected):  # only a member holds anything
        _apply(document, [c.DoubtRaised(undertaking_id=U, npc_id=TOMAS, what="asked", event="e:2", weight=1, day=2)])


# -- asking in, helping, spoiling ------------------------------------------------------------------------------------

def test_a_lawless_plan_turns_away_someone_it_doesnt_trust_remembers_it_and_takes_in_someone_it_does() -> None:
    document = _knows(_begun(), WHAT)
    refused = _move(document, "ask_in", target=MIRI)
    assert not refused.refused and "won't" in refused.lines[0]
    kinds = [type(change) for change in refused.changes]
    assert kinds == [c.HeroPartChanged, c.DoubtRaised] and refused.changes[1].what == "refused"
    after = _apply(document, refused.changes)
    assert _move(after, "ask_in", target=MIRI).lines == ["Miri Kestrel has given you their answer."]
    taken = _move(_trust(_knows(_begun(), WHAT), MIRI, 40), "ask_in", target=MIRI)
    assert taken.changes[0].part == "taking_part"
    assert taken.lines[0].startswith("Miri Kestrel lets you in on it: a break-in, ")  # and says what it is
    assert {change.fact for change in taken.changes if isinstance(change, c.UndertakingLearned)} >= {"what", "who"}
    assert _move(_begun(), "ask_in", target=MIRI).lines == ["You know of nothing like that under way."]


def test_helping_does_the_step_in_its_persons_place_and_only_where_it_is_done() -> None:
    document = _in(_knows(_begun(steps=[LOOK]), WHAT))
    helped = _move(document, "help", step="s2")
    step = next(change for change in helped.changes if isinstance(change, c.StepTaken))
    assert (step.state, step.by_hero) == ("done", True)
    done = _apply(document, helped.changes)
    assert _row(done)["steps"][0]["by_hero"] is True and _row(done)["hero"]["did"][-1]["move"] == "help"
    away = _in(_knows(_begun(steps=[{**LOOK, "at": "location:aurelia:arrival-grove"}]), WHAT))
    assert "done at" in _move(away, "help", step="s2").lines[0]
    assert _move(_knows(_begun(steps=[LOOK]), WHAT), "help", step="s2").lines == ["You aren't in it."]


def test_a_spoiled_tool_looks_done_to_them_until_the_day_and_the_ending_names_it(monkeypatch) -> None:
    monkeypatch.setattr(checks, "check", _rolled("success"))  # nobody sees it
    document = _in(_knows(_begun(members=(ORIK,), steps=[TOOL]), WHAT), ORIK)  # scenario 20
    spoiled = _move(document, "spoil", step="s4")
    assert [change.state for change in spoiled.changes if isinstance(change, c.StepTaken)] == ["spoiled"]
    after = _apply(_there(document, ORIK, "location:aurelia:arrival-grove"), spoiled.changes)
    after["simulation_state"]["player_state"]["location_id"] = after["simulation_state"]["current_location_id"] = (
        "location:aurelia:arrival-grove")
    _there(after, ORIK, GUILD)
    settled = window.settle(_sim(_out(after)), U, 4 * DAY + 23 * 60, since=4 * DAY + 23 * 60)
    end = next(change for change in settled if isinstance(change, c.UndertakingSettled))
    assert (end.result, end.cause) == ("failed", {"spoiled": ["s4"]})
    assert [(change.npc_id, change.what) for change in settled if isinstance(change, c.DoubtRaised)] == [
        (ORIK, "spoiled")]
    assert card.ENDED["failed"] and "spoiled" in card.WHY_ENDED


def test_spoiling_in_front_of_a_member_is_seen_and_held_against_the_hero(monkeypatch) -> None:
    monkeypatch.setattr(checks, "check", _rolled("failure"))
    document = _in(_knows(_begun(steps=[TOOL]), WHAT))
    seen = _move(document, "spoil", step="s4")
    assert [change.state for change in seen.changes if isinstance(change, c.StepTaken)] == ["failed"]
    assert {change.npc_id for change in seen.changes if isinstance(change, c.DoubtRaised)} == {MIRI, ORIK}


# -- advice, questions -------------------------------------------------------------------------------------------------

def test_the_leader_takes_advice_from_someone_trusted_and_the_new_night_is_the_heros_idea() -> None:
    document = _in(_knows(_begun(), WHAT))
    assert "won't" in _move(document, "advise", choice="later").lines[0]
    taken = _move(_trust(document, MIRI, 30), "advise", choice="later")
    plan = next(change for change in taken.changes if isinstance(change, c.PlanChanged))
    assert plan.window["from"] == _row(document)["window"]["from"] + DAY and plan.window["idea"] == "hero"
    assert [change.fact for change in taken.changes if isinstance(change, c.UndertakingLearned)] == ["when"]


def test_a_lawless_member_wont_talk_to_an_outsider_and_a_third_question_in_a_day_is_a_doubt() -> None:
    outsider = _move(_knows(_begun(), WHAT), "ask_about", target=MIRI)
    assert outsider.lines == ["Miri Kestrel won't talk about it."]
    assert [change.what for change in outsider.changes if isinstance(change, c.DoubtRaised)] == ["asked"]
    document = _in(_knows(_begun(), WHAT))
    asked = [_move(document, "ask_about", target=MIRI)]
    for turn in range(2):
        document = _apply(document, asked[-1].changes)
        asked.append(moves.move(_sim(document), "ask_about", undertaking_id=U, target=MIRI, turn_key=f"t:{turn}"))
    assert [any(isinstance(change, c.DoubtRaised) for change in one.changes) for one in asked] == [False, False, True]
    assert all(any(isinstance(change, c.UndertakingLearned) for change in one.changes) for one in asked)


# -- warning and informing -------------------------------------------------------------------------------------------

def test_a_warning_is_believed_once_it_can_be_shown_and_the_place_is_seen_to() -> None:
    document = _knows(_begun(members=(ORIK,)), WHAT)  # scenario 18
    assert _move(document, "warn", target=MIRI).lines == ["Miri Kestrel doesn't believe you."]
    shown = _knows(document, ("where", GUILD, "seen", ""))
    believed = _move(shown, "warn", target=MIRI)
    plan = next(change for change in believed.changes if isinstance(change, c.PlanChanged))
    assert plan.aim["warned"]["by"] == MIRI and not plan.window
    warned = _apply(shown, believed.changes)
    assert _row(warned)["window"]  # the window stays: only the aim changed
    settled = window.settle(_sim(_away(warned)), U, 4 * DAY + 23 * 60, since=4 * DAY + 23 * 60)
    assert [(change.result, change.cause) for change in settled if isinstance(change, c.UndertakingSettled)] == [
        ("failed", {"warned": MIRI})]


def _away(document: dict) -> dict:
    """The hero elsewhere, the members at the place: the window is theirs."""
    sim = document["simulation_state"]
    sim["player_state"]["location_id"] = sim["current_location_id"] = "location:aurelia:arrival-grove"
    return document


def test_the_watch_waits_where_and_when_the_hero_told_it_and_takes_them_with_nothing_taken() -> None:
    window_from = _row(_begun())["window"]["from"]  # scenario 12
    document = _there(_in(_knows(_begun(members=(ORIK,)), WHAT, ("where", GUILD, "seen", ""),
                                 ("when", str(window_from), "overheard", ORIK)), ORIK), CAPTAIN)
    told = _move(_there(document, ORIK, GROVE), "inform", target=CAPTAIN)
    assert not told.refused
    assert not [change for change in told.changes if isinstance(change, c.DoubtRaised)]  # no member saw it
    done = _out(_away(_there(_apply(document, told.changes), ORIK)))
    settled = window.settle(_sim(done), U, window_from, since=window_from)
    act = next(change for change in settled if isinstance(change, c.OtherActCommitted)).act
    assert act["coins"] == 0 and act["evidence"][0]["kind"] == "told"
    assert [(change.npc_id, change.state) for change in settled if isinstance(change, c.OtherDoerMoved)] == [
        (ORIK, "held")]
    wrong = _there(_in(_knows(_begun(members=(ORIK,)), WHAT, ("where", GUILD, "seen", ""),
                              ("when", str(window_from + DAY), "told", ORIK)), ORIK), CAPTAIN)
    informed = _move(_there(wrong, ORIK, GROVE), "inform", target=CAPTAIN).changes
    went = window.settle(_sim(_out(_away(_there(_apply(wrong, informed), ORIK)))), U, window_from, since=window_from)
    [act] = [change.act for change in went if isinstance(change, c.OtherActCommitted)]  # it goes ahead, unwatched
    assert "told" not in {piece["kind"] for piece in act["evidence"]}


def test_a_member_who_sees_the_hero_with_the_watch_holds_it_against_them_and_a_price_is_paid_once() -> None:
    document = _there(_knows(_begun(), WHAT, ("where", GUILD, "seen", "")), CAPTAIN)
    told = _move(document, "inform", target=CAPTAIN)
    assert {(change.npc_id, change.what) for change in told.changes if isinstance(change, c.DoubtRaised)} == {
        (MIRI, "seen_with_law"), (ORIK, "seen_with_law")}
    assert "too little" in _move(_there(_knows(_begun(), WHAT), CAPTAIN), "inform", target=CAPTAIN).lines[0]
    assert _move(document, "inform", target=MIRI).lines == ["They are not the law here."]


# -- turning, answering the need, threatening, leaving -----------------------------------------------------------------

def test_a_leader_talked_out_of_it_alone_ends_it_and_a_failure_is_known(monkeypatch) -> None:
    document = _knows(_begun(members=(ORIK,)), WHAT)
    monkeypatch.setattr(checks, "check", _rolled("success"))
    turned = _move(document, "turn", target=ORIK)
    assert [type(change) for change in turned.changes] == [c.UndertakingLearned, c.MemberChanged, c.HeroPartChanged,
                                                           c.UndertakingSettled, c.UndertakingEnded]
    assert turned.changes[3].cause == {"turned": ORIK}
    monkeypatch.setattr(checks, "check", _rolled("failure"))
    assert [change.what for change in _move(document, "turn", target=ORIK).changes
            if isinstance(change, c.DoubtRaised)] == ["turning"]
    assert _move(_knows(_begun(), WHAT), "turn", target=MIRI).lines == ["Not with the others there."]


def test_one_talked_out_of_it_says_what_it_was_and_one_who_wasnt_does_not(monkeypatch) -> None:
    """A hero who knew only who was in it was told "you turned them from it" and "you don't know what it was"."""
    document = _knows(_begun(members=(ORIK,)), WHO)
    monkeypatch.setattr(checks, "check", _rolled("failure"))
    assert not [one for one in _move(document, "turn", target=ORIK).changes if isinstance(one, c.UndertakingLearned)]
    monkeypatch.setattr(checks, "check", _rolled("success"))
    after = _apply(document, _move(document, "turn", target=ORIK).changes)
    assert [(row["value"], row["how"], row["source"]) for row in finding.known_facts(_sim(after), U)
            if row["fact"] == "what"] == [("burgle", "told", ORIK)]


def test_the_hero_settles_the_debt_and_the_plan_ends_at_once_with_that_as_its_cause() -> None:
    document = _there(_knows(_begun(members=(ORIK,)), WHAT, ("why", DEBT["id"], "told", ORIK)), TOMAS)  # scenario 17
    paid = _move(document, "answer_need", target=TOMAS)
    assert [type(change) for change in paid.changes] == [c.PurseChanged, c.TroubleEased, c.HeroPartChanged,
                                                         c.TroubleSettled, c.UndertakingSettled, c.UndertakingEnded]
    assert paid.changes[0].delta_copper == -DEBT["sum"]
    after = _apply(document, paid.changes)
    assert U not in _sim(after)["undertakings"]["live"]
    assert _sim(after)["undertakings"]["ended"][-1]["end"]["cause"]["need_answered"] == DEBT["id"]
    assert "for" in _move(_there(_knows(_begun(members=(ORIK,)), WHAT), TOMAS), "answer_need", target=TOMAS).lines[0]


def test_threatened_a_careful_one_pays_and_a_hot_one_wont_and_both_hold_it_against_the_hero(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    document = _knows(_begun(), WHAT, WHO)
    calm = type("Bent", (), {"trait": staticmethod(lambda name: {"temper": 2, "caution": 3}.get(name, 3))})()
    monkeypatch.setattr(bent, "character_of", lambda *_: calm)
    paid = _move(document, "threaten", target=ORIK)
    assert [type(change) for change in paid.changes][-1] is c.TroubleBegan
    assert paid.changes[-1].trouble["about"] == "hero" and any(
        isinstance(change, c.PurseChanged) and change.delta_copper > 0 for change in paid.changes)
    hot = type("Bent", (), {"trait": staticmethod(lambda name: {"temper": 5}.get(name, 3))})()
    monkeypatch.setattr(bent, "character_of", lambda *_: hot)
    refused = _move(document, "threaten", target=ORIK)
    assert refused.lines == ["Princess Seraphine Valecourt tells you to do your worst."]
    assert not any(isinstance(change, c.PurseChanged) for change in refused.changes)
    assert "too little" in _move(_knows(_begun(), WHAT), "threaten", target=ORIK).lines[0]


def test_leaving_early_costs_nothing_and_leaving_once_it_is_all_but_done_is_a_doubt() -> None:
    early = _move(_in(_knows(_begun(steps=[LOOK]), WHAT)), "leave")
    assert [type(change) for change in early.changes] == [c.HeroPartChanged] and early.changes[0].part == "left"
    late = _move(_in(_knows(_begun(steps=[{**LOOK, "state": "done"}]), WHAT)), "leave")
    assert [(change.npc_id, change.what) for change in late.changes if isinstance(change, c.DoubtRaised)] == [
        (MIRI, "left")]


# -- doubts over days ------------------------------------------------------------------------------------------------

def test_a_doubt_passes_to_a_member_who_met_its_holder_and_then_they_act_a_step_a_day() -> None:
    document = _in(_knows(_begun(), WHAT))  # scenario 14: seen with the captain
    document = _apply(document, [c.DoubtRaised(undertaking_id=U, npc_id=ORIK, what="seen_with_law", event="inform:1",
                                               weight=3, day=2)])
    told = doubts.told_day(_sim(document), 3)
    assert [(change.npc_id, change.source) for change in told] == [(MIRI, ORIK)]
    document = _apply(document, told)
    acts = []
    for day in (3, 4, 5, 6):
        done = doubts.acted_day(_sim(document), day)
        acts.append(sorted((change.npc_id, change.act) for change in done if isinstance(change, c.DoubtActed)))
        document = _apply(document, done)
    # each asks first (the sign), then gives a false day; the leader would exclude only past 4, and calls off past 6
    assert acts == [[(MIRI, "asked"), (ORIK, "asked")], [(MIRI, "false_day"), (ORIK, "false_day")], [], []]
    assert card.cards(_sim(document))[0]["signs"] == ["Miri Kestrel has been asking about you.",
                                                       "Princess Seraphine Valecourt has been asking about you."]
    false = _move(document, "ask_about", target=MIRI)
    when = next(change for change in false.changes if isinstance(change, c.UndertakingLearned))
    assert (when.fact, int(when.value)) == ("when", _row(document)["window"]["from"] + DAY)  # a false day, told as true


def test_the_leader_shuts_out_and_then_calls_off_only_after_the_sign_a_day_apart() -> None:
    document = _in(_knows(_begun(), WHAT))
    document = _apply(document, [c.DoubtRaised(undertaking_id=U, npc_id=MIRI, what=what, event=f"e:{n}", weight=3,
                                               day=2) for n, what in enumerate(("seen_with_law", "turning"))])
    seen = []
    for day in (3, 4, 5, 6):
        done = doubts.acted_day(_sim(document), day)
        seen.append([type(change).__name__ for change in done])
        document = _apply(document, done)
    assert seen == [["DoubtActed"], ["DoubtActed"], ["DoubtActed", "HeroPartChanged"],
                    ["DoubtActed", "UndertakingSettled"]]
    assert _row(document)["hero"]["part"] == "excluded" and _row(document)["end"]["cause"] == {"doubt": MIRI}


def test_a_doubt_the_hero_had_a_sign_of_is_answered_by_their_account(monkeypatch) -> None:
    document = _knows(_begun(), WHAT)  # scenario 15: the hero did nothing, is doubted, and answers it
    document = _apply(document, [c.DoubtRaised(undertaking_id=U, npc_id=MIRI, what="asked", event="e:1", weight=1,
                                               day=2)])
    assert _move(document, "answer", target=MIRI).lines == ["There is nothing of theirs to answer."]  # no sign yet
    document = _apply(document, [c.DoubtActed(undertaking_id=U, npc_id=MIRI, level=1, act="asked", day=3)])
    monkeypatch.setattr(checks, "check", _rolled("success"))
    answered = _apply(document, _move(document, "answer", target=MIRI).changes)
    assert doubts.held(_row(answered), MIRI) == 0


# -- being told, the card, the report, the turn ----------------------------------------------------------------------

def test_a_member_who_trusts_the_hero_and_has_just_spoken_with_them_asks_them_in_once() -> None:
    document = _trust(_begun(), MIRI, 50)
    spoke = [c.DialogueExchanged(npc_id=MIRI, player_line="Evening.", npc_line="Evening.")]
    made, lines = moves.told(_sim(document), spoke)
    assert made[0].part == "invited" and [change.fact for change in made[1:]] == ["who", "what"]
    assert "draws you aside" in lines[0]
    assert moves.told(_sim(_apply(document, made)), spoke) == ([], [])
    assert moves.told(_sim(_trust(_begun(), MIRI, 10)), spoke) == ([], [])


def test_the_card_says_the_heros_part_and_offers_only_what_the_rules_would_take() -> None:
    document = _in(_knows(_begun(steps=[LOOK]), WHAT))
    [shown] = card.cards(_sim(document))
    assert shown["part"] == "You are in it."
    offered = {(row["move"], row.get("target") or row.get("step") or row.get("choice") or "") for row in shown["moves"]}
    assert {("help", "s2"), ("leave", ""), ("ask_about", MIRI)} <= offered
    assert ("ask_in", MIRI) not in offered and all(row["label"] for row in shown["moves"])
    assert next(row for row in shown["moves"] if row["move"] == "spoil")["cost"]


def test_coin_toward_its_sum_is_what_the_line_names_never_the_whole_purse() -> None:
    from app.apps.rpg.rules.economy.trade import purse

    step = {"step": "s2", "does": "raise_sum", "who": ORIK, "at": GUILD, "from": 3 * DAY, "to": 5 * DAY}
    document = _in(_knows(_begun(steps=[step], aim={"sum": 90}), WHAT, WHO))
    sim = _sim(document)
    assert purse(sim) == 160
    choice = f"um|help|{U}|s2"
    asked = moves.chosen(sim, choice, turn_key="t", money="")
    assert asked.refused and asked.lines[0].startswith("How much would you put toward it?")
    assert moves.chosen(sim, choice, turn_key="t", money="20 copper").changes[0].delta_copper == -20
    assert moves.chosen(sim, choice, turn_key="t", money="all of it").changes[0].delta_copper == -90
    assert moves.chosen(sim, choice, turn_key="t", money="9 gold").refused
    assert _move(document, "help", step="s2").changes[0].delta_copper == -90  # the button, which says so
    [button] = [row for row in moves.offers(sim, U) if row["move"] == "help"]
    assert button["cost"] == "9 silver, theirs once given."


def test_someone_whose_plan_the_hero_found_out_knows_of_it_when_spoken_to() -> None:
    document = _knows(_begun(), WHAT)
    assert card.in_hand_told(_sim(document), ORIK) == ""  # the hero doesn't know whose it is
    found = _knows(document, WHO)
    assert card.in_hand_told(_sim(found), ORIK).startswith("a break-in: they keep it to themself")
    assert card.in_hand_told(_sim(found), MIRI) == ""
    assert "the hero is in it with them" in card.in_hand_told(_sim(_in(found)), ORIK)


def test_an_invitation_is_taken_up_not_asked_for() -> None:
    asked = _apply(_there(_knows(_begun(), WHAT, WHO), ORIK),
                   [c.HeroPartChanged(undertaking_id=U, part="invited", by=ORIK, day=2)])
    [row] = [row for row in moves.offers(_sim(asked), U) if row["move"] == "ask_in" and row["target"] == ORIK]
    assert row["label"].startswith("Tell ") and "cost" not in row


def test_the_report_carries_the_heros_part_and_never_a_doubt() -> None:
    document = _knows(_begun(), WHAT)
    refused = _move(document, "ask_in", target=MIRI).changes
    shown = view.reported(refused, before=document, after=_apply(document, refused))
    assert [change.type for change in shown] == ["hero_part_changed"]


def test_a_move_is_a_turn_of_the_undertaking_mechanic_and_one_it_cant_take_takes_none(monkeypatch) -> None:
    from app.apps.rpg.session.turn import run

    seen = {}
    monkeypatch.setattr(run, "run_planned_turn", lambda session, **kw: seen.update(kw) or {"ok": True})
    document = _knows(_begun(), WHAT)
    ctx = type("Ctx", (), {"session_id": "s", "player_input": "You ask to be let in on it.", "trace_id": "t"})()
    action = {"type": "undertaking", "move": "ask_in", "undertaking_id": U, "target": MIRI}
    assert run.structured_turn(ctx, document, action) == {"ok": True}
    assert seen["planned"].mechanic == "undertaking" and seen["planned"].reason == "ask_in"
    refused = run.structured_turn(ctx, document, {**action, "target": TOMAS})
    assert refused["status_code"] == 409 and "None of them" in refused["detail"]


def test_a_venture_given_up_gives_the_hero_their_stake_back_first() -> None:
    from app.apps.rpg.rules.undertakings.kinds import venture

    row = {"id": U, "pot": f"pot:{U}", "hero": {"did": [{"move": "help", "coins": 30}, {"move": "ask_in"}]}}
    out = venture.ended(row, 9, "failed", {"step": "s2"}, 50, "location:aurelia:starfall-village")
    assert [(type(change).__name__, getattr(change, "delta_copper", None)) for change in out][:2] == [
        ("UndertakingSettled", None), ("PurseChanged", 30)]
    assert out[2].transfers[0]["amount"] == 20



def test_typed_words_are_read_into_the_same_moves_and_only_where_the_hero_knows_of_one() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn.planning import plan_action

    assert moves.choices(_sim(_begun())) == []  # nothing known: nothing to read typed words into
    document = _knows(_begun(), WHAT)
    listed = dict(moves.choices(_sim(document)))
    assert all(name.endswith("(someone: a break-in)") for name in listed.values())  # which of them it is of
    move_id = next(key for key, name in listed.items() if name.startswith("ask miri kestrel to let you in on it"))
    assert move_id == f"um|ask_in|{U}|{MIRI}"
    assert moves.chosen(_sim(document), move_id, turn_key="t").changes[0].did["move"] == "ask_in"
    assert moves.chosen(_sim(document), "um|ask_in|nothing", turn_key="t").refused
    reading = IntentCandidate(family="undertaking", target_id=move_id, confidence=0.9)
    planned = plan_action(reading)
    assert (planned.mechanic, planned.reason) == ("undertaking", "ask_in")


def test_listening_in_on_two_named_in_typed_words_is_the_same_as_from_the_card(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I listen in on what Ilse and Teodor are talking about" was a try at noticing."""
    from app.apps.rpg.rules.undertakings import finding
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.scene import SceneEntity, SceneView
    from tests.unit.rpg.test_turn_intent import _gateway

    document = _begun()
    heard = moves.listen_choice(_sim(document), [MIRI, ORIK])
    assert heard == f"um|listen|{U}|{MIRI},{ORIK}"
    assert moves.listen_choice(_sim(document), [MIRI, ELARA]) == moves.listen_choice(_sim(document), [MIRI]) == ""
    assert not moves.chosen(_sim(document), heard, turn_key="t").refused
    scene = SceneView((SceneEntity(MIRI, "person", ("Miri Kestrel", "Miri"), here=True),
                       SceneEntity(ORIK, "person", ("Orik",), here=True)))
    tried = '{"readings": [{"family": "check", "check": "notice", "confidence": 0.4}]}'
    _gateway(monkeypatch, *[tried] * 6)
    read = intent.read_with_model(document, scene, "I listen in on what Miri and Orik are saying.").reading
    assert read is not None and (read.family, read.target_id) == ("undertaking", heard)
    monkeypatch.setattr(finding, "pair_here", lambda *_: None)
    read = intent.read_with_model(document, scene, "I listen in on what Miri and Orik are saying.").reading
    assert read is None or read.family == "check"


def test_listening_in_is_a_try_at_hearing_and_not_a_question_of_what_was_found_out(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I listen in on what they are saying" was told what the hero had found out so far."""
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.scene import SceneEntity, SceneView
    from tests.unit.rpg.test_turn_intent import _gateway

    scene = SceneView((SceneEntity(MIRI, "person", ("Miri Kestrel", "Miri"), here=True),))
    _gateway(monkeypatch, *['{"readings": [{"family": "status", "confidence": 0.8, "slots": {"status": "doings"}}]}'] * 4)
    read = intent.read_with_model(_begun(), scene, "I listen in on what they are saying.").reading
    assert read is not None and (read.family, read.reason) == ("check", "check:notice")
    read = intent.read_with_model(_begun(), scene, "What were those two planning?").reading
    assert read is not None and read.family == "status"


def test_what_the_hero_has_found_out_of_others_is_told_when_asked_of_no_one() -> None:
    """The Vesper-9 playthrough: "what were Ilse and Teodor up to?" was a look round the station."""
    from app.apps.rpg.rules.player.requests import status

    assert status(_sim(_begun()), ("doings",)).lines == ["You have found out nothing of what others are up to."]
    lines = status(_sim(_knows(_begun(), WHAT, ("who", MIRI, "seen", ""))), ("doings",)).lines
    assert lines[0].startswith("Miri Kestrel: ") and any(line.startswith("Here you could: ") for line in lines)
    assert "None" not in " ".join(lines)


def test_a_box_robbed_first_gives_them_nothing_and_they_wonder_about_the_hero_who_knew(monkeypatch) -> None:
    from app.apps.rpg.rules.crime import others

    monkeypatch.setattr(others, "commit", lambda *_, **__: ([], 0, "success"))  # in, and the box empty: scenario 21
    document = _out(_away(_in(_knows(_begun(members=(ORIK,)), WHAT), ORIK)))
    minute = _row(document)["window"]["from"]
    settled = window.settle(_sim(document), U, minute, since=minute)
    end = next(change for change in settled if isinstance(change, c.UndertakingSettled))
    assert end.result == "failed" and end.cause["empty"] == GUILD
    assert [(change.npc_id, change.what) for change in settled if isinstance(change, c.DoubtRaised)] == [
        (ORIK, "robbed_first")]
    stranger = window.settle(_sim(_away(_knows(_begun(members=(ORIK,)), WHAT))), U, minute, since=minute)
    assert not [change for change in stranger if isinstance(change, c.DoubtRaised)]  # no reason to think of the hero
