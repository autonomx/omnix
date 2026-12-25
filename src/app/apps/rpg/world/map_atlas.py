"""A world's atlas: what its code-drawn maps are made from (docs/rpg/design/maps.md).

The atlas holds only what the lore decides and code cannot guess: the art style, each region's terrain and where it
lies, and what each place is (a town of some size, a building in a town, or a site) and where it sits. Positions,
terrain cells, roads and looks are worked out from it and the world's seed by the assemblers.

A world without an atlas still gets one here, derived from what its lore and world graph say (``derive_atlas``);
a proposed atlas (the model's, from the lore) is checked against the same lists and the graph before it is kept
(``checked_atlas``). Pure: no I/O, no randomness.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.rules.survival import LAND
from app.apps.rpg.world.world_graph import RpgLocationNode, RpgRegionGraph

ATLAS_VERSION = 1
ART_STYLES = ("village", "cyber")
REGION_TERRAINS = ("temperate", "forest", "mountain", "desert", "volcanic", "swamp", "tundra", "coast", "urban")
DIRECTIONS = ("center", "north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
SEA_SIDES = ("none", "around", *DIRECTIONS[1:])
PLACE_KINDS = ("town", "building", "site")
TOWN_SIZES = ("hamlet", "village", "town", "city")
BUILDING_ROLES = ("inn", "market", "smithy", "healer", "shrine", "storehouse", "house", "stable", "hall")
SITE_KINDS = ("landmark", "ruin", "cave", "pass", "grove", "tower", "camp", "mine", "port", "lake", "shrine",
              "dungeon", "forest")
PLACE_SETTINGS = ("plain", "coast", "river", "hills", "mountain", "forest", "swamp", "desert", "lake")
BUILDING_ROUTE_MINUTES = 15  # a place this close to a town, with an interior's map, is a building in it

# Keyword readings of lore text, first match wins. Generic words only: no world's names (AL021).
_STYLE_WORDS = {"cyber": ("cyberpunk", "cyber", "neon", "megacity", "android", "hacker", "corporate", "chrome",
                          "augment", "netrun", "synth", "hologram", "dystopian")}
_TERRAIN_WORDS = (
    ("volcanic", ("volcan", "lava", "magma", "ash", "ember", "cinder", "obsidian")),
    ("tundra", ("frost", "snow", "glacier", "tundra", "frozen", "ice")),
    ("swamp", ("swamp", "marsh", "bog", "fen", "mire")),
    ("desert", ("desert", "dune", "sand", "wasteland", "arid")),
    ("mountain", ("mountain", "peak", "cliff", "spine", "highland", "monaster", "summit", "crag")),
    ("forest", ("forest", "wood", "grove", "root", "jungle", "thicket")),
    ("coast", ("coast", "sea", "harbor", "harbour", "island", "shore", "bay", "port", "tide")),
    ("urban", ("city", "district", "sprawl", "metropol", "streets", "tower block", "arcolog")),
)
_ROLE_WORDS = (
    ("inn", ("inn", "tavern", "flagon", "alehouse", "hostel", "lodge", "bar", "club", "nightclub", "lounge")),
    ("smithy", ("forge", "smith", "foundry", "anvil", "armor", "armour", "workshop")),
    ("healer", ("healer", "clinic", "hospital", "apothecar", "infirmary", "medic")),
    ("shrine", ("temple", "shrine", "chapel", "church", "sanctum", "cathedral", "monaster")),
    ("market", ("market", "bazaar", "trade", "shop", "merchant", "store front", "emporium", "exchange")),
    ("storehouse", ("warehouse", "storehouse", "depot", "granary", "vault")),
    ("stable", ("stable", "garage", "hangar", "dock", "kennel")),
    ("hall", ("guild", "hall", "council", "palace", "keep", "manor", "academy", "library", "court", "office",
              "headquarter", "station", "castle")),
)
# In a city's districts, docks are a port (a site), not a stable.
_CITY_ROLES = tuple((role, tuple(key for key in keys if key != "dock")) for role, keys in _ROLE_WORDS)
_SITE_WORDS = (
    ("port", ("port", "harbor", "harbour", "dock", "pier")),
    ("dungeon", ("dungeon", "vault", "crypt", "catacomb", "labyrinth")),
    ("ruin", ("ruin", "fallen", "abandoned", "remnant")),
    ("cave", ("cave", "cavern", "grotto", "tunnel")),
    ("pass", ("pass", "bridge", "crossing", "gap")),
    ("mine", ("mine", "quarry", "dig")),
    ("tower", ("tower", "spire", "beacon", "lighthouse")),
    ("camp", ("camp", "outpost", "bivouac")),
    ("grove", ("grove", "glade", "clearing")),
    ("lake", ("lake", "pool", "spring", "lagoon")),
    ("shrine", ("shrine", "temple", "altar", "monaster")),
    ("forest", ("forest", "wood", "jungle")),
)
_SETTING_WORDS = (
    ("coast", ("coast", "sea", "harbor", "harbour", "shore", "port", "beach", "tide")),
    ("mountain", ("mountain", "peak", "pass", "cliff", "summit", "crag")),
    ("hills", ("hill", "ridge", "highland", "terrace")),
    ("river", ("river", "ford", "canal", "stream")),
    ("lake", ("lake", "lagoon", "pool")),
    ("forest", ("forest", "wood", "grove", "root", "jungle")),
    ("swamp", ("swamp", "marsh", "bog", "fen")),
    ("desert", ("desert", "dune", "sand")),
)
_SIZE_WORDS = (("city", ("city", "capital", "metropol", "megacity")), ("hamlet", ("hamlet", "outpost")),
               ("village", ("village",)))
_TOWN_TAGS = {"settlement", "town", "village", "city", "hamlet", "outpost"}
_TERRAIN_SETTING = {"mountain": "hills", "forest": "forest", "desert": "desert", "swamp": "swamp", "coast": "coast"}

_ROLE_SITE = {"shrine": "shrine", "hall": "tower", "stable": "camp", "storehouse": "ruin"}  # else a landmark
_ROLE_SITES = frozenset({*_ROLE_SITE.values(), "landmark", ""})


@dataclass(frozen=True)
class AtlasRegion:
    id: str
    terrain: str = "temperate"
    position: str = "center"


@dataclass(frozen=True)
class AtlasPlace:
    location_id: str
    kind: str = "site"
    size: str = ""  # a town's
    host: str = ""  # a building's town
    role: str = ""  # a building's; a site with one is a venue with no town around it, and has an inside
    site: str = ""  # a site's kind
    setting: str = "plain"

    @property
    def ground(self) -> str:
        """The kind of a site's own ground, or ``""`` for a place with an inside. No role reads as a port or a mine
        (``_role_site``): one that has a role too (docks with their stores) is that ground, and the role its business."""
        return (self.site or "landmark") if self.kind == "site" and (not self.role or self.site not in _ROLE_SITES) else ""


@dataclass(frozen=True)
class MapAtlas:
    art_style: str = "village"
    sea: str = "none"
    regions: tuple[AtlasRegion, ...] = ()
    places: tuple[AtlasPlace, ...] = ()
    source: str = "derived"  # or "lore": checked from a proposal
    version: int = ATLAS_VERSION

    def region(self, region_id: str) -> AtlasRegion:
        return next((item for item in self.regions if item.id == region_id), AtlasRegion(region_id))

    def place(self, location_id: str) -> AtlasPlace | None:
        return next((item for item in self.places if item.location_id == location_id), None)

    def buildings_in(self, town_id: str) -> tuple[AtlasPlace, ...]:
        return tuple(item for item in self.places if item.kind == "building" and item.host == town_id)


@dataclass(frozen=True)
class AtlasLore:
    """What the lore says that the atlas reads: plain text, all of it untrusted world content."""

    genre: str = ""
    region_names: Mapping[str, str] = field(default_factory=dict)  # region id -> its name
    region_text: Mapping[str, str] = field(default_factory=dict)  # region id -> name and summary
    place_text: Mapping[str, str] = field(default_factory=dict)  # location id -> name and description
    place_levels: Mapping[str, str] = field(default_factory=dict)  # location id -> its map level in the lore
    route_minutes: Mapping[str, int] = field(default_factory=dict)  # route id -> travel time
    start_location_id: str = ""


def derive_atlas(graph: RpgRegionGraph, lore: AtlasLore | None = None) -> MapAtlas:
    """The atlas the lore and graph imply, with no model: never empty, rarely as right as the lore's."""
    lore = lore or AtlasLore()
    region_ids = sorted({node.region_id for node in graph.locations.values()})
    style = _style(lore.genre)
    plain = "urban" if style == "cyber" else "temperate"  # a cyber world's districts are city ground unless told
    terrains = {region_id: _reading(_TERRAIN_WORDS, lore.region_text.get(region_id, ""), plain)
                for region_id in region_ids}
    positions = _region_positions(graph, region_ids, lore.start_location_id)
    regions = tuple(AtlasRegion(region_id, terrains[region_id], positions[region_id]) for region_id in region_ids)
    coastal = [region.position for region in regions if region.terrain == "coast"]
    island = any(word in lore.genre.casefold() for word in ("island", "archipelago"))
    # The sea on a coastal region's side; else the land is a continent with the sea around it.
    sea = "around" if island or not coastal or coastal[0] == "center" else coastal[0]
    places = _derived_places(graph, lore, terrains)
    return MapAtlas(art_style=style, sea=sea, regions=regions, places=places)


