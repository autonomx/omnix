"""Needs over time (docs/rpg/design/needs.md, Q-76 and Q-78 to Q-82): needs by the hour, journeys that eat from the
pack and camp, asking first, death on the road as a setback, foraging, the provisions stall, the document upgrade."""
from __future__ import annotations

from copy import deepcopy

from app.apps.rpg.foundation.state.changes import ItemDropped, SettingsChanged
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.economy.staples import with_stalls
from app.apps.rpg.rules.economy.trade import buy, sellers_here
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.settings import change as change_settings
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.road import journey
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.travel import resolve_travel, shortfall, stock_up

RATION = {"item_id": "item:ration", "name": "Travel ration", "qty": 4, "category": "food", "kcal": 2500}
SKIN = {"item_id": "item:waterskin", "name": "Waterskin", "qty": 1, "category": "gear"}
SKINS = {**SKIN, "qty": 3}  # a three-day road with no water on it takes three skins (a road day is about 105 thirst)
TOWN = {"kind": "town", "size": "village", "setting": "plain", "terrain": "temperate", "settlement": "loc:ash"}


def _campaign(*, items=(RATION, SKINS), draughts=15, hunger=0, thirst=0, fatigue=0, road="3 days", settings=None,
              here="loc:ash", hardcore=False):
    world = {
        "start_location_id": "loc:ash",
        "locations": {
            "loc:ash": {"name": "Ashford", "region_id": "r1", "exits": {"east": "loc:wood"}, "land": dict(TOWN)},
            "loc:wood": {"name": "Elder Wood", "region_id": "r1", "exits": {"west": "loc:ash", "east": "loc:far"},
                         "land": {"kind": "site", "site": "grove", "setting": "forest", "terrain": "forest"}},
            "loc:far": {"name": "Farhold", "region_id": "r1", "exits": {"west": "loc:wood"},
                        "land": {"kind": "town", "size": "town", "setting": "plain", "terrain": "temperate",
                                 "settlement": "loc:far"}},
            "loc:dunes": {"name": "The Dunes", "region_id": "r1", "exits": {},
                          "land": {"kind": "site", "site": "landmark", "setting": "desert", "terrain": "desert"}},
        },
        "routes": [{"id": "r:aw", "from": "loc:ash", "to": "loc:wood", "travel_time": road},
                   {"id": "r:wf", "from": "loc:wood", "to": "loc:far", "travel_time": "2 hours"}],
        "npcs": {}, "providers": {}, "offers": {}, "items": [],
    }
    world = with_stalls(world)
    return {
        "manifest": {"turn_count": 1, "session_id": "s:needs"},
        "state": {"turn_count": 1, "title": "Wren in Ashford", "player": {"inventory": []}},
        "runtime_state": {"current_scene": {"present_npc_ids": []}},
        "simulation_state": {
            "world_model": world, "tick": 0, "environment": {"absolute_minutes": 6 * 60},
            "campaign_rules": {"hardcore": hardcore, "settings": {"auto_meals": "off", **(settings or {})}},  # what needs do to a hero who eats by choice
            "player_state": {"location_id": here, "currency": {"gold": 5, "silver": 0, "copper": 0},
                             "inventory_state": {"currency": {"gold": 5, "silver": 0, "copper": 0},
                                                 "items": [dict(item) for item in items]},
                             "resources": {"hp": {"current": 100, "max": 100}},
                             "attributes": {"strength": 12, "constitution": 12, "wisdom": 12}},
            "survival": {"enabled": True, "hunger": hunger, "thirst": thirst, "fatigue": fatigue,
                         "waterskin": {"draughts": draughts, "quality": "clean"}},
            "quest_state": {"quests": []},
        },
    }


def _sim(document):
    return document["simulation_state"]


def _after(document, changes):
    return reduce(deepcopy(document), changes)[0]


# -- needs by the hour -------------------------------------------------------------------------------------------------

def test_a_town_day_raises_hunger_and_thirst_by_the_hour() -> None:
    sim = _sim(_campaign(items=()))
    day = survival.elapse(sim, now=0, minutes=16 * 60, activity="awake", turn_key="t")
    rise = next(change for change in day.changes if change.type == "needs_changed")
    # 2.1, 4.25 and 2.5 an hour awake, each hour's fraction a seeded chance
    assert 31 <= rise.hunger <= 37 and 64 <= rise.thirst <= 72 and 36 <= rise.fatigue <= 44


def test_water_kills_after_its_days_and_a_fight_holds_death_off() -> None:
    sim = _sim(_campaign(items=(), thirst=85))
    span_minutes, never = survival.span(sim, "thirst")
    assert span_minutes == 3 * 1440 - 20 * 60 and not never
    gone = survival.elapse(sim, now=0, minutes=span_minutes + 60, activity="awake", turn_key="t")
    assert gone.died == "parched" and gone.minutes <= span_minutes + 60
    held = survival.elapse(sim, now=0, minutes=span_minutes + 60, activity="awake", turn_key="t", in_fight=True)
    assert held.died == ""


# -- journeys --------------------------------------------------------------------------------------------------------

