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


# -- ecology: how common, in what numbers, and doing what (sections 3, 4, 7 and 12) ------------------------------------
ENCOUNTER_WEIGHTS = (1, 3, 6, 10)  # very rare, uncommon, common, very common
DEFAULT_WEIGHT = 6
Group = Literal["solitary", "pair", "pack", "swarm", "band"]
GROUPS: tuple[str, ...] = get_args(Group)
_GROUP_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("swarm", ("swarm", "swarms", "brood", "broods", "horde", "hordes")),
    ("pack", ("pack", "packs")),
    ("band", ("groups", "gang", "gangs", "crew", "crews", "band", "bands")),
    ("pair", ("pair", "pairs", "mated", "mate")),
    ("solitary", ("alone", "solitary", "lone")),
)
Context = Literal["hunting", "defending", "protecting_young", "scavenging", "passing"]
CONTEXTS: tuple[str, ...] = get_args(Context)
PASSING_ODDS = 5  # a seeded 1 in 5 in the wild, for a creature that doesn't ambush
HUNTING_ODDS = 3  # a hunting creature acts first in the first round on a seeded 1 in 3
SCAVENGERS = frozenset({"beast", "vermin"})

# What a creature met costs of the danger budget (section 7): 25 a level, times its rank's cost and its toughness; a
# group's members after the first at half. An encounter fits within the hero's ``danger.high``; at most one rank's
# step over it (1.4 times), the nearest is met when nothing fits (Q-188).
COST_PER_LEVEL = 25
RANK_COST = {"young": 0.6, "normal": 1.0, "elder": 1.4, "alpha": 1.8, "champion": 2.0, "boss": 3.0}
GROUP_COST = 0.5
RANK_STEP = 1.4
SITE_BOSS_ALLOWANCE = 2.5  # a site's boss: 2.5 times the danger budget, checked once raised to boss
TOUGHNESS = (0.5, 2.0)


def weight_of(definition: Mapping[str, Any]) -> int:
    """How common a creature is where it lives (1, 3, 6 or 10); a boss or a master is placed, and has none."""
    weight = definition.get("encounter_weight")
    return int(weight) if isinstance(weight, int) and weight in ENCOUNTER_WEIGHTS else DEFAULT_WEIGHT


def derived_group(definition: Mapping[str, Any]) -> str:
    """A creature's habit of company (section 12) where its world names none: its words first, then its behaviour
    and kind; else solitary."""
    words = _words(definition.get("name"), *_l(definition.get("tags")), *_l(definition.get("traits")))
    found = next((group for group, cues in _GROUP_WORDS if words & set(cues)), "")
    if found:
        return found
    if _s(definition.get("archetype")) == "swarm":
        return "swarm"
    if _s(definition.get("behaviour")) == "calls_allies":
        return "pack"
    if _s(definition.get("behaviour")) == "guards":
        return "solitary"
    return {"beast": "pack", "vermin": "swarm", "humanoid": "band"}.get(_s(definition.get("kind")), "solitary")


def group_of(definition: Mapping[str, Any]) -> str:
    group = _s(definition.get("group"))
    return group if group in GROUPS else derived_group(definition)


def derived_site_kind(*texts: Any) -> str:
    """A site's kind from the words of its theme or name (section 4): the first kind whose words appear, else ""."""
    kinds = derived_habitats(*texts)["site_kinds"]
    return kinds[0] if kinds else ""


def definitions(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in
            _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures")).items()}


def hero_level(simulation: Mapping[str, Any]) -> int:
    return max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))


def danger_high(simulation: Mapping[str, Any], level: int | None = None) -> int:
    """The danger budget of a hero of ``level`` (the hero's, by default): ``rules/budgets``'s ``danger.high``."""
    from app.apps.rpg.rules.budgets import budget

    return budget(simulation, level or hero_level(simulation)).danger.high


