from app.apps.rpg.rules.environment.climates import CLIMATE_PROFILES
from app.apps.rpg.rules.environment.fronts import generate_weather_event


def test_weather_front_generation_is_deterministic() -> None:
    first = generate_weather_event(
        environment_seed=123,
        region_id="market_road",
        climate_profile_id="temperate_hills",
        absolute_minutes=480,
    )
    second = generate_weather_event(
        environment_seed=123,
        region_id="market_road",
        climate_profile_id="temperate_hills",
        absolute_minutes=480,
    )

    assert first == second
    assert first["type"] == "weather"
    assert first["remaining_minutes"] >= 360


def test_weather_front_uses_climate_profile_season_weights() -> None:
    event = generate_weather_event(
        environment_seed=345,
        region_id="mountain_pass",
        climate_profile_id="northern_mountains",
        absolute_minutes=(300 * 1440),
    )

    winter_weights = CLIMATE_PROFILES["northern_mountains"]["weather_weights"]["winter"]
    assert event["condition"] in winter_weights
    assert event["season_id"] == "winter"
    assert event["climate_profile_id"] == "northern_mountains"


def test_weather_front_supports_required_conditions_with_overrides() -> None:
    required_conditions = {"rain", "snow", "fog", "clear", "windy", "storm"}
    for index, condition in enumerate(sorted(required_conditions)):
        event = generate_weather_event(
            environment_seed=900 + index,
            region_id="market_road",
            climate_profile_id="temperate_hills",
            absolute_minutes=480,
            sequence=index,
            condition_override=condition,
        )
        assert event["condition"] == condition
        assert event["remaining_minutes"] >= 360


def test_a_dry_spell_breaks_in_snow_where_the_winter_never_thaws() -> None:
    """The Hollowmere playthrough: a "heavy storm" stood over a market at -25 °C, and the narrator told cold rain."""
    drawn = {profile: {generate_weather_event(environment_seed=seed, region_id="r", climate_profile_id=profile,
                                              absolute_minutes=300 * 1440, recent_conditions={"dry_minutes_72h": 2000},
                                              )["condition"] for seed in range(300)}
             for profile in ("northern_mountains", "temperate_hills")}
    assert not drawn["northern_mountains"] & {"rain", "storm"} and "blizzard" in drawn["northern_mountains"]
    assert {"rain", "storm"} <= drawn["temperate_hills"]


def test_rain_falls_above_freezing_and_snow_near_it() -> None:
    from app.apps.rpg.rules.environment.readings import temperature_at

    def degrees(profile: str, season: str, condition: str) -> set[int]:
        calendar = {"season_id": season, "minute_of_day": 720}
        return {temperature_at(CLIMATE_PROFILES[profile], calendar, condition, "heavy", seed) for seed in range(100)}

    assert min(degrees("northern_mountains", "late_autumn", "rain")) >= 1
    assert max(degrees("temperate_hills", "winter", "snow")) <= 1
    assert max(degrees("northern_mountains", "winter", "snow")) <= -8
