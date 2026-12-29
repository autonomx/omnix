"""How the hero finds out, step 3 (docs/rpg/design/undertakings.md, sections 8, 12 and 14): the facts and how they
stand, talk overheard and voices lowered, listening closer, signs, chatter's cue, the card, and what leaves the
server."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import undertakings_book as book
from app.apps.rpg.rules import ambient_talk
from app.apps.rpg.rules.undertakings import card, finding, view
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, GUILD, MIRI, ORIK, TOMAS, _apply, _at, _sim
from tests.unit.rpg.test_story_quests import _document

DAY = 1440
NIGHT = 2 * DAY + 22 * 60
U = "undertaking:1:0"


def _plan(kind: str = "burgle", members: tuple = (MIRI, ORIK), steps: list | None = None, **extra) -> dict:
    row = {"id": U, "kind": kind, "settlement": "location:aurelia:starfall-village", "since": 1,
           "members": [{"npc_id": npc, "role": "leader" if not n else "partner"} for n, npc in enumerate(members)],
           "why": {"trouble": DEBT["id"]}, "aim": {"place": GUILD}, "steps": steps or [], "pot": f"pot:{U}", **extra}
    if kind == "burgle":
        row["window"] = {"at": GUILD, "from": 4 * DAY + 23 * 60, "to": 4 * DAY + 25 * 60, "ways": {}}
    return row


def _begun(hero_at: str = GUILD, minute: int = NIGHT, **plan) -> dict:
    document = _apply(_document(), [c.TroubleBegan(trouble=DEBT), c.UndertakingBegan(undertaking=_plan(**plan))])
    document["simulation_state"]["player_state"]["location_id"] = hero_at
    document["simulation_state"]["current_location_id"] = hero_at
    return _at(document, minute)


def _pool(document: dict) -> list[str]:
    return ambient_talk.people_here(_sim(document), GUILD, NIGHT, hearing="room", addressee="").pool


def _learned(*facts: tuple) -> list:
    return [c.UndertakingLearned(undertaking_id=U, fact=fact, value=value, how=how, source=source, day=2)
            for fact, value, how, source in facts]


# -- the facts and how they stand ----------------------------------------------------------------------------------------

def test_a_fact_from_a_second_source_is_confirmed_another_value_contradicts_and_the_same_again_is_nothing() -> None:
    document = _apply(_begun(), _learned(("when", "6000", "overheard", MIRI), ("when", "6000", "overheard", MIRI)))
    [fact] = finding.known_facts(_sim(document), U)
    assert fact["state"] == "heard"
    confirmed = _apply(document, _learned(("when", "6000", "listened", ORIK)))
    assert [row["state"] for row in finding.known_facts(_sim(confirmed), U)] == ["confirmed"]
    contradicted = _apply(document, _learned(("when", "7440", "overheard", ORIK)))
    assert [row["state"] for row in finding.known_facts(_sim(contradicted), U)] == ["contradicted", "contradicted"]
    two = _apply(document, _learned(("who", MIRI, "seen", ""), ("who", ORIK, "seen", "")))
    assert [row["state"] for row in finding.known_facts(_sim(two), U) if row["fact"] == "who"] == ["heard", "heard"]


def test_nothing_is_known_of_an_undertaking_that_never_was() -> None:
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce

    with pytest.raises(ChangeRejected):
        reduce(_begun(), [c.UndertakingLearned(undertaking_id="undertaking:9:9", fact="what", value="burgle",
                                               how="seen", day=2)])


def test_an_old_campaign_gains_an_empty_record_of_what_the_hero_knows() -> None:
    from app.apps.rpg.session.upgrades.undertakings import upgrade_known

    document = _begun()
    del document["simulation_state"]["undertakings"][book.KNOWN]
    assert upgrade_known(document)["simulation_state"]["undertakings"][book.KNOWN] == {}
    empty = {"simulation_state": {"undertakings": {}}}
    assert upgrade_known(empty) == {"simulation_state": {"undertakings": {}}}  # filled when first written


# -- overheard ----------------------------------------------------------------------------------------------------------

def test_two_careful_people_planning_a_break_in_lower_their_voices_and_give_only_who(monkeypatch) -> None:
    monkeypatch.setattr(finding, "_careless", lambda *_: False)
    document = _begun()
    [talk] = finding.talk_topics(_sim(document), GUILD, NIGHT, _pool(document))
    assert talk.hushed and not talk.fact
    assert [(change.fact, change.value, change.how) for change in talk.learns] == [("who", MIRI, "seen"),
                                                                                   ("who", ORIK, "seen")]


def test_careless_ones_say_when_first_and_a_lawful_plan_says_what_first(monkeypatch) -> None:
    monkeypatch.setattr(finding, "_careless", lambda *_: True)
    document = _begun()
    [talk] = finding.talk_topics(_sim(document), GUILD, NIGHT, _pool(document))
    assert not talk.hushed and talk.fact == "when" and talk.value == str(4 * DAY + 23 * 60)
    assert finding.said(_sim(document), talk.fact, talk.value, now=NIGHT) == "the time: in 2 days, at night"
    lawful = _begun(kind="venture")
    [talk] = finding.talk_topics(_sim(lawful), GUILD, NIGHT, _pool(lawful))
    assert talk.fact == "what" and finding.words(_sim(lawful), "what", talk.value, now=NIGHT) == "a stall of their own"


def test_in_a_place_one_of_them_sleeps_in_they_speak_freely(monkeypatch) -> None:
    monkeypatch.setattr(finding, "_careless", lambda *_: False)
    monkeypatch.setattr(finding, "_their_own", lambda *_: True)
    document = _begun()
    [talk] = finding.talk_topics(_sim(document), GUILD, NIGHT, _pool(document))
    assert not talk.hushed and talk.fact == "when"


def test_nobody_overhears_a_plan_whose_people_are_not_both_there() -> None:
    document = _begun(members=(MIRI, ELARA))
    assert ELARA not in _pool(document)
    assert finding.talk_topics(_sim(document), GUILD, NIGHT, _pool(document)) == []


def _heard(document: dict, monkeypatch) -> list:
    monkeypatch.setattr(ambient_talk, "_chance", lambda *_: 100)
    made, _ = ambient_talk.conversations(_sim(document), [], revision=7)
    return made


def test_an_overheard_plan_is_a_conversation_with_its_one_fact_and_lowered_voices_have_no_words(monkeypatch) -> None:
    monkeypatch.setattr(finding, "_careless", lambda *_: True)
    made = _heard(_begun(), monkeypatch)
    [heard] = [change for change in made if isinstance(change, c.ConversationHeard)]
    assert heard.plan["kind"] == "undertaking" and heard.plan["about"] == U and heard.plan["gave"] is True
    assert heard.plan["must_say"]["text"] == "the time: in 2 days, at night"
    assert U not in heard.topic_key and "burgle" not in json.dumps(heard.plan)
    assert [change.fact for change in made if isinstance(change, c.UndertakingLearned)] == ["who", "who", "when"]
    monkeypatch.setattr(finding, "_careless", lambda *_: False)
    [hushed] = [change for change in _heard(_begun(), monkeypatch) if isinstance(change, c.ConversationHeard)]
    assert hushed.plan["hushed"] is True and hushed.plan["must_say"]["text"] == ""
    assert hushed.plan["gist"].endswith("lower their voices when you look over.")
    from app.apps.rpg.session.jobs.talk_lines_job import queue_lines

    result = {"turn_pipeline": {"changes": [hushed.model_dump(mode="json")]}}
    assert queue_lines("s", result, 1, job_store=object()) == []  # no words to write


def test_the_talk_writer_is_told_the_one_fact_and_nothing_else_of_the_plan(monkeypatch) -> None:
    from app.apps.rpg.narration.talk_lines import prompt

    monkeypatch.setattr(finding, "_careless", lambda *_: True)
    [heard] = [change for change in _heard(_begun(), monkeypatch) if isinstance(change, c.ConversationHeard)]
    text = prompt(heard.plan, profiles={}, place="the guild", hour="night", world_voice={})
    for secret in (U, "burgle", "break-in", "owes", "owing", GUILD, "pot:", "look_over", "get_tool"):
        assert secret not in text, secret
    assert "the time: in 2 days, at night" in text and "keep the rest of it to themselves" in text


# -- listening closer ---------------------------------------------------------------------------------------------------

def _rolled(band: str):
    from app.apps.rpg.rules.checks import CheckOutcome

    return lambda *_, **__: CheckOutcome([], ["You listen."], band=band)


def _thread(monkeypatch, careless: bool = False) -> tuple[dict, str]:
    monkeypatch.setattr(finding, "_careless", lambda *_: careless)
    document = _begun()
    made = _heard(document, monkeypatch)
    [heard] = [change for change in made if isinstance(change, c.ConversationHeard)]
    return _apply(document, made), heard.conversation_id


def test_listening_closer_to_lowered_voices_on_a_success_gives_one_more_fact(monkeypatch) -> None:
    from app.apps.rpg.rules import checks

    document, thread = _thread(monkeypatch)
    monkeypatch.setattr(checks, "check", _rolled("success"))
    heard = finding.listen(_sim(document), conversation_id=thread)
    assert not heard.refused
    assert [(change.fact, change.how) for change in heard.changes
            if isinstance(change, c.UndertakingLearned)] == [("when", "listened")]
    done = _apply(document, heard.changes)
    assert [row["fact"] for row in finding.known_facts(_sim(done), U)] == ["who", "who", "when"]
    monkeypatch.setattr(checks, "check", _rolled("failure"))
    noticed = finding.listen(_sim(done), conversation_id=thread)
    assert [type(change) for change in noticed.changes] == [c.ConversationClosed, c.DoubtRaised]
    assert noticed.changes[-1].what == "listened" and noticed.changes[-1].npc_id in (MIRI, ORIK)  # scenario 8
    assert "stop" in noticed.lines[-1]


def test_listening_is_refused_where_there_is_nothing_to_hear_and_joining_lowered_voices_is_refused(monkeypatch) -> None:
    document, thread = _thread(monkeypatch)
    assert finding.listen(_sim(document), conversation_id="talk:nothing").refused
    assert finding.listen(_sim(document), speakers=[MIRI, ELARA]).refused
    assert ambient_talk.joinable(_sim(document), thread, MIRI) == "They fall quiet as you come near."
    assert ambient_talk.joinable(_sim(document), thread, MIRI, listening=True) == ""


def test_chatter_shows_code_s_cue_for_two_who_really_have_something_going_and_listening_follows_it(monkeypatch) -> None:
    from app.apps.rpg.rules import checks

    document = _begun()
    assert finding.cue(_sim(document), (MIRI, ORIK)) == finding.CUE
    assert finding.cue(_sim(document), (MIRI, ELARA)) == ""
    monkeypatch.setattr(checks, "check", _rolled("strong"))
    heard = finding.listen(_sim(document), speakers=[ORIK, MIRI])
    assert [change.fact for change in heard.changes if isinstance(change, c.UndertakingLearned)] == ["who", "who",
                                                                                                    "when"]


# -- signs --------------------------------------------------------------------------------------------------------------

def _step(name: str, does: str, day: int, **extra) -> dict:
    return {"step": name, "does": does, "who": TOMAS, "at": GUILD, "from": day * DAY + 18 * 60,
            "to": day * DAY + 19 * 60, "state": "planned", **extra}


def test_the_same_person_seen_at_the_same_place_for_it_two_days_running_is_a_sign() -> None:
    from app.apps.rpg.rules.undertakings.steps import take

    steps = [_step("s2", "look_over", 2), _step("s3", "look_over", 3)]
    document = _begun(minute=2 * DAY + 19 * 60, steps=steps)
    first = take(_sim(document), U, steps[0], since=2 * DAY)
    [taken] = [change for change in first if isinstance(change, c.StepTaken)]
    assert taken.state == "done" and taken.hero_saw is True
    assert not [change for change in first if isinstance(change, c.UndertakingLearned)]  # once is nothing
    document = _at(_apply(document, first), 3 * DAY + 19 * 60)
    second = take(_sim(document), U, steps[1], since=3 * DAY)
    assert [(change.fact, change.value, change.how) for change in second
            if isinstance(change, c.UndertakingLearned)] == [("who", TOMAS, "seen"), ("where", GUILD, "seen")]
    assert finding.noticed(_sim(document), first) == [] and finding.noticed(_sim(document), second)[0].endswith(" again.")


def test_two_who_never_meet_seen_meeting_is_a_sign_and_the_hero_elsewhere_sees_nothing() -> None:
    from app.apps.rpg.rules.undertakings.steps import take

    meet = _step("s1", "recruit", 2, **{"with": ORIK})
    document = _begun(minute=2 * DAY + 19 * 60, steps=[meet], members=(TOMAS,))
    made = take(_sim(document), U, meet, since=2 * DAY)
    assert [(change.fact, change.value) for change in made if isinstance(change, c.UndertakingLearned)] == [
        ("who", TOMAS), ("who", ORIK)]
    [told] = finding.noticed(_sim(document), made)  # the turn says so, and nothing of what it is about
    assert told.startswith("You notice ") and "between themselves" in told
    away = _begun(hero_at="location:aurelia:arrival-grove", minute=2 * DAY + 19 * 60, steps=[meet], members=(TOMAS,))
    assert not [change for change in take(_sim(away), U, meet, since=2 * DAY)
                if isinstance(change, c.UndertakingLearned)]


# -- the card -----------------------------------------------------------------------------------------------------------

def test_what_ended_unlearnt_is_told_as_over_and_gives_nothing_away() -> None:
    """The Hollowmere playtest: "Something Fenwick Amory is up to. ... It was done. A teacher agreed." """
    document = _apply(_begun(), _learned(("who", TOMAS, "seen", "")))
    document = _apply(document, [c.UndertakingSettled(undertaking_id=U, result="worked", cause={"told": True}, day=3)])
    name = finding.person_name(_sim(document), TOMAS)
    assert card.told(_sim(document)) == [f"{name} had something in hand, and you never learned what. It was done."]
    assert card.cards(_sim(document))[0]["title"] == f"Something {name} was up to"


def test_the_card_gives_nothing_away_until_what_is_known_and_says_how_it_ended() -> None:
    document = _apply(_begun(), _learned(("who", TOMAS, "seen", ""), ("when", str(4 * DAY + 23 * 60), "overheard",
                                                                       TOMAS)))
    [shown] = card.cards(_sim(document))
    assert shown["title"] == f"Something {finding.person_name(_sim(document), TOMAS)} is up to"
    assert "break-in" not in json.dumps(shown) and "burgle" not in json.dumps(shown)
    assert shown["due"] == "in 2 days, at night" and shown["facts"][1]["from"].startswith("overheard from ")
    told = _apply(document, _learned(("what", "burgle", "listened", TOMAS)))
    assert card.cards(_sim(told))[0]["title"].endswith(": a break-in")
    over = _apply(told, [c.UndertakingSettled(undertaking_id=U, result="dropped", cause={"missed": TOMAS}, day=4)])
    [ended] = card.cards(_sim(over))
    assert ended["over"] == {"result": "It came to nothing.", "why": "One of them couldn't be there."}
    assert ended["due"] == ""


def test_what_is_in_hand_is_told_to_the_reading_as_far_as_the_hero_knows_it() -> None:
    document = _begun()
    assert card.in_hand(_sim(document)) == []  # there is a plan, and the hero has heard nothing of it
    document = _apply(document, _learned(("who", MIRI, "overheard", MIRI)))
    row, = card.in_hand(_sim(document))
    assert row == {"who": [finding.person_name(_sim(document), MIRI)], "hero": "not in it"}  # no Orik, no what or when
    document = _apply(document, _learned(("who", ORIK, "overheard", MIRI), ("what", "burgle", "overheard", MIRI)))
    row, = card.in_hand(_sim(document))
    assert len(row["who"]) == 2 and row["what"] == card.cards(_sim(document))[0]["title"].split(": ")[1]
    assert not {"when", "where"} & set(row)


def test_the_player_view_has_cards_only_for_what_the_hero_knows() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view

    assert "undertakings" not in player_session_view(_begun())
    shown = player_session_view(_apply(_begun(), _learned(("who", TOMAS, "seen", ""))))
    assert [row["title"] for row in shown["undertakings"]] == [card.cards(_sim(_apply(
        _begun(), _learned(("who", TOMAS, "seen", "")))))[0]["title"]]
    sent = json.dumps(shown, default=str)
    for secret in ("burgle", "pot:undertaking", '"window"', DEBT["id"], "break-in"):
        assert secret not in sent, secret


# -- what leaves the server ---------------------------------------------------------------------------------------------

def test_what_the_hero_learns_is_reported_and_the_rest_of_the_plan_is_not(monkeypatch) -> None:
    monkeypatch.setattr(finding, "_careless", lambda *_: False)
    made = _heard(_begun(), monkeypatch)
    shown = view.reported(made, before=None, after=None)
    assert {change.type for change in shown} == {"conversation_heard", "undertaking_learned"}
    from app.apps.rpg.rules.quest.story import public_change

    [heard] = [public_change(change) for change in shown if isinstance(change, c.ConversationHeard)]
    assert set(heard.plan) == {"speakers", "lead_speaker", "kind", "gist", "gave", "hushed"}
    assert U not in json.dumps(heard.model_dump(mode="json"))


def test_listening_is_a_turn_of_its_own_mechanic_with_its_time_and_a_bad_move_takes_none(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.rules import checks
    from app.apps.rpg.session.turn import run

    document, thread = _thread(monkeypatch)
    monkeypatch.setattr(checks, "check", _rolled("success"))
    taken = {}
    monkeypatch.setattr(run, "run_planned_turn", lambda session, **kwargs: taken.update(kwargs) or {"ok": True})
    ctx = SimpleNamespace(session_id="s", player_input="You listen closer.", trace_id="t")
    assert run.structured_turn(ctx, document, {"type": "undertaking", "move": "listen", "conversation_id": thread}) == {"ok": True}
    assert taken["planned"].mechanic == "undertaking" and taken["resolution"].minutes == checks.MINUTES
    assert [change.type for change in taken["resolution"].changes] == ["turn_counted", "time_advanced",
                                                                      "undertaking_learned"]
    refused = run.structured_turn(ctx, document, {"type": "undertaking", "move": "spoil"})
    assert refused["error"] == "undertaking_refused" and refused["status_code"] == 409
