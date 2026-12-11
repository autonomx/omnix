"""The hero's own dealings with the law (docs/rpg/design/crime-and-law.md, sections 9, 10 and 16): the ``law``
mechanic. Pure.

Its choices are scene entities of kind ``law`` (``law:<choice>``), offered only where they apply:

- **in the cells:** wait out the day, serve the rest, pick the cell's lock, slip past the turnkey;
- **at an arrest** (a fight with the watch): go quietly, and bribe a guard when one would take it;
- **where a guard of the law is on duty here:** pay the fines due (coin first, then the hero's own goods where there
  is a market), and turn yourself in (every act of the hero's under the law that its record hasn't identified is
  confessed, and the watch arrests the hero).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

PREFIX = "law:"
CELL_CHOICES = {"wait_day": "Wait out the day", "serve": "Serve the rest", "pick_lock": "Pick the cell's lock",
                "slip_out": "Slip past the turnkey"}
ARREST_CHOICES = {"go_quietly": "Go quietly", "bribe": "Bribe a guard"}
POST_CHOICES = {"pay": "Pay your fines", "confess": "Turn yourself in"}
MINUTES = 10


@dataclass(frozen=True)
class Dealt:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def choice_of(target_id: str) -> str:
    return target_id.removeprefix(PREFIX) if target_id.startswith(PREFIX) else ""


def _arrest_law(simulation: Mapping[str, Any]) -> tuple[str, list[str]]:
    """The law of the watch the hero is fighting, and its guards still standing; ("", []) for none."""
    combat = _d(_sections.combat_state_of(simulation))
    law_id = _s(combat.get("law"))
    if combat.get("active") is not True or not law_id:
        return "", []
    guards = [_s(_d(row).get("npc_id")) for row in _d(combat.get("participants")).values()
              if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("npc_id"))
              and int(_d(row).get("hp") or 0) > 0 and _s(_d(row).get("status")) not in {"defeated", "fled", "yielded"}]
    return law_id, guards


def unconfessed(simulation: Mapping[str, Any], law_id: str) -> list[dict[str, Any]]:
    """The hero's acts under ``law_id`` its record has not identified: what turning oneself in confesses."""
    section = L.state(simulation)
    out = []
    for act_id, act in sorted(_d(section.get(LB.ACTS)).items()):
        act = _d(act)
        if _s(act.get("law_id")) != law_id:
            continue
        case = LB.case(section, law_id, R.incident_of(act_id))
        if not case.get("identified"):
            out.append({**act, "act_id": act_id})
    return out


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The ``law`` entities on offer now: (id, name)."""
    from app.apps.rpg.rules.crime import bribe, cells, reach

    if cells.held(simulation):
        return [(PREFIX + key, name) for key, name in CELL_CHOICES.items()]
    law_id, guards = _arrest_law(simulation)
    if law_id:
        out = [(PREFIX + "go_quietly", ARREST_CHOICES["go_quietly"])]
        if bribe.guard_to_bribe(simulation, law_id, guards) and bribe.offence_to_drop(simulation, law_id):
            out.append((PREFIX + "bribe", ARREST_CHOICES["bribe"]))
        return out
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return []
    law_id = L.law_at(simulation)
    if not law_id or not reach.here_now(simulation, law_id):
        return []
    out = []
    if L.legal_status(simulation, law_id).fine_due > 0:
        out.append((PREFIX + "pay", POST_CHOICES["pay"]))
    if unconfessed(simulation, law_id) or L.legal_status(simulation, law_id).warrant == "wanted":
        out.append((PREFIX + "confess", POST_CHOICES["confess"]))
    return out


def deal(simulation: Mapping[str, Any], target_id: str, *, turn_key: str) -> Dealt:
    """The ``law`` mechanic's turn, out of a fight: the cells' choices, paying, turning oneself in."""
    from app.apps.rpg.rules.crime import cells

    choice = choice_of(target_id)
    offered = {key for key, _ in choices(simulation)}
    if target_id not in offered:
        return Dealt(lines=["That isn't something you can do with the law here and now."], refused=True)
    if choice in {"wait_day", "serve"}:
        served = cells.serve(simulation, all_of_it=choice == "serve")
        return Dealt(served.changes, served.lines, served.minutes, served.refused)
    if choice in {"pick_lock", "slip_out"}:
        tried = cells.escape(simulation, "pick_lock" if choice == "pick_lock" else "sneak", turn_key=turn_key)
        return Dealt(tried.changes, tried.lines, tried.minutes, tried.refused, tried.rolls)
    if choice == "pay":
        return _pay(simulation)
    if choice == "confess":
        return _confess(simulation, turn_key=turn_key)
    return Dealt(lines=["That is for an arrest."], refused=True)


def _pay(simulation: Mapping[str, Any]) -> Dealt:
    from app.apps.rpg.rules.crime.arrest import can_pay, paid
    from app.apps.rpg.rules.economy.trade import coins

    law_id = L.law_at(simulation)
    due = L.legal_status(simulation, law_id).fine_due
    if not can_pay(simulation, law_id, due):
        return Dealt(lines=[f"Your fines come to {coins(due, simulation)}, more than you can pay."], refused=True)
    changes, lines = paid(simulation, law_id)
    return Dealt(changes, [line.replace(", and the watch lets you go.", ".") for line in lines], MINUTES)


def _confess(simulation: Mapping[str, Any], *, turn_key: str) -> Dealt:
    """Turning oneself in: every unidentified act confessed (identified ``confessed``), then the watch here arrests
    the hero, with the same card as any arrest."""
    from app.apps.rpg.rules.crime import reach
    from app.apps.rpg.rules.crime.arrest import open_arrest

    law_id = L.law_at(simulation)
    confessed: list[StateChange] = []
    standing = int(_d(_sections.group_standing_of(simulation)).get(L.group_of(law_id)) or 0)
    for act in unconfessed(simulation, law_id):
        identified = R.reported(simulation, act, how="confessed", standing_now=standing)
        standing += sum(getattr(change, "delta", 0) for change in identified if change.type == "standing_changed")
        confessed += identified
    lines = ["You tell the watch what you did."] if confessed else ["You give yourself up to the watch."]
    opened = open_arrest(simulation, law_id, reach.here_now(simulation, law_id), turn_key=turn_key,
                         pending=tuple(confessed))
    if opened is None:
        return Dealt(confessed, [*lines, "Nothing is owed; the watch lets you go."], MINUTES)
    changes, said, minutes = opened
    return Dealt([*confessed, *changes], [*lines, *said], max(MINUTES, minutes))


__all__ = ["ARREST_CHOICES", "CELL_CHOICES", "POST_CHOICES", "PREFIX", "Dealt", "choice_of", "choices", "deal",
           "unconfessed"]
