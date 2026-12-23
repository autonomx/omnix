"""What the weather means for rules (docs/rpg/design/weather-and-seasons.md, 2.1). Pure: an interpreter, not a
second simulator.

The environment owns the weather's truth (``rules/environment/timeline.py``: each region's continuous timeline of
fronts) and the calendar owns the season and daylight (``rules/environment/calendar.py``). This module reads them for
a place and a minute and returns one frozen ``Weather``: the bands every rule reads (sky, strength, warmth, ground,
visibility, daylight, cover, sight, forage, sheltered), each with a structured ``Reason`` (what, caused by what, how
much, from which source). Readers write the words; nothing here is wording, and nothing here is ever stored.

``here`` answers for any minute at or after the region's anchor, the past and the future alike (Q-294): a turn's
readers read the turn's hours as they resolve them, and a forecast reads ahead, and every read of one minute finds
the same weather.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.environment import timeline
from app.apps.rpg.rules.environment.climates import (
    CLIMATE_PROFILES,
    CONTROLLED,
    DEFAULT_CLIMATE_PROFILE_ID,
    resolve_climate_profile,
)
from app.apps.rpg.rules.environment.calendar import derive_calendar_state
from app.apps.rpg.rules.environment.memory import derive_terrain_condition
from app.apps.rpg.rules.environment.signals import derive_environment_signals
from app.apps.rpg.rules.environment.readings import light_level_at, temperature_at

DEFAULT_REGION_ID = "starting_region"

# The land a region's places stand on, when none of them names a climate (2.2): a closed table.
CLIMATE_BY_LAND = {
    "mountain": "northern_mountains", "snow": "arctic", "volcanic": "quarry_hills", "hills": "quarry_hills",
    "road": "road_lowlands", "fields": "road_lowlands", "swamp": "road_lowlands", "water": "road_lowlands",
    "coast": "coast", "forest": "temperate_hills", "jungle": "jungle", "desert": "desert",
    "ruin": "temperate_hills", "underground": "temperate_hills",
}
_SHELTERED_EXPOSURES = frozenset({"indoor", "underground", "vehicle", "vehicle_like"})
_BUILDINGS = frozenset({"building", "interior", "venue", "room"})  # rules/survival.BUILDINGS

SKIES = ("clear", "cloud", "rain", "storm", "snow", "blizzard", "fog", "wind", "dust", "none")  # none: controlled
_SKY_OF = {"clear": "clear", "partly_cloudy": "cloud", "cloudy": "cloud", "overcast": "cloud", "rain": "rain",
           "storm": "storm", "snow": "snow", "blizzard": "blizzard", "fog": "fog", "windy": "wind", "dust": "dust"}
_HEAVY = frozenset({"heavy", "severe"})
_GROUND_OF = {"dry": "dry", "dusty": "dry", "drought_hardened": "dry", "muddy": "mud", "slush": "mud",
              "snow_covered": "snow", "deep_snow": "deep_snow"}
_DAYLIGHT_OF = {"daylight": "day", "dim": "dusk", "dark": "night"}
LEVELS = ("none", "some", "deep", "full")  # cover and sight (2.5)


@dataclass(frozen=True)
class Reason:
    """Why a band reads as it does: a fact, never a sentence. ``source`` is front, recent_weather, calendar or place."""
    band: str
    value: str
    cause: str
    amount: int = 0
    unit: str = ""
    source: str = ""


@dataclass(frozen=True)
class Weather:
    """The weather at a place and minute, as rules read it (2.1). Never stored."""
    place: str
    region: str
    minute: int
    climate: str
    season: str
    daylight: str
    sky: str
    strength: str
    warmth: str
    temperature_c: int
    ground: str
    visibility: str
    cover: str
    sight: str
    forage: str
    sheltered: bool
    front_index: int
    front_ends: int
    reasons: tuple[Reason, ...] = ()

    def because(self, band: str) -> Reason | None:
        """The reason for ``band`` (sky, strength, warmth, ground, visibility, daylight, cover, forage, sheltered)."""
        return next((reason for reason in self.reasons if reason.band == band), None)


def environment(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The simulation's environment: the clock, the calendar and the regions' skies."""
    return _d(_sections.environment_of(simulation))


