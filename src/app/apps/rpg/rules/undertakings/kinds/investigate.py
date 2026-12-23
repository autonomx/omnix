"""``investigate``: finding out who did it (docs/rpg/design/undertakings.md, section 5; finding out, step 6). Pure.

It answers a ``wronged`` trouble with no known doer, one another person's act left (``cause.act``). It asks, one talk
after another, up to two of those the watch would go to (``crime.others.pieces``: who saw it, who saw a step), each
telling what they know by their candour. Enough to know (a witness who knew a doer by name, or two pointing to one):
the wrong is known, a ``wronged`` trouble about that doer, and the found pieces go to the watch's case (their finder
kept) unless the one wronged keeps silent (candour under 3). Else it is given up. Others' acts have no hero among their
doers, so the rule of warning (section 10) has nothing to hold here yet.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import OtherActMoved, StateChange, TroubleBegan, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "investigate"
ANSWERS = ("wronged",)
LAWLESS = False
ASKED_MOST = 2
TELLS = 60  # in a hundred, at candour 3
SILENT_BELOW = 3  # candour under this: they keep what they found to themselves


def weight(character: Any) -> int:
    return character.trait("caution") + character.trait("temper")


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    """A wrong with no known doer that an act left."""
    return not _s(trouble.get("about")) and _s(_d(trouble.get("cause")).get("from")) == "act"


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    return [("ask", [])]


def _act(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.crime.others import acts

    return _d(acts(simulation).get(_s(_d(trouble.get("cause")).get("act"))))


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.crime.others import pieces

    act = _act(simulation, trouble)
    if not act:
        return None
    sources = list(dict.fromkeys(_s(piece.get("source")) for piece in pieces(simulation, act)
                                 if K.is_person(simulation, piece.get("source")) and _s(piece.get("source")) != npc_id
                                 and K.alive(simulation, _s(piece.get("source")))))
    pairs = [(npc_id, one, T.place_for(simulation, one, settlement)) for one in sources]
    for count in range(min(ASKED_MOST, len(pairs)), 0, -1):
        steps = T.talks(simulation, pairs[:count], settlement, day)
        if steps is not None:
            return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble,
                            settlement=settlement, day=day,
                            aim={"act": _s(act.get("id")), "asked": [pair[1] for pair in pairs[:count]]}, steps=steps)
    return None


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.crime.others import charged, pieces

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    trouble = T.trouble_of(simulation, undertaking)
    act = _act(simulation, trouble)
    if not trouble or trouble.get("state") != "open" or not act:
        return T.ended(undertaking, today, "dropped", {"settled_before": True})
    uid, leader = _s(undertaking.get("id")), T.leader(undertaking)
    asked = {_s(one) for one in _l(_d(undertaking.get("aim")).get("asked"))}
    found: list[dict[str, Any]] = []
    for piece in pieces(simulation, act):
        source = _s(piece.get("source"))
        if source not in asked:
            continue
        tells = TELLS + 10 * (T.character(simulation, source).trait("candour") - 3)
        if T.roll(simulation, f"investigate:{source}", uid, today) < tells:
            found.append({**piece, "day": today, "found": True, "finder": leader})
    known = [npc for npc in charged(act, found) if K.is_person(simulation, npc)]
    if not known:
        return T.ended(undertaking, today, "failed", {"no_one_knew": True})
    doer = known[0]
    out: list[StateChange] = [
        TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today),
        TroubleBegan(trouble={"id": f"trouble:{today}:{leader}:known:{_s(act.get('id'))}", "who": leader,
                              "kind": "wronged", "about": doer, "sum": 0,
                              "cause": {"from": "investigate", "act": _s(act.get("id")), "depth": 1}, "since": today})]
    told = T.character(simulation, leader).trait("candour") >= SILENT_BELOW and _s(act.get("state")) != "closed"
    if told:
        out.append(OtherActMoved(act_id=_s(act.get("id")), evidence=found, day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"known": doer, "watch": told})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "follows", "means", "raised", "settled", "takes", "weight"]
