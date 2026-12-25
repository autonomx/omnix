"""Playthrough: wounds and illness (docs/rpg/design/disease-and-medicine.md, section 14). At Frost Haven, whose
innkeeper Marta treats the sick: an arm she sets, a fever she finds and doses, both by the cards the game offers; and
a fever that turns grave during a long wait, which stops it, is told word for word, and leaves the hero abed."""
from __future__ import annotations

from typing import Any

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

FROST_HAVEN = "location:market-road:frost-haven"
DAY = 1440


def _ailing(play: Any, **illness: int) -> int:
    """The hero at Frost Haven with a broken arm and a fever, its minutes from now; the minute it is there."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    now = int(simulation["environment"]["absolute_minutes"])
    simulation["campaign_rules"]["settings"]["sickness"] = "normal"
    hero = simulation["player_state"]
    hero["location_id"] = FROST_HAVEN
    hero["conditions"] = [{"kind": "broken_arm", "taken": now - 60, "set_state": "unset", "mends": now + 40 * DAY},
                          {"kind": "illness", "illness": "fever", "caught": now - 2 * DAY, "shows": now - 60,
                           "recovers": now + 4 * DAY, "ends": now + 6 * DAY,
                           **{key: now + minutes for key, minutes in illness.items()}}]
    save_session(session, compact=False)
    play.turn("look around")
    return now


def _held(play: Any, kind: str) -> dict[str, Any]:
    return next((row for row in play.player_state()["conditions"] if row["kind"] == kind), {})


def _cards(play: Any) -> list[dict[str, Any]]:
    shown = play.turn("look around")["outcome"]["presentation"]["suggestions"]
    return [row for row in shown if row["action"].get("family") == "treat"]


def _played(play: Any, card: dict[str, Any]) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": card["command"], "card": card["action"]})
    assert response.status_code == 200, response.text[:300]
    return response.json()


def test_a_healer_sets_an_arm_and_doses_a_fever_by_the_games_own_cards(launch) -> None:
    play = launch("starter")
    _ailing(play)
    before = play.purse()
    arm = next(row for row in _cards(play) if "Marta" in row["label"] and "limb" in row["label"])
    _played(play, arm)
    assert _held(play, "broken_arm")["set_state"] != "unset" and play.purse() < before
    paid = play.purse()
    fever = _held(play, "illness")
    dose = next(row for row in _cards(play) if "Marta" in row["label"] and "remedy" in str(row).casefold())
    _played(play, dose)
    now = _held(play, "illness")
    assert now["known"] is True and now["recovers"] < fever["recovers"] and play.purse() < paid


def test_a_fever_turned_grave_stops_a_long_wait_and_leaves_the_hero_abed(launch) -> None:
    play = launch("starter")
    now = _ailing(play, grave=90, recovers=5 * DAY, ends=7 * DAY, death_k=1)
    answer = play.turn("wait until tomorrow morning")
    clock = play.simulation()["environment"]["absolute_minutes"]
    fever = _held(play, "illness")
    assert fever["told"] <= clock < now + 90 + 12 * 60
    assert any("gravely ill" in line for line in answer["outcome"]["presentation"]["notices"])
    refused = play.turn("go to the Northern Watch")
    assert play.location() == FROST_HAVEN, refused["outcome"]