def checked_atlas(proposal: Mapping[str, Any], graph: RpgRegionGraph, lore: AtlasLore | None = None) -> tuple[MapAtlas, tuple[str, ...]]:
    """A proposed atlas kept only where it is valid: unknown ids dropped, values outside the lists replaced by the
    derived atlas's, and a building's host a town in its region. Returns the atlas and what was corrected."""
    base = derive_atlas(graph, lore)
    findings: list[str] = []
    style = _choice(proposal.get("art_style"), ART_STYLES, base.art_style, "art_style", findings)
    sea = _choice(proposal.get("sea"), SEA_SIDES, base.sea, "sea", findings)
    proposed_regions = {_text(row.get("id")): row for row in _rows(proposal.get("regions"))}
    regions = []
    for region in base.regions:
        row = proposed_regions.pop(region.id, None)
        if row is None:
            regions.append(region)
            continue
        regions.append(AtlasRegion(region.id,
                                   _choice(row.get("terrain"), REGION_TERRAINS, region.terrain, f"{region.id}.terrain", findings),
                                   _choice(row.get("position"), DIRECTIONS, region.position, f"{region.id}.position", findings)))
    findings.extend(f"unknown_region:{region_id}" for region_id in sorted(proposed_regions) if region_id)
    proposed_places = {_text(row.get("location_id") or row.get("id")): row for row in _rows(proposal.get("places"))}
    places = []
    for place in base.places:
        row = proposed_places.pop(place.location_id, None)
        places.append(place if row is None else _checked_place(place, row, findings))
    findings.extend(f"unknown_place:{location_id}" for location_id in sorted(proposed_places) if location_id)
    atlas = MapAtlas(art_style=style, sea=sea, regions=tuple(regions),
                     places=_settled(tuple(places), graph, findings), source="lore")
    return atlas, tuple(findings)


