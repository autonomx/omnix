"""The main story's cases from its review rounds: a thread never stuck, never leaking, never told too early
(main-story.md; the engine itself is in test_story_arc.py).
"""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.arc import acts
from app.apps.rpg.foundation.state import arc_book as threads
from app.apps.rpg.rules.arc.clock import ground_changes
from app.apps.rpg.rules.arc.setup import MAIN_THREAD, begin_main_story, checked_main_story, withheld_offers
from app.apps.rpg.rules.arc.turn import arc_turn
from app.apps.rpg.rules.arc.view import public_arc_change, stories_view
from app.apps.rpg.rules.later import FactPass
from app.apps.rpg.rules.quest import story
from app.apps.rpg.session.turn.turn_world import facts_lead_on
from tests.unit.rpg.story_arc_campaign import (
    BRINDLE, DAY, GROVE, LIORA, MAIN_STORY, MALREC, ORIK, TRUTHS, VILLAGE, _act, _apply, _begun, _clock, _complete,
    _days, _document, _fold, _led, _main, _quest, _refused, _side, _sim, _told_on_the_last_turn)

# -- review round 1: a thread never stuck, never leaking (Q-115, section 2, Redaction) ---------------------------

PRESSURE = "pressure:roads:starfall-march"


def test_every_arc_prompt_renders() -> None:
    from app.apps.rpg.narration.game_master import arc_call

    for template in (arc_call._ACT, arc_call._START, arc_call._MOVE, arc_call._SEQUEL, arc_call._GROW):
        assert '"dormant_until"' in template.format() or template is not arc_call._ACT
    for template in (arc_call._ACT, arc_call._START):  # the example the model copies keeps the act's own rules
        rendered = template.format()
        assert '"giver": "npc id", "scope": "personal"' in rendered
        assert '"creatures": [], ' in rendered and '"damage_max"' not in rendered
        assert '{"kind": "talk", "subject": "clerk", "about": ["ledger"]}]}' in rendered  # a talk's own way
        assert '"conditions": [{"kind": "check", "subject": "persuade", "target": "clerk"}]}' in rendered
        assert '"reveals": [], ' in rendered and "An act has 3 to 5 stages" in rendered
        assert '"standing"' not in rendered.split('"endings"')[1].split("]}")[0]  # the example ending is Personal
        assert "PACING" in rendered and "THREAD.acts[].stakes" in rendered  # the sample's pace, stakes not repeated
        assert "Once two acts share a shape" in rendered and "an id of GIVERS" in rendered
        assert "\"revealed\" (the truth came out)" in rendered  # the rules' own facts, named so none is set


@pytest.mark.parametrize("pair", [
    ({"kind": "talk", "subject": LIORA}, {"kind": "talk", "subject": ORIK}),  # two talks are two turns
    ({"kind": "give", "subject": "item:gateborn-compass", "target": ORIK}, {"kind": "talk", "subject": LIORA}),
    ({"kind": "check", "subject": "persuade", "target": ORIK},
     {"kind": "give", "subject": "item:gateborn-compass", "target": ORIK}),
    ({"kind": "defeat", "subject": "creature:echo-wolf"}, {"kind": "check", "subject": "notice"})])  # a fight: no check
def test_an_acts_way_does_one_thing_on_a_turn(pair) -> None:
    package = _act(1, "personal")
    package["stages"][2]["ways"][0]["conditions"] = list(pair)
    assert "one mechanic" in _refused(_begun(), 1, package)


def test_a_package_reads_the_rules_own_story_facts_and_never_sets_them() -> None:
    for name in ("revealed", "ending"):  # set early, "revealed" would pass the truth off as told
        package = _act(1, "personal")  # its reveal stage is the first
        package["stages"][1]["ways"][0]["sets"] = [{"fact": name, "value": True}]
        assert "the rules' own fact" in _refused(_begun(), 1, package)
    package = _act(1, "personal")
    package["stages"][0]["ways"][0]["sets"].append({"fact": "ending", "value": True})  # never, even there
    assert "the rules' own fact" in _refused(_begun(), 1, package)


def test_a_reveal_stage_way_that_says_the_truth_came_out_loses_only_that_line() -> None:
    package = _act(1, "personal")  # what the rules set as the way is taken: dropped, the act folds
    package["stages"][0]["ways"][0]["sets"].append({"fact": "revealed", "value": True})
    document, folded = _fold(_begun(), 1, package)
    quest_id = next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked))
    assert _quest(document, quest_id)["steps"][0]["sets"] == [{"fact": "arc:main-1:asked-1", "value": True}]


def test_an_act_reads_that_its_truth_came_out_once_its_reveal_stage_is_done() -> None:
    out = {"kind": "fact", "subject": "revealed"}
    read = _act(1, "personal", endings=[{"title": "Out in the open", "when": {"revealed": True}, "told": "Everyone knows."},
                                        {"title": "Unknown", "told": "The carts stay a mystery."}])
    read["stages"][1]["ways"][0]["conditions"].append(out)  # stage 2, after the reveal stage (the first)
    _fold(_begun(), 1, read)
    early = _act(1, "personal", reveal_stage=1)  # read on the reveal stage's own turn: not yet out
    early["stages"][1]["ways"][0]["conditions"].append(out)
    assert "which nothing sets first" in _refused(_begun(), 1, early)


def test_an_ending_reads_the_truth_told_on_the_acts_last_turn() -> None:
    from app.apps.rpg.rules.quest.arrival import quest_rewards
    from app.apps.rpg.rules.quest.progress import quest_progress

    document, folded = _fold(_begun(), 1, _told_on_the_last_turn())
    quest_id = next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked))
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available"),
                                 c.QuestStatusChanged(quest_id=quest_id, status="active")])
    _quest(document, quest_id)["progress"] = {"stage": 2}
    simulation = _sim(document)
    changes, _ = quest_progress(simulation, [c.DialogueExchanged(npc_id=LIORA)],
                                lambda quest: quest_rewards(simulation, quest))
    ended = [change.value for change in changes if isinstance(change, c.FactSet)
             and change.fact_id == story.ending_fact(quest_id)]
    assert ended == [_quest(document, quest_id)["endings"][0]["key"]]  # "Out in the open", not the fallback


def test_the_act_writer_may_send_the_hero_to_the_givers_it_is_shown() -> None:
    document = _begun()
    simulation = document["simulation_state"]
    givers = acts.act_givers(simulation, _main(document))
    assert LIORA in givers and ORIK in givers
    for giver in givers:  # every one passes the fold's own check
        _fold(_begun(), 1, _act(1, "personal", giver=giver))


