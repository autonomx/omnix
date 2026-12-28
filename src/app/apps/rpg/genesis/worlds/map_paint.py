"""Painted maps over the drawn ones (docs/rpg/design/maps.md, "Painted maps"; Q-300 to Q-303).

The code draws every map: where the land, roads, places, walls and pieces are, their names, fog and light. In a painted
world (``pictures`` in the world's metadata, looks.md "Painted mode") two kinds of painting may go under the drawing,
each an image target of the world, painted only when the owner asks in the World Forge, never during play:

- **Surfaces** (Q-301): a texture per kind of ground the art pack draws (sea, forest, a town's street, a room's
  planks), from a fixed list. The drawing fills its shapes with the texture, tiled mirror-wise so the seams do not
  show, under its own shading and light.
- **Backdrops** (Q-302): the world map and each region map painted whole, from the drawn map as a guide (an image the
  browser renders from the drawing and uploads). The drawing lays its roads, places and names over it. A backdrop is
  fitted to its map's terrain (``terrain_key``): when the atlas changes the terrain, the backdrop is out of date and
  play draws the land again until it is painted anew.

Play asks ``campaign_images.session_images``, which serves these as ``surface:{style}:{name}`` and
``backdrop:{map_id}:{terrain_key}``. Nothing else is painted (Q-303): buildings, pieces and figures stay drawn.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.persistence.unit_of_work import unit_of_work
from app.prompts import prompt_template
from app.security.tenant_context import current_tenant

from app.apps.rpg.genesis.worlds.campaign_images import picture_mode
from .generation_jobs import canonical_hash
from .lifecycle_service import require_world_writable
from app.apps.rpg.genesis.worlds.world_images import LATEST_ERROR, sync_world_image_jobs, upsert_world_image_targets

_IMAGE_PROMPT_VERSION = "map-paint-v1"
# A surface is painted small and square: it is tiled.
SURFACE_SIZE = 512
# A backdrop's longer side, in pixels; the other follows its map's shape (Flux takes multiples of 16).
BACKDROP_LONG_SIDE = 1024
_BACKDROP_SHORT_MIN = 512
_TOPICS = ("surface", "backdrop")

_SURFACE_PROMPT = prompt_template(
    "rpg.worlds_map_paint.surface", "1",
    "Seamless tileable top-down texture of {surface}, seen from straight above, filling the whole square evenly with "
    "no focal point and flat, even light. {style} No text, borders, frames, vignette, buildings, people, animals or "
    "cast shadows.")
_BACKDROP_PROMPT = prompt_template(
    "rpg.worlds_map_paint.backdrop", "1",
    "Repaint this {level} map of a {genre} world as a painted map seen from straight above. Keep every coastline, "
    "lake, river, forest, hill, mountain and plain exactly where the guide draws it, the same shapes and the same "
    "kinds of land; paint over its flat colours and symbols. {style} No text, labels, names, compass, legend, border, "
    "frame, roads, towns, buildings, icons or markers.")
_STYLE_WORDS = {
    "village": "Hand-painted storybook style, soft natural colour, gentle texture.",
    "cyber": "Gritty neon cyberpunk style, dark surfaces with cool cyan and magenta light.",
}

# The kinds of ground each pack draws, by name: (where it is drawn, what it is in the village pack, in the cyber pack).
# The web's map art names the same (web/src/features/rpg/mapArt/mapPaint.tsx).
SURFACES: dict[str, tuple[str, str, str]] = {
    # The world and region maps.
    "sea": ("terrain", "deep blue sea water with gentle waves", "dark oily harbour water with faint neon reflections"),
    "shore": ("terrain", "pale sandy shore", "grey ash and broken concrete shoreline"),
    "grassland": ("terrain", "green meadow grass", "scrubby grey-green wasteland with cracked asphalt"),
    "desert": ("terrain", "golden desert sand with soft dunes", "rust-red dust flats"),
    "forest": ("terrain", "dense forest canopy seen from above", "overgrown dark vegetation over ruins"),
    "hills": ("terrain", "rolling grassy hills", "terraced slag heaps"),
    "mountain": ("terrain", "grey rocky mountain stone with snow streaks", "jagged dark rock and steel scaffolding"),
    "tundra": ("terrain", "frosted tundra with patchy snow", "frozen concrete and ice"),
    "townland": ("terrain", "cobbled town rooftops and lanes, seen from far above", "dense megacity roofs, seen from far above"),
    "volcanic": ("terrain", "black volcanic rock with glowing cracks", "scorched industrial ground with glowing vents"),
    "swamp": ("terrain", "murky green swamp with reeds", "toxic sludge pools"),
    "lake": ("terrain", "calm lake water", "still black water with neon glints"),
    # A town's map.
    "ground": ("settlement", "short green grass with small wildflowers", "cracked concrete slabs"),
    "plaza": ("settlement", "worn cobblestones", "glossy tiled pavement"),
    # A room's or a site's map.
    "flagstones": ("interior", "large worn flagstones", "cracked ceramic floor tiles"),
    "planks": ("interior", "old wooden floor planks", "riveted metal floor panels"),
    "grass": ("interior", "short trampled grass", "moss and weeds over broken ground"),
    "carpet": ("interior", "a woven red rug", "a stained plush carpet"),
    "polished": ("interior", "polished stone floor", "a lit dance floor of glowing squares"),
    "stone": ("interior", "rough cut stone floor", "cast concrete floor"),
    "yard": ("interior", "packed earth yard", "a bare gravel lot"),
    "wall": ("interior", "rough stone wall top, seen from above", "dark steel wall top, seen from above"),
    "outside": ("interior", "grass and earth", "wet asphalt"),
}


def terrain_key(rows: Sequence[str]) -> str:
    """The fingerprint a backdrop is fitted to: FNV-1a (32 bits) over the terrain rows joined by newlines, as the web
    computes it (``mapPaint.tsx``), so a map whose terrain changed finds no backdrop."""
    value = 0x811C9DC5
    for byte in "\n".join(rows).encode("utf-8"):
        value = ((value ^ byte) * 0x01000193) & 0xFFFFFFFF
    return f"{value:08x}"


def backdrop_size(width: int, height: int) -> tuple[int, int]:
    """A backdrop's size in pixels: its map's shape, the longer side ``BACKDROP_LONG_SIDE``."""
    def short(ratio: float) -> int:
        return max(_BACKDROP_SHORT_MIN, round(BACKDROP_LONG_SIDE * ratio / 16) * 16)

    if width >= height:
        return BACKDROP_LONG_SIDE, short(height / width)
    return short(width / height), BACKDROP_LONG_SIDE


def _style(art_style: str) -> str:
    return art_style if art_style in _STYLE_WORDS else "village"


def surface_targets(art_style: str) -> list[dict[str, Any]]:
    """A target for each kind of ground the world's art pack draws."""
    style = _style(art_style)
    targets = []
    for name, (level, village, cyber) in SURFACES.items():
        surface = cyber if style == "cyber" else village
        key = f"surface:{style}:{name}"
        targets.append({
            "target_id": f"map:{key}", "target_type": "surface", "entity_id": key, "role": "texture",
            "source_content_hash": canonical_hash({"key": key, "surface": surface,
                                                   "image_prompt_version": _IMAGE_PROMPT_VERSION}),
            "suggested_prompt": _SURFACE_PROMPT.format(surface=surface, style=_STYLE_WORDS[style]),
            "metadata": {"topic_id": "surface", "key": key, "level": level, "entity_name": name,
                         "paint_size": [SURFACE_SIZE, SURFACE_SIZE]},
        })
    return targets