def test_a_three_day_road_camps_eats_from_the_pack_and_is_not_asked_first() -> None:
    campaign = _campaign()
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), campaign)
    assert not went.refused and went.destination == "loc:wood"
    assert any(line.startswith("You camp 2 nights") for line in went.lines)
    assert any(line.startswith("You eat and drink from your pack on the way:") for line in went.lines)
    after = _sim(_after(campaign, went.changes))
    assert after["survival"]["hunger"] < survival.NEED_CRITICAL_AT and after["survival"]["thirst"] < survival.NEED_CRITICAL_AT
    assert after["player_state"]["location_id"] == "loc:wood"


def test_a_road_the_pack_will_not_see_through_is_asked_first_and_confirmed_goes() -> None:
    campaign = _campaign(items=(SKINS,))
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), campaign)
    assert asked.refused and asked.short_of == "hunger" and "starving" in asked.lines[0]
    labels = [choice.label for choice in asked.choices]
    assert labels[0].startswith("Buy what the road needs") and labels[-1] == "Go on to Elder Wood anyway"
    assert asked.choices[-1].action["confirm_supplies"] is True
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), campaign)
    assert not went.refused and went.destination == "loc:wood"


def test_stocking_up_buys_the_shortfall_from_the_stall_and_the_road_then_goes() -> None:
    campaign = _campaign(items=(SKIN,), draughts=5)  # short of both: waterskins first, then rations
    short = shortfall(campaign, "loc:wood")
    assert short["ration"] >= 1 and short["waterskin"] >= 1 and short["copper"] > 0
    bought, lines, refused = stock_up(campaign, "loc:wood")
    assert not refused and lines
    stocked = _after(campaign, bought)
    again = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), stocked)
    assert not again.refused


def test_a_road_that_would_kill_stops_the_hero_partway_alive() -> None:
    """Owner, 2026-12-08: a journey never kills; the hero stops on the road, at its wayside spot."""
    from app.apps.rpg.world.map_wayside import wayside_spot

    campaign = _campaign(items=(), draughts=0, thirst=90, road="4 days")
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": span_minutes - 20 * 60}
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), campaign)
    assert went.stopped and not went.died and went.minutes < 20 * 60
    spot = wayside_spot(went.destination)
    assert spot is not None and spot.ends == ("loc:ash", "loc:wood") and 1 <= spot.step <= 19
    turn = journey(campaign, went)
    assert turn.stepped == turn.minutes and "you can go no further" in turn.lines[0]
    after = _sim(_after(campaign, turn.changes))
    assert after["player_state"]["location_id"] == went.destination
    assert after["player_state"]["resources"]["hp"]["current"] >= 1
    assert after["location_state"] == {"current_location_id": went.destination, "current_location": {},
                                       "available_exits": {}}


def test_a_fight_lost_on_arrival_is_left_to_the_body_step_with_its_hours_unconscious(monkeypatch) -> None:
    from app.apps.rpg.foundation.state.changes import DefeatRecorded
    from app.apps.rpg.session.turn.acts import road
    from app.apps.rpg.session.turn.body import spans

    campaign = _campaign()
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), campaign)
    lost = 5 + 8 * 60  # the fight's own minutes, then the hours unconscious
    monkeypatch.setattr(road, "met_on_the_road",
                        lambda session, travel: ([*travel.changes, DefeatRecorded(defeats=1)], [*travel.lines], lost, ()))
    turn = journey(campaign, went)
    assert turn.stepped == went.minutes and turn.minutes == went.minutes + lost
    assert sum(change.minutes for change in turn.changes if change.type == "time_advanced") == turn.minutes
    assert spans(turn.minutes - turn.stepped, turn.needs, turn.changes) == [(5, "awake"), (8 * 60, "asleep")]


def test_a_hardcore_hero_dying_of_thirst_ends_the_campaign() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=90, hardcore=True)
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": span_minutes - 30}
    planned = PlannedAction(mechanic="wait", ticks=12, reason="waits", slots=ReadingSlots(wait_minutes=120))
    turn = resolve_turn(planned, campaign, "I wait two hours")
    assert turn is not None and any(change.type == "campaign_ended" for change in turn.changes)


def test_a_wait_read_with_no_time_in_it_lasts_as_long_as_its_words_say() -> None:
    """The Vesper-9 playthrough: "I wait until nightfall." was read as a wait with nothing in it: half an hour."""
    planned = PlannedAction(mechanic="wait", ticks=3, reason="model_reading")
    waits = {line: resolve_turn(planned, _campaign(), line) for line in ("I wait three hours.", "I wait a while.")}
    assert [sum(change.minutes for change in turn.changes if change.type == "time_advanced") for turn in waits.values()
            if turn is not None] == [180, 30]


# -- foraging, filling, boiling ----------------------------------------------------------------------------------------

def test_a_town_fills_freely_and_refuses_foraging_for_food() -> None:
    sim = _sim(_campaign(items=(SKIN,), draughts=1))
    filled = survival.provision(sim, "fill", turn_key="t", now=0)
    assert filled.minutes == survival.FILL_MINUTES and filled.changes[0].draughts == survival.WATERSKIN_DRAUGHTS
    food = survival.provision(sim, "forage_food", turn_key="t", now=0)
    assert food.refused and "bought" in food.lines[0]