def test_the_givers_shown_leave_out_the_hidden_the_unrecorded_and_the_unrevealed_force() -> None:
    document = _begun()
    simulation = document["simulation_state"]
    world = simulation["world_model"]
    world["npcs"][ORIK]["hidden"] = True  # kept from the hero
    world.setdefault("routines", []).append({"npc_id": "npc:no-row", "schedule": [{"location_id": GROVE}]})
    world["npcs"][MALREC]["location_id"] = world["npcs"][LIORA]["location_id"]  # the force's leader, close by
    givers = acts.act_givers(simulation, _main(document))
    assert LIORA in givers and not {ORIK, "npc:no-row", MALREC} & set(givers)
    assert "giver is the story's force" in _refused(_begun_with_malrec_near(), 1, _act(1, "personal", giver=MALREC))


def test_the_unrevealed_force_works_against_the_hero_again_and_stays_off_the_cards() -> None:
    def against(summary: str) -> list[dict]:
        return [{"npc": MALREC, "summary": summary, "beats": [{"chance": 0.5, "rumour": "Grey men count carts."}]}]

    document, folded = _fold(_begun(), 1, _act(1, "personal", opposition=against("Bleed the mill")))
    document, _ = _complete(document, next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked)),
                            revision=1)
    document, folded = _fold(document, 2, _act(2, "local", opposition=against("Bleed the mill again")))  # it returns
    document, _ = _complete(document, next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked)),
                            revision=2)
    assert "force" not in threads.revealed(_main(document))
    assert MALREC in [entry.get("person") for entry in _main(document)["record"]]  # recorded as returning
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="link")])  # the card is shown
    cards = stories_view(_sim(document))
    assert cards and "Malrec" not in json.dumps(cards)  # its person entry stays off the player's record
    shown = [entry.get("person") for card in cards for entry in card.get("record") or () if entry.get("kind") == "person"]
    assert shown and MALREC not in shown and set(shown) <= {LIORA, ORIK}


def _begun_with_malrec_near() -> dict:
    document = _begun()
    world = document["simulation_state"]["world_model"]
    world["npcs"][MALREC]["location_id"] = world["npcs"][LIORA]["location_id"]
    return document


def test_an_acts_way_does_one_thing_on_a_turn_and_the_rest_are_states() -> None:
    document = _begun()
    there = _act(1, "personal")  # a talk where the hero stands: one mechanic and a state
    there["stages"][2]["ways"][0]["conditions"] = [{"kind": "talk", "subject": LIORA}, {"kind": "reach", "subject": GROVE}]
    _fold(document, 1, there)


def test_the_writers_world_names_the_ids_a_price_effect_takes() -> None:
    from app.apps.rpg.narration.game_master.story_call import _context
    from app.apps.rpg.rules.quest import story_package as _package

    world = _context(_begun())["WORLD"]
    assert world["regions"] and all(key.startswith("region:") for key in world["regions"])
    assert world["sellers"] and all(row["name"] for row in world["sellers"].values())
    region, seller = next(iter(world["regions"])), next(iter(world["sellers"]))
    package = type("Package", (), {"simulation": _begun()["simulation_state"]})()
    for effect in ({"price": {"region": region, "percent": 5}}, {"price": {"provider": seller, "percent": -5}}):
        assert _package.act_effect(package, effect)["price"]["percent"] == effect["price"]["percent"]


def test_an_acts_effect_closes_no_quest_the_hero_has_taken_up() -> None:
    from app.apps.rpg.rules.quest import story_package as _package

    def closing(status: str) -> dict:
        quests = {"quests": [{"quest_id": "quest:finale", "status": status}]}
        package = type("Package", (), {"simulation": {"quest_state": quests}})()
        return _package.act_effect(package, {"quest": {"closes": "quest:finale"}})

    assert closing("available") == {"quest": {"closes": "quest:finale"}}
    for status in ("active", "inactive", "awaiting_chapter"):
        with pytest.raises(_package.Refused, match="taken up"):
            closing(status)


def test_the_act_writer_sees_each_earlier_acts_stakes() -> None:
    from app.apps.rpg.narration.game_master.arc_call import thread_view

    document, _ = _fold(_begun(), 1, _act(1, "personal"))
    simulation = document["simulation_state"]
    seen = thread_view(simulation, _main(document), act=2)["acts"]
    assert [entry["stakes"] for entry in seen] == [_act(1, "personal")["stakes"]] and seen[0]["stakes"]
    people = simulation["world_model"]["npcs"]
    view = thread_view(simulation, _main(document), act=2)
    assert view["people"][ORIK] == people[ORIK]["description"][:240]  # who they are, kept act to act, once each


def test_an_act_refused_in_its_own_timeline_stalls_the_thread_and_the_next_day_asks_again() -> None:
    document = _begun()
    refused = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": 0,
                                       "package": _act(1, "national")})  # act 1 is never National
    document = _apply(document, refused.changes)
    assert _main(document)["status"] == "stalled"
    document = _days(document, 1, revision=3)
    assert _main(document)["wanted"]["act"]["revision"] == 3  # a new key: the job is asked again


def test_a_job_lost_to_an_undone_turn_is_asked_again_under_a_new_key_a_day_later() -> None:
    from app.apps.rpg.narration.game_master.arc_call import jobs_wanted

    document = _begun()  # act 1 wanted at revision 0; say its job ran, and the turn that folded it was undone
    before = {key for _, _, _, key in jobs_wanted(document)}
    document = _days(document, 1, revision=5)
    row = _main(document)
    assert (row["status"], row["wanted"]["act"]["revision"]) == ("running", 5)
    assert {key for _, _, _, key in jobs_wanted(document)} - before == {f"{MAIN_THREAD}:act:1:5"}
    same = _days(document, 1, revision=5)  # this turn's own revision: the same key, nothing asked twice
    assert _main(same)["wanted"]["act"]["revision"] == 5