def now(simulation: Mapping[str, Any]) -> int:
    return int(environment(simulation).get("absolute_minutes") or 0)


def _places(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("locations"))


def hero_place(simulation: Mapping[str, Any]) -> str:
    return _s(_d(_sections.player_state_of(simulation)).get("location_id")) or _s(_d(simulation).get("location_id"))


def region_of(simulation: Mapping[str, Any], place: str) -> str:
    """The region a place is in: the world's, else the environment's own (a world without regions has one). A spot
    on a road (a journey stopped there) is under its road's sky (2.3): the road's own region, else its nearer end's."""
    row = _d(_places(simulation).get(place))
    spot = None if row else wayside_spot(place)
    if spot is not None:
        return road_region(simulation, _spot_road(simulation, spot), spot.nearer)
    return _s(row.get("region_id")) or _s(environment(simulation).get("region_id")) or DEFAULT_REGION_ID


def _spot_road(simulation: Mapping[str, Any], spot: Any) -> dict[str, Any]:
    """The world's route a spot is on: the one its id names (travel-modes.md, section 5), else the first between its
    places ({} when it names none)."""
    from app.apps.rpg.foundation.core.wayside_spots import route_of

    return route_of(_l(_d(_sections.world_model_of(simulation)).get("routes")), spot)


def road_region(simulation: Mapping[str, Any], road: Mapping[str, Any] | Any, destination: str) -> str:
    """The region whose sky a road is walked under (2.3, Q-296): its own, else its destination's."""
    own = _s(_d(road).get("region_id")) if isinstance(road, Mapping) else _s(getattr(road, "region_id", ""))
    return own or region_of(simulation, destination)


def roads_out(simulation: Mapping[str, Any], place: str) -> list[tuple[str, dict[str, Any]]]:
    """The roads a hero at ``place`` can set out on, as (destination, the world's route), once per destination in
    the world's order: every route from the place, or both ends of the road a stopped journey stands on."""
    spot = wayside_spot(place)
    if spot is not None:
        route = _spot_road(simulation, spot)
        return [(end, route) for end in spot.ends if end]
    found: dict[str, dict[str, Any]] = {}
    for route in _l(_d(_sections.world_model_of(simulation)).get("routes")):
        route = _d(route)
        ends = (_s(route.get("from")), _s(route.get("to")))
        if place in ends and place:
            other = ends[1] if ends[0] == place else ends[0]
            if other and other != place:
                found.setdefault(other, route)
    return list(found.items())


