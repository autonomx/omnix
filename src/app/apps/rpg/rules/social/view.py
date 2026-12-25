"""What the hero knows of a person's ties and doings (docs/rpg/design/social-life.md, section 8; step 4). Pure.

*Who they know* on the person's card: how they know others where it is plain to see (one roof, one counter: anyone
who has met them could tell), and what the hero has heard of them (a quarrel, from the hero's own ``heard`` rows),
each with how the hero knows: seen, told by someone, or "they say". Never a warmth, a cause, or a tie the hero hasn't
seen or been told of. What the hero has heard of their troubles goes to *Since you met* (``heard_of``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.rules.social import telling, ties
from app.apps.rpg.foundation.state.social_book import heard_by

CARD_MOST = 6
HOW = {"saw": "you saw it", "told": "told you", "they_say": "people say"}


def _names(simulation: Mapping[str, Any]) -> dict[str, str]:
    world = _d(_sections.world_model_of(simulation))
    return {_s(npc): _s(_d(row).get("name")) or _s(npc) for npc, row in _d(world.get("npcs")).items()}


def _how(row: Mapping[str, Any], names: Mapping[str, str]) -> str:
    sure, teller = _s(row.get("sure")), _s(row.get("from"))
    if row.get("overheard") and names.get(teller):
        return f"you overheard {names[teller]}"
    if sure == "told" and names.get(teller):
        return f"{names[teller]} told you"
    return HOW.get(sure, "people say")


def _met(simulation: Mapping[str, Any]) -> set[str]:
    from app.apps.rpg.rules.hero_knowledge import known_entries

    return {entry for entry, kind in known_entries(simulation).items() if kind == "met"}


def who_they_know(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, str]]:
    """Up to six of the people ``npc_id`` knows, as the hero knows it: ``{"npc_id", "name", "how", "known"}``, what
    the hero heard first, then what is plain to see among people the hero has met."""
    names = _names(simulation)
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in heard_by(simulation, B.HERO):
        if _s(row.get("what")) != "fallen_out" or telling.settled(simulation, row):
            continue
        one, _, other = _s(row.get("about")).partition("|")
        if npc_id not in (one, other) or B.HERO in (one, other):
            continue
        them = other if one == npc_id else one
        if them in seen or not names.get(them):
            continue
        seen.add(them)
        out.append({"npc_id": them, "name": names[them], "how": "fallen out", "known": _how(row, names)})
    met = _met(simulation)
    if npc_id in met:  # only of someone the hero has met, among others they have met
        for them in sorted(met - {npc_id} - seen):
            plain = ties.seen_how(simulation, npc_id, them)
            if plain and names.get(them):
                out.append({"npc_id": them, "name": names[them], "how": plain.removeprefix("they "),
                            "known": "you saw it"})
    return out[:CARD_MOST]


def heard_of(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """What the hero has heard of ``npc_id``'s own troubles, for *Since you met*: ``{"day", "text", "how"}``."""
    names = _names(simulation)
    rows, roads = [], telling.roads(simulation)
    for row in heard_by(simulation, B.HERO):
        if _s(row.get("subject")) != npc_id or _s(row.get("what")) == "fallen_out" or telling.settled(simulation,
                                                                                                       row):
            continue
        text = telling.statement(row, names, roads=roads)
        if text:
            rows.append({"day": int(row.get("day") or 0), "text": f"{text}.", "how": _how(row, names)})
    return rows


__all__ = ["CARD_MOST", "heard_of", "who_they_know"]