def atlas_document(atlas: MapAtlas) -> dict[str, Any]:
    """The atlas as it is stored in a world's ``maps`` topic."""
    return {
        "version": atlas.version, "source": atlas.source, "art_style": atlas.art_style, "sea": atlas.sea,
        "regions": [{"id": item.id, "terrain": item.terrain, "position": item.position} for item in atlas.regions],
        "places": [{key: value for key, value in (("location_id", item.location_id), ("kind", item.kind),
                                                  ("size", item.size), ("host", item.host), ("role", item.role),
                                                  ("site", item.site), ("setting", item.setting)) if value}
                   for item in atlas.places],
    }


def stored_atlas(document: Mapping[str, Any] | None, graph: RpgRegionGraph, lore: AtlasLore | None = None) -> MapAtlas:
    """A stored atlas read back against the graph as it stands now (places invented since are derived)."""
    if not isinstance(document, Mapping) or not document:
        return derive_atlas(graph, lore)
    atlas, _ = checked_atlas(document, graph, lore)
    return replace(atlas, source=_text(document.get("source")) or "lore")


def _checked_place(place: AtlasPlace, row: Mapping[str, Any], findings: list[str]) -> AtlasPlace:
    key = place.location_id
    kind = _choice(row.get("kind"), PLACE_KINDS, place.kind, f"{key}.kind", findings)
    setting = _choice(row.get("setting"), PLACE_SETTINGS, place.setting, f"{key}.setting", findings)
    if kind == "town":
        return AtlasPlace(key, "town", size=_choice(row.get("size"), TOWN_SIZES, place.size or "town", f"{key}.size", findings),
                          setting=setting)
    if kind == "building":
        return AtlasPlace(key, "building", host=_text(row.get("host")) or place.host,
                          role=_choice(row.get("role"), BUILDING_ROLES, place.role or "house", f"{key}.role", findings),
                          setting=setting)
    # A venue with no town around it keeps its inside: as stored, else as the lore reads it.
    role = _text(row.get("role")).casefold()
    role = role if role in BUILDING_ROLES else (place.role if place.kind == "site" else "")
    return AtlasPlace(key, "site", site=_choice(row.get("site"), SITE_KINDS, place.site or "landmark", f"{key}.site", findings),
                      role=role, setting=setting)


