"""The main story's model gate (``scripts/rpg_arc_eval.py``): its in-memory play and its report, without a model."""
from __future__ import annotations

import re

from app.apps.rpg.foundation.state import changes as c
from scripts import rpg_arc_eval as gate
from tests.unit.rpg import story_arc_campaign as arc


def _folded_act(link_way: bool = True) -> tuple[dict, str]:
    """Act 1 folded, its reveal at the third stage; its second stage has two ways, the first revealing the link."""
    document = arc._begun()
    package = arc._act(1, "personal", reveal_stage=2, link="Someone is paying for the carts.")
    package["stages"][0]["ways"][0]["told"] = "Orik shrugs and pours."
    package["stages"][2]["ways"][0]["told"] = arc.TRUTHS[0]
    package["stages"][1]["ways"] = [
        {"label": "Search the grove", "conditions": [{"kind": "reach", "subject": arc.GROVE}],
         "sets": [{"fact": "tracks", "value": True}], "told": "Wheel ruts lead south.",
         **({"reveals": ["link"]} if link_way else {})},
        {"label": "Ask Liora", "conditions": [{"kind": "talk", "subject": arc.LIORA}],
         "sets": [{"fact": "asked_liora", "value": True}]}]
    document, folded = arc._fold(document, 1, package)
    return document, next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked))


def test_the_gates_play_plays_each_stage_as_a_turn_so_a_way_of_several_reveals_and_the_act_ends() -> None:
    document, quest_id = _folded_act()
    played, leaks, revision = gate._played(document, quest_id, 1, arc.MAIN_THREAD, [])
    main = arc._main(played)
    assert "link" in arc.threads.revealed(main)  # taken as way 0 of two, its reveals counted
    assert arc._quest(played, quest_id)["status"] == "completed" and revision == 4  # one turn a stage
    assert any(entry.get("kind") == "act" and entry.get("act") == 1 for entry in main["record"])
    assert "act" in main["wanted"]  # the next act asked for
    # the truth checked on offer and after stages 1 and 2; the cards after every stage as well
    assert leaks == {"truth_in_view": False, "unrevealed_name_on_card": "", "checked": 3, "cards_checked": 4}


def test_the_act_writer_sees_an_earlier_acts_truth_only_once_it_came_out() -> None:
    from app.apps.rpg.narration.game_master.arc_call import thread_view
    from app.apps.rpg.narration.game_master.story_call import _secrets
    from app.apps.rpg.rules.secrets import for_the_model

    document, quest_id = _folded_act()
    simulation = document["simulation_state"]
    assert "came_out" not in thread_view(simulation, arc._main(document), act=2)["acts"][0]  # still the keeper's
    played, _, _ = gate._played(document, quest_id, 1, arc.MAIN_THREAD, [])
    simulation = played["simulation_state"]
    seen = for_the_model(thread_view(simulation, arc._main(played), act=2), _secrets(simulation))
    assert seen["acts"][0]["came_out"] == arc.TRUTHS[0]  # told, so no longer a secret the prompt drops


def test_the_gates_play_keeps_the_link_hidden_when_no_way_taken_reveals_it() -> None:
    document, quest_id = _folded_act(link_way=False)
    played, _, _ = gate._played(document, quest_id, 1, arc.MAIN_THREAD, [])
    assert "link" not in arc.threads.revealed(arc._main(played))


def test_the_gates_leak_check_fires_on_a_truth_in_the_players_view() -> None:
    document, quest_id = _folded_act()
    arc._quest(document, quest_id)["objective"] = arc.TRUTHS[0]  # a view bug, planted: the truth in a public field
    _, leaks, _ = gate._played(document, quest_id, 1, arc.MAIN_THREAD, [])
    assert leaks["truth_in_view"] is True


def test_the_gates_leak_check_after_a_stage_fires_on_a_truth_told_by_the_next_objective() -> None:
    document, quest_id = _folded_act()
    arc._quest(document, quest_id)["steps"][1]["summary"] = arc.TRUTHS[0]  # the objective once stage 1 is done
    assert gate._leaks(document, arc.MAIN_THREAD, arc.TRUTHS[0], "", [])["truth_in_view"] is False  # not on offer
    _, leaks, _ = gate._played(document, quest_id, 1, arc.MAIN_THREAD, [])
    assert leaks["truth_in_view"] is True


