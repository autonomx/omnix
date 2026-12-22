"""Gear (docs/rpg/design/gear-and-items.md, sections 2 to 4 and 10): an item's kind, and the numbers it is made with.

A pure module. An item's ``kind`` is a closed list (``KINDS``), found from what the author wrote, its type and the
words of its name (``classify``); the kind decides the numbers. An item's numbers are read from its slot's budget band
at its level (``rules/budgets.py``): its rarity, a "+N" in its name and its upgrade tiers set its place in the band
(``position``), its kind an offset. An instance's snapshot (``snapshot``) holds what play reads: a progression table,
a row per band of wearer levels (``row_for``), and its value; its id (``instance_id``) is made from it, so two
instances share an id only when they are the same.

No world's names are here: the words are the engine's generic ones, and a world adds its own (``item_words``,
``item_types``, ``item_rarities``, kept in its world model's ``gear_words``).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

# --- Kinds -----------------------------------------------------------------------------------------------------------

WEAPON, BODY, SHIELD, HELM, CLOAK, JEWEL, TOOL = "weapon", "body", "shield", "helm", "cloak", "jewel", "tool"
USED_UP, PLAIN = "used_up", "plain"  # eaten, drunk or spent; no mechanics at all
HANDLING = ("two_handed", "slow", "crushing", "ranged", "thrown")


@dataclass(frozen=True)
class Kind:
    """A kind's mechanical role: its family, where it is worn (its slot), its place in the band (its offset) and, for a
    weapon, how low its least damage is (its ratio), its accuracy, range and handling; for what is worn, its share
    of the slot's armour band, the first level it is made at and its other numbers."""

    name: str
    family: str
    slot: str = ""
    offset: float = 0.0
    ratio: float = 0.4
    accuracy: int = 0
    range: int = 1
    handling: tuple[str, ...] = ()
    share: float = 0.0
    first_level: int = 1
    words: tuple[str, ...] = ()
    stealth_penalty: int = 0
    initiative: int = 0


