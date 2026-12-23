"""The ``health`` part of the simulation (docs/rpg/design/disease-and-medicine.md, section 10): written by its changes
alone. The hero's and their companions' own conditions are not here but on them.

- ``outbreaks``: the open ones, ``{id: {"id", "kind", "settlement", "severity", "begins", "peak", "wanes", "ends",
  "basis", "cases", "ill", "source", "reached", "exposed", "last_day", "peopled"?}}``, days of the campaign,
  ``OPEN_MOST``; ``peopled``: its people are counted for good. ``ended`` keeps one ``ENDED_KEPT`` days after its end, without who was exposed.
- ``people``: the world's people's condition rows, by person: illnesses, immunity, and what a former companion took with
  them (a wound, injuries, marks). Nobody holds more than ``ILLNESSES_MOST`` illnesses.
- ``served``: what each healer gave the hero today, ``{healer: {"day", "bandage", "splint", "remedies": {name: n},
  "times", "busy"?, "out"?}}``; an earlier day's is dropped by the first of the next, and by the daily step.
- ``caravans_through`` and ``pressures_through``: the last day each was read for.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

OUTBREAKS = "outbreaks"
ENDED = "ended"
PEOPLE = "people"
SERVED = "served"
CARAVANS_THROUGH = "caravans_through"
PRESSURES_THROUGH = "pressures_through"
OPEN_MOST = 12
SETTLEMENT_MOST = 2
REACHED_MOST = 4
ENDED_KEPT = 60
ILLNESSES_MOST = 3
SEVERITIES = range(1, 6)
ILLNESS, IMMUNE, SCARRED, CROOKED, WOUNDED = "illness", "immune", "scarred", "mended_crooked", "wounded"
MARKS = (SCARRED, CROOKED)
# what someone takes with them out of the party (section 3); a potion's or a fight's passing effects stay behind
TAKEN = frozenset({ILLNESS, IMMUNE, WOUNDED, *MARKS, "broken_arm", "broken_leg", "cracked_ribs", "concussion"})


class HealthRefused(ValueError):
    """A change the part can't take."""


def part_of(raw: Any) -> dict[str, Any]:
    raw = _d(raw)
    part: dict[str, Any] = {
        OUTBREAKS: {_s(key): dict(_d(row)) for key, row in _d(raw.get(OUTBREAKS)).items()},
        ENDED: {_s(key): dict(_d(row)) for key, row in _d(raw.get(ENDED)).items()},
        PEOPLE: {_s(key): [dict(_d(row)) for row in _l(rows)] for key, rows in _d(raw.get(PEOPLE)).items()},
        SERVED: {_s(key): dict(_d(row)) for key, row in _d(raw.get(SERVED)).items()}}
    for key in (CARAVANS_THROUGH, PRESSURES_THROUGH):
        if isinstance(raw.get(key), int):
            part[key] = int(raw[key])
    return part


def _same(row: Mapping[str, Any], other: Mapping[str, Any]) -> bool:
    """Whether two rows are of one thing: an illness by when it was caught, a crooked limb by which, the rest by kind."""
    if row.get("kind") != other.get("kind"):
        return False
    if row.get("kind") == ILLNESS:
        return (row.get("illness"), row.get("caught")) == (other.get("illness"), other.get("caught"))
    if row.get("kind") == IMMUNE:
        return row.get("illness") == other.get("illness")
    return row.get("kind") != CROOKED or row.get("limb") == other.get("limb")


def _kept(part: dict[str, Any], npc_id: str, rows: Iterable[Mapping[str, Any]]) -> None:
    held = [dict(row) for row in rows]
    if held:
        part[PEOPLE][npc_id] = held
    else:
        part[PEOPLE].pop(npc_id, None)


def _fell_sick(part: dict[str, Any], change: Any) -> None:
    course = dict(change.course)
    rows = part[PEOPLE].get(change.npc_id, [])
    if course.get("kind") != ILLNESS or not _s(course.get("illness")):
        raise HealthRefused("only an illness's course is caught")
    ill = [row for row in rows if row.get("kind") == ILLNESS]
    if any(row.get("illness") == course["illness"] for row in ill) or len(ill) >= ILLNESSES_MOST:
        raise HealthRefused(f"{change.npc_id} can't take another illness of that kind")
    _kept(part, change.npc_id, [*rows, course])


def _course_changed(part: dict[str, Any], change: Any) -> None:
    rows = part[PEOPLE].get(change.npc_id, [])
    held = any(_same(row, change.row) for row in rows)
    if not held and (change.gone or change.row.get("kind") not in MARKS):
        raise HealthRefused(f"{change.npc_id} has nothing of that to change")
    if change.gone:
        _kept(part, change.npc_id, [row for row in rows if not _same(row, change.row)])
    elif held:
        _kept(part, change.npc_id, [change.row if _same(row, change.row) else row for row in rows])
    else:
        _kept(part, change.npc_id, [*rows, change.row])


def _recovered(part: dict[str, Any], change: Any) -> None:
    rows = part[PEOPLE].get(change.npc_id, [])
    over = {"kind": ILLNESS, "illness": change.illness, "caught": change.caught}
    if not any(_same(row, over) for row in rows):
        raise HealthRefused(f"{change.npc_id} has no such illness")
    immune = {"kind": IMMUNE, "illness": change.illness, "until": change.immune_until}
    _kept(part, change.npc_id, [*(row for row in rows if not _same(row, over) and not _same(row, immune)), immune])


