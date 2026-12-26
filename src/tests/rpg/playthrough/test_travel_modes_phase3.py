"""Playthrough: travel modes phase 3 (docs/rpg/design/travel-modes.md, "Phase 3 in detail"; Q-339, Q-340): a cart
bought at the market breaks down on the road and is mended and brought in by the market's repairer; a ride left out
overnight is stolen and found again where its tracks lead."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.rules.fight_core import deterministic_roll as _REAL_ROLL
from tests.rpg.playthrough.campaigns import POSTGRES, copper

pytestmark = POSTGRES

MARKET = "location:market-road:market-square"
NORTH = "location:market-road:northern-road"


def _rolled(monkeypatch: pytest.MonkeyPatch, prefix: str, *, where_last: bool = False) -> None:
    """The roll named by ``prefix`` comes up lowest: the breakdown or theft happens (where it happens, as rolled, or
    the last choice with ``where_last``)."""
    from app.apps.rpg.rules import fight_core as runtime_core

    rolled = runtime_core.deterministic_roll

    def roll(key: str, low: int, high: int) -> int:
        if key.startswith(prefix):
            return (high if where_last else rolled(key, low, high)) if key.endswith("|where") else low
        return rolled(key, low, high)

    monkeypatch.setattr(runtime_core, "deterministic_roll", roll)


def _unrolled(monkeypatch: pytest.MonkeyPatch) -> None:
    """The rolls as they are again (the launch's own patches kept: ``undo`` would drop the scripted model)."""
    from app.apps.rpg.rules import fight_core as runtime_core

    monkeypatch.setattr(runtime_core, "deterministic_roll", _REAL_ROLL)


def _cart(play: Any) -> dict[str, Any]:
    from app.apps.rpg.rules.rides import ride_rows

    rows = [row for row in ride_rows(play.simulation()) if str(row.get("ride")) == "ox_cart"]
    assert rows, [row.get("item_id") for row in ride_rows(play.simulation())]
    return rows[0]


def _wealthy(monkeypatch: pytest.MonkeyPatch) -> None:
    """The hero sets out with forty gold, enough for a cart and its mending (the opening's purse is one gold)."""
    from app.apps.rpg.genesis.worlds import published_opening_state

    real = published_opening_state.opening_kit
    monkeypatch.setattr(published_opening_state, "opening_kit",
                        lambda *args, **kwargs: {**real(*args, **kwargs),
                                                 "currency": {"gold": 40, "silver": 0, "copper": 0}})


def _bought(play: Any) -> dict[str, Any]:
    play.turn("go to the market")
    assert play.location() == MARKET
    body = play.turn("I buy an Ox cart.")
    from app.apps.rpg.rules.rides import ride_rows

    assert any(str(row.get("ride")) == "ox_cart" for row in ride_rows(play.simulation())), \
        body["visible_response"]["plain_text"][:400]
    return _cart(play)


def _act(play: Any, ride_act: str, command: str) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": command, "card": {"family": "ride", "slots": {"ride_act": ride_act}}})
    assert response.status_code == 200, response.text[:500]
    return response.json()


@pytest.mark.parametrize("world", ["starter"])
def test_a_cart_breaks_down_on_the_road_and_the_markets_repairer_mends_and_brings_it_in(launch, world,
                                                                                        monkeypatch) -> None:
    """Q-339: the cart breaks down on the way, is left at that spot, and the hero walks on in the same turn; it
    cannot be taken along broken; the market's repairer mends it for a tenth of its price and its recovery, and it
    waits at the market, whole."""
    _wealthy(monkeypatch)
    play = launch(world)
    _bought(play)
    _rolled(monkeypatch, "breakdown|")
    body = play.turn("go to the Northern Road")
    text = body["visible_response"]["plain_text"]
    cart = _cart(play)
    assert cart.get("broken") is True and cart["place"] == "parked" and cart["place_id"].startswith("wayside:"), text
    assert play.location() == NORTH, text
    _unrolled(monkeypatch)
    body = play.turn("go to the market")
    assert play.location() == MARKET, body["visible_response"]["plain_text"][:500]
    purse = copper(play.player_state().get("currency"))
    body = _act(play, "repair", "I have my ox cart mended.")
    cart = _cart(play)
    assert cart.get("broken") is False and (cart["place"], cart["place_id"]) == ("parked", MARKET), \
        body["visible_response"]["plain_text"][:400]
    assert purse - copper(play.player_state().get("currency")) > 0
    _act(play, "take", "I take back my ox cart.")
    assert _cart(play)["place"] == "with_party"


@pytest.mark.parametrize("world", ["starter"])
def test_a_cart_left_on_the_road_overnight_is_stolen_and_found_again(launch, world, monkeypatch) -> None:
    """Q-340: a ride left out on the road may be stolen in the night; the hero is told which way it went, and taking
    it back there costs nothing."""
    _wealthy(monkeypatch)
    play = launch(world)
    _bought(play)
    play.turn("go to the Northern Road")
    assert play.location() == NORTH
    _act(play, "park", "I leave my ox cart here.")
    assert _cart(play)["place"] == "parked"
    play.turn("go to the market")
    _rolled(monkeypatch, "ride_theft|", where_last=True)  # the region's last settlement: the market
    body = play.turn("wait until tomorrow morning")
    cart = _cart(play)
    assert cart.get("stolen") is True, body["visible_response"]["plain_text"][:400]
    there = cart["place_id"]
    _unrolled(monkeypatch)
    if play.location() != there:
        name = play.simulation()["world_model"]["locations"][there]["name"]
        play.turn(f"go to {name}")
    assert play.location() == there
    purse = copper(play.player_state().get("currency"))
    _act(play, "take", "I take back my ox cart.")
    cart = _cart(play)
    assert cart["place"] == "with_party" and cart.get("stolen") is False
    assert copper(play.player_state().get("currency")) == purse
