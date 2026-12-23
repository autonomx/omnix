"""Travel modes phases 1c and 1d (docs/rpg/design/travel-modes.md, sections 5 to 9 and 11): the party's means, rides
at doors, per-member activity, fuel, the night ledger, feed, storage and hire."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.foundation.state.changes import RideAdded, RideMarked, RideMoved
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import rides
from app.apps.rpg.rules.assignment import HERO, assign
from app.apps.rpg.rules.economy import carrying
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.travel import resolve_travel, travel_choices


def _world() -> dict:
    travel = rides.resolved({"genre": "fantasy"}, {"locations": {}})
    modern = rides.resolved({"genre": "modern"}, {"locations": {}})
    travel["rides"] = {**travel["rides"], **{key: modern["rides"][key] for key in ("car", "motorbike")}}
    travel["fuel"] = modern["fuel"]
    return {
        "start_location_id": "town",
        "locations": {
            "town": {"name": "Town", "region_id": "r1", "land": {"kind": "town", "size": "town", "settlement": "town"}},
            "inn": {"name": "Inn", "region_id": "r1", "land": {"kind": "building", "settlement": "town"}},
            "farm": {"name": "Farm", "region_id": "r1"},
            "ridge": {"name": "Ridge", "region_id": "r1"},
            "far": {"name": "Far", "region_id": "r1"},
        },
        "routes": [{"from": "town", "to": "inn", "travel_time": "5 minutes"},
                   {"from": "town", "to": "farm", "travel_time": "100 minutes"},
                   {"from": "town", "to": "ridge", "travel_time": "60 minutes", "ways": ["track"]},
                   {"from": "town", "to": "far", "travel_time": "10 hours"}],
        "travel": travel,
    }


def _campaign(*, companions: tuple[str, ...] = (), copper: int = 500) -> dict:
    purse = {"gold": 0, "silver": 0, "copper": copper}
    return {
        "manifest": {"turn_count": 2}, "state": {"turn_count": 2, "world": {}},
        "runtime_state": {"current_scene": {}},
        "simulation_state": {
            "world_model": _world(), "tick": 3, "environment": {"absolute_minutes": 8 * 60},
            "survival": {"enabled": False},
            "player_state": {"location_id": "town", "currency": purse,
                             "inventory_state": {"currency": purse, "items": []},
                             "party_state": {"companions": [{"npc_id": f"npc:{name}", "name": name.title()}
                                                            for name in companions]}},
        },
    }


def _with(document: dict, *ride_ids: str, **fields: object) -> dict:
    made = []
    for number, ride_id in enumerate(ride_ids, start=1):
        figures = rides.definition_of(document["simulation_state"], ride_id)
        marks = {"ride": ride_id, "place": "with_party", **fields}
        if figures.get("upkeep") == "fuel":
            marks.setdefault("fuel_units", figures["tank"])
            marks.setdefault("fuel_minutes_used", 0)
        made.append(RideAdded(item_id=f"carry:{ride_id}:{number}", name=figures["name"],
                              definition_id=f"carry:{ride_id}", number=number, fields=marks))
    return reduce(document, made)[0]


def _go(document: dict, target: str, **fields: object) -> object:
    return resolve_travel(PlannedAction(mechanic="travel", target_id=target, confirmed=True, **fields), document)


def _row(document: dict, item_id: str) -> dict:
    return next(row for row in rides.ride_rows(document["simulation_state"]) if row["item_id"] == item_id)


# -- the assignment (section 6) -------------------------------------------------------------------------------------
def test_the_hero_rides_the_fastest_and_a_companion_rides_behind() -> None:
    document = _with(_campaign(companions=("mira",)), "riding_horse")
    got = assign(document["simulation_state"])
    assert got.hero_ride == "carry:riding_horse:1"
    assert got.seat_of("npc:mira").how == "seat"
    assert got.activity(HERO) == got.activity("npc:mira") == "road"
    assert got.pace_on("road") == 600 and got.ways() == {"road", "track"}


def test_a_pack_ride_led_by_a_rider_goes_at_its_led_pace_and_on_foot_at_its_own() -> None:
    document = _with(_campaign(), "riding_horse", "mule")
    assert assign(document["simulation_state"]).pace_on("road") == 800  # the mule led by the rider
    walking = assign(document["simulation_state"], walk=True)
    assert walking.pace_on("road") == 1100 and walking.hero_ride == ""


def test_a_driver_a_spare_horse_and_a_walker_go_at_walking_pace_where_all_can() -> None:
    document = _with(_campaign(companions=("mira", "tom", "ada", "bo", "cy", "dee", "eve")), "car", "riding_horse")
    got = assign(document["simulation_state"])
    assert got.hero_ride == "carry:car:1"
    assert [got.seat_of(f"npc:{name}").how for name in ("mira", "tom", "ada", "bo")] == ["seat"] * 4  # its 4 seats
    assert got.seat_of("npc:cy").how == "operate" and got.seat_of("npc:cy").ride == "carry:riding_horse:2"
    assert got.seat_of("npc:dee").how == "seat" and got.seat_of("npc:eve").how == "walk"  # the pillion, then on foot
    assert got.pace_on("road") == 1000 and got.ways() == {"road"}
    assert got.activity(HERO) == "awake" and got.activity("npc:cy") == "road" and got.sheltered(HERO)


def test_a_pack_ride_cannot_be_ridden_and_a_ride_not_with_the_party_is_refused() -> None:
    document = _with(_campaign(), "mule")
    assert "carries goods" in _go(document, "farm", ride_id="carry:mule:1").lines[0]
    assert _go(document, "farm", ride_id="carry:riding_horse:9").refused


# -- journeys by the means (sections 5, 6, 11) ---------------------------------------------------------------------
def test_riding_takes_the_formulas_time_and_says_so() -> None:
    went = _go(_with(_campaign(), "riding_horse"), "farm")
    assert not went.refused and went.minutes == 60  # 100 minutes at x0.6
    assert went.lines[0] == "You ride to Farm; the road takes 60 minutes."


def test_the_lines_words_pick_the_means() -> None:
    document = _with(_campaign(), "riding_horse")
    walked = resolve_travel(PlannedAction(mechanic="travel", target_id="farm", confirmed=True,
                                          slots=ReadingSlots(by="on foot")), document)
    assert walked.minutes == 100 and walked.lines[0].startswith("You walk")
    rode = resolve_travel(PlannedAction(mechanic="travel", target_id="farm", confirmed=True,
                                        slots=ReadingSlots(by="my riding horse")), document)
    assert rode.minutes == 60
    car = resolve_travel(PlannedAction(mechanic="travel", target_id="farm", slots=ReadingSlots(by="the car")),
                         document)
    assert car.refused and car.lines == ["You have no car with you."]


def test_a_vehicle_no_one_is_left_to_drive_is_asked_about_and_left_only_by_choice() -> None:
    document = _with(_campaign(), "car", "riding_horse")
    asked = _go(document, "farm", ride_id="carry:riding_horse:2")
    assert asked.refused and "No one is left to drive the car" in asked.lines[0]
    assert {card.action.get("ride_act") for card in asked.choices} >= {"leave"}
    went = _go(document, "farm", ride_id="carry:riding_horse:2", ride_act="leave")
    after = reduce(document, went.changes)[0]
    assert rides.place_of(_row(after, "carry:car:1")) == ("parked", "town")
    assert went.lines[0] == "You leave the car at Town."


def test_a_track_is_no_road_for_the_car_walking_is_asked_first_and_goods_must_fit() -> None:
    document = _with(_campaign(), "car")
    asked = _go(document, "ridge")
    assert asked.refused and "no road for the car" in asked.lines[0]
    assert asked.choices[0].action["means"] == "walk"
    went = _go(document, "ridge", means="walk")
    assert not went.refused and rides.place_of(_row(reduce(document, went.changes)[0], "carry:car:1"))[0] == "parked"
    loaded = deepcopy(document)
    loaded["simulation_state"]["world_model"]["item_definitions"] = {
        "grain": {"name": "Grain", "type": "goods", "bulk": 1, "gear": {"kind": "goods"}}}
    loaded["simulation_state"]["player_state"]["inventory_state"]["items"].append(
        {"item_id": "grain", "definition_id": "grain", "qty": 40, "gear": {"kind": "goods"}})
    refused = _go(loaded, "ridge", means="walk")
    assert refused.refused and "bulk more than you can carry without the car" in refused.lines[0]


def test_rides_wait_at_the_door_and_rejoin_on_the_way_out() -> None:
    document = _with(_campaign(), "riding_horse")
    went = _go(document, "inn")
    inside = reduce(document, went.changes)[0]
    assert rides.place_of(_row(inside, "carry:riding_horse:1")) == ("waiting", "town")
    assert "Your riding horse waits at Town." in went.lines
    assert rides.rides_with_party(inside["simulation_state"]) == []
    out = _go(inside, "farm")  # through the door, where the horse joins the party again
    outside = reduce(inside, out.changes)[0]
    assert rides.place_of(_row(outside, "carry:riding_horse:1"))[0] == "with_party"


def test_a_building_only_passed_through_strands_no_ride_at_its_far_door() -> None:
    """The Vesper-9 playthrough: "I ride on to the Booth", by way of a chapel, left the bike at the chapel's near door."""
    document = _with(_campaign(), "riding_horse")
    world = document["simulation_state"]["world_model"]
    world["locations"]["yard"] = {"name": "Yard", "region_id": "r1"}
    world["routes"].append({"from": "inn", "to": "yard", "travel_time": "5 minutes"})
    went = _go(document, "yard")
    beyond = reduce(document, went.changes)[0]
    assert beyond["simulation_state"]["player_state"]["location_id"] == "yard"
    assert rides.place_of(_row(beyond, "carry:riding_horse:1"))[0] == "with_party"
    assert not any("waits at" in line for line in went.lines), went.lines


