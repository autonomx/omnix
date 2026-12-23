"""The hero's past trades with somebody, as their line's writer is told them."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.economy.trade import coins

DEALINGS_TOLD = 3  # the most of the hero's past trades with someone that their line's writer is told


def dealings_with(simulation: Mapping[str, Any], provider_id: str, *, met: bool = False) -> tuple[str, ...]:
    """The hero's last trades with ``provider_id`` from the campaign's ledger (``TradeRemembered``), oldest first, as
    their line's writer is told them: "the hero bought 2 × Healing Potion from them for 6 silver". ``met``: those with
    the one they take the hero for now (stealth-and-intrigue.md, 18), not all the hero knows of."""
    from app.apps.rpg.rules.intrigue.rows import same_one

    rows = [_d(row) for row in _l(_d(simulation.get("trade")).get("ledger"))
            if _s(_d(row).get("provider_id")) == provider_id and _s(_d(row).get("what"))
            and (not met or same_one(simulation, provider_id, _d(row)))]
    told: list[str] = []
    for row in rows[-DEALINGS_TOLD:]:
        what, paid = _s(row.get("what")), int(row.get("copper") or 0)
        price = f"for {coins(paid, simulation)}" if paid else "for nothing"
        told.append(f"the hero sold them {what} {price}" if _s(row.get("deal")) == "sold"
                    else f"the hero bought {what} from them {price}")
    return tuple(told)


__all__ = ["DEALINGS_TOLD", "dealings_with"]
