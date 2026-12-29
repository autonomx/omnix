"""Where a person's doings put them in a drawn room (docs/rpg/design/maps.md, "People in a room"): the innkeeper at the
bar, the smith at the forge, guests at the tables, a guard by the way in.

Read from what the player is told of them already: what they are doing now (the routines' activity), then what they are
(their role). A piece the activity names comes first ("at her stall", "by the hearth"), then what the doing needs (one
who drinks a table, one who sleeps a bed), then the role's own piece. The words are common ones of any world; a person
no word speaks for keeps the room's plain rule (``map_people``). Pure: the same room, person and turn give the same
squares.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

Cell = tuple[int, int]

# What a piece is for these rules, by the words of its kind and the last word of its label: a design's own piece
# ("piece:noodle_bar", "Corner booth") is read by what it is called.
_NOUNS: Mapping[str, tuple[str, ...]] = {
    "counter": ("counter", "bar", "kiosk", "till", "worktop"),
    "table": ("table", "booth", "tables", "stool", "stools"),
    "long_table": ("long_table",),
    "bench": ("bench", "workbench"),
    "seat": ("sofa", "couch", "chair", "armchair", "settle"),
    "bed": ("bed", "cot", "bunk", "pallet", "capsule", "beds", "bunks", "mattress", "bedroll", "tent"),
    "hearth": ("hearth", "fireplace", "campfire", "fire", "brazier", "firepit"),
    "stove": ("stove", "oven", "range", "grill"),
    "forge": ("forge", "furnace"),
    "anvil": ("anvil",),
    "stall": ("stall", "stalls"),
    "desk": ("desk", "lectern", "terminal", "console"),
    "bookcase": ("bookcase", "bookshelf", "archive", "stacks"),
    "shelf": ("shelf", "shelves", "rack", "cabinet"),
    "crate": ("crate", "crates", "barrel", "chest"),
    "altar": ("altar", "shrine"),
    "pew": ("pew", "pews"),
    "candles": ("candles",),
    "throne": ("throne",),
    "stall_box": ("stall_box",),
    "trough": ("trough", "hay"),
    "cart": ("cart", "wagon"),
    "boat": ("boat", "skiff", "crane"),
    "well": ("well",),
}
_CLASS_OF = {noun: name for name, nouns in _NOUNS.items() for noun in nouns}

_SEATS = ("table", "long_table", "seat", "bench", "pew", "counter")
# What somebody does -> the pieces it is done at, the first the room has; ``True``: they work there, on the piece's far
# side from the way in where it can be stood on.
_DOINGS: tuple[tuple[re.Pattern[str], tuple[str, ...], bool], ...] = tuple(
    (re.compile(rf"\b(?:{words})\b", re.IGNORECASE), pieces, works) for words, pieces, works in (
        ("asleep|sleep|sleeps|sleeping|napping|abed", ("bed", "seat"), False),
        ("cook|cooks|cooking|baking|stirring", ("stove", "hearth"), True),
        ("forging|smithing|hammering", ("forge", "anvil"), True),
        ("mending|repairing|tinkering|sharpening|carving", ("bench", "anvil", "table"), True),
        ("selling|serving|pouring drinks|tending bar", ("counter", "stall"), True),
        ("pray|prays|praying|prayer|prayers|observance|worship|worshipping", ("pew", "altar", "candles"), False),
        ("drink|drinks|drinking|eat|eats|eating|dinner|supper|breakfast|lunch|noodles|bowl|tea|coffee|dicing|dice|"
         "cards|tiles|gambling|meeting|meetings|gossiping", _SEATS, False),
        ("reading|writing|poring|studying|cataloguing|ledger|counting|accounts", ("desk", "bookcase", *_SEATS), False),
        ("hauling|loading|unloading|stacking|moving sealed", ("crate", "cart", "shelf"), True),
        ("warming", ("hearth", "stove"), False),
    ))
# What somebody is -> the pieces they work at, the first the room has. The innkeeper's come first: theirs is the bar.
_ROLES: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = tuple(
    (re.compile(rf"\b(?:{words})\b", re.IGNORECASE), pieces) for words, pieces in (
        ("innkeeper|tavernkeeper|barkeep|barkeeper|bartender|barmaid|publican|brewer|host|hostess",
         ("counter", "long_table", "table")),
        ("cook|chef|baker", ("stove", "hearth", "counter")),
        ("smith|blacksmith|armourer|armorer|farrier", ("forge", "anvil", "bench")),
        ("tinker|carpenter|mechanic|engineer|technician|cobbler|weaver|tailor|jeweller|jeweler",
         ("bench", "desk", "table")),
        ("priest|priestess|cleric|monk|nun|acolyte|abbot|abbess|preacher|oracle", ("altar", "candles", "pew")),
        ("healer|herbalist|apothecary|physician|midwife|doctor|surgeon|nurse|medic|ripperdoc",
         ("bed", "shelf", "table")),
        ("merchant|trader|shopkeeper|vendor|peddler|seller|grocer|chandler|butcher|clothier",
         ("stall", "counter", "shelf")),
        ("clerk|scribe|scholar|librarian|archivist|banker|moneylender|registrar|cartographer|teacher|lawyer",
         ("desk", "bookcase", "table")),
        ("king|queen|lord|lady|baron|baroness|duke|duchess|mayor|magistrate|steward",
         ("throne", "desk", "long_table")),
        ("groom|stablehand|stablemaster|ostler", ("stall_box", "trough")),
        ("porter|dockhand|dockworker|stevedore", ("crate", "cart")),
    ))
_KEEPS = re.compile(r"^\s*(?:is\s+)?(?:keeping|running|minding)\s+(?!watch\b|order\b|count\b|the night watch\b)",
                    re.IGNORECASE)
_AT_WORK = re.compile(r"\b(?:work|working|works|keeping|tending|running|minding|opening|serving|trading)\b",
                      re.IGNORECASE)
_KEEPER = re.compile(r"\bkeeper of\b", re.IGNORECASE)
_WATCHES = re.compile(r"\b(?:guard|guards|sentry|guardsman|watchman|bouncer|doorman|bodyguard|gatekeeper|picket|"
                      r"keeping watch|night watch|on watch|standing guard|(?:of|in|with|on) the (?:[\w'’-]+ )?watch)\b", re.IGNORECASE)
_AT = r"\b(?:at|by|behind|beside|near|in|on|over|of|the|her|his|their|its|a|an)\s+(?:[\w'’-]+\s+){0,2}"
_BEHIND = re.compile(r"\bbehind\s+(?:the|her|his|their|its|a|an)\b", re.IGNORECASE)
_OFF_DUTY = re.compile(r"\b(?:off duty|off shift|off rounds|taking (?:his|her|their) ease)\b", re.IGNORECASE)
DOOR_REACH = 2  # how far from the square inside the door somebody who watches it stands


@dataclass(frozen=True)
class Piece:
    """A piece of furniture as people use it: what it is, and the box of squares it stands on."""

    names: frozenset[str]
    left: int
    top: int
    width: int
    height: int

    def beside(self, open_squares: set[Cell]) -> tuple[list[Cell], list[Cell]]:
        """The open squares along its sides: those behind it (away from the front wall), and the others; its corners
        when no side is open."""
        columns, rows = range(self.left, self.left + self.width), range(self.top, self.top + self.height)
        behind = [(x, self.top - 1) for x in columns]
        others = [*((x, self.top + self.height) for x in columns),
                  *((x, y) for y in rows for x in (self.left - 1, self.left + self.width))]
        sides = [square for square in behind if square in open_squares], [square for square in others if square in open_squares]
        if sides[0] or sides[1]:
            return sides
        corners = [(x, y) for y in (self.top - 1, self.top + self.height) for x in (self.left - 1, self.left + self.width)]
        return [], [square for square in corners if square in open_squares]


def pieces_of(rows: Iterable[Any]) -> tuple[Piece, ...]:
    """The furniture of a grid's metadata (``map_interior_grid.furniture_rows``); a row it cannot read is left out."""
    found = []
    for row in rows:
        box = row.get("box") if isinstance(row, Mapping) else None
        if not isinstance(box, (list, tuple)) or len(box) != 4 or not all(isinstance(value, int) for value in box):
            continue
        names = _names(str(row.get("kind") or ""), str(row.get("label") or ""))
        if names:
            found.append(Piece(names, *box))
    return tuple(found)


