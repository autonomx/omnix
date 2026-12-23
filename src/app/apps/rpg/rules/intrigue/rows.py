"""Which of the rows kept of the hero belong to the one a person takes them for (stealth-and-intrigue.md, section 18).
Exchanges, trades, quests taken up and asks met each keep the look the hero went in; whoever writes a person's line is
shown those of the one that person sees now, and nothing by which the two could be put together. Pure."""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import in_look
from app.apps.rpg.rules.intrigue.seen_as import THE_HERO, disguised, seen_as, seen_in

_THE_HERO = re.compile(r"\b(the) hero(?: themself)?\b", re.IGNORECASE)


def same_one(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any]) -> bool:
    """Whether ``row``, by the ``look`` it keeps, is of the one ``npc_id`` takes the hero for: somebody taken in, of the
    look they see now (a bare face's whatever name it gave); anybody else, of the hero's bare face and of every look
    they have found out."""
    kept = _d(row.get("look"))
    look = _s(kept.get("look"))
    look = "" if look == B.HERO else look
    whom = seen_as(simulation, npc_id) if disguised(simulation) else THE_HERO
    if whom.fooled:
        return (look or B.FACE) == whom.look
    return not look or not seen_in(simulation, npc_id, look, _s(kept.get("name"))).fooled


def alike(simulation: Mapping[str, Any], first: str, second: str) -> bool:
    """Whether two people take the hero for the same one, so that one call may write for both."""
    if not first or not second or not disguised(simulation):
        return True
    return seen_as(simulation, first).token == seen_as(simulation, second).token


def by_another(simulation: Mapping[str, Any], npc_id: str, value: Any) -> Any:
    """``value``, words about the hero, as somebody taken in is told them: the hero is a third person to them, by name
    where they have heard it, else "somebody"."""
    from app.apps.rpg.rules.dialogue.names import knows_hero_name

    if not value or not disguised(simulation) or not seen_as(simulation, npc_id).fooled:
        return value
    name = _s(_d(_d(simulation.get("player_state"))).get("name")) if knows_hero_name(simulation, npc_id) else ""
    return _said(value, name or "somebody")


def _said(value: Any, who: str) -> Any:
    if isinstance(value, str):
        return _THE_HERO.sub(lambda match: who[:1].upper() + who[1:] if match.group(1)[0] == "T" else who, value)
    if isinstance(value, Mapping):
        return {key: _said(item, who) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_said(item, who) for item in value)
    return value


def doer(simulation: Mapping[str, Any], npc_id: str, look: Mapping[str, Any]) -> str:
    """What ``npc_id`` would call whoever did something in ``look``: "the hero" when they know, else the name they were
    given or what they saw."""
    name = _s(look.get("name"))
    whom = in_look(simulation, npc_id, _s(look.get("look")), name)
    return "the hero" if whom.openly or whom.knew else name or S.words(simulation, whom.look) or "a stranger"


__all__ = ["alike", "by_another", "doer", "same_one"]
