"""What a campaign's drawn maps read from its world (docs/rpg/design/maps.md): the stored atlas and the lore.

Read when maps are served, never on the turn: the atlas the world's author adopted (kept in the world's metadata,
``map_atlas_authoring``), else one its latest published revision carries (``canon.atlas``), and the lore of that
revision. A campaign gets its world's atlas as soon as it is adopted. All of it is world text, used as data only.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows
from app.apps.rpg.genesis.worlds.published_finds import without_hidden
from app.apps.rpg.world.map_atlas import AtlasLore
from app.apps.rpg.world.map_drawn import travel_minutes

# A world's atlas and lore, kept a minute per workspace and world: a campaign's maps are read on every map request.
_CACHE: dict[tuple[str, str], tuple[float, tuple[Mapping[str, Any] | None, AtlasLore | None]]] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_SIZE = 64
_CACHE_SECONDS = 60.0
ATLAS_KEY = "map_atlas"  # world metadata: the atlas the world's author adopted (map_atlas_authoring)


def atlas_inputs_from_revision(document: Mapping[str, Any], *,
                               genre: str = "") -> tuple[Mapping[str, Any] | None, AtlasLore]:
    """A published world revision's stored atlas (``canon.atlas``, when it has one) and what its lore says of its
    regions and places: names, summaries, capitals as towns, each place's map level and description, travel times.
    Its regions and places are read as authored or, for a world written as lore, from its entities (``lore_sections``:
    only what anyone may know of them); ``genre`` is the world's own (its art style)."""
    canon = _mapping(document.get("canon"))
    topology = _mapping(document.get("topology"))
    regions = [row for row in lore_rows(canon, "regions") if isinstance(row, Mapping)]
    region_names = {_text(row.get("id")): _text(row.get("name")) for row in regions if _text(row.get("id"))}
    region_text = {_text(row.get("id")): f"{_text(row.get('name'))}. {_text(row.get('summary'))}" for row in regions
                   if _text(row.get("id"))}
    levels: dict[str, str] = {}
    place_text: dict[str, str] = {}
    every = lore_location_rows(canon, topology)
    places = without_hidden(every)  # a hidden place is on no map until it is found (finds-and-old-stories.md, 4.4)
    unknown = {_text(row.get("id")) for row in every} - {_text(row.get("id")) for row in places}
    for row in places:
        if _text(row.get("id")):
            place_text[_text(row["id"])] = ". ".join(filter(None, (_text(row.get("name")), _text(row.get("description")))))
    for row in document.get("blueprint_requirements") or ():
        row = _mapping(row)
        location_id = _text(row.get("location_id"))
        if not location_id or location_id in unknown:
            continue
        if _text(row.get("level")):
            levels.setdefault(location_id, _text(row.get("level")))
        description = _text(_mapping(row.get("metadata")).get("description"))
        if description:
            place_text[location_id] = f"{place_text.get(location_id, '')}. {description}".strip(". ")
    for row in regions:  # a region's capital is a town, whatever else the lore leaves unsaid
        capital = _text(row.get("capital"))
        if capital:
            levels.setdefault(capital, "settlement")
    for row in places:  # a sewer or a ruin its author says it is (enemies.md, 1) is no venue, whatever stands near it
        if _text(row.get("id")) and _text(row.get("site_kind")):
            levels.setdefault(_text(row["id"]), "dungeon")
    minutes = {_text(row.get("id")): parsed for row in topology.get("routes") or () if isinstance(row, Mapping)
               and (parsed := travel_minutes(row.get("travel_time"))) is not None}
    genre = " ".join(filter(None, (_text(genre), _text(canon.get("summary")), " ".join(_text(item) for item in canon.get("themes") or ()),
                                   *(_text(_mapping(row.get("directives")).get("visual_style"))
                                     for row in document.get("blueprint_requirements") or () if isinstance(row, Mapping)))))
    atlas = canon.get("atlas")
    return (atlas if isinstance(atlas, Mapping) and atlas else None), AtlasLore(
        genre=genre[:4000], region_names=region_names, region_text=region_text, place_text=place_text,
        place_levels=levels, route_minutes=minutes, start_location_id=_text(topology.get("starting_location_id")))


def campaign_map_inputs(session: Mapping[str, Any], *, database: Any | None = None) -> tuple[Mapping[str, Any] | None, AtlasLore | None]:
    """The atlas and lore of a campaign's world, from its latest published revision; ``(None, None)`` for a campaign
    with no world (its maps are derived from its own graph)."""
    from app.apps.rpg.foundation.state.sections import WorldSection

    world_id = WorldSection.from_document(session).world_id  # its binding, else its manifest's world
    if not world_id:
        return None, None
    from app.persistence.unit_of_work import unit_of_work
    from app.security.tenant_context import current_tenant

    context = current_tenant()
    key = (str(getattr(context, "workspace_id", "")), world_id)
    with _CACHE_LOCK:
        kept = _CACHE.get(key)
    if kept is not None and time.monotonic() - kept[0] < _CACHE_SECONDS:
        return kept[1]
    with unit_of_work(database) as work:
        row = work.world_scenarios.latest_world_revision(context, world_id)
        world = work.world_scenarios.get_world(context, world_id) if row else None
        work.rollback()
    found: tuple[Mapping[str, Any] | None, AtlasLore | None] = (None, None)
    if row:
        published, lore = atlas_inputs_from_revision(_mapping(_mapping(row).get("document")),
                                                     genre=_text(_mapping(world).get("genre")))
        adopted = _mapping(_mapping(_mapping(world).get("metadata")).get(ATLAS_KEY))
        found = (adopted or published, lore)
    with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic(), found)
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.pop(next(iter(_CACHE)))
    return found


def forget_world_map_inputs(world_id: str) -> None:
    """Drop a world's kept inputs, so its campaigns' maps are drawn from what it holds now (an adopted atlas)."""
    with _CACHE_LOCK:
        for key in [key for key in _CACHE if key[1] == world_id]:
            _CACHE.pop(key, None)


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _text(value: object) -> str:
    return str(value).strip() if isinstance(value, (str, int)) else ""


__all__ = ["ATLAS_KEY", "atlas_inputs_from_revision", "campaign_map_inputs", "forget_world_map_inputs"]