def _names(kind: str, label: str) -> frozenset[str]:
    own = kind.startswith("piece:")
    kind = kind.removeprefix("piece:").casefold()
    if not own and kind in _CLASS_OF:
        return frozenset({_CLASS_OF[kind]})
    last = (re.findall(r"[a-z]+", label.casefold()) or [""])[-1]
    return frozenset(_CLASS_OF[word] for word in (last, kind, kind.rsplit("_", 1)[-1]) if word in _CLASS_OF)


def posts(activity: str, role: str, pieces: Sequence[Piece], free: Sequence[Cell], *,
          door: Cell | None = None) -> list[Cell]:
    """The squares somebody doing ``activity``, and who is ``role``, may be at in a room of ``pieces``, in reading
    order; none when nothing speaks for a piece the room has."""
    open_squares = set(free)
    named = [piece for piece in pieces if _named(activity, piece)]
    if named:
        works = bool(_KEEPS.search(activity) or _BEHIND.search(activity)) or any(work and doing.search(activity) for doing, _, work in _DOINGS)
        if squares := _around(named, open_squares, works=works):
            return squares
    for pattern, kinds, works in _DOINGS:
        if pattern.search(activity):
            return _first(kinds, pieces, open_squares, works=works)
    if _OFF_DUTY.search(activity):
        return _first(_SEATS, pieces, open_squares, works=False)
    if door is not None and (_WATCHES.search(activity) or _WATCHES.search(role)):
        inside = (door[0], door[1] - 1)  # by the way in, out of the way of whoever comes through it
        return sorted((square for square in open_squares if square[0] != door[0]
                       and max(abs(square[0] - inside[0]), abs(square[1] - inside[1])) <= DOOR_REACH), key=_reading)
    for pattern, kinds in _ROLES:
        if pattern.search(role):  # a merchant spending the evening at an inn is before its bar, not behind it
            works = kinds is _ROLES[0][1] or not activity or _AT_WORK.search(activity) is not None
            return _first(kinds, pieces, open_squares, works=works)
    if _KEEPS.search(activity) or _KEEPER.search(role):
        return _first(("counter", "stall", "desk"), pieces, open_squares, works=True)
    return []