def test_a_sequel_that_failed_or_was_refused_is_asked_again_daily_and_its_offer_shows_on_the_card() -> None:
    from app.apps.rpg.rules.arc.choices import fold_sequel

    document = _apply(_begun(), [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done."),
                                 c.ArcJobWanted(thread_id=MAIN_THREAD, job="sequel", act=0, revision=0, minute=0)])
    sequel = {"title": "After the Tithe", "premise": "The carters still refuse.", "question": "Who feeds the March?",
              "force": {"id": MALREC}}
    naming = fold_sequel(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": sequel,
                                    "offer": "Archon Malrec stirs again."})
    assert naming.refused and "does not know" in naming.refused
    document = _days(document, 1, revision=4)  # the model failed, or its offer was refused: asked again
    assert _main(document)["wanted"]["sequel"]["revision"] == 4
    offered = fold_sequel(document, {"thread_id": MAIN_THREAD, "revision": 4, "throughline": sequel,
                                     "offer": "The carters of the March have not stopped refusing."})
    document = _apply(document, offered.changes)
    waiting = stories_view(_sim(document))  # the link was never revealed: a bare card, its offer and its choices
    assert waiting == [{"id": MAIN_THREAD, "main": True, "status": "waiting", "waiting": True, "title": "", "record": [],
                        "choices": ["begin", "decline"], "offer": "The carters of the March have not stopped refusing."}]


def test_a_hidden_stalled_thread_offers_its_choices_without_a_word_of_itself() -> None:
    document = _side(_begun())
    for day in range(3):
        wanted = threads.thread(_sim(document), "side-1")["wanted"]["act"]
        failed = acts.fold_act(document, {"thread_id": "side-1", "act": 1, "revision": wanted["revision"], "failed": True})
        document = _days(_apply(document, failed.changes), 1, revision=day + 1)
    cards = stories_view(_sim(document))
    assert [(card["id"], card["choices"]) for card in cards] == [("side-1", ["retry", "let_go"])]
    assert "Badge" not in json.dumps(cards) and "Rhea" not in json.dumps(cards)


def test_neglect_counts_again_from_a_stage_done_at_the_cap_and_never_without_an_open_act() -> None:
    document = _side(_begun())
    document, folded = _fold(document, 1, _act(1, "regional"), thread_id="side-1")
    quest_id = folded[-2].quest_id
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available")])
    document = _days(document, 20)  # ground 8
    document = _apply(document, [c.ArcProgressed(thread_id="side-1", minute=_sim(document)["environment"]["absolute_minutes"])])
    document = _days(document, 13)
    assert threads.thread(_sim(document), "side-1")["status"] == "running"  # 13 days since the stage, not 33 at 8
    document = _days(document, 1)
    assert threads.thread(_sim(document), "side-1")["faded"] == "neglected"
    between = _side(_begun())  # no act yet (being written): nothing to neglect, however long at 8
    between = _apply(between, [c.ArcGroundChanged(thread_id="side-1", delta=8, reason="t", at_cap_since=0, minute=0)])
    assert threads.thread(_sim(_days(between, 20)), "side-1")["status"] == "running"


def _crossing_side(document: dict) -> dict:
    return _apply(_side(document), [c.ArcDormant(thread_id="side-1", until={"thread_fact": threads.thread_fact(
        MAIN_THREAD, "asked-1"), "value": True}, minute=0)])


def test_a_crossing_says_nothing_of_the_other_threads_unrevealed_names_and_shows_without_its_changes() -> None:
    document = _crossing_side(_begun())
    rhea = threads.force_names(_sim(document), threads.thread(_sim(document), "side-1"))[0]
    crossing = {"thread": "side-1", "changes": [{"fact": threads.thread_fact(MAIN_THREAD, "asked-1")}]}
    assert "does not know" in _refused(document, 1, _act(1, "personal", crosses=[{**crossing, "through": f"{rhea}'s badge"}]))
    document, folded = _fold(document, 1, _act(1, "personal", crosses=[{**crossing, "through": "Orik's ledger"}]))
    quest_id = folded[-2].quest_id
    assert _quest(document, quest_id)["crossings_waiting"][0]["through"] == "Orik's ledger"
    document, ended = _complete(document, quest_id, revision=1)  # the act sets the fact the side thread sleeps on
    crossed = [change for change in ended if isinstance(change, c.ArcCrossed)]
    assert [(change.thread_ids, change.quest_id) for change in crossed] == [([MAIN_THREAD, "side-1"], quest_id)]
    assert threads.thread(_sim(document), "side-1")["status"] == "running"
    entry = next(entry for entry in threads.thread(_sim(document), "side-1")["record"] if entry["kind"] == "crossing")
    assert entry["changes"]  # kept for the writers
    from app.apps.rpg.rules.arc.view import _player_record

    hidden_main = _player_record(_apply(document, [c.ArcRevealed(thread_id="side-1", part="link", link="A badge")])
                                 ["simulation_state"], threads.thread(_sim(document), "side-1"))
    assert not [item for item in hidden_main if item["kind"] == "crossing"]  # the main thread is still hidden
    both = _apply(document, [c.ArcRevealed(thread_id=thread_id, part="link", link="A link")
                             for thread_id in ("side-1", MAIN_THREAD)])
    shown = _player_record(_sim(both), threads.thread(_sim(both), "side-1"))
    assert [item for item in shown if item["kind"] == "crossing"][0] == {
        "kind": "crossing", "threads": [MAIN_THREAD, "side-1"], "through": "Orik's ledger", "quest_id": quest_id}


def test_a_wake_set_off_by_something_else_credits_no_act() -> None:
    document = _crossing_side(_begun())
    crossing = {"thread": "side-1", "through": "Orik's ledger",
                "changes": [{"fact": threads.thread_fact(MAIN_THREAD, "asked-1")}]}
    document, folded = _fold(document, 1, _act(1, "personal", crosses=[crossing]))
    fact = threads.thread_fact(MAIN_THREAD, "asked-1")
    document = _apply(document, [c.FactSet(fact_id=fact, value=True, source="game_master")])
    more, _ = arc_turn(_sim(document), [], revision=2)
    assert any(isinstance(change, c.ArcWoke) for change in more)
    assert not any(isinstance(change, c.ArcCrossed) for change in more)


def test_the_report_keeps_the_ground_a_move_fired_at_and_the_finale_flag_in() -> None:
    move = public_arc_change(c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=9, revision=1, minute=0))
    linked = public_arc_change(c.ArcActLinked(thread_id=MAIN_THREAD, quest_id="q", act=7, scope="epic", finale=True,
                                              replaces=True, title="The End"))
    assert (move.act, linked.finale, linked.replaces, linked.scope, linked.title) == (0, False, False, "personal", "")


