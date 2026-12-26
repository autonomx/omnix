"""Which music fits where the story stands: one word from a closed list, and the next best ones after it
(docs/rpg/design/music.md, 2).

Pure: it reads the campaign and decides nothing. A world may have no piece for a moment, so the answer is a list, best
first; the player's page plays the first the world has. A fight's list never reaches calm music, and a fallen hero's
and the title's have nothing after them.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import fighting
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.combat.afflictions import is_boss
from app.apps.rpg.rules.meeting_places import serves_guests
from app.apps.rpg.rules.places.scenery import ROOM, RUIN, STREET, UNDERGROUND, Scene, scene_of

TITLE, BOSS, FIGHT, FALLEN, SONG, INN = "title", "boss", "fight", "fallen", "song", "inn"
DEEP, HARSH, NIGHT, TOWN, WILDS = "deep", "harsh", "night", "town", "wilds"
CUES = (TITLE, TOWN, INN, SONG, WILDS, HARSH, DEEP, NIGHT, FIGHT, BOSS, FALLEN)
CALM = frozenset({TITLE, TOWN, INN, SONG, WILDS, HARSH, DEEP, NIGHT})

_HARSH_GROUNDS = frozenset({"desert", "snow", "volcanic", "mountain", "swamp"})
_STORMS = frozenset({"storm", "blizzard", "dust"})
_NOON = 720


def _boss_stands(combat: Mapping[str, Any]) -> bool:
    rows = _d(combat.get("participants")).values()
    return any(is_boss(row) and row.get("side") != "party" and int(row.get("hp") or 0) > 0 for row in map(_d, rows))


def _evening(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether it is evening or night outside; a room shows neither, and "dusk" is said of the dawn too."""
    reading = weather.here(simulation, place)
    reason = reading.because("daylight")
    return reading.daylight == "night" or (reading.daylight == "dusk" and reason is not None and reason.amount >= _NOON)


def _of_place(simulation: Mapping[str, Any], place: str, scene: Scene) -> tuple[str, ...]:
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
    if scene.ground == ROOM:
        if not serves_guests(row):
            return (TOWN,)
        return (SONG, INN, TOWN) if _evening(simulation, place) else (INN, TOWN)
    if scene.ground in (UNDERGROUND, RUIN):
        return (DEEP, HARSH, WILDS)
    after_dark = (NIGHT,) if scene.light == "night" else ()
    if scene.ground in _HARSH_GROUNDS or scene.sky in _STORMS:
        return (HARSH, *after_dark, WILDS)
    return (*after_dark, TOWN, WILDS) if scene.ground == STREET else (*after_dark, WILDS)


def cues_of(simulation: Mapping[str, Any], place: str = "", *, scene: Scene | None = None) -> tuple[str, ...]:
    """The music that fits the hero's moment, best first."""
    combat = _d(_sections.combat_state_of(simulation))
    defeat = _d(combat.get("defeat"))
    if defeat.get("hardcore") is True and defeat.get("ended") is True:
        return (FALLEN,)
    if fighting(simulation):
        return (BOSS, FIGHT) if _boss_stands(combat) else (FIGHT,)
    place = place or weather.hero_place(simulation)
    return _of_place(simulation, place, scene or scene_of(simulation, place))


__all__ = ["CALM", "CUES", "FALLEN", "SONG", "TITLE", "cues_of"]