def test_a_thirsty_hero_drinks_their_fill_where_water_is_free() -> None:
    """The playtest: "you drink your fill here" was one draught, and the hero was thirsty still."""
    bare = _campaign(items=(), draughts=0, thirst=88)
    drunk = survival.provision(_sim(bare), "fill", turn_key="t", now=0)
    assert drunk.lines == ["You have no waterskin; you drink your fill here."]
    assert _sim(_after(bare, drunk.changes))["survival"]["thirst"] == 0
    carrying = _campaign(items=(SKIN,), draughts=1, thirst=88)
    both = survival.provision(_sim(carrying), "fill", turn_key="t", now=0)
    after = _sim(_after(carrying, both.changes))["survival"]
    assert both.lines == ["You drink your fill and fill your waterskin."]
    two = survival.provision(_sim(_campaign(items=({**SKIN, "qty": 2},), draughts=1, thirst=88)), "fill", turn_key="t", now=0)
    assert two.lines == ["You drink your fill and fill your waterskins."]
    assert after["thirst"] == 0 and after["waterskin"]["draughts"] == survival.WATERSKIN_DRAUGHTS
    part = survival.provision(_sim(_campaign(items=(SKIN,), draughts=5, thirst=49)), "fill", turn_key="t", now=0)
    assert part.lines == ["You drink your fill; your waterskin is full already."]  # not yet warned of thirst
    full = _campaign(items=(SKIN,), draughts=5, thirst=88)
    assert not survival.provision(_sim(full), "fill", turn_key="t", now=0).refused
    sated = _campaign(items=(SKIN,), draughts=5)
    refused = survival.provision(_sim(sated), "fill", turn_key="t", now=0)
    assert refused.refused and refused.lines == ["You aren't thirsty, and your waterskin is already full."]


def test_a_wood_is_foraged_twice_a_day_then_searched_out() -> None:
    campaign = _campaign(here="loc:wood")
    document = campaign
    for turn in range(2):
        tried = survival.provision(_sim(document), "forage_food", turn_key=str(turn), now=600)
        assert not tried.refused and tried.minutes == survival.FORAGE_MINUTES
        document = _after(document, tried.changes)
    third = survival.provision(_sim(document), "forage_food", turn_key="3", now=600)
    assert third.refused and "already today" in third.lines[0]
    tomorrow = survival.provision(_sim(document), "forage_food", turn_key="4", now=600 + 1440)
    assert not tomorrow.refused


def test_foul_water_is_boiled_clean() -> None:
    campaign = _campaign()
    campaign["simulation_state"]["survival"]["waterskin"] = {"draughts": 3, "quality": "foul"}
    boiled = survival.provision(_sim(campaign), "boil", turn_key="t", now=0)
    assert boiled.minutes == survival.BOIL_MINUTES and boiled.changes[0].quality == "clean"
    assert survival.provision(_sim(_after(campaign, boiled.changes)), "boil", turn_key="t", now=0).refused


def test_the_provision_turn_runs_through_the_pipeline_resolution() -> None:
    campaign = _campaign(draughts=1)
    planned = PlannedAction(mechanic="provision", ticks=0, reason="fill", slots=ReadingSlots(provision="fill"))
    turn = resolve_turn(planned, campaign, "I fill my waterskin at the well")
    assert turn is not None and not turn.refused and turn.minutes == survival.FILL_MINUTES


# -- the provisions stall ----------------------------------------------------------------------------------------------

def test_the_stall_is_there_anywhere_in_its_settlement_and_never_sells_out() -> None:
    campaign = _campaign(items=())
    sellers = sellers_here(_sim(campaign))
    assert [seller["provider_id"] for seller in sellers] == ["stall:loc:ash"]
    assert sellers_here(_sim(_campaign(here="loc:wood"))) == []
    rations = buy(_sim(campaign), "stall:loc:ash:ration", "stall:loc:ash", quantity=10)
    assert rations.kind == "bought" and not any(change.type == "stock_taken" for change in rations.changes)
    added = next(change for change in rations.changes if change.type == "item_added")
    assert added.quantity == 10 and added.fields["kcal"] == survival.SIZES_KCAL["ration"]


def test_a_good_meal_that_leaves_the_hero_hungry_does_not_say_well_fed() -> None:
    """The Vesper-9 playthrough: "You feel well fed. You are hungry and weakened"."""
    fed = {"need": "hunger", "points": 30, "quality": "good"}
    from app.apps.rpg.rules.survival import eaten

    for hunger in (90, 50):  # and one who wasn't well fed is told so once, with how the body stands (body_said)
        changes, line = eaten(_campaign(hunger=hunger)["simulation_state"], fed, now=0, roll_key="t")
        assert line == "" and any(change.type == "effect_gained" for change in changes)


def test_a_hearty_meal_at_the_stall_makes_the_hero_well_fed() -> None:
    campaign = _campaign(items=(), hunger=50)
    meal = buy(_sim(campaign), "stall:loc:ash:hearty_meal", "stall:loc:ash")
    assert any(change.type == "effect_gained" and change.kind == "well_fed" for change in meal.changes)


