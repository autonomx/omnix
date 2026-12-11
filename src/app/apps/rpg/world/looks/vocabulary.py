"""The closed lists a look is chosen from (docs/rpg/design/looks.md, Q-283, Q-285, Q-292). Pure.

A look holds only names from these lists: the web's parts kit draws each name in the world's art style, and the World
Forge turns the names into an image prompt. A style (village, cyber) has its own lists; a name outside its style's
list is never kept. Colours are names the style turns into paint, so no look carries a raw colour. Nothing here names
a world (AL021).
"""
from __future__ import annotations

from collections.abc import Mapping

STYLES: tuple[str, ...] = ("village", "cyber")
DEFAULT_STYLE = "village"

_BOTH_COLOURS = ("ash", "charcoal", "bone", "cream", "sand", "tan", "brown", "rust", "brick", "ochre", "gold", "moss",
                 "olive", "pine", "teal", "slate", "sky", "indigo", "plum", "wine", "ember", "frost", "ink", "white")
COLOURS: Mapping[str, tuple[str, ...]] = {
    "village": _BOTH_COLOURS,
    "cyber": (*_BOTH_COLOURS, "chrome", "gunmetal", "neon_cyan", "neon_magenta", "neon_lime", "hazard"),
}

# Creatures ---------------------------------------------------------------------------------------------------------
PLANS: tuple[str, ...] = ("quadruped", "bird", "fish", "insect", "serpent", "upright", "blob", "plant", "hover")
BUILDS: Mapping[str, tuple[str, ...]] = {
    "quadruped": ("lean", "sturdy", "squat", "long_low", "hulking"),
    "bird": ("wader", "raptor", "small"),
    "fish": ("round", "long"),
    "insect": ("beetle", "spider", "wasp"),
    "serpent": ("coiled",),
    "upright": ("thin", "broad", "hunched"),
    "blob": ("low", "tall"),
    "plant": ("bush", "tree"),
    "hover": ("orb", "wisp", "drone"),
}
SIZES: tuple[str, ...] = ("tiny", "small", "medium", "large", "huge")
_COVERINGS = ("fur", "scales", "feathers", "chitin", "skin", "stone", "metal", "glass", "bark", "slime", "mist",
              "flame", "bone")
COVERINGS: Mapping[str, tuple[str, ...]] = {"village": _COVERINGS,
                                            "cyber": (*_COVERINGS, "chrome", "carbon", "synth")}
_PATTERNS = ("none", "spots", "stripes", "bands", "speckle", "veins", "patches")
PATTERNS: Mapping[str, tuple[str, ...]] = {"village": _PATTERNS, "cyber": (*_PATTERNS, "hazard", "circuit", "lights")}
HEADS: tuple[str, ...] = ("snout", "blunt", "flat", "beak", "round", "skull", "horned", "sensor", "none")
_LEGS = ("paw", "hoof", "stubby", "sprawled", "stilt", "jointed", "none")
LEGS: Mapping[str, tuple[str, ...]] = {"village": _LEGS, "cyber": (*_LEGS, "treads")}
TAILS: tuple[str, ...] = ("none", "stub", "long", "plume", "fin", "stinger")
_WINGS = ("none", "feather", "membrane", "insect")
WINGS: Mapping[str, tuple[str, ...]] = {"village": _WINGS, "cyber": (*_WINGS, "rotors")}
HORNS: tuple[str, ...] = ("none", "curled", "straight", "antlers", "forked", "single")
_EXTRAS = ("moss", "shell", "crest", "mane", "spines", "thorns", "tentacles", "lure", "glow_eyes", "fangs", "tusks",
           "antennae", "photophores", "frill")
EXTRAS: Mapping[str, tuple[str, ...]] = {"village": _EXTRAS, "cyber": (*_EXTRAS, "cables", "plating", "sensor_eye")}
MAX_EXTRAS = 4

# People ------------------------------------------------------------------------------------------------------------
SKINS: tuple[str, ...] = ("porcelain", "fair", "olive", "tan", "brown", "deep")
_HAIR_STYLES = ("bald", "short", "crop", "long", "tied", "braid", "curls")
HAIR_STYLES: Mapping[str, tuple[str, ...]] = {"village": _HAIR_STYLES,
                                              "cyber": (*_HAIR_STYLES, "mohawk", "undercut")}
_HAIR_COLOURS = ("black", "brown", "auburn", "red", "blond", "grey", "white")
HAIR_COLOURS: Mapping[str, tuple[str, ...]] = {"village": _HAIR_COLOURS,
                                               "cyber": (*_HAIR_COLOURS, "neon_cyan", "neon_magenta")}
BEARDS: tuple[str, ...] = ("none", "stubble", "short", "full", "long")
PERSON_BUILDS: tuple[str, ...] = ("slight", "average", "broad", "heavy")
AGES: tuple[str, ...] = ("young", "adult", "old")
OUTFITS: Mapping[str, tuple[str, ...]] = {
    "village": ("commoner", "innkeeper", "guard", "merchant", "smith", "priest", "rogue", "farmer", "noble",
                "scholar", "sailor", "hunter", "healer", "soldier", "mage"),
    "cyber": ("street", "fixer", "netrunner", "corporate", "street_doc", "enforcer", "worker", "bartender",
              "officer", "drifter"),
}
HEADWEAR: Mapping[str, tuple[str, ...]] = {
    "village": ("none", "hood", "cap", "helm", "straw", "scarf", "cowl", "circlet"),
    "cyber": ("none", "hood", "cap", "helmet", "visor", "headset"),
}
ACCESSORIES: Mapping[str, tuple[str, ...]] = {
    "village": ("none", "pendant", "earring", "eyepatch", "scar", "spectacles", "pipe"),
    "cyber": ("none", "implant", "optic", "glow_tattoo", "earpiece", "scar", "shades"),
}

# Items -------------------------------------------------------------------------------------------------------------
_MATERIALS = ("iron", "steel", "bronze", "silver", "gold", "wood", "leather", "cloth", "glass", "crystal", "bone",
              "stone", "paper", "herb")
MATERIALS: Mapping[str, tuple[str, ...]] = {"village": _MATERIALS,
                                            "cyber": (*_MATERIALS, "chrome", "carbon", "polymer")}
GLOWS: tuple[str, ...] = ("none", "faint", "bright")


def style_of(value: object) -> str:
    """A style name kept only when it is one of the styles; else the village style."""
    text = str(value or "").strip().casefold()
    return text if text in STYLES else DEFAULT_STYLE


def kept(value: object, options: tuple[str, ...], fallback: str) -> str:
    """``value`` when it names one of ``options`` (case and spaces folded), else ``fallback``."""
    text = str(value or "").strip().casefold().replace(" ", "_").replace("-", "_")
    return text if text in options else fallback


__all__ = ["ACCESSORIES", "AGES", "BEARDS", "BUILDS", "COLOURS", "COVERINGS", "DEFAULT_STYLE", "EXTRAS", "GLOWS",
           "HAIR_COLOURS", "HAIR_STYLES", "HEADS", "HEADWEAR", "HORNS", "LEGS", "MATERIALS", "MAX_EXTRAS", "OUTFITS",
           "PATTERNS", "PERSON_BUILDS", "PLANS", "SIZES", "SKINS", "STYLES", "TAILS", "WINGS", "kept", "style_of"]
