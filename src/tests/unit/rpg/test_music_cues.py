"""Which music fits the moment (docs/rpg/design/music.md, 2): every cue, its order, and a fight that never gets calm
music."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.ecology import TERRAINS
from app.apps.rpg.rules.places import music
from app.apps.rpg.rules.places.music import CALM, CUES, cues_of
from app.apps.rpg.rules.places.scenery import Scene
from tests.unit.rpg.test_scenery import _place, _simulation

INN = {**_place(kind="building"), "services": ["lodging", "drink"]}


def _fight(place: dict, *rows: dict, **combat: object) -> dict:
    participants = {f"npc:{index}": {"side": "enemy", "hp": 5, **row} for index, row in enumerate(rows)}
    return {**_simulation(place), "combat_state": {"active": True, "participants": participants, **combat}}


@pytest.mark.parametrize(("place", "clock", "cues"), [
    (INN, "12:00", ("inn", "town")),
    (INN, "22:30", ("song", "inn", "town")),
    (INN, "05:00", ("song", "inn", "town")),
    (_place(kind="building"), "22:30", ("town",)),
    (_place(kind="town", settlement="city"), "12:00", ("town", "wilds")),
    (_place(kind="town", settlement="city"), "23:30", ("night", "town", "wilds")),
    ({**_place(kind="town", settlement="city"), "services": ["lodging"]}, "12:00", ("town", "wilds")),
    (_place(kind="site", setting="forest"), "12:00", ("wilds",)),
    (_place(kind="site", setting="forest"), "23:30", ("night", "wilds")),
    (_place(exposure="underground", kind="site"), "12:00", ("deep", "harsh", "wilds")),
    (_place(kind="site", site="ruin", terrain="forest"), "12:00", ("deep", "harsh", "wilds")),
    (_place(kind="site", setting="plain", terrain="tundra"), "12:00", ("harsh", "wilds")),
])
def test_the_music_of_a_place_and_an_hour(place: dict, clock: str, cues: tuple[str, ...]) -> None:
    assert cues_of(_simulation(place, clock=clock), "here") == cues


@pytest.mark.parametrize("sky", ["storm", "blizzard", "dust"])
def test_a_storm_overhead_is_harsh(sky: str) -> None:
    simulation = _simulation(_place(kind="site", setting="forest"))
    assert cues_of(simulation, "here", scene=Scene("forest", "day", sky, "summer")) == ("harsh", "wilds")
    assert cues_of(simulation, "here", scene=Scene("forest", "day", "rain", "summer")) == ("wilds",)


def test_a_fight_never_gets_calm_music() -> None:
    assert cues_of(_fight(INN, {})) == ("fight",)
    assert cues_of(_fight(INN, {}, {"boss": True})) == ("boss", "fight")
    assert cues_of(_fight(INN, {"boss": True, "hp": 0}, {})) == ("fight",), "a boss who has fallen"
    assert cues_of(_fight(INN, {"boss": True, "side": "party"}, {})) == ("fight",)
    assert not CALM & set(cues_of(_fight(INN, {"boss": True})))


def test_a_fallen_heros_music_stands_alone() -> None:
    fallen = _fight(INN, {"boss": True}, active=False, defeat={"hardcore": True, "ended": True})
    assert cues_of(fallen) == ("fallen",)
    assert cues_of({**fallen, "combat_state": {"active": False, "defeat": {"hardcore": False}}})[0] == "inn"


def test_every_ground_has_music_and_every_cue_but_the_titles_is_reached() -> None:
    simulation = _simulation(_place(kind="site", setting="forest"))
    reached = {"song", "inn", "fight", "boss", "fallen"}
    for ground in ("street", *TERRAINS):
        for light in ("day", "night"):
            cues = cues_of(simulation, "here", scene=Scene(ground, light, "none", "summer"))
            assert cues and cues[-1] == "wilds" and len(set(cues)) == len(cues) and set(cues) <= set(CUES)
            reached.update(cues)
    assert reached == set(CUES) - {music.TITLE}