def test_a_woven_story_that_names_the_threads_unrevealed_force_loses_its_weave() -> None:
    from app.apps.rpg.narration.game_master.story_call import _weaving
    from app.apps.rpg.rules.arc.growth import weave_free

    document = _begun()
    naming = [c.QuestAdded(quest_id="gm:x", quest={"title": "Ledger", "premise": "Archon Malrec wants the ledger."})]
    plain = [c.QuestAdded(quest_id="gm:x", quest={"title": "Ledger", "premise": "Orik wants the ledger."})]
    assert not weave_free(_sim(document), MAIN_THREAD, naming) and weave_free(_sim(document), MAIN_THREAD, plain)
    assert "force" not in _weaving(_sim(document), MAIN_THREAD)["WEAVE"]["THREAD"]
    known = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    assert _weaving(_sim(known), MAIN_THREAD)["WEAVE"]["THREAD"]["force"] == MALREC
    assert weave_free(_sim(known), MAIN_THREAD, naming)


def test_a_pressure_as_the_force_is_named_from_the_worlds_pressures_and_guarded() -> None:
    document = _document()
    story_of_roads = {**MAIN_STORY, "force": {"id": PRESSURE, "kind": "pressure"}}
    document = _apply(document, begin_main_story(_sim(document), main_story=story_of_roads, premise="", revision=0))
    name = "Danger on the roads of Starfall March"
    assert _main(document)["throughline"]["force"]["name"] == name
    assert name in threads.force_names(_sim(document), _main(document))
    told = _act(1, "personal")
    told["stages"][1]["ways"][0]["told"] = f"{name} keeps the carts in."
    assert "force" in _refused(document, 1, told)
    checked = acts.check_throughline(_sim(document), {"title": "T", "premise": "P", "question": "Q?", "force": {"id": PRESSURE}})
    assert checked["force"] == {"kind": "pressure", "id": PRESSURE, "name": name, "aims": "", "hidden_aims": ""}


def test_a_returning_person_s_line_goes_into_the_record_when_the_act_ends_and_onto_the_card() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    naming = _act(2, "local", returning={ORIK: "Orik now carries Archon Malrec's seal."})
    assert "force" in _refused(document, 2, naming)
    document, folded = _fold(document, 2, _act(2, "local", returning={ORIK: "Orik keeps the mill's books now."}))
    document, _ = _complete(document, folded[-2].quest_id, revision=2)
    people = [entry for entry in _main(document)["record"] if entry["kind"] == "person"]
    assert {(entry["act"], entry["person"], entry["line"]) for entry in people} >= {(2, ORIK, "Orik keeps the mill's books now.")}
    shown = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link")])
    assert any(entry.get("line") == "Orik keeps the mill's books now." for entry in stories_view(_sim(shown))[0]["record"])


def test_a_force_move_folds_within_its_scope_and_one_refused_is_a_move_that_did_not_come() -> None:
    from app.apps.rpg.rules.arc.clock import fold_move

    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    act_quest = folded[-2].quest_id
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0)])
    payload = {"thread_id": MAIN_THREAD, "at": 3, "revision": 5}
    assert fold_move(document, {**payload, "revision": 4}).refused  # another timeline
    for effect in ({"pressure": {"id": PRESSURE, "delta": 20}},  # a pressure moved by more than 10: National
                   {"quest": {"closes": act_quest}}):  # never an act (Q-120)
        failed = fold_move(document, {**payload, "move": {"fact": "carts-stop", "rumour": "No carts today.",
                                                          "effects": [effect]}})
        assert [change.entry for change in failed.changes] == [{"kind": "move", "at": 3, "failed": True}]
    moved = fold_move(document, {**payload, "move": {"fact": "carts-stop", "rumour": "Brindle shuts his stall.",
                                                     "effects": [{"closes": {"provider": BRINDLE}}]}})
    document = _apply(document, moved.changes)
    assert "move" not in _main(document).get("wanted", {})
    assert _main(document)["record"][-1] == {"kind": "move", "at": 3, "rumour": "Brindle shuts his stall.",
                                             "fact": threads.thread_fact(MAIN_THREAD, "move-3-carts-stop")}


def test_a_force_move_waits_out_the_breath_after_a_peak_and_is_asked_for_again_a_day_on() -> None:
    from app.apps.rpg.rules import direction
    from app.apps.rpg.rules.arc.clock import _reasked, fold_move
    from app.apps.rpg.rules.routines import MINUTES_PER_DAY

    document = _begun()
    turns = int(document["state"].get("turn_count") or 0)
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0),
                                 c.DirectionTracked(last_event_turn=turns, last_peak_turn=turns, last_peak_kind="fight")])
    payload = {"thread_id": MAIN_THREAD, "at": 3, "revision": 5,
               "move": {"fact": "carts-stop", "rumour": "No carts today.", "effects": []}}
    held = fold_move(document, payload)
    assert held.refused == direction.BREATH and not held.changes  # no failed move in the thread's record
    assert "move" in _main(document)["wanted"]
    assert _reasked(_main(document), MINUTES_PER_DAY - 1, 9) == []
    again = [change for change in _reasked(_main(document), MINUTES_PER_DAY, 9) if change.job == "move"]
    assert [(change.act, change.revision) for change in again] == [(3, 9)]
    document["state"]["played_turns"] = turns + direction.BREATH_TURNS  # folded in on P+4
    # The day's limit of the game master's events is not the story threads': a full day holds no move.
    document["simulation_state"]["direction"]["events"] = {str(day): 99 for day in range(40)}
    assert not fold_move(document, payload).refused


def test_a_premise_s_first_call_folds_the_throughline_and_act_one_or_stalls() -> None:
    document = _document()
    document = _apply(document, begin_main_story(_sim(document), main_story=None, premise="A thief's redemption", revision=0))
    throughline = {"title": "The Long Tithe", "premise": "Carts vanish.", "question": "Who takes them?",
                   "force": {"id": MALREC, "aims": "Bleed the villages"}}
    bad = acts.fold_start(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": {**throughline, "force": {"id": "x"}},
                                     "package": _act(1, "personal")})
    assert [type(change) for change in bad.changes] == [c.ArcStalled]
    started = acts.fold_start(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": throughline,
                                         "notes": ["the ferryman lied"], "package": _act(1, "personal")})
    document = _apply(document, started.changes)
    row = _main(document)
    assert (row["status"], row["throughline"]["premise_given"], row["act"]["number"]) == ("running", "A thief's redemption", 1)
    assert row["throughline"]["force"]["name"] == "Archon Malrec" and row["notes"] == ["the ferryman lied"]