_KINDS: tuple[Kind, ...] = (
    # Weapons: their numbers from the main hand's band, written for a blow of four points; a kind's price, not its
    # damage, makes it light or heavy (action-points.md, 3: ``rules/combat/points.py``).
    Kind("knife", WEAPON, "main_hand", 0.0, 0.34, 0, 1, (), words=("knife", "dagger", "dirk", "stiletto", "shiv")),
    Kind("blade", WEAPON, "main_hand", 0.0, 0.4, 0, 1, (), words=(
        "sword", "sabre", "saber", "blade", "falchion", "cutlass", "longsword", "shortsword", "scimitar", "rapier",
        "hand axe", "hatchet")),
    Kind("heavy", WEAPON, "main_hand", 0.0, 0.34, 0, 1, ("two_handed", "slow"), words=(
        "axe", "greataxe", "maul", "hammer", "warhammer", "greatsword", "halberd")),
    Kind("blunt", WEAPON, "main_hand", 0.0, 0.4, 0, 1, ("crushing",), words=(
        "mace", "club", "cudgel", "flail", "staff", "quarterstaff", "baton")),
    Kind("polearm", WEAPON, "main_hand", 0.0, 0.35, 0, 2, ("two_handed",), words=(
        "spear", "pike", "glaive", "trident", "lance")),
    Kind("bow", WEAPON, "main_hand", 0.0, 0.3, 1, 4, ("two_handed", "ranged"), words=(
        "bow", "longbow", "shortbow", "recurve")),
    Kind("crossbow", WEAPON, "main_hand", 0.0, 0.4, 0, 4, ("two_handed", "ranged", "slow"), words=(
        "crossbow", "arbalest")),
    Kind("pistol", WEAPON, "main_hand", 0.0, 0.4, 0, 3, ("ranged",), words=(
        "pistol", "needler", "revolver", "blaster", "sling")),
    Kind("rifle", WEAPON, "main_hand", 0.0, 0.4, 1, 5, ("two_handed", "ranged"), words=("rifle", "carbine", "musket")),
    Kind("thrown", WEAPON, "main_hand", 0.0, 0.3, 0, 3, ("ranged", "thrown"), words=(
        "javelin", "throwing knife", "throwing knives", "dart", "darts")),
    # What is worn: armour from the slot's band, by the kind's share of it.
    Kind("light_armour", BODY, "body", -0.5, share=1.0, first_level=1, words=(
        "leather", "padded", "gambeson", "jacket", "vest", "leathers", "jerkin")),
    Kind("medium_armour", BODY, "body", 0.0, share=1.0, first_level=3, stealth_penalty=1, words=(
        "mail", "chainmail", "scale", "brigandine", "half-plate", "hauberk", "cuirass")),
    Kind("heavy_armour", BODY, "body", 0.5, share=1.0, first_level=4, stealth_penalty=2, initiative=-1, words=(
        "plate", "full plate")),
    Kind("shield", SHIELD, "off_hand", -0.5, share=0.15, words=("shield", "buckler")),
    Kind("helm", HELM, "head", 0.0, share=0.2, words=("helm", "helmet", "hood", "cap", "coif")),
    Kind("cloak", CLOAK, "cloak", words=("cloak", "mantle", "cape", "coat")),
    Kind("ring", JEWEL, "ring", words=("ring", "band", "signet")),
    Kind("amulet", JEWEL, "ring", words=("amulet", "pendant", "charm", "talisman", "necklace")),
    # Tools: held to hand (the tool slot), no numbers of their own.
    Kind("lockpicks", TOOL, "tool", words=("lockpicks", "lockpick", "picks", "thieves' tools")),
    Kind("rope", TOOL, "tool", words=("rope", "grapnel", "grappling hook")),
    Kind("spyglass", TOOL, "tool", words=("spyglass", "telescope", "lens", "binoculars")),
    Kind("book", TOOL, "tool", words=("book", "tome", "codex", "grimoire", "journal", "manual")),
    Kind("focus", TOOL, "tool", words=("focus", "crystal", "wand", "orb", "rod", "holy symbol")),
    Kind("compass", TOOL, "tool", words=("compass",)),
    Kind("light", TOOL, "tool", words=("torch", "lantern", "lamp", "flashlight", "candle")),
    Kind("healer_kit", TOOL, "tool", words=("healer kit", "healer's kit", "medkit", "field kit")),
    Kind("instrument", TOOL, "tool", words=("lute", "flute", "drum", "horn", "fiddle", "harp", "instrument")),
    # Things used up.
    Kind("potion", USED_UP, words=("potion", "elixir", "tonic", "draught", "philter", "healing")),
    Kind("food", USED_UP, words=("bread", "ration", "rations", "jerky", "meal", "cheese", "stew", "apple")),
    Kind("drink", USED_UP, words=("ale", "wine", "water", "beer", "tea")),
    Kind("herb", USED_UP, words=("herb", "herbs", "root", "leaf")),
    Kind("bomb", USED_UP, words=("bomb", "grenade", "flask of oil")),
    # What treats (disease-and-medicine.md, 5): used by health's rule.
    Kind("bandage", USED_UP, words=("bandage", "bandages")),
    Kind("splint", USED_UP, words=("splint", "splints")),
    Kind("remedy", USED_UP, words=("remedy", "remedies")),
    # No mechanics.
    Kind("quest", PLAIN), Kind("material", PLAIN), Kind("trophy", PLAIN), Kind("curio", PLAIN),
    # Shots (ammunition.md): their type is the definition's, their count the stack's.
    Kind("ammunition", PLAIN),
    # Trade goods (world-economy.md): reserved, only by an authored kind; no numbers. A made seller's plain goods (the
    # type ``goods``) stay curios (Q-29). A definition may carry ``goods_group``, kept as written.
    Kind("goods", PLAIN),
)
KINDS: dict[str, Kind] = {kind.name: kind for kind in _KINDS}

_WEAPONS = tuple(kind.name for kind in _KINDS if kind.family == WEAPON)
_BODY = tuple(kind.name for kind in _KINDS if kind.family == BODY)
_TOOLS = tuple(kind.name for kind in _KINDS if kind.family == TOOL)
_GEAR = tuple(kind.name for kind in _KINDS if kind.slot)
_EVERYTHING = tuple(kind.name for kind in _KINDS if kind.words)


