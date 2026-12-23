"""Whether the rules people's lives need for a story hold (docs/rpg/design/life-stories.md, step 1), and whom the
player follows while there is no story yet to say so.

One switch while they are measured, off as shipped: nothing they would write is written while it is off. It goes away
in step 2, when they hold for every campaign.
"""
from __future__ import annotations

HOLD = False
FOLLOWED: frozenset[str] = frozenset()  # whom a measured run follows; the story's own record says it from step 3
SHORT_RESTS = False  # whether they rest less between plans
FIRST = False  # whether they come first when their town's day comes


def on() -> bool:
    return HOLD


__all__ = ["on"]
