"""The law's reach (docs/rpg/design/crime-and-law.md, section 9): a call's alert, the watch on foot, the pending arrest,
a wanted hero stopped, and a hostile watch. Pure.

Every arrest and every hostile watch's attack opens in the resolution of a turn the player takes, never in a tick:

- **A call** with no guard of the law here raises an alert (``WatchAlerted``): the law's watch members of the
  settlement on duty (awake, not companions, not protected, a route to the place), the nearest by route minutes, up to
  the band's size, ties to the lower id, arriving after those minutes (one tick at least).
- **The tick** places them when they arrive and, with the hero there, leaves a pending arrest (``WatchArrived``); with
  the hero gone, the alert closes. A pending arrest for a place the hero has left, or whose day has turned, closes.
- **The hero's next turn** at the place opens it (``ArrestOpened``) before anything else.
- **A wanted hero** where word of an offence has arrived and a guard of the law is here is stopped once per place per
  day (``StopMade``). A hostile watch attacks, with no terms; a normal one arrests.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    AlertClosed,
    ArrestOpened,
    CombatAdvanced,
    PresenceChanged,
    StateChange,
    StopMade,
    WatchAlerted,
    WatchArrived,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.foundation.state.settlements import settlement_of

TICK = 10  # an alert's guards take one tick at least


def on_duty(simulation: Mapping[str, Any], law_id: str, place_id: str, *, leave_out: Sequence[str] = ()
            ) -> list[tuple[int, str]]:
    """The law's watch members of the place's settlement on duty now, nearest first by route minutes from where their
    day has them (ties to the lower id), up to the band's size: (minutes, npc_id). From a watch house they are there
    in seven tenths of the time (building-and-places.md, 10.1)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import asleep
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.places import standing
    from app.apps.rpg.rules.wayside import band_size

    world = L.world_of(simulation)
    settlement = settlement_of(world, place_id) or place_id
    people = _d(world.get("npcs"))
    out_of_it = {*leave_out, *routines.companions(simulation), *protected(simulation)}
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is True:
        out_of_it |= set(_d(combat.get("participants")))
    minute = L.now(simulation)
    where = routines.whereabouts(simulation, minute)
    quick = standing.stands_at(simulation, place_id, standing.WATCH_HOUSE)
    found: list[tuple[int, str]] = []
    for row in L.rows(world):
        if L.law_of_row(row) != law_id or L.row_settlement(world, row) != settlement:
            continue
        for npc in (_s(item) for item in _l(row.get("npc_ids"))):
            if not npc or npc not in people or npc in out_of_it or any(npc == known for _, known in found):
                continue
            if _d(people.get(npc)).get("dead") is True or asleep(world, npc, minute):
                continue
            at = getattr(where.get(npc), "location_id", "")
            minutes = L.route_minutes(world, at, place_id) if at else None
            if minutes is not None:
                found.append((-(-minutes * standing.ON_DUTY_K // 1000) if quick else minutes, npc))
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    return sorted(found)[:band_size(level)]


def here_now(simulation: Mapping[str, Any], law_id: str, *, leave_out: Sequence[str] = ()) -> list[str]:
    """The law's guards on duty who are at the hero's place now."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    return [npc for minutes, npc in on_duty(simulation, law_id, here, leave_out=leave_out) if minutes == 0]


def alert(simulation: Mapping[str, Any], law_id: str, incident_id: str, *, turn_key: str, n: int = 0,
          leave_out: Sequence[str] = ()) -> tuple[list[StateChange], list[str], list[str]]:
    """A call for the watch at the hero's place: (the alert's changes, its lines, the guards already here, who arrest
    now). Nothing when no guard of the law is on duty in the settlement."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    found = on_duty(simulation, law_id, here, leave_out=leave_out)
    if not found:
        return [], [], []
    present = [npc for minutes, npc in found if minutes == 0]
    if present:
        return [], [], present
    arrives = L.now(simulation) + max(TICK, max(minutes for minutes, _ in found))
    npc_ids = [npc for _, npc in found]
    return ([WatchAlerted(alert_id=f"alert:{turn_key}:{n}", law_id=law_id, place_id=here, incident_id=incident_id,
                          npc_ids=npc_ids, arrives_at=arrives)],
            ["Someone runs for the watch."], [])


def alerts_due(simulation: Mapping[str, Any], *, after: int, pending: Sequence[StateChange] = ()
               ) -> tuple[list[StateChange], list[str]]:
    """The tick's part (it opens nothing): alerts whose guards have arrived, placed at the place with a pending arrest
    when the hero is there, else closed; pending arrests for places the hero has left, or from another day, closed.
    Those standing there are the tick's own (``pending``: people who came and went this tick), else the present."""
    from app.apps.rpg.rules import routines

    section = L.state(simulation)
    here = routines.hero_location(simulation)
    world = L.world_of(simulation)
    people = _d(world.get("npcs"))
    changes: list[StateChange] = []
    lines: list[str] = []
    day = after // L.MINUTES_PER_DAY
    for place_id, row in sorted(_d(section.get(LB.PENDING)).items()):
        row = _d(row)
        if place_id != here or int(row.get("since") or 0) // L.MINUTES_PER_DAY < day:
            changes.append(AlertClosed(place_id=place_id))
    for alert_id, row in sorted(_d(section.get(LB.ALERTS)).items()):
        row = _d(row)
        if int(row.get("arrives_at") or 0) > after:
            continue
        place_id = _s(row.get("place_id"))
        if place_id != here:
            changes.append(AlertClosed(alert_id=alert_id))
            continue
        guards = [_s(npc) for npc in _l(row.get("npc_ids")) if _s(npc) in people]
        moved = [change for change in [*pending, *changes]  # the tick's moves, and an alert arrived before this one
                 if isinstance(change, PresenceChanged) and change.location_id == here]
        at, present = (here, list(moved[-1].present_npc_ids)) if moved else routines.present_now(simulation)
        standing = [npc for npc in (present if at == here else []) if npc not in guards]
        changes += [PresenceChanged(location_id=here, present_npc_ids=[*standing, *guards]),
                    WatchArrived(alert_id=alert_id, law_id=_s(row.get("law_id")), place_id=here, npc_ids=guards,
                                 incident_ids=[_s(row.get("incident_id"))] if _s(row.get("incident_id")) else [],
                                 since=int(row.get("arrives_at") or after))]
        names = [_s(_d(people.get(npc)).get("name")) or npc for npc in guards]
        lines.append(f"The watch arrives: {', '.join(names)}.")
    return changes, lines


def pending_here(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules import routines

    return _d(_d(L.state(simulation).get(LB.PENDING)).get(routines.hero_location(simulation)))


def stop_due(simulation: Mapping[str, Any]) -> tuple[str, list[str]]:
    """A wanted hero met by the watch (section 9): the law of the place, when word of an open offence has reached it,
    a guard of the law is here on duty, and no stop was made here today: (law_id, guards); ("", []) for none."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    law_id = L.law_at(simulation, here)
    if not law_id or _d(L.state(simulation).get(LB.STOPS)).get(here) == L.today(simulation):
        return "", []
    from app.apps.rpg.rules.intrigue.tie import unknown_in

    wanted = L.legal_status(simulation, law_id, known_at=here).warrant == "wanted"
    disguised = unknown_in(simulation, law_id)
    if not wanted and not disguised:
        return "", []
    guards = here_now(simulation, law_id)
    if guards and disguised:  # each of them looks (stealth-and-intrigue.md, 8)
        from app.apps.rpg.rules.intrigue.arrests import who_stops

        guards = who_stops(simulation, law_id, here, guards, wanted=wanted)
    return (law_id, guards) if guards else ("", [])


def hostile_attack(simulation: Mapping[str, Any], law_id: str, guards: Sequence[str], *, turn_key: str,
                   settled: Sequence[str] = (), guise: str = "") -> tuple[list[StateChange], list[str], int] | None:
    """A hostile watch opens a fight it started, with no terms (section 9); the hero can still go quietly. ``guise``:
    the look it attacks, with no name for who wears it (stealth-and-intrigue.md, 8.1).
    ``settled``: who yielded and is settled already by the same answer (``fight``)."""
    from app.apps.rpg.rules.combat.fight import Opening, open_fight
    from app.apps.rpg.rules.combat.fighters import person_in_fight
    from app.apps.rpg.rules.wayside import band_rank

    people = people_of(simulation)
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    rows = tuple(person_in_fight(guard, _d(people.get(guard)), rank=band_rank(level)) for guard in guards
                 if guard in people)
    if not rows:
        return None
    met = open_fight(simulation, Opening(band=rows, started_by_them=True, law=law_id, settled=settled, guise=guise),
                     turn_key=turn_key)
    if met is None or met.refused:
        return None
    known = "The watch knows you by your looks alone" if guise else "The watch knows you"
    return list(met.changes), [f"{known}, and draws steel.", *met.lines], met.minutes


def law_first(simulation: Mapping[str, Any], *, turn_key: str) -> tuple[list[StateChange], list[str], int] | None:
    """What the law opens before the hero's action, at the hero's place: a pending arrest, else a wanted hero's stop.
    None when nothing does (or a fight is on)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.arrest import open_arrest

    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return None
    here = routines.hero_location(simulation)
    from app.apps.rpg.rules.belief.law import sanctuary_held
    from app.apps.rpg.rules.intrigue.hiding import concealed

    if concealed(simulation) is not None:  # nobody stops one they don't see (stealth-and-intrigue.md, 10)
        return None

    if sanctuary_held(simulation, here, L.now(simulation)):  # the watch waits outside (belief-and-culture.md, 10.1)
        return None
    pending = pending_here(simulation)
    if pending:
        law_id = _s(pending.get("law_id"))
        at, present = routines.present_now(simulation)
        guards = [npc for npc in (_s(item) for item in _l(pending.get("npc_ids"))) if at == here and npc in present]
        opened = open_arrest(simulation, law_id, guards, turn_key=turn_key) if guards else None
        cleared: list[StateChange] = [ArrestOpened(place_id=here)]
        if opened is None:
            return cleared, [], 0
        changes, lines, minutes = opened
        return [*cleared, *changes], ["The watch stops you before you can go on.", *lines], minutes
    law_id, guards = stop_due(simulation)
    if not law_id:
        return None
    stopped: list[StateChange] = [StopMade(place_id=here, day=L.today(simulation))]
    from app.apps.rpg.rules.intrigue.tie import unknown_in

    masked = unknown_in(simulation, law_id)  # the arrest reads for itself whom it stops, and how
    if not masked and L.legal_status(simulation, law_id, known_at=here).watch == "hostile":
        attacked = hostile_attack(simulation, law_id, guards, turn_key=turn_key)
        return ([*stopped, *attacked[0]], attacked[1], attacked[2]) if attacked else (stopped, [], 0)
    opened = open_arrest(simulation, law_id, guards, turn_key=turn_key)
    if opened is None:
        return stopped, [], 0
    changes, lines, minutes = opened
    if not minutes and not lines:
        return [*stopped, *changes], [], 0
    known = "The watch looks for somebody like you" if masked and any(
        isinstance(change, CombatAdvanced) and change.combat_state.get("guise") for change in changes) else "The watch knows your face"
    return [*stopped, *changes], [f"{known}, and stops you.", *lines], minutes


__all__ = ["TICK", "alert", "alerts_due", "here_now", "hostile_attack", "law_first", "on_duty", "pending_here",
           "stop_due"]
