"""``help``: a hand for someone in real need (docs/rpg/design/undertakings.md, section 5). Pure.

It answers someone else's open ``short`` or ``owes`` (``NAMED`` the other way: the helper is anyone who counts the
troubled person a friend, 2 or more, or is their close kin). One talk at the troubled person's place, then hands,
goods and days: **done** settles the trouble when what the helper can spare covers it (their character and the sum),
**not enough** leaves it open. Either way the one helped thinks better of the helper. Between two people of one
town's households no coin moves (section 6).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "help"
ANSWERS = ("short", "owes")
HELPS = True  # the trouble is a friend's or kin's, not the leader's
LAWLESS = False
SPARES = 4  # meals a helper of even character can spare; warmth adds, greed takes away


def weight(character: Any) -> int:
    return character.trait("warmth") * 2 + (6 - character.trait("greed"))


def fond(simulation: Mapping[str, Any], helper: str, troubled: str) -> bool:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.social import ties

    return troubled in K.close_kin(simulation, helper) or ties.warmth(simulation, helper, troubled) >= 2


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    return _s(trouble.get("about")) != "hero"


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    return [("hand", [])]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    troubled = _s(trouble.get("who"))
    if not troubled or troubled == npc_id or not fond(simulation, npc_id, troubled):
        return None
    steps = T.talks(simulation, [(npc_id, troubled, T.place_for(simulation, troubled, settlement))], settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"for": troubled, "sum": int(trouble.get("sum") or 0)}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.rules.life_stories import switch
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings import need
    from app.apps.rpg.rules.undertakings.troubles import _meal

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    trouble = T.trouble_of(simulation, undertaking)
    helper, troubled = T.leader(undertaking), _s(trouble.get("who"))
    if not trouble or trouble.get("state") != "open":
        return T.ended(undertaking, today, "dropped", {"settled_before": True})
    character = T.character(simulation, helper)
    spare = max(1, SPARES + character.trait("warmth") - character.trait("greed")) * max(1, _meal(simulation))
    warmer = ties.moved(simulation, troubled, helper, 1, "helped", today)
    if (need.still_needed(simulation, trouble) if switch.on() else int(trouble.get("sum") or 0)) <= spare:
        return [*warmer, TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid", day=today),
                *T.ended(undertaking, today, "worked", {"helped": True})]
    return [*warmer, *T.ended(undertaking, today, "failed", {"not_enough": True})]


__all__ = ["ANSWERS", "HELPS", "KIND", "LAWLESS", "begun", "follows", "fond", "means", "raised", "settled", "takes",
           "weight"]
