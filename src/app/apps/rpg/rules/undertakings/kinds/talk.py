"""What the ordinary kinds share (docs/rpg/design/undertakings.md, sections 5 and 16, step 6): a talk with someone at an
hour both have free, then a decision from both characters. Pure.

A talk is an ``ask_about`` step with ``with``: both must be at its place for its hour (``steps.take``), or it is
missed once and planned again, then failed. ``record`` builds the undertaking; ``done``, ``failed`` and ``pending``
read its steps; ``ended`` closes one with its result; ``roll`` is the seeded decision, by purpose.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, UndertakingEnded, UndertakingSettled
from app.apps.rpg.rules import meeting_places as M
from app.apps.rpg.rules.acquaintance import sleeps_in
from app.apps.rpg.rules.undertakings.troubles import troubles

DAY = 1440


def place_for(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> str:
    """Where someone can be talked to: their home if it is a place, else where they work, else the market."""
    from app.apps.rpg.rules.occupation import work_of

    work = work_of(simulation, npc_id)
    return (sleeps_in(simulation, npc_id) or (work.place if work and not work.guessed else "")
            or M.anchor_of(simulation, settlement))


def talks(simulation: Mapping[str, Any], pairs: Sequence[tuple[str, str, str]], settlement: str, day: int
          ) -> list[dict[str, Any]] | None:
    """One ``ask_about`` step for each (who, with, place), one after another; None when one can't be planned."""
    from app.apps.rpg.rules.undertakings.steps import plan_meeting

    steps: list[dict[str, Any]] = []
    first = day + 1
    for index, (who, other, place) in enumerate(pairs, start=1):
        hour = plan_meeting(simulation, who, other, [place], first, settlement)
        if hour is None:
            return None
        steps.append({"step": f"s{index}", "does": "ask_about", "who": who, "with": other, **hour})
        first = hour["from"] // DAY + 1
    return steps


def record(*, kind: str, undertaking_id: str, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
           aim: Mapping[str, Any], steps: list[dict[str, Any]], pot: str = "") -> dict[str, Any]:
    return {"id": undertaking_id, "kind": kind, "settlement": settlement,
            "members": [{"npc_id": npc_id, "role": "leader", "since": day}], "aim": dict(aim),
            "why": why_of(trouble), "steps": steps, "stage": "getting_ready", "since": day,
            **({"pot": pot} if pot else {})}


def why_of(trouble: Mapping[str, Any]) -> dict[str, str]:
    """What an undertaking answers: a trouble, or an aspiration's need (npc-lives.md, section 5)."""
    if _s(trouble.get("aspiration")):
        return {"aspiration": _s(trouble.get("aspiration")), "need": _s(trouble.get("need"))}
    if _s(trouble.get("life")):  # a life that changes: no trouble, a pair or a place (lives-that-change.md)
        return {"life": _s(trouble.get("life")), "with": _s(trouble.get("about"))}
    return {"trouble": _s(trouble.get("id"))}


def states(undertaking: Mapping[str, Any]) -> dict[str, str]:
    return {_s(_d(row).get("step")): _s(_d(row).get("state")) for row in _l(undertaking.get("steps"))}


def failed(undertaking: Mapping[str, Any]) -> str:
    return next((name for name, state in sorted(states(undertaking).items()) if state == "failed"), "")


def done(undertaking: Mapping[str, Any]) -> bool:
    found = states(undertaking)
    return bool(found) and all(state == "done" for state in found.values())


def ended(undertaking: Mapping[str, Any], today: int, result: str, cause: Mapping[str, Any]) -> list[StateChange]:
    undertaking_id = _s(undertaking.get("id"))
    return [UndertakingSettled(undertaking_id=undertaking_id, result=result, cause=dict(cause), day=today),  # type: ignore[arg-type]
            UndertakingEnded(undertaking_id=undertaking_id, day=today)]


def roll(simulation: Mapping[str, Any], purpose: str, undertaking_id: str, today: int) -> int:
    """0 to 99, seeded by the campaign, the day, the purpose and the undertaking."""
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    return rng_for(seed, today, f"undertakings:{purpose}", stable_sub_index(undertaking_id)).randrange(100)


def leader(undertaking: Mapping[str, Any]) -> str:
    return next((_s(_d(row).get("npc_id")) for row in _l(undertaking.get("members"))
                 if _s(_d(row).get("role")) == "leader"), "")


def trouble_of(simulation: Mapping[str, Any], undertaking: Mapping[str, Any]) -> dict[str, Any]:
    return _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))


def character(simulation: Mapping[str, Any], npc_id: str) -> Any:
    from app.apps.rpg.rules.undertakings.bent import character_of

    return character_of(simulation, npc_id)


def nothing(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """No sum to raise."""
    return []


def follows(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    return []


__all__ = ["character", "done", "ended", "failed", "follows", "leader", "nothing", "place_for", "record", "roll",
           "states", "talks", "trouble_of", "why_of"]
