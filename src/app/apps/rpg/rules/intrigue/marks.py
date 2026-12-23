"""Whose deed a witness saw (stealth-and-intrigue.md, section 8): an act done in a look is known under the look, but
to those who see through it. ``marked`` writes both on the act as it is committed; ``looks_of`` gives the looks its
witnesses took, which the turn writes beside it. A false name on a bare face is no guise for the law: it saw the face.
Pure."""
from __future__ import annotations

from collections import Counter
from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import ActCommitted, ActNoticed, GuiseLooked, StateChange, TakenFor
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.looks import look, written

HERO = "hero"


def _name_known(simulation: Mapping[str, Any], worn: str, who: Iterable[str]) -> str:
    """The name most of ``who`` know this look by; the lower name on a tie, "" for none."""
    names = Counter(_s(row.get("name")) for npc in sorted(set(who)) for row in [S.taken(simulation, npc)]
                    if _s(row.get("look")) == worn and _s(row.get("name")))
    return min(names, key=lambda name: (-names[name], name)) if names else ""


def shown_now(simulation: Mapping[str, Any], who: Iterable[str] = ()) -> dict[str, str]:
    """The guise an act done now is known under, as ``who`` saw it: {} with no look worn."""
    worn = S.worn(simulation)
    return {"look": worn, "name": _name_known(simulation, worn, who)} if worn else {}


def knows(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether ``npc_id`` sees the hero under the look worn; a wary one saw only the look."""
    return not S.worn(simulation) or look(simulation, npc_id).seen == B.KNOWS


def unnamed(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether what ``npc_id`` tells of the hero now is told of a look: one is worn, and they don't know who wears it.
    Nobody in particular (a stall's hand) knows the hero under none."""
    return bool(S.worn(simulation)) and not (npc_id and knows(simulation, npc_id))


def marked(simulation: Mapping[str, Any], act: ActCommitted) -> ActCommitted:
    """``act`` as its witnesses saw it: with a look worn it keeps the look, and each decision by somebody who knows
    the hero under it is about the hero."""
    if not S.worn(simulation) or act.guise:
        return act
    saw = [_s(row.get("npc_id")) for row in act.decisions]
    rows = [{**row, "saw": HERO} if knows(simulation, _s(row.get("npc_id"))) else dict(row) for row in act.decisions]
    fooled = [npc for npc, row in zip(saw, rows) if row.get("saw") != HERO]
    return act.model_copy(update={"guise": shown_now(simulation, fooled), "decisions": rows})


def before(simulation: Mapping[str, Any], act: ActCommitted, npc_id: str) -> ActCommitted:
    """``act`` as the one person it was done to knows it: under the look, unless they know the hero under it."""
    return act if knows(simulation, npc_id) else act.model_copy(update={"guise": shown_now(simulation, [npc_id])})


def saw(simulation: Mapping[str, Any], npc_id: str, guise: Mapping[str, Any]) -> str:
    """Whom somebody who notices, later, an act done in ``guise`` saw: "hero" once the hero stands there without it, or
    they know them under it."""
    if not guise:
        return ""
    return HERO if S.worn(simulation) != _s(guise.get("look")) or knows(simulation, npc_id) else ""


def looks_of(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """The looks taken by those who noticed the acts among ``changes``, as the campaign was when they were done: each
    who has not looked yet, and for whom ``changes`` holds no look already."""
    worn = S.worn(simulation)
    if not worn:
        return []
    done = {change.npc_id for change in changes if isinstance(change, (GuiseLooked, TakenFor))}
    noticed: list[str] = []
    for change in changes:
        if isinstance(change, ActCommitted) and change.guise:
            noticed += [_s(_d(row).get("npc_id")) for row in _l(change.decisions)]
        elif isinstance(change, ActNoticed):
            noticed.append(change.npc_id)
    out: list[StateChange] = []
    for npc in dict.fromkeys(noticed):
        if npc and npc not in done:
            out += written(simulation, look(simulation, npc))
    return out


__all__ = ["HERO", "before", "knows", "looks_of", "marked", "saw", "shown_now", "unnamed"]