def _hosted(places: tuple[AtlasPlace, ...], graph: RpgRegionGraph, findings: list[str]) -> tuple[AtlasPlace, ...]:
    """A building stays one only inside a town of its own region; otherwise it is a site where it stands."""
    towns = {item.location_id for item in places if item.kind == "town"}
    kept = []
    for place in places:
        node = graph.locations.get(place.location_id)
        host = graph.locations.get(place.host)
        if place.kind == "building" and (place.host not in towns or node is None or host is None
                                         or host.region_id != node.region_id):
            findings.append(f"{place.location_id}.host")
            place = AtlasPlace(place.location_id, "site", site=_role_site(place.role), role=place.role,
                               setting=place.setting)  # a venue where it stands, with its inside
        kept.append(place)
    return tuple(kept)


def _derived_places(graph: RpgRegionGraph, lore: AtlasLore, terrains: Mapping[str, str]) -> tuple[AtlasPlace, ...]:
    nodes = sorted(graph.locations.values(), key=lambda item: item.id)
    # A city's districts (a cyber world's urban regions); a fantasy region that mentions a city keeps its towns.
    city = _style(lore.genre) == "cyber"
    reading, read = _own_words(graph, lore) if city else ({}, lore)  # what a city's parts are, by their own words
    kinds = {node.id: _derived_kind(reading.get(node.id, node), read, urban=city and terrains.get(node.region_id) == "urban")
             for node in nodes}
    hosts = {node.id: _host(node, graph, kinds, lore) for node in nodes if kinds[node.id] == "building"}
    places = []
    for node in nodes:
        text = lore.place_text.get(node.id, node.name)
        setting = _reading(_SETTING_WORDS, text, _TERRAIN_SETTING.get(terrains.get(node.region_id, ""), "plain"))
        kind = kinds[node.id]
        if kind == "building" and hosts.get(node.id):
            places.append(AtlasPlace(node.id, "building", host=hosts[node.id],
                                     role=_role(reading.get(node.id, node), read.place_text.get(node.id, text),
                                                city=city and terrains.get(node.region_id) == "urban"),
                                     setting=setting))
        elif kind == "town":
            hosted = sum(1 for host in hosts.values() if host == node.id)
            size = _reading(_SIZE_WORDS, text, "city" if hosted >= 4 else "town")
            places.append(AtlasPlace(node.id, "town", size=size, setting=setting))
        elif kind == "building":  # a venue with no town to stand in (a city's districts): where it stands, with its inside
            role = _role(reading.get(node.id, node), read.place_text.get(node.id, text),
                         city=city and terrains.get(node.region_id) == "urban")  # the table its kind was read with
            places.append(AtlasPlace(node.id, "site", site=_role_site(role), role=role, setting=setting))
        else:
            places.append(AtlasPlace(node.id, "site", site=_reading(_SITE_WORDS, text, "landmark"), setting=setting))
    return _settled(tuple(places), graph, [])


