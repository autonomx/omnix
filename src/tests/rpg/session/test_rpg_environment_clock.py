from app.apps.rpg.world.environment import build_initial_environment_seed_state
from app.apps.rpg.world.environment_time import DEFAULT_TURN_MINUTES, advance_environment_time


def _seed_environment() -> dict[str, object]:
    return build_initial_environment_seed_state(
        campaign_seed=42,
        campaign_contract={"campaign_template": "classic_fantasy"},
        location_id="rusty_flagon_tavern",
        location={"time_label": "Day 1 • 08:00", "weather": "Rainy", "location": "Rusty Flagon Tavern"},
    )["environment"]


def test_clock_default_step_is_ten_minutes() -> None:
    assert DEFAULT_TURN_MINUTES == 10


REGION = {"starting_region": "temperate_hills"}


def test_ten_default_steps_advance_one_hundred_minutes() -> None:
    environment = _seed_environment()
    anchor = environment["skies"]["starting_region"]["anchor"]

    for _ in range(10):
        environment = advance_environment_time(environment, regions=REGION)

    assert environment["absolute_minutes"] == 580
    assert environment["calendar"] == {"year": 1, "day_of_year": 1, "days_per_year": 360}
    sky = environment["skies"]["starting_region"]
    assert sky["anchor"] == anchor  # the anchor never moves
    assert sky["checkpoint"]["start"] <= 580 < sky["checkpoint"]["end"]  # the front running at the commit's minute


def test_same_elapsed_sequence_replays_same_clock_state() -> None:
    first = _seed_environment()
    second = _seed_environment()

    for elapsed_minutes in (10, 10, 20, 5, 45):
        first = advance_environment_time(first, elapsed_minutes=elapsed_minutes, regions=REGION)
        second = advance_environment_time(second, elapsed_minutes=elapsed_minutes, regions=REGION)

    assert first == second


def test_a_front_that_ends_is_followed_at_its_own_minute() -> None:
    environment = _seed_environment()
    front = environment["skies"]["starting_region"]["anchor"]

    advanced = advance_environment_time(environment, elapsed_minutes=front["end"] - 480 + 10, regions=REGION)

    following = advanced["skies"]["starting_region"]["checkpoint"]
    assert following["index"] == 1
    assert following["start"] == front["end"]
    assert following["memory"]["rain_minutes_24h"] == min(1440, front["end"] - front["start"])


def test_a_new_regions_sky_is_anchored_where_every_timeline_starts() -> None:
    environment = advance_environment_time(_seed_environment(), elapsed_minutes=600,
                                           regions={**REGION, "far_hills": "quarry_hills"})

    far = environment["skies"]["far_hills"]
    assert far["climate_profile_id"] == "quarry_hills"
    assert far["anchor"]["start"] == environment["weather_since"] == 480
    assert far["checkpoint"]["start"] <= 1080 < far["checkpoint"]["end"]
