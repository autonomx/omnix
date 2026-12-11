"""Seasons as content (docs/rpg/design/weather-and-seasons.md, 2.7 to 2.10): a world's calendar and climates,
``controlled`` places and regions, ``warmth_shift``, seasonal roads, creatures' seasons and hours, and reading the
sky; the scenarios of section 5 (11 to 13)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.core.seasons import season_on
from app.apps.rpg.genesis.worlds.world_bundle_transform import check_world_weather
from app.apps.rpg.rules import ecology, forecast, weather
from app.apps.rpg.rules.economy import figures as F
from app.apps.rpg.rules.environment import timeline
from app.apps.rpg.rules.environment.calendar import CalendarError, derive_calendar_state, world_calendar
from app.apps.rpg.rules.environment.climates import CLIMATE_PROFILES, ClimateError, world_climates
from app.apps.rpg.session.turn import travel
from app.apps.rpg.world.travel_graph import closed_line, road_open, travel_graph_for_state

PLACE, REGION = "place:moor", "region:moor"
DAY = 1440


def _campaign(*, minute: int = 600, condition: str = "rain", intensity: str = "moderate", places: dict | None = None,
              routes: list | None = None, calendar: dict | None = None, environment: dict | None = None,
              hero_at: str = PLACE) -> dict:
    """A hero on a moor under one long front (stored as the region's anchor)."""
    front = timeline.point(index=0, condition=condition, intensity=intensity, start=0, end=10**7, memory={})
    return {
        "campaign_rules": {"settings": {"weather": "normal"}},
        "environment": {"absolute_minutes": minute, "environment_seed": 7, "weather_since": 0,
                        "calendar": {"year": 1, "day_of_year": 1, "days_per_year": 360, **(calendar or {})},
                        "skies": {REGION: {"climate_profile_id": "temperate_hills", "anchor": front,
                                           "checkpoint": dict(front)}},
                        **(environment or {})},
        "world_model": {"locations": places or {PLACE: {"name": "The moor", "region_id": REGION,
                                                        "environment": {"exposure": "outdoor"}}},
                        "routes": routes or []},
        "player_state": {"location_id": hero_at, "level": 1, "inventory_state": {"items": [], "equipment": {}},
                         "resources": {"hp": {"current": 20, "max": 20}}},
        "survival": {"hunger": 0, "thirst": 0, "fatigue": 0},
    }


# -- a world's year (2.7, scenario 13) ------------------------------------------------------------------------------
YEAR_OF_400 = {"days_per_year": 400,
               "seasons": [{"name": "Thaw", "days": 80}, {"name": "Bloom", "days": 80}, {"name": "High Sun", "days": 80},
                           {"name": "Harvest", "days": 80}, {"name": "Fall", "days": 80}, {"name": "", "days": 0}],
               "months": [{"name": f"Moon {index}", "days": 40} for index in range(1, 11)]}


def test_a_world_year_derives_its_seasons_from_their_lengths():
    calendar = world_calendar(YEAR_OF_400)
    assert calendar["season_days"] == [80, 80, 80, 80, 80, 0]
    assert calendar["season_names"]["summer"] == "High Sun" and "winter" not in calendar["season_names"]
    assert [season_on(day, calendar) for day in (0, 79, 80, 399, 400)] == [
        "early_spring", "early_spring", "spring", "late_autumn", "early_spring"]  # no winter; the year wraps
    state = derive_calendar_state(85 * DAY, calendar)  # day 86 of the year
    assert state["season_label"] == "Bloom" and state["date_label"].endswith("Moon 3")
    assert "days_per_week" not in calendar and F.week(calendar) == F.WEEK  # the week stays unless the world sets it
    assert F.week({"days_per_week": 5}) == 5


def test_a_world_can_open_in_winter():
    calendar = world_calendar({"opening_day": 331})
    assert season_on(0, calendar) == "winter" and season_on(30, calendar) == "early_spring"


@pytest.mark.parametrize(("raw", "problem"), [
    ({"days_per_year": 400, "seasons": [{"days": 60}] * 6}, "add up to 360"),
    ({"seasons": [{"days": 0}] * 6}, "add up to 0"),
    ({"months": [{"name": "Long", "days": 100}]}, "months: the days add up to 100"),
    ({"opening_day": 361}, "opening_day"),
    ({"days_per_week": 0}, "days_per_week"),
])
def test_a_calendar_that_does_not_add_up_is_refused_on_import(raw, problem):
    with pytest.raises(CalendarError, match=problem):
        world_calendar(raw)
    with pytest.raises(ValueError, match="world_bundle_calendar_invalid"):
        check_world_weather({"calendar": raw})


# -- climates (2.7) -------------------------------------------------------------------------------------------------
def _climate(**overrides) -> dict:
    seasons = ("early_spring", "spring", "summer", "early_autumn", "late_autumn", "winter")
    return {"temperature_ranges_c": {season: [0, 10] for season in seasons},
            "sunrise_minutes": {season: 360 for season in seasons}, "sunset_minutes": {season: 1080 for season in seasons},
            "weather_weights": {season: {"clear": 1.0} for season in seasons}, **overrides}


def test_the_new_built_ins_and_a_world_own_climate():
    assert {"desert", "coast", "jungle", "arctic"} <= set(CLIMATE_PROFILES)
    own = world_climates({"ashfall": _climate()})
    assert own["ashfall"]["weather_weights"]["winter"] == {"clear": 1.0}
    reversed_cold = _climate(temperature_ranges_c={"winter": [10, 0]})
    with pytest.raises(ClimateError, match="ashfall"):
        world_climates({"ashfall": reversed_cold})
    with pytest.raises(ClimateError):
        world_climates({"desert": _climate()})  # a built-in's id is not a world's to take
    with pytest.raises(ValueError, match="unknown climate"):
        check_world_weather({"region_climates": {"region:north": "nowhere"}})
    check_world_weather({"climates": {"ashfall": _climate()}, "region_climates": {"region:north": "ashfall",
                                                                                   "region:vault": "controlled"}})


def test_a_world_climate_draws_its_own_weather():
    simulation = _campaign(environment={"climates": {"ashfall": _climate()}, "region_climates": {"region:ash": "ashfall"},
                                        "skies": {}},
                           places={"place:ash": {"name": "Ash", "region_id": "region:ash"}}, hero_at="place:ash")
    assert weather.climate_of(simulation, "region:ash") == "ashfall"
    days = [weather.here(simulation, "place:ash", minute) for minute in range(0, 20 * DAY, DAY)]
    # its own weights (clear only; a long drought still breaks in rain, as in every climate) and its own cold
    assert sum(reading.sky == "clear" for reading in days) > len(days) // 2
    assert all(reading.temperature_c <= 10 for reading in days)


# -- controlled (2.7, scenario 12) ----------------------------------------------------------------------------------
BUNKER = "place:bunker"


def _with_bunker(**more) -> dict:
    places = {PLACE: {"name": "The moor", "region_id": REGION, "environment": {"exposure": "outdoor"}},
              BUNKER: {"name": "The bunker", "region_id": REGION, "environment": {"controlled": True}}}
    return _campaign(places=places, hero_at=BUNKER, **more)


def test_a_controlled_place_has_no_weather_and_its_region_keeps_its_own():
    simulation = _with_bunker(condition="storm", intensity="heavy")
    inside = weather.here(simulation, BUNKER)
    outside = weather.here(simulation, PLACE)
    assert (inside.sky, inside.sheltered, inside.temperature_c, inside.warmth) == ("none", True, 18, "mild")
    assert outside.sky == "storm"
    assert all(effect.none for effect in weather.needs(simulation, inside))
    assert forecast.forecast(simulation).lines == [forecast.NEVER_CHANGES]
    assert forecast.forecast(simulation).refused


def test_a_controlled_place_does_not_count_toward_the_region_climate():
    places = {"place:dunes": {"region_id": "region:sand", "environment": {"climate_profile_id": "desert"}},
              "place:vault": {"region_id": "region:sand", "environment": {"climate_profile_id": "controlled"}},
              "place:vault2": {"region_id": "region:sand", "environment": {"controlled": True}}}
    assert weather.named_climate(places, "region:sand") == "desert"
    simulation = _campaign(places=places, environment={"skies": {}}, hero_at="place:dunes")
    assert weather.climate_of(simulation, "region:sand") == "desert"


def test_a_controlled_region_has_no_timeline_and_no_forecast():
    simulation = _campaign(places={"place:hall": {"name": "Hall", "region_id": "region:deep"}}, hero_at="place:hall",
                           environment={"region_climates": {"region:deep": "controlled"}})
    assert weather.climate_of(simulation, "region:deep") == "controlled"
    assert "region:deep" not in weather.regions_to_keep(simulation)
    assert weather.here(simulation, "place:hall").sky == "none"
    assert forecast.forecast(simulation).refused
    # the calendar runs on: the season still turns in a world without weather
    assert weather.here(simulation, "place:hall", 200 * DAY).season != weather.here(simulation, "place:hall", 0).season


def test_warmth_shift_moves_a_place_one_band():
    places = {PLACE: {"region_id": REGION}, "place:pass": {"region_id": REGION, "environment": {"warmth_shift": -1}},
              "place:spring": {"region_id": REGION, "environment": {"warmth_shift": 5}}}
    simulation = _campaign(places=places)
    bands = ("freezing", "cold", "mild", "hot")
    low, high = (weather.here(simulation, place) for place in ("place:pass", "place:spring"))
    plain = weather.here(simulation, PLACE)
    assert bands.index(low.warmth) == max(0, bands.index(plain.warmth) - 1)
    assert bands.index(high.warmth) == min(3, bands.index(plain.warmth) + 1)  # one band at most
    assert low.temperature_c == plain.temperature_c
    assert weather.here(simulation, "place:pass", region=REGION).warmth == plain.warmth  # the road is not the pass


# -- seasonal roads (2.9, scenario 11) ------------------------------------------------------------------------------
TOWN, PASS, VALLEY, LONG_WAY = "place:town", "place:pass", "place:valley", "place:long_way"
WINTER = 300 * DAY  # the first minute of winter on the engine's year (day 301)


def _roads(*, minute: int, detour: bool = False, line: str = "") -> dict:
    places = {place: {"name": place.split(":")[1].replace("_", " ").title(), "region_id": REGION}
              for place in (TOWN, PASS, VALLEY, LONG_WAY)}
    routes = [{"from": TOWN, "to": PASS, "travel_time": "4 hours"},
              {"from": PASS, "to": VALLEY, "travel_time": "4 hours", "closed_in": ["winter"],
               **({"closed_line": line} if line else {})}]
    if detour:
        routes += [{"from": TOWN, "to": LONG_WAY, "travel_time": "1 day"},
                   {"from": LONG_WAY, "to": VALLEY, "travel_time": "1 day"}]
    return _campaign(minute=minute, places=places, routes=routes, hero_at=TOWN)


def test_a_road_names_the_seasons_it_is_closed():
    autumn, winter = _roads(minute=WINTER - DAY), _roads(minute=WINTER)
    graph = travel_graph_for_state(winter)
    over = next(edge for edge in graph.outgoing(PASS) if edge.to_location == VALLEY)
    back = next(edge for edge in graph.outgoing(VALLEY) if edge.to_location == PASS)
    assert road_open(over, autumn) == "" and road_open(over, winter) == "closed:winter" == road_open(back, winter)
    assert closed_line(over, winter, "Valley") == "The way to Valley is closed until early spring."
    authored = _roads(minute=WINTER, line="The pass is snowed in until spring.")
    edge = next(edge for edge in travel_graph_for_state(authored).outgoing(PASS) if edge.to_location == VALLEY)
    assert closed_line(edge, authored, "Valley") == "The pass is snowed in until spring."
    off = _roads(minute=WINTER)
    off["campaign_rules"]["settings"]["weather"] = "off"
    assert road_open(over, off) == "closed:winter"  # the setting does not open it


def test_each_road_is_checked_at_the_minute_it_is_reached():
    late_autumn = _roads(minute=WINTER - 300)  # five hours before winter: the pass is reached after four
    graph = travel_graph_for_state(late_autumn)
    assert travel._way(graph, late_autumn, TOWN, VALLEY) == [PASS, VALLEY]  # planned: open at setting out
    assert travel._first_road(graph, late_autumn, PASS, VALLEY, WINTER) == ""  # reached in winter: shut
    assert travel._closed_on_the_way(graph, late_autumn, PASS, VALLEY, WINTER).startswith("The way to Valley is closed")
    detour = _roads(minute=WINTER, detour=True)
    assert travel._way(travel_graph_for_state(detour), detour, TOWN, VALLEY) == [LONG_WAY, VALLEY]  # routed around


# -- creatures' seasons and hours (2.10) ----------------------------------------------------------------------------
def test_creatures_are_out_only_in_their_seasons_and_hours():
    owl = {"active_at": ["night"]}
    bear = {"active_seasons": ["spring", "summer"]}
    noon, midnight = _campaign(minute=12 * 60), _campaign(minute=DAY + 30)
    assert not ecology.lives_at(noon, owl, PLACE) and ecology.lives_at(midnight, owl, PLACE)
    assert ecology.lives_at(noon, owl, PLACE, anytime=True)  # its habitat is the same; it is only not out
    assert not ecology.lives_at(noon, bear, PLACE)  # day 0 is early spring
    assert ecology.lives_at(_campaign(minute=70 * DAY), bear, PLACE)
    assert ecology.lives_in_region(noon, owl, REGION)  # where it lives is not when it is out
    assert ecology.lives_at(noon, {}, PLACE)  # neither named: always


# -- reading the sky (2.8) ------------------------------------------------------------------------------------------
def test_reading_the_sky_is_seeded_by_the_coming_front_and_stores_nothing():
    simulation = _campaign()
    first, again = forecast.forecast(simulation), forecast.forecast(simulation)
    assert first == again and first.minutes == forecast.MINUTES and not first.refused
    assert first.lines[0].startswith("You study the sky (d20 ")
    assert first.rolls[0]["label"] == "Read the sky" and first.rolls[0]["against"] == 10
    later = _campaign(minute=900)  # the same front still coming: the same roll
    assert forecast.forecast(later).rolls[0]["natural"] == first.rolls[0]["natural"]


def test_the_answer_is_words_not_figures():
    simulation = _campaign()  # one front of moderate rain lasting far past tomorrow
    assert forecast.told(simulation, REGION, 600) == "This rain looks set to last the day."
    drawn = _campaign(environment={"skies": {}})
    for minute in range(0, 30 * DAY, DAY // 2):
        said = forecast.told(drawn, REGION, minute)
        assert not any(character.isdigit() for character in said), said
        assert said.endswith("."), said


# -- the opening keeps the world's own (2.7) ------------------------------------------------------------------------
def test_the_opening_environment_keeps_the_world_calendar_and_climates():
    from app.apps.rpg.world.environment import build_initial_environment_seed_state

    own = world_climates({"ashfall": _climate()})
    seeded = build_initial_environment_seed_state(
        campaign_seed=3, campaign_contract={}, location_id="place:ash", location={"time_label": "Day 1 • 08:00"},
        place_environment={"region_id": "region:ash", "climate_profile_id": "ashfall"},
        world_calendar=world_calendar({"opening_day": 331, "days_per_week": 5}), climates=own,
        region_climates={"region:deep": "controlled"})["environment"]
    assert seeded["calendar"]["opening_day"] == 331 and seeded["calendar"]["days_per_week"] == 5
    assert seeded["climates"] == own and seeded["region_climates"] == {"region:deep": "controlled"}
    assert seeded["skies"]["region:ash"]["climate_profile_id"] == "ashfall"
    plain = build_initial_environment_seed_state(campaign_seed=3, campaign_contract={}, location_id="place:x")
    assert list(plain["environment"]["calendar"]) == ["year", "day_of_year", "days_per_year"]  # as before
    assert "climates" not in plain["environment"] and "region_climates" not in plain["environment"]
    vault = build_initial_environment_seed_state(
        campaign_seed=3, campaign_contract={}, location_id="place:vault",
        place_environment={"region_id": "region:deep", "climate_profile_id": "controlled"})["environment"]
    assert vault["skies"] == {}


# -- review round 1 -------------------------------------------------------------------------------------------------
def test_a_hero_stopped_on_a_road_is_under_the_road_sky():
    from app.apps.rpg.foundation.core.wayside_spots import wayside_id

    places = {TOWN: {"name": "Town", "region_id": REGION}, PASS: {"name": "Pass", "region_id": "region:peaks"}}
    spot = wayside_id(TOWN, PASS, 0.8)  # four fifths of the way from the town: nearer the pass
    simulation = _campaign(places=places, routes=[{"from": TOWN, "to": PASS, "travel_time": "8 hours"}], hero_at=spot)
    assert weather.region_of(simulation, spot) == "region:peaks"
    assert weather.region_of(simulation, wayside_id(TOWN, PASS, 0.3)) == REGION  # nearer the town
    authored = _campaign(places=places, hero_at=spot,
                         routes=[{"from": TOWN, "to": PASS, "travel_time": "8 hours", "region_id": "region:road"}])
    assert weather.region_of(authored, spot) == "region:road"  # the road's own region
    assert "region:peaks" in weather.regions_to_keep(simulation)


def test_a_controlled_region_catches_no_rain_and_shows_no_weather_line():
    from app.apps.rpg.world.environment_snapshot import place_snapshot

    simulation = _campaign(places={"place:hall": {"name": "Hall", "region_id": "region:deep"}}, hero_at="place:hall",
                           environment={"region_climates": {"region:deep": "controlled"}})
    assert weather.rain_minutes(simulation, "region:deep", 0, 60 * DAY) == 0
    assert weather.fronts(simulation, "region:deep", 0, 60 * DAY) == []
    snapshot = place_snapshot(simulation)
    assert "weather" not in snapshot and "weather" not in snapshot["display"] and "wind" not in snapshot
    assert snapshot["temperature_c"] == weather.CONTROLLED_CELSIUS and snapshot["display"]["temperature"] == "18°C"
    inside = place_snapshot(_with_bunker(condition="storm", intensity="heavy"))
    assert "weather" not in inside  # a controlled place in a stormy region
    outside = place_snapshot(_with_bunker(condition="storm", intensity="heavy"), place=PLACE)
    assert outside["weather"]["condition"] == "storm"


def test_a_world_climate_id_is_refused_unless_it_reads_back_as_written():
    with pytest.raises(ClimateError, match="lower case"):
        world_climates({"Red Waste": _climate()})
    assert "red_waste" in world_climates({"red_waste": _climate()})


def test_a_road_shut_in_a_season_that_is_not_one_is_refused_on_import():
    with pytest.raises(ValueError, match="world_bundle_roads_invalid"):
        check_world_weather({}, {"routes": [{"id": "route:pass", "closed_in": "winter"}]})
    with pytest.raises(ValueError, match="route:pass"):
        check_world_weather({}, {"routes": [{"id": "route:pass", "closed_in": ["Winter"]}]})
    check_world_weather({}, {"routes": [{"id": "route:pass", "closed_in": ["winter", "late_autumn"]}, {"id": "r2"}]})


def test_a_published_road_keeps_what_it_authors_for_the_weather():
    from app.apps.rpg.genesis.worlds.published_world_setup import _road_weather

    assert _road_weather({"from": "a", "to": "b"}) == {}
    assert _road_weather({"region_id": "region:pass", "closed_in": ["winter"], "closed_line": "Snowed in."}) == {
        "region_id": "region:pass", "closed_in": ["winter"], "closed_line": "Snowed in."}


def test_a_storm_already_blowing_is_said_to_worsen():
    from dataclasses import replace

    blowing = replace(weather.here(_campaign(condition="storm", intensity="light")), strength="light")
    worse = replace(blowing, strength="heavy")
    assert forecast._differs(blowing, worse)
    assert forecast._words(blowing, worse, "before nightfall") == "The storm should worsen before nightfall."
    calm = replace(blowing, sky="cloud")
    assert forecast._words(calm, worse, "tomorrow") == "A storm is likely tomorrow."


def test_sneaking_into_a_property_counts_the_cover_once():
    from app.apps.rpg.rules.crime import notice as N, steal as S

    midnight = _campaign(minute=DAY + 30, condition="clear", intensity="light")
    alone = N.Present()
    assert S.difficulty(midnight, alone, pocket=False, covered=False) == S.DIFFICULTY  # the check's own term counts it
    assert S.difficulty(midnight, alone, pocket=False) < S.DIFFICULTY  # a theft's steal check has no cover term


def test_the_opening_region_takes_its_climate_as_every_region_does():
    from app.apps.rpg.genesis.worlds.published_launch import opening_climate

    def model(**environments) -> dict:
        return {"locations": {place: {"region_id": "region:start", "land": {"terrain": "snow"}, "environment": env}
                              for place, env in environments.items()}}

    assert opening_climate(model(**{"place:a": {}}), {}, "region:start") == "arctic"  # its land's
    assert opening_climate(model(**{"place:a": {"climate_profile_id": "coast"}}), {}, "region:start") == "coast"
    assert opening_climate(model(**{"place:a": {"controlled": True}}), {}, "region:start") == "controlled"
    assert opening_climate(model(**{"place:a": {}}), {"region_climates": {"region:start": "desert"}},
                           "region:start") == "desert"  # the world's word first


def _locals(**more) -> dict:
    """A shepherd who lives on the moor, a pedlar from the far hills, and a companion of the moor's, all with the hero."""
    places = {PLACE: {"name": "The moor", "region_id": REGION, "environment": {"exposure": "outdoor"}},
              "place:far": {"name": "The far hills", "region_id": "region:far"}}
    simulation = _campaign(places=places, **more)
    simulation["world_model"]["npcs"] = {
        "npc:shepherd": {"name": "Wenna", "role": "shepherd", "location_id": PLACE},
        "npc:pedlar": {"name": "Osk", "role": "pedlar", "location_id": "place:far"},
        "npc:friend": {"name": "Bryn", "role": "guide", "location_id": PLACE}}
    simulation["player_state"]["party_state"] = {"companions": [{"npc_id": "npc:friend"}]}
    return simulation


def test_a_local_asked_tells_the_weather_without_a_roll():
    from app.apps.rpg.rules.dialogue.plan import WEATHER, build_plan, speaker_topics

    simulation = _locals()
    assert WEATHER in dict(speaker_topics(simulation, "npc:shepherd"))
    plan = build_plan(simulation, "npc:shepherd", "Will this rain let up?", topics=(WEATHER,))
    assert plan.weather == forecast.told(simulation, REGION, 600) == "This rain looks set to last the day."
    assert plan.context()["weather_ahead"] == plan.weather and plan.fallback_line() == plan.weather
    # Not asked: nothing said of it. Someone from another region, or travelling with the hero, has no local word.
    assert not build_plan(simulation, "npc:shepherd", "Hello.", topics=()).weather
    assert "weather_ahead" not in build_plan(simulation, "npc:shepherd", "Hello.").context()
    for outsider in ("npc:pedlar", "npc:friend"):
        assert WEATHER not in dict(speaker_topics(simulation, outsider))
        assert not build_plan(simulation, outsider, "Will it rain?", topics=(WEATHER,)).weather


def test_no_local_word_where_the_region_has_no_sky():
    from app.apps.rpg.rules.dialogue.plan import WEATHER, speaker_topics

    simulation = _locals(environment={"skies": {}, "region_climates": {REGION: "controlled"}})
    assert WEATHER not in dict(speaker_topics(simulation, "npc:shepherd"))


def test_no_local_word_from_one_who_lives_nowhere_here(monkeypatch):
    """A stranger met on the road and one who roams live nowhere (``routines.is_wild``); someone with no place has
    no home; a local who has ended the talk for the day says nothing of the sky."""
    from app.apps.rpg.foundation.core.wayside_spots import wayside_id
    from app.apps.rpg.rules.dialogue import plan as plan_module

    fold = "place:fold"
    spot = wayside_id(PLACE, fold, 0.25)
    simulation = _locals(routes=[{"from": PLACE, "to": fold}], hero_at=spot)
    simulation["world_model"]["locations"][fold] = {"name": "The fold", "region_id": REGION}
    simulation["world_model"]["npcs"].update({
        "npc:trader": {"name": "Tam", "role": "trader", "location_id": spot, "stranger": "encounter:1"},
        "npc:drover": {"name": "Ula", "role": "drover", "location_id": PLACE, "roams": True},
        "npc:nobody": {"name": "Ash", "role": "wanderer"}})
    assert weather.region_of(simulation, spot) == REGION  # the hero stopped on the road, under the moor's sky
    assert plan_module.WEATHER in dict(plan_module.speaker_topics(simulation, "npc:shepherd"))
    for outsider in ("npc:trader", "npc:drover", "npc:nobody"):
        assert plan_module.WEATHER not in dict(plan_module.speaker_topics(simulation, outsider)), outsider
        assert not plan_module.build_plan(simulation, outsider, "Rain coming?", topics=(plan_module.WEATHER,)).weather
    monkeypatch.setattr(plan_module._disposition, "conversation_ended", lambda *_args, **_kwargs: True)
    brushed = plan_module.build_plan(simulation, "npc:shepherd", "Rain coming?", topics=(plan_module.WEATHER,))
    assert brushed.brushed and not brushed.weather


def _with_roads(condition: str, intensity: str, *, clear_road: bool = False) -> dict:
    """The moor with two roads out, to the fold and the ridge; with ``clear_road`` the ridge road keeps its own
    region's sky, clear and dry."""
    places = {PLACE: {"name": "The moor", "region_id": REGION, "environment": {"exposure": "outdoor"}},
              "place:fold": {"name": "The fold", "region_id": REGION},
              "place:ridge": {"name": "The ridge", "region_id": REGION}}
    ridge = {"from": PLACE, "to": "place:ridge", **({"region_id": "region:clear"} if clear_road else {})}
    simulation = _campaign(condition=condition, intensity=intensity, places=places,
                           routes=[{"from": "place:fold", "to": PLACE}, ridge])
    clear = timeline.point(index=0, condition="clear", intensity="light", start=0, end=10**7, memory={})
    simulation["environment"]["skies"]["region:clear"] = {"climate_profile_id": "temperate_hills", "anchor": clear,
                                                          "checkpoint": dict(clear)}
    return simulation


def test_the_play_screen_says_what_the_weather_does_and_why():
    from app.apps.rpg.world.environment_snapshot import place_snapshot

    storm = _with_roads("storm", "heavy")
    assert place_snapshot(storm)["weather_doing"][:3] == [
        "Roads out of here take longer (×1.56): the ground is mud and the storm batters you.",
        "You tire faster (×1.25): you are soaked by the storm.",
        "A night camped out rests you less (−10): wet without a pitched tent."]
    calm = _campaign(condition="clear", intensity="light")
    assert place_snapshot(calm)["weather_doing"] == ["The weather is not holding you back."]
    storm["campaign_rules"]["settings"]["weather"] = "off"  # the figures are the rules' own, at the setting
    assert place_snapshot(storm)["weather_doing"] == [
        "Settings → Weather is Off: the sky slows and tires you not at all."]
    assert place_snapshot(_with_bunker())["weather_doing"] == ["Enclosed: no weather reaches you here."]


def test_the_hover_reads_each_road_under_the_sky_travel_walks_it():
    """Scenario 1: rain in town, the trade road clear. A road with its own region is walked under that sky."""
    from app.apps.rpg.world.environment_snapshot import place_snapshot

    storm = _with_roads("storm", "heavy", clear_road=True)
    ridge = storm["world_model"]["routes"][1]
    assert weather.road_out(storm, ridge, "place:ridge", 600)[1].none  # as travel reads it
    assert place_snapshot(storm)["weather_doing"][0] == (
        "The road to The fold takes longer (×1.56): the ground is mud and the storm batters you.")
    storm["world_model"]["locations"]["place:barn"] = {"name": "The barn", "region_id": REGION}
    storm["world_model"]["routes"].append({"from": PLACE, "to": "place:barn"})  # ties the fold's road
    assert place_snapshot(storm)["weather_doing"][0] == ("The road to The fold is among the slowest (×1.56): the "
                                                         "ground is mud and the storm batters you; 1 other road is "
                                                         "slowed too.")
    from app.apps.rpg.world.travel_graph import road_open, travel_graph_for_state

    closed = _with_roads("storm", "heavy")  # a road closed for the season, or to nowhere, is no road out
    closed["world_model"]["routes"][1]["closed_in"] = ["early_spring"]  # day 1 of the year
    closed["world_model"]["routes"].append({"from": PLACE, "to": "place:nowhere", "region_id": REGION})
    ridge_edge = next(edge for edge in travel_graph_for_state(closed).outgoing(PLACE) if edge.to_location == "place:ridge")
    assert road_open(ridge_edge, closed).startswith("closed:")
    assert place_snapshot(closed)["weather_doing"][0] == (
        "The road to The fold takes longer (×1.56): the ground is mud and the storm batters you.")
    snow = _with_roads("snow", "heavy")  # deep snow; boots walk it a band lighter, and say so
    snow["player_state"]["inventory_state"]["items"] = [{"item_id": "boots", "name": "boots"}]
    assert place_snapshot(snow)["weather_doing"][0] == (
        "Roads out of here take longer (×1.5): the snow lies deep (your boots help).")


def test_the_hover_tells_harsh_exposure_and_foraging_only_where_it_is_done():
    from app.apps.rpg.world.environment_snapshot import place_snapshot

    cold = _campaign(condition="snow", intensity="heavy")
    cold["environment"]["skies"][REGION]["climate_profile_id"] = "arctic"
    exposure = ("The cold wears at your Strength and Constitution while you are out in it: freezing without warm "
                "clothes.")
    assert exposure not in place_snapshot(cold)["weather_doing"]  # Normal: no exposure
    cold["campaign_rules"]["settings"]["weather"] = "harsh"
    said = place_snapshot(cold)["weather_doing"]
    assert exposure in said and "Foraging for food is harder (+6): little grows now." in said
    cold["world_model"]["locations"][PLACE]["land"] = {"settlement": "town"}  # food is bought in town
    assert not any(line.startswith("Foraging") for line in place_snapshot(cold)["weather_doing"])