def test_the_cards_offer_each_means_with_its_time() -> None:
    cards = travel_choices(_with(_campaign(), "riding_horse"), "farm")
    assert [card.label for card in cards] == ["Ride your riding horse to Farm (about 60 minutes)",
                                              "Walk to Farm (about 100 minutes)"]
    assert cards[0].action["ride_id"] == "carry:riding_horse:1" and cards[1].action["means"] == "walk"
    assert travel_choices(_campaign(), "farm") == []


# -- fuel (section 8) -----------------------------------------------------------------------------------------------
def test_fuel_depends_on_the_total_operated_minutes_alone() -> None:
    ride = {"upkeep": "fuel", "hours_per_unit": 2, "tank": 6}
    row = {"fuel_units": 6, "fuel_minutes_used": 0}
    once = rides.burned(row, ride, 300)
    two = rides.burned({**row, **dict(zip(("fuel_units", "fuel_minutes_used"), rides.burned(row, ride, 100)))},
                       ride, 200)
    three = row
    for part in (50, 150, 100):
        three = dict(zip(("fuel_units", "fuel_minutes_used"), rides.burned(three, ride, part)))
    assert once == two == tuple(three.values()) == (4, 60)
    assert rides.burned({"fuel_units": 1, "fuel_minutes_used": 100}, ride, 50) == (0, 0)


