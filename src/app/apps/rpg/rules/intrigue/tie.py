"""When a law writes the hero's name under a coat (stealth-and-intrigue.md, section 8, "Tying a guise to the hero").
A law ties a look once, and with it every open case it holds under that look. Until then the watch deals with whoever
the coat is: ``as_stranger`` is the campaign as such an arrest reads it, with the coat's cases and nothing of the
hero's own; ``as_tied`` the one the same arrest reads once somebody writes down who they are. Pure."""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    GuiseTied,
    OffenceSettled,
    StandingChanged,
    StandingLost,
    StateChange,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.marks import HERO


def is_law(change: StateChange) -> bool:
    """Whether a pending change is the law's or a guise's own: what a reading of the record lays over the campaign
    (a tick's ``pending`` holds the world's too)."""
    from app.apps.rpg.foundation.state.extract import CHANGE_SECTIONS

    return isinstance(change, (StandingChanged, StandingLost)) or CHANGE_SECTIONS.get(change.type) in ("law", "intrigue")


def lawful(changes: Iterable[StateChange]) -> list[StateChange]:
    return [change for change in changes if is_law(change)]


def rest(changes: Iterable[StateChange]) -> list[StateChange]:
    return [change for change in changes if not is_law(change)]


def cases_of(simulation: Mapping[str, Any], law_id: str, look: str) -> list[dict[str, Any]]:
    """The open cases the law holds under ``look`` and no name of the hero's, by incident."""
    return [{**row, "incident_id": incident} for incident, row in sorted(L.cases(simulation, law_id).items())
            if row.get("status") == LB.OPEN and not row.get("identified")
            and _s(R.guise_of(simulation, law_id, incident).get("look")) == look]


def tied_to(simulation: Mapping[str, Any], look: str) -> list[str]:
    return sorted(_s(law) for law in _d(S.guise(simulation, look).get("tied")))


def tie(simulation: Mapping[str, Any], law_id: str, look: str, *, how: str = "tied",
        ways: Mapping[str, str] | None = None, pending: Sequence[StateChange] = (),
        own: Mapping[str, tuple[int, int]] | None = None) -> list[StateChange]:
    """Every open case ``law_id`` holds under ``look`` put to the hero, each by its way (``ways``, else ``how``), and
    the look tied with that law. ``own``: an incident whose fine is assessed already, and paid ((assessed, paid))."""
    if not law_id or not look:
        return []
    over = R.applied(simulation, lawful(pending))
    out: list[StateChange] = []
    for row in cases_of(over, law_id, look):
        incident = _s(row.get("incident_id"))
        act = _d(LB.act(L.state(over), _s(row.get("act_id"))))
        assessed, paid = (own or {}).get(incident, (None, 0))
        now = R.applied(over, out) if out else over
        way = (ways or {}).get(incident) or ("witness" if _seen_to_be_hero(act) else how)
        out += R.identify(now, law_id=law_id, incident_id=incident, kind=_s(row.get("kind")),
                          how=way, value=int(row.get("value") or 0), assessed=assessed,
                          paid=paid, sacred=R.sacred(over, act or row), tying=True)
    if S.guise(over, look) and law_id not in tied_to(over, look):
        out.append(GuiseTied(look=look, to=law_id, how=how, day=L.today(simulation)))
    return out


def known_in(simulation: Mapping[str, Any], look: str, settlement: str, *, how: str) -> list[StateChange]:
    """The look put to the hero in a settlement by what is said there: a claim, or a witness who knows who wore it."""
    if not settlement or not S.guise(simulation, look) or settlement in tied_to(simulation, look):
        return []
    return [GuiseTied(look=look, to=settlement, how=how, day=L.today(simulation))]


def unknown_in(simulation: Mapping[str, Any], law_id: str) -> bool:
    """Whether the hero goes in a look ``law_id`` has no name for."""
    look = S.worn(simulation)
    return bool(look) and law_id not in tied_to(simulation, look)


def names_worn(simulation: Mapping[str, Any], law_id: str, *, how: str) -> list[StateChange]:
    """The look worn put to the hero, where the law had no name for it yet."""
    return tie(simulation, law_id, S.worn(simulation), how=how) if unknown_in(simulation, law_id) else []


def at_once(simulation: Mapping[str, Any], act: Mapping[str, Any], *, how: str, pending: Sequence[StateChange] = ()
            ) -> list[StateChange]:
    """An act put to the hero there and then, whatever they wore (a confession, a customs search, a ward, a trail): as
    ``record.reported`` puts one done barefaced, and the look it was done in tied with it."""
    known = R.reported(simulation, act, how=how, pending=pending)
    law_id, look = _s(act.get("law_id")), _s(_d(act.get("guise")).get("look"))
    if not look or not law_id:
        return known
    return [*known, *tie(simulation, law_id, look, how=how, ways={R.incident_of(_s(act.get("act_id"))): how},
                         pending=[*pending, *known])]