def seats(pieces: Sequence[Piece], free: Sequence[Cell]) -> list[Cell]:
    """Where a room's crowd gathers: about its tables, benches and pews, and before its counters and stalls."""
    return _around([piece for piece in pieces if piece.names & {*_SEATS, "stall"}], set(free), works=False)


def _named(activity: str, piece: Piece) -> bool:
    nouns = [noun for name in piece.names for noun in _NOUNS[name] if "_" not in noun]
    return bool(nouns) and re.search(rf"{_AT}(?:{'|'.join(nouns)})\b", activity, re.IGNORECASE) is not None


def _first(kinds: Sequence[str], pieces: Sequence[Piece], open_squares: set[Cell], *, works: bool) -> list[Cell]:
    if kinds is _SEATS:  # any seat will do: the whole room's
        return _around([piece for piece in pieces if piece.names & set(kinds)], open_squares, works=works)
    for kind in kinds:
        if squares := _around([piece for piece in pieces if kind in piece.names], open_squares, works=works):
            return squares
    return []


def _around(pieces: Sequence[Piece], open_squares: set[Cell], *, works: bool) -> list[Cell]:
    """The squares beside ``pieces``: behind them for whoever works there, before them for whoever doesn't, and
    whichever there are when only one side is open."""
    behind, before = set[Cell](), set[Cell]()
    for piece in pieces:
        far, near = piece.beside(open_squares)
        behind.update(far)
        before.update(near)
    chosen = (behind or before) if works else (before or behind)
    return sorted(chosen, key=_reading)


def _reading(square: Cell) -> tuple[int, int]:
    return square[1], square[0]


__all__ = ["DOOR_REACH", "Piece", "pieces_of", "posts", "seats"]