def test_a_held_act_closed_by_a_world_effect_is_recorded_and_replaced_with_the_same_number() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    quest_id = folded[-2].quest_id
    _sim(document)["world_model"]["fact_effects"].append({"when": {"mill_burned": True}, "quest": {"closes": quest_id}})
    burned = c.FactSet(fact_id="mill_burned", value=True, source="world")
    document = _apply(document, [burned])
    closed, _ = _led(document, [burned])
    assert c.QuestStatusChanged(quest_id=quest_id, status="expired") in closed
    document = _apply(document, closed)
    more, _ = arc_turn(_sim(document), [burned, *closed], revision=2)
    document = _apply(document, more)
    row = _main(document)
    assert row["record"][-1]["kind"] == "interruption" and row["wanted"]["act"] == {
        "act": 1, "revision": 2, "since_minute": _sim(document)["environment"]["absolute_minutes"]}
    document, _ = _fold(document, 1, _act(3, "personal", title="The Tithe, Again"))  # act 3's script: a new truth
    assert [item["title"] for item in _main(document)["acts"]] == ["The Tithe, Again"]


def test_a_failed_check_on_a_way_with_on_failure_sets_its_facts_and_a_given_item_comes_with_its_way() -> None:
    from app.apps.rpg.rules.quest.progress import _failed_forward, _given

    document = _begun()
    step = {"id": "s1", "any_of": [
        {"label": "Press Orik", "all_of": [{"check": "persuade", "target": ORIK}],
         "on_failure": {"told": "Orik clams up, but glances at the mill.", "sets": [{"fact": "quest:q:glanced", "value": True}]}},
        {"label": "Press Liora", "all_of": [{"check": "persuade", "target": LIORA}],
         "on_failure": {"told": "Liora walks off.", "sets": [{"fact": "quest:q:walked", "value": True}]}}]}
    quest = {"quest_id": "quest:q", "story": True, "steps": [step]}
    failing = c.CheckResolved(kind="persuade", target_id=ORIK, natural=3, band="failure")
    changes, lines = _failed_forward(quest, step, _sim(document), [failing], {})
    assert [(change.fact_id, change.source) for change in changes] == [("quest:q:glanced", "quest:q:on_failure")]
    assert lines == ["Orik clams up, but glances at the mill."]
    assert _failed_forward(quest, step, _sim(document), [failing.model_copy(update={"band": "success"})], {}) == ([], [])
    _sim(document)["world_model"]["items"].append({"id": "item:ledger", "name": "The Ledger", "type": "document"})
    given = _given(_sim(document), {"gives": ["item:ledger"]})  # made, an instance of the package's item
    assert [(change.item_id, change.name, change.category, change.definition_id, change.made) for change in given] == [
        ("item:ledger", "The Ledger", "document", "item:ledger", True)]


def test_a_pressure_fact_effect_moves_its_pressure_once_with_the_package_s_source() -> None:
    from app.apps.rpg.rules.pressures import last_move_source

    document = _document()
    _sim(document)["world_model"]["fact_effects"].append({"when": {"arc:main-1:raid": True},
                                                          "pressure": {"id": PRESSURE, "delta": 8},
                                                          "source": {"quest_id": "gm:act-1", "thread_id": MAIN_THREAD}})
    raid = c.FactSet(fact_id="arc:main-1:raid", value=True, source="gm:act-1")
    document = _apply(document, [raid])

    moved, _ = _led(document, [raid])
    assert [(change.cause, change.moves[0]["severity_after"] - change.moves[0]["severity_before"]) for change in moved] == [
        (f"fact_effect|gm:act-1|{MAIN_THREAD}", 8.0)]
    document = _apply(document, moved)
    assert last_move_source(_sim(document), PRESSURE) == {"quest_id": "gm:act-1", "thread_id": MAIN_THREAD}
    again = c.FactSet(fact_id="arc:main-1:raid", value=True, source="gm:act-1")
    held = FactPass(_sim(document))
    held.note([again])
    assert facts_lead_on(held, _sim(document)) == ([], [])  # once: it held before


def test_a_waiver_with_days_is_free_each_time_for_those_days_and_charged_after() -> None:
    from app.apps.rpg.rules.consequences import waived

    document = _document()
    _sim(document)["world_model"]["fact_effects"].append(
        {"when": {"room_paid": True}, "waive": {"provider": BRINDLE, "offer": "lantern-bread", "days": 30}})
    paid = c.FactSet(fact_id="room_paid", value=True, source="quest:q")
    document = _apply(document, [paid])
    since, _ = _led(document, [paid])
    document = _apply(document, since)
    start = _sim(document)["environment"]["absolute_minutes"]
    assert waived(_sim(document), BRINDLE, "lantern-bread")
    assert waived(_sim(_clock(document, start + 29 * DAY)), BRINDLE, "lantern-bread")
    assert not waived(_sim(_clock(document, start + 30 * DAY)), BRINDLE, "lantern-bread")


def test_a_main_thread_begun_before_the_first_world_tick_starts_at_the_campaigns_start_minute() -> None:
    from app.apps.rpg.rules.routines import START_MINUTE

    document = _document()
    _sim(document).pop("environment", None)  # a new campaign, before its first world tick
    begun = begin_main_story(_sim(document), main_story=MAIN_STORY, premise="", revision=0)
    assert begun[0].thread["started_minute"] == START_MINUTE == 540


# -- review round 2: what the hero hears names nothing unlearned ---------------------------------------------------

