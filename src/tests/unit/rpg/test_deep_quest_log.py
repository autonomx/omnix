"""What a deep quest shows its player, and what never leaves the server (docs/rpg/design/deep-quests.md, 4 and 6)."""
from __future__ import annotations

import json
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts
from app.apps.rpg.narration.presentation.turn_outcome import build_turn_outcome
from app.apps.rpg.rules.quest import log, matters
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.settling import settle
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.session.turn.suggestions import suggestions
from tests.unit.rpg.deep_quest_world import (
    CULPRIT,
    GIVER,
    HERE,
    LOCKER,
    QUEST,
    WITNESS,
    done,
    find,
    killed,
    layer,
    layered_quest,
    of,
    play,
    quest_of,
    world,
)

# Words only the server may hold until they are earned.
UNFOUND = ("Orik saw Liora", "boot prints", "midnight, the usual", "heard the owl", "Mud has dried", "a torn note",
           "clue:note", "clue:tally", "a tally", "I owe him")
DEEP = ("Why did Liora want it", "She owes a lender", "Nobody lends that much", "Let her keep it", "Give the lender away")
ENDINGS = ("Take it to the archon", "Burn the note", "Make Liora give it back", "Tell Brindle", "front of an archon")
ANSWER = ("Liora took it at night", "It was Liora", "It went at night")


def row_of(document: dict[str, Any], played: int = 0) -> dict[str, Any]:
    return log.row(quest_of(document), document["simulation_state"], played=played)


def with_things(document: dict[str, Any]) -> dict[str, Any]:
    """Both hidden things lying in their spots, as a launch puts them there."""
    ground = document["simulation_state"].setdefault("world_items", {}).setdefault("by_location", {}).setdefault(HERE, [])
    for quest_layer in quest_of(document)["layers"]:
        ground += [{**clue["gives"], "first_sight": "It is damp."} for clue in quest_layer["clues"] if clue.get("gives")]
    return document


def missing_from(value: Any, *words: tuple[str, ...]) -> None:
    said = json.dumps(value, ensure_ascii=False, default=str)
    assert [word for group in words for word in group if word in said] == []


def test_a_quest_just_taken_shows_its_first_question_and_nothing_else():
    document = with_things(world())
    view = player_session_view(document)
    missing_from(view, UNFOUND, DEEP, ENDINGS, ANSWER)
    shown = next(row for row in view["simulation_state"]["quest_state"]["quests"] if row["quest_id"] == QUEST)
    assert shown["objective"] == "Who took the ledger?"
    assert shown["questions"] == [{"question": "Who took the ledger?", "state": "open", "clues": []}]
    assert "layers" not in json.dumps(view)


def test_a_quest_on_offer_shows_no_question():
    shown = row_of(world(taken=False))
    assert shown["questions"] == [] and shown["objective"] == "Find out who took the ledger"


def test_a_clue_is_shown_with_who_said_it_and_an_answer_with_what_can_be_done_now():
    quest = layered_quest()
    quest["layers"][0]["clues"][0]["said_by"] = WITNESS
    document = find(world(quest), "who", "seen")
    question, = row_of(document)["questions"]
    assert question["clues"] == [{"line": "Liora was by the press.", "from": "Orik Stonewake"}]
    assert "answer" not in question and "settle" not in question
    document = find(document, "who", "note")
    question = row_of(document)["questions"][0]
    assert question["answer"] == "Liora took it at night."
    assert [end["label"] for end in question["settle"]] == ["Tell Brindle", "Make Liora give it back", "Take it to the archon"]
    assert "one try" in next(end for end in question["settle"] if end["label"].startswith("Make"))["warning"]
    assert question["loose_end"]["line"] == "She never reads anything she steals." and question["loose_end"]["id"]
    missing_from(row_of(document), DEEP, ("Burn the note",))


def test_with_no_ending_to_take_the_log_says_so_and_not_which():
    quest = layered_quest()
    quest["layers"][0]["endings"] = [row for row in quest["layers"][0]["endings"] if row["id"] == "burn"]
    document = find(world(quest), "who", "seen", "note")
    question = row_of(document)["questions"][0]
    assert question["note"] == log.NOT_YET and "settle" not in question
    missing_from(question, ENDINGS)


def test_no_field_nobody_thought_of_is_let_through():
    quest = {**layered_quest(), "a_new_secret": "Liora did it"}
    quest["layers"][0]["another"] = "Liora did it"
    missing_from(player_session_view(world(quest)), ("Liora did it", "a_new_secret"))


def test_every_change_of_the_plan_is_left_out_or_named_with_what_it_may_carry():
    from app.apps.rpg.foundation.state.quest_layers import LAYER_CHANGES

    assert set(LAYER_CHANGES) | {c.SpotSearched, c.SightSeen, c.QuestPaid} <= {*log.PRIVATE, *log.SENT}
    assert not set(log.PRIVATE) & set(log.SENT)
    for kind, fields in log.SENT.items():
        assert set(fields) <= set(kind.model_fields)


