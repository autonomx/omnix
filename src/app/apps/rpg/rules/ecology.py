"""Where creatures live (docs/rpg/design/enemies.md, sections 1 and 2). Pure: no state change of its own.

The land a place is (``terrain_of``) is read from the world model's place: its author's ``habitat_terrain``, a road's
name, its atlas ``setting``, its region's atlas terrain (``land``, ``world/map_atlas.place_fields``). A site's kind
(``site_kind_of``) is its author's, its explored site's own, or its atlas ``site``; a site's room is read through its
site. A creature definition names its ``habitats`` (terrains and site kinds, two closed lists) and may name the
``regions`` it keeps to; ``lives_at`` answers whether it lives at a place, and every rule that chooses a creature
asks it. A creature whose habitats name nothing lives anywhere wild, as every creature did before habitats.

The words matched (a definition's habitats derived from its name and traits, a region's jungle) are generic, never a
world's own (AL021).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Literal, get_args

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

Terrain = Literal["road", "fields", "forest", "jungle", "hills", "mountain", "snow", "volcanic", "swamp", "desert",
                  "coast", "water", "underground", "ruin"]
SiteKind = Literal["cave", "mine", "crypt", "ruin", "camp", "lair", "tower", "cellar", "sewer", "grove"]
TERRAINS: tuple[str, ...] = get_args(Terrain)
SITE_KINDS: tuple[str, ...] = get_args(SiteKind)

# The atlas's place settings and region terrains (``world/map_atlas.PLACE_SETTINGS``, ``REGION_TERRAINS``) as habitat
# terrains. ``plain`` is the atlas's setting for a place its lore says nothing of, so it yields to its region's terrain
# (a plain in the tundra is snow): it is not in the first table.
_SETTING_TERRAIN = {"coast": "coast", "river": "water", "lake": "water", "hills": "hills", "mountain": "mountain",
                    "forest": "forest", "swamp": "swamp", "desert": "desert"}
_REGION_TERRAIN = {"temperate": "fields", "forest": "forest", "mountain": "mountain", "desert": "desert",
                   "volcanic": "volcanic", "swamp": "swamp", "tundra": "snow", "coast": "coast", "urban": "ruin"}
_JUNGLE_WORDS = ("jungle", "rainforest")
ROAD_WORDS = ("road", "track", "trail", "highway")
# The atlas's site words (``world/map_atlas.SITE_KINDS``) that are site kinds; the others (landmark, pass, port, lake,
# shrine, forest) are outdoors.
_ATLAS_SITE_KIND = {"ruin": "ruin", "cave": "cave", "grove": "grove", "tower": "tower", "camp": "camp", "mine": "mine",
                    "dungeon": "crypt"}
# A site kind as the atlas words it, for an invented site's ``land.site``: what foraging reads (needs.md).
ATLAS_SITE_OF = {"cave": "cave", "mine": "mine", "crypt": "dungeon", "ruin": "ruin", "camp": "camp", "lair": "cave",
                 "tower": "tower", "grove": "grove"}

# A creature's habitats from the words of its name, traits and lore, where its world names none (section 2).
_TERRAIN_WORDS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("road", "roads", "highway", "highways", "caravan", "caravans", "wayfarer", "wayfarers"), ("road",)),
    (("brush", "brushland", "scrub", "scrubland"), ("fields", "forest")),
    (("field", "fields", "meadow", "meadows", "plain", "plains", "farm", "farms", "farmland", "grassland",
      "grasslands", "pasture", "pastures", "prairie"), ("fields",)),
    (("forest", "forests", "wood", "woods", "woodland", "woodlands", "thicket", "thickets", "pine", "pines",
      "timber", "trees"), ("forest",)),
    (("jungle", "jungles", "rainforest"), ("jungle",)),
    (("hill", "hills", "moor", "moors", "moorland", "highland", "highlands", "downs", "ridge", "ridges"), ("hills",)),
    (("mountain", "mountains", "peak", "peaks", "cliff", "cliffs", "crag", "crags", "alpine", "summit"), ("mountain",)),
    (("snow", "snows", "frost", "frozen", "ice", "icy", "glacier", "glaciers", "tundra", "winter", "rime", "sleet"),
     ("snow", "mountain")),
    (("volcano", "volcanoes", "volcanic", "lava", "magma", "cinder", "cinders", "caldera"), ("volcanic",)),
    (("swamp", "swamps", "marsh", "marshes", "bog", "bogs", "fen", "fens", "mire", "mires", "bayou", "wetland",
      "wetlands"), ("swamp",)),
    (("desert", "deserts", "dune", "dunes", "sand", "sands", "wasteland", "wastes"), ("desert",)),
    (("coast", "coasts", "shore", "shores", "beach", "beaches", "sea", "seas", "tide", "tides", "cove", "coves",
      "surf"), ("coast",)),
    (("river", "rivers", "lake", "lakes", "stream", "streams", "pond", "ponds", "waters"), ("water",)),
    (("underground", "tunnel", "tunnels", "underdark", "subterranean", "depths"), ("underground",)),
    (("ruin", "ruins", "rubble", "derelict"), ("ruin",)),
)
_SITE_WORDS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("cave", "caves", "cavern", "caverns", "grotto", "grottoes"), ("cave",)),
    (("mine", "mines", "quarry", "quarries", "shaft", "shafts"), ("mine",)),
    (("crypt", "crypts", "tomb", "tombs", "grave", "graves", "graveyard", "graveyards", "barrow", "barrows",
      "catacomb", "catacombs", "ossuary", "mausoleum"), ("crypt",)),
    (("ruin", "ruins"), ("ruin",)),
    (("camp", "camps", "encampment", "hideout", "hideouts"), ("camp",)),
    (("lair", "lairs", "den", "dens", "nest", "nests", "roost", "roosts"), ("lair",)),
    (("tower", "towers", "spire", "spires"), ("tower",)),
    (("cellar", "cellars", "storeroom", "storerooms", "larder", "basement", "basements"), ("cellar",)),
    (("sewer", "sewers", "drain", "drains", "culvert", "culverts"), ("sewer",)),
    (("grove", "groves", "glade", "glades"), ("grove",)),
)

# How a refusal names where a creature keeps to (section 2): "It keeps to the forest and the fields."
_TERRAIN_SAID = {"road": "the roads", "fields": "the fields", "forest": "the forest", "jungle": "the jungle",
                 "hills": "the hills", "mountain": "the mountains", "snow": "the snows", "volcanic": "the burning lands",
                 "swamp": "the swamps", "desert": "the desert", "coast": "the coast", "water": "the waters",
                 "underground": "the underground", "ruin": "the ruins"}
_SITE_SAID = {"cave": "caves", "mine": "mines", "crypt": "crypts", "ruin": "ruins", "camp": "camps", "lair": "lairs",
              "tower": "towers", "cellar": "cellars", "sewer": "sewers", "grove": "groves"}


def _words(*texts: Any) -> set[str]:
    return set(re.findall(r"[a-z]+", " ".join(_s(text) for text in texts).casefold()))


def derived_habitats(*texts: Any) -> dict[str, list[str]]:
    """A creature's habitats from the words of ``texts`` (its name, traits, a free-text habitat): the terrains and
    site kinds whose words appear, in the lists' order; empty lists where no word fits."""
    words = _words(*(part for text in texts for part in (_l(text) if isinstance(text, (list, tuple)) else [text])))
    terrains = {terrain for cues, found in _TERRAIN_WORDS if words & set(cues) for terrain in found}
    kinds = {kind for cues, found in _SITE_WORDS if words & set(cues) for kind in found}
    return {"terrains": [terrain for terrain in TERRAINS if terrain in terrains],
            "site_kinds": [kind for kind in SITE_KINDS if kind in kinds]}


