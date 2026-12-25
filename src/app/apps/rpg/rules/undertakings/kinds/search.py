"""``search``: looking for someone who is missing (docs/rpg/design/undertakings.md, section 5; finding out, step 6).
Pure.

Someone is ``missing`` to their close kin when the watch has them in the cells and the kin live in another
settlement: nobody came to tell them (``lost``, once a day, settled again when the one missing is free or dead). The
search asks, one talk after another, up to two who could know: those who saw them taken, then the watch that holds
them. Found when one of them tells (their candour); too late when the one missing died first; given up otherwise.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T
from app.apps.rpg.foundation.state.settlements import settlement_of

KIND = "search"
ANSWERS = ("missing",)
LAWLESS = False
ASKED_MOST = 2
TELLS = 60  # in a hundred, at candour 3: one who could know says so


def weight(character: Any) -> int:
    return character.trait("warmth") * 2


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    return [("ask", [])]


def _act_of(simulation: Mapping[str, Any], missing: str) -> dict[str, Any]:
    from app.apps.rpg.rules.crime.others import acts

    return next((row for _, row in sorted(acts(simulation).items())
                 if _s(_d(_d(row.get("doers")).get(missing)).get("state")) == "held"), {})


def who_could_know(simulation: Mapping[str, Any], missing: str) -> list[str]:
    """Those who saw them taken, then the watch that holds them, living, never the one missing."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.crime import law as L

    act = _act_of(simulation, missing)
    seen = [_s(_d(row).get("npc_id")) for row in _l(act.get("seen"))]
    world = _d(_sections.world_model_of(simulation))
    guards = sorted(L.guards(world, _s(act.get("law_id")))) if act.get("law_id") else []
    found = dict.fromkeys(npc for npc in [*seen, *guards] if K.is_person(simulation, npc) and npc != missing
                          and K.alive(simulation, npc))
    return list(found)


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    missing = _s(trouble.get("about"))
    asked = [one for one in who_could_know(simulation, missing) if one != npc_id]
    pairs = [(npc_id, one, T.place_for(simulation, one, settlement)) for one in asked]
    for count in range(min(ASKED_MOST, len(pairs)), 0, -1):  # as many as can be met, in order
        steps = T.talks(simulation, pairs[:count], settlement, day)
        if steps is not None:
            return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble,
                            settlement=settlement, day=day, aim={"for": missing, "asked": [p[1] for p in pairs[:count]]},
                            steps=steps)
    return None


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import kinship as K

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    trouble = T.trouble_of(simulation, undertaking)
    if not trouble or trouble.get("state") != "open":
        return T.ended(undertaking, today, "dropped", {"settled_before": True})
    missing = _s(_d(undertaking.get("aim")).get("for"))
    if not K.alive(simulation, missing):
        return [TroubleSettled(trouble_id=_s(trouble.get("id")), how="lapsed", day=today),
                *T.ended(undertaking, today, "failed", {"too_late": True})]
    uid = _s(undertaking.get("id"))
    for one in _l(_d(undertaking.get("aim")).get("asked")):
        tells = TELLS + 10 * (T.character(simulation, _s(one)).trait("candour") - 3)
        if T.roll(simulation, f"search:{_s(one)}", uid, today) < tells:
            return [TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today),
                    *T.ended(undertaking, today, "worked", {"found": missing, "told_by": _s(one)})]
    return T.ended(undertaking, today, "failed", {"given_up": True})


def lost(simulation: Mapping[str, Any], day: int, pending: int = 0) -> list[StateChange]:
    """The day's ``missing`` troubles: close kin in another settlement of someone in the cells; and those settled
    because the one missing is free again or dead."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.foundation.state.undertakings_book import TROUBLES_OPEN
    from app.apps.rpg.rules.crime.others import acts, held_now
    from app.apps.rpg.rules.undertakings.troubles import open_of, troubles
    from app.apps.rpg.rules.word.reputation import person_settlement

    held = held_now(simulation, day)
    opened = open_of(simulation)
    out: list[StateChange] = []
    for row in opened:
        if _s(row.get("kind")) == "missing" and _s(row.get("about")) not in held:
            out.append(TroubleSettled(trouble_id=_s(row.get("id")), how="lapsed", day=day))
    until: dict[str, int] = {}
    for row in acts(simulation).values():
        for npc, doer in _d(row.get("doers")).items():
            if _s(_d(doer).get("state")) == "held" and int(_d(doer).get("until") or 0) > day:
                until[npc] = max(until.get(npc, 0), int(_d(doer).get("until") or 0))
    # one trouble a kin for each stay in the cells, open or already answered: a search that found them isn't begun
    # again while they are still held (the stay is known by the day it ends)
    have = {(_s(row.get("who")), _s(row.get("about"))) for row in opened if _s(row.get("kind")) == "missing"} | {
        (_s(row.get("who")), _s(row.get("about"))) for row in troubles(simulation).values()
        if _s(row.get("kind")) == "missing" and _s(row.get("about")) in until
        and int(_d(row.get("cause")).get("until") or -1) == until[_s(row.get("about"))]}
    room = TROUBLES_OPEN - len(opened) - pending  # ``pending`` already being made today
    world = _d(_sections.world_model_of(simulation))
    for missing, jail in sorted(held.items()):
        where = settlement_of(world, jail)
        for kin in K.close_kin(simulation, missing):
            if room <= 0:
                return out
            if (kin, missing) in have or not K.is_person(simulation, kin) or K.is_minor(simulation, kin) \
                    or person_settlement(simulation, kin) in ("", where):
                continue
            out.append(TroubleBegan(trouble={"id": f"trouble:{day}:{kin}:missing:{missing}", "who": kin,
                                             "kind": "missing", "about": missing, "sum": 0,
                                             "cause": {"from": "held", "until": until.get(missing, 0)},
                                             "since": day}))
            room -= 1
    return out


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "follows", "lost", "means", "raised", "settled", "weight",
           "who_could_know"]