def test_a_move_naming_the_unrevealed_force_is_a_move_that_did_not_come_and_an_ended_story_takes_no_move() -> None:
    from app.apps.rpg.narration.game_master.arc_call import thread_view
    from app.apps.rpg.rules.arc.clock import fold_move

    document = _begun()
    document, _ = _fold(document, 1, _act(1, "personal"))
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0)])
    assert "Archon Malrec" in thread_view(_sim(document), _main(document))["unspoken"]
    payload = {"thread_id": MAIN_THREAD, "at": 3, "revision": 5}
    naming = fold_move(document, {**payload, "move": {"fact": "carts", "rumour": "Archon Malrec bought every cart.",
                                                      "effects": []}})
    assert [change.entry for change in naming.changes] == [{"kind": "move", "at": 3, "failed": True}]
    local = _apply(document, [c.ArcActLinked(thread_id=MAIN_THREAD, quest_id="q:local", act=2, scope="local")])
    place = {"place": {"location": VILLAGE, "line": "Banners hang over the square."}}
    plain = fold_move(local, {**payload, "move": {"fact": "carts", "rumour": "No carts today.", "effects": [place]}})
    assert any(isinstance(change, c.WordMade) for change in plain.changes)  # at Local, a place's line folds
    named = {"place": {"location": VILLAGE, "line": "Archon Malrec's banners hang over the square."}}
    line = fold_move(local, {**payload, "move": {"fact": "carts", "rumour": "No carts today.", "effects": [named]}})
    assert [change.entry for change in line.changes] == [{"kind": "move", "at": 3, "failed": True}]
    ended = _apply(document, [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done.")])
    assert "move" not in _main(ended).get("wanted", {})  # a pending move ends with its story
    kept = dict(_main(document)["wanted"])
    _main(ended)["wanted"] = kept  # even one left waiting is refused once the story is over
    assert fold_move(ended, {**payload, "move": {"fact": "carts", "rumour": "No carts today.", "effects": []}}).refused
    lost = _apply(document, ground_changes({**_main(document), "scope": "national", "ground": 9}, 2, minute=0,
                                           reason="t", revision=6))
    assert _main(lost)["wanted"]["move"]["act"] == 10  # the loss still comes


def test_an_acts_truth_names_the_force_only_when_its_reveal_stage_reveals_it() -> None:
    document = _begun()
    naming = _act(1, "personal", truth="Archon Malrec paid the carter to drive south")
    assert "truth names the story's force" in _refused(document, 1, naming)
    revealing = _act(1, "personal", truth="Archon Malrec paid the carter to drive south")
    revealing["stages"][0]["ways"][0]["reveals"] = ["force"]
    revealing["stages"][0]["ways"][0]["told"] = "Orik says it: Archon Malrec paid the carter to drive south."
    _fold(document, 1, revealing)


def test_a_single_word_name_matches_only_as_written() -> None:
    assert threads.names_in("Ask Stone about it.", ["Stone"]) == "Stone"
    assert threads.names_in("the old stone bridge", ["Stone"]) == ""
    assert threads.names_in("the glass synod met", ["Glass Synod"]) == "Glass Synod"


def test_a_woven_story_given_by_the_force_itself_keeps_its_weave() -> None:
    from app.apps.rpg.rules.arc.growth import weave_free

    document = _begun()
    given = [c.QuestAdded(quest_id="gm:x", quest={"title": "Ledger", "premise": "A ledger is missing.",
                                                  "giver_name": "Archon Malrec", "place_names": {"x": "Malrec's Hall"}})]
    assert weave_free(_sim(document), MAIN_THREAD, given)
    told = [c.SecretAdded(npc_id=ORIK, secret="Archon Malrec keeps the ledger.")]
    assert not weave_free(_sim(document), MAIN_THREAD, told)


def test_a_sequel_offer_never_names_what_the_hero_missed_of_the_story_that_ended() -> None:
    from app.apps.rpg.rules.arc.choices import fold_sequel

    document = _apply(_begun(), [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done."),
                                 c.ArcJobWanted(thread_id=MAIN_THREAD, job="sequel", act=0, revision=0, minute=0)])
    sequel = {"title": "After", "premise": "p", "question": "q?", "force": {"id": ORIK}}
    refused = fold_sequel(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": sequel,
                                     "offer": "With the Long Tithe broken, the carters wait."})
    assert refused.refused and "does not know" in refused.refused


def test_seeds_held_for_a_main_story_let_go_are_released() -> None:
    document = _document()
    _sim(document)["world_model"]["quests"] = {"quest:seed": {"title": "Voices", "locations": [VILLAGE]}}
    document = _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="",
                                                 withheld=["quest:seed"], revision=0))
    _sim(document)["player_state"]["location_id"] = VILLAGE
    _sim(document)["location_id"] = _sim(document)["current_location_id"] = VILLAGE
    assert withheld_offers(_sim(document))[0] == []
    document = _apply(document, [c.ArcFaded(thread_id=MAIN_THREAD, reason="let_go")])
    assert [change.quest_id for change in withheld_offers(_sim(document))[0]] == ["quest:seed"]
    _sim(document)["world_model"] |= {  # one that an old story opens waits for that, whatever the main one does
        "old_stories": [{"id": "story:bell", "comes_of_it": [{"kind": "fact", "fact": "bell_known"}]}],
        "fact_effects": [{"when": {"bell_known": True}, "quest": {"opens": "quest:seed"}}]}
    assert withheld_offers(_sim(document))[0] == []


# -- review round 3: a group's leader, every way of the reveal stage --------------------------------------------

def test_a_group_force_guards_its_leaders_names_and_a_launch_keeps_the_leader() -> None:
    from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model

    document = _document()
    _sim(document)["world_model"]["groups"] = {"faction:tithe": {"name": "Tithe Court", "leader": MALREC}}
    story_of_court = {**MAIN_STORY, "force": {"id": "faction:tithe", "kind": "group"}}
    document = _apply(document, begin_main_story(_sim(document), main_story=story_of_court, premise="", revision=0))
    assert threads.force_names(_sim(document), _main(document)) == ["Tithe Court", "Archon Malrec", "Malrec"]
    assert acts._leaders(_sim(document)) == {MALREC}
    told = _act(1, "personal")
    told["stages"][1]["ways"][0]["told"] = "Malrec's men watch the road."
    assert "force" in _refused(document, 1, told)
    from types import SimpleNamespace

    revision = SimpleNamespace(world_id="w", revision=1, canon={"factions": [
        {"id": "faction:tithe", "name": "Tithe Court", "leader": MALREC}, {"id": "faction:free", "name": "Free Carters"}]})
    groups = session_world_model(revision, SimpleNamespace(starting_location_id=""))["groups"]
    assert groups["faction:tithe"]["leader"] == MALREC and "leader" not in groups["faction:free"]


def test_a_person_forces_family_name_alone_is_guarded() -> None:
    document = _begun()
    assert "Malrec" in threads.force_names(_sim(document), _main(document))


def test_a_truth_naming_the_force_needs_every_way_of_its_reveal_stage_to_reveal_it() -> None:
    document = _begun()
    package = _act(1, "personal", truth="Archon Malrec paid the carter to drive south")
    first = package["stages"][0]["ways"][0]
    first.update(reveals=["force"], told="Orik says it: Archon Malrec paid the carter to drive south.")
    package["stages"][0]["ways"].append({"label": "Read the ledger", "conditions": [{"kind": "talk", "subject": LIORA}],
                                         "told": "The ledger shows the payment."})
    assert "not every way" in _refused(document, 1, package)


