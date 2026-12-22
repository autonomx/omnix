"""The job that writes a quest's next layer: what its model is given, who checks it, and what is stored
(docs/rpg/design/deep-quests.md, 5)."""
from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.quest_layers import writing_under
from app.apps.rpg.narration.game_master import layer_call, story_call
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest import story, writing
from app.apps.rpg.rules.quest.leads import note_lead
from app.apps.rpg.rules.quest.written import check
from tests.unit.rpg.deep_quest_world import CULPRIT, HERE, QUEST, WITNESS, layer, play, quest_of, world
from tests.unit.rpg.test_deep_quest_written import _asked, _draft, _followed, _on

FINE = {"problems": []}
SECRET = "Orik buried the archon's seal beneath the ferry stone."


class _Model:
    """Answers each call from a list, and keeps what it was asked."""

    def __init__(self, *replies: Any) -> None:
        self.replies: Iterator[Any] = iter(replies)
        self.asked: list[str] = []

    def generate(self, prompt: str, **_: Any) -> str:
        self.asked.append(prompt)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


@pytest.fixture
def stored(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    rows: list[tuple[str, dict[str, Any]]] = []
    for module in (layer_call, story_call):
        monkeypatch.setattr(module, "_record", lambda _session, _document, _id, kind, payload, _reason:
                            rows.append((kind, json.loads(json.dumps(payload)))) or 1)
    monkeypatch.setattr("app.apps.rpg.narration.game_master.chronicle_digest.on_line", lambda _document: [])
    return rows


def _ask(monkeypatch: pytest.MonkeyPatch, model: _Model | None, document: dict[str, Any]) -> dict[str, Any]:
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", lambda: model)
    return layer_call.write_layer("s", document, QUEST, 3)


def test_a_layer_is_written_checked_and_kept_for_its_question(monkeypatch, stored) -> None:
    document, model = _asked(), _Model(_draft(), FINE)
    assert _ask(monkeypatch, model, document)["reason"] == f"layer:{QUEST}:who"
    kind, payload = stored[0]
    assert kind == "gm_layer" and payload["under"] == "who"
    assert CULPRIT in payload["draft"]["offered"]
    assert all(row["id"] and row["text"] for row in payload["draft"]["rests_on"])
    folded = writing.fold_layer(document, payload)
    after = _followed(play(document, *folded.changes)[0])[0]
    assert layer(after, "w2")["question"] == "Who was the ledger for?"


def test_the_writer_is_given_what_it_needs_and_no_secret(monkeypatch, stored) -> None:
    document, model = _asked(), _Model(_draft(), FINE)
    document["simulation_state"]["world_model"]["npcs"][WITNESS]["secrets"] = [SECRET]
    _ask(monkeypatch, model, document)
    asked, judge = model.asked
    assert "She never reads anything she steals." in asked  # what doesn't add up
    assert "Orik saw Liora by the press." in asked and "liora-fen/role" in asked
    assert '"LEAVE_OUT":["Orik' in asked
    assert '"keeps_something":true' in asked and "archon's seal" not in asked + judge
    assert '"new_people_at_most":2' in asked and '"last_question_of_the_quest":false' in asked
    # The judge sees the new line beside the whole record, and the clues beside what they are said to show.
    assert "Orik carried a parcel to the copyist nine days ago." in judge and "he practised the one line" in judge
    assert "Corvin Hale paid Liora" not in judge


def test_the_judge_is_told_who_says_each_clue_and_what_a_thing_is(monkeypatch, stored) -> None:
    draft = _draft()
    model = _Model(draft, FINE)
    _ask(monkeypatch, model, _asked())
    judge = model.asked[1]
    speaker = next(source["who"] for clue in draft["clues"] for source in clue["sources"] if source.get("who"))
    name = next((row["name"] for row in draft["people"] if row["key"] == speaker), None) or \
        _asked()["simulation_state"]["world_model"]["npcs"][speaker]["name"]
    assert f'"person: {name}"' in judge
    assert all(text in judge for text in draft["parts"].values())
    thing = next(clue["thing"] for clue in draft["clues"] if clue.get("thing"))
    assert thing["description"] in judge


def test_a_new_persons_trait_off_the_scale_is_brought_onto_it() -> None:
    draft, document = _draft(), _asked()
    draft["people"][0]["profile"]["temperament"]["caution"] = 8
    changes, _ = check(document, quest_of(document), draft)
    made = next(row for row in changes if isinstance(row, c.InventionAdded) and row.family == "person")
    assert '"caution": 5' in json.dumps([made.row, made.play])


def test_the_second_try_is_told_why_the_first_was_refused(monkeypatch, stored) -> None:
    model = _Model({**_draft(), "scope": "regional"}, _draft(), FINE)
    _ask(monkeypatch, model, _asked())
    assert "reaches too far" in model.asked[1] and '"PREVIOUS"' in model.asked[1]
    assert "draft" in stored[0][1]


def test_what_the_judge_finds_is_a_refusal_and_three_are_a_days_failed_try(monkeypatch, stored) -> None:
    said = {"problems": [{"where": "line-1", "why": "Orik was at the grove all that day."}]}
    document, model = _asked(), _Model(_draft(), said, _draft(), said, _draft(), said)
    report = _ask(monkeypatch, model, document)
    assert "at the grove all that day" in model.asked[2] and len(report["dropped"]) == 3
    assert stored[0][1]["failed"] is True and "at the grove" in stored[0][1]["reason"]
    after = play(document, *writing.fold_layer(document, stored[0][1]).changes)[0]
    assert len(writing_under(quest_of(after), "who")["days"]) == 1
    assert layer_call.write_layer("s", after, QUEST, 3)["reason"] == "no question waits"


@pytest.mark.parametrize("replies", [
    (), (RuntimeError("down"),), ("no",) * 3, (_draft(), "no") * 3, (_draft(), RuntimeError("down")) * 3])
def test_no_model_no_json_and_a_judge_that_cant_be_read_all_fail_the_day(monkeypatch, stored, replies) -> None:
    _ask(monkeypatch, _Model(*replies) if replies else None, _asked())
    assert [payload.get("failed") for _, payload in stored] == [True]


def test_a_draft_cant_say_whom_it_was_offered(monkeypatch, stored) -> None:
    made_up = {**_draft(), "offered": ["npc:elyra-moonroot"], "keeper": "npc:elyra-moonroot",
               "rests_on": [{"id": "liora-fen/happened-1", "text": "Liora sank a barge."}]}
    _ask(monkeypatch, _Model(made_up, made_up, made_up), _asked())
    assert stored[0][1]["failed"] is True


def test_a_committed_turn_queues_each_layer_asked_for_once(monkeypatch) -> None:
    from app.apps.rpg.session.jobs import game_master_job as job

    queued: list[tuple[str, str]] = []
    monkeypatch.setattr(job, "enqueue_game_master",
                        lambda _session, _revision, why, **kwargs: queued.append((why, kwargs["key"])))
    document = _asked()
    job.queue_layers("s", document, 9)
    asked_at = writing.jobs_wanted(document["simulation_state"])[0][2]
    assert queued == [(f"layer:{asked_at}:{QUEST}", f"rpg.game_master:layer:s:{QUEST}:who:{asked_at}")]
    job.queue_layers("s", _on(world()), 9)  # nothing found yet
    assert len(queued) == 1


# -- a story of the hero's own talk, told the same way (Q-819) -----------------------------------------------------------


def _lead(document: dict[str, Any]) -> tuple[dict[str, Any], str]:
    document["simulation_state"]["quest_state"]["quests"] = []
    document["simulation_state"]["world_model"]["knowledge"] = [{"npc_id": CULPRIT, "facts": [
        {"fact_id": "ferry", "text": "The ferry stopped in spring.", "shares": "freely", "hook": True}]}]
    noted = note_lead(document["simulation_state"], CULPRIT, [c.KnowledgeShared(npc_id=CULPRIT, fact_id="ferry")],
                      pledge=False, topics=[], revision=5)
    return play(document, *noted)[0], noted[0].lead_id


def _first(**changed: Any) -> dict[str, Any]:
    draft = _draft()
    draft.update(rests_on=["liora-fen/role"], question="Who keeps writing to Liora about a barge?",
                 about="the letters about a barge",
                 answer="Corvin Hale writes them, since Liora's old employer lost the barge on purpose.",
                 parts={"A": "Corvin Hale writes the letters", "B": "The barge was lost on purpose"},
                 new_lines=[], loose_end={**draft["loose_end"], "about": ["corvin"]})
    draft["clues"][0] = {**draft["clues"][0], "sources": [{"spot": "crate"}], "line": "A crate of unsent letters."}
    draft["clues"][2]["sources"] = [{"who": CULPRIT, "shares": "freely"}]
    draft["spots"].append({"key": "crate", "name": "a crate by the wall", "at": HERE, "difficulty": 9})
    draft["endings"][0]["needs"] = {"here": [CULPRIT], "show": ["blots"]}
    draft["endings"][0]["effects"] = [{"regard": {"who": "corvin", "delta": -20}}]
    return {"title": "Letters About a Barge", "premise": "Somebody writes to Liora every ninth day.",
            "stakes": "She has stopped opening them.", "reward": {"xp": 40, "copper": 60}, "layer": draft, **changed}


def test_with_written_layers_on_a_lead_becomes_a_question_with_more_under_it(monkeypatch, stored) -> None:
    document, lead = _lead(_on(world()))
    model = _Model(_first(), FINE)
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", lambda: model)
    assert story_call.write_story("s", document, lead)["reason"] == f"story:{lead}", model.asked[-1][-2000:]
    assert "told as a question worth asking" in model.asked[0] and '"LEAD"' in model.asked[0]
    kind, payload = stored[0]
    assert kind == "gm_story"
    folded = story.fold_story(document, payload)
    assert not folded.refused, folded.refused
    after = play(document, *folded.changes)[0]
    made = next(quest for quest in L.quests(after["simulation_state"]) if quest["title"] == "Letters About a Barge")
    assert made["status"] == "available"  # asked for by the one it is about, who is here
    assert made["layers"][0]["question"].startswith("Who keeps writing") and made["story"] is True


def test_a_companions_own_story_keeps_its_steps_and_so_does_every_story_with_the_setting_off() -> None:
    on, off = _on(world())["simulation_state"], world()["simulation_state"]
    assert writing.layered_lead(on, {"kind": "reveal"}) and not writing.layered_lead(on, {"kind": "personal"})
    assert not writing.layered_lead(off, {"kind": "reveal"})


def test_a_first_question_that_gives_its_answer_away_in_its_title_is_refused(monkeypatch, stored) -> None:
    document, lead = _lead(_on(world()))
    told = _first(premise="Corvin Hale writes them, since Liora's old employer lost the barge on purpose.")
    model = _Model(told, _first(title=""))
    monkeypatch.setattr("app.apps.rpg.foundation.llm_app_gateway.build_app_llm_gateway", lambda: model)
    story_call.write_story("s", document, lead)
    assert "tells its answer" in model.asked[1]
    assert stored[-1] == ("gm_story", {"lead_id": lead, "failed": True})

