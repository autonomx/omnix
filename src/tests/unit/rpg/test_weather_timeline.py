"""Phase 1 of weather and seasons (docs/rpg/design/weather-and-seasons.md, 2.1, 2.2, 4): each region's weather is one
continuous timeline, and the weather at a minute depends on the region's anchor and the minute alone."""
from __future__ import annotations

import time
from copy import deepcopy
from dataclasses import FrozenInstanceError

import pytest

from app.apps.rpg.rules import weather
from app.apps.rpg.world.environment_snapshot import place_snapshot
from app.apps.rpg.session.upgrades.weather_skies import skies_from, upgrade_weather_skies
from app.apps.rpg.rules.environment import timeline
from app.apps.rpg.world.environment import build_initial_environment_seed_state
from app.apps.rpg.world.environment_time import advance_environment_time

DAY = 1440


def _simulation(*, place: str = "square") -> dict:
    environment = build_initial_environment_seed_state(
        campaign_seed=7, campaign_contract={}, location_id="square",
        location={"time_label": "Day 1 • 08:00", "weather": "Rainy"},
        place_environment={"region_id": "town", "climate_profile_id": "temperate_hills"},
    )["environment"]
    return {
        "environment": environment,
        "player_state": {"location_id": place},
        "world_model": {"locations": {
            "square": {"region_id": "town", "environment": {"climate_profile_id": "temperate_hills"}},
            "inn": {"region_id": "town", "environment": {"climate_profile_id": "temperate_hills", "exposure": "indoor"}},
            "pass": {"region_id": "mountains", "environment": {"climate_profile_id": "northern_mountains"}},
            "ridge": {"region_id": "mountains", "environment": {"climate_profile_id": "northern_mountains"}},
        }},
    }


def _commit(simulation: dict, minutes: int) -> dict:
    """A turn's commit: the clock moved and the gameplay regions checkpointed, as the world tick does."""
    simulation = deepcopy(simulation)
    simulation["environment"] = advance_environment_time(simulation["environment"], elapsed_minutes=minutes,
                                                         regions=weather.regions_to_keep(simulation))
    return simulation


def test_the_order_of_reads_changes_nothing() -> None:
    simulation = _simulation()
    first = weather.here(simulation, "pass", 5000)
    weather.here(simulation, "pass", 3000)
    assert weather.here(simulation, "pass", 5000) == first


def test_a_future_read_is_what_the_clock_finds_when_it_gets_there() -> None:
    simulation = _simulation()
    ahead = weather.here(simulation, "square", 480 + 2 * DAY)  # read ahead, as a forecast or a journey does
    later = _commit(simulation, 2 * DAY)
    assert weather.here(later, "square") == ahead


def test_turn_length_changes_nothing() -> None:
    """One three-day turn and 432 ten-minute turns end with the same skies, and the same weather everywhere."""
    simulation = _simulation()
    once = _commit(simulation, 3 * DAY)
    stepped = simulation
    for _ in range(432):
        stepped = _commit(stepped, 10)
    assert once["environment"] == stepped["environment"]
    for place in ("square", "pass"):
        assert weather.here(once, place) == weather.here(stepped, place)


def test_a_region_checkpointed_reads_as_one_never_visited() -> None:
    simulation = _simulation()
    visited = _commit(_commit(_simulation(place="pass"), 600), 4 * DAY)  # the mountains' sky stored
    never = _commit(_commit(simulation, 600), 4 * DAY)  # the mountains' never stored
    assert "mountains" in visited["environment"]["skies"]
    assert "mountains" not in never["environment"]["skies"]
    minute = never["environment"]["absolute_minutes"]
    assert weather.here(visited, "pass", minute) == weather.here(never, "pass", minute)


def test_reads_write_nothing() -> None:
    simulation = _commit(_simulation(), 600)
    before = deepcopy(simulation)
    weather.here(simulation, "pass", 9000)
    place_snapshot(simulation)
    weather.fronts(simulation, "mountains", 600, 6 * DAY)
    assert simulation == before


