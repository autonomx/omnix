"""How things stand with somebody, as far as the hero knows (docs/rpg/design/life-stories-next.md, section 5). Pure.

One is taken when a story opens and one when it ends, by the same rule, and the last chapter holds the two against each
other (``closing``). A picture has only what the hero knows then: no sum but that of a debt between the two of them,
and nothing at all where they know nothing. What the person wants comes with the last step of it they heard of, and
whom they are at odds with comes with how the two stand, where the hero knows that.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import part, who

FRIENDLY, WARY, NEUTRAL = "friendly", "wary", "neutral"
READY, FALLEN_OUT = "ready", "fallen_out"  # how two at odds stand: one is ready to talk, or the quarrel is open


def whom(kind: Any, about: Any) -> str:
    """The other one in a trouble the hero knows of, as they know it: who did somebody a wrong is never said."""
    return _s(about) if about == E.HERO or kind != "wronged" else ""


def _with_hero(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How they stand toward the hero, "" where the two have hardly met."""
    from app.apps.rpg.rules.dialogue.disposition import relation_known
    from app.apps.rpg.rules.dialogue.plan import FRIENDLY_TRUST
    from app.apps.rpg.rules.intrigue.esteem import shown_trust

    if not relation_known(simulation, npc_id):
        return ""
    trust = shown_trust(simulation, npc_id)
    return FRIENDLY if trust >= FRIENDLY_TRUST else WARY if trust < 0 else NEUTRAL


def wish_step(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any]) -> dict[str, Any]:
    """The last step of their wish the hero knows of, put as the event it was (``events.Turn.wish``); {} for none."""
    from app.apps.rpg.rules.life_stories.learning import CARD, learned, people_known

    for step in map(_d, reversed(_l(wish.get("steps")))):
        how, other, uid, by = (_s(step.get(key)) for key in ("how", "with", "undertaking", "hero"))
        row = {"kind": E.WISH, "of": _s(wish.get("id")), "how": how, "day": int(step.get("day") or 0),
               "who": [npc_id, *([other] if other else [])], "what": _s(wish.get("wants")),
               "to": dict(_d(wish.get("of"))), "n": int(step.get("n") or 0), "need": _s(step.get("need")), "with": other,
               "trouble": _s(step.get("trouble")), "plan": uid, "by": by, "reason": _s(step.get("why")),
               "hero": {"sides": [part.FOR]} if by else {}}
        if how in E.WISH_ENDS or not (way := learned(row, simulation)):
            continue
        if way == CARD and other not in people_known(row, simulation, frozenset()):
            row.update({"with": ""}, who=[npc_id])
        return {key: value for key, value in row.items() if value and key != "hero"}
    return {}


def _at_odds(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """Everyone there is something to make up with, as far as the hero knows: ``{"with", "how"}``, and ``to`` for which
    of the two is ready to talk. No ``how`` where they know only that one of them wants peace."""
    from app.apps.rpg.rules.undertakings.need import known
    from app.apps.rpg.rules.undertakings.peace import known_pairs, quarrels, trying

    out: list[dict[str, Any]] = []
    for pair in known_pairs(simulation).values():
        if npc_id not in pair:
            continue
        other = pair[1] if pair[0] == npc_id else pair[0]
        if attempt := trying(simulation, *pair):
            out.append({"with": other, "how": READY, "to": _s(attempt.get("to"))})
        else:
            out.append({"with": other, **({"how": FALLEN_OUT} if set(quarrels(simulation, *pair)) & set(known(simulation))
                                          else {})})
    return out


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
            "between": _at_odds(simulation, npc_id),
            "wish": {"what": M.WISH, "id": _s(wish.get("id")), "wants": _s(wish.get("wants")),
                     "of": dict(wish.get("of") or {}), "state": _s(wish.get("state")),
                     **({"step": step} if (step := wish_step(simulation, npc_id, wish)) else {})} if wish else {}}
    return {key: value for key, value in rows.items() if value}


__all__ = ["FALLEN_OUT", "FRIENDLY", "NEUTRAL", "READY", "WARY", "taken", "whom"]
