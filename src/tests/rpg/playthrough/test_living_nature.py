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


# -- a beast won, and the hero's animal (section 5) ------------------------------------------------------------------------
WOLF = "creature:market-road:wolf"


def _edit(play: Any, change: Any) -> None:
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    save_session(change(session) or session, compact=False)


def _met(play: Any, context: str = "passing") -> None:
    """A wolf met on the Northern Road, the hero with food for a week and no blow struck."""
    from app.apps.rpg.foundation.state.changes import ItemAdded
    from app.apps.rpg.foundation.state.reducer import reduce
    from tests.support.rpg_fights import fight

    play.turn("look around")  # the simulation keeps the hero's pack from the first turn on

    def begin(session: dict[str, Any]) -> dict[str, Any]:
        simulation = session["simulation_state"]
        hero = simulation["player_state"]
        hero["location_id"] = simulation["location_id"] = ROAD
        simulation["environment"]["absolute_minutes"] = 12 * HOUR + _clock(play) // DAY * DAY
        met = fight(simulation, action="confront", turn_key="met",
                    encounter={"members": [{"definition_id": WOLF, "rank": "young", "level": 1}], "context": context})
        assert met is not None
        meat = ItemAdded(item_id="item:dried-meat", name="Dried Meat", quantity=20, category="food",
                         fields={"kcal": 1500, "food_of": "meat"})
        return reduce(session, [meat, *met.changes])[0]

    _edit(play, begin)


def _later(play: Any, minutes: int) -> None:
    def pass_time(session: dict[str, Any]) -> None:
        session["simulation_state"]["environment"]["absolute_minutes"] += minutes

    _edit(play, pass_time)


def _shown(play: Any) -> list[dict[str, Any]]:
    return play.turn("look around")["outcome"]["presentation"]["suggestions"]


def _press(play: Any, card: dict[str, Any]) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": card["command"], "card": card["action"]})
    assert response.status_code == 200, response.text[:400]
    return response.json()


def _say(play: Any, line: str, target: str, **slots: Any) -> dict[str, Any]:
    from tests.rpg.playthrough.scripted_model import Role

    play.model._read_line = lambda call: play.model._scripted(call, None)
    play.model.queue(Role.INTENT, {"readings": [{"family": "animal", "target_id": target, "target_kind": "animal",
                                                 "confidence": 1.0, "slots": slots}]})
    try:
        return play.turn(line)
    finally:
        del play.model._read_line


def test_a_wolf_met_on_the_road_is_won_with_food_on_three_days_and_then_minds_its_hero(launch, monkeypatch) -> None:
    from app.apps.rpg.rules import checks
    from app.apps.rpg.session.turn.suggestions import offered_now

    play = launch("starter")
    for step in ("easy", "moderate", "hard"):
        monkeypatch.setitem(checks.DIFFICULTIES, step, 2)
    _met(play)
    (card,) = [row for row in offered_now(play.stored()) if row["label"].startswith("Handle the Young Wolf")]
    assert "Dried Meat" in card["label"]
    before = _clock(play)
    answer = _press(play, card)
    told = answer["visible_response"]["plain_text"]
    assert "takes food from you" in told, told
    assert not play.combat().get("active") and _clock(play) - before >= HOUR
    assert not [row for row in _shown(play) if row["label"].startswith("Handle")]  # once a day
    for _ in range(2):
        _later(play, DAY)
        (card,) = [row for row in _shown(play) if row["label"].startswith("Handle the wolf")]
        answer = _press(play, card)
    kept = play.player_state()["animal"]
    assert kept["trust"] == 40 and kept["place"] == "with", answer["outcome"]

    _say(play, "I call the wolf Ash", "animal:name", animal_name="Ash")
    assert play.player_state()["animal"]["name"] == "Ash"
    said = _say(play, "Ash, stay here", "animal:stay")
    assert "Ash stays" in str(said["outcome"])
    play.turn("travel to Rusty Flagon")
    assert play.player_state()["animal"]["place_id"] == ROAD
    refused = _say(play, "Ash, to me", "animal:come")
    assert "Ash isn't here" in refused["response"]