def _seen_to_be_hero(act: Mapping[str, Any]) -> bool:
    """Whether somebody who knew the hero under the look has told the law of it."""
    return any(_s(_d(row).get("saw")) == HERO and (
        _s(_d(row).get("done")) == "reported" or _s(_d(row).get("decision")) in {"arrest", "call"})
        for row in _l(act.get("decisions")))


def due(simulation: Mapping[str, Any], pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str]]:
    """The turn's, or the tick's, ties: a case reported by somebody who knew the hero under the look, or one that came
    to be known under a look this law has already put to the hero."""
    if not S.part_of(simulation).get("guises") and not S.worn(simulation):
        return [], []
    over = R.applied(simulation, lawful(pending)) if pending else simulation
    out: list[StateChange] = []
    lines: list[str] = []
    for law_id in L.laws_known(over):
        by_look: dict[str, dict[str, str]] = {}
        for incident, row in sorted(L.cases(over, law_id).items()):
            look = _s(R.guise_of(over, law_id, incident).get("look"))
            if row.get("status") != LB.OPEN or row.get("identified") or not look:
                continue
            act = _d(LB.act(L.state(over), _s(row.get("act_id"))))
            if _seen_to_be_hero(act) or law_id in tied_to(over, look):
                by_look.setdefault(look, {})[incident] = "witness"
        for look, ways in by_look.items():
            count = len(cases_of(over, law_id, look))
            out += tie(over, law_id, look, ways=ways, pending=out)
            lines.append(line(over, look, count))
    return out, lines


def line(simulation: Mapping[str, Any], look: str, count: int) -> str:
    """What the player is told when a law ties a look: which cases came with it."""
    words = S.words(simulation, look) or "that coat"
    came = "what was put to them" if count == 1 else f"all {count} charges put to them"
    return f"The watch has your name for {words}, and with it {came}."


def as_stranger(simulation: Mapping[str, Any], law_id: str, look: str, *, pending: Sequence[StateChange] = ()
                ) -> dict[str, Any]:
    """The campaign as an arrest of whoever wears ``look`` reads it: the look's cases as though theirs, no other
    offence of the hero's and no standing."""
    over = R.applied(simulation, lawful(pending))
    mine = [_s(row.get("incident_id")) for row in L.open_offences(over, law_id)]
    out: list[StateChange] = []
    if mine:
        out.append(OffenceSettled(law_id=law_id, incident_ids=mine, how="dropped"))
    out += tie(over, law_id, look, how="tied")
    out = [change for change in out if not isinstance(change, (StandingChanged, StandingLost, GuiseTied))]
    group = L.group_of(law_id)
    standing = int(_d(_sections.group_standing_of(over)).get(group) or 0) if group else 0
    if standing:
        out.append(StandingChanged(group_id=group, delta=-standing, source="crime:stranger"))
    return R.applied(over, out)


def as_tied(simulation: Mapping[str, Any], law_id: str, look: str, *, how: str = "tied",
            pending: Sequence[StateChange] = ()) -> tuple[dict[str, Any], list[StateChange]]:
    """The campaign once the watch has the hero's name for ``look``, and the changes that write it."""
    ties = tie(simulation, law_id, look, how=how, pending=pending)
    return R.applied(simulation, [*lawful(pending), *ties]), ties


def owed(simulation: Mapping[str, Any], law_id: str, look: str, *, pending: Sequence[StateChange] = ()) -> int:
    """What is owed for what was done in ``look``, once the stolen things of it the hero holds have gone back."""
    return L.legal_status(reading(simulation, law_id, look, pending=pending), law_id).fine_due


def reading(simulation: Mapping[str, Any], law_id: str, look: str, *, pending: Sequence[StateChange] = ()) -> dict[str, Any]:
    """``as_stranger`` with what was stolen in that look back with its owners: what an arrest of the look asks, and
    whether it can be paid or talked down."""
    sim = as_stranger(simulation, law_id, look, pending=pending)
    return R.applied(sim, R.settle_property(sim, law_id=law_id))


def arrest_look(simulation: Mapping[str, Any], law_id: str = "") -> str:
    """The look an arrest under way took the hero in, while its law has no name for it; "" otherwise."""
    combat = _d(_sections.combat_state_of(simulation))
    law = _s(combat.get("law"))
    look = _s(combat.get("guise"))
    return look if look and law and (not law_id or law == law_id) and law not in tied_to(simulation, look) else ""


def read_by(simulation: Mapping[str, Any], law_id: str) -> Mapping[str, Any]:
    """The campaign as the arrest under way reads the record: a stranger's while it has no name for the look."""
    look = arrest_look(simulation, law_id)
    return reading(simulation, law_id, look) if look else simulation


__all__ = ["arrest_look", "as_stranger", "as_tied", "at_once", "cases_of", "due", "is_law", "known_in", "lawful", "line", "names_worn", "owed",
           "read_by", "reading", "rest", "tie", "tied_to", "unknown_in"]
