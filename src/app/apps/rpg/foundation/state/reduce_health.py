"""Reductions of health: outbreaks and the illnesses, wounds and marks of the world's people."""
from __future__ import annotations

from . import health_book as _health_book, kinship as _kinship
from .changes import (
    HealthDayKept, HealthNoted, OutbreakBegan, OutbreakEnded, OutbreakExposed, OutbreakPeopled, OutbreakSpread,
    PersonCourseChanged, PersonFellSick, PersonRecovered, TreatmentGiven, StateChange,
)
from .reduce_writer import _PLAYER, _WORLD, _Writer, ChangeRejected

_HEALTH = ("simulation_state", "health")
_HEALTH_CHANGES = (PersonFellSick, PersonCourseChanged, PersonRecovered, HealthNoted, OutbreakBegan, OutbreakSpread,
                   OutbreakExposed, OutbreakPeopled, OutbreakEnded, HealthDayKept)


def _health(writer: _Writer, change: StateChange) -> None:
    """Outbreaks and the world's people's illnesses (disease-and-medicine.md, section 10): the ``health`` part's, opened
    when first written; only the world's people fall ill in it, and no minor gravely (Q-490)."""
    people = writer.get(_WORLD + ("npcs",)) or {}
    named = [getattr(change, "npc_id", ""), getattr(change, "healer_id", "")]
    named += list(change.people) if isinstance(change, HealthDayKept) else []
    if any(npc and npc not in people for npc in named):
        raise ChangeRejected("only the world's people fall ill and heal")
    rows = {change.npc_id: [change.course]} if isinstance(change, PersonFellSick) else (
        {change.npc_id: [change.row]} if isinstance(change, PersonCourseChanged) else (
            change.people if isinstance(change, HealthDayKept) else {}))
    grave = sorted(npc for npc, held in rows.items() if any(row.get("grave") is not None for row in held))
    if grave:
        simulation = writer.get(("simulation_state",)) or {}
        if any(_kinship.is_minor(simulation, npc) for npc in grave):
            raise ChangeRejected("a child's illness never turns grave")
    try:
        writer.set(_HEALTH, _health_book.apply(writer.get(_HEALTH) or {}, change))
    except _health_book.HealthRefused as error:
        raise ChangeRejected(str(error)) from error


def _health_moved(writer: _Writer, npc_id: str, *, joins: bool) -> None:
    """Someone's illnesses, immunity, wound, injuries and marks go with them, into the party and out of it (section 3)."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == npc_id), None)
    if row is None:
        return
    if joins:
        part, rows = _health_book.joined(writer.get(_HEALTH) or {}, npc_id)
        if not rows:
            return
        row["conditions"] = [*(row.get("conditions") or ()), *rows]
        writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
    else:
        rows = [dict(held) for held in row.get("conditions") or ()
                if isinstance(held, dict) and held.get("kind") in _health_book.TAKEN]
        if not rows or npc_id not in (writer.get(_WORLD + ("npcs",)) or {}):
            return
        part = _health_book.left(writer.get(_HEALTH) or {}, npc_id, rows)
    writer.set(_HEALTH, part)


def apply_health(writer: _Writer, change: StateChange) -> bool:
    """Apply one of these changes; False when it is another subject's."""
    if isinstance(change, _HEALTH_CHANGES):
        _health(writer, change)
        return True
    # A treatment is an event: what it did to a body is its own changes; word reads who was healed.
    return isinstance(change, TreatmentGiven)