def test_the_judge_reads_which_ending_each_act_reached() -> None:
    class Provider:
        prompt = ""

        def chat_completion(self, messages, stream=False):
            Provider.prompt = messages[0].content
            return type("Reply", (), {"content": '{"coherence": 4, "widening": 4, "returning": null, "earned": 4, '
                                                 '"craft": 4, "weakness": "none"}'})()

    climbed = [{"act": 1, "tries": [{"folded": True, "package": {"title": "The Waybill", "endings": []}}]}]
    record = [{"kind": "act", "act": 1, "title": "The Waybill", "ways": ["press the carter"],
               "ending": {"key": "kept", "title": "The Crate Stays", "told": "Asher sits on the crate."}},
              {"kind": "move", "rumour": "Prices rise."}]
    verdict = gate.judge(Provider(), climbed, {"throughline": {}, "record": record})
    assert verdict["craft"] == 4 and "STORY.played" in Provider.prompt
    assert '"played": [{"act": 1, "title": "The Waybill", "ways": ["press the carter"], "ending"' in Provider.prompt
    assert "Prices rise" not in Provider.prompt.split('"played"')[1]  # the acts only
    assert "EPIC_TIES" not in Provider.prompt and verdict["not_judged"]  # no finale: its criteria wait


def test_the_judge_scores_the_finale_criteria_once_a_finale_was_played() -> None:
    class Provider:
        prompt = ""

        def chat_completion(self, messages, stream=False):
            Provider.prompt = messages[0].content
            return type("Reply", (), {"content": '{"coherence": 4, "widening": 4, "returning": null, "earned": 4, '
                                                 '"craft": 4, "epic_ties": 3, "knows_enough": 5, "weakness": "w"}'})()

    climbed = [{"act": 1, "tries": [{"folded": True, "package": {"title": "Small", "endings": []}}]},
               {"act": 2, "tries": [{"folded": True, "package": {"title": "End", "finale": True, "endings": []}}]}]
    verdict = gate.judge(Provider(), climbed, {"throughline": {}, "record": []})
    assert "EPIC_TIES" in Provider.prompt and '"finale": true' in Provider.prompt
    assert (verdict["epic_ties"], verdict["knows_enough"], verdict["not_judged"]) == (3, 5, [])
    quality = gate.report([], [], [], [], verdict)["quality"]
    assert quality["passed"] is False  # epic_ties 3 is under the target of 4


def test_the_route_count_takes_the_route_refusals_and_not_the_runway() -> None:
    route = ["stage 2 has no way the hero can take: it needs tracks, which nothing sets first",
             "ending 'Found out' reads told, which no way of the act can set so",
             "the giver keeps somewhere the hero cannot be sent to"]
    other = ["too few acts left to reach Epic by act 20", "the thread sleeps until the hero reaches a place"]
    assert all(re.search(gate.ROUTE_REFUSALS, text) for text in route)
    assert not any(re.search(gate.ROUTE_REFUSALS, text) for text in other)


def test_the_gates_report_counts_tries_per_written_act_and_refusals_an_act_repeats() -> None:
    def attempt(refused: str = "") -> dict:
        return {"folded": not refused, "refused": refused, "failed": False, "scope": "regional", "returning": [],
                "call_ms": 10.0, "job": "act"}

    climbed = [{"act": 3, "tries": [attempt("its reward is outside the level's budget (72-288 xp)"), attempt()]},
               {"act": 4, "tries": [attempt("an ending's effect needs National stakes; the act is Regional"),
                                    attempt("the giver keeps somewhere the hero cannot be sent to"),
                                    attempt("an ending's effect needs National stakes; the act is Regional")]}]
    acts = gate.report(climbed, [], [], [], {})["acts"]
    assert acts["first_try"] == 0 and acts["folded"] == 1 and acts["tries_per_written"] == 2
    assert acts["repeated_refusals"] == 1  # act 4 was refused twice for one reason
    assert acts["refusals"]["an ending's effect needs National stakes; the act is Regional"] == 2


def test_the_gates_play_selects_an_ending_that_reads_the_truth_told_on_the_last_turn() -> None:
    document, folded = arc._fold(arc._begun(), 1, arc._told_on_the_last_turn())
    quest_id = next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked))
    played, _, _ = gate._played(document, quest_id, 1, arc.MAIN_THREAD, [])
    ending = arc._sim(played)["world_facts"][arc.story.ending_fact(quest_id)]["value"]
    assert ending == arc._quest(played, quest_id)["endings"][0]["key"]  # "Out in the open"