def test_a_tank_low_for_the_way_is_asked_first() -> None:
    document = _with(_campaign(), "motorbike", fuel_units=1, fuel_minutes_used=100)
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="far"), document)
    assert asked.refused and asked.lines[0].startswith("The motorbike runs dry about")


def test_a_powered_ride_is_handed_over_full_and_an_empty_one_named_offers_a_fill() -> None:
    """A bike hired for the day would not start: it came with an empty tank, and nothing said how to fill it."""
    document = _campaign()
    simulation = document["simulation_state"]
    from app.apps.rpg.rules.economy import trade

    [made] = trade.ride_rows_made(simulation, "carry:motorbike", count=1)
    assert made.fields["fuel_units"] == rides.definition_of(simulation, "motorbike")["tank"] > 0
    empty = _with(document, "motorbike", fuel_units=0)
    empty["simulation_state"]["world_model"].setdefault("providers", {})["fuel"] = {
        "provider_id": "fuel", "provider_name": "Fuel stall", "location_id": "town", "stands": True}
    empty["simulation_state"]["world_model"].setdefault("offers", {})["fuel"] = [
        {"offer_id": "fuel:tank_fuel", "provider_id": "fuel", "service_kind": "tank_fuel", "label": "Petrol, into a tank",
         "price": {"copper": 1}, "stock": 9}]
    refused = _go(empty, "far", means="own", ride_id="carry:motorbike:1")
    assert refused.lines == ["The motorbike's tank is empty."]
    assert [choice.label for choice in refused.choices] == ["Fill the motorbike's tank here"]
    from app.apps.rpg.rules import ride_acts

    filled = ride_acts.act(empty["simulation_state"], "fill", "")  # said, with no cans in the pack: bought here
    assert not filled.refused and filled.lines[0].startswith("You fill the motorbike's tank with ")


def test_running_dry_parks_the_ride_mid_road_and_the_party_walks_on_in_the_same_turn() -> None:
    document = _with(_campaign(), "motorbike", fuel_units=1, fuel_minutes_used=60)
    went = _go(document, "far")
    after = reduce(document, went.changes)[0]
    kind, place = rides.place_of(_row(after, "carry:motorbike:1"))
    assert kind == "parked" and place.startswith("wayside:") and place.endswith("#town~far")
    assert (_row(after, "carry:motorbike:1")["fuel_units"], _row(after, "carry:motorbike:1")["fuel_minutes_used"]) == (0, 0)
    assert after["simulation_state"]["player_state"]["location_id"] == "far"
    assert any("runs dry on the road to Far; you leave it there and walk on" in line for line in went.lines)