@dataclass(frozen=True)
class _Family:
    kinds: tuple[str, ...]  # the kinds the words choose among
    plain: str  # the kind when no word matches
    warn: bool = True  # nothing matched is worth telling the author


# An item's type, read as the kinds it may be (section 2's table). A type not here is a curio.
_TYPES: dict[str, _Family] = {
    "weapon": _Family(_WEAPONS, "blade"),
    "armor": _Family((*_BODY, "helm"), "light_armour"), "armour": _Family((*_BODY, "helm"), "light_armour"),
    "shield": _Family(("shield",), "shield", False),
    "clothing": _Family(("cloak", "helm", "light_armour"), "cloak"),
    "ring": _Family(("ring", "amulet"), "ring"), "amulet": _Family(("amulet", "ring"), "amulet"),
    "jewelry": _Family(("ring", "amulet"), "ring"), "jewellery": _Family(("ring", "amulet"), "ring"),
    "tool": _Family(_TOOLS, "curio"), "quest tool": _Family(_TOOLS, "curio"),
    "gear": _Family(_GEAR, "curio", False),
    **{kind: _Family((), kind, False) for kind in ("potion", "food", "drink", "herb", "bomb", "bandage", "splint",
                                                       "remedy")},
    "meal": _Family((), "food", False),
    **{kind: _Family((), "quest", False) for kind in ("quest", "credential", "key")},
    "material": _Family((), "material", False), "trophy": _Family((), "trophy", False),
    **{kind: _Family((), "curio", False) for kind in ("goods", "container", "currency", "camp", "augment")},
    "ammunition": _Family((), "ammunition", False),
    # A row with no type, or a loose one (a legacy row, a starter label the kit does not know): its name says what
    # it is, things used up included, as the item rule read such rows before (a "Healing Draught" is drunk).
    **{kind: _Family(_EVERYTHING, "curio", False) for kind in ("", "misc", "consumable", "item", "trinket", "other")},
}
# A slot an authored block names, read as the kinds worn there.
_SLOT_KINDS: dict[str, _Family] = {
    "main_hand": _Family(_WEAPONS, "blade"), "body": _Family(_BODY, "light_armour"),
    "off_hand": _Family(("shield",), "shield", False), "head": _Family(("helm",), "helm", False),
    "cloak": _Family(("cloak",), "cloak", False), "ring": _Family(("ring", "amulet"), "ring"),
    "tool": _Family(_TOOLS, "lockpicks"),
}
SLOT_NAMES = {"weapon": "main_hand", "main hand": "main_hand", "main_hand": "main_hand", "off hand": "off_hand",
              "off_hand": "off_hand", "shield": "off_hand", "body": "body", "armor": "body", "armour": "body",
              "chest": "body", "head": "head", "helm": "head", "cloak": "cloak", "back": "cloak", "ring": "ring",
              "neck": "ring", "amulet": "ring", "tool": "tool", "gear": "tool"}


def kind_of(name: str) -> Kind:
    return KINDS.get(name) or KINDS["curio"]


def slot_of(kind: str) -> str:
    return kind_of(kind).slot


def used_up(kind: str) -> bool:
    return kind_of(kind).family == USED_UP


def owes_price(kind: str) -> bool:
    """Whether one of this kind costs points in a fight each time: a weapon, or what is used up (action-points.md, 3)."""
    return kind_of(kind).family in {WEAPON, USED_UP}


def plain(kind: str) -> bool:
    return kind_of(kind).family == PLAIN


# --- Words -----------------------------------------------------------------------------------------------------------

_EDGES = "\"'`.,;:!?()[]{}<>“”‘’*_/\\|"
_PLUS = re.compile(r"^\+(\d{1,2})$")
_HEAD_ENDS = ("of", "from", "with")


def tokens(text: str) -> list[str]:
    """``text`` as matching reads it: case-folded, split on whitespace; a hyphenated word one token; a trailing
    possessive dropped ("trickster's": "trickster"); punctuation at a token's edges dropped, and a last "+N"."""
    raw = str(text or "").casefold().split()
    if raw and _PLUS.match(raw[-1]):
        raw = raw[:-1]
    out = []
    for word in raw:
        word = word.strip(_EDGES)
        for possessive in ("'s", "’s"):
            if word.endswith(possessive):
                word = word[: -len(possessive)]
        word = word.strip(_EDGES)
        if word:
            out.append(word)
    return out