def test_a_turns_report_carries_none_of_it():
    document = with_things(world())
    hidden = [c.LayerAdded(quest_id=QUEST, layer=layered_quest()["layers"][1]),
              c.QuestBottomReached(quest_id=QUEST, reason="last"),
              c.QuestOffered(quest_id=QUEST, npc_id=GIVER, quest=layered_quest()),
              c.QuestAdded(quest_id=QUEST, quest=layered_quest()),
              c.ItemAdded(item_id="item:a-torn-note", name="a scrap", fields={"clue": "clue:note", "first_sight": "Mud has dried"})]
    result = {"turn_pipeline": {"changes": [change.model_dump(mode="json") for change in hidden]}}
    outcome = build_turn_outcome(result, before=document, after=document).model_dump(mode="json")
    missing_from(outcome, UNFOUND, DEEP, ENDINGS, ANSWER, ("quest_bottom_reached", "layer_added"))
    assert reported(hidden[:2], before=document, after=document) == []


def test_a_thing_never_says_that_a_clue_is_in_it():
    document = find(world(), "who", "note")
    ground = document["simulation_state"]["world_items"]["by_location"][HERE]
    assert any(row.get("clue") == "clue:note" for row in ground)
    said = json.dumps(player_session_view(document))
    assert "clue:note" not in said and '"first_sight"' not in said


def test_what_lies_in_a_spot_is_shown_once_it_was_searched():
    document = with_things(world())
    assert not any("note" in str(row.get("name")) for row in spots.shown_ground(document["simulation_state"])[HERE])
    from tests.unit.rpg.deep_quest_world import SHED

    document = play(document, c.SpotSearched(location_id=HERE, spot_id=SHED))[0]
    shown = [row["name"] for row in spots.shown_ground(document["simulation_state"])[HERE]]
    assert "a torn note" in shown and "a tally" not in shown


def test_the_log_names_nobody_until_the_hero_has_been_at_it_a_while():
    document = world()
    simulation = document["simulation_state"]
    simulation["hero_knowledge"]["entries"][WITNESS] = {"kind": "met"}
    quest = quest_of(document)
    since = int(quest.get("clue_turn") or 0)
    assert log.hints(simulation, quest, since + log.HINT_AFTER - 1) == []
    one, two = (log.hints(simulation, quest, since + log.HINT_AFTER * n) for n in (1, 2))
    assert len(one) == 1 and one == two[:1] and len(two) == 2
    missing_from(two, UNFOUND)


def test_the_cards_offer_what_the_log_does():
    document = world()
    assert not [row for row in suggestions(document) if row.action.get("family") == "settle"]
    document = find(document, "who", "seen", "note")
    offered = [row for row in suggestions(document) if row.action.get("family") == "settle"]
    assert {row.label for row in offered} >= {"Tell Brindle", "Look into it"}
    assert not any(matters.out_of_reach(document["simulation_state"], row.action["target_id"]) for row in offered)


def test_an_ending_out_of_reach_is_never_named_in_the_turns_report():
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.run import _named_to_the_player

    document = find(world(), "who", "seen", "boots")
    burn = matters.matter_id("settle", QUEST, "who", "burn")
    assert matters.out_of_reach(document["simulation_state"], burn)
    document["runtime_state"]["dialogue_focus"] = {"target_id": GIVER}
    planned = PlannedAction(mechanic="settle", target_id=burn, ticks=0, reason="settle")
    assert _named_to_the_player(document, planned, True) == ("act", GIVER)
    document = find(document, "who", "note")
    tell = matters.matter_id("settle", QUEST, "who", "tell")
    assert _named_to_the_player(document, planned.model_copy(update={"target_id": tell}), True) == ("settle", tell)


def test_the_outcomes_facts_say_what_was_learned_and_how_it_was_settled():
    document = find(world(), "who", "seen", "note")
    after, changes, _ = done(document, settle(document["simulation_state"], QUEST, "who", "tell", turn_key="1"))
    settled = settle(document["simulation_state"], QUEST, "who", "tell", turn_key="1").changes
    said = [fact.text for fact in outcome_facts([*settled, *changes], after)]
    assert "The Quiet Ledger: Tell Brindle" in said and "The Quiet Ledger: complete" in said
    assert log.objective(quest_of(after)) == "Who took the ledger?"


@pytest.mark.parametrize("npc_id", [CULPRIT])
def test_a_question_out_of_reach_stands_in_the_log_as_lost(npc_id):
    quest = layered_quest()
    quest["layers"] = quest["layers"][1:]
    quest["layers"][0]["clues"] = quest["layers"][0]["clues"][:1]
    document, changes, _ = killed(world(quest), npc_id)
    assert of(changes, c.QuestionLost)
    question = row_of(document)["questions"][0]
    assert question["state"] == "lost" and layer(document, "why")["state"] == "lost"
    assert LOCKER not in json.dumps(question)


def test_a_button_of_the_log_is_a_turn_and_one_that_cant_be_done_is_refused(monkeypatch):
    from types import SimpleNamespace

    from app.apps.rpg.session.turn import run

    document, taken = find(world(), "who", "seen", "note"), {}
    monkeypatch.setattr(run, "run_planned_turn", lambda session, **kwargs: taken.update(kwargs) or {"ok": True})
    ctx = SimpleNamespace(session_id="s", player_input="You settle it.", trace_id="t")

    def pressed(ending_id: str) -> dict[str, Any]:
        return run.structured_turn(ctx, document, {"type": "matter", "matter_id": matters.matter_id("settle", QUEST, "who", ending_id)})

    assert pressed("tell") == {"ok": True}
    assert taken["planned"].mechanic == "settle" and of(taken["resolution"].changes, c.LayerSettled)
    refused = pressed("nothing-like-it")
    assert refused["error"] == "matter_refused" and refused["status_code"] == 409
