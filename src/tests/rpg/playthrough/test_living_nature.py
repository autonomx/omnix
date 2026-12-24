"""Playthrough: a flood in the hero's way (docs/rpg/design/living-nature.md, 4.4 and section 11). On the Market Road the
climb to the pass goes under water: a hero who knows nothing of it sets out, is stopped at the place before it and has
it on the map; one who knows is offered a way through it, slow; and one who waits where the water comes is woken to it.
"""
from __future__ import annotations

from typing import Any

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

AT = "location:market-road:"
ROAD, PASS, TAVERN, HOLLOW = AT + "northern-road", AT + "glimmerdeep-pass", AT + "rusty-flagon", AT + "frostpine-hollow"
CLIMB = "route:market-road:the-climb"
HOUR, DAY = 60, 1440


def _clock(play: Any) -> int:
    return int(play.simulation()["environment"]["absolute_minutes"])


def _flood(play: Any, *, here: str, place: str = PASS, roads: tuple[str, ...] = (CLIMB,), closes: int = -HOUR,
           known: bool = False, setting: str = "normal") -> dict[str, Any]:
    """A flood kept in the campaign, with its height ``closes`` minutes from now, and the hero ``here``."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    now = int(simulation["environment"]["absolute_minutes"])
    simulation["campaign_rules"]["settings"]["floods_and_wildfires"] = setting
    hero = simulation["player_state"]
    hero["location_id"] = simulation["location_id"] = here
    high = now + closes
    day = high // DAY - 1
    region = simulation["world_model"]["locations"][place]["region_id"]
    seen = {"stage": "height", "minute": now}
    event = {"id": f"flood|{region}|{day}", "kind": "flood", "source": "season", "region_id": region, "origin": place,
             "day": day, "sign_from": high - 12 * HOUR, "high_from": high, "after_from": high + 3 * DAY,
             "ends": high + 6 * DAY, "taken": [{"place_id": place, "from": high, "roads": list(roads)}], "reached": [],
             "refuges": [], "known": {**seen, "how": "saw", "places": {}, "roads": {road: seen for road in roads}}
             if known else {}}
    simulation["nature"] = {**(simulation.get("nature") or {}), "events": {event["id"]: event}}
    save_session(session, compact=False)
    return event


def _notices(answer: dict[str, Any]) -> str:
    shown = answer["outcome"]["presentation"]
    return " ".join([*shown["notices"], *(str(line) for line in shown.get("lines") or [])])


def _overlay(play: Any) -> dict[str, Any]:
    chain = play.client.get(f"/api/rpg/sessions/{play.session_id}/map-chain")
    assert chain.status_code == 200, chain.text[:300]
    map_id = chain.json()["chain"][0]
    drawn = play.client.get(f"/api/rpg/sessions/{play.session_id}/maps/{map_id}/overlay")
    assert drawn.status_code == 200, drawn.text[:300]
    return drawn.json()["overlay"]


def test_a_journey_stops_before_a_road_the_water_has_and_the_map_has_it_from_then_on(launch) -> None:
    play = launch("starter")
    _flood(play, here=TAVERN)
    assert "nature" not in _overlay(play)  # nobody told them
    answer = play.turn("travel to Glimmerdeep Pass")
    assert play.location() == ROAD, answer["outcome"]
    assert "under water" in str(answer["outcome"])
    assert "nature_event_began" not in str(answer) and "after_from" not in str(answer)
    (road,) = _overlay(play)["nature"]["roads"]
    assert road["id"] == CLIMB and road["stage"] == "height" and "You know no way round." in road["text"]


def test_shut_in_one_goes_through_the_water_slowly_by_a_check(launch) -> None:
    play = launch("starter")
    _flood(play, here=HOLLOW, place=PASS, known=True,
           roads=("route:market-road:descent-to-the-hollow", "route:market-road:haven-road"))
    shown = play.turn("look around")["outcome"]["presentation"]["suggestions"]
    through = [row for row in shown if "through" in f"{row['label']} {row['command']}".casefold()]
    assert through, [row["label"] for row in shown]
    before = _clock(play)
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": through[0]["command"], "card": through[0]["action"]})
    assert response.status_code == 200, response.text[:300]
    assert play.location() != HOLLOW and _clock(play) - before >= 2 * HOUR


def test_a_long_wait_stops_at_the_minute_the_water_comes(launch) -> None:
    play = launch("starter")
    before = _clock(play)
    _flood(play, here=PASS, closes=3 * HOUR)
    answer = play.turn("wait for eight hours")
    assert 3 * HOUR <= _clock(play) - before < 4 * HOUR, answer["outcome"]
    assert "water" in str(answer["outcome"]["presentation"])
    # and nobody lies down to sleep in it
    slept = play.turn("I sleep until morning")
    assert _clock(play) - before < 5 * HOUR, slept["outcome"]
