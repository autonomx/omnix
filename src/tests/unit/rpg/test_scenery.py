"""What a place looks like (docs/rpg/design/opening-screen.md, 2.4): seven lines for its ground, and an hour, a sky and
a season only where they can be seen."""
from __future__ import annotations

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.core.wayside_spots import wayside_id
from app.apps.rpg.genesis.worlds.beginning import ground_places
from app.apps.rpg.genesis.worlds.map_atlas_source import ATLAS_KEY
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.rules import ecology, weather
from app.apps.rpg.rules.places import scenery
from app.apps.rpg.rules.places.scenery import Scene, ground_of, plain_scene, scene_of
from app.apps.rpg.world.environment import build_initial_environment_seed_state

HILLS = {"climate_profile_id": "temperate_hills"}


def _place(*, exposure: str = "", site_id: str = "", site_kind: str = "", **land: str) -> dict:
    row: dict = {"region_id": "town", "environment": {**HILLS, **({"exposure": exposure} if exposure else {})},
                 "land": land}
    return {**row, **({"site_id": site_id} if site_id else {}), **({"site_kind": site_kind} if site_kind else {})}


def _simulation(place: dict, *, clock: str = "08:00", others: dict | None = None) -> dict:
    environment = build_initial_environment_seed_state(
        campaign_seed=7, campaign_contract={}, location_id="here", location={"time_label": f"Day 1 • {clock}"},
        place_environment={"region_id": "town", **HILLS})["environment"]
    return {"environment": environment, "player_state": {"location_id": "here"},
            "world_model": {"locations": {"here": place, **(others or {})}}}


@pytest.mark.parametrize(("place", "ground"), [
    (_place(kind="building"), "room"),
    (_place(kind="venue", settlement="town"), "room"),
    (_place(exposure="indoor", kind="site"), "room"),
    (_place(exposure="underground", kind="site"), "underground"),
    (_place(kind="town", settlement="city"), "street"),
    (_place(kind="district", settlement="city"), "street"),
    (_place(kind="site", site="ruin", terrain="forest"), "ruin"),
    (_place(kind="site", setting="forest"), "forest"),
    (_place(kind="site", setting="plain", terrain="tundra"), "snow"),
])
def test_a_places_ground_is_the_first_line_that_fits(place: dict, ground: str) -> None:
    assert ground_of(_simulation(place), "here") == ground


@pytest.mark.parametrize(("kind", "ground"), [("mine", "underground"), ("cave", "underground"), ("crypt", "underground"),
                                              ("tower", "room"), ("ruin", "ruin")])
def test_a_sites_room_is_read_through_its_site(kind: str, ground: str) -> None:
    simulation = _simulation({**_place(), "site_id": "site"}, others={"site": _place(kind="site", site_kind=kind)})
    assert ground_of(simulation, "here") == ground


def test_a_camps_and_a_groves_spots_stand_on_their_own_land_under_the_sky() -> None:
    camp = {**_place(kind="site", setting="forest"), "site_kind": "camp"}
    simulation = _simulation({**_place(), "site_id": "camp"}, others={"camp": camp})
    assert weather.sheltered(simulation, "here")
    assert ground_of(simulation, "here") == "forest"
    scene = scene_of(simulation)
    assert scene.light == "day" and scene.season in scenery.SEASONS and scene.season != "none"
    assert scene.sky == "none", "nothing falls on a spot the rules shelter"


def test_a_closed_place_is_in_lamplight_at_any_hour() -> None:
    for clock in ("03:00", "12:00", "19:00"):
        assert scene_of(_simulation(_place(kind="building"), clock=clock)) == Scene("room", "lamplight", "none", "none")


def test_a_stop_on_a_journey_is_a_road() -> None:
    simulation = _simulation(_place(kind="building"), others={"there": _place(kind="town")})
    simulation["player_state"]["location_id"] = wayside_id("here", "there", 0.5)
    assert scene_of(simulation).ground == "road"


def test_an_unknown_places_ground_follows_the_art_style() -> None:
    simulation = _simulation(_place())
    assert ground_of(simulation, "nowhere") == "road"
    assert ground_of(simulation, "nowhere", style="cyber") == "street"
    assert plain_scene("cyber").ground == "street" and plain_scene("ink").ground == "road"


def test_the_light_goes_through_dawn_day_dusk_and_night_and_moves_nothing() -> None:
    lights = []
    for hour in range(24):
        simulation = _simulation(_place(kind="town", settlement="town"), clock=f"{hour:02}:00")
        before = deepcopy(simulation)
        lights.append(scene_of(simulation).light)
        assert simulation == before
    assert [light for index, light in enumerate(lights) if index == 0 or lights[index - 1] != light] \
        == ["night", "dawn", "day", "dusk", "night"]


