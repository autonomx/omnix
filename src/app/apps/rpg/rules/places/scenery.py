"""What a place looks like from where the hero stands, as four words from closed lists: its ground, its light, its sky
and its season (docs/rpg/design/opening-screen.md, 2.4). The title screen and the play screen draw the scene from them.

Pure: it reads the campaign and decides nothing. A closed place is in lamplight at any hour, with no season, and
nothing falls there; whether rain reaches a place is ``weather.sheltered``'s to say, never the kind of site.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER
from app.apps.rpg.foundation.core.wayside_spots import is_wayside
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import ecology, weather
from app.apps.rpg.rules.environment.climates import CONDITIONS
from app.apps.rpg.foundation.state.place_condition import ruined
from app.apps.rpg.rules.survival import BUILDINGS
from app.apps.rpg.foundation.state.settlements import land_of

NONE = "none"
ROOM, STREET, ROAD, RUIN, UNDERGROUND = "room", "street", "road", "ruin", "underground"
GROUNDS = (ROOM, STREET, *ecology.TERRAINS)
LAMPLIGHT = "lamplight"
LIGHTS = ("dawn", "day", "dusk", "night", LAMPLIGHT)
SKIES = (*CONDITIONS, NONE)
SEASONS = (*SEASON_ORDER, NONE)
CITY_STYLE = "cyber"

_BELOW = frozenset({"cave", "mine", "crypt", "cellar", "sewer", "lair"})  # kinds of site under the ground, or in it
_OPEN_KINDS = frozenset({"camp", "grove"})  # a site's spots are sheltered by the rules; these stand under the sky
_NOON = 720


@dataclass(frozen=True)
class Scene:
    ground: str
    light: str
    sky: str
    season: str

    def as_row(self) -> dict[str, str]:
        return asdict(self)


def plain_scene(style: str) -> Scene:
    """The scene of a campaign that can't be read: its art style's own ground, by day, under no particular sky."""
    return Scene(STREET if style == CITY_STYLE else ROAD, "day", NONE, NONE)


def closed(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether a place has neither hour, season nor weather to see: sheltered (but for a camp or a grove), or on land
    that is itself under the ground."""
    if ecology.terrain_of(simulation, place) == UNDERGROUND:
        return True
    return weather.sheltered(simulation, place) and ecology.site_kind_of(simulation, place) not in _OPEN_KINDS


def ground_of(simulation: Mapping[str, Any], place: str, *, style: str = "") -> str:
    """The first that fits of the plan's seven lines (2.4)."""
    if is_wayside(place):
        return ROAD
    kind = ecology.site_kind_of(simulation, place)
    if ruined(simulation, place) or kind == RUIN:
        return RUIN
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
    land = land_of(row)
    building = _s(land.get("kind")) in BUILDINGS
    if weather.sheltered(simulation, place):
        below = UNDERGROUND in (_s(_d(row.get("environment")).get("exposure")), ecology.terrain_of(simulation, place))
        if kind in _BELOW or (below and not building):
            return UNDERGROUND
        if kind not in _OPEN_KINDS:
            return ROOM
    elif building:
        return ROOM
    if _s(land.get("kind")) == "town" or _s(land.get("settlement")):
        return STREET
    return ecology.terrain_of(simulation, place) or (STREET if style == CITY_STYLE else ROAD)


def scene_of(simulation: Mapping[str, Any], place: str = "", *, style: str = "") -> Scene:
    """The scene at ``place`` (the hero's by default) at the campaign's own hour, which no wall clock moves."""
    place = place or weather.hero_place(simulation)
    ground = ground_of(simulation, place, style=style)
    if closed(simulation, place):
        return Scene(ground, LAMPLIGHT, NONE, NONE)
    reading = weather.here(simulation, place)
    light = reading.daylight
    daylight, sky = reading.because("daylight"), reading.because("sky")
    if light == "dusk" and daylight is not None and daylight.amount < _NOON:
        light = "dawn"
    condition = sky.cause if sky is not None else ""
    falls = reading.sky != NONE and not reading.sheltered and condition in CONDITIONS
    season = reading.season if reading.season in SEASON_ORDER else NONE
    return Scene(ground, light, condition if falls else NONE, season)


__all__ = ["CITY_STYLE", "GROUNDS", "LAMPLIGHT", "LIGHTS", "NONE", "SEASONS", "SKIES", "Scene", "closed", "ground_of",
           "plain_scene", "scene_of"]
