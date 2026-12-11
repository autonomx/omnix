"""What the hero does with a ride of theirs (docs/rpg/design/travel-modes.md, sections 8, 9 and 12): the ``ride``
mechanic's acts. Park it where the hero stands, take it back from where it is parked (paying what it owes there
first), pour fuel cans into its tank, or keep a hired ride longer.

Pure: it reads the campaign and returns changes, or a refusal with the reason.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange

MINUTES = 10  # a ride saddled or stabled, a tank filled


@dataclass(frozen=True)
class Done:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = MINUTES


def _refused(line: str) -> Done:
    return Done(lines=[line], refused=True, minutes=0)


def _here(simulation: Mapping[str, Any]) -> str:
    return _s(_d(_sections.player_state_of(simulation)).get("location_id"))


def _place_name(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place)).get("name")) or place


def _name(row: Mapping[str, Any]) -> str:
    return (_s(row.get("name")) or "ride").casefold()


def _pick(simulation: Mapping[str, Any], ride_id: str, fits: Any) -> dict[str, Any]:
    """The ride the act is about: the one named (a row id or a ride id) among those it fits, else the first that
    fits ({} for none)."""
    from app.apps.rpg.rules.assignment import named_row
    from app.apps.rpg.rules.rides import ride_rows

    rows = [row for row in ride_rows(simulation) if fits(row)]
    return named_row(rows, ride_id) if ride_id else (rows[0] if rows else {})


def park(simulation: Mapping[str, Any], ride_id: str) -> Done:
    """A ride with the party left where the hero stands (section 9), outdoors; the goods left must fit what stays."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.economy.carrying import shortage
    from app.apps.rpg.rules.rides import WITH_PARTY, place_of
    from app.apps.rpg.rules.ways import indoors

    here = _here(simulation)
    row = _pick(simulation, ride_id, lambda row: place_of(row)[0] == WITH_PARTY)
    if not row:
        return _refused("You have no ride with you to leave here.")
    if indoors(_d(_sections.world_model_of(simulation)), here):
        return _refused(f"The {_name(row)} waits at the door; there is nowhere to leave it in here.")
    moved = [RideMoved(item_id=_s(row.get("item_id")), place="parked", place_id=here)]
    after = reduce({"simulation_state": dict(simulation)}, moved)[0]
    day = _clock(simulation) // 1440
    short = shortage(_d(_sections.simulation_state_of(after)), day)
    if short > 0:
        return _refused(f"Your goods need {short} bulk more than you can carry without the {_name(row)}: sell, drop "
                        "or leave some first.")
    return Done(moved, [f"You leave the {_name(row)} at {_place_name(simulation, here)}."])


def take(simulation: Mapping[str, Any], ride_id: str) -> Done:
    """A ride parked or waiting where the hero stands taken back (section 9), paying first what it owes here."""
    from app.apps.rpg.foundation.state.changes import RideMoved
    from app.apps.rpg.rules.economy.carrying import storage_paid
    from app.apps.rpg.rules.rides import WITH_PARTY, place_of

    here = _here(simulation)
    row = _pick(simulation, ride_id, lambda row: place_of(row)[0] != WITH_PARTY and place_of(row)[1] == here)
    if not row:
        return _refused("None of your rides is kept here.")
    paid, lines, short = storage_paid(simulation, row, settlement_of(simulation, here))
    if short:
        return _refused(f"The {_name(row)} owes {short} for its keep here; you cannot pay it.")
    return Done([*paid, RideMoved(item_id=_s(row.get("item_id")), place="with_party")],
                [*lines, f"You take back the {_name(row)}."])


def settlement_of(simulation: Mapping[str, Any], place: str) -> str:
    """The settlement a place is in ("" for none: a site, a road)."""
    location = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
    return _s(_d(location.get("land")).get("settlement"))


def _clock(simulation: Mapping[str, Any]) -> int:
    clock = _d(_sections.environment_of(simulation)).get("absolute_minutes")
    return clock if isinstance(clock, int) and not isinstance(clock, bool) else 0


def act(simulation: Mapping[str, Any], ride_act: str, ride_id: str, *, days: int = 0, now: int = 0) -> Done:
    """The ``ride`` mechanic's act (section 12)."""
    if ride_act == "park":
        return park(simulation, ride_id)
    if ride_act == "take":
        return take(simulation, ride_id)
    if ride_act == "fill":
        from app.apps.rpg.rules.economy.carrying import fill

        return fill(simulation, ride_id)
    if ride_act == "extend":
        from app.apps.rpg.rules.economy.carrying import extend

        return extend(simulation, ride_id, days=max(1, days), now=now)
    return _refused("Do you park it here, take it back, fill its tank, or keep it hired longer?")


__all__ = ["Done", "MINUTES", "act", "park", "settlement_of", "take"]