def plus_of(name: str) -> int:
    """The "+N" an item's name ends with (0 without)."""
    raw = str(name or "").split()
    found = _PLUS.match(raw[-1]) if raw else None
    return int(found.group(1)) if found else 0


def _phrase(word: str) -> tuple[str, ...]:
    return tuple(tokens(word))


@dataclass(frozen=True)
class Match:
    kind: str
    start: int
    length: int


def _matches(words: list[str], lexicon: Iterable[tuple[str, str]], allowed: tuple[str, ...]) -> list[Match]:
    found = []
    for phrase_text, kind in lexicon:
        if kind not in allowed:
            continue
        phrase = _phrase(phrase_text)
        size = len(phrase)
        if not size:
            continue
        found += [Match(kind, start, size) for start in range(len(words) - size + 1)
                  if tuple(words[start:start + size]) == phrase]
    return found


def _best(words: list[str], found: list[Match]) -> Match | None:
    """The longest phrase wins; of two as long, the last before "of", "from" or "with" (a name's head comes there),
    else the first after it."""
    if not found:
        return None
    longest = max(match.length for match in found)
    found = [match for match in found if match.length == longest]
    head = next((index for index, word in enumerate(words) if word in _HEAD_ENDS), len(words))
    before = [match for match in found if match.start + match.length <= head]
    return max(before, key=lambda match: match.start) if before else min(found, key=lambda match: match.start)


def _engine_lexicon() -> list[tuple[str, str]]:
    return [(word, kind.name) for kind in _KINDS for word in kind.words]


_ENGINE_LEXICON = _engine_lexicon()


def _world_lexicon(world_words: Mapping[str, Any]) -> list[tuple[str, str]]:
    """A world's own words: a word to a kind, or to a kind in each family ("staff": a focus and a blunt weapon)."""
    out = []
    for word, kinds in (world_words or {}).items():
        for kind in ([kinds] if isinstance(kinds, str) else kinds if isinstance(kinds, (list, tuple)) else ()):
            if str(kind) in KINDS:
                out.append((str(word), str(kind)))
    return out


@dataclass(frozen=True)
class Classified:
    """An item's kind, the words of its name that found it (not read again for a property), and what the author is
    told about it."""

    kind: str
    span: tuple[int, int] = (0, 0)
    warnings: tuple[str, ...] = ()


def classify(name: str, *, type_word: str = "", authored_kind: str = "", slot: str = "",
             world_types: Mapping[str, Any] | None = None, world_words: Mapping[str, Any] | None = None) -> Classified:
    """An item's kind (section 2): an authored kind; else the family an authored slot or the type gives, read through
    the world's type words first; then the words of its name inside that family, the world's before the engine's;
    else the family's plain kind."""
    warnings: list[str] = []
    authored = str(authored_kind or "").strip().casefold()
    if authored in KINDS:
        return Classified(authored)
    if authored:
        warnings.append(f"no kind {authored!r}; read from its type and name")
    family = _SLOT_KINDS.get(SLOT_NAMES.get(str(slot or "").strip().casefold().replace("_", " "), "")
                             or str(slot or "").strip().casefold())
    if family is None:
        written = str(type_word or "").strip().casefold()
        mapped = str((world_types or {}).get(written) or "").strip().casefold()
        if mapped in KINDS:
            return Classified(mapped, warnings=tuple(warnings))
        family = (_TYPES.get(mapped) if mapped else None) or _TYPES.get(written)
        if family is None:
            return Classified("curio", warnings=(*warnings, f"no type {written!r}: kept as a curio"))
    if not family.kinds:
        return Classified(family.plain, warnings=tuple(warnings))
    words = tokens(name)
    world = _world_lexicon(world_words or {})
    skipped = [word for word, kind in world if kind not in family.kinds and _matches(words, [(word, kind)], (kind,))]
    found = _best(words, _matches(words, world, family.kinds)) or _best(words, _matches(words, _ENGINE_LEXICON,
                                                                                        family.kinds))
    warnings += [f"the world's word {word!r} names a kind outside its type" for word in skipped]
    if found is None:
        if family.warn:
            warnings.append(f"no word of its name names a kind: read as {family.plain}")
        return Classified(family.plain, warnings=tuple(warnings))
    return Classified(found.kind, (found.start, found.start + found.length), tuple(warnings))