# -- feed, storage and hire (section 9) -----------------------------------------------------------------------------
def test_feed_goes_where_the_night_was_spent_and_two_unfed_days_let_an_animal_go() -> None:
    document = _with(_campaign(copper=0), "riding_horse")
    simulation = document["simulation_state"]
    changes, lines = carrying.daily(simulation, from_day=1, to_day=1)
    marked = next(change for change in changes if isinstance(change, RideMarked))
    assert marked.marks["unfed_days"] == 1 and not lines
    later = reduce(document, changes)[0]
    changes, lines = carrying.daily(later["simulation_state"], from_day=2, to_day=2)
    assert lines == ["Your riding horse, unfed two days, is gone."]


def test_unpaid_storage_is_owed_and_taking_the_ride_back_pays_it() -> None:
    from app.apps.rpg.rules.ride_acts import take

    document = _with(_campaign(copper=0), "car")
    parked = reduce(document, [RideMoved(item_id="carry:car:1", place="parked", place_id="town")])[0]
    changes, _ = carrying.daily(parked["simulation_state"], from_day=1, to_day=1)
    after = reduce(parked, changes)[0]
    owed = _row(after, "carry:car:1")["storage_owed"]
    assert owed == {"town": rides.travel_of(after["simulation_state"])["storage_fees"]["park"]}
    assert take(after["simulation_state"], "").refused  # the purse cannot cover it
    rich = deepcopy(after)
    for where in (rich["simulation_state"]["player_state"], rich["simulation_state"]["player_state"]["inventory_state"]):
        where["currency"] = {"gold": 0, "silver": 0, "copper": 50}
    done = take(rich["simulation_state"], "")
    taken = reduce(rich, done.changes)[0]
    assert _row(taken, "carry:car:1")["storage_owed"] == {} and rides.place_of(_row(taken, "carry:car:1"))[0] == "with_party"


def test_a_journey_notes_its_nights_on_the_road() -> None:
    document = _with(_campaign(), "riding_horse")
    document["simulation_state"]["survival"] = {}
    went = _go(document, "far")
    noted = [change for change in went.changes if change.type == "ride_nights_noted"]
    assert all(set(change.nights.values()) == {"road"} for change in noted)


def test_a_hire_that_ends_before_the_arrival_is_asked_first() -> None:
    document = _with(_campaign(), "riding_horse")
    hired = reduce(document, [RideAdded(item_id="carry:mule_hired:2", name="Mule", definition_id="carry:mule_hired",
                                        number=2, fields={"ride": "mule", "place": "with_party",
                                                          carrying.HIRED_UNTIL: 0})])[0]
    hired["simulation_state"]["environment"]["absolute_minutes"] = 20 * 60
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="far"), hired)
    assert asked.refused and asked.lines[0].startswith("The hired mule must go back")
    assert [card.action.get("ride_act") or card.action.get("slots", {}).get("ride_act") for card in asked.choices] \
        == ["extend", "leave"]


@pytest.mark.parametrize("supply, offered", [("plenty", True), ("none", False)])
def test_tank_fuel_is_offered_by_supply(supply: str, offered: bool) -> None:
    from app.apps.rpg.rules.economy.markets import tank_fuel_offers

    world = _world()
    world["travel"]["fuel"]["supply"] = supply
    assert bool(tank_fuel_offers(world, "holder:town:fuel", "town")) is offered


def _seller_here(document: dict) -> dict:
    world = document["simulation_state"]["world_model"]
    world["providers"] = {"animals:town": {"provider_id": "animals:town", "provider_name": "Animal seller",
                                           "location_id": "town", "stands": True,
                                           "service_kinds": ["shop_goods", "hire"],
                                           "buys": {"item_types": ["mount"], "price_fraction": 0.5}}}
    world["offers"] = {"animals:town": []}
    return document


def test_a_ride_sold_pays_its_keep_owed_here_first_and_numbers_are_never_reused() -> None:
    from app.apps.rpg.rules.economy import trade

    document = _seller_here(_with(_campaign(copper=0), "riding_horse"))
    owing = reduce(document, [RideMarked(item_id="carry:riding_horse:1", marks={"storage_owed": {"town": 3}})])[0]
    sold = trade.sell(owing["simulation_state"], "carry:riding_horse:1")
    assert not sold.refused, sold.lines
    after = reduce(owing, sold.changes)[0]
    assert rides.ride_rows(after["simulation_state"]) == []
    assert any("pays what it owed" in line for line in sold.lines)
    again = trade.ride_rows_made(after["simulation_state"], "carry:riding_horse", count=1)
    assert again[0].item_id == "carry:riding_horse:2"  # the counter only rises


