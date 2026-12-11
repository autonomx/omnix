"""A creature's look (docs/rpg/design/looks.md, Q-283, Q-286). Pure.

``creature_look`` derives a look from a definition's words (its name, description and traits), its kind and
archetype, seeded by its id, in the world's art style; an author's ``look`` and a model's design (``checked_creature_look``)
are kept where each choice is from the style's lists, the derived look filling the rest. Generic words only (AL021).
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.world.looks import vocabulary as V
from app.apps.rpg.world.looks.seeded import pick, roll

# The first row whose words a creature's name has (else its traits', else its description's): its plan and build.
_BODY_WORDS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("quadruped", "hulking", ("dragon", "drake", "wyvern", "wyrm", "mammoth", "rhino", "behemoth")),
    ("hover", "drone", ("drone", "drones", "turret", "turrets")),
    ("quadruped", "squat", ("tortoise", "turtle", "toad", "frog", "mole", "badger", "crab", "crabs")),
    ("quadruped", "long_low", ("crocodile", "alligator", "lizard", "salamander", "newt", "gecko", "basilisk",
                               "iguana", "otter")),
    ("quadruped", "hulking", ("bear", "bears", "boar", "boars", "bull", "ox", "bison")),
    ("quadruped", "sturdy", ("ram", "goat", "stag", "elk", "deer", "horse", "pony", "mule", "antelope", "camel")),
    ("quadruped", "lean", ("wolf", "wolves", "hound", "hounds", "dog", "dogs", "fox", "jackal", "cat", "cats", "lion",
                           "tiger", "panther", "lynx", "leopard", "hyena", "coyote", "rat", "rats", "mouse", "mice",
                           "weasel")),
    ("bird", "wader", ("heron", "crane", "stork", "flamingo", "ibis")),
    ("bird", "raptor", ("hawk", "eagle", "falcon", "owl", "vulture", "raven", "crow", "harpy", "griffin", "roc")),
    ("bird", "small", ("bird", "birds", "sparrow", "bat", "bats", "finch", "magpie")),
    ("fish", "long", ("shark", "pike", "barracuda", "eel")),
    ("fish", "round", ("fish", "angler", "lanternfish", "carp", "piranha", "manta", "ray", "pufferfish")),
    ("insect", "spider", ("spider", "spiders", "tarantula", "scorpion", "scorpions", "tick", "mite")),
    ("insect", "wasp", ("wasp", "wasps", "bee", "bees", "hornet", "hornets", "fly", "flies", "mosquito",
                        "mosquitoes", "locust", "locusts", "moth", "dragonfly")),
    ("insect", "beetle", ("beetle", "beetles", "roach", "roaches", "ant", "ants", "insect", "insects", "centipede",
                          "mantis")),
    ("serpent", "coiled", ("serpent", "serpents", "snake", "snakes", "adder", "viper", "cobra", "naga", "worm",
                           "worms", "maggot", "leech", "leeches")),
    ("blob", "low", ("slime", "slimes", "ooze", "oozes", "jelly", "pudding", "blob")),
    ("hover", "orb", ("eye", "eyes", "orb", "orbs", "beholder", "watcher")),
    ("hover", "wisp", ("ghost", "ghosts", "spirit", "spirits", "wisp", "wisps", "specter", "spectre", "phantom",
                       "shade", "shades", "haunt")),
    ("plant", "tree", ("treant", "treants", "tree", "dryad")),
    ("plant", "bush", ("vine", "vines", "briar", "fungus", "fungal", "mushroom", "creeper", "creepers", "plant",
                       "plants", "flytrap")),
    ("blob", "tall", ("elemental", "elementals", "efreet", "djinn")),
    ("upright", "broad", ("golem", "golems", "statue", "automaton", "automata", "robot", "robots", "mech", "mechs",
                          "ogre", "ogres", "troll", "trolls", "giant", "giants", "knight", "knights")),
    ("upright", "hunched", ("ape", "apes", "gorilla", "ghoul", "ghouls", "goblin", "goblins", "imp", "imps")),
    ("upright", "thin", ("skeleton", "skeletons", "zombie", "zombies", "wight", "wights", "wraith", "lich", "mummy",
                         "revenant", "vampire", "cultist", "bandit", "bandits", "orc", "orcs", "soldier", "guard")),
)
# A kind's body when no word tells.
_KIND_BODY: Mapping[str, tuple[str, str]] = {
    "beast": ("quadruped", "lean"), "vermin": ("insect", "beetle"), "humanoid": ("upright", "thin"),
    "undead": ("upright", "thin"), "construct": ("upright", "broad"), "spirit": ("hover", "wisp"),
    "elemental": ("blob", "tall"), "aberration": ("blob", "low"), "plant": ("plant", "bush"),
    "dragon": ("quadruped", "hulking"),
}
# Each plan's parts when no word tells: head, legs, tail, wings, covering.
_PLAN_PARTS: Mapping[str, tuple[str, str, str, str, str]] = {
    "quadruped": ("snout", "paw", "long", "none", "fur"), "bird": ("beak", "stilt", "plume", "feather", "feathers"),
    "fish": ("round", "none", "fin", "none", "scales"), "insect": ("round", "jointed", "none", "none", "chitin"),
    "serpent": ("flat", "none", "long", "none", "scales"), "upright": ("round", "paw", "none", "none", "skin"),
    "blob": ("none", "none", "none", "none", "slime"), "plant": ("none", "none", "none", "none", "bark"),
    "hover": ("none", "none", "none", "none", "mist"),
}
_BUILD_PARTS: Mapping[str, Mapping[str, str]] = {
    "long_low": {"head": "flat", "legs": "sprawled", "covering": "scales"},
    "squat": {"head": "blunt", "legs": "stubby", "tail": "stub"},
    "sturdy": {"head": "snout", "legs": "hoof", "tail": "stub"},
    "raptor": {"legs": "stilt", "tail": "plume"}, "small": {"tail": "stub"},
    "wasp": {"tail": "stinger", "wings": "insect"}, "drone": {"head": "sensor", "covering": "metal"},
    "tree": {"covering": "bark"},
}
_KIND_COVERING: Mapping[str, str] = {"undead": "bone", "construct": "stone", "spirit": "mist", "elemental": "flame",
                                     "plant": "bark", "dragon": "scales"}
_COVERING_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("chrome", ("chrome",)), ("carbon", ("carbon",)), ("synth", ("synth", "synthetic", "android")),
    ("glass", ("glass", "crystal", "crystalline")), ("stone", ("stone", "rock", "granite", "marble", "basalt")),
    ("metal", ("iron", "steel", "metal", "clockwork", "brass", "bronze", "copper")),
    ("bone", ("bone", "bones", "bony", "skeletal", "skeleton")), ("slime", ("slime", "slimy", "ooze")),
    ("bark", ("bark", "wood", "wooden")), ("mist", ("mist", "smoke", "vapour", "vapor", "ghostly")),
    ("feathers", ("feather", "feathers", "feathered")), ("scales", ("scale", "scales", "scaled", "scaly")),
    ("fur", ("fur", "furred", "shaggy", "woolly", "wooly", "hairy")),
    ("chitin", ("chitin", "carapace", "shelled")), ("skin", ("skin", "hide", "leathery", "naked")),
)
_FIRE = ("fire", "flame", "flaming", "ember", "embers", "cinder", "burning", "lava", "magma", "molten", "blazing")
_COLOUR_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ember", _FIRE), ("frost", ("frost", "ice", "icy", "snow", "frozen", "silver", "glacial")),
    ("charcoal", ("black", "dark", "shadow", "night", "obsidian", "soot")), ("ash", ("grey", "gray", "ash", "ashen")),
    ("bone", ("white", "pale", "ivory")), ("brick", ("red", "scarlet", "blood", "bloody")), ("wine", ("crimson",)),
    ("indigo", ("blue", "azure", "sapphire")), ("moss", ("green", "moss", "mossy", "emerald", "swamp", "bog")),
    ("gold", ("gold", "golden", "amber", "yellow")), ("brown", ("brown", "mud", "muddy", "dun")),
    ("rust", ("rust", "rusty", "copper", "orange")), ("sand", ("sand", "sandy", "desert", "dune")),
    ("plum", ("purple", "violet", "plum")), ("teal", ("teal", "turquoise", "jade")), ("ink", ("ink", "inky")),
    ("neon_cyan", ("neon", "cyan")), ("neon_magenta", ("magenta", "pink")), ("chrome", ("chrome", "chromed")),
)
_BASES: Mapping[str, tuple[str, ...]] = {
    "fur": ("ash", "brown", "tan", "charcoal", "sand", "rust"), "scales": ("moss", "olive", "slate", "brown", "teal"),
    "feathers": ("slate", "brown", "white", "sky", "charcoal"), "chitin": ("ink", "pine", "wine", "indigo", "rust"),
    "skin": ("tan", "olive", "slate", "brown"), "stone": ("slate", "ash", "sand"), "metal": ("slate", "rust", "ochre"),
    "glass": ("frost", "sky"), "bark": ("brown", "olive"), "slime": ("moss", "teal", "plum"),
    "mist": ("frost", "sky", "white"), "flame": ("ember", "gold"), "bone": ("bone", "cream"), "chrome": ("chrome",),
    "carbon": ("ink", "charcoal"), "synth": ("cream", "sand"),
}
_ACCENTS = ("gold", "ember", "frost", "moss", "brick", "teal", "bone", "plum")
_EYES = ("gold", "ember", "frost", "moss", "brick")
_PATTERN_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("spots", ("spotted", "spots", "dappled")), ("stripes", ("striped", "stripes", "tiger")),
    ("bands", ("banded", "bands", "ringed")), ("speckle", ("speckled", "freckled", "flecked")),
    ("veins", ("veined", "veins", "cracked")), ("patches", ("patched", "mangy", "rotting", "rotten", "zombie")),
)
_EXTRA_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tentacles", ("tentacle", "tentacles", "tentacled")), ("spines", ("spined", "spiny", "spines", "quills")),
    ("thorns", ("thorn", "thorns", "thorned", "briar")), ("shell", ("shell", "shelled", "tortoise", "turtle", "crab")),
    ("mane", ("mane", "maned", "lion", "horse")), ("tusks", ("tusk", "tusks", "tusked", "boar", "mammoth")),
    ("fangs", ("fang", "fangs", "fanged", "vampire")), ("lure", ("lure", "angler", "lantern", "lanternfish")),
    ("antennae", ("antenna", "antennae", "moth")), ("crest", ("crest", "crested", "plumed")),
    ("frill", ("frill", "frilled")), ("moss", ("moss", "mossy", "overgrown")),
    ("photophores", ("glowing", "luminous", "phosphor", "bioluminescent")),
    ("cables", ("cable", "cables", "wired")), ("plating", ("plated", "armoured", "armored")),
    ("sensor_eye", ("sensor", "optic", "camera", "cyclops")),
)
_HORN_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("curled", ("ram", "goat", "curled")), ("antlers", ("stag", "elk", "deer", "antler", "antlers", "antlered")),
    ("single", ("rhino", "unicorn")), ("forked", ("forked",)), ("straight", ("horn", "horns", "horned")),
)
_SIZE_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("huge", ("giant", "huge", "massive", "colossal", "titan", "dragon", "behemoth", "mammoth", "greater")),
    ("large", ("large", "big", "great", "hulking", "dire", "elder", "alpha", "bear", "ogre", "troll")),
    ("tiny", ("tiny", "mite", "gnat")), ("small", ("small", "little", "lesser", "rat", "rats", "imp", "young")),
)


def _words(*texts: Any) -> set[str]:
    return set(re.findall(r"[a-z]+", " ".join(_s(text) for text in texts).casefold()))


def _first(table: Sequence[tuple[Any, ...]], *word_sets: set[str]) -> tuple[Any, ...] | None:
    for words in word_sets:
        for row in table:
            if words & set(row[-1]):
                return row
    return None


def creature_look(definition: Mapping[str, Any], *, key: str, style: str, kind: str = "") -> dict[str, Any]:
    """The creature's look: its author's where written (each choice checked), else derived from its words."""
    style = V.style_of(style)
    derived = _derived(definition, key=key, style=style, kind=kind)
    authored = _d(definition.get("look"))
    if authored:
        return {**checked_creature_look(authored, fallback=derived, style=style), "source": "authored"}
    return derived


def _derived(definition: Mapping[str, Any], *, key: str, style: str, kind: str) -> dict[str, Any]:
    name_words = _words(definition.get("name"))
    trait_words = _words(*_l(definition.get("tags")))
    text_words = _words(definition.get("description"))
    every = name_words | trait_words | text_words
    kind = _s(kind or definition.get("kind")).casefold()
    body = _first(_BODY_WORDS, name_words, trait_words, text_words)
    plan, build = (body[0], body[1]) if body else _KIND_BODY.get(kind, ("quadruped", "lean"))
    if plan == "hover" and build == "drone" and style != "cyber" and "drone" not in name_words | trait_words:
        build = "orb"
    head, legs, tail, wings, covering = _PLAN_PARTS[plan]
    parts = {"head": head, "legs": legs, "tail": tail, "wings": wings, "covering": covering,
             **_BUILD_PARTS.get(build, {})}
    if kind in _KIND_COVERING and plan in ("upright", "hover", "blob", "plant") or kind == "dragon":
        parts["covering"] = _KIND_COVERING.get(kind, parts["covering"])
    if kind == "construct" and style == "cyber":
        parts["covering"] = "metal"
    said_covering = _first(_COVERING_WORDS, name_words, trait_words, text_words)
    if said_covering and said_covering[0] in V.COVERINGS[style]:
        parts["covering"] = said_covering[0]
    if every & set(_FIRE) and plan in ("blob", "hover"):
        parts["covering"] = "flame"
    if "bat" in name_words or "bats" in name_words or kind == "dragon" or every & {"winged", "wings", "wyvern"}:
        parts["wings"] = "feather" if every & {"harpy", "griffin", "roc", "feathered"} else "membrane"
    if style == "cyber" and build == "drone":
        parts["wings"] = "rotors"
    if plan == "serpent" and every & {"eel", "sea", "river", "water"}:
        parts["tail"] = "fin"
    if name_words & {"rat", "rats", "mouse", "mice", "weasel"}:
        parts["tail"] = "long"
    if every & {"scorpion", "scorpions", "stinger", "stinging"}:
        parts["tail"] = "stinger"
    if style == "cyber" and every & {"tracked", "treads", "tank"}:
        parts["legs"] = "treads"
    horn = _first(_HORN_WORDS, name_words, trait_words, text_words)
    horns = horn[0] if horn else ("straight" if kind == "dragon" else "none")
    if plan == "upright" and horns != "none":
        parts["head"] = "horned"
    if kind == "undead" and plan == "upright" and parts["covering"] == "bone":
        parts["head"] = "skull"
    extras = [row[0] for row in _EXTRA_WORDS if every & set(row[1]) and row[0] in V.EXTRAS[style]]
    if kind in ("undead", "spirit") or every & {"glowing", "burning"} and plan not in ("fish",):
        extras.append("glow_eyes")
    if kind == "aberration" and plan == "blob" and "tentacles" not in extras:
        extras.append("tentacles")
    if plan != "fish":
        extras = [extra for extra in extras if extra not in ("photophores", "lure")] + (
            ["glow_eyes"] if "photophores" in extras and "glow_eyes" not in extras else [])
    extras = list(dict.fromkeys(extras))[: V.MAX_EXTRAS]
    said_colours = [row[0] for row in _COLOUR_WORDS if every & set(row[1]) and row[0] in V.COLOURS[style]]
    base = said_colours[0] if said_colours else pick(_BASES.get(parts["covering"], ("ash",)), key, "base")
    accent = said_colours[1] if len(said_colours) > 1 else pick(tuple(c for c in _ACCENTS if c != base), key, "accent")
    eye = ("ember" if kind in ("undead", "elemental") or every & set(_FIRE) else
           "frost" if kind == "spirit" else pick(_EYES, key, "eye"))
    said_pattern = _first(_PATTERN_WORDS, name_words, trait_words, text_words)
    pattern = said_pattern[0] if said_pattern else (
        pick(("spots", "stripes", "speckle", "bands"), key, "pattern-kind") if roll(key, "pattern") < 0.3 else "none")
    if plan in ("blob", "hover") and pattern in ("stripes", "bands"):
        pattern = "speckle"
    said_size = _first(_SIZE_WORDS, name_words, trait_words)
    archetype = _s(definition.get("archetype")).casefold()
    size = said_size[0] if said_size else ("small" if archetype == "swarm" else "large" if archetype == "brute"
                                           else "medium")
    glow = bool(every & set(_FIRE) or "glow_eyes" in extras or "photophores" in extras or parts["covering"] == "flame")
    return {"style": style, "plan": plan, "build": build, "size": size, "covering": parts["covering"],
            "pattern": pattern, "colours": {"base": base, "accent": accent, "eye": eye}, "head": parts["head"],
            "legs": parts["legs"], "tail": parts["tail"], "wings": parts["wings"], "horns": horns,
            "extras": extras, "glow": glow, "source": "derived"}


def checked_creature_look(proposal: Mapping[str, Any], *, fallback: Mapping[str, Any], style: str) -> dict[str, Any]:
    """A proposed look (a model's design or an author's) kept choice by choice: a name not in the style's list takes
    the fallback's; a build must belong to the plan. Never more than ``MAX_EXTRAS`` extras."""
    style = V.style_of(style)
    plan = V.kept(proposal.get("plan"), V.PLANS, _s(fallback.get("plan")) or "quadruped")
    builds = V.BUILDS[plan]
    fallback_build = _s(fallback.get("build")) if _s(fallback.get("build")) in builds else builds[0]
    colours_in, colours_fallback = _d(proposal.get("colours")), _d(fallback.get("colours"))
    palette = V.COLOURS[style]
    colours = {name: V.kept(colours_in.get(name), palette, _s(colours_fallback.get(name)) or default)
               for name, default in (("base", "ash"), ("accent", "gold"), ("eye", "gold"))}
    extras_in = proposal.get("extras") if isinstance(proposal.get("extras"), list) else fallback.get("extras")
    extras = list(dict.fromkeys(V.kept(extra, V.EXTRAS[style], "") for extra in _l(extras_in)))
    look = {
        "style": style, "plan": plan, "build": V.kept(proposal.get("build"), builds, fallback_build),
        "size": V.kept(proposal.get("size"), V.SIZES, _s(fallback.get("size")) or "medium"),
        "covering": V.kept(proposal.get("covering"), V.COVERINGS[style], _s(fallback.get("covering")) or "fur"),
        "pattern": V.kept(proposal.get("pattern"), V.PATTERNS[style], _s(fallback.get("pattern")) or "none"),
        "colours": colours,
        "head": V.kept(proposal.get("head"), V.HEADS, _s(fallback.get("head")) or "none"),
        "legs": V.kept(proposal.get("legs"), V.LEGS[style], _s(fallback.get("legs")) or "none"),
        "tail": V.kept(proposal.get("tail"), V.TAILS, _s(fallback.get("tail")) or "none"),
        "wings": V.kept(proposal.get("wings"), V.WINGS[style], _s(fallback.get("wings")) or "none"),
        "horns": V.kept(proposal.get("horns"), V.HORNS, _s(fallback.get("horns")) or "none"),
        "extras": [extra for extra in extras if extra][: V.MAX_EXTRAS],
        "glow": bool(proposal.get("glow")) if isinstance(proposal.get("glow"), bool) else bool(fallback.get("glow")),
        "source": "designed",
    }
    return look


__all__ = ["checked_creature_look", "creature_look"]
