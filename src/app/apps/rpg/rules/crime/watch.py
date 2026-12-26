"""The watch on duty at the hero's place, and what it does when somebody calls it: for a threat gone wrong
(real-people.md, 4; Q-137) or a yielded person finished (Q-182). Where a law holds, the law answers
(crime-and-law.md, 3 and 9); else a band whose toll is a fine. Pure."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    IncidentKnown, OffenceIdentified, StandingChanged, StateChange,
)
from app.apps.rpg.foundation.state.politics_book import watch_rows
from app.apps.rpg.foundation.state.settlements import land_of
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.fight import Opening, open_fight
from app.apps.rpg.rules.combat.fighters import person_in_fight
from app.apps.rpg.rules.combat.yielded import settled_in
from app.apps.rpg.rules.crime import law as crime_law, reach, record
from app.apps.rpg.rules.crime.arrest import open_arrest
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.intrigue import marks
from app.apps.rpg.rules.wayside import toll_for

REPORTED = -10  # the hero's standing with the watch's group when the watch is called


def watch_row(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's watch row for the hero's place, else for the settlement it belongs to; {} when none."""
    world = _d(_sections.world_model_of(simulation))
    here = routines.hero_location(simulation)
    rows = [_d(row) for row in watch_rows(simulation, world) if _s(_d(row).get("location_id"))]
    settlement = _s(land_of(_d(_d(world.get("locations")).get(here))).get("settlement"))
    return next((row for row in rows if _s(row.get("location_id")) == here), None) or next(
        (row for row in rows if settlement and _s(row.get("location_id")) == settlement), {})


def watch_on_duty(simulation: Mapping[str, Any], threatened: str) -> tuple[tuple[str, ...], str]:
    """Who answers a call for the guard: the row's people whose day has them at the hero's place or the row's own
    now, leaving out companions, the person threatened and protected people; and the row's group. ((), "") when
    nobody is left."""
    from app.apps.rpg.rules.direction import protected

    row = watch_row(simulation)
    if not row:
        return (), ""
    places = {routines.hero_location(simulation), _s(row.get("location_id"))}
    where = routines.whereabouts(simulation, routines.clock(simulation))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    left_out = {threatened, *routines.companions(simulation), *protected(simulation)}
    band = tuple(npc_id for npc_id in (_s(npc) for npc in _l(row.get("npc_ids")))
                 if npc_id in people and npc_id not in left_out and npc_id in where
                 and where[npc_id].location_id in places)
    return (band, _s(row.get("group_id"))) if band else ((), "")


def called_watch(simulation: Mapping[str, Any], about: str, *, turn_key: str, source: str,
                 pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str], int] | None:
    """The watch on duty at the hero's place, come for what the hero did to ``about`` (a threat gone wrong, Q-137; a
    yielded person finished, Q-182). ``None`` when no watch is on duty or no fight can open.

    Where a law holds (crime-and-law.md, 3), the law answers: a threat is the ``threat`` offence, identified now and
    charged through the law once (a fixed 10 meals, never ``toll_for``), and the watch comes as an arrest whose fine
    is paid through the law; a finishing's ``killing`` is the crime rules' (``rules/crime/acts.killing``), so the
    watch comes with no standing of its own charged. A row with no group answers as before: a fine of ``toll_for``,
    and standing lowered (``source`` says why)."""
    from app.apps.rpg.rules.wayside import band_rank

    law_id = crime_law.law_at(simulation)
    if law_id:  # the law answers (crime-and-law.md, 9): guards here at once, else an alert, on foot
        return _law_called(simulation, law_id, about, turn_key=turn_key, source=source, pending=pending)
    band, group = watch_on_duty(simulation, about)
    if not band:
        return None
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    rows = tuple(person_in_fight(guard, _d(people.get(guard)), rank=band_rank(level)) for guard in band)
    fine = toll_for(simulation)
    met = open_fight(simulation, Opening(band=rows, toll=fine, fine=True, settled=settled_in(pending)), turn_key=turn_key)
    if met is None or met.refused:
        return None
    reported = [StandingChanged(group_id=group, delta=REPORTED, source=source)] if group and not law_id else []
    return [*reported, *met.changes], [f"They want a fine of {coins(fine, simulation)}.", *met.lines], met.minutes


def _law_called(simulation: Mapping[str, Any], law_id: str, about: str, *, turn_key: str, source: str,
                pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str], int] | None:
    """A call for the watch where a law holds: a threat is the ``threat`` offence, identified now and charged once (a
    fixed 10 meals); a finishing's ``killing`` is already the crime rules'. Guards of the law here arrest at once (a
    hostile watch, as after a killing, attacks with no terms); else the call raises an alert and the watch comes on
    foot. ``pending`` is what the same resolution already did (a finishing's killing). None when no guard of the law
    is on duty in the settlement, or a finishing nobody saw."""
    if not reach.on_duty(simulation, law_id, routines.hero_location(simulation), leave_out=[about]):
        return None
    if source != "threat" and not any(isinstance(change, (OffenceIdentified, IncidentKnown)) for change in pending):
        return None  # nobody saw it: no one calls the watch (section 12)
    charged: list[StateChange] = []
    incident_id = ""
    if source == "threat":
        incident_id = f"inc:{law_id}:threat:{turn_key}"

        # in a look the one threatened doesn't see through, it is known of whoever wears it (stealth-and-intrigue.md, 8)
        guise = marks.shown_now(simulation, [about]) if marks.unnamed(simulation, about) else {}
        charged = [record.known(law_id, incident_id, "threat", place_id=routines.hero_location(simulation),
                                victim_id=about, day=crime_law.today(simulation), simulation=simulation, guise=guise)]
        if not guise:
            charged += record.identify(simulation, law_id=law_id, incident_id=incident_id, kind="threat", how="witness")
    alerted, said, here = reach.alert(simulation, law_id, incident_id, turn_key=turn_key, leave_out=[about])
    if here:
        opened = open_arrest(simulation, law_id, here, turn_key=turn_key, pending=[*pending, *charged])
        if opened is None:
            return charged, [], 0
        return [*charged, *opened[0]], opened[1], opened[2]
    return [*charged, *alerted], said, 0


__all__ = ["REPORTED", "called_watch", "watch_on_duty", "watch_row"]
