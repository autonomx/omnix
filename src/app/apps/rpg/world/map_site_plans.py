"""A site's own ground, by its kind (docs/rpg/design/maps.md, "Sites' own maps"; roadmap §7 Q-67).

A site (a port, a ruin, a camp, a cave) is laid out like a building's inside, from a plan: most in the open (shape
``open``: the ground to the map's edges, the way in at the bottom), with water along a port's or a lake's far side and
rock round a cave or a mine; a tower and a dungeon walled. Each area holds what such a place has, from the pieces the
web draws (``map_interior_design.READY_PIECES``). A site on a coast that has no edge of its own has the sea along its
far side; a boat lies in the water beside the shore. Until a site is designed from its description, its kind's plan stands. Pure.
"""

from __future__ import annotations

from app.apps.rpg.world.map_interior_assembler import InteriorPlan, PlannedPiece, RoomPlan

# A piece: (kind, label, width, height, where); an area: (label, floor, pieces).
_Piece = tuple[str, str, int, int, str]
_Area = tuple[str, str, tuple[_Piece, ...]]

_TREE: _Piece = ("tree", "Tree", 2, 2, "side")
_STANDING_TREE: _Piece = ("tree", "Tree", 2, 2, "free")
_BOULDER: _Piece = ("boulder", "Boulder", 1, 1, "free")
_CRATES: _Piece = ("crate", "Crates", 1, 1, "side")
_BARREL: _Piece = ("barrel", "Barrel", 1, 1, "side")
_RUBBLE: _Piece = ("rubble", "Rubble", 2, 1, "free")

