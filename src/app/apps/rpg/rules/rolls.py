"""What every roll shares (party.md build step C, the shared rules core).

One place for the attribute modifier, the d20 with disadvantage, a body's penalties and a roll's terms. Checks, the
fight, foraging and exploration call it, so a term added here (a helper's "+1 Ines", a member's need) counts the same
everywhere, and the dice show each term by name (dice.md).

A term is ``{"label": str, "value": int}``: the label as the dice show it, the value as the roll adds it. A roll's
bonus is the sum of its terms. Pure and seeded: nothing here reads the clock or an unseeded random source.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

# The checks the body makes, which a load weighs on (Q-185): not talk, not lore.
BODY_CHECKS = frozenset({"sneak", "climb", "pick_lock"})


def modifier(score: Any) -> int:
    """An attribute's modifier: (score - 10) / 2, rounded down; a missing score is 10."""
    return (int(score or 10) - 10) // 2


def term(label: str, value: int) -> dict[str, Any]:
    return {"label": str(label), "value": int(value)}


def total(terms: Iterable[Mapping[str, Any]]) -> int:
    """A roll's bonus: the sum of its terms."""
    return sum(int(_d(row).get("value") or 0) for row in terms)


def shown(terms: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The terms the dice show: those that add something, in order."""
    return [term(_s(_d(row).get("label")), int(_d(row).get("value") or 0)) for row in terms
            if int(_d(row).get("value") or 0)]


def attribute_term(simulation: Mapping[str, Any], *attributes: str) -> dict[str, Any]:
    """The best of the hero's ``attributes`` as a roll's term, worn points and effects included; the first on a tie."""
    from app.apps.rpg.rules.survival import attribute_modifier

    best = max(attributes, key=lambda name: attribute_modifier(simulation, name))
    return term(best.capitalize(), attribute_modifier(simulation, best))


def d20(seed: str, *, disadvantage_seed: str = "") -> int:
    """A seeded d20; with ``disadvantage_seed``, the lower of two (a parting blow)."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    roll = deterministic_roll(seed, 1, 20)
    if disadvantage_seed:
        roll = min(roll, deterministic_roll(disadvantage_seed, 1, 20))
    return roll


def condition_terms(rows: Iterable[Any]) -> list[dict[str, Any]]:
    """What a body's conditions take from every roll it makes (Q-185: a condition's ``attack_penalty`` counts against
    attacks and checks alike)."""
    found: list[dict[str, Any]] = []
    for row in rows or ():
        penalty = int(_d(row).get("attack_penalty") or 0)
        if penalty:
            found.append(term(_s(_d(row).get("kind")).replace("_", " ").capitalize() or "Condition", -penalty))
    return found


def fatigue_terms(simulation: Mapping[str, Any], actor_id: str = "player") -> list[dict[str, Any]]:
    """What an exhausted body takes from every roll (Q-80). Only the hero's body is kept today."""
    if actor_id != "player":
        return []
    from app.apps.rpg.rules.survival import fatigue_penalty

    penalty = fatigue_penalty(simulation)
    return [term("Exhausted", -penalty)] if penalty else []


def encumbrance_terms(stats: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What a load takes: burdened 1, overloaded 3 (``equipment_runtime``)."""
    penalty = int(_d(stats).get("encumbrance_penalty") or 0)
    return [term("Load", -penalty)] if penalty else []


def stealth_terms(stats: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What worn armour takes from sneaking (Q-185)."""
    penalty = int(_d(stats).get("stealth_penalty") or 0)
    return [term("Armour", -penalty)] if penalty else []


def hero_stats(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's gear as play reads it (``equipment_runtime``): accuracy, load and the armour's stealth."""
    from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats

    return _d(project_equipment_stats(dict(simulation), actor_id="player").get("stats"))


def check_body_terms(simulation: Mapping[str, Any], kind: str) -> list[dict[str, Any]]:
    """What the hero's body takes from a check: conditions and fatigue always; for a check the body makes, the load,
    and for sneaking the armour too (Q-185)."""
    from app.apps.rpg.foundation.state import access as _sections

    player = _d(_sections.player_state_of(simulation))
    terms = [*condition_terms(_l(player.get("conditions"))), *fatigue_terms(simulation)]
    if kind in BODY_CHECKS:
        stats = hero_stats(simulation)
        terms += encumbrance_terms(stats)
        if kind == "sneak":
            terms += stealth_terms(stats)
    return [*terms, *cover_terms(simulation, kind)]


COVER_WORDS = ("", "Some cover", "Deep cover", "Full cover")
SIGHT_WORDS = ("", "Poor light", "Dark", "Can barely see")
SIGHT_CHECKS = frozenset({"search", "notice"})


def cover_terms(simulation: Mapping[str, Any], kind: str) -> list[dict[str, Any]]:
    """What darkness and the weather do to a check (weather-and-seasons.md, 2.5): a sneak gains cover (+1 to +3);
    finding things (search, notice) loses sight (-1 to -3). Indoors only darkness counts."""
    if kind != "sneak" and kind not in SIGHT_CHECKS:
        return []
    from app.apps.rpg.rules import weather

    step = weather.level(simulation, weather.here(simulation))
    if not step:
        return []
    return [term(COVER_WORDS[step], step)] if kind == "sneak" else [term(SIGHT_WORDS[step], -step)]


__all__ = [
    "BODY_CHECKS",
    "attribute_term",
    "check_body_terms",
    "condition_terms",
    "cover_terms",
    "d20",
    "encumbrance_terms",
    "fatigue_terms",
    "hero_stats",
    "modifier",
    "shown",
    "stealth_terms",
    "term",
    "total",
]