def _settled(places: tuple[AtlasPlace, ...], graph: RpgRegionGraph, findings: list[str]) -> tuple[AtlasPlace, ...]:
    """A building stands in a town, and a venue's room is no place of its own, until neither changes anything: a room
    that was a town leaves its buildings without one, and a building without one may become a venue with rooms."""
    while (settled := _without_venue_parts(_hosted(places, graph, findings))) != places:
        places = settled
    return places


def _own_words(graph: RpgRegionGraph, lore: AtlasLore) -> tuple[dict[str, RpgLocationNode], AtlasLore]:
    """A place named after the place it is part of ("The Club Outskirts") is read by its own words ("Outskirts"), not
    by its parent's (a club's outskirts are no club)."""
    nodes: dict[str, RpgLocationNode] = {}
    texts: dict[str, str] = {}
    for node in graph.locations.values():
        parent = node.id.rpartition(":")[0]
        while parent and parent not in graph.locations:
            parent = parent.rpartition(":")[0]
        whose = graph.locations[parent].name if parent else ""
        if whose and whose.casefold() in node.name.casefold():
            named = re.compile(rf"(?<!\w){re.escape(whose)}(?!\w)", re.IGNORECASE)
            nodes[node.id] = replace(node, name=named.sub("", node.name).strip())
            texts[node.id] = named.sub("", lore.place_text.get(node.id, node.name))
    return nodes, replace(lore, place_text={**lore.place_text, **texts})


def venue_of_part(location_id: str, venues: Iterable[str]) -> str:
    """The venue a room of it belongs to: ``{venue}:interior`` and anything under it (an opening's rooms), else
    ``""``. Only those: the venue's outskirts, or a place whose id merely extends the venue's, stand on their own."""
    venues = set(venues)
    parent = location_id.rpartition(":")[0]
    while parent:
        if parent in venues and (location_id == f"{parent}:interior" or location_id.startswith(f"{parent}:interior:")):
            return parent
        parent = parent.rpartition(":")[0]
    return ""


def _without_venue_parts(places: tuple[AtlasPlace, ...]) -> tuple[AtlasPlace, ...]:
    """A venue's own rooms are inside it, not venues of their own (an atlas from the lore or a proposal alike)."""
    venues = {place.location_id for place in places if place.kind == "site" and place.role}
    return tuple(AtlasPlace(place.location_id, "site", site="landmark", setting=place.setting)
                 if venue_of_part(place.location_id, venues) else place for place in places)


def _derived_kind(node: RpgLocationNode, lore: AtlasLore, *, urban: bool = False) -> str:
    """Town, building or site. In a city's district (an urban region), a place is a venue when its lore says what it
    is (a club, a market, a chapel), and a town only when its name says so: its lore speaks of the city all round."""
    level = lore.place_levels.get(node.id, "")
    if level == "settlement":
        return "town"
    if level == "interior":
        return "building"
    if level in {"encounter", "dungeon"}:
        return "site"
    if _TOWN_TAGS.intersection(node.tags):
        return "town"
    text = lore.place_text.get(node.id, node.name)
    if _reading(_SIZE_WORDS, node.name if urban else text, ""):
        return "town"
    if urban:  # as its name says (a lounge, the docks: a port), else as its lore says
        if _reading(_CITY_ROLES, node.name, ""):
            return "building"
        if _reading(_SITE_WORDS, node.name, ""):
            return "site"
        if _reading(_CITY_ROLES, text, ""):
            return "building"
    if node.services:  # somewhere to trade or rest: a building when its name says what it is, else a town
        return "building" if urban or _reading(_ROLE_WORDS, text, "") else "town"
    return "site"