# --- Rarity and position ---------------------------------------------------------------------------------------------

RARITIES = ("common", "uncommon", "rare", "epic", "legendary")
RARITY_STEPS = {"common": 0, "uncommon": 1, "rare": 1, "epic": 2, "legendary": 3}
RARITY_LEVEL = {"common": 1, "uncommon": 3, "rare": 6, "epic": 10, "legendary": 15}
MAX_TIERS = 5


def rarity_of(word: str, world_rarities: Mapping[str, Any] | None = None) -> tuple[str, bool, bool]:
    """(rarity, unique, known): a world's own rarity word read through its map; ``unique`` is legendary and unique;
    an unknown word reads as common (``known`` False, which the author is told)."""
    written = str(word or "").strip().casefold()
    mapped = str((world_rarities or {}).get(written) or written).strip().casefold()
    if mapped == "unique":
        return "legendary", True, True
    if mapped in RARITY_STEPS:
        return mapped, False, True
    return "common", False, not written


def own_level(rarity: str, authored_level: Any = None) -> int:
    """A definition's own level: its authored level, else its rarity's default."""
    if isinstance(authored_level, int) and not isinstance(authored_level, bool) and authored_level >= 1:
        return min(30, authored_level)
    return RARITY_LEVEL.get(rarity, 1)


def position(rarity: str, plus: int = 0, tiers: int = 0) -> float:
    """An item's place in its band: common at the middle, legendary at 0.875, upgrades to the top."""
    steps = RARITY_STEPS.get(rarity, 0) + max(0, int(plus)) + max(0, int(tiers))
    return min(1.0, 0.5 + steps / 8)


def round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


# --- Numbers ---------------------------------------------------------------------------------------------------------

BandOf = Callable[[int, str], Any]  # (level, slot) -> the slot's ItemBudget at that level
def combat_bonus_most(level: int) -> int:
    """The combat bonus band's top at ``level`` (``rules/budgets.bonus_most``; ``inventions._item``'s cap too)."""
    from app.apps.rpg.rules.budgets import bonus_most

    return bonus_most(level, "combat")


def numbers(kind_name: str, level: int, place: float, band_of: BandOf) -> dict[str, int]:
    """What ``kind_name`` fights with at ``level``, at ``place`` in its band (section 4)."""
    kind = kind_of(kind_name)
    q = max(0.0, min(1.0, place + kind.offset))
    if kind.family == WEAPON:
        band = getattr(band_of(level, kind.slot), "damage_max", None)
        low, high = (band.low, band.high) if band is not None else (1, 2)
        most = max(1, round_half_up(low + (high - low) * q))
        least = min(most, max(1, round_half_up(most * kind.ratio)))
        stats = {"damage_min": least, "damage_max": most, "accuracy_bonus": kind.accuracy, "range": kind.range}
        if "slow" in kind.handling:
            stats["initiative_bonus"] = -1
        if "crushing" in kind.handling:
            stats["armor_pierce"] = 1
        return stats
    stats: dict[str, int] = {}
    if kind.share:
        band = getattr(band_of(level, kind.slot), "armor", None)
        low, high = (band.low, band.high) if band is not None else (0, 0)
        armour = round_half_up(kind.share * (low + (high - low) * q))
        if kind.name == "light_armour":
            armour = max(1, armour)
        stats["armor"] = armour
    if kind.name == "shield":
        stats["defense_bonus"] = 2 if place >= 0.75 else 1
    if kind.stealth_penalty:
        stats["stealth_penalty"] = kind.stealth_penalty
    if kind.initiative:
        stats["initiative_bonus"] = kind.initiative
    return stats


_CEILINGS = ("damage_min", "damage_max", "accuracy_bonus", "armor", "defense_bonus")


