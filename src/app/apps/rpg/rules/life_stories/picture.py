"""How things stand with somebody, as far as the hero knows (docs/rpg/design/life-stories-next.md, section 5). Pure.

One is taken when a story opens and one when it ends, by the same rule, and the last chapter holds the two against each
other (``closing``). A picture has only what the hero knows then: no sum but that of a debt between the two of them,
and nothing at all where they know nothing.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import who

FRIENDLY, WARY, NEUTRAL = "friendly", "wary", "neutral"


def whom(kind: Any, about: Any) -> str:
    """The other one in a trouble the hero knows of, as they know it: who did somebody a wrong is never said."""
    return _s(about) if about == E.HERO or kind != "wronged" else ""


def _with_hero(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How they stand toward the hero, "" where the two have hardly met."""
    from app.apps.rpg.rules.dialogue.disposition import relation_known, trust_met
    from app.apps.rpg.rules.dialogue.plan import FRIENDLY_TRUST

    if not relation_known(simulation, npc_id):
        return ""
    trust = trust_met(simulation, npc_id)
    return FRIENDLY if trust >= FRIENDLY_TRUST else WARY if trust < 0 else NEUTRAL


def taken(simulation: Mapping[str, Any], npc_id: str, day: int) -> dict[str, Any]:
    from app.apps.rpg.rules.aspirations.nature import settlement_of
    from app.apps.rpg.rules.life_stories.opening import debts
    from app.apps.rpg.rules.occupation import role_of

    wish = who.wish_known(simulation, npc_id)
    troubles = [{"what": M.TROUBLE, "id": row["id"], "kind": _s(row.get("kind")), "who": npc_id,
                 "about": whom(row.get("kind"), row.get("about"))} for row in who.troubles_known(simulation, npc_id)]
    owed = [{"what": M.DEBT, "id": row["id"], "by": E.HERO if _s(row.get("lender")) == E.HERO else npc_id,
             "sum": int(row.get("owed") or 0), "due": int(row.get("due") or 0)} for row in debts(simulation, npc_id)]
    rows = {"day": day, "troubles": troubles, "debts": owed, "work": role_of(simulation, npc_id),
            "home": settlement_of(simulation, npc_id), "hero": _with_hero(simulation, npc_id),
            "wish": {"what": M.WISH, "id": _s(wish.get("id")), "wants": _s(wish.get("wants")),
                     "of": dict(wish.get("of") or {}), "state": _s(wish.get("state"))} if wish else {}}
    return {key: value for key, value in rows.items() if value}


__all__ = ["FRIENDLY", "NEUTRAL", "WARY", "taken", "whom"]