def test_only_gameplay_decides_the_checkpoints() -> None:
    """Extra reads before a commit leave the same document: the commit stores the stored skies and the hero's."""
    plain = _commit(_simulation(), 600)
    read = _simulation()
    weather.here(read, "pass", 900)
    weather.fronts(read, "mountains", 480, 3 * DAY)
    assert _commit(read, 600) == plain
    assert sorted(plain["environment"]["skies"]) == ["town"]


def test_a_minute_before_the_anchor_is_outside_the_timeline() -> None:
    with pytest.raises(timeline.BeforeAnchor):
        weather.here(_simulation(), "square", 100)


def test_an_upgrade_mid_front_counts_its_past_half_once() -> None:
    old = {"absolute_minutes": 2000, "region_id": "town", "climate_profile_id": "temperate_hills",
           "environment_seed": 3, "calendar": {"year": 1, "day_of_year": 2, "days_per_year": 360},
           "active_events": [{"type": "weather", "condition": "storm", "intensity": "heavy", "remaining_minutes": 360,
                              "started_at_minute": 1640}],
           "recent_conditions": {"rain_minutes_24h": 360, "storm_minutes_24h": 360}, "event_history": [{"id": "x"}],
           "event_history_limit": 12}
    upgraded = skies_from(old)
    anchor = upgraded["skies"]["town"]["anchor"]
    assert (anchor["index"], anchor["condition"], anchor["start"], anchor["end"]) == (0, "storm", 2000, 2360)
    assert anchor["memory"]["rain_minutes_24h"] == 360  # the half already past, as stored: not counted again
    assert upgraded["weather_since"] == 2000
    assert not {"active_events", "recent_conditions", "event_history", "event_history_limit"} & set(upgraded)
    after = timeline.following(anchor, seed=3, region="town", climate="temperate_hills", calendar=old["calendar"])
    assert (after["index"], after["start"]) == (1, 2360)
    assert after["memory"]["rain_minutes_24h"] == 720  # the stored half plus the remaining half


def test_the_upgrade_keeps_the_play_screen_copy_equal_to_the_simulations() -> None:
    environment = {"absolute_minutes": 500, "region_id": "town", "active_events": [], "recent_conditions": {}}
    document = {"simulation_state": {"environment": dict(environment)}, "state": {"world": {"environment": dict(environment)}}}
    upgraded = upgrade_weather_skies(document)
    assert upgraded["state"]["world"]["environment"] == upgraded["simulation_state"]["environment"]
    assert "town" in upgraded["simulation_state"]["environment"]["skies"]


def test_a_regions_climate_is_what_its_places_name_most() -> None:
    simulation = _simulation()
    assert weather.climate_of(simulation, "mountains") == "northern_mountains"
    simulation["world_model"]["locations"]["ford"] = {"region_id": "vale", "environment": {"climate_profile_id": "road_lowlands"}}
    simulation["world_model"]["locations"]["mill"] = {"region_id": "vale", "environment": {"climate_profile_id": "quarry_hills"}}
    assert weather.climate_of(simulation, "vale") == "quarry_hills"  # a tie: the id that sorts first


def test_the_weather_reading_has_its_bands_and_reasons() -> None:
    simulation = _simulation()
    reading = weather.here(simulation, "square", 480)
    assert reading.sky == "rain" and reading.region == "town" and not reading.sheltered
    assert reading.because("sky").source == "front"
    assert reading.because("daylight").source == "calendar"
    assert weather.here(simulation, "inn", 480).sheltered
    with pytest.raises(FrozenInstanceError):
        reading.sky = "clear"  # type: ignore[misc]


def test_winter_evenings_are_dark_by_the_season() -> None:
    simulation = _simulation()
    winter_evening = 300 * DAY + 17 * 60  # day 301 is winter in a 360-day year; 17:00
    summer_evening = 150 * DAY + 17 * 60
    assert weather.here(simulation, "square", winter_evening).daylight == "night"
    assert weather.here(simulation, "square", summer_evening).daylight == "day"


def test_a_cold_five_year_walk_stays_within_its_budget() -> None:
    """The longest walk, the first read of a region five years from its anchor (measured 33 ms; budget 40 ms, with
    room here for a slower machine)."""
    timeline.clear_walks()
    start = time.perf_counter()
    weather.here(_simulation(), "pass", 480 + 5 * 360 * DAY)
    assert time.perf_counter() - start < 0.2
