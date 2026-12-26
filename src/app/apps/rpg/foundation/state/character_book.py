"""The ``characters`` part (docs/rpg/design/conduct-and-character.md, sections 6 to 8): what events have made of people.
Who someone was at first is their profile or their bent, which this never touches; ``rules/character/now.py`` lays this
over it. Each key has one writer:

- ``changed`` (``CharacterChanged``): by person, their changes added up (``temperament``: each trait's steps;
  ``leanings``: ``[name, stance]`` newest first, an empty stance for one they lost), their ``last`` three rows, newest
  first, and how many ``times``; ``day`` and ``settlement`` of the last change that used the limits; ``bent`` when the
  change was laid over a bent;
- ``quarters`` (``CharacterChanged``): by settlement, the year and the quarter of its last change;
- ``swayed`` (``CharacterChanged``): the companions the hero's example has changed, for good;
- ``events`` (``CharacterNoted``): what happened to someone and hasn't been looked at, or waits, by id;
- ``crimes`` (``CharacterNoted``): by person, the thefts whose thirty days run, and how many went unanswered;
- ``noticed`` (``CharacterNoted``): the day the hero first spoke with someone after their last change;
- ``seen`` (``CompanionSaw``): each companion's tally of the hero's deeds they saw, for and against on each scale.

Pure. None of it is ever sent to the player as it stands.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import safe_list as _l
from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state import access as _sections

CHANGED, QUARTERS, SWAYED, EVENTS, CRIMES, NOTICED, SEEN = (
    "changed", "quarters", "swayed", "events", "crimes", "noticed", "seen")
KEYS = (CHANGED, QUARTERS, SWAYED, EVENTS, CRIMES, NOTICED, SEEN)
LAST_KEPT = 3


class CharacterRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def part_of(raw: Any) -> dict[str, Any]:
    """The part, whole, whatever is kept of it: rows copied, so that what is applied to it touches nothing else."""
    part = _d(raw)
    return {
        CHANGED: {_s(npc): dict(_d(row)) for npc, row in _d(part.get(CHANGED)).items()},
        QUARTERS: {_s(place): dict(_d(row)) for place, row in _d(part.get(QUARTERS)).items()},
        SWAYED: [_s(npc) for npc in _l(part.get(SWAYED)) if _s(npc)],
        EVENTS: {_s(key): dict(_d(row)) for key, row in _d(part.get(EVENTS)).items()},
        CRIMES: {_s(npc): {"running": dict(_d(_d(row).get("running"))), "unanswered": _int(_d(row).get("unanswered"))}
                 for npc, row in _d(part.get(CRIMES)).items()},
        NOTICED: {_s(npc): dict(_d(row)) for npc, row in _d(part.get(NOTICED)).items()},
        SEEN: {_s(npc): {_s(scale): dict(_d(row)) for scale, row in _d(rows).items()}
               for npc, rows in _d(part.get(SEEN)).items()},
    }


def changed(part: dict[str, Any], change: Any) -> dict[str, Any]:
    """The part after a ``CharacterChanged``: one trait by one, or one leaning by one step."""
    if bool(change.trait) == bool(change.leaning):
        raise CharacterRefused("a change is of one trait or of one leaning")
    row = part[CHANGED].setdefault(change.npc_id, {})
    if change.trait:
        if not (isinstance(change.was, int) and isinstance(change.now, int)) or abs(change.now - change.was) != 1 \
                or not 1 <= change.now <= 5:
            raise CharacterRefused(f"{change.trait} moves by one within 1 to 5")
        steps = dict(_d(row.get("temperament")))
        steps[change.trait] = _int(steps.get(change.trait)) + change.now - change.was
        row["temperament"] = steps
    else:
        if change.was == change.now or (change.was and change.now):
            raise CharacterRefused(f"{change.leaning} moves one step")
        row["leanings"] = [[change.leaning, change.now],
                           *(list(one) for one in _l(row.get("leanings")) if _l(one)[:1] != [change.leaning])]
    row["last"] = [{"what": change.trait or change.leaning, "was": change.was, "now": change.now,
                    "because": dict(change.because), "day": change.day, "spoken": change.spoken},
                   *(dict(_d(one)) for one in _l(row.get("last")))][:LAST_KEPT]
    row["times"] = _int(row.get("times")) + 1
    if change.bent:
        row["bent"] = True
    if change.uses:  # an author's change neither waits for the limits nor uses them up
        row["day"], row["settlement"] = change.day, change.settlement
        if change.settlement:
            part[QUARTERS][change.settlement] = {"year": change.year, "quarter": change.quarter}
    if change.swayed and change.npc_id not in part[SWAYED]:
        part[SWAYED].append(change.npc_id)
    return part


def noted(part: dict[str, Any], change: Any) -> dict[str, Any]:
    """The part after a ``CharacterNoted``: events in, off or left waiting; thefts begun, struck off, counted and used
    up, in that order, so that someone caught on the last day is caught; whom the hero has spoken with since."""
    if change.emptied:
        part[EVENTS], part[CRIMES] = {}, {}
    events, crimes = part[EVENTS], part[CRIMES]
    for event_id in change.gone:
        events.pop(event_id, None)
    for event_id in change.waits:
        if event_id in events:
            events[event_id]["waits"] = True
    for event in change.events:
        event_id = _s(_d(event).get("id"))
        if not event_id or event_id in events:  # the noting leaves those out: a guard only
            raise CharacterRefused(f"an event is noted once: {event_id}")
        events[event_id] = dict(event)
    for theft in change.thefts:
        row = crimes.setdefault(theft.npc_id, {"running": {}, "unanswered": 0})
        row["running"][theft.act_id] = theft.day
    for theft in change.struck:  # no act named: every one still running
        row = crimes.get(theft.npc_id)
        if row is not None and theft.act_id:
            row["running"].pop(theft.act_id, None)
        elif row is not None:
            row["running"] = {}
    for theft in change.counted:
        row = crimes.get(theft.npc_id)
        if row is not None and row["running"].pop(theft.act_id, None) is not None:
            row["unanswered"] += 1
    for npc_id in change.spent:
        if npc_id in crimes:
            crimes[npc_id]["unanswered"] = 0
    part[CRIMES] = {npc: row for npc, row in crimes.items() if row["running"] or row["unanswered"]}
    for npc_id in change.noticed:
        part[NOTICED][npc_id] = {"day": change.day, "times": _int(_d(part[CHANGED].get(npc_id)).get("times"))}
    return part


def saw(part: dict[str, Any], change: Any) -> dict[str, Any]:
    """The part after a ``CompanionSaw``: tallies added to, and those of whoever is a companion no more dropped."""
    for npc_id in change.left:
        part[SEEN].pop(npc_id, None)
    for tally in change.tallies:
        row = part[SEEN].setdefault(tally.npc_id, {}).setdefault(tally.scale, {})
        row["for"] = _int(row.get("for")) + tally.good
        row["against"] = _int(row.get("against")) + tally.bad
    return part


def apply(raw: Any, change: Any) -> dict[str, Any]:
    """The part after one of its three changes; keys that hold nothing are left out."""
    how = {"character_changed": changed, "character_noted": noted, "companion_saw": saw}[change.type]
    return {key: value for key, value in how(part_of(raw), change).items() if value}


def on_a_bent(simulation: Mapping[str, Any]) -> set[str]:
    """Whose change was laid over their bent: they are read through it as someone whose bent is kept is, however many
    are kept (Q-850)."""
    return {npc for npc, row in _d(_d(_sections.characters_of(simulation)).get(CHANGED)).items()
            if _d(row).get("bent") is True}


__all__ = ["CHANGED", "CRIMES", "EVENTS", "KEYS", "LAST_KEPT", "NOTICED", "QUARTERS", "SEEN", "SWAYED",
           "apply", "CharacterRefused", "on_a_bent", "part_of"]
