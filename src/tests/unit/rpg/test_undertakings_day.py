"""The day itself, step 5 (docs/rpg/design/undertakings.md, section 11): windows with the hero in them, what the hero
believes is on, the haul, ``accomplice``, and ``revenge`` after its warning."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.undertakings import accomplice, card, choose, played, troubles, window
from app.apps.rpg.rules.undertakings.bent import Bent
from app.apps.rpg.rules.undertakings.kinds import revenge
from tests.unit.rpg.test_undertakings_finding import DEBT, U, _begun
from tests.unit.rpg.test_undertakings_law import GUILD, MIRI, ORIK, _apply, _at, _sim
from tests.unit.rpg.test_undertakings_moves import CAPTAIN, GROVE, WHAT, _in, _knows, _move, _out, _row, _there

DAY = 1440
START = 4 * DAY + 23 * 60  # the fixture's window: two hours at the guild
LAW = "faction:faction:meridian-crown"
POT = f"pot:{U}"


def _ready(hero_at: str = GUILD, *, part: bool = True) -> dict:
    """A burglary of the guild with ORIK alone in it, its window about to begin, ORIK there."""
    document = _knows(_begun(hero_at=hero_at, members=(ORIK,)), WHAT, ("where", GUILD, "seen", ""),
                      ("when", str(START), "overheard", ORIK))
    document = _in(document, ORIK) if part else document
    return _there(_at(document, START), ORIK)


def _done(monkeypatch, coins: int = 80) -> None:
    """The act as its kind's rules would commit it, with a guard of the law there who will tell of it."""
    from app.apps.rpg.rules.crime import others

    act = {"id": f"act:{U}", "kind": "theft", "law_id": LAW, "place_id": GUILD, "coins": coins, "minute": START,
           "day": 4, "undertaking": U, "victim": MIRI, "band": "success", "doers": [ORIK],
           "seen": [{"npc_id": CAPTAIN, "decision": "report_later", "due": START + 300}], "state": "unknown"}
    monkeypatch.setattr(others, "commit", lambda *_, **__: ([c.OtherActCommitted(act=act)], coins, "success"))


def _pot(document: dict, coins: int) -> dict:
    """What the act took, in its pot (moved there from the hero's purse, which the fixture has)."""
    return _apply(document, [c.PurseChanged(delta_copper=-coins, reason="test", counterparty=POT)])


def _character(**traits: int):
    return lambda *_: Bent({"caution": 3, "temper": 3, **traits})


# -- windows with the hero in them ----------------------------------------------------------------------------------

def test_in_it_and_there_at_its_start_the_window_opens_and_waits_for_the_hero() -> None:
    document = _ready()
    [opened] = window.settle(_sim(document), U, START, since=START)
    assert isinstance(opened, c.WindowOpened) and opened.how == "part"
    after = _apply(document, [opened])
    assert window.due(_sim(after), START, START + 1) == []  # not at its start any more: the hero's turn, or the end
    assert window.due(_sim(after), START, START + 120) == [(START + 119, U)]


def test_the_hero_does_it_with_them_takes_the_agreed_share_and_the_law_would_call_them_an_accomplice(
        monkeypatch) -> None:
    _done(monkeypatch)  # scenario 10
    document = _apply(_ready(), [c.WindowOpened(undertaking_id=U, how="part", minute=START)])
    done = _move(document, "act")
    assert not done.refused and done.lines[0].startswith("It is done, the break-in at ")
    assert "Miri Kestrel's strongbox. It has not been shared out yet." in done.lines[0]
    there = [change.did for change in done.changes if isinstance(change, c.HeroPartChanged)]
    assert there == [{"move": "there", "act": f"act:{U}", "coins": 80}]
    [mine] = [change for change in done.changes if isinstance(change, c.ActCommitted)]
    assert (mine.kind, mine.present, mine.decisions[0]["decision"]) == ("accomplice", [CAPTAIN], "report_later")
    after = _pot(_apply(document, done.changes), 80)
    share = _move(after, "take_share")
    assert [change.delta_copper for change in share.changes if isinstance(change, c.PurseChanged)] == [40]
    assert not [change for change in share.changes if isinstance(change, c.ActCommitted)]  # one offence, not two
    assert _move(_apply(after, share.changes), "take_share").lines == ["You have had your part of it."]