def test_a_parked_or_hired_ride_cannot_be_sold() -> None:
    from app.apps.rpg.rules.economy import trade

    document = _seller_here(_with(_campaign(), "riding_horse"))
    parked = reduce(document, [RideMoved(item_id="carry:riding_horse:1", place="parked", place_id="farm")])[0]
    assert trade.sell(parked["simulation_state"], "carry:riding_horse:1").refused


def test_a_ride_hired_for_days_is_paid_and_kept_for_each_of_them() -> None:
    from app.apps.rpg.rules.economy import trade
    from app.apps.rpg.rules.player.requests import status

    document = _seller_here(_campaign(copper=500))
    document["simulation_state"]["world_model"]["offers"]["animals:town"] = [
        {"offer_id": "animals:town:hire_mule", "label": "Mule, hired for a day", "service_kind": "hire",
         "price": {"copper": 20}, "effects": {"items_added": [{"item_id": "carry:mule_hired", "name": "Hired mule"}]}}]
    hired = trade.buy(document["simulation_state"], "animals:town:hire_mule", quantity=4)
    assert not hired.refused, hired.lines
    paid = next(change for change in hired.changes if change.type == "purse_changed")
    one = trade.buy(document["simulation_state"], "animals:town:hire_mule")
    assert paid.delta_copper == 4 * next(c for c in one.changes if c.type == "purse_changed").delta_copper
    assert "yours for 4 days" in hired.lines[0] and "end of tomorrow" in one.lines[0]
    after = reduce(document, hired.changes)[0]["simulation_state"]
    [row] = [row for row in carrying._items(after) if carrying.is_hired(row)]
    assert row[carrying.HIRED_UNTIL] == trade.market_trade.today(after) + 4
    if trade.market_trade.active(after):
        assert any("Your trade goods take up 0 of the" in line for line in status(after, ("inventory",)).lines)


def test_cans_poured_into_a_tank_leave_the_pack() -> None:
    from app.apps.rpg.rules.ride_acts import act

    document = _with(_campaign(), "motorbike", fuel_units=1)
    document["simulation_state"]["player_state"]["inventory_state"]["items"].append(
        {"item_id": carrying.TANK_FUEL, "definition_id": carrying.TANK_FUEL, "qty": 3, "name": "Petrol (can)"})
    done = act(document["simulation_state"], "fill", "")
    after = reduce(document, done.changes)[0]
    assert _row(after, "carry:motorbike:1")["fuel_units"] == 4 and carrying.cans(after["simulation_state"]) == 0


def test_the_status_tells_where_each_ride_stands_and_how_long_a_hired_one_is_the_heros() -> None:
    from app.apps.rpg.rules.player.requests import status

    document = _with(_campaign(), "motorbike", hired_until=1, hired=True)
    [row] = rides.ride_rows(document["simulation_state"])
    document = reduce(document, [RideMoved(item_id=row["item_id"], place="parked", place_id="farm")])[0]
    told = status(document["simulation_state"], ("inventory",)).lines
    assert told[0].startswith("You carry nothing;")
    assert told[1].startswith("Your rides: Motorbike (left at Farm, to be taken back there")


def test_a_hired_ride_left_elsewhere_goes_back_from_where_it_was_left() -> None:
    """"The hired e-bike goes back to its owner." had it cooling beside a hero across the city from it."""
    left = reduce(_campaign(), [RideAdded(item_id="carry:motorbike_hired:1", name="Hired motorbike",
                                          definition_id="carry:motorbike_hired", number=1,
                                          fields={"ride": "motorbike", "place": "parked", "place_id": "farm",
                                                  carrying.HIRED_UNTIL: 0})])[0]
    assert carrying.daily(left["simulation_state"], from_day=1, to_day=1)[1] == [
        "The hired motorbike goes back to its owner from Farm, where you left it."]


def test_a_wish_about_the_story_is_answered_with_where_to_say_it() -> None:
    from app.apps.rpg.rules.player.requests import status

    told = status(_campaign()["simulation_state"], ("storyteller",))
    assert told.minutes == 0 and len(told.lines) == 1 and "Game Master" in told.lines[0]