def test_the_sky_is_the_weathers_condition_or_none() -> None:
    skies = set()
    place = _place(kind="town", settlement="town")
    for day in range(30):
        simulation = _simulation(place)
        simulation["environment"]["absolute_minutes"] = 480 + 1440 * day
        scene = scene_of(simulation)
        reading = weather.here(simulation, "here")
        assert (scene.sky == "none") == (reading.sky == "none")
        skies.add(scene.sky)
    assert skies <= set(scenery.SKIES) and len(skies) > 1


def _world(name: str) -> dict:
    """A campaign's state in one of the three shipped worlds, its places with their ground as a launch gives it."""
    from tests.rpg.worlds import test_world_polities as shipped

    canon, topology = getattr(shipped, f"_{name}")()
    revision = SimpleNamespace(canon=canon, topology=topology, world_id="world:x", revision=1, entity_manifest={})
    model = session_world_model(revision, SimpleNamespace(starting_location_id=""))
    atlas = shipped.BUNDLES / "vesper-9-city-of-borrowed-minds" / "map-atlas.json"
    adopted = {ATLAS_KEY: json.loads(atlas.read_text(encoding="utf-8"))} if name == "vesper" else {}
    ground_places(model, revision, {"metadata": adopted})
    simulation = _simulation(_place())
    simulation["world_model"] = model
    return simulation


GROUNDS = {
    "market_road": {"Rusty Flagon Tavern": "room", "Market Square": "street", "Frost Haven": "street",
                    "The Glimmerdeep": "underground", "Glimmerdeep Pass": "mountain", "Northern Watch": "snow",
                    "Northern Road": "road", "Old Mill": "fields", "Old Quarry": "fields"},
    "aurelia": {"Valecourt": "street", "Starfall Grove": "forest", "Wayfarers' Guild": "room"},
    "vesper": {"The Undertone": "room", "the Old Cistern": "underground", "Saint Voltage Night Market": "street",
               "Lantern Street": "street", "Slip Nine": "ruin", "the Dead Mile": "ruin"},
}


@pytest.mark.parametrize("name", sorted(GROUNDS))
def test_every_place_of_a_shipped_world_has_the_scene_it_is(name: str) -> None:
    simulation = _world(name)
    grounds = {}
    skies: dict[str, set[str]] = {}
    for day in range(40):
        simulation["environment"]["absolute_minutes"] = 480 + 1440 * day
        for place, row in simulation["world_model"]["locations"].items():
            scene = scene_of(simulation, place)
            assert scene.ground in scenery.GROUNDS and scene.light in scenery.LIGHTS
            assert scene.sky in scenery.SKIES and scene.season in scenery.SEASONS
            grounds[row["name"]] = scene.ground
            skies.setdefault(row["name"], set()).add(scene.sky)
            if scene.light == "lamplight":
                assert (scene.sky, scene.season) == ("none", "none"), row["name"]
    assert GROUNDS[name].items() <= grounds.items()
    for place, ground in grounds.items():  # it rains on the market, the quarry and the ruined slip, never in a room
        if ground in {"room", "underground"}:
            assert skies[place] == {"none"}, place
    for place in {"Old Quarry", "Market Square", "Saint Voltage Night Market", "Slip Nine", "Valecourt"} & set(grounds):
        assert "rain" in skies[place], place


@pytest.mark.parametrize("exposure", ["indoor", "outdoor", ""])
@pytest.mark.parametrize("kind", ecology.SITE_KINDS)
def test_every_kind_of_site_has_a_scene_sheltered_and_open(kind: str, exposure: str) -> None:
    site = {**_place(kind="site", setting="forest", exposure=exposure), "site_kind": kind}
    simulation = _simulation(site, others={"room": {**_place(exposure=exposure), "site_id": "here"}})
    for place in ("here", "room"):
        scene = scene_of(simulation, place)
        assert scene.ground in scenery.GROUNDS and scene.light in scenery.LIGHTS
        assert (scene.light == "lamplight") == scenery.closed(simulation, place)


def test_a_ruined_building_stands_in_the_rain_with_its_hour() -> None:
    from .places_world import SMITHY, document, hurt, sim

    standing = _simulation({**_place(kind="building")})
    simulation = {**sim(hurt(document(), SMITHY, "ruined")), "environment": standing["environment"]}
    simulation["player_state"] = {**simulation["player_state"], "location_id": SMITHY}
    skies = set()
    for day in range(40):
        simulation["environment"]["absolute_minutes"] = 480 + 1440 * day
        scene = scene_of(simulation)
        assert (scene.ground, scene.light) == ("ruin", "day")
        skies.add(scene.sky)
    assert "rain" in skies