def test_a_bought_waterskin_comes_full() -> None:
    campaign = _campaign(items=(), draughts=0)
    skin = buy(_sim(campaign), "stall:loc:ash:waterskin", "stall:loc:ash")
    after = _sim(_after(campaign, skin.changes))
    assert after["survival"]["waterskin"]["draughts"] == survival.WATERSKIN_DRAUGHTS


def test_the_water_goes_with_the_waterskins_given_up() -> None:
    campaign = _campaign()  # three skins, full
    one_less = _after(campaign, [ItemDropped(item_id="item:waterskin", quantity=1, location_id="loc:ash")])
    assert _sim(one_less)["survival"]["waterskin"]["draughts"] == 2 * survival.WATERSKIN_DRAUGHTS
    none = _after(one_less, [ItemDropped(item_id="item:waterskin", quantity=2, location_id="loc:ash")])
    assert _sim(none)["survival"]["waterskin"]["draughts"] == 0


# -- waits and settings ------------------------------------------------------------------------------------------------

def test_a_named_wait_stops_where_a_need_turns_critical() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=80)
    planned = PlannedAction(mechanic="wait", ticks=3, reason="waits", slots=ReadingSlots(wait_minutes=600))
    turn = resolve_turn(planned, campaign, "I wait ten hours")
    assert turn is not None and turn.stepped and turn.minutes < 600
    assert turn.lines[-1] == "You stop waiting: you are parched and weakened."


def test_fewer_days_without_water_never_kill_at_once() -> None:
    campaign = _campaign(thirst=95)
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": 60 * 60}
    changed = change_settings(_sim(campaign), {"water_days": "2"})
    assert isinstance(changed.changes[0], SettingsChanged)
    held = changed.changes[-1]
    span_minutes, _ = survival.span(_sim(_after(campaign, changed.changes)), "thirst")
    assert held.type == "body_clocked" and held.deprived["thirst"] == span_minutes * survival.DRAIN_FROM["thirst"] // 1000


# -- the document upgrade ----------------------------------------------------------------------------------------------

def test_the_upgrade_gives_a_full_waterskin_lowers_pressing_needs_and_peoples_towns_with_a_stall() -> None:
    document = _campaign(items=(), draughts=0, hunger=90, thirst=30)
    document["manifest"]["schema_version"] = 24
    world = document["simulation_state"]["world_model"]
    world["providers"], world["offers"] = {}, {}
    for place in world["locations"].values():
        place.pop("land")
    world["locations"]["loc:ash"]["description"] = "A market village with an inn."
    upgraded = upcast_campaign_document(document)
    sim = _sim(upgraded)
    assert sim["survival"]["hunger"] == 60 and sim["survival"]["thirst"] == 30
    assert sim["survival"]["waterskin"] == {"draughts": survival.WATERSKIN_DRAUGHTS, "quality": "clean"}
    assert any(item["item_id"] == "item:waterskin" for item in sim["player_state"]["inventory_state"]["items"])
    lands = {key: place.get("land", {}) for key, place in sim["world_model"]["locations"].items()}
    assert all(land.get("terrain") for land in lands.values())
    settlements = {land["settlement"] for land in lands.values() if land.get("settlement")}
    assert {f"stall:{unit}" for unit in settlements} == {key for key in sim["world_model"]["providers"]
                                                       if key.startswith("stall:")}


# -- review fixes (2026-12-07) ----------------------------------------------------------------------------------------

def _drain_start(sim, need):
    span_minutes, _ = survival.span(sim, need)
    return span_minutes, span_minutes * survival.DRAIN_FROM[need] // 1000


