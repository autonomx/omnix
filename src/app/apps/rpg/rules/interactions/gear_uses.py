"""What a thing used up does (docs/rpg/design/gear-and-items.md, section 8): a closed list of effects, each with its
amount at all five rarities, and how an item's effect is found. Pure.

An effect is found in this order: an author's ``use`` block; the kind (food and drink nourish, a bomb throws); the
words of its effect sentence and name, whole words and phrases ("restores mana", "sharpens the senses for a while",
"cures fever"). A potion heals only when its words say health or say nothing.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules.interactions import gear

EFFECT_KINDS = ("heal", "restore", "boost", "throw", "nourish", "cure", "dress", "set", "remedy")
# What treats, in health's hands (disease-and-medicine.md, 5): a remedy names its illness (``remedy:<kind>``) or none.
TREATS = {"bandage": "dress", "splint": "set", "remedy": "remedy"}
POOLS = ("mana", "stamina")
BOOST_STATS = ("accuracy", "defense")
CURES = ("sick",)

_TIER = {rarity: index for index, rarity in enumerate(gear.RARITIES)}
HEAL_SHARE = (30, 40, 50, 65, 80)  # percent of the pool's most, at least 10 points
RESTORE_SHARE = (40, 50, 60, 70, 80)  # percent of the pool's most, at least 1 point
BOOST_AMOUNT = (2, 2, 3, 4, 5)
POINTS_AMOUNT = (1, 1, 2, 2, 2)  # ``boost:points``: for three turns of a fight (action-points.md, 2)
QUICKENS = "points"  # only an author's ``use`` gives it: no words do
THROW_DAMAGE = ((2, 6), (3, 7), (3, 7), (4, 8), (5, 9))  # a bomb's, at any level (ammunition.md, 8)

_HEAL_WORDS = ("heal", "heals", "healing", "health", "wound", "wounds", "mend", "mends", "mending")
_POOL_WORDS = {"mana": ("mana", "magic", "arcane"),
               "stamina": ("stamina", "vigour", "vigor", "energy", "endurance", "fatigue")}
_CURE_WORDS = ("fever", "fevers", "sickness", "illness", "disease", "sick", "plague", "ague", "nausea")
_BOOST_MARKS = ("sharpens", "sharpen", "heightens", "heighten", "quickens", "steadies", "steady", "boosts", "boost",
                "for a while", "for an hour", "briefly", "for a time")
_BOOST_TARGETS: dict[str, tuple[str, ...]] = {
    "notice": ("senses", "sight", "eyes", "eye", "perception", "hearing"),
    "search": ("searching", "finding"),
    "sneak": ("stealth", "footsteps", "silence", "shadows", "step"),
    "climb": ("grip", "climbing", "climb"),
    "persuade": ("tongue", "voice", "charm", "persuasion"),
    "intimidate": ("presence", "menace", "dread"),
    "deceive": ("lies", "deceit", "guile"),
    "haggle": ("bargaining", "haggling"),
    "pick_lock": ("fingers", "touch"),
    "recall_lore": ("memory", "mind", "recall", "wits"),
    "medicine": (),  # only an author's ``use`` gives it
    "handle": (),  # the same
    "accuracy": ("aim", "accuracy"),
    "defense": ("skin", "guard", "defence", "defense"),
}


def _has(words: list[str], phrase: str) -> bool:
    phrase_words = gear.tokens(phrase)
    size = len(phrase_words)
    return bool(size) and any(words[start:start + size] == phrase_words for start in range(len(words) - size + 1))


def _any(words: list[str], phrases: tuple[str, ...]) -> bool:
    return any(_has(words, phrase) for phrase in phrases)


def known(effect: str) -> bool:
    """Whether ``effect`` is one of the closed list's (``restore:<pool>``, ``boost:<target>``, ``cure:<what>``)."""
    name, _, target = str(effect or "").partition(":")
    if name in {"heal", "throw", "nourish", "dress", "set"}:
        return not target
    if name == "remedy":
        from app.apps.rpg.rules.illness_kits import KITS

        return not target or target in KITS
    if name == "restore":
        return target in POOLS
    if name == "boost":
        return target in _BOOST_TARGETS or target == QUICKENS
    if name == "cure":
        return target in CURES
    return False


def derive(*, kind: str, name: str, effect: str = "", authored: Any = None) -> dict[str, str]:
    """A used-up thing's effect and where it came from (authored, kind, words, plain); empty when it does nothing
    one can use it for."""
    if gear.kind_of(kind).family != gear.USED_UP and kind != "thrown":
        return {}
    written = authored.get("effect") if isinstance(authored, Mapping) else authored
    written = str(written or "").strip().casefold()
    if written and known(written):
        return {"effect": written, "from": "authored"}
    if kind in {"food", "drink"}:
        return {"effect": "nourish", "from": "kind"}
    if kind in {"bomb", "thrown"}:
        return {"effect": "throw", "from": "kind"}
    if kind in TREATS:
        return {"effect": TREATS[kind], "from": "kind"}
    sentence = gear.tokens(effect)
    words = [*sentence, *gear.tokens(name)]
    if _any(words, _CURE_WORDS):
        return {"effect": "cure:sick", "from": "words"}
    if _any(words, _BOOST_MARKS):
        target = next((target for target, said in _BOOST_TARGETS.items() if _any(words, said)), "")
        if target:
            return {"effect": f"boost:{target}", "from": "words"}
    pool = next((pool for pool, said in _POOL_WORDS.items() if _any(words, said)), "")
    if pool:
        return {"effect": f"restore:{pool}", "from": "words"}
    if _any(words, _HEAL_WORDS):
        return {"effect": "heal", "from": "words"}
    if kind == "potion" and not sentence:
        return {"effect": "heal", "from": "plain"}  # a potion that says nothing heals
    return {}


def amounts(effect: str, rarity: str) -> dict[str, Any]:
    """The snapshot's ``use``: the effect and its amount at ``rarity``."""
    tier = _TIER.get(rarity, 0)
    name = effect.partition(":")[0]
    out: dict[str, Any] = {"effect": effect}
    if name == "heal":
        out["share"] = HEAL_SHARE[tier]
    elif name == "restore":
        out["share"] = RESTORE_SHARE[tier]
    elif name == "boost":
        out["amount"] = (POINTS_AMOUNT if effect == f"boost:{QUICKENS}" else BOOST_AMOUNT)[tier]
    elif name == "throw":
        out["damage_min"], out["damage_max"] = THROW_DAMAGE[tier]
    return out


__all__ = ["BOOST_AMOUNT", "EFFECT_KINDS", "HEAL_SHARE", "POINTS_AMOUNT", "QUICKENS", "RESTORE_SHARE", "THROW_DAMAGE", "TREATS", "amounts", "derive", "known"]
