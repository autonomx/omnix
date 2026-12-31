"""``sabotage``: spoiling another's goods or works (docs/rpg/design/undertakings.md, section 5; more crime, step 6).
Pure.

It answers a ``wronged`` its leader holds against a named person of the world (not the hero, whose is ``revenge``),
a wrong found out by ``investigate`` among them. It is fit for whom ``burgle`` is, weighed by temper. Its aim is a
place of the wronger's with a strongbox, in the leader's settlement and in reach: it is ``burgle``'s steps and window
(``burgle.begun``), done by ``crime.others.commit`` as a ``sabotage``: nothing taken, the one it lands on finding it at
once (a ``wronged`` of their own with no doer named, which ``investigate`` may answer), the watch working the case as
for a theft. Done is the leader's wrong answered. What is spoiled isn't yet taken from the market's goods.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import StateChange, TroubleSettled, UndertakingEnded, UndertakingSettled
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules.crime.notice import DONE_BANDS
from app.apps.rpg.rules.undertakings.kinds import burgle as B
from app.apps.rpg.rules.undertakings.troubles import troubles

KIND = "sabotage"
ANSWERS = ("wronged",)
LAWLESS = True
fit = B.fit


def weight(character: Any) -> int:
    return character.trait("temper") * 2 if fit(character) else 0


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    return K.is_person(simulation, trouble.get("about"))


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    return [(place, []) for place, _ in B.means(simulation, npc_id, settlement)]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    place, _ = trade
    if P.box_owner(simulation, place) != _s(trouble.get("about")):
        return None  # only the wronger's own place
    record = B.begun(simulation, npc_id=npc_id, trouble=trouble, settlement=settlement, day=day, trade=trade,
                     undertaking_id=undertaking_id)
    if record is None:
        return None
    return {**record, "kind": KIND, "aim": {**_d(record.get("aim")), "against": _s(trouble.get("about"))}}


raised = B.raised
settled = B.settled
skill = B.skill


def follows(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """Nothing is kept: done, the leader's wrong is answered, and it ends."""
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    out: list[StateChange] = []
    if trouble.get("state") == "open" and _s(_d(undertaking.get("end")).get("result")) == "worked":
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today))
    return [*out, UndertakingEnded(undertaking_id=_s(undertaking.get("id")), day=today)]


def at_window(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], minute: int, since: int, *,
              hero: str = "") -> list[StateChange]:
    """Done at its minute with those who are there; a warning, the watch waiting or a tool spoiled stop it as they
    stop a burglary."""
    from app.apps.rpg.rules.crime.others import commit

    undertaking_id = _s(undertaking.get("id"))
    stopped = B._settled_at(simulation, {**undertaking, "steps": []}, minute, since) if (
        _d(_d(undertaking.get("aim")).get("warned")) or B._waiting(undertaking, _s(
            _d(undertaking.get("window")).get("at")))) else []
    if stopped:
        return [*B.seen_by(stopped, hero), *B._with_hero(simulation, undertaking, stopped, minute, hero)]
    place = _s(_d(undertaking.get("window")).get("at"))
    day = minute // B.DAY
    steps = [_d(step) for step in undertaking.get("steps") or []]
    spoiled = [_s(step.get("step")) for step in steps if _s(step.get("state")) == "spoiled"]
    if any(_s(step.get("does")) == "get_tool" for step in steps if _s(step.get("step")) in spoiled):
        changes: list[StateChange] = [UndertakingSettled(undertaking_id=undertaking_id, result="failed",
                                                         cause={"spoiled": spoiled}, day=day)]
        return [*changes, *B._wondering(undertaking, "spoiled", day)]
    changes, _, band = commit(simulation, act_id=f"act:{undertaking_id}", undertaking=undertaking, place=place,
                              minute=minute, since=since, skill=skill(simulation, undertaking), kind=KIND)

    result = "worked" if band in DONE_BANDS else "failed"
    changes = [*B.seen_by(changes, hero), UndertakingSettled(undertaking_id=undertaking_id, result=result,  # type: ignore[arg-type]
                                            cause={"act": f"act:{undertaking_id}", "band": band}, day=day)]
    return [*changes, *B._with_hero(simulation, undertaking, changes, minute, hero)]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "at_window", "begun", "fit", "follows", "means", "raised", "settled",
           "skill", "takes", "weight"]
