"""Playthrough: buildings that break and are put up (docs/rpg/design/building-and-places.md, section 16): a house from
the question about a plot to a night in it, an inn shut by a fire and mended, a house bought, sold and bought again,
and a fire the hero sets. Every turn goes through the pipeline and the stored campaign."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough
from tests.rpg.playthrough.scripted_model import Role

pytestmark = POSTGRES

SQUARE, FLAGON = "location:market-road:market-square", "location:market-road:rusty-flagon"


def _edited(play: Playthrough, change: Callable[[dict[str, Any]], None]) -> None:
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    change(session["simulation_state"])
    save_session(session, compact=False)


def _well_off(simulation: dict[str, Any]) -> None:
    """Coin for a house, and no hunger or thirst to stop a long wait."""
    from app.apps.rpg.foundation.state.sections import copper_in

    hero = simulation["player_state"]
    ledger = simulation["world_economy"]["ledger"]
    ledger["base"] += 9000 - copper_in(hero["currency"])  # the coin given here, so that the world's own still adds up
    hero["currency"] = {"gold": 90}
    if hero.get("inventory_state"):
        hero["inventory_state"]["currency"] = {"gold": 90}
    simulation["campaign_rules"]["settings"].update(hunger_pace="off", survival="off", fires="off", sickness="off")


def _meant(play: Playthrough, line: str, family: str, target: str, **slots: Any) -> dict[str, Any]:
    """A typed line, with what the model reads in it."""
    play.model._read_line = lambda call: {}
    play.model.queue(Role.INTENT, {"readings": [{"family": family, "target_id": target, "target_kind": family if target else "",
                                                 "confidence": 1.0, "slots": slots}]})
    try:
        return play.turn(line)
    finally:
        del play.model._read_line


def _pressed(play: Playthrough, answer: dict[str, Any], words: str) -> dict[str, Any]:
    """The turn of a card the last answer offered."""
    shown = answer["outcome"]["presentation"]
    offered = [*shown["choices"], *shown["suggestions"]]
    card = next((row for row in offered if words in row["label"]), None)
    assert card, [row["label"] for row in offered]
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": card["command"], "card": card["action"]})
    assert response.status_code == 200, response.text[:400]
    return response.json()


def _said(answer: dict[str, Any]) -> str:
    return str(answer["visible_response"]["narration"])


def _works(play: Playthrough) -> dict[str, Any]:
    return play.simulation()["world_economy"].get("works") or {}


def _coin(play: Playthrough) -> int:
    from app.apps.rpg.foundation.state.sections import copper_in

    return copper_in(play.simulation()["player_state"]["currency"])


def _balanced(play: Playthrough) -> bool:
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.foundation.state.sections import copper_in

    simulation = play.simulation()
    return coin_book.balanced(simulation["world_economy"], copper_in(simulation["player_state"]["currency"]))


def _map(play: Playthrough) -> str:
    """The maps the hero may open from where they are, as the page is sent them."""
    base = f"/api/rpg/sessions/{play.session_id}"
    chain = play.client.get(f"{base}/map-chain")
    assert chain.status_code == 200 and chain.json()["chain"], chain.text[:300]
    return "".join(play.client.get(f"{base}/maps/{map_id}").text for map_id in chain.json()["chain"])


def _lots(play: Playthrough) -> list[str]:
    """The free plots, as the screen has them."""
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view
    from app.apps.rpg.session.service import load_session

    return [row["id"] for row in player_session_view(load_session(play.session_id))["plots"]["plots"]]


def _undone(play: Playthrough) -> None:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert response.status_code == 200, response.text[:300]


def test_a_house_is_asked_for_built_and_lived_in(launch) -> None:
    play = launch("starter")
    play.turn("go to the market square")
    _edited(play, _well_off)
    asked = _pressed(play, play.turn("look around"), "Ask about land to build on")
    priced = _pressed(play, asked, "Ask what a house costs")
    lot = next(row["action"]["target_id"] for row in priced["outcome"]["presentation"]["choices"])
    purse = _coin(play)
    ordered = _meant(play, "Build it, call it Ash House, and here is what it takes.", "build", lot, money="27 gold",
                     place_name="Ash House", place_words="A narrow house with a green door.")
    assert "Ash House" in _said(ordered) and _coin(play) < purse and _balanced(play)
    (work,) = _works(play)
    helped = _pressed(play, ordered, "Work on")
    assert not helped["outcome"]["presentation"]["refused"], _said(helped)
    assert _works(play)[work]["done"] > 0
    for _ in range(45):
        play.turn("wait until tomorrow morning")
        if _works(play)[work]["state"] == "done":
            break
    assert _works(play)[work]["state"] == "done", _works(play)[work]
    (place,) = play.simulation()["place_works"]["raised"]
    assert play.simulation()["world_model"]["locations"][place]["name"] == "Ash House"
    assert place in _map(play), "the house stands on the town's map"
    assert _balanced(play)
    play.turn("go to Ash House")
    assert play.location() == place
    slept = play.turn("I sleep until morning.")
    assert not slept["outcome"]["presentation"]["refused"], _said(slept)
    assert play.location() == place and _balanced(play)


def test_an_order_undone_leaves_the_lot_the_coin_and_the_work_as_before(launch) -> None:
    play = launch("starter")
    play.turn("go to the market square")
    _edited(play, _well_off)
    asked = _pressed(play, play.turn("look around"), "Ask about land to build on")
    _pressed(play, asked, "Ask what a house costs")
    before = play.simulation()
    lot = _lots(play)[0]
    _meant(play, "Build it.", "build", f"build:house:{lot}", money="27 gold")
    assert _works(play) and _lots(play)[0] != lot
    _undone(play)
    assert not _works(play) and _lots(play)[0] == lot and _coin(play) == 9000 and _balanced(play)
    assert play.simulation()["world_economy"] == before["world_economy"]


def test_an_inn_shut_by_a_fire_sells_nothing_until_it_is_mended(launch) -> None:
    from app.apps.rpg.foundation.state import places_book
    from app.apps.rpg.foundation.state.changes_places import PlaceConditionChanged
    from app.apps.rpg.rules.economy import market_trade

    def burnt(simulation: dict[str, Any]) -> None:
        _well_off(simulation)
        day = market_trade.today(simulation)
        simulation["place_works"] = places_book.apply(
            simulation.get("place_works") or {}, PlaceConditionChanged(place_id=FLAGON, condition="shut", cause="fire", day=day))

    play = launch("starter")
    play.turn("go to the market square")
    _edited(play, burnt)
    fed = _said(play.turn("I buy a meal from Bran."))
    assert " to Bran" not in fed, "the market feeds the hero, not the keeper of the shut inn"
    # an open quest sends the hero there, so they may go in past the boards
    assert "boarded up" in _said(play.turn("go to the Rusty Flagon")) and play.location() == FLAGON
    assert "Bran" not in _said(play.turn("look around"))
    play.turn("go to the market square")
    for _ in range(60):
        play.turn("wait until tomorrow morning")
        if places_book.condition_in(play.simulation()["place_works"], FLAGON) == "sound":
            break
    assert places_book.condition_in(play.simulation()["place_works"], FLAGON) == "sound", _works(play)
    assert _balanced(play)
    play.turn("go to the Rusty Flagon")
    assert play.location() == FLAGON
    assert "to Bran for" in _said(play.turn("I buy a meal from Bran."))


def test_a_fire_the_hero_sets_is_a_crime_and_undone_with_the_turn(launch) -> None:
    from app.apps.rpg.foundation.state.places_book import condition_in

    play = launch("starter")
    play.turn("go to the market square")
    _edited(play, _well_off)
    play.turn("go to the Rusty Flagon")
    for _ in range(12):
        _meant(play, "I set the tavern on fire.", "burn", FLAGON)
        if condition_in(play.simulation()["place_works"], FLAGON) != "sound":
            break
        play.turn("look around")
    assert condition_in(play.simulation()["place_works"], FLAGON) != "sound"
    assert any(row["kind"] == "burn" for row in play.simulation()["law"]["acts"].values())
    _undone(play)
    assert condition_in(play.simulation()["place_works"], FLAGON) == "sound"


def test_a_house_bought_stands_there_and_goes_with_its_deed(launch) -> None:
    play = launch("starter")
    play.turn("go to the market square")
    _edited(play, _well_off)
    _meant(play, "I buy a house here.", "own", "", holding="buy_house")
    raised = play.simulation()["place_works"]["raised"]
    assert len(raised) == 1 and _balanced(play)
    (place,) = raised
    assert play.simulation()["world_model"]["locations"][place]["owner_id"] == "player"
    _meant(play, "I sell my house.", "own", "", holding="sell_house")
    assert play.simulation()["world_model"]["locations"][place].get("owner_id") != "player"
    _meant(play, "I buy a house here.", "own", "", holding="buy_house")
    assert play.simulation()["world_model"]["locations"][place]["owner_id"] == "player"
    assert len(play.simulation()["place_works"]["raised"]) == 1 and _balanced(play)
