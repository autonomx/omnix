"""Whether the rules people's lives need for a story hold (docs/rpg/design/life-stories.md, step 1).

One switch while they are measured, off as shipped: nothing they would write is written while it is off. It goes away
in step 2, when they hold for every campaign.
"""
from __future__ import annotations

HOLD = False


def on() -> bool:
    return HOLD


__all__ = ["on"]
