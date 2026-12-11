"""Painted maps over the drawn ones (docs/rpg/design/maps.md, "Painted maps"; roadmap §7 Q-300 to Q-303)."""

from __future__ import annotations

import re
from pathlib import Path

from app.apps.rpg.genesis.worlds import campaign_images, map_paint
from app.apps.rpg.genesis.worlds import map_atlas_authoring as authoring
from app.apps.rpg.world.map_atlas_assembler import WORLD_MAP_ID, region_map_id

from .test_world_atlas_authoring import WORLD, _Store

WEB_PAINT = Path(__file__).resolve().parents[3].parent / "web/src/features/rpg/mapArt/mapPaint.tsx"


def test_the_terrain_key_is_fnv1a_over_the_rows() -> None:
    # Reference values of FNV-1a (32 bits): the empty input is its offset basis, "a" its published value.
    assert map_paint.terrain_key(()) == "811c9dc5"
    assert map_paint.terrain_key(("a",)) == "e40c292c"
    assert map_paint.terrain_key(("ab", "c")) != map_paint.terrain_key(("a", "bc"))  # rows are kept apart


def test_a_backdrop_keeps_its_maps_shape_within_the_painters_reach() -> None:
    assert map_paint.backdrop_size(2000, 1000) == (1024, 512)
    assert map_paint.backdrop_size(1000, 1500) == (688, 1024)
    assert map_paint.backdrop_size(5000, 500) == (1024, 512)  # never thinner than 512
    width, height = map_paint.backdrop_size(1600, 1200)
    assert width * height <= 1_048_576 and width % 16 == 0 and height % 16 == 0


def test_every_surface_is_one_the_web_fills_and_each_style_has_its_own() -> None:
    names = re.findall(r"^\s+(?:'(\w+)'|(\w+)): '(?:terrain|settlement|interior)'", WEB_PAINT.read_text(encoding="utf-8"),
                       re.MULTILINE)
    assert sorted(a or b for a, b in names) == sorted(map_paint.SURFACES)
    village, cyber = map_paint.surface_targets("village"), map_paint.surface_targets("cyber")
    assert [row["metadata"]["key"] for row in village][:2] == ["surface:village:sea", "surface:village:shore"]
    assert all(row["metadata"]["paint_size"] == [512, 512] and "tileable" in row["suggested_prompt"] for row in village)
    assert {row["source_content_hash"] for row in village}.isdisjoint(row["source_content_hash"] for row in cyber)
    assert map_paint.surface_targets("oils")[0]["metadata"]["key"] == "surface:village:sea"


def test_a_backdrop_is_fitted_to_its_terrain() -> None:
    maps = [{"map_id": WORLD_MAP_ID, "level": "world", "name": "World", "rows": ("~~", "~g"), "width": 2000,
             "height": 1000}]
    [target] = map_paint.backdrop_targets("village", maps, genre="high fantasy")
    fitted = map_paint.terrain_key(("~~", "~g"))
    assert target["target_id"] == f"map:backdrop:{WORLD_MAP_ID}"
    assert target["metadata"]["key"] == f"backdrop:{WORLD_MAP_ID}:{fitted}"
    assert target["metadata"]["paint_size"] == [1024, 512] and "high fantasy" in target["suggested_prompt"]
    # Other terrain is another backdrop: the old one is out of date.
    [moved] = map_paint.backdrop_targets("village", [{**maps[0], "rows": ("~g", "~g")}], genre="high fantasy")
    assert moved["target_id"] == target["target_id"]
    assert moved["source_content_hash"] != target["source_content_hash"]


def test_the_world_and_region_maps_are_offered_as_the_campaigns_draw_them(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    drawn = authoring.world_terrain_maps(WORLD)
    ids = [row["map_id"] for row in drawn["maps"]]
    assert drawn["art_style"] == "village" and ids[0] == WORLD_MAP_ID and region_map_id("region:cloudspine") in ids
    world = authoring.world_atlas_preview(WORLD, WORLD_MAP_ID, which="adopted")
    assert world is not None and world.terrain is not None
    assert drawn["maps"][0]["rows"] == world.terrain.rows and drawn["maps"][0]["width"] == world.bounds.width


def test_play_finds_map_paint_by_the_key_it_was_made_under() -> None:
    surface = {"campaign_id": None, "entity_id": "surface:village:sea",
               "metadata": {"topic_id": "surface", "key": "surface:village:sea"}}
    backdrop = {"campaign_id": None, "entity_id": WORLD_MAP_ID,
                "metadata": {"topic_id": "backdrop", "key": f"backdrop:{WORLD_MAP_ID}:811c9dc5"}}
    assert campaign_images._image_key(surface) == "surface:village:sea"
    assert campaign_images._image_key(backdrop) == f"backdrop:{WORLD_MAP_ID}:811c9dc5"
