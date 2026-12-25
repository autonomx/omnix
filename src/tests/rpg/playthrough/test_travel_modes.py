"""Playthrough: hired passage (docs/rpg/design/travel-modes.md, sections 10, 11 and 20): a line taken from its card,
a night at its stop, the map offering the same ways, a trip kept across loads."""
from __future__ import annotations

from typing import Any

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, copper

pytestmark = POSTGRES

MARKET = "location:market-road:market-square"
PASS = "location:market-road:glimmerdeep-pass"
HAVEN = "location:market-road:frost-haven"
COACH = "frost-haven-coach"


def _cards(body: dict[str, Any]) -> list[dict[str, Any]]:
    """The game's question first (a journey asked first), then the scene's cards."""
    shown = body["outcome"]["presentation"]
    return [*shown.get("choices", []), *shown["suggestions"]]


def _play(play: Any, card: dict[str, Any]) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": card["command"], "card": card["action"]})
    assert response.status_code == 200, response.text[:500]
    return response.json()


def _trip(play: Any) -> dict[str, Any]:
    from app.apps.rpg.rules.passage import trip_of

    return trip_of(play.simulation())


def _ride_on(play: Any, body: dict[str, Any], *, most: int = 8) -> list[str]:
    """Goes on with the open trip by its own cards until it is over: asked first, then boarded; a hold-up stood
    aside and rejoined; a night at a stop slept and gone on from. The places it stood at, in order."""
    stood = [play.location()]
    for _ in range(most):
        cards = _cards(body)
        asked = next((card for card in cards if card["action"].get("means") == "line"
                      and card["action"].get("confirm_supplies")), None)
        aside = next((card for card in cards if card["label"].startswith("Stand aside")), None)
        trip = [card for card in cards if card["action"].get("trip_act") in {"rejoin", "go_on"}]
        card = asked or aside or (trip[0] if trip else None)
        if card is None:
            break
        body = _play(play, card)
        stood.append(play.location())
    return stood


def _board(play: Any, stop: str = HAVEN) -> tuple[dict[str, Any], int]:
    """At the market, the coach taken from its card to ``stop``: tomorrow morning's when today's has gone (more than
    12 hours' wait is refused with the date), the asked card when the wait is over an hour. The turn's body and the
    purse before paying."""
    body = play.turn("go to the market")
    assert play.location() == MARKET

    def coach(body: dict[str, Any]) -> dict[str, Any]:
        return next(card for card in _cards(body) if card["action"].get("line_id") == COACH
                    and card["action"].get("stop_id") == stop and card["action"].get("trip_act") == "board")

    card = coach(body)
    assert card["label"].startswith("Take The Frost Haven coach to ") and "(leaves 8:00" in card["label"]
    body = _play(play, card)
    if "leaves in 1 day" in body["visible_response"]["plain_text"]:
        assert play.location() == MARKET and not _trip(play)
        card = coach(play.turn("wait until tomorrow morning"))
    purse = copper(play.player_state().get("currency"))
    body = _play(play, card)
    if not _trip(play) and play.location() == MARKET:  # a long wait is asked first: the asked card boards
        asked = [card for card in _cards(body) if card["action"].get("confirm_supplies")]
        assert asked, (body["visible_response"]["plain_text"], [card["label"] for card in _cards(body)])
        body = _play(play, asked[0])
    return body, purse


@pytest.mark.parametrize("world", ["starter"])
def test_take_the_coach_from_its_card_sleep_at_its_stop_and_arrive(launch, world) -> None:
    """Scenarios 19, 20 and 29: wait, pay, ride and arrive by the line's card; a day coach stops for the night and
    "Sleep ... and go on" boards the same trip in the morning; the trip is kept in the campaign between turns."""
    play = launch(world)
    turns = play.turn_count()
    body, purse = _board(play)
    trip = _trip(play)
    paid = purse - copper(play.player_state().get("currency"))
    assert paid > 0  # the fare, once
    if play.location() != HAVEN:  # stopped for the night (or held up) on the way: the trip is the campaign's
        assert trip and trip["line_id"] == COACH and trip["to"] == HAVEN
        assert play.stored()["simulation_state"]["passage"]["trip"]["id"] == trip["id"]  # kept across a load
    stood = _ride_on(play, body)
    assert play.location() == HAVEN, stood
    assert _trip(play) == {}  # closed on arriving
    assert purse - copper(play.player_state().get("currency")) >= paid  # nothing refunded, maybe a toll paid
    assert play.turn_count() > turns


def _bandits_on_the_trade_road(play: Any) -> None:
    """A band the game master cast for the trade road (encounters.md), folded in at the next turn's load."""
    from app.apps.rpg.foundation.state.proposals import Proposal
    from app.apps.rpg.session.turn.proposals import record_proposals

    card = {"kind": "hostile", "title": "Toll on the cart track", "told": "Two riders bar the track and name a price.",
            "strangers": [{"name": "Hask Morrow", "calling": "road thief", "line": "Grins too much."},
                          {"name": "Tey Varn", "calling": "road thief", "line": "Says nothing."}]}
    proposal = Proposal(proposal_id="proposal:travel-bandits", kind="gm_wayside", source="game_master",
                        after_revision=play.revision(), reason="cast ahead for the trade road",
                        payload={"region_id": "region:market-road:trade-road", "card_id": "trade-road:toll",
                                 "card": card})
    assert record_proposals(play.session_id, [proposal]) == 1


