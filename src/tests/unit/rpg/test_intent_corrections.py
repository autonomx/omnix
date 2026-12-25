"""Each correction of the model's reading has a name, and a line says which of them changed what it does
(session/turn/intent_corrections.py). The names change nothing: they are the record by which one no longer needed is found."""
from __future__ import annotations

import ast
import inspect
import logging

from app.apps.rpg.rules.intent.reading import SceneEntity, SceneView
from app.apps.rpg.session.turn import intent
from app.apps.rpg.session.turn.intent_corrections import Corrections
from tests.unit.rpg.test_turn_intent import SCENE, _gateway


def test_a_line_read_as_the_model_read_it_names_no_correction(monkeypatch) -> None:
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9}]}')
    read = intent.read_with_model({}, SCENE, "I greet Bran")
    assert read.reading is not None and read.reading.family == "talk" and read.corrections == ()


def test_a_corrected_line_names_what_corrected_it_and_keeps_its_reason(monkeypatch, caplog) -> None:
    scene = SceneView((*SCENE.entities, SceneEntity("item:gaff", "item", ("Gaff",), here=True)))
    _gateway(monkeypatch, '{"readings": [{"family": "sell", "target_id": "item:gaff", "second_target_id": "npc:bran", '
                          '"confidence": 0.7, "asks": true}]}')
    with caplog.at_level(logging.INFO, logger="app.apps.rpg.session.turn.intent_corrections"):
        read = intent.read_with_model({}, scene, "Bran, what's my gaff worth to you?")
    assert read.corrections == ("worth_asked",)
    assert read.reading is not None and read.reading.reason == "model_reading"  # rules compare it: the name is kept apart
    [line] = [row.getMessage() for row in caplog.records]
    assert "by=worth_asked read=sell decided=talk" in line and "gaff" not in line  # never the player's words


def test_a_correction_that_comes_to_what_the_model_read_is_not_named(monkeypatch) -> None:
    """A name made an id, or an unsure reading made sure, changes what is played; a sure reading made surer does not."""
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "Bran", "confidence": 0.9}]}',
             '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.4}]}',
             '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.7}]}')
    assert intent.read_with_model({}, SCENE, "I greet Bran").corrections == ("words_to_ids",)
    unsure = intent.read_with_model({}, SCENE, "Talk to Bran")  # sure enough to be played only once corrected
    assert unsure.reading is not None and unsure.corrections
    surer = intent.read_with_model({}, SCENE, "Talk to Bran")  # sure enough as it was: the same act, and nothing named
    assert surer.reading is not None and surer.corrections == ()
    monkeypatch.setattr(intent, "_level_choices", lambda *_args: ["attribute:constitution", "attribute:dexterity"])
    _gateway(monkeypatch, '{"readings": [{"family": "grow", "target_id": "", "confidence": 0.55, '
                          '"slots": {"choice": "attribute:constitution"}}]}')
    grown = intent.read_with_model({}, SCENE, "I raise my constitution")  # its name was looked for, and was right already
    assert grown.reading is not None and grown.reading.confidence > 0.55 and grown.corrections == ()


def test_the_record_keeps_the_order_names_each_once_and_skips_a_step_that_changed_nothing() -> None:
    fix = Corrections()
    assert fix(["a"], "first", was=["b"]) == ["a"]
    assert fix({"target_id": "x", "second_target_id": ""}, "same", was={"target_id": "x"})["target_id"] == "x"
    fix("read", "second")
    fix("read again", "first")
    assert fix.names == ["first", "second"]


def test_every_reading_the_intent_reader_puts_in_place_of_the_model_s_is_named() -> None:
    """A correction added without a name would be one nobody could find again."""
    tree = ast.parse(inspect.getsource(intent._read))
    named = {id(inner) for call in ast.walk(tree) if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "fix"
             for inner in ast.walk(call)}
    unnamed = [node.lineno for node in ast.walk(tree)
               if isinstance(node, ast.Call) and id(node) not in named
               and (getattr(node.func, "id", "") == "IntentCandidate"
                    or getattr(node.func, "id", "") == "ModelReading" and {"reading", "between"} & {key.arg for key in node.keywords})]
    assert unnamed == [], f"name these lines of intent._read with fix(..., name): {unnamed}"