def checked_habitats(value: Any) -> dict[str, list[str]]:
    """A definition's stored ``habitats``, keeping only words of the closed lists."""
    value = _d(value)
    return {"terrains": [terrain for terrain in TERRAINS if terrain in {_s(row) for row in _l(value.get("terrains"))}],
            "site_kinds": [kind for kind in SITE_KINDS if kind in {_s(row) for row in _l(value.get("site_kinds"))}]}


def habitats_of(definition: Mapping[str, Any]) -> tuple[frozenset[str], frozenset[str]]:
    """A definition's terrains and site kinds (both empty when it names none)."""
    habitats = _d(definition.get("habitats"))
    return (frozenset(_s(row) for row in _l(habitats.get("terrains")) if _s(row) in TERRAINS),
            frozenset(_s(row) for row in _l(habitats.get("site_kinds")) if _s(row) in SITE_KINDS))


def regions_of(definition: Mapping[str, Any]) -> frozenset[str]:
    """The regions a definition keeps to (empty: any)."""
    return frozenset(_s(row) for row in _l(definition.get("regions")) if _s(row))


def is_unique(definition: Mapping[str, Any]) -> bool:
    """A creature that never stands for a rank, joins no group and is never drawn at random (section 8): a unique
    threat (``pressures._UNIQUE``), a boss, or one marked ``unique``."""
    from app.apps.rpg.rules.pressures import _UNIQUE

    return (definition.get("unique") is True or definition.get("boss") is True
            or _s(definition.get("threat")).casefold() in _UNIQUE)


# -- the land ---------------------------------------------------------------------------------------------------------
def _locations(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("locations"))