# Each kind: (shape, edge, front area, back areas). An open site is the whole map: each area is filled out.
_SITES: dict[str, tuple[str, str, _Area, tuple[_Area, ...]]] = {
    "port": ("open", "water",
             ("Dockyard", "r", (("crate", "Crates", 2, 2, "free"), ("crate", "Crates", 2, 2, "free"),
                                ("crate", "Crates", 2, 2, "free"), ("cart", "Cart", 2, 1, "free"),
                                ("cart", "Cart", 2, 1, "free"), _CRATES, _CRATES, _BARREL, _BARREL, _BARREL)),
             (("Wharf", ".", (("boat", "Boat", 4, 2, "water"), ("boat", "Boat", 3, 2, "water"),
                              ("boat", "Boat", 4, 2, "water"), ("crane", "Crane", 2, 2, "back"),
                              ("crane", "Crane", 2, 2, "back"), _BARREL, _CRATES, ("crate", "Crates", 2, 1, "free"))),)),
    "lake": ("open", "water",
             ("Meadow", "g", (_TREE, _TREE, _TREE, _TREE, _STANDING_TREE, _STANDING_TREE, _BOULDER, _BOULDER,
                              ("bench", "Bench", 2, 1, "free"))),
             (("Shore", "y", (("boat", "Boat", 3, 2, "water"), ("boat", "Boat", 3, 2, "water"), _BOULDER,
                              ("boulder", "Boulder", 1, 1, "side"), _TREE)),)),
    "grove": ("open", "",
              ("Clearing", "g", (("statue", "Standing stone", 1, 1, "center"), *(_TREE,) * 8, *(_STANDING_TREE,) * 4,
                                 _BOULDER, _BOULDER)),
              ()),
    "forest": ("open", "",
               ("Woods", "g", (*(_TREE,) * 6, *(_STANDING_TREE,) * 6, _BOULDER, _BOULDER)),
               (("Thicket", "g", (*(_TREE,) * 4, *(_STANDING_TREE,) * 3, _BOULDER)),)),
    "camp": ("open", "",
             ("Camp", "y", (("campfire", "Campfire", 1, 1, "center"), ("tent", "Tent", 3, 2, "free"),
                            ("tent", "Tent", 3, 2, "free"), ("tent", "Tent", 3, 2, "side"), ("tent", "Tent", 3, 2, "side"),
                            ("crate", "Supplies", 1, 1, "side"), ("crate", "Supplies", 1, 1, "side"),
                            ("barrel", "Water barrel", 1, 1, "side"), ("cart", "Cart", 2, 1, "free"),
                            ("rack", "Weapon rack", 3, 1, "side"), _BOULDER)),
             (("Picket line", "g", (("tent", "Tent", 3, 2, "back"), ("tent", "Tent", 3, 2, "back"),
                                    ("trough", "Trough", 3, 1, "free"), ("hay", "Hay", 2, 1, "free"), _TREE, _TREE)),)),
    "ruin": ("open", "",
             ("Overgrown court", "g", (("rubble", "Rubble", 2, 1, "free"), ("column", "Broken column", 1, 1, "free"),
                                       ("column", "Broken column", 1, 1, "free"),
                                       ("boulder", "Fallen stone", 1, 1, "side"), _TREE, _TREE, _STANDING_TREE, _RUBBLE)),
             (("Fallen hall", "r", (("statue", "Statue", 1, 1, "back"), ("rubble", "Rubble", 2, 1, "back"),
                                    *(("column", "Column", 1, 1, "free"),) * 4, ("rubble", "Rubble", 2, 1, "side"),
                                    _RUBBLE)),)),
    "cave": ("open", "rock",
             ("Cavern", "y", (*(_BOULDER,) * 5, ("rubble", "Rubble", 2, 1, "side"), _RUBBLE,
                              ("boulder", "Boulder", 1, 1, "side"))),
             (("Deep hollow", "y", (("chest", "Old chest", 1, 1, "back"), ("rubble", "Rubble", 2, 1, "side"),
                                    _BOULDER, _BOULDER, _RUBBLE)),)),
    "mine": ("open", "rock",
             ("Gallery", "y", (("cart", "Ore cart", 2, 1, "free"), ("cart", "Ore cart", 2, 1, "free"), _CRATES, _CRATES,
                               ("rack", "Tool rack", 3, 1, "side"), _BARREL, _BOULDER, ("crate", "Crates", 2, 1, "free"))),
             (("Seam", "y", (("rubble", "Ore spoil", 2, 1, "back"), ("rubble", "Ore spoil", 2, 1, "back"),
                             ("cart", "Ore cart", 2, 1, "free"), _BOULDER, _BOULDER, _RUBBLE)),)),
    "pass": ("open", "cliffs",
             ("Track", "y", (*(_BOULDER,) * 4, ("rubble", "Rockfall", 2, 1, "side"), ("rubble", "Rockfall", 2, 1, "free"),
                             _TREE)),
             (("Crossing", "r", (("boulder", "Boulder", 1, 1, "side"), ("rubble", "Rockfall", 2, 1, "side"), _BOULDER,
                                 _BOULDER, _TREE)),)),
    "shrine": ("open", "",
               ("Shrine", "r", (("altar", "Altar", 3, 1, "center"), ("statue", "Statue", 1, 1, "back"),
                                *(("candles", "Candles", 1, 1, "side"),) * 4, ("bench", "Bench", 2, 1, "free"),
                                ("bench", "Bench", 2, 1, "free"))),
               (("Sacred grove", "g", (*(_TREE,) * 4, *(_STANDING_TREE,) * 2, _BOULDER)),)),
    "tower": ("round", "",
              ("Tower floor", "r", (("stairs", "Stairs", 2, 2, "side"), ("table", "Table", 2, 1, "free"),
                                    ("chest", "Chest", 1, 1, "side"), ("rack", "Weapon rack", 3, 1, "back"),
                                    ("barrel", "Barrel", 1, 1, "side"))),
              ()),
    "dungeon": ("square", "",
                ("Entry hall", "r", (("column", "Pillar", 1, 1, "free"), ("column", "Pillar", 1, 1, "free"),
                                     ("rubble", "Rubble", 2, 1, "side"), ("chest", "Chest", 1, 1, "side"))),
                (("Guardroom", ",", (("table", "Table", 2, 1, "free"), ("rack", "Weapon rack", 3, 1, "back"))),
                 ("Cells", "r", (("rubble", "Rubble", 2, 1, "back"), ("chest", "Chest", 1, 1, "side"))))),
    "landmark": ("open", "",
                 ("Square", "r", (("statue", "Monument", 1, 1, "center"), ("well", "Well", 1, 1, "free"),
                                  ("bench", "Bench", 2, 1, "free"), ("bench", "Bench", 2, 1, "free"),
                                  ("bench", "Bench", 2, 1, "side"), _TREE, _TREE, _BARREL)),
                 (("Green", "g", (*(_TREE,) * 4, *(_STANDING_TREE,) * 2, _BOULDER)),)),
}
_WALLED_SIZE = {"tower": (14, 12), "dungeon": (16, 10)}