def test_a_hunting_wolf_takes_no_food_from_the_hand(launch) -> None:
    from app.apps.rpg.session.turn.suggestions import offered_now

    play = launch("starter")
    _met(play, "hunting")
    assert not [row for row in offered_now(play.stored()) if row["label"].startswith("Handle")]
    before = play.inventory()["Dried Meat"]
    _say(play, "I hold out meat to the wolf", "animal:handle")
    assert play.combat()["active"] and play.inventory()["Dried Meat"] == before


DOG = "creature:market-road:drovers-dog"


def test_a_dog_is_bought_from_a_seller_of_animals_and_one_is_all_a_hero_keeps(launch) -> None:
    from app.apps.rpg.foundation.state.sections import copper_in

    play = launch("starter")
    play.turn("look around")
    model = play.simulation()["world_model"]
    stall = next(holder for holder, rows in model["offers"].items() if any(row.get("offer_key") == DOG for row in rows))
    offer = next(row for row in model["offers"][stall] if row.get("offer_key") == DOG)

    def at_the_stall(session: dict[str, Any]) -> None:
        simulation = session["simulation_state"]
        hero = simulation["player_state"]
        hero["location_id"] = simulation["location_id"] = model["providers"][stall]["location_id"]
        simulation["environment"]["absolute_minutes"] = 11 * HOUR + _clock(play) // DAY * DAY
        ledger = simulation["world_economy"]["ledger"]
        ledger["base"] += 9000 - copper_in(hero["currency"])  # the coin given here, so that the world's own still adds up
        hero["currency"] = {"gold": 90}
        if "currency" in (hero.get("inventory_state") or {}):
            hero["inventory_state"]["currency"] = {"gold": 90}

    _edit(play, at_the_stall)
    answer = play.turn("buy the drover's dog")
    animal = play.simulation()["player_state"]["animal"]
    assert (animal["creature"], animal["trust"]) == (DOG, 25), answer["outcome"]
    assert not any(DOG in str(row) for row in play.simulation()["player_state"]["inventory_state"]["items"])
    assert offer["price"] != {"gold": 0, "silver": 0, "copper": 0}
    again = play.turn("buy the drover's dog")
    assert again["outcome"]["presentation"]["refused"], again["outcome"]


def test_an_animal_that_trusts_its_hero_fights_at_their_side_and_keeps_what_the_fight_took(launch) -> None:
    from app.apps.rpg.rules.nature import animals, winning

    play = launch("starter")
    _met(play, "hunting")

    def beside(session: dict[str, Any]) -> dict[str, Any]:
        from app.apps.rpg.foundation.state.changes import AnimalJoined
        from app.apps.rpg.foundation.state.reducer import reduce

        simulation = session["simulation_state"]
        simulation["combat_state"] = {}  # the wolf met is left; the next one meets the animal too
        row = animals.first_row(simulation, winning.definition_of(simulation, WOLF), trust="won", day=_clock(play) // DAY).animal
        return reduce(session, [AnimalJoined(animal={**row, "trust": 80, "name": "Ash", "guards": True})])[0]

    _edit(play, beside)
    _met(play, "hunting")
    ash = play.player_state()["animal"]
    seen, struck = False, False
    for _ in range(12):
        answer = play.whole_turn("attack the wolf")
        kept, row = play.player_state()["animal"], play.combat().get("participants", {}).get(ash["id"])
        seen = seen or (row is not None and row["name"] == "Ash" and row["side"] == "ally")
        if row is not None and row["status"] != "left":
            assert kept["hp"] == max(0, row["hp"])
        struck = struck or "Ash" in str(answer["outcome"])
        if not play.combat().get("active"):
            break
    assert seen and struck and not play.combat().get("active")
    assert (kept["level"], kept["trust"]) == (ash["level"], 80)  # it learns nothing by it, and nobody counted it a member
