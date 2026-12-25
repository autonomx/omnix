"""What every roll shares (party.md build step C, the shared rules core).

One place for the attribute modifier, the d20 and its edge, a body's penalties and a roll's terms. Checks, the
fight, foraging and exploration call it, so a term added here (a helper's "+1 Ines", a member's need) counts the same
everywhere, and the dice show each term by name (dice.md).

A term is ``{"label": str, "value": int}``: the label as the dice show it, the value as the roll adds it. A roll's
bonus is the sum of its terms. Pure and seeded: nothing here reads the clock or an unseeded random source.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.core.d20 import ADVANTAGE, DISADVANTAGE, Rolled, roll_d20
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


# What gives a roll an edge (edge-reactions-and-sustain.md, 2.2): its name in the records, what the dice say of it, and
# which edge it is. A number is what lasts; an edge is the situation of this moment; one cause is one or the other.
EDGES: dict[str, tuple[str, str]] = {
    "parting_blow": ("A parting blow", DISADVANTAGE),
    "saw_first": ("You saw them first", ADVANTAGE),  # the party's first blow of the fight, hit or miss
    "flanking": ("Flanking", ADVANTAGE),  # a companion ordered to flank; on the map, two on opposite sides
    "knows_the_way": ("Trying again", ADVANTAGE),  # a perk's (perks-and-styles.md, 4.2)
    "tried_again": ("Tried again", DISADVANTAGE),  # the same check, here, within two hours
    "reeling": ("It is reeling", ADVANTAGE),  # its weakness was struck, until the hero's next turn is over
    "fresh_foe": ("Nobody has hurt it", ADVANTAGE),  # a perk's: the hero's first blow at a foe still unhurt
    "scent": ("It has the scent", ADVANTAGE),  # the hero's animal, on a hunt (living-nature.md, 5.4)
    "stooping": ("It stoops", ADVANTAGE),  # one too big for where it stands (fight-tactics.md, 9)
}


def d20(seed: str, *, causes: Iterable[str] = (), first: int | None = None) -> Rolled:
    """The rules' d20: seeded, with the edge its ``causes`` (of ``EDGES``) come to (``foundation/core/d20.py``)."""
    return roll_d20(seed, gives=[EDGES[cause][1] for cause in causes], first=first)


def edge_record(rolled: Rolled) -> dict[str, Any]:
    """What a record keeps of a roll's edge: nothing when there was none."""
    return {"edge": rolled.edge, "other": rolled.other} if rolled.edge else {}


def edge_words(rolled: Rolled, causes: Iterable[str] = ()) -> str:
    """The edge as a roll's line tells it: " (8 and 14, disadvantage: tried again)"; "" with none."""
    if not rolled.edge:
        return ""
    low, high = sorted((rolled.natural, int(rolled.other or 0)))
    said = [label[:1].lower() + label[1:] for label, gives in (EDGES[cause] for cause in causes) if gives == rolled.edge]
    return f" ({low} and {high}, {rolled.edge}{': ' + ', '.join(said) if said else ''})"


def condition_terms(rows: Iterable[Any], kind: str = "", now: int = 0) -> list[dict[str, Any]]:
    """What a body's conditions take from a roll of ``kind`` made at ``now``: a condition's ``attack_penalty`` from
    every roll (Q-185: attacks and checks alike), an illness's or an injury's from the kinds it names only (Q-509)."""
    from app.apps.rpg.rules.health.effects import roll_terms

    rows = list(rows or ())
    found: list[dict[str, Any]] = roll_terms(rows, kind, now)
    for row in rows:
        if _d(row).get("closed") is not None:  # a wound a rest has closed, kept only for its one roll
            continue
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
    from app.apps.rpg.rules.routines import clock

    terms = [*condition_terms(_l(player.get("conditions")), kind, clock(simulation)), *fatigue_terms(simulation)]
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
    "EDGES",
    "attribute_term",
    "check_body_terms",
    "condition_terms",
    "cover_terms",
    "d20",
    "edge_record",
    "edge_words",
    "encumbrance_terms",
    "fatigue_terms",
    "hero_stats",
    "modifier",
    "shown",
    "stealth_terms",
    "term",
    "total",
]
