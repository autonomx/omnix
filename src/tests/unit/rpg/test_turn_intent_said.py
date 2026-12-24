"""A line that names somebody here is said to them, however unsure the reading is (the storytelling run of 2026-12-24,
docs/rpg/improvements-after-vesper-9.md, 5)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.intent.reading import SceneEntity, SceneView
from tests.unit.rpg.test_turn_intent import _gateway

JUNO, DELL = "npc:juno", "npc:dell"
DOCKS = SceneView((SceneEntity(JUNO, "person", ("Juno Rask", "Juno", "the union leader"), here=True),
                   SceneEntity(DELL, "person", ("Dell Lomax",), here=True),
                   SceneEntity("npc:vale", "person", ("Nadi Vale",), here=False)))


def _read(monkeypatch, answer: str, line: str, scene: SceneView = DOCKS):
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch, answer)
    return intent.read_with_model({}, scene, line)


@pytest.mark.parametrize("line, whom, trusted", [
    ("talk to Juno", JUNO, True), ("aks Juno Rask about identity credit", JUNO, True), ("I speak with Lomax", DELL, True),
    ("I say something to somebody", JUNO, False)])
def test_talk_with_somebody_the_line_names_is_trusted_however_unsure(monkeypatch, line: str, whom: str, trusted: bool) -> None:
    read = _read(monkeypatch, f'{{"readings": [{{"family": "talk", "target_id": "{whom}", "confidence": 0.3}}]}}', line)
    assert (read.reading is not None and (read.reading.family, read.reading.target_id) == ("talk", whom)) is trusted, read


def test_two_unsure_readings_are_not_made_one(monkeypatch) -> None:
    read = _read(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:juno", "confidence": 0.3}, '
                              '{"family": "attack", "target_id": "npc:juno", "confidence": 0.3}]}', "I go for Juno")
    assert read.reading is None


def test_a_question_that_calls_somebody_is_theirs_and_a_wish_is_the_storytellers(monkeypatch) -> None:
    wish = '{"readings": [{"family": "status", "confidence": 0.8, "asks": %s, "slots": {"status": ["storyteller"]}}]}'
    asked = _read(monkeypatch, wish % "true", "Juno, who are you?").reading
    assert asked is not None and (asked.family, asked.target_id, asked.asks) == ("talk", JUNO, True)
    for line in ("make the narration shorter", "can you make the telling shorter?"):
        kept = _read(monkeypatch, wish % "false", line).reading
        assert kept is not None and (kept.family, kept.slots.status) == ("status", ("storyteller",)), line


def test_an_unsure_question_aimed_at_somebody_here_is_put_to_them_and_no_blow_falls(monkeypatch) -> None:
    unsure = '{"readings": [{"family": "attack", "target_id": "%s", "confidence": 0.3, "asks": true}]}'
    asked = _read(monkeypatch, unsure % JUNO, "what if I punched the union leader?").reading
    assert asked is not None and (asked.family, asked.target_id, asked.asks) == ("talk", JUNO, True)
    assert _read(monkeypatch, unsure % "npc:vale", "what if I punched somebody?").reading is None  # whom to ask isn't guessed