def own_climates(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own climates (2.7), by id, as its environment keeps them."""
    return _d(environment(simulation).get("climates"))


def climate_of(simulation: Mapping[str, Any], region: str) -> str:
    """A region's climate (2.2, 2.7): the world's word for the region (``region_climates``, ``controlled`` among
    them), else the one its places name most often (ties to the id that sorts first; ``controlled`` when every place
    is), else the climate of its land, else the world's own. A stored sky keeps the climate it was made with."""
    stored = _s(_d(_d(environment(simulation).get("skies")).get(region)).get("climate_profile_id"))
    if stored:
        return stored
    said = _s(_d(environment(simulation).get("region_climates")).get(region))
    if said == CONTROLLED or said in CLIMATE_PROFILES or said in own_climates(simulation):
        return said
    places = [row for _place, row in sorted(_places(simulation).items()) if _s(_d(row).get("region_id")) == region]
    if places and all(controlled_place(_d(row)) for row in places):
        return CONTROLLED
    named = named_climate(_places(simulation), region, own_climates(simulation))
    if named:
        return named
    from app.apps.rpg.rules.ecology import region_land

    land = CLIMATE_BY_LAND.get(region_land(simulation, region))
    if land:
        return land
    world = _s(environment(simulation).get("climate_profile_id"))
    return world if world in CLIMATE_PROFILES else DEFAULT_CLIMATE_PROFILE_ID


def controlled_place(row: Mapping[str, Any]) -> bool:
    """A place without weather (2.7): its environment says ``controlled``."""
    authored = _d(_d(row).get("environment"))
    return authored.get("controlled") is True or _s(authored.get("climate_profile_id")) == CONTROLLED


def named_climate(places: Mapping[str, Any], region: str, own: Mapping[str, Any] | None = None) -> str:
    """The climate a region's places name most often (``controlled`` places left out), ties to the id that sorts
    first; "" when none names a known one (a built-in, or the world's ``own``). Shared with the opening
    (``genesis/worlds/published_launch.py``)."""
    named = Counter(_s(_d(_d(row).get("environment")).get("climate_profile_id"))
                    for _place, row in sorted(places.items())
                    if _s(_d(row).get("region_id")) == region and not controlled_place(_d(row)))
    known = [(count, climate) for climate, count in named.items() if climate in CLIMATE_PROFILES or climate in (own or {})]
    return sorted(known, key=lambda pair: (-pair[0], pair[1]))[0][1] if known else ""


def since(simulation: Mapping[str, Any]) -> int:
    """The minute every region's timeline is anchored at (2.2): the opening's, or the upgrade's."""
    env = environment(simulation)
    return int(env.get("weather_since") if env.get("weather_since") is not None else env.get("absolute_minutes") or 0)


def start_of(simulation: Mapping[str, Any], region: str, minute: int) -> dict[str, Any]:
    """Where a walk to ``minute`` starts: the region's stored checkpoint when it is at or before the minute, else its
    anchor (stored, or derived at ``since`` for a region never stored)."""
    env = environment(simulation)
    sky = _d(_d(env.get("skies")).get(region))
    checkpoint = _d(sky.get("checkpoint"))
    if checkpoint and int(checkpoint.get("start") or 0) <= minute:
        return checkpoint
    anchor = _d(sky.get("anchor"))
    if anchor:
        return anchor
    return timeline.anchored(seed=int(env.get("environment_seed") or 0), region=region,
                             climate=climate_of(simulation, region), calendar=_d(env.get("calendar")),
                             minute=since(simulation), climates=own_climates(simulation))


def front_at(simulation: Mapping[str, Any], region: str, minute: int) -> dict[str, Any]:
    """The front running over ``region`` at ``minute`` (``timeline.BeforeAnchor`` before its anchor)."""
    env = environment(simulation)
    return timeline.point_at(start_of(simulation, region, minute), minute, seed=int(env.get("environment_seed") or 0),
                             region=region, climate=climate_of(simulation, region),
                             calendar=_d(env.get("calendar")), climates=own_climates(simulation))


def fronts(simulation: Mapping[str, Any], region: str, first: int, last: int) -> list[dict[str, Any]]:
    """Every front over ``region`` from ``first`` to ``last`` (a journey's hours, a forecast's look ahead); none over
    a ``controlled`` region, which has no timeline (2.7)."""
    climate = climate_of(simulation, region)
    if climate == CONTROLLED:
        return []
    env = environment(simulation)
    return timeline.fronts_between(start_of(simulation, region, first), first, last,
                                   seed=int(env.get("environment_seed") or 0), region=region,
                                   climate=climate, calendar=_d(env.get("calendar")),
                                   climates=own_climates(simulation))


def sheltered(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether the place is out of the sky's reach (2.1): indoors, in a building or in a site's rooms. A ruin has no
    roof (building-and-places.md, 3.1)."""
    from app.apps.rpg.rules.places.condition import ruined

    if ruined(simulation, place):
        return False
    row = _d(_places(simulation).get(place))
    if _s(_d(row.get("environment")).get("exposure")) in _SHELTERED_EXPOSURES:
        return True
    if _s(_d(row.get("land")).get("kind")) in _BUILDINGS:
        return True
    return bool(_s(row.get("site_id")))


def _forage(signal: int) -> str:
    return "scarce" if signal < 25 else "thin" if signal < 45 else "fair" if signal < 65 else "rich"


def season_and_daylight(simulation: Mapping[str, Any], place: str = "", minute: int | None = None) -> tuple[str, str]:
    """The season and the daylight (day, dusk, night) at ``place`` and ``minute`` (the hero's, the clock's when not
    given), without the sky: what a creature's ``active_seasons`` and ``active_at`` ask (2.10)."""
    from app.apps.rpg.rules.environment.climates import read_climate_profile

    minute = now(simulation) if minute is None else int(minute)
    climate = climate_of(simulation, region_of(simulation, place or hero_place(simulation)))
    calendar = derive_calendar_state(minute, _d(environment(simulation).get("calendar")))
    _id, profile = read_climate_profile(DEFAULT_CLIMATE_PROFILE_ID if climate == CONTROLLED else climate,
                                        own_climates(simulation))
    return str(calendar["season_id"]), _DAYLIGHT_OF.get(light_level_at(calendar, dict(profile)), "day")


WARMTHS = ("freezing", "cold", "mild", "hot")


def _warmth(celsius: int, shift: int = 0) -> str:
    """The temperature's band, moved ``shift`` bands by the place (``warmth_shift``, 2.1: a high pass colder)."""
    band = 0 if celsius < 0 else 1 if celsius < 10 else 2 if celsius < 25 else 3
    return WARMTHS[max(0, min(3, band + shift))]


def _warmth_shift(row: Mapping[str, Any]) -> int:
    shift = _d(row.get("environment")).get("warmth_shift")
    return max(-1, min(1, shift)) if isinstance(shift, int) and not isinstance(shift, bool) else 0


CONTROLLED_CELSIUS = 18


def _controlled(simulation: Mapping[str, Any], place: str, region: str, minute: int, calendar: Mapping[str, Any],
                row: Mapping[str, Any]) -> Weather:
    """A place without weather (2.7): sheltered, its authored temperature (18 °C by default), no sky, no weather's
    effects, and darkness only as indoors has it. The calendar runs on."""
    authored = _d(row.get("environment")).get("temperature_c")
    celsius = authored if isinstance(authored, int) and not isinstance(authored, bool) else CONTROLLED_CELSIUS
    profile = resolve_climate_profile(DEFAULT_CLIMATE_PROFILE_ID)["profile"]
    daylight = _DAYLIGHT_OF.get(light_level_at(calendar, profile), "day")
    reasons = (Reason("sky", "none", CONTROLLED, 0, "", "place"),
               Reason("warmth", _warmth(celsius), CONTROLLED, celsius, "celsius", "place"),
               Reason("daylight", daylight, str(calendar["season_id"]), int(calendar["minute_of_day"]),
                      "minute_of_day", "calendar"),
               Reason("sheltered", "yes", CONTROLLED, 0, "", "place"))
    level = LEVELS[{"day": 0, "dusk": 1, "night": 2}[daylight]]
    return Weather(place=place, region=region, minute=minute, climate=CONTROLLED, season=str(calendar["season_id"]),
                   daylight=daylight, sky="none", strength="light", warmth=_warmth(celsius), temperature_c=celsius,
                   ground="dry", visibility="clear", cover=level, sight=level, forage="fair", sheltered=True,
                   front_index=-1, front_ends=minute, reasons=reasons)


def _visibility(sky: str, strength: str) -> str:
    if sky in {"storm", "blizzard"}:
        return "poor"
    if sky in {"fog", "rain", "snow", "dust"}:
        return "poor" if strength == "heavy" else "reduced"
    return "clear"


def here(simulation: Mapping[str, Any], place: str = "", minute: int | None = None, *, region: str = "") -> Weather:
    """The weather at ``place`` (the hero's by default) at ``minute`` (now by default), as rules read it; with
    ``region``, on a road under that region's sky (never sheltered, 2.3)."""
    place = place or hero_place(simulation)
    minute = now(simulation) if minute is None else int(minute)
    on_road = bool(region)
    region = region or region_of(simulation, place)
    climate = climate_of(simulation, region)
    env = environment(simulation)
    calendar = derive_calendar_state(minute, _d(env.get("calendar")))
    row = _d(_places(simulation).get(place))
    if climate == CONTROLLED or (not on_road and controlled_place(row)):
        return _controlled(simulation, place, region, minute, calendar, row)
    seed = int(env.get("environment_seed") or 0)
    front = front_at(simulation, region, minute)
    memory = timeline.memory_at(front, minute)
    profile = resolve_climate_profile(climate, own_climates(simulation))["profile"]
    condition, intensity = str(front["condition"]), str(front["intensity"])
    sky = _SKY_OF.get(condition, "clear")
    strength = "heavy" if intensity in _HEAVY else "light"
    celsius = temperature_at(profile, calendar, condition, intensity, seed, region=region,
                             front_start=int(front["start"]))
    shift = 0 if on_road else _warmth_shift(row)
    ground_condition = derive_terrain_condition(condition=condition, recent_conditions=memory)
    ground = _GROUND_OF.get(ground_condition, "dry")
    visibility = _visibility(sky, strength)
    daylight = _DAYLIGHT_OF.get(light_level_at(calendar, profile), "day")
    covered = False if on_road else sheltered(simulation, place)
    dark = {"day": 0, "dusk": 1, "night": 2}[daylight]
    seen = 0 if covered else {"clear": 0, "reduced": 1, "poor": 2}[visibility]
    level = LEVELS[min(3, dark + seen)]
    event = {"type": "weather", "condition": condition, "intensity": intensity}
    signal = int(derive_environment_signals(profile, calendar, event, memory).get("forage_availability") or 0)
    hours_left = max(0, int(front["end"]) - minute) // 60
    wet_hours = (int(memory.get("mud_minutes_72h") or 0) if ground == "mud"
                 else int(memory.get("snowpack_minutes_72h") or 0) if ground in {"snow", "deep_snow"} else 0) // 60
    reasons = (
        Reason("sky", sky, condition, hours_left, "hours", "front"),
        Reason("strength", strength, intensity, 0, "", "front"),
        Reason("warmth", _warmth(celsius, shift), "temperature", celsius, "celsius", "place" if shift else "front"),
        Reason("ground", ground, ground_condition, wet_hours, "hours", "recent_weather"),
        Reason("visibility", visibility, condition, 0, "", "front"),
        Reason("daylight", daylight, str(calendar["season_id"]), int(calendar["minute_of_day"]), "minute_of_day",
               "calendar"),
        Reason("cover", level, f"{daylight}+{visibility if not covered else 'sheltered'}", dark + seen, "steps",
               "calendar" if not seen else "front"),
        Reason("forage", _forage(signal), str(calendar["season_id"]), signal, "signal", "recent_weather"),
        Reason("sheltered", "yes" if covered else "no", "place", 0, "", "place"),
    )
    return Weather(place=place, region=region, minute=minute, climate=climate, season=str(calendar["season_id"]),
                   daylight=daylight, sky=sky, strength=strength, warmth=_warmth(celsius, shift), temperature_c=celsius,
                   ground=ground, visibility=visibility, cover=level, sight=level, forage=_forage(signal),
                   sheltered=covered, front_index=int(front["index"]), front_ends=int(front["end"]),
                   reasons=reasons)


@dataclass(frozen=True)
class Under:
    """Where a stretch of time is spent, for the sky over it: at a place, or on a road under ``region``'s sky;
    ``sheltered`` under a roof that goes with the hero (a closed ride or line: travel-modes.md, section 7)."""
    place: str = ""
    region: str = ""
    sheltered: bool = False


def at(simulation: Mapping[str, Any], under: Under | None, minute: int) -> Weather:
    """The weather over ``under`` (the hero's place when ``None``) at ``minute``."""
    from dataclasses import replace

    under = under or Under()
    reading = here(simulation, under.place, minute, region=under.region)
    return replace(reading, sheltered=True) if under.sheltered and not reading.sheltered else reading


# -- what the weather does: one algorithm for every reader (2.4) ---------------------------------------------------
SCALES = {"off": 0, "mild": 50, "normal": 100, "harsh": 150}  # k, in hundredths


@dataclass(frozen=True)
class Limits:
    """A reader's figure: ``times`` a percentage (100 is none) or ``plus`` a shift (0 is none); ``cap`` the most its
    deviation may be at Normal, ``limit`` the most at any setting (absolute), both as sizes."""
    kind: str
    cap: int
    limit: int | None = None


READERS: dict[str, Limits] = {
    "thirst": Limits("times", 50), "fatigue": Limits("times", 50),  # needs: ×1.5 at most at Normal
    "road": Limits("times", 150, 200),  # ×2.5 at Normal (deep snow in a blizzard), ×3 at any setting
    "camp": Limits("plus", 20, 20),  # a camp eases 40: never less than 20
    "forage": Limits("plus", 4),
    "wayside": Limits("times", 50, 75),  # never below a quarter of a kind's chance
}


@dataclass(frozen=True)
class Effect:
    """A reader's figure from the weather: ``amount`` (a percentage for ``times``, a shift for ``plus``), and the
    condition that counted on each axis (axis, condition, its amount at Normal), for the reader's line."""
    reader: str
    amount: int
    counted: tuple[tuple[str, str, int], ...] = ()

    @property
    def none(self) -> bool:
        return self.amount == (100 if READERS[self.reader].kind == "times" else 0)

    def of(self, value: int) -> int:
        """``value`` with the effect: a percentage rounded half up, or the shift added."""
        if READERS[self.reader].kind == "times":
            return (int(value) * self.amount + 50) // 100
        return int(value) + self.amount


def scale(simulation: Mapping[str, Any]) -> str:
    """Settings → Weather: off, mild, normal or harsh (a campaign without it reads Off)."""
    from app.apps.rpg.rules.settings import settings

    return settings(simulation).get("weather", "off")


def _toward_zero(value: int, by: int) -> int:
    return -(-value // by) if value < 0 else value // by


def _bounded(value: int, size: int | None) -> int:
    return value if size is None else max(-size, min(size, value))


def effect(simulation: Mapping[str, Any], reader: str, conditions: Any) -> Effect:
    """``reader``'s figure from ``conditions`` ((axis, condition, amount at Normal) each): the strongest condition of
    each axis counts once, the axes combine (multiply or add), the reader's Normal cap holds, the setting scales the
    deviation (k 0, 0.5, 1, 1.5; toward zero), and the absolute limit holds last (2.4)."""
    rule = READERS[reader]
    neutral = 100 if rule.kind == "times" else 0
    strongest: dict[str, tuple[str, int]] = {}
    for axis, condition, amount in conditions:
        held = strongest.get(axis)
        if held is None or abs(int(amount) - neutral) > abs(held[1] - neutral):
            strongest[axis] = (str(condition), int(amount))
    counted = tuple((axis, *strongest[axis]) for axis in sorted(strongest) if strongest[axis][1] != neutral)
    if rule.kind == "times":
        combined = 100 * 100
        for _axis, _condition, amount in counted:
            combined = combined * amount // 100
        deviation = _toward_zero(combined - 100 * 100, 100)
    else:
        deviation = sum(amount for _axis, _condition, amount in counted)
    k = SCALES.get(scale(simulation), 0)
    deviation = _bounded(_toward_zero(_bounded(deviation, rule.cap) * k, 100), rule.limit)
    return Effect(reader, neutral + deviation, counted if deviation else ())


# What each reader reads (2.3), at Normal.
_SOAKING = frozenset({"storm", "snow", "blizzard"})  # and heavy rain
GROUND_TIMES = {"dry": 100, "mud": 125, "snow": 150, "deep_snow": 200}
_GROUND_ORDER = ("dry", "mud", "snow", "deep_snow")
FORAGE_SHIFT = {"rich": -2, "fair": 0, "thin": 2, "scarce": 4}
WAYSIDE_IN_STORMS = {"traveller": 50, "skirmish": 50, "hostile": 75}


def soaking(reading: Weather) -> bool:
    """Heavy rain, any storm, snow or blizzard: what wets a body through (2.3)."""
    return reading.sky in _SOAKING or (reading.sky == "rain" and reading.strength == "heavy")


def needs(simulation: Mapping[str, Any], reading: Weather, protects: frozenset[str] = frozenset()
          ) -> tuple[Effect, Effect]:
    """(thirst, fatigue) for an awake hour under ``reading`` (2.3): heat raises thirst; wet and cold, each its own axis,
    raise fatigue unless the hero wears its protection. A sheltered hour has none."""
    heat, wet, cold = [], [], []
    if not reading.sheltered:
        if reading.warmth == "hot":
            heat.append(("heat", "hot", 150))
        if soaking(reading) and "wet" not in protects:
            wet.append(("wet", reading.sky, 125))
        if reading.warmth == "freezing" and "cold" not in protects:
            cold.append(("cold", "freezing", 125))
    return effect(simulation, "thirst", heat), effect(simulation, "fatigue", [*wet, *cold])


def camp(simulation: Mapping[str, Any], reading: Weather, protects: frozenset[str] = frozenset()) -> Effect:
    """A camp's shift to the fatigue it eases (2.3, Q-279), read at the camp's start: 10 fewer (-10) wet without a
    pitched tent, 10 fewer freezing without worn cold protection. Sheltered, none."""
    conditions = []
    if not reading.sheltered:
        if soaking(reading) and "shelter" not in protects:
            conditions.append(("wet", reading.sky, -10))
        if reading.warmth == "freezing" and "cold" not in protects:
            conditions.append(("cold", "freezing", -10))
    return effect(simulation, "camp", conditions)


def road(simulation: Mapping[str, Any], reading: Weather, protects: frozenset[str] = frozenset(), *,
         ground_counts: bool = True, going_counts: bool = True, eased: bool = False) -> Effect:
    """A road's minutes (2.3): the ground (mud ×1.25, snow ×1.5, deep snow ×2; ``footing`` a band lighter) and the
    going (×1.25 in a storm or blizzard), read as the hero sets out on it. A way that the ground does not touch
    (water, rail, air) or the going does not slow (rail) leaves that one out (travel-modes.md, section 5). A road
    bridged or mended (``eased``) is lengthened half as much by each (building-and-places.md, 10.1)."""
    ground = reading.ground
    if "footing" in protects and ground != "dry":
        ground = _GROUND_ORDER[_GROUND_ORDER.index(ground) - 1]
    conditions = [("ground", ground, GROUND_TIMES.get(ground, 100))] if ground_counts else []
    if going_counts and reading.sky in {"storm", "blizzard"}:
        conditions.append(("going", reading.sky, 125))
    if eased:
        conditions = [(kind, value, 100 + (times - 100) // 2) for kind, value, times in conditions]
    return effect(simulation, "road", conditions)


def road_out(simulation: Mapping[str, Any], route: Mapping[str, Any], destination: str, minute: int,
             protects: frozenset[str] = frozenset()) -> tuple[Weather, Effect]:
    """A road set out on toward ``destination`` at ``minute`` (2.3, Q-296): its sky (its own region's, else its
    destination's), and the going that lengthens it. Travel and the play screen's hover both read it here."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of
    from app.apps.rpg.rules.places.standing import eased_roads

    reading = at(simulation, Under(place=destination, region=road_region(simulation, route, destination)), minute)
    return reading, road(simulation, reading, protects, eased=route_id_of(route) in eased_roads(simulation, minute // (24 * 60)))


def forage(simulation: Mapping[str, Any], reading: Weather) -> Effect:
    """A forage's added difficulty by the season and the recent rain (2.3): rich -2, fair 0, thin +2, scarce +4."""
    return effect(simulation, "forage", [("forage", reading.forage, FORAGE_SHIFT.get(reading.forage, 0))])


def wayside(simulation: Mapping[str, Any], reading: Weather, kind: str) -> Effect:
    """Who is out on the road (2.3): in a storm or blizzard travellers and others' fights half as often, hostile
    bands three quarters."""
    times = WAYSIDE_IN_STORMS.get(kind, 100) if reading.sky in {"storm", "blizzard"} else 100
    return effect(simulation, "wayside", [(kind, reading.sky, times)])


_CATCHABLE = frozenset({"moderate", "heavy", "severe"})


def rain_minutes(simulation: Mapping[str, Any], region: str, first: int, last: int) -> int:
    """The minutes from ``first`` to ``last`` that rain falls hard enough to catch (2.3, Q-280): rain moderate or
    heavier, or any storm; read front by front along the region's timeline."""
    total = 0
    for front in fronts(simulation, region, first, last):
        condition, intensity = str(front["condition"]), str(front["intensity"])
        if condition == "storm" or (condition == "rain" and intensity in _CATCHABLE):
            total += max(0, min(last, int(front["end"])) - max(first, int(front["start"])))
    return total


def snowy(reading: Weather) -> bool:
    """Snow lies or falls (2.3: snow to melt)."""
    return reading.ground in {"snow", "deep_snow"} or reading.sky in {"snow", "blizzard"}


def level(simulation: Mapping[str, Any], reading: Weather) -> int:
    """Cover and sight as a step, 0 none to 3 full (2.5): darkness (day 0, dusk 1, night 2; never scaled) and, outdoors,
    visibility (clear 0, reduced 1, poor 2: 0 at Off, at most 1 at Mild)."""
    dark = {"day": 0, "dusk": 1, "night": 2}.get(reading.daylight, 0)
    seen = 0 if reading.sheltered else {"clear": 0, "reduced": 1, "poor": 2}.get(reading.visibility, 0)
    seen = {"off": 0, "mild": min(1, seen)}.get(scale(simulation), seen)
    return min(3, dark + seen)


# -- protection (2.3, Q-272): a closed list of kinds, each lightening its own axis ---------------------------------
PROTECTIONS = ("wet", "cold", "footing", "shelter")
WORN_KINDS = frozenset({"wet", "cold"})  # count when worn; footing and shelter when carried (no feet slot; a tent)
# An item's kinds: its definition's ``protects``, else its gear kind's, else words in its name (a closed table).
PROTECTS_BY_GEAR_KIND = {"cloak": ("wet",)}
PROTECTS_BY_WORD = {"fur": "cold", "furs": "cold", "fur-lined": "cold", "woollen": "cold", "wool": "cold",
                    "parka": "cold", "oilskin": "wet", "boots": "footing", "snowshoes": "footing",
                    "crampons": "footing", "tent": "shelter"}


def protects_of(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> frozenset[str]:
    """The protection kinds an item gives (its definition's, its kind's, its name's words)."""
    from app.apps.rpg.rules.interactions import gear_items

    row = _d(item)
    definition = gear_items.definition(simulation, gear_items.definition_id_of(row)) if row else {}
    authored = [_s(kind) for kind in (definition.get("protects") or row.get("protects") or ())
                if _s(kind) in PROTECTIONS] if isinstance(definition.get("protects") or row.get("protects"),
                                                                     (list, tuple)) else []
    if authored:
        return frozenset(authored)
    kind = _s(_d(row.get("gear")).get("kind")) or _s(_d(definition.get("gear")).get("kind"))
    found = set(PROTECTS_BY_GEAR_KIND.get(kind, ()))
    for word in _s(row.get("name") or definition.get("name")).casefold().replace(",", " ").split():
        if word in PROTECTS_BY_WORD:
            found.add(PROTECTS_BY_WORD[word])
    return frozenset(found)


def protection(simulation: Mapping[str, Any]) -> frozenset[str]:
    """The kinds the hero has (2.3): ``wet`` and ``cold`` from worn pieces; ``footing`` and ``shelter`` from what is
    carried (the game has no feet slot, and a tent is pitched from the pack). Two of a kind don't stack."""
    from app.apps.rpg.foundation.safe_values import safe_list as _l
    from app.apps.rpg.rules.interactions.equipment_runtime import worn_pieces

    player = _d(_sections.player_state_of(simulation))
    items = [_d(row) for row in _l(_d(_sections.inventory_state_of(player)).get("items"))]
    worn_ids = {piece["item_id"] for piece in worn_pieces(simulation)}
    found: set[str] = set()
    for item in items:
        kinds = protects_of(simulation, item)
        key = _s(item.get("item_id") or item.get("id") or item.get("name"))
        found |= kinds - WORN_KINDS if key not in worn_ids else kinds
    return frozenset(found)


def regions_to_keep(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The regions a commit checkpoints (2.2, Q-298), each with its climate: every region with a stored sky and the
    hero's region now. Gameplay alone decides them, never which systems read the weather."""
    kept = {region: climate_of(simulation, region) for region in sorted(_d(environment(simulation).get("skies")))}
    here_region = region_of(simulation, hero_place(simulation))
    kept.setdefault(here_region, climate_of(simulation, here_region))
    return {region: climate for region, climate in kept.items() if climate != CONTROLLED}  # no timeline there


__all__ = ["CLIMATE_BY_LAND", "DEFAULT_REGION_ID", "Effect", "FORAGE_SHIFT", "GROUND_TIMES", "LEVELS", "Limits",
           "PROTECTIONS", "READERS", "Reason", "SCALES", "SKIES", "Under", "Weather", "at", "camp", "climate_of", "effect",
           "environment", "forage", "front_at", "fronts", "here", "hero_place", "level", "named_climate", "needs", "now",
           "own_climates", "controlled_place", "season_and_daylight", "protection", "protects_of", "rain_minutes", "region_of", "regions_to_keep", "road", "road_region", "scale", "sheltered",
           "since", "snowy", "soaking", "start_of", "wayside"]
