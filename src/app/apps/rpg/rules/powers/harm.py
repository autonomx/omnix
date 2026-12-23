"""The kinds of harm a power does (docs/rpg/design/powers.md, section 4): what each does to armour, whom it touches, and
how a creature stands to it. Pure, and it reads only what it is given: a fighter's or a creature's own row.

A creature stands to each kind in one of four ways: ``untouched``, ``resisting`` (halved), ``usual`` or ``weak``. What
its author wrote (``harm`` on its row: ``untouched``, ``resists``, ``usual`` and ``weak``, each a list of kinds, with
``weak_effect`` and whether it is ``alive``, ``minded`` or a ``machine``) wins over the table by its kind.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, get_args

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

HarmKind = Literal["heat", "cold", "shock", "blast", "corrosion", "toxin", "mind", "signal", "spirit"]
KINDS: tuple[str, ...] = get_args(HarmKind)
IN_A_WORLD = (2, 6)  # how many of them a world names
STRONG_HIT = 5  # what a hit beats the defence by to be a strong one
CORRODED_MOST, CORRODED_MOST_BOSS = 3, 1

# What each kind does, said on the power's card after the world's own name for it.
TOLD: dict[str, str] = {
    "heat": "Burns. Armour counts as usual; a strong hit sets its target burning.",
    "cold": "Freezes. Armour counts as usual; a strong hit slows its target.",
    "shock": "Runs through metal: only half of any armour counts. A strong hit jolts its target out of its guard and "
             "breaks what it was gathering or holding.",
    "blast": "A blow of sheer force. Armour counts as usual; a strong hit throws its target off guard.",
    "corrosion": "Eats away. Armour counts as usual; a strong hit wears a point of it away until the fight ends.",
    "toxin": "Poisons what lives, and nothing else. A strong hit leaves its target poisoned.",
    "mind": "Goes past armour, and touches only what has a mind. A strong hit dims its target.",
    "signal": "Goes past armour, and touches only machines and people with augments. A strong hit silences one that has "
              "a power, and dims any other.",
    "spirit": "Goes past the armour of the undead and of spirits, and a strong hit pins them where they stand. Anyone "
              "else takes half.",
}


@dataclass(frozen=True)
class Nature:
    """What a creature or person is, as the kinds of harm ask."""

    alive: bool
    minded: bool
    machine: bool
    restless: bool  # undead, or a spirit


_ALIVE_AND_MINDED = frozenset({"person", "humanoid", "beast", "dragon", "aberration"})
_ALIVE = frozenset({"vermin", "plant"})


def nature_of(row: Mapping[str, Any]) -> Nature:
    """From its kind (``rules/creature_kinds``; a person's row says ``person``), its own row overriding it. A person
    with augments counts as a machine to ``signal`` alone: their row, or the hero's record of them, says so."""
    kind = _s(row.get("creature_kind")) or ("person" if _s(row.get("kind")) in {"", "person"} else _s(row.get("kind")))
    alive, minded, machine = kind in _ALIVE_AND_MINDED | _ALIVE, kind in _ALIVE_AND_MINDED | {"spirit"}, kind == "construct"
    own = _d(row.get("harm"))

    def said(key: str, usual: bool) -> bool:
        return own[key] if isinstance(own.get(key), bool) else usual

    return Nature(said("alive", alive), said("minded", minded), said("machine", machine), kind in {"undead", "spirit"})


def weakness_row(row: Mapping[str, Any], harm: str) -> dict[str, Any]:
    """The creature's weakness to this kind, as a weakness row (``rules/combat/blows.weakness_of``), or {}. A boss's
    lies bare only once a phase shows it."""
    if harm not in weaknesses(row) or (any(_d(phase).get("exposes_weakness") for phase in _l(row.get("phases"))) and not row.get("exposed")):
        return {}
    return {"trigger_tag": harm, "effect": _s(_d(row.get("harm")).get("weak_effect")) or "damage"}


def weaknesses(row: Mapping[str, Any]) -> list[str]:
    """The kinds of harm its author says it is weak to, bare or not."""
    return [kind for kind in map(_s, _l(_d(row.get("harm")).get("weak"))) if kind in KINDS]


def stance(row: Mapping[str, Any], harm: str) -> str:
    """How a creature stands to a kind of harm: ``untouched``, ``resisting``, ``usual`` or ``weak``."""
    if not harm:
        return "usual"
    if weakness_row(row, harm):
        return "weak"
    own = _d(row.get("harm"))
    for way, name in (("untouched", "untouched"), ("resists", "resisting"), ("usual", "usual")):
        if harm in map(_s, _l(own.get(way))):
            return name
    is_a = nature_of(row)
    if (harm == "toxin" and not is_a.alive) or (harm == "mind" and not is_a.minded) or (harm == "signal" and not is_a.machine):
        return "untouched"
    return "resisting" if harm == "spirit" and not is_a.restless else "usual"


_UNTOUCHED = {"toxin": "It would do nothing to {name}: it isn't alive.",
              "mind": "There is nothing in {name} to deceive: it has no mind.",
              "signal": "There is nothing in {name} for it to reach: no machine, and no augment."}


def untouched_words(row: Mapping[str, Any], harm: str, name: str) -> str:
    """Why a power of this kind can't touch it, in the game's words."""
    is_a = nature_of(row)
    by_nature = {"toxin": not is_a.alive, "mind": not is_a.minded, "signal": not is_a.machine}.get(harm, False)
    return (_UNTOUCHED[harm] if by_nature else "That does nothing to {name}.").format(name=name)


def armour_counts(row: Mapping[str, Any], harm: str) -> str:
    """How much of its armour stands against this kind: ``all``, ``half`` (rounded down) or ``none``."""
    if harm == "shock":
        return "half"
    if harm in {"mind", "signal"} or (harm == "spirit" and nature_of(row).restless):
        return "none"
    return "all"


def worn_away(row: Mapping[str, Any]) -> int:
    """The armour corrosion has left it."""
    return max(0, int(row.get("armor") or 0) - int(row.get("corroded") or 0))


__all__ = ["CORRODED_MOST", "CORRODED_MOST_BOSS", "HarmKind", "IN_A_WORLD", "KINDS", "Nature", "STRONG_HIT", "TOLD",
           "armour_counts", "nature_of", "stance", "untouched_words", "weakness_row", "weaknesses", "worn_away"]
