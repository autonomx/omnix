"""What the hero's conduct opens (docs/rpg/design/conduct-and-character.md, section 5): a way through a quest's step
marked with a word, open to a hero of whom it holds and told to nobody else; what a world's check refuses of one; the
shared file it needs; and a world's own label."""
from __future__ import annotations

import copy
import json

import pytest

from app.apps.rpg.foundation.state import conduct_book as book
from app.apps.rpg.foundation.state.changes import DialogueExchanged, QuestOffered, QuestStepCompleted
from app.apps.rpg.genesis.worlds.play_section_checks import people_findings
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    draft_findings,
    parse_play_sections,
    play_sections_document,
    with_play_sections,
)
from app.apps.rpg.rules.conduct import telling, ways
from app.apps.rpg.rules import conduct_marks
from app.apps.rpg.rules.quest.marks import open_ways
from app.apps.rpg.rules.quest.progress import accepted_step, hero_ways, open_steps, step_ways
from app.apps.rpg.rules.quest.story import public_change, public_row
from app.apps.rpg.session.turn.suggestions import suggestions

JUNO, DACE = "npc:juno", "npc:dace"
MERCIFUL = {"mercy": "merciful"}
STEP = {"id": "s1", "summary": "Find out who hid the ledger", "any_of": [
    {"all_of": [{"talk": JUNO, "about": ["ledger"]}], "conduct": MERCIFUL, "told": "She gives the ledger up."},
    {"all_of": [{"talk": JUNO, "about": ["warrant"]}], "told": "She is taken in."},
    {"all_of": [{"give": "item:seal", "target": DACE}], "told": "Dace opens the drawer."}]}


def _simulation(step: dict = STEP, *, shown: str = "shown", held: dict | None = None, **words: int) -> dict:
    quest = {"quest_id": "q", "title": "The Ledger", "status": "active", "steps": [step], "progress": {"stage": 0}}
    return {
        "world_model": {"npcs": {JUNO: {"name": "Juno", "location_id": "loc:inn"},
                                 DACE: {"name": "Dace", "location_id": "loc:inn"}},
                        "locations": {"loc:inn": {"name": "The Inn"}, "loc:road": {"name": "The Road"}},
                        "routes": [{"from": "loc:inn", "to": "loc:road"}], **(held or {})},
        "player_state": {"location_id": "loc:inn"},
        "present_npc_state": {"location_id": "loc:inn", "present_npc_ids": [JUNO, DACE]},
        "campaign_rules": {"settings": {"your_character": shown}},
        "quest_state": {"quests": [quest]}, "conduct": {"words": words}}


# -- whom a way is open to -------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("words", "open_"), [
    ({}, False), ({"mercy": 1}, False), ({"mercy": 2}, True), ({"mercy": 3}, True), ({"mercy": -2}, False),
    ({"honesty": 3}, False)])
def test_a_marked_way_is_open_to_that_word_or_a_stronger_on_its_side(words: dict, open_: bool) -> None:
    simulation = _simulation(**words)
    assert conduct_marks.open_to(simulation, MERCIFUL) is open_
    assert [index for index, _, _ in hero_ways(simulation, STEP)] == ([0, 1, 2] if open_ else [1, 2])
    assert len(step_ways(STEP)) == 3  # what looks back at a way taken still finds each by its number


def test_with_the_setting_off_no_marked_way_is_open() -> None:
    off = _simulation(shown="off", mercy=3)
    assert not conduct_marks.open_to(off, MERCIFUL) and conduct_marks.reason(off, MERCIFUL) == "" and conduct_marks.open_to(off, None)


def test_a_way_that_isnt_open_is_offered_to_nobody_and_the_rest_keep_their_numbers() -> None:
    closed, opened = _simulation(), _simulation(mercy=2)
    assert [way.address for way in open_ways(closed)] == ["q|s1|1", "q|s1|2"]
    assert [way.address for way in open_ways(opened)] == ["q|s1|0", "q|s1|1", "q|s1|2"]
    assert accepted_step(closed, JUNO, "q|s1|0") == "" and accepted_step(opened, JUNO, "q|s1|0") == "q|s1|0"


def test_the_intent_prompt_reads_the_way_as_written_and_not_why_it_is_there() -> None:
    told = json.dumps(open_steps(_simulation(mercy=2), JUNO)).casefold()
    assert "ledger" in told
    assert "conduct" not in told and "merciful" not in told and "because" not in told


