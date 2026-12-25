"""Challengers (news-and-reputation.md, section 7 and build step 6; Q-418). Pure.

A hero ``famous`` where they are, and known there as ``deadly`` or ``brave``, may draw someone on the road who wants to
prove themselves: a wayside encounter of the hostile kind, one stranger who fights, or is paid to go, or is walked away
from as any hostile band is (``rules/wayside.py`` owns it once it is met). At most one a season, on a seeded roll
where the road encounters' chance would be rolled. Its words are the engine's; a world names its people as it names
any stranger.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import travel as T

SEASON_DAYS = 60  # at most one challenger a season (a season of the default calendar)
CHANCE = 10  # per cent, at the Normal road-encounters setting, where a challenger may come
TRAITS = frozenset({"deadly", "brave"})


def last_met(simulation: Mapping[str, Any]) -> int | None:
    days = [day for day in _l(S.section(simulation).get("challenged")) if isinstance(day, int)]
    return max(days) if days else None


def due(simulation: Mapping[str, Any], here: str, *, turn_key: str) -> dict[str, Any] | None:
    """A challenger's card where the hero has just arrived, or None: the hero famous at the nearest settlement and
    known there as deadly or brave, no challenger met this season, and the seeded roll."""
    from app.apps.rpg.rules.fight_core import deterministic_roll
    from app.apps.rpg.rules.settings import amount
    from app.apps.rpg.rules.word.records import day_of
    from app.apps.rpg.rules.intrigue.state import worn
    from app.apps.rpg.rules.word.reputation import reputation

    if not S.words(simulation) or worn(simulation):  # nobody knows them for the one talked of (stealth, 9)
        return None
    day = day_of(simulation)
    last = last_met(simulation)
    if last is not None and day - last < SEASON_DAYS:
        return None
    settlement = T.nearest_settlement(simulation, here)[0]
    if not settlement:
        return None
    read = reputation(simulation, settlement, day)
    if read["level"] != "famous" or not TRAITS & set(read["traits"]):
        return None
    chance = CHANCE * amount(simulation, "road_encounters") // 100
    if deterministic_roll(f"word|challenger|{here}|{turn_key}", 1, 100) > chance:
        return None
    return {"card_id": f"challenger:{day}", "kind": "hostile", "challenger": True, "title": "A challenger",
            "told": "Someone steps into the road ahead. They have heard of you, and want to know if it is true.",
            "strangers": [{"name": "The challenger", "calling": "a fighter with something to prove",
                           "pronouns": pronouns.seeded(f"challenger|{here}|{turn_key}"),
                           "line": "So you're the one they talk about. Show me."}]}


__all__ = ["CHANCE", "SEASON_DAYS", "TRAITS", "due", "last_met"]
