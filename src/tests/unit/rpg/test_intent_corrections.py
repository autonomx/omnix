"""Each correction of the model's reading has a name, and a line says which of them changed what it does
(session/turn/intent_corrections.py). The names change nothing: they are the record by which one no longer needed is found."""
from __future__ import annotations

import importlib
import logging
import pkgutil

from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
from app.apps.rpg.session.turn import corrections, intent
from app.apps.rpg.session.turn.corrections import order
from app.apps.rpg.session.turn.intent_corrections import Corrections
from app.apps.rpg.session.turn.intent_line import Correction, Line, corrected, settled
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


def test_every_correction_has_its_place_in_the_order_once_and_a_line_it_is_for() -> None:
    """One written and not listed would never run; one listed twice would leave a name that says nothing of which it was."""
    written = {(module.name, name) for module in pkgutil.iter_modules(corrections.__path__)
               for name, one in vars(importlib.import_module(f"{corrections.__name__}.{module.name}")).items()
               if module.name != "order" and isinstance(one, Correction)}
    names = [one.name for one in order.EVERY]
    assert sorted(names) == sorted(name for _, name in written)
    assert len(names) == len(set(names))
    assert [one.name for one in order.EVERY if not one.example.strip() or not (one.apply.__doc__ or "").strip()] == []
    assert {family for one in order.EVERY for family in one.families} <= set(intent.FAMILIES)


def _line(*families: str) -> Line:
    return Line({}, {}, SCENE, "I greet Bran", [], [], [],
                readings=[IntentCandidate(family=family, confidence=0.9, reason="model_reading") for family in families])


def _as(family: str):
    return lambda line: line.first_with(family=family)


def test_corrections_run_in_order_each_on_what_the_one_before_left() -> None:
    fix, line = Corrections(), _line("talk")
    asked, told_, never = (Correction("asked", "x", _as("ask_price"), frozenset({"talk"})),
                           Correction("told", "x", _as("status"), frozenset({"ask_price"})),
                           Correction("never", "x", _as("move"), frozenset({"talk"})))
    assert corrected(line, (asked, told_, never), fix) is None
    assert [row.family for row in line.readings] == ["status"] and fix.names == ["asked", "told"]


def test_what_settles_a_line_ends_its_corrections_and_of_several_as_one_the_first_to_speak_is_run() -> None:
    fix, line = Corrections(), _line("talk", "look")
    silent, first, second = Correction("silent", "x", lambda _: None), Correction("first", "x", _as("give")), Correction("second", "x", _as("sell"))
    settles = Correction("settles", "x", lambda line: settled("rest"))
    read = corrected(line, ((silent, first, second), settles, second), fix)
    assert read is not None and read.reading is not None and read.reading.family == "rest"
    assert [row.family for row in line.readings] == ["give", "look"] and fix.names == ["first", "settles"]


def test_a_correction_for_a_family_is_not_asked_of_a_line_read_as_nothing() -> None:
    fix, line = Corrections(), _line()
    assert corrected(line, (Correction("one", "x", _as("give"), frozenset({"talk"})),), fix) is None and fix.names == []


def test_a_growth_named_when_the_model_read_nothing_is_read(monkeypatch) -> None:
    """The line's own words name it: an answer with no reading at all broke the reader."""
    monkeypatch.setattr(intent, "_level_choices", lambda *_args: ["attribute:constitution", "attribute:dexterity"])
    _gateway(monkeypatch, '{"readings": [], "question": "Which do you mean?", "question_about": "grow"}')
    read = intent.read_with_model({}, SCENE, "I raise my constitution")
    assert read.reading is not None and (read.reading.family, read.reading.slots.choice) == ("grow", "attribute:constitution")


def test_listening_in_is_a_try_at_hearing_whatever_it_was_read_as(monkeypatch) -> None:
    _gateway(monkeypatch, '{"readings": [{"family": "look", "confidence": 0.7, "slots": {"status": ["doings"]}}]}')
    read = intent.read_with_model({}, SCENE, "I listen in on what they are saying")
    assert read.reading is not None and (read.reading.family, read.reading.reason) == ("check", "check:notice")
    assert read.corrections == ("listens",)
