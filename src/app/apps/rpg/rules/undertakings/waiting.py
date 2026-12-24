"""A trouble comes first (docs/rpg/design/life-stories-next.md, section 2). Pure.

What someone wants from life waits each day a trouble of their own is open and a plan is at it, a friend's plan too,
or they could begin one that answers it. That they are resting between two plans changes nothing.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s


def _could(simulation: Mapping[str, Any], npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
           ill: Collection[str], lawless_never: Collection[str] | None) -> bool:
    """Whether they could begin a plan of their own today that answers it."""
    from app.apps.rpg.rules.undertakings.bent import character_of
    from app.apps.rpg.rules.undertakings.choose import KINDS, _asking
    from app.apps.rpg.rules.undertakings.people import never_picked
    from app.apps.rpg.rules.undertakings.troubles import tried

    character, crossed = character_of(simulation, npc_id), tried(trouble, day)
    for kind, module in sorted(KINDS.items()):
        if (_s(trouble.get("kind")) not in module.ANSWERS or kind in crossed or getattr(module, "NAMED", False)
                or getattr(module, "HELPS", False) or module.weight(character) <= 0):
            continue
        if hasattr(module, "takes"):
            if not module.takes(simulation, trouble):
                continue
        elif _s(trouble.get("about")) == "hero":
            continue
        if module.LAWLESS and npc_id in (never_picked(simulation, lawless=True) if lawless_never is None else lawless_never):
            continue
        if any(module.begun(simulation, npc_id=npc_id, trouble=trouble, settlement=settlement, day=day, trade=trade,
                            undertaking_id="undertaking:tried") is not None
               for trade in _asking(module.means(simulation, npc_id, settlement), set(ill))):
            return True
    return False


def waits(simulation: Mapping[str, Any], npc_id: str, day: int, *, ill: Collection[str] = (),
          lawless_never: Collection[str] | None = None) -> str:
    """The trouble that comes before what they want, or ''."""
    from app.apps.rpg.rules.aspirations.nature import settlement_of
    from app.apps.rpg.rules.undertakings.troubles import open_of

    mine = open_of(simulation, npc_id)
    taken = next((_s(row.get("id")) for row in mine if _s(row.get("answering"))), "")
    if taken or not mine:
        return taken
    settlement = settlement_of(simulation, npc_id)
    return next((_s(row.get("id")) for row in mine
                 if _could(simulation, npc_id, row, settlement, day, ill, lawless_never)), "")


__all__ = ["waits"]
