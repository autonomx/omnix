"""Pure Environment 2.0 snapshot derivation helpers."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules.environment.climates import resolve_climate_profile
from app.apps.rpg.rules.environment.calendar import derive_calendar_state
from app.apps.rpg.rules.environment.memory import derive_terrain_condition
from app.apps.rpg.rules.environment.signals import derive_environment_signals
from app.apps.rpg.foundation.safe_values import safe_dict, safe_str
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.environment.readings import light_level_at, temperature_at
from app.apps.rpg.rules.environment.timeline import memory_at

EnvironmentSnapshot = dict[str, Any]

WIND_ORDER = ("calm", "light", "moderate", "strong")

# Sky conditions have no strength to speak of: "Clear", never "Heavy Clear".
_CONDITIONS_WITHOUT_INTENSITY = frozenset({"clear", "cloudy", "overcast", "partly_cloudy"})

def derive_environment_snapshot(environment: dict[str, Any], scene_context: dict[str, Any] | None = None) -> EnvironmentSnapshot:
    env = environment if isinstance(environment, dict) else {}
    scene = scene_context if isinstance(scene_context, dict) else {}
    region_id = str(env.get("region_id") or scene.get("region_id") or "starting_region")
    climate = resolve_climate_profile(str(env.get("climate_profile_id") or "temperate_hills"))
    profile = climate["profile"]
    calendar = derive_calendar_state(_coerce_int(env.get("absolute_minutes"), 0), env.get("calendar"))
    event = _active_weather_event(env)
    condition = str(event.get("condition") or "clear")
    intensity = str(event.get("intensity") or "light")
    exposure = str(scene.get("exposure") or "outdoor")
    light_level = _derive_light_level(calendar, profile, scene)
    temperature_c = temperature_at(profile, calendar, condition, intensity, _coerce_int(env.get("environment_seed"), 0),
                                   region=region_id, front_start=_coerce_int(event.get("started_at_minute"), 0))
    wind = _derive_wind(profile, condition, intensity)
    visibility = _derive_visibility(exposure, condition, intensity, light_level)
    terrain = derive_terrain_condition(condition=condition, recent_conditions=env.get("recent_conditions"), scene_context=scene)
    resources = derive_environment_signals(profile, calendar, event, env.get("recent_conditions"))
    return {
        "environment_version": env.get("environment_version"),
        "region_id": region_id,
        "climate_profile_id": climate["profile_id"],
        "climate_profile_metadata": climate["metadata"],
        "calendar": calendar,
        "weather": {
            "condition": condition,
            "intensity": intensity,
            "event_id": event.get("id"),
            "remaining_minutes": event.get("remaining_minutes"),
            "label": _weather_label(condition, intensity),
        },
        "temperature_c": temperature_c,
        "temperature_label": f"{temperature_c}°C",
        "wind": wind,
        "visibility": visibility,
        "light_level": light_level,
        "terrain_condition": terrain,
        "context": {
            "exposure": exposure,
            "shelter": scene.get("shelter") or "exposed",
            "location_id": scene.get("location_id"),
            "location_label": scene.get("location_label"),
            "label": _context_label(exposure, scene),
        },
        "resources": resources,
        "display": {
            "region": str(env.get("region_name") or "") or _region_label(region_id),
            "day_time": calendar["time_label"],
            "season": calendar["season_label"],
            "weather": _weather_label(condition, intensity),
            "temperature": f"{temperature_c}°C",
            "wind": wind.title(),
            "visibility": visibility.title().replace("_", " "),
            "light": light_level.title().replace("_", " "),
            "terrain": terrain.title().replace("_", " "),
            "context": _context_label(exposure, scene),
        },
    }


def _region_label(region_id: str) -> str:
    """A region's display name from its id when the environment carries none (``market_road`` -> ``Market Road``)."""
    tail = region_id.rsplit(":", 1)[-1]
    return " ".join(part.capitalize() for part in tail.replace("-", "_").split("_") if part) or region_id


