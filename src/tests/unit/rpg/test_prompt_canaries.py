"""The canary scan finds a world's secret in a recorded prompt (takes-inspector-pacing-settings.md, 2.4)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.model_calls import ModelBoundary
from app.apps.rpg.foundation.model_records import Part, model_call
from app.apps.rpg.rules.secrets import SECRET_FIELDS, for_the_model, secrets_held
from tests.rehearsal.rpg import recording
from tests.rehearsal.rpg.canaries import CANARY_FIELDS, Planted, leaks, plant, text_matches

_WORLD = {
    "npcs": {"npc:mara": {"name": "Mara", "role": "innkeeper", "secrets": ["She waters the ale with canal water."],
                          "goals": [{"goal_id": "g1", "summary": "Sell the inn before the flood.", "hidden": True},
                                    {"goal_id": "g2", "summary": "Find a new cook."}]}},
    "entities": [{"id": "e1", "name": "The Quarry", "hidden_truth": "The quarry is a tomb."},
                 {"id": "e2", "name": "A lead", "secret": True}],
    "creeds": {"c1": {"id": "c1", "name": "The Tide", "secret": "Their god has drowned."}},
    "search": {"secrets": ["card:1"]},
}


class _Provider:
    def chat_completion(self, messages, **kwargs):
        return SimpleNamespace(content="{}")


def _send(text: str, kind: str = "gm_direction", parts: tuple[Part, ...] = ()) -> None:
    with model_call(kind, parts=parts):
        ModelBoundary(_Provider()).chat_completion(messages=[{"role": "user", "content": text}])


def test_every_secret_field_is_canaried() -> None:
    assert SECRET_FIELDS == CANARY_FIELDS


def test_the_plant_marks_protected_strings_and_nothing_else() -> None:
    planted = Planted()
    marked = plant(_WORLD, planted)
    assert sorted(planted.fields.values()) == ["creeds.c1.secret", "entities[0].hidden_truth",
                                               "npcs.npc:mara.goals[0].summary", "npcs.npc:mara.secrets"]
    assert marked["entities"][1]["secret"] is True and marked["search"] == _WORLD["search"]
    assert marked["npcs"]["npc:mara"]["goals"][1] == _WORLD["npcs"]["npc:mara"]["goals"][1]
    assert plant(marked, Planted()) == marked  # planted once


def test_a_planted_leak_is_caught_and_a_filtered_view_is_clean() -> None:
    planted = Planted()
    marked = plant(_WORLD, planted)
    with recording.recorded() as run:
        _send(json.dumps(for_the_model(marked["npcs"]["npc:mara"] | {"goals": []}, list(secrets_held(marked["npcs"])))))
        _send(json.dumps(marked["npcs"]["npc:mara"]))  # ensure_ascii on: the token survives its escaping
    clean, leaky = run.records
    assert leaks([clean], planted) == [] and text_matches([clean], planted) == []
    assert {row.field for row in leaks([leaky], planted)} == {"npcs.npc:mara.secrets", "npcs.npc:mara.goals[0].summary"}


def test_a_secret_copied_without_its_canary_is_reported_by_its_text() -> None:
    planted = Planted()
    plant(_WORLD, planted)
    with recording.recorded() as run:
        _send("They say the Quarry is a TOMB!")
    assert leaks(run.records, planted) == []
    assert [row.field for row in text_matches(run.records, planted)] == ["entities[0].hidden_truth"]


def test_the_directors_own_secret_is_expected_only_in_its_part() -> None:
    planted = Planted()
    secret = plant(_WORLD, planted)["npcs"]["npc:mara"]["secrets"][0]
    with recording.recorded() as run:
        _send(f"WORLD {secret}", "gm_director", (Part("template", "WORLD "), Part("SECRET", secret)))
        _send(f"{secret} {secret}", "gm_director", (Part("WORLD", f"{secret} "), Part("SECRET", secret)))
    allowed, leaked = run.records
    assert [bool(row.expected) for row in leaks([allowed], planted)] == [True]
    assert [(row.part, bool(row.expected)) for row in leaks([leaked], planted)] == [("WORLD", False), ("SECRET", True)]


def test_a_canary_run_fails_on_a_leak_and_on_planting_nothing(monkeypatch) -> None:
    from app.apps.rpg.session import service

    saved = {}
    monkeypatch.setattr(service, "load_session", lambda session_id: _WORLD)
    monkeypatch.setattr(service, "save_session", lambda session, compact=True: saved.update(session))
    with pytest.raises(recording.CanaryLeak, match="npcs.npc:mara.secrets"):
        with recording.recorded(canaries=True):
            recording.plant_campaign("s1")
            _send(saved["npcs"]["npc:mara"]["secrets"][0])
    with pytest.raises(recording.CanaryLeak, match="proves nothing"):
        with recording.recorded(canaries=True):
            _send("hello")
    recording.plant_campaign("s1")  # outside a canary run: nothing is touched


def test_the_scripted_writers_payload_is_recorded_as_the_writers_request() -> None:
    write = recording.recorded_writer(lambda payload: {"blocks": payload["beats"]})
    with recording.recorded() as run, model_call("narrator"):
        assert write({"beats": [1], "mode": "scene"}) == {"blocks": [1]}
    [record] = run.records
    assert record.request["parts_cover"] == "all messages"
    assert [part.label for part in record.parts] == ["template", "beats", "mode", "json"]