def toughness(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> float:
    """A definition's health against the middle of its written level's creature band, between 0.5 and 2."""
    from app.apps.rpg.rules.budgets import budget

    band = budget(simulation, max(1, int(definition.get("level") or 1))).creature.hp
    middle = max(1.0, (band.low + band.high) / 2)
    return max(TOUGHNESS[0], min(TOUGHNESS[1], int(definition.get("hp") or middle) / middle))


def member_cost(simulation: Mapping[str, Any], member: Mapping[str, Any], *, first: bool = True) -> float:
    """What one creature met costs (section 7): 25 a level, times its rank's cost and its definition's toughness;
    after a group's first, half."""
    definition = definitions(simulation).get(_s(member.get("definition_id")), {})
    level = max(1, int(member.get("level") or definition.get("level") or 1))
    rank = _s(member.get("rank")) or "normal"
    cost = COST_PER_LEVEL * level * RANK_COST.get(rank, 1.0) * toughness(simulation, definition)
    return cost if first else cost * GROUP_COST


def encounter_cost(simulation: Mapping[str, Any], members: Iterable[Mapping[str, Any]]) -> float:
    return sum(member_cost(simulation, member, first=index == 0) for index, member in enumerate(members))


def _member(definition_id: str, definition: Mapping[str, Any]) -> dict[str, Any]:
    return {"definition_id": definition_id, "level": max(1, int(definition.get("level") or 1)), "rank": "normal"}


def _cheapest(simulation: Mapping[str, Any], definition_id: str) -> float:
    """The cost of the cheapest composition of a creature: one, as it is written (groups and ranks lower it later)."""
    return member_cost(simulation, _member(definition_id, definitions(simulation).get(definition_id, {})))


def _beside_a_camp(simulation: Mapping[str, Any], location_id: str) -> bool:
    exits = _d(_d(_locations(simulation).get(location_id)).get("exits"))
    return any(site_kind_of(simulation, _s(other)) == "camp" for other in exits.values())


def encounter_context(simulation: Mapping[str, Any], location_id: str, definition: Mapping[str, Any],
                      members: list[Mapping[str, Any]], rng: Any) -> str:
    """What a creature met is doing (section 3), from the place, the creature and its group: defending a lair or a
    post, protecting its young, scavenging by a road or a camp, passing by (a seeded 1 in 5 in the open), else
    hunting."""
    kind = site_kind_of(simulation, location_id)
    if kind == "lair" or _s(definition.get("behaviour")) == "guards":
        return "defending"
    if len(members) > 1 and any(_s(member.get("rank")) == "young" for member in members):
        return "protecting_young"
    if _s(definition.get("kind")) in SCAVENGERS and (terrain_of(simulation, location_id) == "road"
                                                      or _beside_a_camp(simulation, location_id)):
        return "scavenging"
    if not kind and _s(definition.get("behaviour")) != "ambushes" and rng.randint(1, PASSING_ODDS) == 1:
        return "passing"
    return "hunting"


def _living_here(simulation: Mapping[str, Any], location_id: str, among: Iterable[str] | None) -> list[str]:
    """The creatures that may stand in an encounter here (section 3, step 1): those that live here, no unique one; in
    a site, those whose site kinds name it first, and only when there are none, those of the ground around it."""
    rows = definitions(simulation)
    allowed = set(among) if among is not None else None
    living = sorted(key for key, row in rows.items()
                    if (allowed is None or key in allowed) and not is_unique(row) and lives_at(simulation, row, location_id))
    kind = site_kind_of(simulation, location_id)
    if kind:
        of_the_site = [key for key in living if kind in habitats_of(rows[key])[1]]
        return of_the_site or living
    return living


def _weighted(rng: Any, candidates: list[str], rows: Mapping[str, Mapping[str, Any]]) -> str:
    total = sum(weight_of(rows[key]) for key in candidates)
    pick = rng.randint(1, total)
    for key in candidates:
        pick -= weight_of(rows[key])
        if pick <= 0:
            return key
    return candidates[-1]


def compose_encounter(simulation: Mapping[str, Any], *, place: str, purpose: str, seed_key: str, named: str = "",
                      among: Iterable[str] | None = None) -> dict[str, Any] | None:
    """An encounter for a place (section 15): its creatures met and its context, or ``None`` when the place is quiet
    (Q-188). A creature ``named`` that lives here comes first, whatever the budget. Else of those that live here
    (``among`` them, when given), one whose cheapest composition fits the hero's danger budget, drawn by weight;
    else the one least over it, if at most one rank's step over; else none. Seeded by ``seed_key``, named by
    ``purpose`` (AL013)."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    rows = definitions(simulation)
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    rng = rng_for(seed, 0, f"encounter:{purpose}", stable_sub_index(f"{place}|{seed_key}"))
    if named:
        chosen = named if named in rows and lives_at(simulation, rows[named], place) else ""
    else:
        living = _living_here(simulation, place, among)
        budget = danger_high(simulation)
        fitting = [key for key in living if _cheapest(simulation, key) <= budget]
        if fitting:
            chosen = _weighted(rng, fitting, rows)
        else:
            nearest = sorted(living, key=lambda key: (_cheapest(simulation, key), key))
            chosen = nearest[0] if nearest and _cheapest(simulation, nearest[0]) <= budget * RANK_STEP else ""
    if not chosen:
        return None
    members = [_member(chosen, rows[chosen])]
    return {"members": members, "context": encounter_context(simulation, place, rows[chosen], members, rng)}


__all__ = ["ATLAS_SITE_OF", "CONTEXTS", "COST_PER_LEVEL", "DEFAULT_WEIGHT", "ENCOUNTER_WEIGHTS", "GROUPS", "GROUP_COST",
           "HUNTING_ODDS", "RANK_COST", "RANK_STEP", "ROAD_WORDS", "SITE_BOSS_ALLOWANCE", "SITE_KINDS", "TERRAINS",
           "Context", "Group", "SiteKind", "Terrain", "checked_habitats", "compose_encounter", "danger_high",
           "definitions", "derived_group", "derived_site_kind", "encounter_context", "encounter_cost", "group_of",
           "hero_level", "member_cost", "toughness", "weight_of",
           "derived_habitats", "habitats_of", "invented_land", "is_unique", "keeps_to", "lives_at", "lives_in_region",
           "region_land", "region_of_place", "regions_of", "site_kind_of", "site_of", "terrain_of"]
