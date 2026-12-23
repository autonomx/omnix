"""Who could have a life story (docs/rpg/design/life-stories.md, section 4, *Who can have one*). Pure.

Whoever the undertakings, the wishes and social life reach (``reached``): everyone but whom something else keeps out,
with those who lead a settled life counted in. Of those, the ones the hero has met whose trouble or wish they know of
(``could_have``). A child, a companion and somebody a quest under way needs are among the kept out already.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import aspirations_book


def reached(simulation: Mapping[str, Any]) -> set[str]:
    """Everyone whose life moves. Someone with no town in reach begins nothing and is in nobody's plans."""
    from app.apps.rpg.rules.undertakings.people import never_picked, residents
    from app.apps.rpg.rules.undertakings.settled_life import may_live

    towns = {npc_id for here in residents(simulation).values() for npc_id in here}
    return (towns & may_live(simulation)) | (towns - never_picked(simulation, lawless=False))


def troubles_known(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """Their open troubles the hero knows of, by id."""
    from app.apps.rpg.rules.undertakings.need import known
    from app.apps.rpg.rules.undertakings.troubles import open_of

    heard = known(simulation)
    return [row for row in open_of(simulation, npc_id) if _s(row.get("id")) in heard]


def wish_known(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """What they want from life, if the hero knows it and it isn't over; {} otherwise. A paused one counts."""
    from app.apps.rpg.rules.aspirations.view import known

    row = known(simulation, npc_id)
    return dict(row) if row and _s(row.get("state")) not in aspirations_book.ENDED else {}


def could_have(simulation: Mapping[str, Any]) -> set[str]:
    """Those a story may open on now."""
    from app.apps.rpg.rules.aspirations.kinds import met

    return {npc_id for npc_id in reached(simulation) if met(simulation, npc_id)
            and (troubles_known(simulation, npc_id) or wish_known(simulation, npc_id))}


__all__ = ["could_have", "reached", "troubles_known", "wish_known"]
