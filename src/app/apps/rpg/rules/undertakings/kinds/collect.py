"""``collect``: asking for what one is owed (docs/rpg/design/undertakings.md, section 5). Pure.

It answers someone else's open ``owes`` that names the leader (``NAMED``): read from the debtor's trouble, never kept
twice, so debts made before it existed can be collected. It must have the debtor's place known and the debt open. One
talk, then both characters and the sum decide: **paid** (the trouble settled, paid), **more time** (it stays open, its
kind not tried again for a while), **forgiven**, or a **quarrel** of the one owed with the debtor. Between two people of one town's
households there is no coin to move (section 6); a stall's purse is the economy's.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "collect"
ANSWERS = ("owes",)
NAMED = True  # the trouble is the debtor's, about the leader
LAWLESS = False


def weight(character: Any) -> int:
    return character.trait("greed") + character.trait("candour")


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    return _s(trouble.get("about")) not in ("", "hero")


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    return [("ask", [])]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    debtor = _s(trouble.get("who"))
    if _s(trouble.get("about")) != npc_id or not debtor:
        return None
    steps = T.talks(simulation, [(npc_id, debtor, T.place_for(simulation, debtor, settlement))], settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"from": debtor, "sum": int(trouble.get("sum") or 0)}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    trouble = T.trouble_of(simulation, undertaking)
    if not trouble or trouble.get("state") != "open":
        return T.ended(undertaking, today, "dropped", {"settled_before": True})
    owed, debtor = T.leader(undertaking), _s(trouble.get("who"))
    mine, theirs = T.character(simulation, owed), T.character(simulation, debtor)
    roll = T.roll(simulation, "collect", _s(undertaking.get("id")), today)
    pays = 30 + 8 * (theirs.trait("candour") - 3) - 8 * (theirs.trait("greed") - 3)
    forgives = pays + 10 + 6 * (mine.trait("warmth") - 3)
    trouble_id = _s(trouble.get("id"))
    if roll < pays:
        return [TroubleSettled(trouble_id=trouble_id, how="paid", day=today),
                *T.ended(undertaking, today, "worked", {"paid": True})]
    if roll < forgives:
        return [TroubleSettled(trouble_id=trouble_id, how="forgiven", day=today),
                *T.ended(undertaking, today, "worked", {"forgiven": True})]
    if mine.trait("temper") >= 4:
        quarrel = {"id": f"trouble:{today}:{owed}:quarrel:{debtor}", "who": owed, "kind": "quarrel", "about": debtor,
                   "cause": {"from": "collect", "undertaking": _s(undertaking.get("id"))}, "since": today}
        return [TroubleBegan(trouble=quarrel), *T.ended(undertaking, today, "failed", {"quarrel": True})]
    return T.ended(undertaking, today, "failed", {"more_time": True})


__all__ = ["ANSWERS", "KIND", "LAWLESS", "NAMED", "begun", "follows", "means", "raised", "settled", "takes", "weight"]