def test_a_rope_bought_without_knowing_what_for_is_no_offence() -> None:
    document = _apply(_begun(members=(ORIK,)), [  # scenario 11: helped on day 1, learned what on day 2
        c.HeroPartChanged(undertaking_id=U, part="taking_part", did={"move": "help", "step": "s4"}, day=1)])
    assert accomplice.deeds(_sim(document), _row(document)) == []
    knew = _apply(_knows(document, WHAT), [
        c.HeroPartChanged(undertaking_id=U, part="taking_part", did={"move": "help", "step": "s5"}, day=2)])
    assert [one["step"] for one in accomplice.deeds(_sim(knew), _row(knew))] == ["s5"]


def test_having_informed_clears_what_came_before_and_being_there_but_not_a_share_taken_after() -> None:
    document = _knows(_begun(members=(ORIK,)), WHAT)  # scenarios 12 and 13
    did = [{"move": "help", "step": "s4"}, {"move": "inform", "with": CAPTAIN}, {"move": "there", "coins": 80}]
    document = _apply(document, [c.HeroPartChanged(undertaking_id=U, part="taking_part", did=one, day=3)
                                 for one in did])
    assert accomplice.deeds(_sim(document), _row(document)) == []
    shared = accomplice.deeds(_sim(document), _row(document), [{"move": "take_share", "coins": 40, "day": 4}])
    assert [one["move"] for one in shared] == ["take_share"]
    act = {"law_id": LAW, "place_id": GUILD, "victim": MIRI, "coins": 80, "band": "success",
           "seen": [{"npc_id": CAPTAIN, "decision": "report_later"}]}
    [mine] = accomplice.offence(_sim(document), _row(document), act=act, minute=START,
                                extra=[{"move": "take_share", "day": 4}])
    assert mine.kind == "accomplice" and mine.present == []  # nobody saw the share taken


