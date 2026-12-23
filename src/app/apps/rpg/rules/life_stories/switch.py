"""Whether the rules people's lives need for a story hold (docs/rpg/design/life-stories.md, step 1), and whom the
player follows while there is no story yet to say so.

One switch while they are measured, off as shipped: nothing they would write is written while it is off. It goes away
in step 2, when they hold for every campaign.
"""
from __future__ import annotations

HOLD = False
FOLLOWED: frozenset[str] = frozenset()  # whom a measured run follows; the story's own record says it from step 3
SHORT_RESTS = False  # whether they rest less between plans
LEAVES = True  # whether an ended trouble may leave another behind it
FRESH = True  # whether nobody rests before answering what an ended trouble left
WAYS = True  # whether only somebody with a way out of their work comes to want out of it
OWN = True  # whether they have a day's chance of their own, besides their town's


def on() -> bool:
    return HOLD


__all__ = ["on"]
