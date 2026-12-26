"""Gear properties (docs/rpg/design/gear-and-items.md, section 5): a closed list, which kinds may carry which, how many
an item has and where each comes from, and how strong each is for a wearer of a level. Pure.

A property comes from what the author wrote (kept, after the compatibility table), else from the words of the item's
name and then its effect sentence (a world's own words first), up to its rarity's count, else from a pick seeded by
the world and the definition, fixed when the world model is built. Its strength is the table's, clamped by the bonus
band at the wearer's level (``rules/budgets.bonus_most``); on a cloak, ring or amulet every two steps of the item's
place add one to its first property with a number. ``reserve`` raises a pool's factor by a tenth at every level;
``material`` and ``unique`` are what a piece is, never a bonus.

No world's names are here: a world adds its own words (``property_words``) and materials (``item_materials``) in its
world model's ``gear_words``. ``points`` (action-points.md, 2), a ward against an illness that spreads
(``wards:<kind>``: disease-and-medicine.md, 7) and a resistance to a kind of harm (``resists:<kind>``: professions.md,
5.3) are the author's, or a special material's, alone: no words give them, none is picked.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.rules.budgets import bonus_most
from app.apps.rpg.rules.illness_kits import KITS, SPREADS
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.rules.powers.harm import KINDS


@dataclass(frozen=True)
class Property:
    """A property: what it adds to (a combat stat, checks, or a pool's reserve), its table value, the words that give
    it, and whether the bonus band holds it (``kind``: combat, checks, reserve, or none for what a piece is)."""

    name: str
    kind: str  # "combat", "checks", "reserve", "points", "ward", "resist" or "" (material, unique)
    value: int = 0
    stat: str = ""  # a combat stat (accuracy_bonus, initiative_bonus, defense_bonus)
    checks: tuple[str, ...] = ()  # the checks it helps
    words: tuple[str, ...] = ()


_CHECK_WORDS: dict[str, tuple[str, ...]] = {
    "persuade": ("silver-tongued", "honeyed", "eloquent"),
    "intimidate": ("dread", "fearsome", "grim"),
    "deceive": ("trickster", "false-faced"),
    "haggle": ("merchant", "haggler"),
    "climb": ("climber", "gecko"),
    "pick_lock": ("picker", "burglar"),
    "recall_lore": ("scholar", "sage", "lorekeeper"),
}
POINTS = "points"  # a point more in the wearer's every turn of a fight
WARDS = tuple(f"wards:{name}" for name, kit in KITS.items() if kit.spread in SPREADS)  # halves the chance to catch it
RESISTS = tuple(f"resists:{kind}" for kind in KINDS)  # its wearer takes half of that harm (professions.md, 5.3)
_AUTHORED_ONLY = frozenset({POINTS, *WARDS, *RESISTS})
_TABLE: tuple[Property, ...] = (
    Property("keen", "combat", 1, stat="accuracy_bonus", words=("keen", "true", "sure", "hawk")),
    Property("swift", "combat", 2, stat="initiative_bonus", words=("swift", "quick", "wind", "fleet")),
    Property("warding", "combat", 1, stat="defense_bonus", words=("warding", "guardian", "aegis")),
    Property("quiet", "checks", 2, checks=("sneak",), words=("owl", "shadow", "silent", "quiet", "whisper")),
    Property("sense", "checks", 2, checks=("notice", "search"), words=("keen senses", "senses", "eye", "watchful")),
    *(Property(f"check:{check}", "checks", 2, checks=(check,), words=words) for check, words in _CHECK_WORDS.items()),
    Property("reserve:mana", "reserve", 10, words=("wellspring", "arcane", "mana")),
    Property("reserve:stamina", "reserve", 10, words=("enduring", "tireless", "stalwart")),
    Property(POINTS, "points", 1),
    *(Property(name, "ward", 1) for name in WARDS),
    *(Property(name, "resist", 1) for name in RESISTS),
    Property("unique", ""),
)
PROPERTIES: dict[str, Property] = {prop.name: prop for prop in _TABLE}
RESERVE_POOLS = ("mana", "stamina")

# The generic materials (Q-215); a world adds its own (``item_materials``). Enemies' ``resists`` read the same list.
MATERIALS = ("iron", "steel", "cold iron", "silver", "bronze", "bone", "wood", "obsidian")

# How many properties code makes for a rarity (authored ones are kept whatever the count).
RARITY_COUNT = {"common": 0, "uncommon": 0, "rare": 1, "epic": 1, "legendary": 2}
_WORN_JEWELLERY = ("cloak", "ring", "amulet")  # no numbers: an uncommon or better one has at least one property
_HELPS = ("lockpicks", "rope", "spyglass", "book", "focus")  # tools a rule reads (section 6)


def _melee(kind: gear.Kind) -> bool:
    return kind.family == gear.WEAPON and "ranged" not in kind.handling


def allowed(kind_name: str, prop: str) -> bool:
    """Whether a kind may carry a property (section 5's compatibility table)."""
    kind = gear.kind_of(kind_name)
    family, name = kind.family, kind.name
    worn = family in {gear.BODY, gear.HELM}
    jewel = family == gear.JEWEL
    if prop.startswith("material:"):
        return family == gear.WEAPON and bool(prop.removeprefix("material:"))
    if prop.startswith("check:"):
        return prop.removeprefix("check:") in _CHECK_WORDS and (worn or name == "cloak" or jewel or family == gear.TOOL)
    if prop.startswith("reserve:"):
        return prop.removeprefix("reserve:") in RESERVE_POOLS and (name == "cloak" or jewel or name == "focus")
    if prop.startswith("wards:"):
        return prop in WARDS and (worn or name == "cloak" or jewel)
    if prop.startswith("resists:"):
        return prop in RESISTS and (worn or family == gear.SHIELD or name == "cloak")
    rules = {
        "keen": family == gear.WEAPON or jewel,
        "swift": family == gear.WEAPON or name in {"light_armour", "cloak"} or jewel,
        "warding": _melee(kind) or worn or family == gear.SHIELD or name == "cloak" or jewel,
        "quiet": name in {"knife", "light_armour", "cloak"} or jewel,
        "sense": family == gear.HELM or name in {"cloak", "spyglass"} or jewel,
        POINTS: worn or family == gear.SHIELD or name == "cloak" or jewel,
        "unique": bool(kind.slot) and family != gear.USED_UP,
    }
    return rules.get(prop, False)


def known(prop: str) -> bool:
    return prop in PROPERTIES or prop.startswith("material:")


def _lexicon(world_words: Mapping[str, Any], materials: Iterable[str]) -> list[tuple[str, str]]:
    """(phrase, property), the world's words and materials before the engine's."""
    world = [(str(word), str(prop)) for word, prop in (world_words or {}).items()
             if known(str(prop)) and str(prop) not in _AUTHORED_ONLY]
    world_materials = [(str(name), f"material:{gear.tokens(str(name)) and ' '.join(gear.tokens(str(name)))}")
                       for name in materials if gear.tokens(str(name))]
    engine = [(word, prop.name) for prop in _TABLE for word in prop.words]
    return [*world, *world_materials, *engine, *((name, f"material:{name}") for name in MATERIALS)]


def _from_words(words: list[str], lexicon: list[tuple[str, str]], kind: str, used: set[int],
                wanted: set[str]) -> list[tuple[str, set[int]]]:
    """Properties the words give, in the order they are written: at each place the longest phrase (the first of the
    lexicon among as long) a kind may carry; a word already used is not read again."""
    found: list[tuple[str, set[int]]] = []
    start = 0
    while start < len(words):
        best: tuple[int, str] | None = None
        for phrase_text, prop in lexicon:
            phrase = gear.tokens(phrase_text)
            size = len(phrase)
            if not size or tuple(words[start:start + size]) != tuple(phrase):
                continue
            if any(index in used for index in range(start, start + size)) or prop in wanted or not allowed(kind, prop):
                continue
            if best is None or size > best[0]:
                best = (size, prop)
        if best is None:
            start += 1
            continue
        size, prop = best
        span = set(range(start, start + size))
        found.append((prop, span))
        wanted.add(prop)
        used |= span
        start += size
    return found


def count_for(kind: str, rarity: str, *, unique: bool = False) -> int:
    """How many properties a piece of a kind and a rarity carries (section 5)."""
    count = RARITY_COUNT.get(rarity, 0) - (1 if unique else 0)
    return max(count, 1) if kind in _WORN_JEWELLERY and rarity != "common" else count


def _picked(kind: str, have: list[str], count: int, seed: str) -> list[str]:
    """``count`` more properties the kind may carry, picked by a hash of ``seed`` (the world and the definition), so a
    world's item has the same ones wherever it is derived."""
    pool = [prop.name for prop in _TABLE if prop.kind and prop.name not in _AUTHORED_ONLY and allowed(kind, prop.name)
            and prop.name not in have]
    out: list[str] = []
    for index in range(max(0, count)):
        if not pool:
            break
        digest = hashlib.sha256(f"gear.property:{seed}:{index}".encode()).digest()
        out.append(pool.pop(int.from_bytes(digest[:4], "big") % len(pool)))
    return out


@dataclass(frozen=True)
class Derived:
    """An item's properties, each with where it came from (authored, words, picked); its material; and what the
    author is told (an authored property dropped)."""

    properties: tuple[tuple[str, str], ...] = ()
    material: str = ""
    dropped: tuple[str, ...] = ()


def derive(*, kind: str, rarity: str, unique: bool, name: str, effect: str = "", authored: Iterable[Any] = (),
           span: tuple[int, int] = (0, 0), world_words: Mapping[str, Any] | None = None,
           materials: Iterable[str] = (), seed: str = "") -> Derived:
    """An item's properties (section 5): the author's (those its kind may carry), then from the words of its name and
    its effect, then a seeded pick, up to its rarity's count; a material from its words (a weapon's); ``unique`` for a
    unique piece."""
    family = gear.kind_of(kind).family
    if family in {gear.USED_UP, gear.PLAIN}:
        return Derived()
    out: list[tuple[str, str]] = []
    dropped: list[str] = []
    material = ""
    for raw in authored or ():
        prop = str(raw or "").strip().casefold()
        if prop.startswith("material:") and allowed(kind, prop):
            material = material or prop.removeprefix("material:")
        elif known(prop) and allowed(kind, prop) and prop not in {name for name, _ in out}:
            out.append((prop, "authored"))
        elif prop:
            dropped.append(prop)
    if unique and allowed(kind, "unique") and "unique" not in {name for name, _ in out}:
        out.append(("unique", "authored" if "unique" in {str(raw).casefold() for raw in authored or ()} else "rarity"))
    bonuses = [prop for prop, _ in out if prop != "unique"]
    count = count_for(kind, rarity, unique=unique)
    no_rule = family == gear.TOOL and kind not in _HELPS
    want = 0 if no_rule else max(0, count - len(bonuses))
    lexicon = _lexicon(world_words or {}, materials)
    have = {prop for prop, _ in out}
    name_words = gear.tokens(name)
    used = set(range(*span))
    for words, taken in ((name_words, used), (gear.tokens(effect), set())):
        for prop, _ in _from_words(words, lexicon, kind, taken, set(have)):
            if prop.startswith("material:"):
                material = material or prop.removeprefix("material:")
                continue
            if want <= 0:
                continue
            out.append((prop, "words"))
            have.add(prop)
            want -= 1
    if want > 0:
        out += [(prop, "picked") for prop in _picked(kind, sorted(have), want, seed)]
    return Derived(tuple(out), material, tuple(dropped))


def strengths(props: Iterable[str], kind_name: str, wearer_level: int, steps: int) -> dict[str, int]:
    """Each property's strength for a wearer of ``wearer_level``: its table value, on a cloak, ring or amulet one more
    every two ``steps`` for its first property with a number, clamped by the bonus band; ``reserve`` its own."""
    kind = gear.kind_of(kind_name)
    out: dict[str, int] = {}
    grown = False
    for name in props:
        prop = PROPERTIES.get(name)
        if prop is None or not prop.kind:
            continue
        value = prop.value
        if prop.kind in {"combat", "checks"} and not grown and kind.name in _WORN_JEWELLERY:
            value += max(0, int(steps)) // 2
            grown = True
        if prop.kind in {"combat", "checks"}:
            value = min(value, bonus_most(wearer_level, prop.kind))
        out[name] = value
    return out


def combat_of(bonuses: Mapping[str, int]) -> dict[str, int]:
    """What properties' strengths add to the combat stats."""
    out: dict[str, int] = {}
    for name, value in bonuses.items():
        prop = PROPERTIES.get(name)
        if prop is not None and prop.kind == "combat":
            out[prop.stat] = out.get(prop.stat, 0) + int(value)
    return out


def checks_of(bonuses: Mapping[str, int]) -> dict[str, int]:
    """What properties' strengths add to each check."""
    out: dict[str, int] = {}
    for name, value in bonuses.items():
        prop = PROPERTIES.get(name)
        if prop is not None and prop.kind == "checks":
            for check in prop.checks:
                out[check] = out.get(check, 0) + int(value)
    return out


def reserve_of(bonuses: Mapping[str, int]) -> dict[str, int]:
    """What properties add to each pool's factor, in hundredths."""
    return {name.removeprefix("reserve:"): int(value) for name, value in bonuses.items() if name.startswith("reserve:")}


def wards_of(bonuses: Mapping[str, int]) -> set[str]:
    """The illnesses a piece's properties ward against."""
    return {name.removeprefix("wards:") for name in bonuses if name.startswith("wards:")}


def resists_of(bonuses: Mapping[str, int]) -> set[str]:
    """The kinds of harm a piece's properties halve."""
    return {name.removeprefix("resists:") for name in bonuses if name.startswith("resists:")}


def steps_of(place: float) -> int:
    """The steps above the middle an item's place stands at (rarity, "+N", tiers)."""
    return max(0, round((float(place) - 0.5) * 8))


__all__ = ["Derived", "MATERIALS", "POINTS", "PROPERTIES", "Property", "RARITY_COUNT", "RESERVE_POOLS",
           "RESISTS", "WARDS", "allowed", "checks_of", "combat_of", "count_for", "derive", "known", "reserve_of", "resists_of", "steps_of", "strengths", "wards_of"]
