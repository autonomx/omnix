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
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal, get_args

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import places_of as _locations
from app.apps.rpg.foundation.state.reads import hero_level
from app.apps.rpg.foundation.state.settlements import land_of
from app.apps.rpg.rules import ranks
from app.apps.rpg.rules.budgets import MAX_LEVEL, budget
from app.apps.rpg.rules.creature_kinds import kind_of, levels_of, usual_habitats
from app.apps.rpg.rules.environment.calendar import season_label
from app.apps.rpg.rules.ranks import LOWERED, RANKS, rank_levels
from app.apps.rpg.rules.routines import hero_location, is_wild, visited
from app.apps.rpg.rules.unfound import comes_out_at, hidden_places, still_hidden, with_unfound
from app.apps.rpg.rules.weather import environment, season_and_daylight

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
    from app.apps.rpg.rules.pressures import UNIQUE

    return (definition.get("unique") is True or definition.get("boss") is True
            or _s(definition.get("threat")).casefold() in UNIQUE)


def region_land(simulation: Mapping[str, Any], region_id: str) -> str:
    """A region's atlas terrain, from the first of its places (by id) that keeps its ground: what a place without its
    own ``land`` (an older invention) reads."""
    for _place_id, row in sorted(_locations(simulation).items()):
        if region_id and _s(_d(row).get("region_id")) == region_id and _s(land_of(_d(row)).get("terrain")):
            return _s(land_of(_d(row)).get("terrain"))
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
    land = land_of(place)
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
    return _ATLAS_SITE_KIND.get(_s(land_of(place).get("site")), "")


def region_of_place(simulation: Mapping[str, Any], location_id: str) -> str:
    return _s(_d(_locations(simulation).get(location_id)).get("region_id"))


ACTIVE_AT = ("day", "night")


def active_of(definition: Mapping[str, Any]) -> tuple[frozenset[str], frozenset[str]]:
    """A definition's ``active_seasons`` and ``active_at`` (day, night) (weather-and-seasons.md, 2.10); empty: always."""
    return (frozenset(_s(row) for row in _l(definition.get("active_seasons")) if _s(row) in SEASON_ORDER),
            frozenset(_s(row) for row in _l(definition.get("active_at")) if _s(row) in ACTIVE_AT))


def is_active(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str,
              minute: int | None = None) -> bool:
    """Whether a creature is out at a place at ``minute`` (the clock's when None): in one of its ``active_seasons``
    and at its ``active_at`` hours (dusk counts as both day and night). An eligibility filter only (2.10): it moves
    no creature. With neither named, always."""
    seasons, hours = active_of(definition)
    if not seasons and not hours:
        return True

    season, daylight = season_and_daylight(simulation, location_id, minute)
    if seasons and season not in seasons:
        return False
    return not hours or daylight == "dusk" or daylight in hours


def lives_at(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str, *,
             anytime: bool = False) -> bool:
    """Whether a creature lives at a place (section 2) and is out there now (2.10): in its regions, if it names any;
    outdoors where its terrains include the place's; in a site where its site kinds include the site's (a ruin site
    too where its terrains name the ruins), or its terrains the ground around it. One whose habitats name nothing
    lives anywhere (in its regions). One that moves with the year has its grounds of today
    (docs/rpg/design/living-nature.md, 3). ``anytime``: whether it lives there in any season, whatever the hour."""
    from app.apps.rpg.rules.nature import ranges

    if anytime:
        return ranges.lives_ever(simulation, definition, location_id)
    return is_active(simulation, definition, location_id) and ranges.lives_today(simulation, definition, location_id)


def lives_in_region(simulation: Mapping[str, Any], definition: Mapping[str, Any], region_id: str) -> bool:
    """Whether a creature lives somewhere in a region in some season: at one of its places (hidden ones too, and the
    rooms of its sites)."""
    return any(_s(_d(row).get("region_id")) == region_id and lives_at(simulation, definition, place_id, anytime=True)
               for place_id, row in sorted(_locations(simulation).items()))