def clamp_authored(kind_name: str, level: int, authored: Mapping[str, Any], band_of: BandOf) -> tuple[dict[str, int], list[str]]:
    """An author's numbers as full strength at ``level``: kept to the slot's band and the bonus band (never raised),
    and what the author is told (clamped, or under the band's low)."""
    kind = kind_of(kind_name)
    told: list[str] = []
    stats = {key: int(value) for key, value in authored.items()
             if key in _CEILINGS and isinstance(value, (int, float)) and not isinstance(value, bool)}
    if not stats:
        return {}, told
    budget = band_of(level, kind.slot) if kind.slot else None
    damage, armour = getattr(budget, "damage_max", None), getattr(budget, "armor", None)
    if damage is not None and "damage_max" in stats:
        if stats["damage_max"] > damage.high:
            told.append(f"damage {stats['damage_max']} is over level {level}'s {damage.low}-{damage.high}")
            stats["damage_max"] = damage.high
        elif stats["damage_max"] < damage.low:
            told.append(f"damage {stats['damage_max']} is under level {level}'s {damage.low}-{damage.high}")
    if "damage_min" in stats:
        stats["damage_min"] = max(1, min(stats["damage_min"], stats.get("damage_max", stats["damage_min"])))
    if "armor" in stats:
        most = round_half_up(max(kind.share, 0.15 if kind.name == "shield" else 0) * armour.high) if armour else 0
        if stats["armor"] > most:
            told.append(f"armour {stats['armor']} is over level {level}'s {most}")
            stats["armor"] = most
    bonus = combat_bonus_most(level)
    for key in ("accuracy_bonus", "defense_bonus"):
        if key in stats and stats[key] > bonus:
            told.append(f"{key.replace('_', ' ')} {stats[key]} is over level {level}'s {bonus}")
            stats[key] = bonus
    return stats, told


def _lesser(computed: Mapping[str, int], authored: Mapping[str, int]) -> dict[str, int]:
    return {**computed, **{key: min(int(computed.get(key, value)), value) for key, value in authored.items()}}


def _greater(row: Mapping[str, int], floor: Mapping[str, int]) -> dict[str, int]:
    return {**row, **{key: max(int(row.get(key, value)), value) for key, value in floor.items()}}


def progression(kind_name: str, level: int, place: float, band_of: BandOf, *,
                authored: Mapping[str, int] | None = None, floor: Mapping[str, int] | None = None,
                properties: Iterable[str] = ()) -> list[dict[str, Any]]:
    """The progression table (section 4, Q-213): for each wearer level from 1 to the item's, its numbers at that
    level, at the same place; equal rows kept as one band of levels. An authored item's rows are the lesser of these
    and its own numbers, the last its own; ``floor`` raises every row to at least it (the upgrade: no piece is
    weaker than it was). A row holds its properties' strengths for that level (``bonuses``, section 5)."""
    from app.apps.rpg.rules.interactions import gear_properties

    level = max(1, int(level))
    props = tuple(properties)
    steps = gear_properties.steps_of(place)
    rows: list[dict[str, Any]] = []
    for wearer in range(1, level + 1):
        stats = numbers(kind_name, wearer, place, band_of)
        if authored:
            stats = {**stats, **authored} if wearer == level else _lesser(stats, authored)
        if floor:
            stats = _greater(stats, floor)
        bonuses = gear_properties.strengths(props, kind_name, wearer, steps) if props else {}
        if rows and rows[-1]["stats"] == stats and rows[-1].get("bonuses", {}) == bonuses:
            rows[-1]["to"] = wearer
        else:
            rows.append({"from": wearer, "to": wearer, "stats": stats, **({"bonuses": bonuses} if bonuses else {})})
    return rows


def row_for(gear: Mapping[str, Any], wearer_level: int) -> dict[str, int]:
    """The numbers a piece fights with for a wearer of ``wearer_level``: its table's row for that level (the last row
    above the item's own level). Nothing else is read."""
    return {str(key): int(value) for key, value in dict(_row(gear, wearer_level).get("stats") or {}).items()}


def bonuses_for(gear: Mapping[str, Any], wearer_level: int) -> dict[str, int]:
    """Its properties' strengths for a wearer of ``wearer_level``, from the same row (section 5)."""
    return {str(key): int(value) for key, value in dict(_row(gear, wearer_level).get("bonuses") or {}).items()}