def test_health_drains_in_step_with_the_time_left_by_the_hour_or_at_once() -> None:
    """Health left falls in proportion to the time left in the drain, so it reaches 0 about death, not hours early."""
    for hp in (7, 100):
        sim = _sim(_campaign(items=(), thirst=95))
        sim["player_state"]["resources"]["hp"] = {"current": hp, "max": 100}
        span_minutes, start = _drain_start(sim, "thirst")
        sim["survival"]["deprived"] = {"hunger": 0, "thirst": start}
        half = (span_minutes - start) // 2
        at_once = survival.elapse(sim, now=0, minutes=half, activity="awake", turn_key="t")
        lost = -sum(change.delta for change in at_once.changes if change.type == "hp_changed")
        assert abs(lost - hp / 2) <= 1, (hp, lost)
        hourly, doc = 0, deepcopy(_campaign(items=(), thirst=95))
        doc["simulation_state"]["player_state"]["resources"]["hp"] = {"current": hp, "max": 100}
        doc["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": start}
        for hour in range(half // 60):
            lived = survival.elapse(_sim(doc), now=hour * 60, minutes=60, activity="awake", turn_key=f"h{hour}")
            hourly -= sum(change.delta for change in lived.changes if change.type == "hp_changed")
            doc = _after(doc, lived.changes)
        assert hourly <= hp // 2 + 3, (hp, hourly)  # never at 0 with half the drain still to go
        assert _sim(doc)["player_state"]["resources"]["hp"]["current"] > 0


def test_with_going_without_off_worn_points_still_come_back() -> None:
    sim = _sim(_campaign(items=(), settings={"going_without": "off", "thirst": "off", "hunger": "off"}))
    sim["survival"]["worn"] = {"thirst": {"strength": 3, "constitution": 3}}
    back = survival.elapse(sim, now=0, minutes=3 * 1440, activity="awake", turn_key="t")
    worn = next(change for change in back.changes if change.type == "attributes_worn").worn
    assert worn.get("thirst", {}).get("strength", 0) < 3


def test_time_spent_on_nothing_moves_no_body_clock() -> None:
    sim = _sim(_campaign(items=(), hunger=90))
    away = survival.elapse(sim, now=0, minutes=120, activity="none", turn_key="t")
    assert away.minutes == 120 and not [change for change in away.changes
                                        if change.type in {"body_clocked", "needs_changed", "hp_changed"}]


def test_a_forced_sleep_that_starves_is_the_setback() -> None:
    from app.apps.rpg.session.turn.body import forced_sleep

    document = _campaign(items=(), draughts=0, thirst=95, fatigue=100, settings={"going_without": "normal"})
    span_minutes, _ = survival.span(_sim(document), "thirst")
    document["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": span_minutes - 60}
    slept = forced_sleep(document, now=0, turn_key="t")
    assert slept.died == "parched" and any(change.type == "defeat_recorded" for change in slept.changes)


def test_a_longer_road_never_walks_less() -> None:
    from app.apps.rpg.session.turn.travel import marching_minutes

    walked = [marching_minutes(minutes) for minutes in range(0, 4 * 1440, 7)]
    assert walked == sorted(walked)
    assert marching_minutes(3 * 1440) == 3 * 16 * 60 and marching_minutes(10 * 60) == 10 * 60


def test_the_upgrade_fills_a_waterskin_for_a_campaign_with_no_survival_record() -> None:
    document = _campaign(items=())
    document["manifest"]["schema_version"] = 24
    del document["simulation_state"]["survival"]
    sim = _sim(upcast_campaign_document(document))
    assert survival.body_of(sim)["waterskin"]["draughts"] == survival.WATERSKIN_DRAUGHTS


# -- review round 2 (2026-12-07) --------------------------------------------------------------------------------------

def test_foraging_for_water_with_a_full_waterskin_is_refused_before_the_search() -> None:
    sim = _sim(_campaign(items=(SKIN,), draughts=5, here="loc:dunes"))
    tried = survival.provision(sim, "forage_water", turn_key="t", now=0)
    assert tried.refused and "already full" in tried.lines[0] and not tried.changes


def test_a_provision_reading_without_its_kind_asks_which() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn.planning import plan_action

    planned = plan_action(IntentCandidate(family="provision", confidence=1.0), fighting=False)
    assert planned is not None and planned.mechanic == "clarify" and "water" in planned.question


def test_stocking_up_is_offered_only_when_the_purse_buys_something() -> None:
    poor = _campaign(items=(SKIN,), draughts=5)
    for key in ("currency",):
        poor["simulation_state"]["player_state"][key] = {"gold": 0, "silver": 0, "copper": 1}
        poor["simulation_state"]["player_state"]["inventory_state"][key] = {"gold": 0, "silver": 0, "copper": 1}
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), poor)
    assert asked.refused and not asked.stock
    assert [choice.label for choice in asked.choices] == ["Go on to Elder Wood anyway"]


def test_a_shortfall_copies_the_whole_campaign_only_a_few_times() -> None:
    from app.apps.rpg.foundation.state import reducer

    full = []
    real = reducer.copy_state

    def counting(value):
        if isinstance(value, dict) and "world_model" in (value.get("simulation_state") or {}):
            full.append(1)
        return real(value)

    reducer.copy_state = counting
    try:
        assert shortfall(_campaign(items=(SKIN,), draughts=5, road="6 days"), "loc:wood")["ration"] >= 1
    finally:
        reducer.copy_state = real
    assert len(full) < 60, len(full)


# -- review round 3 (2026-12-08) --------------------------------------------------------------------------------------

def test_health_keeps_its_last_point_until_the_span_ends() -> None:
    sim = _sim(_campaign(items=(), thirst=95))
    sim["player_state"]["resources"]["hp"] = {"current": 2, "max": 100}
    span_minutes, start = _drain_start(sim, "thirst")
    sim["survival"]["deprived"] = {"hunger": 0, "thirst": start}
    short = survival.elapse(sim, now=0, minutes=span_minutes - start - 1, activity="awake", turn_key="t")
    assert -sum(change.delta for change in short.changes if change.type == "hp_changed") <= 1 and not short.died
    gone = survival.elapse(sim, now=0, minutes=span_minutes - start, activity="awake", turn_key="t")
    assert gone.died == "parched"


def test_a_night_slept_through_keeps_the_body_changes_it_checked() -> None:
    campaign = _campaign(items=(), hunger=40, thirst=30, fatigue=70)
    planned = PlannedAction(mechanic="rest", reason="sleeps", slots=ReadingSlots(rest="sleep"))
    slept = resolve_turn(planned, campaign, "I sleep")
    assert slept is not None and not slept.refused and slept.stepped == slept.minutes > 0
    assert any(change.type == "needs_changed" for change in slept.changes)


