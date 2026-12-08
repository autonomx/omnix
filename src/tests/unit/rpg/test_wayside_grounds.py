"""Where a journey stops on the road: the spot, its land and its ground (docs/rpg/design/maps.md, "Wayside grounds";
roadmap §7 Q-83, Q-84)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.world.map_atlas_assembler import WORLD_MAP_ID, region_map_id
from app.apps.rpg.world.map_drawn import INTERIOR_PREFIX, drawn_maps
from app.apps.rpg.world.map_interior_assembler import CELL, ROWS, interior_map_definition
from app.apps.rpg.world.map_site_plans import WAYSIDE_SETTINGS, wayside_plan
from app.apps.rpg.world.map_wayside import wayside_id, wayside_place, wayside_spot
from app.apps.rpg.world.world_graph import RpgLocationNode, RpgRegionGraph, RpgRoute
from tests.unit.rpg.test_drawn_maps import LORE, _session

# The four-hour road from the village (the March) up to the High Pass (the Peaks), three fifths of the way up.
STOP = wayside_id("loc:village", "loc:pass", 0.6)


def _maps(here: str = STOP, **kwargs):
    maps = drawn_maps(_session(here=here), lore=LORE, **kwargs)
    assert maps is not None
    return maps


def _road(definition) -> list[str]:
    """Each row's squares in the way in's column, from the far edge down to it."""
    entrance = next(item for item in definition.objects if item.kind == "entrance")
    column = entrance.x // CELL
    return [row[column] for row in definition.terrain.rows]


def test_a_stop_is_named_by_its_road_and_how_far_along_it_lies() -> None:
    # Named from the road's first place in sorted order, whichever way the hero was going.
    assert STOP == "wayside:08:loc:pass|loc:village"
    assert wayside_id("loc:pass", "loc:village", 0.4) == STOP
    # Never at either end (a stop there is at the place), to the nearest twentieth.
    assert wayside_id("loc:pass", "loc:village", 0.0) == "wayside:01:loc:pass|loc:village"
    assert wayside_id("loc:pass", "loc:village", 1.0) == "wayside:19:loc:pass|loc:village"
    spot = wayside_spot(STOP)
    assert spot is not None and spot.ends == ("loc:pass", "loc:village") and spot.step == 8 and spot.nearer == "loc:pass"
    for other in ("loc:village", "wayside:00:loc:pass|loc:village", "wayside:20:loc:pass|loc:village",
                  "wayside:8:loc:pass|loc:village", "wayside:08:loc:village|loc:pass", "wayside:08:loc:pass"):
        assert wayside_spot(other) is None, other


def test_a_hero_stopped_on_a_road_stands_on_its_ground_under_the_nearer_ends_region() -> None:
    maps = _maps()
    ground = INTERIOR_PREFIX + STOP
    assert maps.chain(STOP) == (WORLD_MAP_ID, region_map_id("reg:peaks"), ground)
    assert maps.site_kind(STOP) == "wayside"
    assert maps.place_name(STOP) == "The road between High Pass and Brook Village"
    assert "High Pass" in maps.description(STOP) and "Brook Village" in maps.description(STOP)
    drawn = maps.repository.get(ground)
    assert drawn.level == "interior" and drawn.parent_map_id == region_map_id("reg:peaks")
    # Designed by the AI on its first drawing, as a site's ground (Q-83); its land's plan stands until then.
    assert maps.designable(ground) == STOP and drawn.design == "pending"
    # The road runs from the way in to the far edge, and nothing stands on it.
    road = _road(drawn)
    assert all(code in "y." for code in road[road.index("y"):]), road
    entrance = next(item for item in drawn.objects if item.kind == "entrance")
    assert entrance.label == "Way in" and (entrance.y // CELL) == ROWS - 1
    road_column = entrance.x // CELL
    for item in drawn.objects:
        if "furniture" in item.tags:
            width = int(next(tag for tag in item.tags if tag.startswith("cells:")).split(":")[1].split("x")[0])
            left = (item.x - width * CELL // 2) // CELL
            assert not left <= road_column < left + width, item.label


def test_the_hero_is_marked_where_they_stopped_on_the_world_and_region_maps_and_on_the_ground() -> None:
    maps = _maps()
    session = _session(here=STOP)
    for map_id in (WORLD_MAP_ID, region_map_id("reg:peaks"), INTERIOR_PREFIX + STOP):
        overlay = maps.browse_overlay(session, map_id)
        assert [marker.kind for marker in overlay.markers if marker.kind == "player"] == ["player"], map_id
    # Not on the other region's map: the hero is not there.
    overlay = maps.browse_overlay(session, region_map_id("reg:march"))
    assert not [marker for marker in overlay.markers if marker.kind == "player"]
    # The ground opens where the hero stands; another stop on the same road, where they are not, does not.
    assert maps.refusal(INTERIOR_PREFIX + STOP) is None
    other = wayside_id("loc:village", "loc:pass", 0.2)
    assert maps.chain(other)[-1] == INTERIOR_PREFIX + other
    assert maps.refusal(INTERIOR_PREFIX + other) == "map_not_visited"


def test_a_stop_is_worked_out_from_its_name_so_the_kept_drawing_serves_every_campaign() -> None:
    at_village = _maps(here="loc:village")
    stopped = _maps()
    assert stopped.repository is at_village.repository  # the same drawing: the stop is no part of it
    assert at_village.repository.get(INTERIOR_PREFIX + STOP).map_id == INTERIOR_PREFIX + STOP


def test_the_turns_local_grid_where_the_hero_stopped_is_its_ground(monkeypatch) -> None:
    """One layout (Q-63): a stop's ground is the hero's local grid on the turn, the road walkable from the way in."""
    import app.apps.rpg.genesis.worlds.campaign_drawn_maps as campaign_maps

    maps = _maps()
    monkeypatch.setattr(campaign_maps, "campaign_drawn_maps", lambda *_args, **_kwargs: maps)
    session = {**_session(here=STOP), "manifest": {"session_id": "session:test", "world_id": "world:t",
                                                   "world_revision": 1}}
    room = campaign_maps.drawn_room(session, STOP)
    assert room is not None and room.map_id == INTERIOR_PREFIX + STOP
    grid = campaign_maps.drawn_grid("campaign:t", session, STOP)
    assert grid is not None and grid.metadata.get("drawn_from") == INTERIOR_PREFIX + STOP
    entrance = next(item for item in room.objects if item.kind == "entrance")
    column = entrance.x // CELL
    assert all(grid.is_walkable((column, row)) for row in range(grid.height)), column


def test_a_stop_on_no_road_is_no_place() -> None:
    maps = _maps(here="loc:village")
    unjoined = wayside_id("loc:grove", "loc:pass", 0.5)  # no road runs between them
    assert maps.wayside(unjoined) is None and maps.chain(unjoined) == (WORLD_MAP_ID,)
    assert maps.wayside("wayside:08:loc:pass|loc:nowhere") is None
    assert maps.repository.find(INTERIOR_PREFIX + unjoined) is None


def test_a_designed_wayside_keeps_its_road() -> None:
    from app.apps.rpg.world.map_interior_design import checked_design

    answer = {"shape": "open", "edge": "rock", "front": {"label": "Rocky verge", "floor": "grass", "furniture": [
        {"kind": "boulder", "label": "Boulder", "where": "free"}, {"kind": "tree", "label": "Tree", "where": "free"}]}}
    design, _ = checked_design(answer)
    drawn = _maps(designs={STOP: design}, design_key="designed").repository.get(INTERIOR_PREFIX + STOP)
    assert drawn.design == "designed" and [label.text for label in drawn.labels] == ["Rocky verge"]
    road = _road(drawn)
    assert all(code == "y" for code in road), road  # through the rock at the far edge, too


@pytest.mark.parametrize("setting", WAYSIDE_SETTINGS)
@pytest.mark.parametrize("trail", [False, True])
def test_every_lands_ground_has_its_road_from_the_way_in_to_the_far_edge(setting: str, trail: bool) -> None:
    plan = wayside_plan(setting, trail=trail)
    drawn = interior_map_definition(map_id=f"interior:generated:{setting}", location_id=setting, name="A road",
                                    role="", seed=7, parent_map_id=None, art_style="village", plan=plan)
    road = _road(drawn)
    if setting == "river":  # the road crosses the river on a bridge
        assert road[0] == "." and all(code in "y." for code in road), road
    elif plan.edge == "water":  # it ends at the shore of the sea or the mire
        assert road[0] == "=" and all(code == "y" for code in road[3:]), road
    else:
        assert all(code == "y" for code in road), road
    width = {column for column in range(len(drawn.terrain.rows[0]))
             if all(row[column] in "y." for row in drawn.terrain.rows[3:])}
    assert len(width) >= (1 if trail else 2)
    assert len(drawn.objects) > 2, setting  # its verges are furnished


def test_the_land_where_a_road_stops_is_read_from_the_world() -> None:
    graph = RpgRegionGraph(
        locations={"a": RpgLocationNode(id="a", name="A", region_id="r1"),
                   "b": RpgLocationNode(id="b", name="B", region_id="r2")},
        routes=(RpgRoute(id="ab", from_id="a", to_id="b", tags=("trail",)),))

    def world(code: str, river: int) -> SimpleNamespace:
        return SimpleNamespace(graph=graph, grid=(code * 8,) * 8, river_distance=((river,) * 8,) * 8,
                               cell_of=lambda x, y: (min(7, x // 250), min(7, y // 250)))

    spot = wayside_spot(wayside_id("a", "b", 0.75))
    assert spot is not None
    found = wayside_place(spot, geography=world("f", 9), roads=(), hosts={}, positions={"a": (0, 0), "b": (2000, 0)})
    assert found is not None
    assert (found.point, found.region_id, found.setting, found.trail) == ((1500, 0), "r2", "forest", True)
    assert found.place.site == "wayside" and found.name({"a": "Ash", "b": "Birch"}) == "The trail between Ash and Birch"
    assert wayside_place(spot, geography=world("p", 1), roads=(), hosts={}, positions={"a": (0, 0), "b": (2000, 0)}
                         ).setting == "river"  # a river runs past
    assert wayside_place(spot, geography=world("d", 0), roads=(), hosts={}, positions={"a": (0, 0), "b": (2000, 0)}
                         ).setting == "desert"  # no river makes a desert a river's side
    assert wayside_place(spot, geography=world("s", 9), roads=(), hosts={}, positions={"a": (0, 0), "b": (2000, 0)}
                         ).setting == "coast"
    # A road keeps to easy ground: a valley road between hills is in the hills, a road past a copse is not a forest's.
    valley = SimpleNamespace(**{**vars(world("p", 9)), "grid": ("ppphhhph",) * 8})  # the spot is the p at (6, 0)
    assert wayside_place(spot, geography=valley, roads=(), hosts={}, positions={"a": (0, 0), "b": (2000, 0)}
                         ).setting == "hills"
    copse = SimpleNamespace(**{**vars(world("p", 9)), "grid": ("pppfpppp",) * 2 + ("pppppppp",) * 6})
    assert wayside_place(spot, geography=copse, roads=(), hosts={}, positions={"a": (0, 0), "b": (2000, 0)}
                         ).setting == "plain"
    # A building's way to its own town is no road to stop on.
    assert wayside_place(spot, geography=world("p", 9), roads=(), hosts={"a": "b"},
                         positions={"a": (0, 0), "b": (2000, 0)}) is None