def _said(names: Iterable[str]) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def keeps_to(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> str:
    """Where a creature keeps to now, in the game's words ("the forest and the fields", "caves"); "" when it lives
    anywhere."""
    from app.apps.rpg.rules.nature.ranges import today

    return _grounds_said(simulation, today(simulation, definition))


def _grounds_said(simulation: Mapping[str, Any], grounds: Iterable[Any]) -> str:
    grounds = list(grounds)
    regions, terrains, kinds = (set().union(*(getattr(one, key) for one in grounds))
                                for key in ("regions", "terrains", "kinds"))
    where = [_TERRAIN_SAID[terrain] for terrain in TERRAINS if terrain in terrains]
    where += [_SITE_SAID[kind] for kind in SITE_KINDS if kind in kinds and _SITE_SAID[kind] not in
              {said.removeprefix("the ") for said in where}]  # the ruins, as ground and as a site, said once
    if where:
        return _said(where)
    names = sorted({_s(_d(row).get("region_name")) for row in _locations(simulation).values()
                    if _s(_d(row).get("region_id")) in regions and _s(_d(row).get("region_name"))})
    return _said(names) if names else ""


def _regions_said(simulation: Mapping[str, Any], regions: Iterable[str]) -> str:
    """The names of the regions among these where the hero knows a place."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    known, among = {*visited(simulation), *known_entries(simulation)}, set(regions)
    names = sorted({_s(_d(row).get("region_name")) for place, row in _locations(simulation).items()
                    if place in known and _s(_d(row).get("region_id")) in among and _s(_d(row).get("region_name"))})
    return _said(names) if names else ""


def toward(simulation: Mapping[str, Any], old: Any, new: Any) -> str:
    """Where a creature goes when it leaves its ``old`` grounds for its ``new``, as the hero could say it: the land,
    where that changes, else the regions they know a place of; "" when they couldn't."""
    if (old.terrains, old.kinds) != (new.terrains, new.kinds):
        said = _grounds_said(simulation, [replace(new, regions=frozenset())])
        if said:
            return said
    return _regions_said(simulation, new.regions - old.regions)


def other_seasons(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Where a creature goes in the seasons it isn't in its grounds of today: ("in winter", "the fields") for each of
    its other grounds that can be said, in the year's order; no more than one of them names over three seasons."""
    from app.apps.rpg.rules.nature import ranges

    now, calendar = ranges.today(simulation, definition), dict(_d(environment(simulation).get("calendar")))
    seasons: dict[Any, list[str]] = {}
    for season, grounds in ranges.of_the_year(simulation, definition).items():
        if grounds not in now:
            seasons.setdefault(grounds, []).append(season_label(season, calendar).lower())
    said = [("the rest of the year" if len(names) > 3 else f"in {_said(names)}", toward(simulation, now[-1], grounds))
            for grounds, names in seasons.items()]
    return [(when, where) for when, where in said if where]


def year_said(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> str:
    """A creature's grounds through the year ("The forest now; in winter, the fields"); "" for one that stays where it
    is, or whose moves can't be said."""
    from app.apps.rpg.rules.nature.ranges import moves

    now, later = keeps_to(simulation, definition), []
    if now and moves(simulation, definition):
        later = [f"{when}, {where}" for when, where in other_seasons(simulation, definition)]
    return "; ".join([f"{now[0].upper()}{now[1:]} now", *later]) if later else ""


MAX_KNOWN_GROUNDS = 2


def known_grounds(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> list[str]:
    """The places other than this one that the hero knows, where no one lives and the creature does today."""
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.nature.ranges import lives_today

    been, here = set(visited(simulation)), hero_location(simulation)
    roads = ({_s(_d(road).get("from")), _s(_d(road).get("to"))} for road in _l(_d(_sections.world_model_of(simulation)).get("routes")))
    # A road's other end is named to who stands at this one: the hunt's own ground, a card away, was never told.
    known = {*been, *known_entries(simulation), *(end for ends in roads if ends & {*been, here} for end in ends)}
    return [place for place, row in sorted(_locations(simulation).items())
            if place in known and place != here and _s(_d(row).get("name")) and is_wild(simulation, place)
            and lives_today(simulation, definition, place, known=True) and not still_hidden(simulation, place)]


def comes_out_near(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> list[str]:
    """Where a creature is seen that lives only where nobody has found yet: the places such a hidden place's roads come
    out at, this one first; [] when it lives anywhere open too. A bounty sent the hero to the rooms of a ruin that was
    still hidden, and no road went there (the Hollowmere playthrough)."""
    world = _d(_sections.world_model_of(simulation))
    seen = {**simulation, "world_model": with_unfound(world)}
    homes = {_s(_d(row).get("site_id")) or place if still_hidden(simulation, place) else place
             for place, row in _locations(seen).items()
             if is_wild(seen, place) and lives_at(seen, definition, place, anytime=True)}
    if any(not still_hidden(simulation, place) for place in homes):
        return []
    ends = {end for place in hidden_places(world) if place in homes for end in comes_out_at(simulation, place)
            if end in _locations(simulation) and not still_hidden(simulation, end)}
    return sorted(ends, key=lambda place: (place != hero_location(simulation), place))


def whereabouts(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> str:
    """Where to look for a creature that is not here, as one sentence: what it keeps to, and up to
    ``MAX_KNOWN_GROUNDS`` places the hero knows, where no one lives and it does; "" when it lives anywhere. Of a
    creature they have met, where it goes in the other seasons too (living-nature.md, 3.5); of one a quest wants
    beaten that lives only where nobody has found, where to search for the way in (finds-and-old-stories.md, 4.4)."""
    if definition.get("bred") is True:  # living-nature.md, 9
        return "It is bred and sold, and none of its kind runs wild."
    where = keeps_to(simulation, definition)
    if not where:
        return ""
    grounds = [_s(_d(_locations(simulation)[place]).get("name")) for place in known_grounds(simulation, definition)]
    met = _s(definition.get("definition_id")) in _d(_d(_sections.ecology_of(simulation)).get("bestiary"))
    year = "".join(f"; {when}, to {there}" for when, there in other_seasons(simulation, definition)) if met else ""
    if grounds:
        return f"It keeps to {where}{year}; you know of {_said(grounds[:MAX_KNOWN_GROUNDS])}."
    return f"It keeps to {where}{year}." + _way_in(simulation, definition)


def _way_in(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> str:
    """Where a search may find the way to a wanted creature's hidden ground. Told only while a quest wants it beaten:
    a hunt for the fun of it gives no secret of the land away."""
    from app.apps.rpg.rules.combat.meetings import still_wanted

    if not still_wanted(simulation, _s(definition.get("definition_id"))):
        return ""
    near = comes_out_near(simulation, definition)[:MAX_KNOWN_GROUNDS]
    if not near:
        return ""
    where = "here" if near[0] == hero_location(simulation) else _said(
        [_s(_d(_locations(simulation)[place]).get("name")) for place in near])
    return f" No one has found where it hides, but it is seen near {where}: a search there may find the way in."


def invented_land(simulation: Mapping[str, Any], region_id: str, from_place: str, site_kind: str = "") -> dict[str, str]:
    """The ground of a place the game master invents (section 1): its region's terrain, the setting of the place its
    first road leads from, and for a site the atlas's word for its kind (foraging reads atlas words only)."""
    source = land_of(_d(_locations(simulation).get(from_place)))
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
POWERS_COST = 1.25  # of a creature with a power (powers.md, 7): a guess to begin from, measured by its section 14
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


def danger_high(simulation: Mapping[str, Any], level: int | None = None) -> int:
    """The danger budget of a hero of ``level`` (the hero's, by default): ``rules/budgets``'s ``danger.high``."""
    return budget(simulation, level or hero_level(simulation)).danger.high


def toughness(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> float:
    """A definition's health against the middle of its written level's creature band, between 0.5 and 2."""
    band = budget(simulation, max(1, int(definition.get("level") or 1))).creature.hp
    middle = max(1.0, (band.low + band.high) / 2)
    return max(TOUGHNESS[0], min(TOUGHNESS[1], int(definition.get("hp") or middle) / middle))


def member_cost(simulation: Mapping[str, Any], member: Mapping[str, Any], *, first: bool = True) -> float:
    """What one creature met costs (section 7): 25 a level, times its rank's cost and its definition's toughness;
    after a group's first, half. One with a power, or marked as having one, costs a quarter more (powers.md, 7)."""
    definition = definitions(simulation).get(_s(member.get("definition_id")), {})
    level = max(1, int(member.get("level") or definition.get("level") or 1))
    rank = _s(member.get("rank")) or "normal"
    cost = COST_PER_LEVEL * level * RANK_COST.get(rank, 1.0) * toughness(simulation, definition)
    if has_powers(definition) and member.get("no_powers") is not True:
        cost *= POWERS_COST
    return cost if first else cost * GROUP_COST


def has_powers(row: Mapping[str, Any]) -> bool:
    return bool(_l(row.get("powers")) or _s(row.get("power_user")))


def encounter_cost(simulation: Mapping[str, Any], members: Iterable[Mapping[str, Any]]) -> float:
    return sum(member_cost(simulation, member, first=index == 0) for index, member in enumerate(members))


# -- levels (section 7) --------------------------------------------------------------------------------------------
FIRST_BAND = (1, 3)  # the regions nearest the opening that have wild places
BAND_STEP = 2  # each further step of regions, higher at both ends


def derived_bands(world_model: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    """Each region's danger band (section 7), derived once from the world model's roads, hidden places included:
    the regions nearest the opening that have wild places are 1 to 3, each further step of regions 2 higher at both
    ends, within the world's levels. A region no road reaches has none."""
    locations = _d(world_model.get("locations"))
    region = {str(key): _s(_d(row).get("region_id")) for key, row in locations.items()}
    homes = {_s(_d(person).get("location_id")) for person in _d(world_model.get("npcs")).values()
             if not _d(person).get("stranger") and _d(person).get("roams") is not True}
    wild = {region[key] for key, row in locations.items() if region[key] and key not in homes
            and not _s(_d(_d(row).get("land")).get("settlement")) and not _d(row).get("site_id")}
    neighbours: dict[str, set[str]] = {}
    for route in map(_d, _l(world_model.get("routes"))):
        one = region.get(_s(route.get("from") or route.get("from_id")), "")
        two = region.get(_s(route.get("to") or route.get("to_id")), "")
        if one and two and one != two:
            neighbours.setdefault(one, set()).add(two)
            neighbours.setdefault(two, set()).add(one)
    start = region.get(_s(world_model.get("start_location_id")), "")
    if not start:
        return {}
    distance, frontier = {start: 0}, [start]
    while frontier:
        nearer = []
        for here in sorted(frontier):
            for there in sorted(neighbours.get(here, ())):
                if there not in distance:
                    distance[there] = distance[here] + 1
                    nearer.append(there)
        frontier = nearer
    first = min((step for key, step in distance.items() if key in wild), default=0)
    return {key: {"low": min(MAX_LEVEL, FIRST_BAND[0] + BAND_STEP * max(0, step - first)),
                  "high": min(MAX_LEVEL, FIRST_BAND[1] + BAND_STEP * max(0, step - first))}
            for key, step in sorted(distance.items())}


def with_bands(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world model's ``region_play`` with a derived danger band for each region its author gave none (section 7),
    derived once and stored."""
    rows = {str(key): dict(_d(row)) for key, row in _d(world_model.get("region_play")).items()}
    for region, band in derived_bands(world_model).items():
        if not _d(rows.get(region)).get("danger"):
            rows[region] = {**_d(rows.get(region)), "danger": band}
    return dict(sorted(rows.items()))


def kind_habitats(simulation: Mapping[str, Any]) -> dict[str, dict[str, list[str]]]:
    """The habitats to store (sections 6 and 16): for a definition that names none, its kind's usual ones with the
    terrains of the regions the world itself places it in (those it keeps to, and those its pressures send it into);
    for one that names some and lives nowhere in such a region, its own with that region's terrains. Either way a
    creature a world already puts somewhere still lives there. Definitions left as they are are not listed."""
    from app.apps.rpg.rules.pressures import creature_regions

    sent = creature_regions(simulation)
    found: dict[str, dict[str, list[str]]] = {}
    for definition_id, definition in sorted(definitions(simulation).items()):
        regions = regions_of(definition) | sent.get(definition_id, frozenset())
        if any(habitats_of(definition)):
            # Its own habitats, and the terrains of a region the world sends it into where it lives at none of the
            # places (bandits whose words say camps, on a trade road with no camp): it still lives there.
            missing = {region for region in regions if not lives_in_region(simulation, definition, region)}
            added = {terrain_of(simulation, place) for place, row in _locations(simulation).items()
                     if _s(_d(row).get("region_id")) in missing} & set(TERRAINS)
            if added:
                own = checked_habitats(definition.get("habitats"))
                found[definition_id] = {"terrains": sorted(set(own["terrains"]) | added),
                                        "site_kinds": own["site_kinds"]}
            continue
        usual = usual_habitats(kind_of(definition))
        placed = {terrain_of(simulation, place) for place, row in _locations(simulation).items()
                  if _s(_d(row).get("region_id")) in regions}
        found[definition_id] = {"terrains": sorted(set(usual["terrains"]) | (placed & set(TERRAINS))),
                                "site_kinds": sorted(usual["site_kinds"])}
    return found


def band_of(simulation: Mapping[str, Any], location_id: str) -> tuple[int, int] | None:
    """The danger band of the region a place is in (``region_play``), or ``None``."""
    region = region_of_place(simulation, site_of(simulation, location_id)) or region_of_place(simulation, location_id)
    danger = _d(_d(_d(_d(_sections.world_model_of(simulation)).get("region_play")).get(region)).get("danger"))
    low, high = danger.get("low"), danger.get("high")
    return (low, high) if isinstance(low, int) and isinstance(high, int) and 1 <= low <= high else None


CALM_DAYS = 20  # a region whose master fell meets its creatures at the bottom of its band (section 10)


def master_region(simulation: Mapping[str, Any], definition_id: str) -> str:
    """The region a creature is the master of (``region_play``), or ``""``."""
    rows = _d(_d(_sections.world_model_of(simulation)).get("region_play"))
    return next((str(region) for region, row in sorted(rows.items())
                 if _s(_d(_d(row).get("master")).get("creature")) == definition_id), "")


def master_beaten(simulation: Mapping[str, Any], definition_id: str) -> bool:
    """Whether a region's master has fallen: gone for the campaign (section 10)."""
    return any(_s(_d(row).get("master")) == definition_id
               for row in _d(_d(_sections.ecology_of(simulation)).get("calm")).values())


def calm_here(simulation: Mapping[str, Any], location_id: str) -> bool:
    """Whether the region of a place is calm now, its master fallen less than ``CALM_DAYS`` ago."""
    from app.apps.rpg.rules.routines import clock

    region = region_of_place(simulation, site_of(simulation, location_id)) or region_of_place(simulation, location_id)
    row = _d(_d(_d(_sections.ecology_of(simulation)).get("calm")).get(region))
    return bool(row) and clock(simulation) < int(row.get("until") or 0)


def level_for(simulation: Mapping[str, Any], definition: Mapping[str, Any], location_id: str, rng: Any, *,
              start: int | None = None, rank: str = "normal") -> int:
    """The level a creature is met at (section 7): the hero's (or ``start``), clamped into its region's band, nudged
    a seeded 0 or one step back toward the hero when the clamp moved it (Q-187), then into the creature's own range,
    which always wins, and its rank's part of it (section 8)."""
    level = start if start is not None else hero_level(simulation)
    band = band_of(simulation, location_id)
    if band and calm_here(simulation, location_id):  # its master fallen: met at the bottom of the band
        level = band[0]
    elif band:
        clamped = max(band[0], min(band[1], level))
        if clamped != level:
            clamped += rng.choice((0, 1)) * (1 if level > clamped else -1)
        level = clamped
    low, high = rank_levels(rank, *levels_of(definition))
    return max(low, min(high, level))


def member_met(simulation: Mapping[str, Any], definition_id: str, definition: Mapping[str, Any], place: str,
               rng: Any, rank: str = "normal") -> dict[str, Any]:
    """One creature met here at a rank, at a seeded level of its rank's part of its levels, within the band."""
    return {"definition_id": definition_id, "level": level_for(simulation, definition, place, rng, rank=rank),
            "rank": rank}


def _lowest_level(simulation: Mapping[str, Any], place: str) -> int:
    """The lowest level ``level_for`` may give here before a creature's own range: the hero's, clamped into the
    region's band and nudged one back toward the hero when below it (the bottom of the band when calm)."""
    level = hero_level(simulation)
    band = band_of(simulation, place)
    if not band:
        return level
    if calm_here(simulation, place):
        return band[0]
    return band[0] - 1 if level < band[0] else min(level, band[1])


def _cheapest(simulation: Mapping[str, Any], definition_id: str, place: str) -> float:
    """The cost of the cheapest composition of a creature here: one, at the lowest level and rank it may be met at
    here (a unique one has no rank but its own; an authored family member, the rank it is written as)."""
    definition = definitions(simulation).get(definition_id, {})
    written = _s(definition.get("rank"))
    rank = "normal" if is_unique(definition) else written if written in RANKS else "young"
    low, high = rank_levels(rank, *levels_of(definition))
    lowest = max(low, min(high, _lowest_level(simulation, place)))
    return member_cost(simulation, {"definition_id": definition_id, "level": max(1, lowest), "rank": rank})


def _beside_a_camp(simulation: Mapping[str, Any], location_id: str) -> bool:
    exits = _d(_d(_locations(simulation).get(location_id)).get("exits"))
    return any(site_kind_of(simulation, _s(other)) == "camp" for other in exits.values())


def encounter_context(simulation: Mapping[str, Any], location_id: str, definition: Mapping[str, Any],
                      members: Sequence[Mapping[str, Any]], rng: Any) -> str:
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


def living_here(simulation: Mapping[str, Any], location_id: str, among: Iterable[str] | None) -> list[str]:
    """The creatures that may stand in an encounter here (section 3, step 1): those that live here, no unique one; in
    a site, those whose site kinds name it first, and only when there are none, those of the ground around it."""
    rows = definitions(simulation)
    allowed = set(among) if among is not None else None
    living = sorted(key for key, row in rows.items()
                    if (allowed is None or key in allowed) and not is_unique(row) and lives_at(simulation, row, location_id))
    kind = site_kind_of(simulation, location_id)
    if kind:
        from app.apps.rpg.rules.nature.ranges import at_home, kinds_today

        of_the_site = {key for key in living if kind in kinds_today(simulation, rows[key])}
        # and with them those a flood or a fire has driven here (living-nature.md, 3.3)
        return [key for key in living if key in of_the_site or not at_home(simulation, rows[key], location_id)] \
            if of_the_site else living
    return living


def within_reach(simulation: Mapping[str, Any], definition_id: str, place: str) -> bool:
    """Whether a creature may be met here at all (section 7, Q-188): its cheapest composition at most one rank's step
    over the hero's danger budget."""
    return _cheapest(simulation, definition_id, place) <= danger_high(simulation) * RANK_STEP


def chosen_here(simulation: Mapping[str, Any], place: str, rng: Any, among: Iterable[str] | None = None) -> str:
    """The creature an encounter here is of (section 3): of those that live here (``among`` them, when given), one
    whose cheapest composition fits the hero's danger budget, drawn by weight; else the one least over it, if within
    reach; else none (``""``)."""
    rows = definitions(simulation)
    living = living_here(simulation, place, among)
    budget = danger_high(simulation)
    fitting = [key for key in living if _cheapest(simulation, key, place) <= budget]
    if fitting:
        return _weighted(simulation, place, rng, fitting, rows)
    nearest = sorted(living, key=lambda key: (_cheapest(simulation, key, place), key))
    return nearest[0] if nearest and within_reach(simulation, nearest[0], place) else ""


def _weighted(simulation: Mapping[str, Any], place: str, rng: Any, candidates: list[str],
              rows: Mapping[str, Mapping[str, Any]]) -> str:
    """One of the candidates, drawn by how common each is, times the share of it the place has now (living-nature.md,
    3.2, 3.3). Counted in thousandths only where a share isn't whole, so a place nothing has changed draws as it did."""
    from app.apps.rpg.rules.nature.driven import shares
    from app.apps.rpg.rules.nature.ranges import WHOLE, share

    usual = {key: weight_of(rows[key]) * share(simulation, rows[key], place) for key in candidates}
    weights = list(shares(simulation, rows, usual, place).values())
    if all(weight % WHOLE == 0 for weight in weights):
        weights = [weight // WHOLE for weight in weights]
    pick = rng.randint(1, sum(weights))
    for key, weight in zip(candidates, weights):
        pick -= weight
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
        chosen = chosen_here(simulation, place, rng, among)
    if not chosen:
        return None

    definition = rows[chosen]
    unique = is_unique(definition)
    written = _s(definition.get("rank"))  # an authored family member stands for the rank it is written as
    rank = "normal" if unique else written if written in ranks.RANKS else ranks.rolled_rank(
        rng, group_of(definition), hero_level(simulation))
    member = member_met(simulation, chosen, definition, place, rng, rank)
    if not named:  # one drawn as fitting is lowered to the budget itself; the nearest, to one rank's step over it
        budget = danger_high(simulation)
        limit = budget if _cheapest(simulation, chosen, place) <= budget else budget * RANK_STEP
        member = _fitted(simulation, member, definition, place, rng, limit=limit)
    if not unique:
        member = {**member, "affixes": ranks.rolled_affixes(rng, member["rank"], definition,
                                                            material=_weapon(simulation))}
        in_room = bool(_s(_d(_locations(simulation).get(place)).get("site_id")))
        if purpose in CHAMPION_PURPOSES and not in_room:  # the wild's, never a room's (section 8)
            member = _champion(simulation, member, definition, place, rng, seed_key=seed_key) or member
    members = [member]
    from app.apps.rpg.rules import groups

    if groups.GROUPS_MET:  # met whole only with combat depth step D (section 12, Q-190)
        members = groups.composed_group(simulation, member, definition, place, rng)
    return {"members": members, "context": encounter_context(simulation, place, definition, members, rng)}


CHAMPION_PURPOSES = frozenset({"road", "attack", "hunt"})  # the wild's encounters, not a room's (section 8)


def _weapon(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.combat.blows import weapon_material

    return weapon_material(simulation)


def _fitted(simulation: Mapping[str, Any], member: dict[str, Any], definition: Mapping[str, Any], place: str,
            rng: Any, *, limit: float) -> dict[str, Any]:
    """A creature met lowered to fit the budget (sections 7 and 8): its rank first, highest first, at its new rank's
    part of its levels; then, while above ``limit`` (the budget, or one rank's step over it for the nearest when
    nothing fits), a level at a time, not below its range."""
    budget = danger_high(simulation)
    while member_cost(simulation, member) > budget and member["rank"] in LOWERED and not definition.get("rank"):
        rank = LOWERED[member["rank"]]
        member = {**member, "rank": rank, "level": level_for(simulation, definition, place, rng, rank=rank)}
    while member["level"] > levels_of(definition)[0] and member_cost(simulation, member) > limit:
        member = {**member, "level": member["level"] - 1}
    return member


def _champion(simulation: Mapping[str, Any], member: dict[str, Any], definition: Mapping[str, Any], place: str,
              rng: Any, *, seed_key: str) -> dict[str, Any] | None:
    """The encounter's first creature raised to a champion (section 8), on a seeded 1 in 25 at the Hostile
    encounters setting's share (Off: never), never twice in a row: at the hero's level + 2 within the top of its
    range and two above, lowered a level at a time (not below its lowest) until it fits twice the budget, with two
    affixes and its name; ``None`` when not rolled or it never fits."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.rules.settings import amount

    chance = 10_000 * amount(simulation, "road_encounters") // (100 * ranks.CHAMPION_ODDS)
    roller = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, 0, "encounter:champion",
                     stable_sub_index(f"{place}|{seed_key}"))
    if roller.randint(1, 10_000) > chance or _champion_last(simulation):
        return None
    level = level_for(simulation, definition, place, roller, start=hero_level(simulation) + ranks.CHAMPION_ABOVE,
                      rank="champion")
    allowance = ranks.CHAMPION_ALLOWANCE * danger_high(simulation)
    for at in range(level, levels_of(definition)[0] - 1, -1):
        raised = {"definition_id": member["definition_id"], "level": at, "rank": "champion"}
        if member_cost(simulation, raised) <= allowance:
            affixes = ranks.rolled_affixes(roller, "champion", definition, material=_weapon(simulation))
            used = _l(_d(_d(_sections.ecology_of(simulation)).get("names_used")).get(member["definition_id"]))
            name, listed = ranks.champion_name(definition, used, affixes)
            return {**raised, "affixes": affixes, "name": name, **({"name_listed": True} if listed else {})}
    return None


def _champion_last(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero's last fight was a champion's (never two in a row, Q-198)."""
    last = _d(_sections.ecology_of(simulation)).get("last_champion")
    fought = _s(_d(_sections.combat_state_of(simulation)).get("encounter_id"))
    return bool(last) and bool(fought) and _s(_d(last).get("encounter_id")) == fought


__all__ = ["ATLAS_SITE_OF", "CALM_DAYS", "CHAMPION_PURPOSES", "CONTEXTS", "COST_PER_LEVEL", "Context",
           "DEFAULT_WEIGHT", "ENCOUNTER_WEIGHTS", "GROUPS", "GROUP_COST", "Group", "HUNTING_ODDS", "RANK_COST",
           "RANK_STEP", "ROAD_WORDS", "SITE_BOSS_ALLOWANCE", "SITE_KINDS", "SiteKind", "TERRAINS", "Terrain",
           "band_of", "calm_here", "checked_habitats", "chosen_here", "compose_encounter", "danger_high", "definitions",
           "derived_bands", "derived_group", "derived_habitats", "derived_site_kind", "encounter_context",
           "encounter_cost", "group_of", "habitats_of", "hero_level", "invented_land", "is_unique", "keeps_to",
           "kind_habitats", "has_powers", "level_for", "lives_at", "lives_in_region", "master_beaten", "master_region",
           "member_cost", "member_met", "region_land", "region_of_place", "regions_of", "site_kind_of", "site_of",
           "terrain_of", "toughness", "weight_of", "whereabouts", "with_bands",
           "within_reach"]