def _land(place: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.survival import land_of

    return land_of(place)


def region_land(simulation: Mapping[str, Any], region_id: str) -> str:
    """A region's atlas terrain, from the first of its places (by id) that keeps its ground: what a place without its
    own ``land`` (an older invention) reads."""
    for _place_id, row in sorted(_locations(simulation).items()):
        if region_id and _s(_d(row).get("region_id")) == region_id and _s(_land(_d(row)).get("terrain")):
            return _s(_land(_d(row)).get("terrain"))
    return ""


def site_of(simulation: Mapping[str, Any], location_id: str) -> str:
    """The site a place is a room of, else the place itself."""
    return _s(_d(_locations(simulation).get(location_id)).get("site_id")) or location_id


def terrain_of(simulation: Mapping[str, Any], location_id: str) -> str:
    """The habitat terrain of a place (section 1), "" for a settlement. A site's room is its site's ground."""
    place = _d(_locations(simulation).get(site_of(simulation, location_id)))
    if not place:
        return ""
    authored = _s(place.get("habitat_terrain"))
    if authored in TERRAINS:
        return authored
    land = _land(place)
    if _s(land.get("settlement")):
        return ""
    if _s(land.get("site")) not in _ATLAS_SITE_KIND and _words(place.get("name")) & set(ROAD_WORDS):
        return "road"
    setting = _s(land.get("setting"))
    if setting in _SETTING_TERRAIN:
        return _SETTING_TERRAIN[setting]
    region_terrain = _s(land.get("terrain")) or region_land(simulation, _s(place.get("region_id")))
    if region_terrain == "forest" and _words(place.get("region_name")) & set(_JUNGLE_WORDS):
        return "jungle"
    return _REGION_TERRAIN.get(region_terrain, "fields")


def site_kind_of(simulation: Mapping[str, Any], location_id: str) -> str:
    """The kind of site a place is (section 4), "" when it is outdoors: its author's ``site_kind``, its explored
    site's own kind, else its atlas ``site``. A room is read through its site."""
    site_id = site_of(simulation, location_id)
    place = _d(_locations(simulation).get(site_id))
    authored = _s(place.get("site_kind"))
    if authored in SITE_KINDS:
        return authored
    explored = _s(_d(_d(_d(_d(_d(_sections.lore_layer_of(simulation)).get("entries")).get(site_id)).get("play"))
                     .get("site")).get("kind"))
    if explored in SITE_KINDS:
        return explored
    return _ATLAS_SITE_KIND.get(_s(_land(place).get("site")), "")


def region_of_place(simulation: Mapping[str, Any], location_id: str) -> str:
    return _s(_d(_locations(simulation).get(location_id)).get("region_id"))


def lives_at(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str) -> bool:
    """Whether a creature lives at a place (section 2): in its regions, if it names any; outdoors where its terrains
    include the place's; in a site where its site kinds include the site's, or its terrains the ground around it. One
    whose habitats name nothing lives anywhere (in its regions)."""
    regions = regions_of(definition)
    if regions and region_of_place(simulation, location_id) not in regions:
        return False
    terrains, kinds = habitats_of(definition)
    if not terrains and not kinds:
        return True
    kind = site_kind_of(simulation, location_id)
    if kind and kind in kinds:
        return True
    return terrain_of(simulation, location_id) in terrains


def lives_in_region(simulation: Mapping[str, Any], definition: Mapping[str, Any], region_id: str) -> bool:
    """Whether a creature lives somewhere in a region: at one of its places (hidden ones too, and the rooms of its
    sites)."""
    return any(_s(_d(row).get("region_id")) == region_id and lives_at(simulation, definition, place_id)
               for place_id, row in sorted(_locations(simulation).items()))


def _said(names: Iterable[str]) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def keeps_to(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> str:
    """Where a creature keeps to, in the game's words ("the forest and the fields", "caves"); "" when it lives
    anywhere."""
    regions = regions_of(definition)
    terrains, kinds = habitats_of(definition)
    where = [_TERRAIN_SAID[terrain] for terrain in TERRAINS if terrain in terrains]
    where += [_SITE_SAID[kind] for kind in SITE_KINDS if kind in kinds]
    if where:
        return _said(where)
    names = sorted({_s(_d(row).get("region_name")) for row in _locations(simulation).values()
                    if _s(_d(row).get("region_id")) in regions and _s(_d(row).get("region_name"))})
    return _said(names) if names else ""


def invented_land(simulation: Mapping[str, Any], region_id: str, from_place: str, site_kind: str = "") -> dict[str, str]:
    """The ground of a place the game master invents (section 1): its region's terrain, the setting of the place its
    first road leads from, and for a site the atlas's word for its kind (foraging reads atlas words only)."""
    source = _land(_d(_locations(simulation).get(from_place)))
    land = {"kind": "site" if site_kind else "",
            "site": ATLAS_SITE_OF.get(site_kind, ""),
            "setting": _s(source.get("setting")),
            "terrain": region_land(simulation, region_id) or _s(source.get("terrain"))}
    return {key: value for key, value in land.items() if value}


__all__ = ["ATLAS_SITE_OF", "ROAD_WORDS", "SITE_KINDS", "TERRAINS", "SiteKind", "Terrain", "checked_habitats",
           "derived_habitats", "habitats_of", "invented_land", "is_unique", "keeps_to", "lives_at", "lives_in_region",
           "region_land", "region_of_place", "regions_of", "site_kind_of", "site_of", "terrain_of"]
