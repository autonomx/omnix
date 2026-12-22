"""What the models that write are told of a deep quest (docs/rpg/design/deep-quests.md, section 6)."""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.narration.narrative_engine.writer import writer_payload
from app.apps.rpg.rules.chatter import withheld
from app.apps.rpg.rules.quest import telling
from tests.unit.rpg.deep_quest_world import HERE, SHED, find, layered_quest, play, quest_of, world


def _simulation(document: dict) -> dict:
    return document["simulation_state"]


def _every_line() -> list[str]:
    return [clue["line"] for layer in layered_quest()["layers"] for clue in layer["clues"]]


def test_the_narrator_is_told_the_question_and_nothing_else_before_anything_is_found() -> None:
    told = telling.for_narrator(_simulation(world()))
    assert told["odd"] == []
    assert told["questions"] == ["The Quiet Ledger: Who took the ledger?"]
    text = json.dumps(told)
    assert not [line for line in _every_line() if line in text]
    assert "Mud has dried" not in text and "torn note" not in text  # the shed wasn't searched


def test_a_searched_spot_shows_its_first_sights_among_the_ordinary_things() -> None:
    document = play(world(), c.SpotSearched(location_id=HERE, spot_id=SHED, name="the shed"))[0]
    told = telling.for_narrator(_simulation(document))
    assert "Mud has dried on the boards." in told["in_sight"]
    assert told["odd"] == []  # a first sight is never one of the odd things
    assert "Her boot prints are in the shed." not in json.dumps(told)


def test_what_was_found_and_what_never_added_up_may_be_told_as_strange() -> None:
    document = find(world(), "who", "seen", "note")
    told = telling.for_narrator(_simulation(document))
    assert "Liora was by the press." in told["odd"]
    loose = quest_of(document)["layers"][0]["loose_end"]["line"]
    assert loose in told["odd"]
    assert quest_of(document)["layers"][1]["question"] not in json.dumps(told)


def test_a_place_without_spots_and_no_such_quest_tells_the_writer_nothing_new() -> None:
    simulation = _simulation(world())
    simulation["quest_state"]["quests"] = []
    for place in simulation["world_model"]["locations"].values():
        place.pop("spots", None)
    assert telling.for_narrator(simulation) == {}


def test_the_writer_is_held_to_it_in_the_scene_and_a_speaker_is_not_told() -> None:
    plan = SimpleNamespace(beats=[], must_answer="", mode="scene", profile=SimpleNamespace(value="immersive"),
                           word_budget=(40, 90))

    def payload(**metadata: object) -> dict:
        request = SimpleNamespace(request_id="r", turn_id="t", player_input="I look", metadata=metadata,
                                  authoritative_outcome={})
        return writer_payload(request, plan, [])

    told = payload(looked_into={"odd": ["Liora was by the press."], "in_sight": ["a lamp"]})
    assert told["looked_into"] == {"odd": ["Liora was by the press."], "in_sight": ["a lamp"]}
    assert any("hides nothing" in rule for rule in told["forbidden_rules"])
    assert len(payload()["forbidden_rules"]) == len(told["forbidden_rules"]) - 5
    talk = payload(looked_into={"odd": ["x"]}, dialogue_quality_context={"llm_prose_required": True})
    assert "looked_into" not in talk


def test_small_talk_is_kept_off_what_the_hero_has_not_found() -> None:
    kept = withheld(_simulation(world()))
    assert "Orik saw Liora by the press." in kept and "Liora took it at night." in kept
    after = withheld(_simulation(find(world(), "who", "seen", "note")))
    assert "Orik saw Liora by the press." not in after and "Liora took it at night." not in after


def test_the_objective_every_reader_sees_is_the_question_it_is_on() -> None:
    assert quest_of(world())["objective"] == "Who took the ledger?"