def _host(node: RpgLocationNode, graph: RpgRegionGraph, kinds: Mapping[str, str], lore: AtlasLore) -> str:
    """The town a building stands in: the nearest town of its region by a short road."""
    near = []
    for route in graph.routes:
        other = route.other(node.id)
        if other is None or kinds.get(other) != "town":
            continue
        town = graph.locations.get(other)
        minutes = lore.route_minutes.get(route.id, BUILDING_ROUTE_MINUTES)
        if town is not None and town.region_id == node.region_id and minutes <= BUILDING_ROUTE_MINUTES:
            near.append((minutes, other))
    return min(near)[1] if near else ""


def _region_positions(graph: RpgRegionGraph, region_ids: Sequence[str], start_location_id: str) -> dict[str, str]:
    """Regions around the start's region by the roads between them: the start in the middle, its neighbours
    around it in a fixed order, theirs further out."""
    if not region_ids:
        return {}
    neighbours: dict[str, set[str]] = {region_id: set() for region_id in region_ids}
    for route in graph.routes:
        left, right = graph.locations.get(route.from_id), graph.locations.get(route.to_id)
        if left and right and left.region_id != right.region_id:
            neighbours[left.region_id].add(right.region_id)
            neighbours[right.region_id].add(left.region_id)
    start_node = graph.locations.get(start_location_id)
    first = start_node.region_id if start_node else max(region_ids, key=lambda item: (len(neighbours[item]), item))
    order: list[str] = []
    queue = [first]
    while queue or len(order) < len(region_ids):
        if not queue:
            queue = [next(item for item in region_ids if item not in order)]
        region_id = queue.pop(0)
        if region_id in order:
            continue
        order.append(region_id)
        queue.extend(sorted(neighbours[region_id] - set(order)))
    ring = ("west", "east", "north", "south", "north-west", "south-east", "north-east", "south-west")
    return {region_id: ("center" if index == 0 else ring[(index - 1) % len(ring)]) for index, region_id in enumerate(order)}


def _role(node: RpgLocationNode, text: str, *, city: bool = False) -> str:
    """What a building is: as its name says (a night market whose lore mentions a shrine is a market), else its lore."""
    table = _CITY_ROLES if city else _ROLE_WORDS
    return _reading(table, node.name, "") or _reading(table, text, "house")


def _role_site(role: str) -> str:
    return _ROLE_SITE.get(role, "landmark")


def read_place(node: RpgLocationNode, text: str, terrain: str, *, city: bool = False) -> tuple[str, str, str]:
    """What a place that isn't in the atlas's graph would be: its role from its name alone, the kind of site its words
    say, and its setting, from the tables the others are read with."""
    return (_reading(_CITY_ROLES if city else _ROLE_WORDS, node.name, "house"), _reading(_SITE_WORDS, text, "landmark"),
            _reading(_SETTING_WORDS, text, _TERRAIN_SETTING.get(terrain, "plain")))


def venue_site(role: str) -> str:
    """The site a venue of a role is drawn as, never one that would make it open ground (``AtlasPlace.ground``)."""
    return _role_site(role)


def _style(genre: str) -> str:
    text = genre.casefold()
    return next((style for style, words in _STYLE_WORDS.items() if any(word in text for word in words)), "village")


def art_style_of_genre(genre: str) -> str:
    """The art style a world's genre implies (an atlas's own ``art_style`` wins where there is one)."""
    return _style(str(genre or ""))


def _reading(table: Iterable[tuple[str, tuple[str, ...]]], text: str, fallback: str) -> str:
    folded = text.casefold()
    words = set(re.findall(r"[a-z]+", folded))
    words |= {word[:-1] for word in words if word.endswith("s")} | {word[:-2] for word in words if word.endswith("es")}
    for value, keys in table:  # a short key is a whole word (or its plural), a longer one a part of one
        if any((key in words) if " " not in key and len(key) <= 4 else (key in folded) for key in keys):
            return value
    return fallback


def _choice(value: object, allowed: Sequence[str], fallback: str, where: str, findings: list[str]) -> str:
    text = _text(value).casefold()
    if text in allowed:
        return text
    if text:
        findings.append(where)
    return fallback


