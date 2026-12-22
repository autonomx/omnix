"""The kinds of illness as data (disease-and-medicine.md, section 3), and what a world may say of them (section 13).

A kit is a kind's figures: how it spreads, how long each stage takes, how often it turns grave and kills, and what it
does while the sufferer is sick. A world's ``illnesses`` block names a kind in its own words and may tune the figures
inside the kind's own bounds (``bounds``); the machinery is one for every kind.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

DAY = 1440
AIR, WATER, CONTACT, BITE, WOUND = "air", "water", "contact", "bite", "wound"
INFECTION, BITTEN = "infection", "bite"  # the two illnesses rules hand out by name
SPREADS = frozenset({AIR, WATER, CONTACT})  # what an outbreak carries; at most one of these at a time (Q-506)
MOST_CHANCE = 40  # percent: neither turning grave nor dying in it passes this, whatever tunes it (Q-539)


@dataclass(frozen=True)
class Kit:
    kind: str
    spread: str
    wait: tuple[int, int]  # days, least and most
    sick: tuple[int, int]
    grave_chance: int  # percent
    grave: tuple[int, int]
    death: int  # percent, at most, across an unnursed grave stage
    name: str  # as an unnamed world says it, with its article
    symptoms: str  # what anyone can see: said while the illness is not known
    description: str
    attributes: Mapping[str, int] = field(default_factory=dict)
    rates: Mapping[str, int] = field(default_factory=dict)  # percent, of a need's rise
    healing: int = 100  # percent of a rest's healing
    rolls: Mapping[str, int] = field(default_factory=dict)  # by a roll's kind, ``attack`` among them


KITS: dict[str, Kit] = {row.kind: row for row in (
    Kit("fever", AIR, (2, 4), (4, 8), 10, (2, 3), 20, "a fever", "feverish and weak",
        "It passes from breath to breath and burns for days.",
        {"strength": -2, "constitution": -2}, {"fatigue": 150}, 50),
    Kit("cough", AIR, (1, 3), (6, 12), 5, (2, 4), 10, "a wasting cough", "coughing and short of breath",
        "It passes from breath to breath and is slow to leave.",
        {"constitution": -1}, {"fatigue": 125}, 100, {"notice": -1}),
    Kit("enteric", WATER, (1, 2), (3, 6), 10, (1, 2), 20, "a gut sickness", "cramped and unable to keep water down",
        "It comes with bad water and leaves the body dry.",
        {"constitution": -2}, {"thirst": 200}, 50),
    Kit("rot", CONTACT, (3, 6), (8, 14), 20, (3, 5), 25, "a creeping rot", "covered in sores that will not close",
        "It passes by touch, and nothing heals while it lasts.",
        {"constitution": -2, "charisma": -2}, {}, 0),
    Kit("bite", BITE, (1, 2), (3, 6), 15, (1, 3), 15, "a bite sickness", "shaking, with a swollen bite",
        "A beast's bite carries it.",
        {"dexterity": -2}, {}, 100, {"attack": -1}),
    Kit("infection", WOUND, (0, 1), (3, 7), 10, (1, 3), 15, "a festering wound", "hot and aching around a wound",
        "A wound left undressed can turn.",
        {"constitution": -2}, {}, 0),
)}

_SPANS = ("wait", "sick", "grave")
_CHANCES = ("grave_chance", "death")
WORDS = ("name", "description", "symptoms")
WORD_MOST = 200


def bounds(kind: str, key: str) -> tuple[int, int]:
    """How far a world may tune one figure of a kind (section 13, Q-512, Q-539): a range of days between half and one
    and a half of the kit's, in whole days, a grave stage and an outbreak kind's wait at least 1 day; a chance between
    half and double, never past ``MOST_CHANCE``."""
    kit = KITS[kind]
    value = getattr(kit, key)
    if key in _CHANCES:
        return -(-value // 2), min(MOST_CHANCE, value * 2)
    low, high = -(-value[0] // 2), value[1] * 3 // 2
    return max(low, 1) if key != "wait" or kit.spread in SPREADS else low, high


def tuning_problems(kind: str, row: Any) -> list[str]:
    """What does not fit in a world's words and figures for ``kind``."""
    if kind not in KITS:
        return [f"{kind}: not a kind of illness; use {', '.join(KITS)}"]
    if not isinstance(row, Mapping):
        return [f"{kind}: not an object"]
    problems = [f"{kind}.{key}: unknown" for key in row if key not in {*WORDS, *_SPANS, *_CHANCES}]
    problems += [f"{kind}.{key}: words" for key in WORDS if key in row and not (_s(row[key]).strip()
                 and isinstance(row[key], str) and len(row[key]) <= WORD_MOST)]
    for key in _SPANS:
        if key not in row:
            continue
        low, high = bounds(kind, key)
        span = row[key]
        if not (isinstance(span, (list, tuple)) and len(span) == 2 and all(_whole(day) for day in span)
                and low <= span[0] <= span[1] <= high):
            problems.append(f"{kind}.{key}: two whole numbers of days, least then most, {low} to {high}")
    for key in _CHANCES:
        low, high = bounds(kind, key)
        if key in row and not (_whole(row[key]) and low <= row[key] <= high):
            problems.append(f"{kind}.{key}: a whole percent, {low} to {high}")
    return problems


def checked(block: Any) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """A world's ``illnesses`` block, by kind in the kits' order, and what does not fit in it (a kind with a problem
    keeps what fits)."""
    if block in (None, {}):
        return {}, []
    if not isinstance(block, Mapping):
        return {}, ["illnesses: an object, by kind"]
    problems = [problem for kind in block for problem in tuning_problems(_s(kind), block[kind])]
    kept: dict[str, dict[str, Any]] = {}
    for kind in KITS:
        row = {key: value.strip() if isinstance(value, str) else value for key, value in _d(block.get(kind)).items() if not tuning_problems(kind, {key: value})}
        if row:
            kept[kind] = row
    return kept, problems


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def world_illnesses(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What this world says of its illnesses, by kind ({} for a world with none)."""
    return _d(_d(_sections.world_model_of(simulation)).get("illnesses"))


def kit(simulation: Mapping[str, Any], kind: str) -> Kit | None:
    """The kind's figures and words as this world has them; ``None`` for no such kind. What a world says that does not
    fit is left out here (import refuses it), so a stored world never breaks a turn."""
    base = KITS.get(kind)
    row = _d(world_illnesses(simulation).get(kind))
    if base is None or not row:
        return base
    said = {key: value for key, value in row.items() if not tuning_problems(kind, {key: value})}
    return replace(base, **{key: tuple(value) if key in _SPANS else value for key, value in said.items()})


def label(simulation: Mapping[str, Any], kind: str) -> str:
    """The illness by its name in this world's words."""
    found = kit(simulation, kind)
    return found.name if found else "an illness"


def symptoms(simulation: Mapping[str, Any], kind: str) -> str:
    found = kit(simulation, kind)
    return found.symptoms if found else "unwell"


def carried(simulation: Mapping[str, Any], creature: Mapping[str, Any]) -> str:
    """The illness a creature's bite carries, if any: only a ``bite`` kind."""
    named = [_s(kind) for kind in _l(creature.get("carries"))] or [_s(creature.get("carries"))]
    return next((kind for kind in named if kind in KITS and KITS[kind].spread == BITE), "")


__all__ = ["AIR", "BITE", "CONTACT", "DAY", "KITS", "Kit", "MOST_CHANCE", "SPREADS", "WATER", "WORDS", "WOUND",
           "WORD_MOST", "bounds", "carried", "checked", "kit", "label", "symptoms", "tuning_problems", "world_illnesses"]