def backdrop_targets(art_style: str, maps: Sequence[Mapping[str, Any]], *, genre: str) -> list[dict[str, Any]]:
    """A target for the world map and each region map, fitted to its terrain."""
    style = _style(art_style)
    targets = []
    for row in maps:
        map_id = str(row["map_id"])
        fitted = terrain_key(tuple(row["rows"]))
        key = f"backdrop:{map_id}:{fitted}"
        level = "region" if row.get("level") == "region" else "world"
        targets.append({
            "target_id": f"map:backdrop:{map_id}", "target_type": "backdrop", "entity_id": map_id, "role": "map",
            "source_content_hash": canonical_hash({"key": key, "style": style, "genre": genre,
                                                   "image_prompt_version": _IMAGE_PROMPT_VERSION}),
            "suggested_prompt": _BACKDROP_PROMPT.format(level=level, genre=genre or "fantasy",
                                                        style=_STYLE_WORDS[style]),
            "metadata": {"topic_id": "backdrop", "key": key, "level": level, "entity_name": str(row.get("name") or ""),
                         "map_id": map_id, "terrain_key": fitted,
                         "paint_size": list(backdrop_size(int(row["width"]), int(row["height"])))},
        })
    return targets


def _listed(work: Any, context: Any, world_id: str) -> list[dict[str, Any]]:
    rows = work.connection.execute(
        "SELECT target_id, target_type, entity_id, role, source_content_hash, status, review_state, suggested_prompt, "
        f"active_asset_id, latest_job_id, metadata_jsonb, {LATEST_ERROR} FROM omnix_rpg_world_image_targets WHERE workspace_id = %s "
        "AND world_id = %s AND campaign_id IS NULL AND target_type IN ('surface', 'backdrop') ORDER BY target_id",
        (context.workspace_id, world_id)).fetchall()
    keys = ("target_id", "target_type", "entity_id", "role", "source_content_hash", "status", "review_state",
            "suggested_prompt", "active_asset_id", "latest_job_id", "metadata", "error")
    return [{**dict(zip(keys, row)), "metadata": dict(row[10] or {}), "error": dict(row[11] or {})} for row in rows]