def _rows(value: object) -> list[Mapping[str, Any]]:
    return [row for row in value if isinstance(row, Mapping)] if isinstance(value, (list, tuple)) else []


def _text(value: object) -> str:
    return str(value).strip() if isinstance(value, (str, int)) else ""


LAND_KEY = LAND  # a world model place's ground as the needs read it (needs.md): kind, site, size, setting, ...


def world_model_graph(world_model: Mapping[str, Any]) -> RpgRegionGraph:
    """A campaign's own places and roads (its world model) as a region graph."""
    from app.apps.rpg.world.map_world_integration import region_graph_from_topology

    locations = world_model.get("locations")
    return region_graph_from_topology({"locations": dict(locations) if isinstance(locations, Mapping) else {},
                                       "routes": list(world_model.get("routes") or ())})


def atlas_from_world_model(world_model: Mapping[str, Any], genre: str = "") -> MapAtlas:
    """The atlas a campaign's own world model implies, with no model and no world revision (the document upgrade's,
    needs.md): its regions' and places' names and descriptions as the lore, the campaign's ``genre`` for its style."""
    locations = world_model.get("locations")
    places = dict(locations) if isinstance(locations, Mapping) else {}
    regions = world_model.get("regions")
    region_rows = ([dict(row, id=key) for key, row in regions.items() if isinstance(row, Mapping)]
                   if isinstance(regions, Mapping)
                   else [dict(row) for row in regions or () if isinstance(row, Mapping)])
    lore = AtlasLore(
        genre=genre[:4000],
        region_names={_text(row.get("id")): _text(row.get("name")) for row in region_rows if _text(row.get("id"))},
        region_text={_text(row.get("id")): f"{_text(row.get('name'))}. {_text(row.get('summary') or row.get('description'))}"
                     for row in region_rows if _text(row.get("id"))},
        place_text={str(key): ". ".join(filter(None, (_text(row.get("name")), _text(row.get("description")))))
                    for key, row in places.items() if isinstance(row, Mapping)},
        start_location_id=_text(world_model.get("start_location_id")))
    return derive_atlas(world_model_graph(world_model), lore)


def place_fields(atlas: MapAtlas, world_model: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """Each place's ground (needs.md), as the world model keeps it under ``LAND_KEY``: the atlas's kind, site, size and
    setting, its region's terrain, and the settlement it is in (the town, or the city's district: ``unit_at``),
    counted as if every hidden place were shown."""
    from app.apps.rpg.world.population_unit import unit_at

    locations = world_model.get("locations")
    places = dict(locations) if isinstance(locations, Mapping) else {}
    shown = {**world_model, "locations": {key: {**dict(row), "hidden": False} for key, row in places.items()
                                          if isinstance(row, Mapping)}}
    terrains = {region.id: region.terrain for region in atlas.regions}
    fields: dict[str, dict[str, str]] = {}
    for location_id, row in shown["locations"].items():
        place = atlas.place(location_id)
        unit = unit_at(atlas, shown, location_id)
        land = {"kind": place.kind if place else "", "site": place.site if place else "",
                "size": place.size if place else "", "setting": place.setting if place else "",
                "terrain": terrains.get(_text(row.get("region_id")), ""),
                "settlement": _text(unit.get("id")) if unit else ""}
        fields[location_id] = {key: value for key, value in land.items() if value}
    return fields


__all__ = [
    "ART_STYLES", "ATLAS_VERSION", "BUILDING_ROLES", "DIRECTIONS", "LAND_KEY", "PLACE_KINDS", "PLACE_SETTINGS",
    "REGION_TERRAINS", "SEA_SIDES", "SITE_KINDS", "TOWN_SIZES", "AtlasLore", "AtlasPlace", "AtlasRegion", "MapAtlas",
    "atlas_document", "atlas_from_world_model", "checked_atlas", "derive_atlas", "place_fields", "read_place", "stored_atlas",
    "venue_of_part", "venue_site", "world_model_graph",
]
