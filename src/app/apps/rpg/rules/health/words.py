"""What is said of a body's illnesses, wounds and injuries (disease-and-medicine.md, sections 3 and 9): an illness not
yet known by its symptoms, a waiting one not at all."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules import illness_kits as kits
from app.apps.rpg.rules.health.course import GRAVE, ILLNESS, IMMUNE, OVER, RECOVERING, WAITING, stage
from app.apps.rpg.rules.health.injuries import CROOKED, INJURIES, SCARRED, WOUNDED, open_wound


def illness(simulation: Mapping[str, Any], course: Mapping[str, Any], now: int) -> str:
    """An illness as anyone may know of it now: ``"" `` while it waits (unless it was looked for and found) or is over."""
    at = stage(course, now)
    kind, known = _s(course.get("illness")), course.get("known") is True
    if at == OVER or (at == WAITING and not known):
        return ""
    name = kits.label(simulation, kind)
    if at == WAITING:
        return f"carrying {name}"
    if at == RECOVERING:
        return f"recovering from {name}" if known else "recovering from an illness"
    if at == GRAVE:
        return f"gravely ill with {name}" if known else f"gravely ill, {kits.symptoms(simulation, kind)}"
    return f"ill with {name}" if known else kits.symptoms(simulation, kind)


def condition(simulation: Mapping[str, Any], row: Mapping[str, Any], now: int) -> str:
    """A condition row as a word or two after "you are"; ``""`` for what isn't said."""
    kind = _s(row.get("kind"))
    if kind == ILLNESS:
        return illness(simulation, row, now)
    if kind == IMMUNE or (kind == WOUNDED and not open_wound(row)):
        return ""
    if kind == WOUNDED and row.get("dressed") is True:
        return "wounded, the wound dressed"
    if kind == WOUNDED and row.get("dressed") is False:  # what a look is for: an open one festers in half a day
        return "wounded, the wound not dressed"
    if kind in INJURIES:
        held = f"hurt with {INJURIES[kind].label}"
        return f"{held}, set" if row.get("set_state") in {"set", "set_late"} else held
    if kind == CROOKED:
        limb = _s(row.get("limb"))
        return "stiff from ribs mended crooked" if limb == "ribs" else f"held back by {_an(limb)} mended crooked"
    return "scarred" if kind == SCARRED else kind.replace("_", " ")


def _an(word: str) -> str:
    return f"an {word}" if word[:1] in "aeiou" else f"a {word}"


def told(simulation: Mapping[str, Any], rows: Iterable[Any], now: int) -> list[str]:
    """What a body's conditions come to in words, in their order."""
    return [said for row in rows or () if (said := condition(simulation, _d(row), now))]


__all__ = ["condition", "illness", "told"]
