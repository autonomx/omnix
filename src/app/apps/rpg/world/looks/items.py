"""An item's look (docs/rpg/design/looks.md, Q-283, Q-290). Pure.

Its gear kind (``rules/interactions/gear.py``: the definition's own, else read from its type and name), a material
its words name or its kind's usual one, a colour its words name or seeded by its id, and a glow for a rare thing or
one its words call magic. An author's ``look`` is kept choice by choice. Generic words only (AL021).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.world.looks import vocabulary as V
from app.apps.rpg.world.looks.seeded import pick

_KIND_MATERIAL: Mapping[str, str] = {
    "knife": "steel", "blade": "steel", "heavy": "iron", "blunt": "wood", "polearm": "wood", "bow": "wood", "crossbow": "wood",
    "pistol": "iron", "rifle": "iron", "thrown": "iron", "light_armour": "leather", "medium_armour": "iron",
    "heavy_armour": "steel", "shield": "wood", "helm": "iron", "cloak": "cloth", "ring": "gold", "amulet": "silver",
    "lockpicks": "iron", "rope": "cloth", "spyglass": "bronze", "book": "paper", "focus": "crystal",
    "compass": "bronze", "light": "bronze", "healer_kit": "cloth", "instrument": "wood", "potion": "glass",
    "food": "herb", "drink": "glass", "herb": "herb", "bomb": "glass", "bandage": "cloth", "splint": "wood",
    "remedy": "glass", "quest": "paper", "material": "stone",
    "trophy": "bone", "curio": "bronze", "goods": "cloth", "ammunition": "iron",
}
_CYBER_MATERIAL: Mapping[str, str] = {"pistol": "polymer", "rifle": "carbon", "blade": "chrome",
                                      "light_armour": "polymer", "medium_armour": "carbon", "heavy_armour": "chrome"}
_MATERIAL_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("chrome", ("chrome", "chromed")), ("carbon", ("carbon",)), ("polymer", ("polymer", "plastic", "synthetic")),
    ("gold", ("gold", "golden", "gilded", "gilt")), ("silver", ("silver", "silvered", "mithril")),
    ("bronze", ("bronze", "brass", "copper")), ("steel", ("steel",)), ("iron", ("iron",)),
    ("crystal", ("crystal", "gem", "jewelled", "jeweled", "diamond", "ruby", "sapphire", "emerald")),
    ("glass", ("glass", "vial", "bottle", "flask")), ("bone", ("bone", "ivory", "horn", "tooth", "fang")),
    ("stone", ("stone", "obsidian", "flint", "granite")),
    ("leather", ("leather", "hide", "leathers", "studded")), ("cloth", ("cloth", "silk", "linen", "wool", "woollen",
                                                                       "velvet", "cotton")),
    ("wood", ("wood", "wooden", "oak", "ash", "yew", "willow", "elm", "pine")), ("paper", ("paper", "scroll",
                                                                                      "parchment", "letter")),
)
_COLOUR_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("brick", ("red", "scarlet", "blood")), ("wine", ("crimson", "wine")), ("indigo", ("blue", "azure", "sapphire")),
    ("moss", ("green", "emerald")), ("gold", ("gold", "golden", "yellow", "amber")), ("plum", ("purple", "violet")),
    ("charcoal", ("black", "dark", "shadow", "night")), ("bone", ("white", "pale", "ivory")),
    ("frost", ("frost", "ice", "silver")), ("ember", ("fire", "flame", "ember", "burning")),
    ("teal", ("teal", "jade", "turquoise")), ("neon_cyan", ("neon", "cyan")), ("neon_magenta", ("magenta", "pink")),
)
_COLOURS = ("brick", "indigo", "moss", "gold", "plum", "teal", "brown", "slate", "wine", "ochre")
_MAGIC = ("magic", "magical", "enchanted", "glowing", "rune", "runed", "runic", "blessed", "cursed", "arcane",
          "charged", "holy")


def item_kind(definition: Mapping[str, Any]) -> str:
    """The item's gear kind: the definition's own, else read from its type and name."""
    own = _s(_d(definition.get("gear")).get("kind")).casefold()
    if own in gear.KINDS:
        return own
    return gear.classify(_s(definition.get("name")), type_word=_s(definition.get("type") or definition.get("category")),
                         authored_kind=_s(definition.get("kind"))).kind


def item_look(definition: Mapping[str, Any], *, key: str, style: str) -> dict[str, Any]:
    """An item's look: its author's where written (each choice checked), else derived."""
    style = V.style_of(style)
    kind = item_kind(definition)
    words = set(re.findall(r"[a-z]+", " ".join((_s(definition.get("name")), _s(definition.get("description"))))
                           .casefold()))
    material = next((material for material, cues in _MATERIAL_WORDS if words & set(cues)
                     and material in V.MATERIALS[style]), "")
    material = material or (_CYBER_MATERIAL.get(kind) if style == "cyber" else None) or _KIND_MATERIAL.get(kind,
                                                                                                          "bronze")
    colour = next((colour for colour, cues in _COLOUR_WORDS if words & set(cues) and colour in V.COLOURS[style]), "")
    rarity = gear.rarity_of(_s(_d(definition.get("gear")).get("rarity") or definition.get("rarity")))[0]
    glow = ("bright" if rarity in ("epic", "legendary") else
            "faint" if rarity == "rare" or words & set(_MAGIC) else "none")
    look = {"style": style, "kind": kind, "material": material,
            "colour": colour or pick(_COLOURS, f"{kind}:{material}:{key}", "colour"), "glow": glow,
            "source": "derived"}
    authored = _d(definition.get("look"))
    if authored:
        look = {**look, "material": V.kept(authored.get("material"), V.MATERIALS[style], material),
                "colour": V.kept(authored.get("colour"), V.COLOURS[style], look["colour"]),
                "glow": V.kept(authored.get("glow"), V.GLOWS, glow), "source": "authored"}
    return look


__all__ = ["item_kind", "item_look"]