def _done(simulation: dict, address: str) -> list:
    from app.apps.rpg.foundation.state.changes import DialogueExchanged
    from app.apps.rpg.rules.quest.progress import quest_progress

    spoken = DialogueExchanged(npc_id=JUNO, step=address)
    return quest_progress(simulation, [spoken], lambda quest: ([], []))[0]


def test_an_open_way_does_the_step_as_the_branch_it_is_and_a_closed_one_does_nothing() -> None:
    [done, *_] = _done(_simulation(mercy=2), "q|s1|0")
    assert done.branch == 0
    [done, *_] = _done(_simulation(mercy=2), "q|s1|1")
    assert done.branch == 1
    assert _done(_simulation(), "q|s1|0") == []
    [done, *_] = _done(_simulation(), "q|s1|1")
    assert done.branch == 1  # its place in the whole list, though it is the first of those open


# -- its cards -------------------------------------------------------------------------------------------------------

def _story(simulation: dict) -> list:
    return [row for row in suggestions({"simulation_state": simulation}) if row.group == "story"]


def test_its_card_says_why_it_is_there_in_a_field_of_its_own() -> None:
    rows = _story(_simulation(mercy=2))  # which way is the hero's to say, so one card asks and none answers (quests.md)
    assert [(row.label, row.reason) for row in rows] == [("Ask Juno about The Ledger", "Because you are merciful")]
    assert "slots" not in rows[0].action
    assert "merciful" not in (rows[0].label + rows[0].command + json.dumps(rows[0].action))
    assert [row.reason for row in _story(_simulation())] == [""]
    assert "reason" not in _story(_simulation())[0].model_dump(mode="json")


def test_the_reason_names_the_word_held() -> None:
    def said(mark: dict, **words: int) -> str:
        return conduct_marks.reason(_simulation(**words), mark)

    assert said(MERCIFUL, mercy=3) == "Because you are merciful to a fault"
    assert said({"generosity": "generous"}, generosity=3) == "Because you give all you have"
    assert said({"generosity": "Grasping"}, generosity=-3) == "Because you take whatever you can"
    assert said({"loyalty": "faithless"}, loyalty=-3) == "Because you would betray anyone"


def test_of_two_roads_to_one_place_the_one_with_a_reason_is_kept() -> None:
    step = {"id": "s1", "summary": "Ask around", "any_of": [
        {"all_of": [{"reach": "loc:road"}]}, {"all_of": [{"talk": JUNO}], "conduct": MERCIFUL}]}
    simulation = _simulation(step, mercy=2)
    simulation["present_npc_state"]["present_npc_ids"] = []
    simulation["world_model"]["npcs"][JUNO]["location_id"] = "loc:road"
    simulation["quest_state"]["quests"][0]["locations"] = ["loc:road"]
    assert [(row.label, row.reason) for row in _story(simulation)] == [("Go to The Road", "Because you are merciful")]


# -- what leaves the server ------------------------------------------------------------------------------------------

def test_no_marked_way_leaves_the_server_and_the_branches_taken_are_renumbered() -> None:
    quest = {"quest_id": "q", "steps": [STEP, STEP, {"id": "s3", "all_of": [{"reach": "loc:road"}]}],
             "progress": {"stage": 2, "branches": [{"stage": 0, "branch": 0}, {"stage": 1, "branch": 2}]}}
    before = copy.deepcopy(quest)
    shown = public_row(quest)
    assert quest == before and "conduct" not in json.dumps(shown) and "gives the ledger up" not in json.dumps(shown)
    assert [len(step["any_of"]) for step in shown["steps"][:2]] == [2, 2] and shown["steps"][2] == quest["steps"][2]
    assert shown["progress"]["branches"] == [{"stage": 1, "branch": 1}]
    plain = {"quest_id": "p", "steps": [{"all_of": [{"talk": JUNO}]}]}
    assert public_row(plain) == plain
    promised = {**plain, "promises": [{"kind": "knowledge", "line": "Who did it", "fact": "fact:who", "ending": "end:truth"}]}
    assert public_row(promised) == plain  # what each reward is names the endings and the facts they leave


def test_a_quest_that_comes_with_its_offer_leaves_them_behind_too() -> None:
    offered = QuestOffered(quest_id="q", npc_id=JUNO, quest={"quest_id": "q", "steps": [STEP]})
    assert "conduct" not in public_change(offered).model_dump_json()
    empty = QuestOffered(quest_id="q", npc_id=JUNO)
    assert public_change(empty) == empty