def _served(part: dict[str, Any], change: Any) -> None:
    for healer, row in list(part[SERVED].items()):
        if int(row.get("day") or 0) != change.day:
            part[SERVED].pop(healer)
    row = part[SERVED].get(change.healer_id) or {"day": change.day}
    if change.times:
        row["times"] = int(row.get("times") or 0) + change.times
    if change.supply in {"bandage", "splint"}:
        row[change.supply] = int(row.get(change.supply) or 0) + 1
    elif change.supply:
        remedies = dict(_d(row.get("remedies")))
        remedies[change.supply] = int(remedies.get(change.supply) or 0) + 1
        row["remedies"] = remedies
    if change.note:
        row[change.note] = {"minute": change.minute, "present": list(change.present)}
    part[SERVED][change.healer_id] = row


def _outbreak(part: dict[str, Any], outbreak_id: str) -> dict[str, Any]:
    row = part[OUTBREAKS].get(outbreak_id)
    if row is None:
        raise HealthRefused(f"no such outbreak is open: {outbreak_id}")
    return row


def _began(part: dict[str, Any], change: Any) -> None:
    row = dict(change.outbreak)
    key, settlement = _s(row.get("id")), _s(row.get("settlement"))
    here = [other for other in part[OUTBREAKS].values() if other.get("settlement") == settlement]
    if not key or not settlement or int(row.get("severity") or 0) not in SEVERITIES:
        raise HealthRefused("an outbreak has a settlement and a severity from 1 to 5")
    if (key in part[OUTBREAKS] or key in part[ENDED] or len(part[OUTBREAKS]) >= OPEN_MOST or len(here) >= SETTLEMENT_MOST
            or any(other.get("kind") == row.get("kind") for other in here)):
        raise HealthRefused("no room for another outbreak there")
    part[OUTBREAKS][key] = row


def _day_kept(part: dict[str, Any], change: Any) -> None:
    for key, counted in sorted(change.outbreaks.items()):
        row = _outbreak(part, key)
        if change.day > int(row.get("last_day") or -1):
            row.update({name: int(counted[name]) for name in ("cases", "ill") if name in counted}, last_day=change.day)
    for npc, rows in sorted(change.people.items()):
        _kept(part, npc, rows)
    for key in change.forgotten:
        part[ENDED].pop(key, None)
    for healer, row in list(part[SERVED].items()):
        if int(row.get("day") or 0) <= change.day:
            part[SERVED].pop(healer)
    for name in (CARAVANS_THROUGH, PRESSURES_THROUGH):
        part[name] = max(int(part.get(name) or 0), change.day)


def apply(raw: Any, change: Any) -> dict[str, Any]:
    """The part after a change; ``HealthRefused`` for one it can't take."""
    part = part_of(raw)
    kind = change.type
    if kind == "person_fell_sick":
        _fell_sick(part, change)
    elif kind == "person_course_changed":
        _course_changed(part, change)
    elif kind == "person_recovered":
        _recovered(part, change)
    elif kind == "health_noted":
        _served(part, change)
    elif kind == "outbreak_began":
        _began(part, change)
    elif kind == "outbreak_spread":
        # one that is over may still be carried: a course outlives its outbreak
        row = part[ENDED].get(change.outbreak_id) or _outbreak(part, change.outbreak_id)
        reached = [_s(place) for place in _l(row.get("reached"))]
        if change.settlement in reached or len(reached) >= REACHED_MOST:
            raise HealthRefused("it has already reached there, or as far as it goes")
        row["reached"] = [*reached, change.settlement]
    elif kind == "outbreak_exposed":
        row = _outbreak(part, change.outbreak_id)
        row["exposed"] = {**_d(row.get("exposed")), change.actor_id: change.day}
    elif kind == "outbreak_peopled":
        _outbreak(part, change.outbreak_id).update(basis=change.basis, cases=change.cases, ill=change.ill, peopled=True)
    elif kind == "outbreak_ended":
        row = _outbreak(part, change.outbreak_id)
        part[OUTBREAKS].pop(change.outbreak_id)
        part[ENDED][change.outbreak_id] = {key: value for key, value in row.items() if key != "exposed"} | {
            "ill": 0, "ended": change.day}
    elif kind == "health_day_kept":
        _day_kept(part, change)
    else:
        raise HealthRefused(f"no such change: {kind}")
    return part


def left(raw: Any, npc_id: str, rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The part with what someone leaving the party takes with them (section 3): their illnesses, less that the player
    was told, immunity, a wound, injuries and marks."""
    part = part_of(raw)
    own = [row for row in part[PEOPLE].get(npc_id, ()) if not any(_same(row, held) for held in rows)]
    _kept(part, npc_id, [*own, *({key: value for key, value in dict(row).items() if key != "told"} for row in rows)])
    return part


def joined(raw: Any, npc_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The part without someone who joins the party, and the rows that go with them."""
    part = part_of(raw)
    return part, part[PEOPLE].pop(npc_id, [])


__all__ = ["CARAVANS_THROUGH", "ENDED", "ENDED_KEPT", "HealthRefused", "ILLNESSES_MOST", "OPEN_MOST", "OUTBREAKS", "PEOPLE",
           "PRESSURES_THROUGH", "REACHED_MOST", "SERVED", "SETTLEMENT_MOST", "SEVERITIES", "TAKEN", "apply", "joined",
           "left", "part_of"]