def _active_weather_event(environment: dict[str, Any]) -> dict[str, Any]:
    events = environment.get("active_events")
    if isinstance(events, list):
        for event in events:
            if isinstance(event, dict) and event.get("type") == "weather":
                return dict(event)
    return {"type": "weather", "condition": "clear", "intensity": "light"}


def _derive_wind(profile: dict[str, Any], condition: str, intensity: str) -> str:
    base = str(profile.get("base_wind") or "light")
    index = WIND_ORDER.index(base) if base in WIND_ORDER else 1
    bump = 1 if condition in {"storm", "windy"} else 0
    bump += 1 if intensity in {"heavy", "severe"} else 0
    return WIND_ORDER[min(len(WIND_ORDER) - 1, index + bump)]


def _derive_visibility(exposure: str, condition: str, intensity: str, light_level: str) -> str:
    if exposure == "indoor":
        return "interior"
    if condition in {"fog", "storm", "snow", "rain"}:
        return "poor" if intensity in {"heavy", "severe"} else "reduced"
    if light_level in {"dark", "dim"}:
        return "dim"
    return "clear"


def _derive_light_level(calendar: dict[str, Any], profile: dict[str, Any], scene: dict[str, Any]) -> str:
    if scene.get("light_override"):
        return str(scene["light_override"])
    if scene.get("exposure") == "indoor":
        return "indoor_dim"
    return light_level_at(calendar, profile)


def _weather_label(condition: str, intensity: str) -> str:
    label = condition.replace('_', ' ').title()
    if condition in _CONDITIONS_WITHOUT_INTENSITY:
        return label
    # "trace" is the rules' word for the least of it; nobody says "Trace Rain".
    return f"{'Slight' if intensity == 'trace' else intensity.replace('_', ' ').title()} {label}"


def _context_label(exposure: str, scene: dict[str, Any]) -> str:
    shelter = str(scene.get("shelter") or "exposed").replace("_", " ")
    return f"{exposure.replace('_', ' ').title()} • {shelter.title()}"


def _coerce_int(value: Any, fallback: int) -> int:
    if isinstance(value, bool) or value is None:
        return fallback
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return fallback


def place_snapshot(simulation: Mapping[str, Any], scene: Mapping[str, Any] | None = None, place: str = "",
                   minute: int | None = None) -> dict[str, Any]:
    """The play screen's and narrator's environment snapshot (its existing shape) for the hero's place now, read
    from the region's timeline: the same front, temperature and ground the rules read. A ``controlled`` place or
    region (weather-and-seasons.md, 2.7) has no weather line and no wind; its temperature is the place's own."""
    place = place or weather.hero_place(simulation)
    minute = weather.now(simulation) if minute is None else int(minute)
    region = weather.region_of(simulation, place)
    env = weather.environment(simulation)
    reading = weather.here(simulation, place, minute)
    return {**_place_snapshot(simulation, scene, place, minute, region, env, reading),
            "weather_doing": weather_doing(simulation, reading, place, minute)}