def _row(gear: Mapping[str, Any], wearer_level: int) -> Mapping[str, Any]:
    rows = [row for row in gear.get("table") or () if isinstance(row, Mapping)]
    if not rows:
        return {}
    level = max(1, int(wearer_level))
    for row in rows:
        if int(row.get("from") or 1) <= level <= int(row.get("to") or 1):
            return row
    return rows[-1] if level > int(rows[-1].get("to") or 1) else rows[0]


# --- Value -----------------------------------------------------------------------------------------------------------

def value_at(slot: str, level: int, place: float, band_of: BandOf) -> int:
    """A value from the slot's price band at ``level`` and ``place`` (a slotless thing reads the tool band)."""
    band = band_of(level, slot or "tool").price_copper
    return max(1, round_half_up(band.low + (band.high - band.low) * max(0.0, min(1.0, place))))


# --- Snapshots and ids -----------------------------------------------------------------------------------------------

def fingerprint(snapshot: Mapping[str, Any]) -> str:
    """sha256 of the snapshot without its fingerprint, as JSON with sorted keys and compact separators; 12 hex."""
    body = {key: value for key, value in snapshot.items() if key != "fingerprint"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


def instance_id(snapshot: Mapping[str, Any]) -> str:
    """Gear and tools: ``<definition>@<level>~<fingerprint>``; things used up: ``<definition>~<fingerprint>``; things
    with no mechanics and refillable things: the definition id."""
    definition_id = str(snapshot.get("definition_id") or "")
    kind = kind_of(str(snapshot.get("kind") or ""))
    if snapshot.get("refillable") or kind.family == PLAIN or not snapshot.get("fingerprint"):
        return definition_id
    if kind.family == USED_UP:
        return f"{definition_id}~{snapshot['fingerprint']}"
    return f"{definition_id}@{int(snapshot.get('level') or 1)}~{snapshot['fingerprint']}"


@dataclass(frozen=True)
class Made:
    """What an instance is made from: its definition's id, kind, rarity, uniqueness, own level, the "+N" its name
    ends in, authored numbers and price; and its level, upgrade tiers, the price it was bought at, and the numbers
    no row may fall under (the upgrade's floor)."""

    definition_id: str
    kind: str
    rarity: str = "common"
    unique: bool = False
    level: int = 1
    plus: int = 0
    tiers: int = 0
    authored: Mapping[str, int] = field(default_factory=dict)
    price: int = 0  # the definition's authored price, in copper
    paid: int = 0  # what an offer asked for it (its own price, before any modifier)
    floor: Mapping[str, int] = field(default_factory=dict)
    refillable: bool = False
    table: tuple[Mapping[str, Any], ...] = ()  # a legacy row's one-row table, kept as it is
    properties: tuple[str, ...] = ()  # its definition's (section 5), ``unique`` among them for a unique piece
    material: str = ""  # a weapon's, for what resists it
    use: str = ""  # a used-up thing's effect (section 8)
    points: int = 0  # what one blow, shot or use of it costs in a fight, as its author wrote it (action-points.md, 3)
    a_turn: int = 0  # how often a turn holds it, as its author wrote it
    ammunition: str = ""  # shots' type (ammunition.md, 2)


def snapshot(made: Made, band_of: BandOf) -> dict[str, Any]:
    """An instance's snapshot (section 10): what play reads, and its fingerprint."""
    kind = kind_of(made.kind)
    if made.refillable or kind.family == PLAIN:
        return {"definition_id": made.definition_id, "kind": kind.name,  # a plain unique says so: it is made once
                **({"refillable": True} if made.refillable else {}), **({"unique": True} if made.unique else {}),
                **({"ammunition": made.ammunition} if made.ammunition else {})}
    place = position(made.rarity, made.plus, made.tiers)
    out: dict[str, Any] = {"definition_id": made.definition_id, "kind": kind.name, "rarity": made.rarity}
    if kind.family == USED_UP:
        out["value"] = made.paid or made.price or value_at("", own_level(made.rarity), place, band_of)
        if made.use:
            from app.apps.rpg.rules.interactions.gear_uses import amounts

            out["use"] = amounts(made.use, made.rarity)
    else:
        level = max(int(made.level), kind.first_level)
        authored: dict[str, int] = {}
        if made.table:
            table = [dict(row) for row in made.table]
        else:
            authored, _ = clamp_authored(kind.name, level, made.authored, band_of)
            table = progression(kind.name, level, place, band_of, authored=authored, floor=made.floor,
                                properties=made.properties)
        out.update(level=level, slot=kind.slot, handling=list(kind.handling), table=table, position=place,
                   offset=kind.offset, tiers=int(made.tiers),
                   value=made.paid or made.price or value_at(kind.slot, level, place, band_of))
        if authored:
            out["authored"] = authored
        if made.floor:
            out["floor"] = dict(made.floor)
        if made.plus:
            out["plus"] = int(made.plus)
        if made.properties:
            out["properties"] = list(made.properties)
        if made.material:
            out["material"] = made.material
    if made.points and owes_price(kind.name):
        out["points"] = int(made.points)
    if made.a_turn and kind.family == USED_UP:
        out["a_turn"] = int(made.a_turn)
    if made.unique:
        out["unique"] = True
    out["fingerprint"] = fingerprint(out)
    return out


def improved(gear: Mapping[str, Any], band_of: BandOf, *, wearer_level: int) -> dict[str, Any]:
    """A piece one upgrade tier better (EV-5): its place up by 1/8 and every row made again; a legacy one-row table
    (no place) gains +1 at both ends of its damage (armour +1 every second tier), up to the band at the wearer's
    level. A new snapshot, so a new fingerprint and a new id."""
    tiers = int(gear.get("tiers") or 0) + 1
    kind = kind_of(str(gear.get("kind") or ""))
    out = {key: value for key, value in gear.items() if key != "fingerprint"}
    if gear.get("position") is not None:
        level = int(gear.get("level") or 1)
        place = min(1.0, float(gear["position"]) + 1 / 8)
        authored = {str(key): int(value) for key, value in dict(gear.get("authored") or {}).items()}
        if authored:  # an author's numbers gain what the tier adds at the item's level, inside its band
            before, after = numbers(kind.name, level, float(gear["position"]), band_of), numbers(kind.name, level,
                                                                                               place, band_of)
            authored, _ = clamp_authored(kind.name, level, {
                key: value + max(0, int(after.get(key, 0)) - int(before.get(key, 0))) for key, value in authored.items()},
                band_of)
            out["authored"] = authored
        out.update(position=place, tiers=tiers,
                   table=progression(kind.name, level, place, band_of, authored=authored or None,
                                     floor=dict(gear.get("floor") or {}),
                                     properties=[str(prop) for prop in gear.get("properties") or ()]))
    else:
        budget = band_of(wearer_level, kind.slot)
        damage, armour = getattr(budget, "damage_max", None), getattr(budget, "armor", None)
        rows = []
        for row in gear.get("table") or ():
            stats = dict(dict(row).get("stats") or {})
            if "damage_max" in stats:
                stats["damage_max"] = min(stats["damage_max"] + 1, max(stats["damage_max"], damage.high if damage else
                                                                        stats["damage_max"] + 1))
                stats["damage_min"] = min(stats.get("damage_min", 1) + 1, stats["damage_max"])
            if "armor" in stats and tiers % 2 == 0:
                stats["armor"] = min(stats["armor"] + 1, max(stats["armor"], armour.high if armour else stats["armor"] + 1))
            rows.append({**dict(row), "stats": stats})
        out.update(table=rows, tiers=tiers)
    out["fingerprint"] = fingerprint(out)
    return out


def is_gear(row: Mapping[str, Any]) -> bool:
    """Whether a row is a made instance (it carries a snapshot)."""
    return isinstance(row.get("gear"), Mapping) and bool(row["gear"].get("kind"))


__all__ = ["BODY", "CLOAK", "Classified", "HANDLING", "HELM", "JEWEL", "KINDS", "Kind", "MAX_TIERS", "Made", "PLAIN",
           "RARITIES", "RARITY_LEVEL", "SHIELD", "SLOT_NAMES", "TOOL", "USED_UP", "WEAPON", "bonuses_for", "classify",
           "clamp_authored", "combat_bonus_most", "fingerprint", "improved", "instance_id", "is_gear", "kind_of",
           "numbers", "owes_price", "own_level", "plain", "plus_of", "position", "progression", "rarity_of", "round_half_up",
           "row_for", "slot_of", "snapshot", "tokens", "used_up", "value_at"]
