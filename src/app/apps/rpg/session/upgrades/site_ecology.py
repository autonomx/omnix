"""Version 39 (docs/rpg/design/enemies.md, step 2): how common creatures are, their company, and sites' kinds.

Each creature definition gets an ``encounter_weight`` of 6 (common), the ``group`` its words, behaviour and kind
tell (``rules/ecology.derived_group``; the kind its words name, as a new campaign's launch reads it, since kinds come
at version 40) and no ``companions``. Each site the game master invented gets its ``kind`` from
the words of its theme, else its name (none where no word fits), and its place and rooms the atlas's word for it in
their ground. Rooms already built keep their creature (``creature_id``), met as before; a site is not rebuilt. Only
the campaign's own copy of its world is read.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.creature_kinds import matched_kind
from app.apps.rpg.rules.ecology import ATLAS_SITE_OF, DEFAULT_WEIGHT, derived_group, derived_site_kind
from app.apps.rpg.foundation.state.settlements import LAND


def upgrade_site_ecology(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    creatures = _d(_sections.campaign_mechanics_of(simulation)).get("creatures")
    for row in (creatures.values() if isinstance(creatures, dict) else ()):
        if isinstance(row, dict):
            row.setdefault("encounter_weight", DEFAULT_WEIGHT)
            kind = _s(row.get("kind")) or matched_kind(row.get("name"), _l(row.get("tags")) or _l(row.get("traits")))
            row.setdefault("group", derived_group({**row, "kind": kind}))
            row.setdefault("companions", [])
    layer = _sections.lore_layer_of(simulation)
    entries = layer.get("entries") if isinstance(layer, dict) else None
    locations = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    for entry_id, entry in sorted((entries or {}).items()):
        site = _d(_d(entry).get("play")).get("site")
        if not isinstance(site, dict) or _s(site.get("kind")):
            continue
        kind = derived_site_kind(site.get("theme")) or derived_site_kind(_d(entry).get("name"))
        if not kind:
            continue
        site["kind"] = kind
        for place_id in [entry_id, *(_s(_d(room).get("id")) for room in _l(site.get("rooms")))]:
            land = _d(locations.get(place_id)).get(LAND)
            if isinstance(land, dict) and kind in ATLAS_SITE_OF and not land.get("site"):
                land.update(kind="site", site=ATLAS_SITE_OF[kind])
    return document


__all__ = ["upgrade_site_ecology"]