def _place_snapshot(simulation: Mapping[str, Any], scene: Mapping[str, Any] | None, place: str, minute: int,
                    region: str, env: Mapping[str, Any], reading: weather.Weather) -> dict[str, Any]:
    if reading.sky == "none":
        calm = {**{key: value for key, value in env.items() if key not in {"skies", "active_events", "recent_conditions"}},
                "absolute_minutes": minute, "region_id": region, "active_events": []}
        snapshot = derive_environment_snapshot(calm, dict(scene or {}))
        celsius = reading.temperature_c
        display = {key: value for key, value in snapshot["display"].items() if key not in {"weather", "wind"}}
        return {**{key: value for key, value in snapshot.items() if key not in {"weather", "wind"}},
                "climate_profile_id": reading.climate, "temperature_c": celsius, "temperature_label": f"{celsius}°C",
                "display": {**display, "temperature": f"{celsius}°C"}}
    front = weather.front_at(simulation, region, minute)
    synthetic = {
        **{key: value for key, value in env.items() if key not in {"skies", "active_events", "recent_conditions"}},
        "absolute_minutes": minute, "region_id": region, "climate_profile_id": weather.climate_of(simulation, region),
        "active_events": [{"type": "weather", "id": f"front_{front['index']}", "condition": front["condition"],
                           "intensity": front["intensity"], "started_at_minute": front["start"],
                           "remaining_minutes": max(0, int(front["end"]) - minute), "region_id": region}],
        "recent_conditions": memory_at(front, minute),
    }
    named = safe_str(safe_dict(safe_dict(safe_dict(_sections.world_model_of(simulation)).get("locations")).get(place))
                     .get("region_name"))
    if named:
        synthetic["region_name"] = named
    return derive_environment_snapshot(synthetic, dict(scene or {}))


# What the weather does, said (weather-and-seasons.md, 1: the play screen's hover). The words are the reader's; the
# figures are the rules' own, at the campaign's setting and with what the hero wears and carries.
_GROUND_WORDS = {"mud": "the ground is mud", "snow": "snow lies on the ground", "deep_snow": "the snow lies deep"}
_SOAKED_BY = {"rain": "the heavy rain", "storm": "the storm", "snow": "the snow", "blizzard": "the blizzard"}
_FORAGE_WORDS = {"rich": "the land is rich", "thin": "the land is thin", "scarce": "little grows now"}
_SEEN_WORDS = {"some": "a little hidden", "deep": "well hidden", "full": "all but unseen"}


def _times(amount: int) -> str:
    return f"×{amount / 100:.2f}".rstrip("0").rstrip(".")


def _plus(amount: int) -> str:
    return f"{'+' if amount > 0 else '−'}{abs(amount)}"


def _going_words(reading: weather.Weather, going: weather.Effect, protects: frozenset[str]) -> str:
    """Why a road is slow: its ground as it lies (boots, a band lighter underfoot, said), then a storm's going."""
    why = []
    for axis, condition, _ in sorted(going.counted, key=lambda row: row[0] != "ground"):
        if axis == "ground":
            helped = " (your boots help)" if "footing" in protects and reading.ground != "dry" else ""
            why.append(_GROUND_WORDS.get(reading.ground, reading.ground) + helped)
        else:
            why.append(f"the {condition} batters you")
    return " and ".join(why)


def _roads_line(simulation: Mapping[str, Any], place: str, minute: int, protects: frozenset[str]) -> str:
    """How the weather lengthens the roads out of ``place``, each read under its own sky as travel reads it (2.3,
    Q-296): one line for them all when they are slowed alike, else the slowest by name. Only the roads travel would
    take: a road barred or closed for the season (``road_open``), or to a place the world does not have, is left out;
    a stopped journey goes on to either end, as travel lets it."""
    from app.apps.rpg.foundation.core.wayside_spots import is_wayside
    from app.apps.rpg.world.travel_graph import road_open, travel_graph_for_state

    roads = weather.roads_out(simulation, place)
    if not is_wayside(place):
        open_to = {edge.to_location for edge in travel_graph_for_state(simulation).outgoing(place)
                   if not road_open(edge, simulation, minute, events="known")}
        roads = [(destination, route) for destination, route in roads if destination in open_to]
    slowed = []
    for destination, route in roads:
        reading, going = weather.road_out(simulation, route, destination, minute, protects)
        if not going.none:
            slowed.append((going.amount, _going_words(reading, going, protects), destination))
    if not slowed:
        return ""
    amount, why, destination = sorted(slowed, key=lambda row: -row[0])[0]
    if len(roads) > 1 and len(slowed) == len(roads) and len({row[:2] for row in slowed}) == 1:
        return f"Roads out of here take longer ({_times(amount)}): {why}."
    locations = safe_dict(safe_dict(_sections.world_model_of(simulation)).get("locations"))
    name = safe_str(safe_dict(locations.get(destination)).get("name")) or "the next place"
    if len(slowed) == 1:
        return f"The road to {name} takes longer ({_times(amount)}): {why}."
    others = len(slowed) - 1
    slowest = "is slowest" if sum(row[0] == amount for row in slowed) == 1 else "is among the slowest"
    return (f"The road to {name} {slowest} ({_times(amount)}): {why}; {others} other "
            f"road{'s are' if others > 1 else ' is'} slowed too.")