def test_a_turns_report_never_says_which_way_of_a_step_it_was() -> None:
    """A number with a gap before it would tell of the marked way there."""
    done = QuestStepCompleted(quest_id="q", stage=1, step_id="s1", branch=1, next_objective="Go on")
    assert public_change(done) == done.model_copy(update={"branch": None})
    said = DialogueExchanged(npc_id=JUNO, npc_line="Aye.", step="q|s1|1")
    assert public_change(said).step == "q|s1"
    assert public_change(DialogueExchanged(npc_id=JUNO)).step == ""


# -- what a world's check refuses ------------------------------------------------------------------------------------

def _problems(*any_of, **step) -> list[str]:
    return [problem for _, problem in ways.problems({"id": "s", **({"any_of": list(any_of)} if any_of else {}), **step})]


OTHER = {"all_of": [{"talk": DACE}]}


def test_a_way_as_it_should_be_passes() -> None:
    assert ways.problems(STEP) == []
    assert _problems({"all_of": [{"give": "item:seal", "target": JUNO}], "conduct": MERCIFUL}, OTHER) == []
    assert _problems({"all_of": [{"talk": JUNO}, {"check": "persuade"}], "conduct": MERCIFUL}, OTHER) == []
    assert _problems({"all_of": [{"talk": JUNO}]}, {"talk": DACE}) == []


@pytest.mark.parametrize(("any_of", "step", "problem"), [
    ([{"all_of": [{"talk": JUNO}], "conduct": MERCIFUL}], {}, "conduct_on_every_way"),
    ([], {"all_of": [{"talk": JUNO}], "conduct": MERCIFUL}, "conduct_on_every_way"),
    ([{"all_of": [{"talk": JUNO}], "conduct": {"mercy": "honest"}}, OTHER], {}, "conduct_is_no_word_of_its_scale"),
    ([{"all_of": [{"talk": JUNO}], "conduct": {"mercy": "merciful", "honesty": "honest"}}, OTHER], {},
     "conduct_is_no_word_of_its_scale"),
    ([{"all_of": [{"reach": "loc:road"}], "conduct": MERCIFUL}, OTHER], {},
     "conduct_without_a_talk_or_a_gift_to_someone"),
    ([{"all_of": [{"give": "item:seal"}], "conduct": MERCIFUL}, OTHER], {},
     "conduct_without_a_talk_or_a_gift_to_someone"),
    ([{"all_of": [{"talk": JUNO}, {"companion": JUNO}], "conduct": MERCIFUL}, OTHER], {}, "conduct_with_a_companion"),
    ([{"all_of": [{"talk": JUNO}], "conduct": MERCIFUL}, {"talk": JUNO}], {}, "conduct_shares_its_act"),
    ([{"all_of": [{"talk": JUNO, "about": ["a"]}], "conduct": MERCIFUL}, {"all_of": [{"talk": JUNO}]}], {},
     "conduct_shares_its_act"),
    ([{"all_of": [{"give": "item:seal", "target": JUNO}], "conduct": MERCIFUL}, {"give": "item:seal"}], {},
     "conduct_shares_its_act"),
    ([{"talk": JUNO, "conduct": MERCIFUL}, OTHER], {}, "conduct_not_on_a_way"),
    ([{"all_of": [{"talk": JUNO, "conduct": MERCIFUL}]}, OTHER], {}, "conduct_not_on_a_way"),
    ([{"all_of": [{"talk": JUNO}]}, OTHER], {"conduct": MERCIFUL}, "conduct_not_on_a_way"),
    ([{"all_of": [{"talk": JUNO}], "conduct": MERCIFUL, "told": "She sees you are Merciful."}, OTHER], {},
     "conduct_word_in_its_text merciful"),
    ([{"all_of": [{"talk": JUNO}], "conduct": MERCIFUL}, OTHER], {"summary": "An honest hero asks"},
     "conduct_word_in_its_text honest"),
])
def test_a_way_that_would_open_wrongly_or_tell_is_refused(any_of: list, step: dict, problem: str) -> None:
    assert problem in _problems(*any_of, **step)


