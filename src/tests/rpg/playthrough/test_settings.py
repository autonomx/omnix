"""Playthrough: the campaign's settings (docs/rpg/design/settings.md), through the production routes."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def _settings(play) -> dict[str, str]:
    shown = play.client.get(f"/api/rpg/sessions/{play.session_id}/settings")
    assert shown.status_code == 200, shown.text[:300]
    return {row["key"]: row["value"] for group in shown.json()["groups"] for row in group["settings"]}


def _change(play, command: str, **chosen: str):
    return play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                            json={"command": command, "settings": chosen})


def _clock(play) -> int:
    return int(play.simulation()["environment"]["absolute_minutes"])


def test_the_wizards_choices_start_the_settings_and_a_change_is_a_turn_that_rules_follow(launch) -> None:
    play = launch("aurelia", gameplay={"difficulty": "story", "economy_pressure": "strict"})
    chosen = _settings(play)
    assert (chosen["hunger"], chosen["checks"], chosen["prices"], chosen["time_pace"]) == ("slow", "easy", "high", "normal")

    turns, clock, rows = play.turn_count(), _clock(play), len(play.turn_rows())
    changed = _change(play, "Settings: Thirst Off, Time pace Fast.", thirst="off", time_pace="fast")
    assert changed.status_code == 200, changed.text[:300]
    assert changed.json()["visible_response"]["plain_text"] == "Settings changed: Thirst Off, Time pace Fast."
    assert (play.turn_count(), _clock(play)) == (turns, clock)  # no time, and not a turn of the hero's
    assert len(play.turn_rows()) == rows + 1  # but a turn in the story
    assert _settings(play)["thirst"] == "off"

    thirst, clock = int(play.survival().get("thirst") or 0), _clock(play)
    play.turn("look around")
    assert int(play.survival().get("thirst") or 0) == thirst  # thirst no longer rises
    assert _clock(play) - clock == 20  # a look takes twice its ten minutes

    assert _change(play, "Settings: Thirst Off.", thirst="off").status_code == 409  # already so


def test_undo_takes_a_settings_change_back(launch) -> None:
    play = launch("aurelia")
    assert _change(play, "Settings: Hunger Fast.", hunger="fast").status_code == 200
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200, undone.text[:300]
    assert _settings(play)["hunger"] == "normal"


def test_a_hardcore_campaigns_settings_only_get_harder(launch) -> None:
    play = launch("aurelia", gameplay={"permadeath": True})
    refused = _change(play, "Settings: Hunger Off.", hunger="off")
    assert refused.status_code == 409 and "only get harder" in refused.text
    assert _change(play, "Settings: Hunger Fast.", hunger="fast").status_code == 200


def _presets(play) -> dict[str, dict]:
    shown = play.client.get(f"/api/rpg/sessions/{play.session_id}/settings")
    assert shown.status_code == 200, shown.text[:300]
    return {preset["key"]: preset for group in shown.json()["groups"] for preset in group["presets"]}


def test_a_preset_is_chosen_as_one_turn_and_undone_as_one(launch) -> None:
    play = launch("aurelia", gameplay={"difficulty": "story"})
    shown = _presets(play)
    assert (shown["needs"]["value"], shown["road_danger"]["value"], shown["road_meetings"]["value"]) == (
        "gentle", "fewer", "normal")

    rows = len(play.turn_rows())
    harsh = next(option["settings"] for option in shown["needs"]["options"] if option["value"] == "harsh")
    assert _change(play, "Settings: Needs Harsh.", **harsh).status_code == 200
    assert len(play.turn_rows()) == rows + 1
    assert _presets(play)["needs"]["value"] == "harsh"

    assert play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={}).status_code == 200
    assert _presets(play)["needs"]["value"] == "gentle"