def test_an_interrupted_act_the_hero_never_saw_stays_unnamed_in_the_record() -> None:
    from app.apps.rpg.rules.arc.view import public_record

    held = {"record": [{"kind": "interruption", "quest_id": "q", "act": 1, "title": "The Tithe", "offered": False}]}
    offered = {"record": [{"kind": "interruption", "quest_id": "q", "act": 1, "title": "The Tithe", "offered": True}]}
    assert "title" not in public_record(held)[0] and public_record(offered)[0]["title"] == "The Tithe"


# -- round 4: growth competing for a slot, the reducer's limit, the force met again --------------------------------

def _story_done(document: dict, quest_id: str, title: str) -> dict:
    _sim(document)["quest_state"]["quests"].append({"quest_id": quest_id, "story": True, "status": "completed",
                                                    "title": title, "giver_id": LIORA, "steps": [], "endings": []})
    return document


def _grow(thread_id: str, title: str) -> dict:
    return {"thread_id": thread_id, "revision": 1, "scope": "local", "loose_ends": ["Who rang it?"],
            "throughline": {"title": title, "premise": "Something is owed.", "question": "Who is owed it?",
                            "force": {"id": ORIK}}}


def test_two_growths_with_one_slot_free_start_one_thread_keep_the_other_and_ask_it_again_when_a_slot_frees() -> None:
    from app.apps.rpg.foundation.state.reducer import ChangeRejected
    from app.apps.rpg.rules.arc import growth

    document = _side(_begun())  # one side slot taken, one free
    for quest_id, title in (("gm:c:story-a", "The Lost Bell"), ("gm:c:story-b", "The Mill Fire")):
        document = _story_done(document, quest_id, title)
    ended = [c.QuestStatusChanged(quest_id=quest_id, status="completed") for quest_id in ("gm:c:story-a", "gm:c:story-b")]
    asked = growth.stories_ended(_sim(document), ended, revision=1, now=600)
    assert [(type(change), change.job) for change in asked] == [(c.ArcJobWanted, "grow")] * 2
    first_id, second_id = (change.thread_id for change in asked)
    document = _apply(document, asked)

    first = growth.fold_grow(document, _grow(first_id, "The Bell's Debt"))
    assert not first.refused and isinstance(first.changes[0], c.ArcStarted)
    document = _apply(document, first.changes)
    second = growth.fold_grow(document, _grow(second_id, "Ash on the Wheel"))
    assert [type(change) for change in second.changes] == [c.ArcCandidateKept]
    document = _apply(document, second.changes)
    assert threads.side_slots_free(_sim(document)) == 0
    assert [row["quest_id"] for row in threads.candidates(_sim(document))] == ["gm:c:story-b"]
    assert growth.candidate_asked(_sim(document), revision=2, now=700) == []  # no slot yet

    with pytest.raises(ChangeRejected, match="beside the main one"):  # the reducer holds the limit too
        _apply(document, [c.ArcStarted(thread_id="side-3", source="grown", thread={"throughline": {"title": "X"}})])

    document = _apply(document, [c.ArcFaded(thread_id="side-1", reason="neglected")])
    again = growth.candidate_asked(_sim(document), revision=2, now=700)
    assert [type(change) for change in again] == [c.ArcCandidateDropped, c.ArcJobWanted]
    assert again[1].thread_id == second_id and again[1].quest_id == "gm:c:story-b"


def test_two_stories_whose_slugs_agree_grow_into_two_threads() -> None:
    from app.apps.rpg.rules.arc.growth import _threads_slug

    long = "gm:c:" + "the-bell-" * 10
    assert _threads_slug(long + "a") != _threads_slug(long + "b")
    assert _threads_slug("gm:c:the.bell") != _threads_slug("gm:c:the-bell")