def _canon(step: dict = STEP, **extra) -> dict:
    return {"characters": [{"id": JUNO, "name": "Juno"}, {"id": DACE, "name": "Dace"}],
            "locations": [{"id": "loc:inn", "name": "The Inn"}], "items": [{"id": "item:seal", "name": "Seal"}],
            "quests": [{"id": "q", "title": "The Ledger", "steps": [step]}], **extra}


def test_the_worlds_check_names_the_quest_the_step_and_the_way() -> None:
    def found(canon: dict) -> list[str]:
        sections, wrong = parse_play_sections(canon)
        assert not wrong
        return people_findings(canon, sections, npc_ids={JUNO, DACE}, group_ids=set(), location_ids={"loc:inn"},
                               item_ids={"item:seal"})

    assert found(_canon()) == []
    bad = copy.deepcopy(STEP)
    bad["any_of"][0]["told"] = "She calls you generous."
    assert found(_canon(bad)) == ["play_section_bad_marks:quests:q:0:0:conduct_word_in_its_text generous"]


# -- the editor and the shared file ----------------------------------------------------------------------------------

LABEL = {"ends": ["the dark", "the light"], "low": ["Shaded", "Fallen"], "high": ["Kindled", "Bright", "Radiant"],
         "counts": {"mercy": 2, "honesty": 1, "loyalty": 1}}


def test_the_mark_and_the_label_go_through_the_editor_and_need_the_newest_file() -> None:
    canon = _canon(conduct=LABEL)
    document = play_sections_document(canon)
    [quest] = document["quests"]
    assert quest["steps"][0]["ways"][0]["conduct"] == MERCIFUL and "conduct" not in quest["steps"][0]["ways"][1]
    assert document["conduct"]["counts"] == LABEL["counts"]
    draft, wrong = draft_findings(document)
    assert not wrong
    back = with_play_sections(canon, draft)
    assert back["quests"][0]["steps"][0]["any_of"][0]["conduct"] == MERCIFUL and back["conduct"] == LABEL
    draft, _ = draft_findings({"quests": document["quests"]})
    assert with_play_sections(canon, draft)["conduct"] == LABEL  # a draft that names none leaves the canon's
    for held in (_canon(), {**_canon({"all_of": [{"talk": JUNO}]}), "conduct": LABEL}, {"drafts": document}):
        assert bundle_version({"canon": held}) == 5
    assert bundle_version({"canon": _canon({"all_of": [{"talk": JUNO}]})}) == 2
    assert bundle_version({"canon": {"law": {"conduct": "Dockers keep the peace"}}}) == 2


# -- a world's own label ---------------------------------------------------------------------------------------------

def _scales(**scales: int) -> dict:
    simulation = _simulation(held={"conduct_label": LABEL})
    simulation["conduct"] = {"scales": scales, "words": {}}
    return simulation


def test_a_worlds_label_is_worked_out_from_the_four_and_never_stored() -> None:
    assert ways.label(_simulation()) == {} and ways.label(_scales(mercy=200)) == {}  # 100 of 1000: the middle
    assert ways.label(_scales(mercy=400)) == {"word": "Kindled", "acts": [], "ends": ["the dark", "the light"]}
    assert ways.label(_scales(mercy=900, honesty=900, loyalty=900))["word"] == "Radiant"
    assert ways.label(_scales(mercy=-1000, honesty=-1000, loyalty=-1000))["word"] == "Fallen"  # two words are enough
    assert ways.label(_scales(generosity=1000)) == {}  # it doesn't count here
    card = telling.card(_scales(mercy=400))
    assert card["words"] == [ways.label(_scales(mercy=400))] and book.part_of(_scales()["conduct"])["words"]["mercy"] == 0


def test_the_label_reaches_the_campaigns_world_and_a_bad_one_is_refused() -> None:
    from types import SimpleNamespace

    def model(canon: dict) -> dict:
        return session_world_model(SimpleNamespace(canon=canon, topology={}, world_id="w", revision=1, entity_manifest={}),
                                   SimpleNamespace(starting_location_id=""))

    assert model(_canon(conduct=LABEL))["conduct_label"]["ends"] == ["the dark", "the light"]
    assert "conduct_label" not in model(_canon())
    for bad in ({**LABEL, "counts": {}}, {**LABEL, "counts": {"courage": 1}}, {**LABEL, "ends": ["one"]},
                {**LABEL, "high": []}, {**LABEL, "low": ["a", "b", "c", "d"]}):
        [found] = parse_play_sections(_canon(conduct=bad))[1]
        assert found.startswith("play_section_invalid:conduct:")