def _forages_food(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether food can be foraged at ``place`` at all (needs.md's table): not in a settlement or a building."""
    from app.apps.rpg.rules.survival import forage_table

    locations = safe_dict(safe_dict(_sections.world_model_of(simulation)).get("locations"))
    return forage_table(safe_dict(locations.get(place)))[2] not in ("", "bought")


def _burnt_line(simulation: Mapping[str, Any], place: str, minute: int) -> str:
    from app.apps.rpg.rules.nature.burnt import forage_line

    return forage_line(simulation, place, minute)


def weather_doing(simulation: Mapping[str, Any], reading: weather.Weather, place: str = "",
                  minute: int | None = None) -> list[str]:
    """What the weather does to the hero where they stand, and why, one sentence a reader: the roads out (each
    under its own sky), needs, Harsh exposure, a camp, foraging where food can be foraged, and how well hidden the
    hero is (darkness counted too, since it hides as the weather does)."""
    if reading.sky == "none":
        return ["Enclosed: no weather reaches you here."]
    place = place or weather.hero_place(simulation)
    minute = weather.now(simulation) if minute is None else int(minute)
    protects = weather.protection(simulation)
    thirst, fatigue = weather.needs(simulation, reading, protects)
    camp = weather.camp(simulation, reading, protects)
    forage, cover = weather.forage(simulation, reading), weather.level(simulation, reading)
    said: list[str] = []
    if weather.scale(simulation) == "off":
        said.append("Settings → Weather is Off: the sky slows and tires you not at all.")
    roads = _roads_line(simulation, place, minute, protects)
    if roads:
        said.append(roads)
    if not fatigue.none:
        why = [f"you are soaked by {_SOAKED_BY.get(condition, condition)}" if axis == "wet" else "you are freezing"
               for axis, condition, _ in fatigue.counted]
        said.append(f"You tire faster ({_times(fatigue.amount)}): {' and '.join(why)}.")
    if not thirst.none:
        said.append(f"You thirst faster ({_times(thirst.amount)}): the heat.")
    if (weather.scale(simulation) == "harsh" and not reading.sheltered and reading.warmth == "freezing"
            and "cold" not in protects):  # Harsh exposure, as needs over time runs it (survival._exposure)
        said.append("The cold wears at your Strength and Constitution while you are out in it: freezing without "
                    "warm clothes.")
    if not camp.none:
        why = ["wet without a pitched tent" if axis == "wet" else "freezing without warm clothes"
               for axis, _, _ in camp.counted]
        said.append(f"A night camped out rests you less ({_plus(camp.amount)}): {' and '.join(why)}.")
    if not forage.none and _forages_food(simulation, place):
        harder = "harder" if forage.amount > 0 else "easier"
        said.append(f"Foraging for food is {harder} ({_plus(forage.amount)}): "
                    f"{_FORAGE_WORDS.get(reading.forage, reading.forage)}.")
    if _forages_food(simulation, place) and (burnt := _burnt_line(simulation, place, minute)):
        said.append(burnt)
    if cover:
        level = weather.LEVELS[cover]
        said.append(f"You are {_SEEN_WORDS.get(level, level)} ({reading.daylight}, {reading.visibility} sight): "
                    "watchers notice you less, and you notice less.")
    if not said:
        said.append("Sheltered: the weather does not reach you here." if reading.sheltered
                    else "The weather is not holding you back.")
    return said