def test_stages_are_none_below_critical_or_with_going_without_off() -> None:
    sim = _sim(_campaign(items=(), thirst=survival.NEED_CRITICAL_AT - 1))
    sim["survival"]["deprived"] = {"hunger": 0, "thirst": 2 * 1440}
    assert survival.stages(sim)["thirst"] == 0
    off = _sim(_campaign(items=(), thirst=99, settings={"going_without": "off"}))
    off["survival"]["deprived"] = {"hunger": 0, "thirst": 2 * 1440}
    assert survival.stages(off) == {"hunger": 0, "thirst": 0}


def test_the_upgrade_reads_old_roads_as_the_map_graph_does() -> None:
    from app.apps.rpg.session.upgrades.needs import _passable

    world = {"routes": [{"from": "a", "to": "b"}, {"from": "a", "to": "b"}, {"from": "a"},
                        {"id": "r:x", "from": "b", "to": "c", "status": "odd", "direction": "forward"}]}
    roads = _passable(world)["routes"]
    assert [(road["id"], road["status"], road["direction"]) for road in roads] == [
        ("route:a:b", "open", "both"), ("r:x", "open", "forward")]
    assert world["routes"][0] == {"from": "a", "to": "b"}  # the world model keeps its roads


def test_a_bought_waterskin_adds_one_skin_of_water_to_what_the_skins_held() -> None:
    campaign = _campaign(items=(SKIN,), draughts=4 * survival.WATERSKIN_DRAUGHTS)  # more than one skin can hold
    skin = buy(_sim(campaign), "stall:loc:ash:waterskin", "stall:loc:ash")
    after = _sim(_after(campaign, skin.changes))
    assert after["survival"]["waterskin"]["draughts"] == 2 * survival.WATERSKIN_DRAUGHTS


def test_the_upgrade_leaves_the_water_empty_when_no_pack_takes_a_skin() -> None:
    from app.apps.rpg.session.upgrades.needs import _body, _waterskin

    sim = {"player_state": {}}
    assert _waterskin(sim, None) is False
    _body(sim, full=False)
    assert survival.body_of(sim)["waterskin"]["draughts"] == 0


# -- stopping partway (owner, 2026-12-08) -----------------------------------------------------------------------------

def _stopped_on_the_road():
    campaign = _campaign(items=(), draughts=0, thirst=90, road="4 days")
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    drain_from = span_minutes * survival.DRAIN_FROM["thirst"] // 1000
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": drain_from - 6 * 60}
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), campaign)
    return campaign, went, _after(campaign, journey(campaign, went).changes)


def test_a_journey_stops_before_health_drains_and_loses_none() -> None:
    campaign, went, stopped = _stopped_on_the_road()
    assert went.stopped and 5 * 60 <= went.minutes <= 7 * 60
    assert not any(change.type == "hp_changed" for change in went.changes)  # worn maximums aside, no drain
    assert survival.stages(_sim(stopped))["thirst"] == 3  # weakened, not yet draining


def test_an_unconfirmed_journey_that_would_stop_is_asked_first() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=90, road="4 days")
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), campaign)
    assert asked.refused and "stop on the road" in asked.lines[0] and asked.choices


def test_a_journey_halted_between_its_roads_says_which_need_halted_it() -> None:
    """The 2026-12-22 playthrough: "the road on would be too hard on you as you are" did not say the hero was hungry."""
    campaign = _campaign(items=(), hunger=82, road="1 hours")
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far", confirmed=True), campaign)
    assert went.destination == "loc:wood"
    assert any("the road on would be too hard on you, hungry as you are." in line for line in went.lines)


def test_a_short_walk_with_no_food_is_not_told_by_its_first_day() -> None:
    campaign = _campaign(items=(), hunger=84, road="1 hours")
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), campaign)
    assert asked.refused and asked.lines[0].startswith("You have too little food with you; you would arrive starving")


def test_a_hero_already_thirsty_is_told_so_not_that_there_is_no_water_to_mend_it() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=90, road="1 hours")
    asked = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood"), campaign)
    assert asked.refused
    assert asked.lines[0].startswith("You are thirsty already, with too little water for the way; you would arrive")


def test_from_where_it_stopped_the_hero_goes_on_or_back_by_the_rest_of_the_road() -> None:
    from app.apps.rpg.world.map_wayside import wayside_spot

    campaign, went, stopped = _stopped_on_the_road()
    spot = wayside_spot(went.destination)
    back = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ash", confirmed=True), stopped)
    on = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), stopped)
    assert back.destination == "loc:ash" and not back.refused
    assert on.stopped or on.destination == "loc:wood"
    from app.apps.rpg.session.turn.travel import marching_minutes

    assert back.minutes <= marching_minutes(round(4 * 1440 * spot.along)) + 8 * 60
    beyond = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far", confirmed=True), stopped)
    assert not beyond.refused  # by the road's far end, Elder Wood