def test_in_it_and_away_they_wait_to_the_end_then_a_careful_leader_calls_it_off_and_a_bold_one_goes_on(
        monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    document = _ready(hero_at=GROVE)
    [waiting] = window.settle(_sim(document), U, START, since=START)
    assert isinstance(waiting, c.PlanChanged) and waiting.window["hero_away"] is True
    late = _at(_apply(document, [waiting]), START + 119)
    monkeypatch.setattr(bent, "character_of", _character(caution=4))
    called = window.settle(_sim(late), U, START + 119, since=START)
    assert [(type(change).__name__, getattr(change, "what", "")) for change in called][:1] == [
        ("DoubtRaised", "absent")]
    assert [change.cause for change in called if isinstance(change, c.UndertakingSettled)] == [{"hero_absent": True}]
    _done(monkeypatch)
    monkeypatch.setattr(bent, "character_of", _character(caution=1))
    went = window.settle(_sim(late), U, START + 119, since=START)
    assert [change.result for change in went if isinstance(change, c.UndertakingSettled)] == ["worked"]
    assert any(isinstance(change, c.DoubtRaised) and change.what == "absent" for change in went)


def test_a_hero_who_leaves_it_while_it_waits_for_them_leaves_no_window_open_for_ever() -> None:
    document = _apply(_ready(), [c.WindowOpened(undertaking_id=U, how="part", minute=START)])
    left = _at(_out(document), START + 119)
    [put_off] = window.settle(_sim(left), U, START + 119, since=START)  # standing there, no longer in it: missed
    assert isinstance(put_off, c.PlanChanged) and "open" not in put_off.window
    assert put_off.window["from"] > START + 119
    away = _at(_out(_apply(_ready(hero_at=GROVE), [c.PlanChanged(undertaking_id=U, window={
        **_row(_ready())["window"], "hero_away": True}, by="rules")])), START + 119)
    assert window.due(_sim(away), START + 119, START + 120) == [(START + 119, U)]
    assert not any(isinstance(change, c.PlanChanged) and change.window.get("hero_away")
                   for change in window.settle(_sim(away), U, START + 119, since=START))


def test_a_hero_on_the_road_through_its_start_is_not_at_its_place() -> None:
    [waiting] = window.settle(_sim(_ready()), U, START, since=START, on_road=True)
    assert isinstance(waiting, c.PlanChanged) and waiting.window["hero_away"] is True


def test_a_journey_through_its_start_leaves_them_waiting_for_the_hero_and_a_wait_there_opens_it() -> None:
    from app.apps.rpg.session.turn.world_tick import world_tick

    document = _at(_ready(), START - 30)
    walked, _, _ = world_tick(document, minutes=60, turn_key="road", on_road=60)
    assert not [change for change in walked if isinstance(change, c.WindowOpened)]
    assert [change.window["hero_away"] for change in walked if isinstance(change, c.PlanChanged)] == [True]
    waited, _, _ = world_tick(document, minutes=60, turn_key="wait")
    assert [change.how for change in waited if isinstance(change, c.WindowOpened)] == ["part"]


def test_only_a_lawless_plan_can_be_stopped_or_told_to_the_watch() -> None:
    document = _ready(part=False)
    lawful = _apply(document, [c.HeroPartChanged(undertaking_id=U, part="none",
                                                 did={"move": "be_there", "at": GUILD, "when": START}, day=4),
                               c.WindowOpened(undertaking_id=U, how="in_wait", minute=START)])
    lawful["simulation_state"]["undertakings"]["live"][U]["kind"] = "venture"
    assert _move(lawful, "stop").lines == ["There is nothing in it to stop."]
    assert _move(lawful, "inform", target=CAPTAIN).lines == ["There is nothing in it for the watch."]


def test_lying_in_wait_the_hero_stops_them_in_the_act_sees_who_and_they_hold_it_against_the_hero() -> None:
    document = _ready(part=False)
    meant = _move(document, "be_there")
    assert [change.did["move"] for change in meant.changes] == ["be_there"]
    document = _apply(document, meant.changes)
    assert played.role(_row(document)) == "in_wait"
    [opened] = window.settle(_sim(document), U, START, since=START)
    assert opened.how == "in_wait"
    document = _apply(document, [opened])
    stopped = _move(document, "stop")
    assert [(change.result, change.cause) for change in stopped.changes if isinstance(change, c.UndertakingSettled)] \
        == [("failed", {"act": f"act:{U}", "stopped": "hero"})]
    assert [(change.fact, change.value, change.how) for change in stopped.changes
            if isinstance(change, c.UndertakingLearned)] == [("who", ORIK, "seen")]
    [grudge] = [change.trouble for change in stopped.changes if isinstance(change, c.TroubleBegan)]
    assert (grudge["who"], grudge["about"], grudge["cause"]["depth"]) == (ORIK, "hero", 1)
    assert "stopped" in card.WHY_ENDED
    assert not _move(_apply(document, stopped.changes), "act").lines[0].startswith("It is done")


def test_lying_in_wait_and_doing_nothing_the_hero_sees_it_done_at_the_end(monkeypatch) -> None:
    _done(monkeypatch)
    document = _apply(_ready(part=False), [c.HeroPartChanged(undertaking_id=U, part="none",
                                                              did={"move": "be_there", "at": GUILD, "when": START},
                                                              day=4),
                                           c.WindowOpened(undertaking_id=U, how="in_wait", minute=START)])
    end = window.settle(_sim(_at(document, START + 119)), U, START + 119, since=START)
    assert [change.result for change in end if isinstance(change, c.UndertakingSettled)] == ["worked"]
    assert [(change.value, change.how) for change in end if isinstance(change, c.UndertakingLearned)] == [
        (ORIK, "seen")]
    assert not [change for change in end if isinstance(change, c.ActCommitted)]  # watching is no offence


def test_in_it_there_at_the_end_and_doing_nothing_the_hero_only_watches(monkeypatch) -> None:
    _done(monkeypatch)
    document = _apply(_ready(), [c.WindowOpened(undertaking_id=U, how="part", minute=START)])
    end = window.settle(_sim(_at(document, START + 119)), U, START + 119, since=START)
    assert [change.result for change in end if isinstance(change, c.UndertakingSettled)] == ["worked"]
    assert not [change for change in end if isinstance(change, c.HeroPartChanged)]  # no part in the act itself


def test_a_be_there_for_a_window_since_put_off_is_no_longer_meant() -> None:
    meant = _apply(_ready(part=False), [c.HeroPartChanged(undertaking_id=U, part="none",
                                                          did={"move": "be_there", "at": GUILD, "when": START},
                                                          day=4)])
    window_now = _row(meant)["window"]
    later = _apply(meant, [c.PlanChanged(undertaking_id=U, window={
        **window_now, "from": START + 2 * DAY, "to": START + 2 * DAY + 120, "put_off": 1}, by="rules")])
    assert (played.role(_row(meant)), played.role(_row(later))) == ("in_wait", "")


def test_the_whole_bag_is_a_theft_from_them_and_each_holds_their_part_against_the_hero(monkeypatch) -> None:
    _done(monkeypatch)
    document = _apply(_ready(), [c.WindowOpened(undertaking_id=U, how="part", minute=START)])
    after = _pot(_apply(document, _move(document, "act").changes), 80)
    bag = _move(after, "take_bag")
    assert [change.delta_copper for change in bag.changes if isinstance(change, c.PurseChanged)] == [80]
    assert [change.part for change in bag.changes if isinstance(change, c.HeroPartChanged)] == ["left"]
    [grudge] = [change.trouble for change in bag.changes if isinstance(change, c.TroubleBegan)]
    assert (grudge["sum"], grudge["cause"]["from"]) == (80, "took_bag")


# -- what the hero believes is on ------------------------------------------------------------------------------------

def test_a_wait_stops_at_the_time_the_hero_believes_not_the_real_one() -> None:
    from app.apps.rpg.session.turn.resolution import _expected_within

    document = _at(_ready(), START - 600)
    assert played.expected_at(_sim(document), START - 600) == START
    assert _expected_within(document, 24 * 60) == 600
    assert _expected_within(document, 300) == 0  # it isn't reached in a short wait
    false = _knows(document, ("when", str(START + DAY), "told", ORIK))  # a false day, told as true (scenario 14)
    assert played.expected_at(_sim(false), START - 600) == START + DAY
    ended = _apply(false, [c.UndertakingSettled(undertaking_id=U, result="dropped", cause={"hero_absent": True},
                                                day=4), c.UndertakingEnded(undertaking_id=U, day=4)])
    assert played.expected_at(_sim(ended), START + 600) == START + DAY  # its real night passed without them
    seen = _apply(false, [c.HeroPartChanged(undertaking_id=U, part="taking_part", did={"move": "there", "coins": 0},
                                            day=4)])
    assert played.expected_at(_sim(seen), START + 600) is None  # they saw it done
    turned = _apply(false, [c.UndertakingSettled(undertaking_id=U, result="stopped", cause={"turned": ORIK}, day=3),
                            c.UndertakingEnded(undertaking_id=U, day=3)])
    assert played.expected_at(_sim(turned), START - 600) is None  # they ended it themselves
    stranger = _at(_ready(part=False), START - 600)
    assert played.expected_at(_sim(stranger), START - 600) is None  # neither in it nor meaning to be there


# -- revenge, after its warning --------------------------------------------------------------------------------------

def _grudged(document: dict, depth: int = 1) -> tuple[dict, dict]:
    trouble = {"id": "trouble:5:o:took_bag:x", "who": ORIK, "kind": "wronged", "about": "hero", "sum": 80,
               "cause": {"from": "took_bag", "undertaking": U, "depth": depth}, "since": 5}
    return _apply(document, [c.TroubleBegan(trouble=trouble)]), trouble


def test_a_wrong_against_the_hero_is_taken_up_without_waiting_out_the_rest_or_the_days_roll(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character(temper=5))
    document, trouble = _grudged(_begun(members=(MIRI,)))
    document["simulation_state"]["undertakings"]["rested"][ORIK] = 5
    fit = choose._candidates(_sim(document), "location:aurelia:starfall-village", [ORIK], 6, never=set(), recent={},
                             at_once=True)
    assert [(npc, row["id"], module.KIND) for _, npc, row, module, _ in fit] == [(ORIK, trouble["id"], "revenge")]
    assert revenge.takes(_sim(document), trouble) and not revenge.takes(_sim(document), {**trouble, "about": ""})
    deep, _ = _grudged(_begun(members=(MIRI,)), depth=3)
    assert not revenge.takes(_sim(deep), {**trouble, "cause": {"depth": 3}})


def _avenging(document: dict, *, asked: bool) -> dict:
    document, trouble = _grudged(document)
    row = {"id": "undertaking:6:0", "kind": "revenge", "settlement": "location:aurelia:starfall-village",
           "members": [{"npc_id": ORIK, "role": "leader"}], "why": {"trouble": trouble["id"]},
           "aim": {"against": "hero", "form": "name"}, "pot": "pot:undertaking:6:0",
           "steps": [{"step": "s1", "does": "ask_about", "who": ORIK, "at": GUILD, "from": 6 * DAY + 1080,
                      "to": 6 * DAY + 1140}],
           "window": {"at": GUILD, "from": 8 * DAY + 1080, "to": 8 * DAY + 1140, "ways": {}}, "since": 6}
    document = _apply(document, [c.UndertakingBegan(undertaking=row)])
    if asked:
        document = _apply(document, [c.StepTaken(undertaking_id="undertaking:6:0", step_id="s1", state="done",
                                                 minute=6 * DAY + 1140)])
    return document


def test_revenge_gives_its_sign_first_and_blackens_the_heros_name_only_after_it() -> None:
    quiet = _avenging(_begun(members=(MIRI,)), asked=False)
    assert revenge.warned(_sim(quiet)) == ([], [])  # nothing asked yet: no word of it
    asked = _at(_avenging(_begun(members=(MIRI,)), asked=True), 7 * DAY + 22 * 60)
    before = revenge.at_window(_sim(asked), _sim(asked)["undertakings"]["live"]["undertaking:6:0"], 8 * DAY + 1080,
                               8 * DAY + 1080)
    assert [type(change).__name__ for change in before] == ["PlanChanged"]  # no sign yet: put off a day
    told, lines = revenge.warned(_sim(asked))
    assert [(change.fact, change.how) for change in told] == [("who", "word"), ("what", "word")]
    assert "has been asking about you" in lines[0]
    signed = _apply(asked, told)
    row = _sim(signed)["undertakings"]["live"]["undertaking:6:0"]
    done = revenge.at_window(_sim(signed), row, 8 * DAY + 1080, 8 * DAY + 1080)
    [word] = [change.word for change in done if isinstance(change, c.WordMade)]
    assert (word["actor"], word["act"], word["true"]) == ("hero", "broke_word", True)  # they did take the bag
    assert "undertaking" not in word["id"]
    assert [change.how for change in done if isinstance(change, c.TroubleSettled)] == ["answered"]


def test_a_plan_aimed_at_the_hero_cannot_be_joined_waited_for_or_stopped() -> None:
    from app.apps.rpg.rules.undertakings import moves

    document = _there(_avenging(_begun(members=(MIRI,)), asked=True), ORIK)
    document = _apply(document, [c.UndertakingLearned(undertaking_id="undertaking:6:0", fact=fact, value=value,
                                                      how="word", source=ORIK, day=7)
                                 for fact, value in (("who", ORIK), ("what", "revenge"), ("where", GUILD),
                                                     ("when", str(8 * DAY + 1080)))])
    refused = {name: moves.move(_sim(document), name, undertaking_id="undertaking:6:0", target=ORIK, turn_key="t")
               for name in ("be_there", "ask_in", "stop")}
    assert all(made.refused and not made.changes for made in refused.values())
    assert [refused[name].lines for name in ("be_there", "ask_in", "stop")] == [
        ["It is aimed at you."], ["It is aimed at you."], ["There is nothing in it to stop."]]
    row = _sim(document)["undertakings"]["live"]["undertaking:6:0"]
    assert played.role({**row, "hero": {"part": "taking_part"}}) == ""


def test_paying_back_what_was_taken_mends_the_wrong_and_ends_the_revenge() -> None:
    document = _there(_apply(_at(_avenging(_begun(members=(MIRI,)), asked=True), 7 * DAY + 22 * 60), revenge.warned(
        _sim(_at(_avenging(_begun(members=(MIRI,)), asked=True), 7 * DAY + 22 * 60)))[0]), ORIK)
    from app.apps.rpg.rules.undertakings import moves

    paid = moves.move(_sim(document), "answer_need", undertaking_id="undertaking:6:0", target=ORIK, turn_key="t")
    assert not paid.refused, paid.lines
    assert [change.delta_copper for change in paid.changes if isinstance(change, c.PurseChanged)] == [-80]
    assert [change.cause for change in paid.changes if isinstance(change, c.UndertakingSettled)] == [
        {"need_answered": "trouble:5:o:took_bag:x"}]


def test_a_chain_of_harms_goes_at_most_two_deep() -> None:
    document, _ = _grudged(_begun(), depth=2)
    deep = {**_row(document), "why": {"trouble": "trouble:5:o:took_bag:x"}}
    assert troubles.grudge(_sim(document), deep, MIRI, why="threat", day=6, key="k") == []
    shallow = {**_row(document), "why": {"trouble": DEBT["id"]}}
    assert troubles.grudge(_sim(document), shallow, MIRI, why="threat", day=6, key="k")[0].trouble["cause"][
        "depth"] == 1


def test_the_report_never_says_a_window_opened_and_carries_the_heros_part_and_share(monkeypatch) -> None:
    import json

    from app.apps.rpg.rules.undertakings import view

    document = _ready()
    opened = window.settle(_sim(document), U, START, since=START)
    assert view.reported(opened, before=document, after=_apply(document, opened)) == []
    _done(monkeypatch)
    document = _apply(document, opened)
    done = _move(document, "act").changes
    shown = view.reported(done, before=document, after=_apply(document, done))
    assert {change.type for change in shown} == {"hero_part_changed", "act_committed"}  # the hero's own
    assert "pot:" not in json.dumps([change.model_dump() for change in shown])
