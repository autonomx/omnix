"""A person's look (docs/rpg/design/looks.md, Q-283). Pure.

Derived from what the campaign keeps of a person (their name, role and line), seeded by their id, in the world's art
style: the role chooses the outfit and its headwear; the line's words may say their age, hair, beard, headwear or a
mark; the rest is seeded. Pronouns in the line decide only whether a beard is possible; a name decides nothing. An
author's ``look`` is kept choice by choice. The hero's comes from their sheet (``hero_look``). Generic words only
(AL021).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.world.looks import vocabulary as V
from app.apps.rpg.world.looks.seeded import pick, roll

_OUTFIT_WORDS: Mapping[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "village": (
        ("innkeeper", ("innkeeper", "tavern", "tavernkeeper", "barkeep", "barmaid", "inn", "brewer", "cook", "host")),
        ("guard", ("guard", "watch", "watchman", "sentry", "guardsman", "constable", "sheriff", "warden", "gatekeeper")),
        ("soldier", ("soldier", "knight", "captain", "sergeant", "mercenary", "warrior", "veteran", "sellsword")),
        ("priest", ("priest", "priestess", "cleric", "monk", "nun", "acolyte", "abbot", "abbess", "preacher",
                    "oracle", "shrine", "temple")),
        ("mage", ("mage", "wizard", "witch", "sorcerer", "sorceress", "enchanter", "warlock", "magician")),
        ("noble", ("noble", "lord", "lady", "mayor", "baron", "baroness", "duke", "duchess", "count", "countess",
                   "prince", "princess", "king", "queen", "steward", "magistrate", "councillor", "elder")),
        ("smith", ("smith", "blacksmith", "armourer", "armorer", "tinker", "miner", "carpenter", "mason", "cooper",
                   "wheelwright", "tanner", "forge")),
        ("healer", ("healer", "herbalist", "apothecary", "physician", "midwife", "doctor", "surgeon", "nurse")),
        ("scholar", ("scholar", "scribe", "librarian", "sage", "teacher", "alchemist", "clerk", "archivist",
                     "cartographer")),
        ("rogue", ("thief", "rogue", "smuggler", "fence", "spy", "assassin", "bandit", "pickpocket", "informant")),
        ("sailor", ("sailor", "fisher", "fisherman", "fisherwoman", "boatman", "ferryman", "dockhand", "harbour",
                    "harbor", "shipwright")),
        ("hunter", ("hunter", "trapper", "ranger", "woodcutter", "forester", "scout", "huntress", "guide")),
        ("farmer", ("farmer", "herder", "shepherd", "miller", "farmhand", "gardener", "baker", "butcher", "stablehand",
                    "groom")),
        ("merchant", ("merchant", "trader", "shopkeeper", "vendor", "peddler", "banker", "moneylender", "jeweller",
                      "jeweler", "tailor", "seller", "chandler", "grocer")),
    ),
    "cyber": (
        ("bartender", ("bartender", "barkeep", "bar", "cook", "vendor", "chef")),
        ("officer", ("cop", "officer", "police", "detective", "security", "inspector", "patrol")),
        ("enforcer", ("enforcer", "bouncer", "mercenary", "merc", "guard", "soldier", "ganger", "gang", "muscle",
                      "bodyguard", "solo")),
        ("netrunner", ("netrunner", "hacker", "runner", "decker", "coder", "programmer")),
        ("street_doc", ("doctor", "ripperdoc", "medic", "surgeon", "doc", "nurse", "healer")),
        ("corporate", ("corporate", "executive", "exec", "manager", "suit", "banker", "lawyer", "ceo", "director",
                       "mayor", "councillor")),
        ("fixer", ("fixer", "broker", "dealer", "agent", "smuggler", "fence", "trader", "merchant")),
        ("worker", ("mechanic", "worker", "engineer", "technician", "tech", "driver", "courier", "dockworker")),
        ("drifter", ("drifter", "beggar", "scavenger", "nomad", "homeless")),
    ),
}
_FALLBACK_OUTFIT = {"village": "commoner", "cyber": "street"}
# An outfit's usual headwear, and how often it is worn.
_HEADWEAR: Mapping[str, tuple[tuple[str, ...], float]] = {
    "guard": (("helm",), 0.85), "soldier": (("helm",), 0.7), "priest": (("cowl", "circlet"), 0.4),
    "rogue": (("hood",), 0.7), "farmer": (("straw", "cap", "scarf"), 0.6), "sailor": (("cap", "scarf"), 0.6),
    "hunter": (("hood", "cap"), 0.5), "mage": (("hood", "circlet"), 0.5), "noble": (("circlet",), 0.3),
    "innkeeper": (("scarf",), 0.25), "smith": (("scarf", "cap"), 0.3), "commoner": (("cap", "scarf", "hood"), 0.25),
    "enforcer": (("helmet", "visor"), 0.5), "officer": (("cap", "helmet"), 0.6), "netrunner": (("visor", "headset",
                                                                                                  "hood"), 0.7),
    "street": (("hood", "cap", "visor"), 0.35), "drifter": (("hood",), 0.5), "worker": (("cap", "headset"), 0.4),
}
_OUTFIT_COLOURS: Mapping[str, tuple[str, ...]] = {
    "guard": ("slate", "wine", "indigo"), "soldier": ("slate", "brick", "olive"), "priest": ("cream", "bone", "plum"),
    "noble": ("wine", "indigo", "plum", "pine"), "mage": ("indigo", "plum", "teal"), "rogue": ("charcoal", "ink",
                                                                                              "pine"),
    "corporate": ("ink", "charcoal", "white"), "enforcer": ("charcoal", "gunmetal", "brick"),
    "netrunner": ("ink", "indigo", "neon_cyan"), "officer": ("indigo", "slate"),
}
_COMMON_COLOURS = ("brown", "tan", "olive", "rust", "slate", "sand", "moss", "brick", "teal", "ochre")
_ACCESSORY_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("eyepatch", ("eyepatch", "patch", "one-eyed")), ("scar", ("scar", "scarred", "scars")),
    ("spectacles", ("spectacles", "glasses", "bespectacled")), ("pipe", ("pipe",)),
    ("implant", ("implant", "implants", "chrome", "cyberware")), ("optic", ("optic", "optics", "cybereye")),
    ("glow_tattoo", ("tattoo", "tattoos", "tattooed")), ("shades", ("shades", "sunglasses")),
)
_HAIR_COLOUR_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("grey", ("grey", "gray", "greying", "graying", "grizzled")), ("white", ("white-haired", "silver", "snowy")),
    ("red", ("red-haired", "redhead", "ginger")), ("blond", ("blond", "blonde", "fair-haired", "golden-haired")),
    ("black", ("black-haired", "raven")), ("auburn", ("auburn",)),
)


def _words(*texts: Any) -> set[str]:
    return set(re.findall(r"[a-z][a-z-]*", " ".join(_s(text) for text in texts).casefold()))


def outfit_of(role: Any, *, style: str) -> str:
    """The outfit a role's words choose, else the style's plain one."""
    style = V.style_of(style)
    words = _words(role)
    words |= {word[:-1] for word in words if word.endswith("s")}
    return next((outfit for outfit, cues in _OUTFIT_WORDS[style] if words & set(cues)), _FALLBACK_OUTFIT[style])


def person_look(person: Mapping[str, Any], *, key: str, style: str) -> dict[str, Any]:
    """A person's look: their author's where written (each choice checked), else derived."""
    style = V.style_of(style)
    derived = _derived(person, key=key, style=style)
    authored = _d(person.get("look"))
    if not authored:
        return derived
    look = {name: V.kept(authored.get(name), options, derived[name]) for name, options in _choices(style).items()}
    return {**derived, **look, "source": "authored"}


# What the hero's capability or build wears, where their class's name says nothing of it: cues of both styles.
_HERO_CUES: Mapping[str, str] = {
    "combat": "soldier", "warrior": "soldier", "recon": "scout drifter", "ranger": "scout drifter",
    "influence": "trader", "silver_tongue": "trader", "knowledge": "scholar programmer", "support": "healer",
    "technical": "tinker technician", "magic": "mage",
}
# The words of the player's own story that can only be about a person's looks, so a place or a thing in it ("the old
# mill", "a big city") never ages or fattens the hero.
_HERO_LINE_WORDS = frozenset({
    "bald", "beard", "bearded", "grizzled", "scar", "scarred", "eyepatch", "one-eyed", "spectacles", "bespectacled",
    "tattooed", "burly", "muscular", "brawny", "wiry", "gaunt", "slender", "portly", "white-haired", "red-haired",
    "redhead", "fair-haired", "golden-haired", "black-haired", "auburn", "hooded", "cloaked",
})


# What another drawing of the hero may change: their face and what they put on over it. Their class dresses them.
_FACE = ("skin", "hair", "hair_colour", "beard", "build", "age", "colour", "trim", "headwear", "accessory")


def hero_look(sheet: Mapping[str, Any], *, style: str, drawing: int = 0) -> dict[str, Any]:
    """The hero's look, from their sheet, the same on every surface: dressed by their class, else by what they are
    good at; their pronouns as any line's; and what the player's own words say of their looks. Their name is only the
    seed, so they keep their face as they grow. ``drawing``: another one, where the player didn't like the first."""
    style = V.style_of(style)
    role = _s(sheet.get("class"))
    if outfit_of(role, style=style) == _FALLBACK_OUTFIT[style]:
        role = " ".join(_HERO_CUES.get(_s(sheet.get(field)).casefold(), "") for field in ("role", "build"))
    line = " ".join((*_words(sheet.get("pronouns")), *(_words(sheet.get("backstory")) & _HERO_LINE_WORDS)))
    key = f"player:{_s(sheet.get('name'))}"
    # Another drawing is asked for because of how they look now, so a look they came with doesn't hold it back.
    return person_look({"look": None if drawing else sheet.get("look"), "role": role, "description": line},
                       key=f"{key}:{drawing}" if drawing else key, style=style)