def test_the_force_met_again_stays_off_the_card_until_the_force_is_revealed() -> None:
    document = _begun()
    document = _apply(document, [
        c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link"),
        c.ArcRecorded(thread_id=MAIN_THREAD, entry={"kind": "person", "act": 2, "person": MALREC,
                                                    "name": "Archon Malrec", "line": "He smiles at the hero."}),
        c.ArcRecorded(thread_id=MAIN_THREAD, entry={"kind": "person", "act": 2, "person": ORIK,
                                                    "name": "Orik Stonewake", "line": "Orik keeps the books."})])
    people = [entry["person"] for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"]
    assert people == [ORIK]
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    people = [entry["person"] for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"]
    assert people == [MALREC, ORIK]


def test_an_authors_force_keeps_its_hidden_aims_and_no_dead_hidden_flag() -> None:
    canon = {"npcs": [{"id": MALREC}], "quests": [], "fact_effects": []}
    checked = checked_main_story({**MAIN_STORY, "epic_facts": [],
                                  "force": {"id": MALREC, "aims": "Rule", "hidden_aims": "Open the Gate alone"}}, canon)
    assert checked["force"] == {"id": MALREC, "kind": "person", "aims": "Rule", "hidden_aims": "Open the Gate alone"}


def test_a_group_force_s_leader_met_again_stays_off_the_card_until_the_force_is_revealed() -> None:
    document = _document()
    _sim(document)["world_model"]["groups"] = {"faction:tithe": {"name": "Tithe Court", "leader": MALREC}}
    story_of_court = {**MAIN_STORY, "force": {"id": "faction:tithe", "kind": "group"}}
    document = _apply(document, begin_main_story(_sim(document), main_story=story_of_court, premise="", revision=0))
    document = _apply(document, [
        c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link"),
        c.ArcRecorded(thread_id=MAIN_THREAD, entry={"kind": "person", "act": 2, "person": MALREC,
                                                    "name": "Archon Malrec", "line": "He smiles at the hero."})])
    assert not [entry for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"]
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    assert [entry["person"] for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"] == [MALREC]


def test_an_act_whose_way_talks_to_a_person_it_makes_folds_and_one_with_no_home_is_refused() -> None:
    document = _begun()
    clerk = {"key": "clerk", "name": "Tamsin Reed", "description": "The mill's night clerk.", "role": "clerk",
             "location_id": VILLAGE}
    package = _act(1, "personal", people=[clerk])
    package["stages"][1]["ways"] = [{"label": "Ask the clerk", "conditions": [{"kind": "talk", "subject": "clerk"}],
                                     "sets": [{"fact": "tracks", "value": True}]}]
    _fold(document, 1, package)
    homeless = _act(1, "personal", people=[{**clerk, "location_id": ""}])
    homeless["stages"][1]["ways"] = package["stages"][1]["ways"]
    assert "place" in _refused(document, 1, homeless)


def test_a_link_revealed_only_at_the_reveal_stage_may_tell_the_truth_and_one_revealed_earlier_may_not() -> None:
    document = _begun()
    at_reveal = _act(1, "personal", reveal_stage=1, link=TRUTHS[0])
    at_reveal["stages"][0]["ways"][0]["told"] = "Orik shrugs and pours."
    at_reveal["stages"][1]["ways"][0].update(told=TRUTHS[0], reveals=["link"])
    _fold(document, 1, at_reveal)
    early = _act(1, "personal", reveal_stage=1, link=TRUTHS[0])
    early["stages"][1]["ways"][0]["told"] = TRUTHS[0]
    early["stages"][0]["ways"][0].update(told="Orik shrugs and pours.", reveals=["link"])
    assert "before its reveal" in _refused(document, 1, early)


def test_both_act_writers_are_shown_whom_they_may_send_the_hero_to(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import arc_call

    asked: list[dict] = []
    monkeypatch.setattr(arc_call, "_ask", lambda template, document, data, **kwargs: asked.append(data) or {})
    monkeypatch.setattr(arc_call, "_record", lambda *args, **kwargs: 1)
    document = _begun()
    arc_call.write_act("s", document, MAIN_THREAD, _main(document)["wanted"]["act"]["revision"])
    begun = _apply(_document(), begin_main_story(_sim(_document()), main_story=None, premise="A thief's redemption",
                                                 revision=0))
    arc_call.write_start("s", begun, MAIN_THREAD, _main(begun)["wanted"]["start"]["revision"])
    assert len(asked) == 4  # each made once more, no draft having come
    for data in asked:
        assert data["GIVERS"][LIORA]["name"] and all(set(row) == {"name", "met"} for row in data["GIVERS"].values())


def test_a_refused_act_s_reason_is_told_to_the_next_try_until_an_act_is_written(monkeypatch) -> None:
    """The 2026-12-09 finale gate: a refused act was asked again blind, and the writer made the same mistake three
    times. The stall keeps the checks' reason; the next try's THREAD says it; a written act clears it."""
    from app.apps.rpg.narration.game_master import arc_call

    document = _begun()
    bad = _act(1, "personal")
    bad["endings"] = []  # a story has 1 to 4 endings
    revision = _main(document)["wanted"]["act"]["revision"]
    folded = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": revision, "package": bad})
    [stall] = folded.changes
    assert isinstance(stall, c.ArcStalled) and "endings" in stall.refused
    document = _apply(document, folded.changes)
    assert _main(document)["refused"] == stall.refused
    asked: list[dict] = []
    monkeypatch.setattr(arc_call, "_ask", lambda template, document, data, **kwargs: asked.append(data) or {})
    monkeypatch.setattr(arc_call, "_record", lambda *args, **kwargs: 1)
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert asked[0]["THREAD"]["last_refused"] == stall.refused
    again = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": revision,
                                     "package": {**_act(1, "personal"), "stages": []}})
    kept = _main(_apply(document, again.changes))["refused"].split(" | ")
    assert len(kept) == 2 and kept[0] == stall.refused  # the earlier reason stays, the latest last
    from app.apps.rpg.rules.arc import clock

    # A quoted title with the joiner in it stays one reason.
    [piped] = clock.stalled(_sim(document), {"id": MAIN_THREAD}, refused="'Salt | Ash' clashes with an entry")
    assert piped.refused == "'Salt / Ash' clashes with an entry"
    failed = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": revision, "failed": True})
    assert _main(_apply(document, failed.changes))["refused"] == stall.refused  # a failed call keeps the reasons
    ended = _apply(document, [c.ArcEnded(thread_id=MAIN_THREAD, outcome="lost", ending="It came to nothing.")])
    assert "refused" not in _main(ended)  # an ended thread is written no more
    document, _ = _fold(document, 1, _act(1, "personal"))
    assert "refused" not in _main(document)
    asked.clear()
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert all("last_refused" not in data.get("THREAD", {}) for data in asked)


def _drafting(monkeypatch, *drafts: dict | Exception) -> tuple[list[dict], list[dict]]:
    """An act writer whose model answers ``drafts`` in turn: what each call was told, and what was proposed."""
    from app.apps.rpg.narration.game_master import arc_call

    replies, asked, proposed = list(drafts), [], []

    def ask(template, document, data, *, previous=None, refuses=None, **kwargs):
        asked.append(dict(previous or {}))
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(arc_call, "_ask", ask)
    monkeypatch.setattr(arc_call, "_record", lambda session, document, key, kind, payload, line: proposed.append(payload) or 1)
    return asked, proposed


def test_a_refused_draft_is_mended_in_the_same_job(monkeypatch) -> None:
    """Playtest 2026-12-28: an act whole but for one field waited a campaign day for each small mend, three times."""
    from app.apps.rpg.narration.game_master import arc_call

    document = _begun()
    revision = _main(document)["wanted"]["act"]["revision"]
    bad = {**_act(1, "personal"), "endings": []}
    asked, proposed = _drafting(monkeypatch, bad, _act(1, "personal"))
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert asked[0] == {} and asked[1]["draft"] == bad and "endings" in asked[1]["refused_because"]
    assert any(isinstance(change, c.ArcActLinked) for change in acts.fold_act(document, proposed[0]).changes)


def test_a_draft_no_try_mends_stalls_the_thread_with_its_own_reason(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import arc_call

    document = _begun()
    revision = _main(document)["wanted"]["act"]["revision"]
    bad = {**_act(1, "personal"), "endings": []}
    asked, proposed = _drafting(monkeypatch, *[bad] * arc_call.TRIES)
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    [stall] = acts.fold_act(document, proposed[0]).changes
    assert len(asked) == arc_call.TRIES and "endings" in stall.refused
    # A call that fails after a refused draft keeps that draft, and its reason, too.
    asked, proposed = _drafting(monkeypatch, bad, RuntimeError("the model is gone"))
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert len(asked) == 2 and "endings" in acts.fold_act(document, proposed[0]).changes[0].refused
    # One that fails at once is made once more; failing again, it is a failed job.
    asked, proposed = _drafting(monkeypatch, TimeoutError("too slow"), _act(1, "personal"))
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert len(asked) == 2 and proposed[0]["package"]["title"]
    asked, proposed = _drafting(monkeypatch, RuntimeError("the model is gone"), {})
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert len(asked) == 2 and proposed[0]["failed"] is True