# Where a journey stops on the road (maps.md, "Wayside grounds"): by the land there, (edge, roadside, areas beyond).
# The road runs across the ground from the way in; a river is crossed on a bridge, the sea's shore is the road's end.
WAYSIDE = "wayside"
_MILESTONE: _Piece = ("statue", "Milestone", 1, 1, "side")
_ROCKFALL: _Piece = ("rubble", "Rockfall", 2, 1, "free")
_MEADOW: _Area = ("Meadow", "g", (_TREE, _TREE, _STANDING_TREE, _BOULDER))
_WAYSIDES: dict[str, tuple[str, _Area, tuple[_Area, ...]]] = {
    "plain": ("", ("Roadside", "g", (_MILESTONE, _BOULDER, _STANDING_TREE, _TREE)),
              (_MEADOW, ("Field", "g", (("hay", "Hay", 2, 1, "free"), ("hay", "Hay", 2, 1, "free"), _TREE)))),
    "forest": ("", ("Woods", "g", (*(_TREE,) * 4, *(_STANDING_TREE,) * 3, _BOULDER)),
               (("Thicket", "g", (*(_TREE,) * 3, *(_STANDING_TREE,) * 2)),
                ("Old wood", "g", (*(_TREE,) * 3, _STANDING_TREE, _BOULDER)))),
    "hills": ("cliffs", ("Slope", "y", (_MILESTONE, _BOULDER, _BOULDER, _ROCKFALL, _TREE)),
              (("Scree", "y", (_BOULDER, _BOULDER, _RUBBLE)),)),
    "mountain": ("cliffs", ("Mountain track", "y", (_BOULDER, _BOULDER, _ROCKFALL, _ROCKFALL)),
                 (("Scree", "y", (_BOULDER, _BOULDER, _BOULDER, _RUBBLE)),)),
    "desert": ("", ("Sands", "y", (("boulder", "Stone", 1, 1, "free"), ("boulder", "Stone", 1, 1, "free"), _RUBBLE)),
               (("Dunes", "y", (_BOULDER, ("rubble", "Bleached stones", 2, 1, "free"))),)),
    "swamp": ("water", ("Mire", "g", (_TREE, _STANDING_TREE, _STANDING_TREE, _BOULDER)),
              (("Reeds", "g", (_STANDING_TREE, _TREE)),)),
    "tundra": ("rock", ("Frozen ground", "y", (_BOULDER, _BOULDER, _RUBBLE, _MILESTONE)), ()),
    "volcanic": ("rock", ("Ash field", "y", (_RUBBLE, _RUBBLE, _BOULDER, _BOULDER)), ()),
    "coast": ("water", ("Roadside", "g", (_MILESTONE, _BOULDER, _TREE)),
              (("Shore", "y", (_BOULDER, ("boat", "Boat", 3, 2, "water"))),)),
    "river": ("water", ("Roadside", "g", (_MILESTONE, _BOULDER, _STANDING_TREE)),
              (("Riverbank", "g", (_TREE, _STANDING_TREE, ("boat", "Boat", 3, 2, "water"))), _MEADOW)),
    "urban": ("", ("Outskirts", "r", (_MILESTONE, ("well", "Well", 1, 1, "free"), _BARREL, _CRATES)),
              (("Yards", "y", (("cart", "Cart", 2, 1, "free"), _CRATES, _TREE)),)),
}
WAYSIDE_SETTINGS = tuple(_WAYSIDES)


def site_kinds() -> tuple[str, ...]:
    return (*_SITES, WAYSIDE)


def wayside_plan(setting: str, *, trail: bool = False) -> InteriorPlan:
    """A stop on the road, laid out by the land it lies in (open country where it names none): the road across it
    (a trail a cell wide), and a river crossed on a bridge."""
    edge, front, backs = _WAYSIDES.get(setting, _WAYSIDES["plain"])
    rooms = tuple(RoomPlan(f"area{index}", label, floor, tuple(PlannedPiece(*piece) for piece in pieces))
                  for index, (label, floor, pieces) in enumerate((front, *backs)))
    return InteriorPlan(rooms, (14, 9), fitted=False, shape="open", edge=edge, road="trail" if trail else "road",
                        bridge=setting == "river")


def site_plan(site: str, setting: str = "") -> InteriorPlan:
    """A site's kind's own plan (a landmark's for a kind it does not know); on a coast, an open site with no edge of
    its own has water along its far side; a wayside's is its land's (``wayside_plan``)."""
    if site == WAYSIDE:
        return wayside_plan(setting)
    shape, edge, front, backs = _SITES.get(site, _SITES["landmark"])
    if shape == "open" and not edge and setting == "coast":
        edge = "water"

    def area(index: int, row: _Area) -> RoomPlan:
        label, floor, pieces = row
        return RoomPlan(f"area{index}", label, floor, tuple(PlannedPiece(*piece) for piece in pieces))

    rooms = tuple(area(index, row) for index, row in enumerate((front, *backs)))
    return InteriorPlan(rooms, _WALLED_SIZE.get(site, (14, 9)), fitted=False, shape=shape, edge=edge)


__all__ = ["WAYSIDE", "WAYSIDE_SETTINGS", "site_kinds", "site_plan", "wayside_plan"]