def test_a_journey_already_draining_stops_a_night_short_of_death_and_then_goes_no_further() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=95, road="4 days")
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": span_minutes - 12 * 60}
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), campaign)
    assert went.stopped and not went.died and went.minutes == 4 * 60
    stopped = _after(campaign, journey(campaign, went).changes)
    assert _sim(stopped)["survival"]["deprived"]["thirst"] == span_minutes - survival.ROAD_SPARE
    assert _sim(stopped)["player_state"]["resources"]["hp"]["current"] >= 1
    stuck = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), stopped)
    assert stuck.refused and stuck.lines == ["You can go no further as you are: you need water first."]
    # a night's time is left to find water where the hero stopped: foraging there is no death
    forage = PlannedAction(mechanic="provision", reason="forage_water", slots=ReadingSlots(provision="forage_water"))
    sought = resolve_turn(forage, stopped, "I search for water")
    assert sought is not None and not any(change.type == "defeat_recorded" for change in sought.changes)
    from app.apps.rpg.session.turn.body import lived_through

    body = lived_through(_after(stopped, sought.changes), minutes=sought.minutes, stepped=sought.stepped,
                         needs=sought.needs, changes=sought.changes, now=0, turn_key="t")
    assert not body.died


def test_the_turn_plays_on_where_the_hero_stopped() -> None:
    """Looking, foraging and waiting at a wayside spot run through the whole turn (the map included)."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn import TurnRequest, plan_action, run_planned_turn
    from app.apps.rpg.world.map_world_integration import projected_map_state

    _, went, stopped = _stopped_on_the_road()
    stopped["runtime_state"]["map_state"] = projected_map_state(stopped)
    for text, reading in (("look around", IntentCandidate(family="look", confidence=1.0)),
                          ("search for water", IntentCandidate(family="provision", confidence=1.0,
                                                               slots=ReadingSlots(provision="forage_water"))),
                          ("wait an hour", IntentCandidate(family="wait", confidence=1.0,
                                                           slots=ReadingSlots(wait_minutes=60)))):
        planned = plan_action(reading)
        resolved = resolve_turn(planned, stopped, text)
        result = run_planned_turn(stopped, request=TurnRequest(kind="player_text", session_id="s:needs", text=text),
                                  planned=planned, reading=reading, resolution=resolved)
        stopped = result["session"]
        assert _sim(stopped)["player_state"]["location_id"] == went.destination, text
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import campaign_drawn_maps

    maps = campaign_drawn_maps(stopped, with_authored=False)  # the card's chain ends on the spot's own ground
    assert maps.model.current_location_id == went.destination
    assert maps.chain(went.destination)[-1] == f"interior:generated:{went.destination}"


# -- review round 4 (2026-12-08) --------------------------------------------------------------------------------------

def test_with_going_without_off_a_named_wait_does_not_stop_at_critical() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=80, settings={"going_without": "off"})
    planned = PlannedAction(mechanic="wait", ticks=60, reason="waits", slots=ReadingSlots(wait_minutes=600))
    turn = resolve_turn(planned, campaign, "I wait ten hours")
    assert turn is not None and turn.minutes == 600 and not any("stop waiting" in line for line in turn.lines)


def test_a_journey_of_several_roads_tells_the_nights_slept_and_what_was_eaten_on_any_of_them() -> None:
    """The Vesper-9 playthrough: an exhausted hero slept eight hours on the way across town, and was told only that
    the way took 556 minutes."""
    campaign = _campaign()
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far"), campaign)
    assert went.destination == "loc:far" and went.lines[0].startswith("You ")
    assert any(line.startswith("You camp 2 nights") for line in went.lines)
    assert any(line.startswith("You eat and drink from your pack on the way:") for line in went.lines)


def test_a_road_where_only_the_waterskin_was_used_tells_no_meal() -> None:
    """The Vesper-9 playthrough: "You eat and drink from your pack on the way: waterskin x1", and the narrator told
    of a meal."""
    from app.apps.rpg.session.turn.travel_leg import _road_lines

    assert _road_lines(0, {"waterskin": 1}) == ["You drink from your waterskin on the way (1 draught)."]
    assert _road_lines(0, {"waterskin": 2, "Travel Ration": 1}) == [
        "You eat and drink from your pack on the way: waterskin x2, Travel Ration x1."]
    assert _road_lines(0, {}) == []


def test_no_forced_sleep_follows_the_hours_unconscious_after_a_lost_fight() -> None:
    from app.apps.rpg.foundation.state.changes import DefeatRecorded
    from app.apps.rpg.session.turn.body import lived_through

    document = _campaign(fatigue=100, settings={"going_without": "normal"})
    lived = lived_through(document, minutes=490, stepped=0, needs="standard_turn",
                          changes=[DefeatRecorded(reason="defeated", defeats=1)], now=0, turn_key="t")
    assert lived.minutes == 0 and not lived.lines


def test_a_night_cut_short_has_lost_no_health_when_the_hero_wakes() -> None:
    campaign = _campaign(items=(), draughts=0, thirst=95, fatigue=70)
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    drain_from = span_minutes * survival.DRAIN_FROM["thirst"] // 1000
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": drain_from - 90}
    planned = PlannedAction(mechanic="rest", reason="sleeps", slots=ReadingSlots(rest="sleep"))
    slept = resolve_turn(planned, campaign, "I sleep")
    assert slept is not None and slept.minutes == 90 and slept.lines[0].startswith("You wake after")
    assert not any(change.type == "hp_changed" and change.delta < 0 for change in slept.changes)


# -- review round 5 (2026-12-08) --------------------------------------------------------------------------------------

def test_the_forced_sleep_after_a_stopped_journey_drains_no_health_and_never_kills() -> None:
    from app.apps.rpg.session.turn.body import lived_through

    campaign = _campaign(items=(), draughts=0, thirst=95, fatigue=95, road="4 days",
                         settings={"going_without": "normal"})
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    drain_from = span_minutes * survival.DRAIN_FROM["thirst"] // 1000
    campaign["simulation_state"]["survival"]["deprived"] = {"hunger": 0, "thirst": drain_from - 3 * 60}
    went = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), campaign)
    turn = journey(campaign, went)
    assert went.stopped and turn.needs == "journey"
    after = _after(campaign, turn.changes)
    assert survival.body_of(_sim(after))["fatigue"] >= survival.SURVIVAL_MAX
    body = lived_through(after, minutes=turn.minutes, stepped=turn.stepped, needs=turn.needs, changes=turn.changes,
                         now=0, turn_key="t")
    assert not body.died and not any(change.type == "hp_changed" for change in body.changes)


def test_where_the_hero_stopped_is_its_share_of_the_march_both_ways() -> None:
    from app.apps.rpg.world.map_wayside import wayside_id

    campaign = _campaign(items=(), draughts=0, road="1 day")
    campaign["simulation_state"]["player_state"]["location_id"] = wayside_id("loc:ash", "loc:wood", 0.5)
    on = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:wood", confirmed=True), campaign)
    back = resolve_travel(PlannedAction(mechanic="travel", target_id="loc:ash", confirmed=True), campaign)
    assert on.minutes == back.minutes == 480  # half of the road's 960 minutes of march, either way


def test_health_lost_to_going_without_is_said_with_the_free_water_at_hand() -> None:
    from app.apps.rpg.foundation.state.changes import HpChanged
    from app.apps.rpg.session.turn.body import drained_said

    campaign = _campaign(thirst=100)
    span_minutes, _ = survival.span(_sim(campaign), "thirst")
    _sim(campaign)["survival"]["deprived"] = {"hunger": 0, "thirst": span_minutes - 60}
    drained, _ = reduce(campaign, [HpChanged(delta=-12)])
    [said] = drained_said(campaign, drained)
    assert "water" in said and said.endswith("There is water here for the taking.")
    assert drained_said(campaign, reduce(campaign, [HpChanged(delta=-1)])[0]) == []  # a turn's point, said already
    assert drained_said(_campaign(), reduce(_campaign(), [HpChanged(delta=-12)])[0]) == []  # a wound, not thirst


def test_what_the_hero_is_no_longer_is_said_by_name() -> None:
    """A good meal wearing off said "You are no longer hungry, thirsty or tired."."""
    from app.apps.rpg.foundation.state.changes import EffectGained
    from app.apps.rpg.session.turn.body import body_said

    well = _campaign()
    fed, _ = reduce(well, [EffectGained(kind="well_fed", expires_at=10_000)])
    assert body_said(well, fed) == ["You are well fed."]
    assert body_said(fed, well) == ["The good of your last meal has worn off."]
    # Asked how they were, the hero was "hungry and parched and weakened and well fed".
    from app.apps.rpg.rules.player.requests import status

    hungry, _ = reduce(_campaign(hunger=60, thirst=90), [EffectGained(kind="well_fed", expires_at=10_000)])
    _sim(hungry)["survival"]["worn"] = {"thirst": {"strength": 1}}
    assert status(_sim(hungry), ("health",)).lines[0].endswith("; you are hungry, parched and weakened.")
    assert body_said(_campaign(hunger=60, thirst=60), well) == ["You are no longer hungry or thirsty."]
    assert body_said(_campaign(hunger=60), well) == ["You are no longer hungry."]
    # said once: "You stop waiting: you are parched and weakened. You are parched and weakened."
    assert body_said(well, fed, ["You stop waiting: you are well fed."]) == []


def test_a_districts_stall_stands_where_its_people_trade_and_stays_there():
    from app.apps.rpg.rules.economy.staples import settlements

    land = {"kind": "site", "settlement": "r1"}
    world = {"locations": {key: {"region_id": "r1", "land": dict(land)} for key in ("loc:abandoned", "loc:docks", "loc:market")},
             "npcs": {"npc:juno": {"location_id": "loc:docks"}}, "providers": {}, "offers": {}}
    assert settlements(world) == {"r1": "loc:docks"}  # not the first by name: where its people are
    sold = {**world, "providers": {"npc:oren": {"location_id": "loc:market"}}}
    assert settlements(sold) == {"r1": "loc:market"}  # where its sellers are comes first
    stalled = with_stalls(world)
    stalled["providers"]["npc:oren"] = {"location_id": "loc:market"}
    assert settlements(stalled) == {"r1": "loc:docks"}  # and it doesn't move when a seller comes
    assert with_stalls(stalled)["providers"]["stall:r1"]["location_id"] == "loc:docks"