def _retire(work: Any, context: Any, world_id: str, kept: Sequence[str]) -> None:
    """Paint for maps the world no longer has (a region gone, the art style changed) is no longer offered."""
    work.connection.execute(
        "DELETE FROM omnix_rpg_world_image_targets WHERE workspace_id = %s AND world_id = %s AND campaign_id IS NULL "
        "AND target_type IN ('surface', 'backdrop') AND NOT (target_id = ANY(%s))",
        (context.workspace_id, world_id, list(kept)))


def read_map_paint(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """The World Forge's "Painted maps": the world's surfaces and backdrops, brought up to date with its atlas and
    with their jobs, and the images ready, by the key play asks for."""
    from .map_atlas_authoring import world_terrain_maps

    context = current_tenant()
    with unit_of_work(database) as work:
        world = require_world_writable(work, context, world_id)
        work.rollback()
    drawn = world_terrain_maps(world_id, database=database)
    art_style = _style(str(drawn.get("art_style") or ""))
    desired = [*surface_targets(art_style),
               *backdrop_targets(art_style, drawn.get("maps") or (), genre=str(world.get("genre") or ""))]
    with unit_of_work(database) as work:
        require_world_writable(work, context, world_id)
        _retire(work, context, world_id, [str(target["target_id"]) for target in desired])
        upsert_world_image_targets(work, context, world_id, desired)
        sync_world_image_jobs(work, context, world_id)
        targets = _listed(work, context, world_id)
        work.commit()
    images = {str(row["metadata"].get("key")): str(row["active_asset_id"]) for row in targets
              if row["status"] == "ready" and row["review_state"] == "approved" and row["active_asset_id"]}
    waiting = sum(1 for row in targets if row["status"] in ("missing", "stale", "failed"))
    return {"ok": True, "world_id": world_id, "mode": picture_mode(world), "art_style": art_style,
            "targets": targets, "images": dict(sorted(images.items())), "waiting": waiting}


def generate_map_paint(world_id: str, *, target_ids: Sequence[str] = (), guides: Mapping[str, str] | None = None,
                       provider_id: str = "", database: Any | None = None) -> dict[str, Any]:
    """Paint the surfaces and backdrops asked for, or every surface waiting when none is named. A backdrop is painted
    only with its guide: the asset of the drawn map the browser uploaded (``guides`` by target id)."""
    from .world_images import generate_world_images

    current = read_map_paint(world_id, database=database)
    by_id = {str(row["target_id"]): row for row in current["targets"]}
    chosen = list(target_ids) or [target_id for target_id, row in by_id.items()
                                  if row["target_type"] == "surface" and row["status"] in ("missing", "stale", "failed")]
    unguided = sorted(target_id for target_id in chosen
                      if by_id.get(target_id, {}).get("target_type") == "backdrop" and not (guides or {}).get(target_id))
    if unguided:
        raise ValueError("map_backdrop_guide_required:" + ",".join(unguided))
    if not chosen:
        return {"ok": True, "world_id": world_id, "jobs": []}
    references = {target_id: [asset] for target_id, asset in (guides or {}).items() if asset}
    return generate_world_images(world_id, target_ids=chosen, provider_id=provider_id, database=database,
                                 references=references, target_reader=lambda *_args, **_kwargs: current)


__all__ = ["SURFACES", "backdrop_size", "backdrop_targets", "generate_map_paint", "read_map_paint", "surface_targets",
           "terrain_key"]
