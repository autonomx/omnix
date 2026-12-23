"""Playthrough: an event changes someone, through the real turn and the real day
(docs/rpg/design/conduct-and-character.md, section 6). The rules of whom and how rarely are in
``unit/rpg/test_character_changing.py``."""
from __future__ import annotations

import json
from typing import Any

from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.test_conduct import _Watched

pytestmark = POSTGRES
KEY = '"what_has_become_of_them":'  # as a key of the plan: the instructions name it always


def test_a_robbed_person_is_changed_by_the_next_day_and_it_shows_when_they_speak(launch, monkeypatch) -> None:
    from app.apps.rpg.rules.character import day

    monkeypatch.setattr(day, "_leaves_a_mark", lambda *_: True)
    watched = _Watched(launch("starter"))
    play = watched.play
    assert play.simulation()["campaign_rules"]["settings"]["people_change"] == "usual"  # a new game's own
    watched.moves("npc:bran", away=("npc:mira", "npc:elara"))
    assert KEY not in watched.talks_to("npc:bran")

    def robbed(simulation: dict[str, Any]) -> None:
        today = simulation["environment"]["absolute_minutes"] // 1440
        simulation["characters"] = {"events": {"robbed:act:1:npc:bran": {
            "id": "robbed:act:1:npc:bran", "person": "npc:bran", "event": "robbed", "cause": "act:1", "day": today,
            "learned": today}}}

    watched.edit(robbed)
    for _ in range(16):  # past midnight
        waited = watched.turn("wait an hour")
        if play.simulation()["characters"].get("changed"):
            break
    held = play.simulation()["characters"]
    assert set(held["changed"]) == {"npc:bran"} and not held.get("events")
    assert "characters" not in json.dumps(waited["outcome"]) and "character_changed" not in json.dumps(waited)
    watched.moves("npc:bran")
    assert KEY in watched.talks_to("npc:bran")
    assert play.simulation()["characters"]["noticed"].keys() == {"npc:bran"}
    here = play.client.get(f"/api/rpg/sessions/{play.session_id}").json()
    assert "Changed since " in json.dumps(here) and "what_has_become_of_them" not in json.dumps(here)