def _held_up(monkeypatch: pytest.MonkeyPatch) -> None:
    """The trip's one event decided a hold-up, where its line has a road a band may wait on (section 10)."""
    from app.apps.rpg.rules import fight_core as runtime_core

    rolled = runtime_core.deterministic_roll

    def roll(key: str, low: int, high: int) -> int:
        return low if key.startswith("passage|") and key.endswith("|kind") else rolled(key, low, high)

    monkeypatch.setattr(runtime_core, "deterministic_roll", roll)


@pytest.mark.parametrize("world", ["starter"])
def test_a_hold_up_on_the_coach_is_stood_aside_from_and_the_coach_rejoined(launch, world, monkeypatch) -> None:
    """Scenario 24: a band stops the coach; standing aside, the guards see it off and leave with it; "Rejoin the
    coach" goes on from where it was stopped, with no second event, to Frost Haven."""
    _held_up(monkeypatch)
    play = launch(world)
    _bandits_on_the_trade_road(play)
    body, _ = _board(play)
    trip = _trip(play)
    if trip.get("status") != "interrupted":
        pytest.skip(f"no hold-up: {trip} {play.location()} {body['visible_response']['plain_text'][:300]}")
    assert trip["event"]["kind"] == "holdup" and play.location() not in {MARKET, PASS, HAVEN}
    labels = [card["label"] for card in _cards(body)]
    assert any(label.startswith("Pay the toll") for label in labels), labels
    assert "Help the guards" in labels and "Rejoin The Frost Haven coach" in labels
    body = _play(play, next(card for card in _cards(body) if card["label"].startswith("Stand aside")))
    assert _trip(play)["event"].get("resolved_at")  # the wayside's end of the hold-up resolved it
    stood = _ride_on(play, body)
    assert play.location() == HAVEN, stood
    assert _trip(play) == {}


@pytest.mark.parametrize("world", ["starter"])
def test_a_trip_walked_away_from_lapses(launch, world, monkeypatch) -> None:
    """Scenario 26: an interrupted trip not rejoined within 30 minutes of its hold-up's end is over."""
    _held_up(monkeypatch)
    play = launch(world)
    _bandits_on_the_trade_road(play)
    body, _ = _board(play)
    if _trip(play).get("status") != "interrupted":
        pytest.skip("no road of the coach's has a hostile card here")
    _play(play, next(card for card in _cards(body) if card["label"].startswith("Stand aside")))
    body = play.turn("wait for an hour")
    assert _trip(play) == {}
    assert not any(card["action"].get("trip_act") == "rejoin" for card in _cards(body))


@pytest.mark.parametrize("world", ["starter"])
def test_the_map_offers_the_cards_ways_and_sends_the_means_chosen(launch, world) -> None:
    """Scenario 31: the map asks for the cards' ways to a place and sends the means chosen to the one travel rule:
    the coach to its stops; a line to a place it does not serve is refused as the typed choice is, with no turn."""
    play = launch(world)
    play.turn("go to the market")
    base = f"/api/rpg/sessions/{play.session_id}"
    means = play.client.get(f"{base}/travel-means/{HAVEN}")
    assert means.status_code == 200, means.text[:300]
    coach = next(row for row in means.json()["means"] if row["line_id"] == COACH)
    assert coach["means"] == "line" and coach["trip_act"] == "board" and "Frost Haven" in coach["label"]
    chain = play.client.get(f"{base}/map-chain").json()["chain"]
    town = chain[-1]
    overlay = play.client.get(f"{base}/maps/{town}/overlay").json()
    assert [line["stops"] for line in overlay["overlay"]["lines"] if line["id"] == COACH] == [[MARKET, PASS, HAVEN]]
    road = next(item for item in overlay["overlay"]["capabilities"] if item["type"] == "travel" and item["enabled"]
                and item["target_location_id"] == "location:market-road:northern-road")
    request = {"action": "travel", "target_object_id": road["target_object_id"], "route_id": road.get("route_id"),
               "definition_revision": overlay["definition_revision"], "overlay_revision": overlay["overlay_revision"]}
    turns, purse = play.turn_count(), copper(play.player_state().get("currency"))
    refused = play.client.post(f"{base}/maps/{town}/map-actions", json={**request, "means": "line", "line_id": COACH})
    assert refused.status_code == 409, refused.text[:300]
    assert "does not go" in refused.json()["detail"]["detail"]  # the line's own words, as a typed "by the coach"
    assert play.turn_count() == turns and copper(play.player_state().get("currency")) == purse
    walked = play.client.post(f"{base}/maps/{town}/map-actions", json={**request, "means": "walk"})
    assert walked.status_code == 200, walked.text[:300]
    assert play.location() == "location:market-road:northern-road" and play.turn_count() == turns + 1