def face_of(look: Mapping[str, Any]) -> dict[str, str]:
    """What is the hero's own of a look, to be kept where their player chose another drawing."""
    return {name: str(look[name]) for name in _FACE if look.get(name)}


def with_face(look: Mapping[str, Any], face: Mapping[str, Any]) -> dict[str, Any]:
    """The look with the face the player chose; as it is without one."""
    return {**look, **face_of(face)}


def _choices(style: str) -> dict[str, tuple[str, ...]]:
    return {"skin": V.SKINS, "hair": V.HAIR_STYLES[style], "hair_colour": V.HAIR_COLOURS[style], "beard": V.BEARDS,
            "build": V.PERSON_BUILDS, "age": V.AGES, "outfit": V.OUTFITS[style], "colour": V.COLOURS[style],
            "trim": V.COLOURS[style], "headwear": V.HEADWEAR[style], "accessory": V.ACCESSORIES[style]}


def _derived(person: Mapping[str, Any], *, key: str, style: str) -> dict[str, Any]:
    role = _s(person.get("role") or person.get("occupation") or person.get("job") or person.get("title"))
    line = " ".join(_s(person.get(field)) for field in ("description", "appearance", "line", "summary"))
    words = _words(line)
    outfit = outfit_of(" ".join((role, _s(person.get("kind")))), style=style)
    age = ("old" if words & {"old", "elderly", "aged", "ancient", "grizzled", "wizened", "greying", "graying"} else
           "young" if words & {"young", "youth", "apprentice", "boy", "girl", "child", "kid", "lad", "lass"} else
           pick(("adult", "adult", "adult", "young", "old"), key, "age"))
    said_hair = next((colour for colour, cues in _HAIR_COLOUR_WORDS if words & set(cues)), "")
    hair_colour = said_hair or (pick(("grey", "white", "grey"), key, "hair-colour-old") if age == "old" else
                                pick(V.HAIR_COLOURS["village"][:6], key, "hair-colour"))
    if style == "cyber" and not said_hair and roll(key, "neon-hair") < 0.15:
        hair_colour = pick(("neon_cyan", "neon_magenta"), key, "neon-hair-colour")
    hair = ("bald" if words & {"bald", "shaven", "shaved"} else
            pick(V.HAIR_STYLES[style][1:], key, "hair") if roll(key, "bald") > (0.25 if age == "old" else 0.06)
            else "bald")
    # Only a beard hangs on who somebody is: as their pronouns state it, else as their line says ("your mother").
    called = pronouns.of(person)
    feminine = called == pronouns.SHE if called else bool(words & pronouns.FEMININE)
    masculine = called == pronouns.HE if called else bool(words & pronouns.MASCULINE)
    beard = ("full" if words & {"bearded", "beard"} else "none" if feminine and not masculine or age == "young"
             else pick(V.BEARDS, key, "beard") if masculine or roll(key, "beard-chance") < 0.4 else "none")
    build = ("heavy" if words & {"fat", "stout", "portly", "heavy", "big"} else
             "broad" if words & {"broad", "burly", "muscular", "brawny", "strong"} else
             "slight" if words & {"thin", "slight", "wiry", "gaunt", "slender", "frail"} else
             pick(V.PERSON_BUILDS, key, "build"))
    worn, chance = _HEADWEAR.get(outfit, ((), 0.0))
    said_headwear = next((hat for hat in V.HEADWEAR[style] if hat != "none" and hat in words), "")
    headwear = said_headwear or (("hood" if words & {"hooded", "cloaked"} and "hood" in V.HEADWEAR[style] else "")
                                 or (pick(worn, key, "headwear") if worn and roll(key, "headwear-chance") < chance
                                     else "none"))
    if headwear not in V.HEADWEAR[style]:
        headwear = "none"
    said_accessory = next((thing for thing, cues in _ACCESSORY_WORDS if words & set(cues)
                           and thing in V.ACCESSORIES[style]), "")
    accessory = said_accessory or (pick(V.ACCESSORIES[style][1:], key, "accessory")
                                   if roll(key, "accessory-chance") < 0.3 else "none")
    colours = _OUTFIT_COLOURS.get(outfit, _COMMON_COLOURS)
    colours = tuple(colour for colour in colours if colour in V.COLOURS[style]) or _COMMON_COLOURS
    return {"style": style, "skin": pick(V.SKINS, key, "skin"), "hair": hair, "hair_colour": hair_colour,
            "beard": beard, "build": build, "age": age, "outfit": outfit, "colour": pick(colours, key, "colour"),
            "trim": pick(("gold", "bone", "ochre", "cream", "charcoal"), key, "trim"),
            "headwear": headwear, "accessory": accessory, "source": "derived"}


def work_words() -> frozenset[str]:
    """Every word for somebody's work that the engine knows, in either style."""
    return frozenset(word for style in _OUTFIT_WORDS.values() for _outfit, words in style for word in words)


__all__ = ["face_of", "hero_look", "outfit_of", "person_look", "with_face", "work_words"]
