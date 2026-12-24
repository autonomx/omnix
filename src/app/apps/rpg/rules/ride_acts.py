"""What the hero does with a ride of theirs (docs/rpg/design/travel-modes.md, sections 8, 9 and 12): the ``ride``
mechanic's acts. Park it where the hero stands, take it back from where it is parked (paying what it owes there
first; a stolen one found again costs nothing), pour fuel cans into its tank, keep a hired ride longer, or have a
broken one repaired where a repairer works (phase 3, Q-339).

Pure: it reads the campaign and returns changes, or a refusal with the reason.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange

MINUTES = 10  # a ride saddled or stabled, a tank filled
REPAIR_MINUTES = 60  # a broken ride mended
REPAIR_SHARE = 10  # its repair: a tenth of its price
REPAIR_SERVICE = "repair"  # a repairer: a seller of this service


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


def _pick(simulation: Mapping[str, Any], ride_id: str, fits: Any, prefer: Any = None) -> dict[str, Any]:
    """The ride the act is about, among those it fits and those named (a row id or a ride id) when one is: the first
    the act can carry out (``prefer``), else the first ({} for none)."""
    from app.apps.rpg.rules.assignment import named_row
    from app.apps.rpg.rules.rides import ride_rows

    rows = [row for row in ride_rows(simulation) if fits(row)]
    if ride_id:  # named by its row or its kind: of the rows the name fits, one the act can carry out first
        rows = [row for row in rows if named_row([row], ride_id)]
    return next((row for row in rows if prefer is None or prefer(row)), rows[0] if rows else {})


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

    from app.apps.rpg.foundation.state.changes import RideMarked
    from app.apps.rpg.rules.rides import BROKEN, STOLEN

    here = _here(simulation)
    row = _pick(simulation, ride_id, lambda row: place_of(row)[0] != WITH_PARTY and place_of(row)[1] == here,
                lambda row: row.get(BROKEN) is not True or row.get(STOLEN) is True)
    if not row:
        return _refused("None of your rides is kept here.")
    item = _s(row.get("item_id"))
    broken = "it goes nowhere until someone who does repairs mends it."
    if row.get(STOLEN) is True:  # found again: nothing owed for its nights as stolen; a broken one stays put
        if row.get(BROKEN) is True:
            return Done([RideMarked(item_id=item, marks={STOLEN: False})],
                        [f"You find your stolen {_name(row)} here, still broken; {broken}"])
        return Done([RideMarked(item_id=item, marks={STOLEN: False}), RideMoved(item_id=item, place="with_party")],
                    [f"You find your stolen {_name(row)} here and take it back."])
    if row.get(BROKEN) is True:  # it cannot go along until it is mended (phase 3)
        return _refused(f"The {_name(row)} is broken; {broken}")
    paid, lines, short = storage_paid(simulation, row, settlement_of(simulation, here))
    if short:
        return _refused(f"The {_name(row)} owes {short} for its keep here; you cannot pay it.")
    return Done([*paid, RideMoved(item_id=item, place="with_party")],
                [*lines, f"You take back the {_name(row)}."])


def does_repairs(simulation: Mapping[str, Any], provider_id: str) -> bool:
    world = _d(_sections.world_model_of(simulation))
    return REPAIR_SERVICE in {*(_s(kind) for kind in _l(_d(_d(world.get("providers")).get(provider_id)).get("service_kinds"))),
                              *(_s(_d(offer).get("service_kind")) for offer in _l(_d(world.get("offers")).get(provider_id)))}


def repairer_in(simulation: Mapping[str, Any], settlement: str) -> str:
    """A provider in ``settlement`` who does repairs (its service kinds or offers), by id; "" for none."""
    from app.apps.rpg.rules.places.condition import closed_providers

    world = _d(_sections.world_model_of(simulation))
    closed = closed_providers(simulation)  # nobody mends anything at a place that can't be used
    for provider_id, provider in sorted(_d(world.get("providers")).items()):
        row = _d(provider)
        if provider_id in closed or not does_repairs(simulation, str(provider_id)):
            continue
        if settlement and settlement in (_s(row.get("settlement")),
                                         settlement_of(simulation, _s(row.get("location_id")))):
            return str(provider_id)
    return ""


_MENDS = re.compile(r"\b(?:mend|repair|fix)(?:s|ed|ing)?\b", re.I)
_WHO_MENDS = re.compile(r"\b(?:who|where|any(?:one|body)|some(?:one|body))\b[^.!]*\b(?:mend|repair|fix)(?:s|ed|ing)?\b", re.I)


def asks_who_mends(simulation: Mapping[str, Any], text: str) -> bool:
    """Whether a line asks who could mend the hero's broken ride: "Who around here could mend my e-bike?"."""
    if not _WHO_MENDS.search(text):
        return False
    said = set(re.findall(r"[a-z]+", text.lower()))
    return any(said & ({"it", "repairs"} | _words_of(row)) for row in _broken_rows(simulation))


def _words_of(row: Mapping[str, Any]) -> set[str]:
    """The words that name a ride: "my e-bike", "my ride"."""
    return {"ride", "rides", *re.findall(r"[a-z]{3,}", _name(row).lower())}


def _broken_rows(simulation: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    from app.apps.rpg.rules.rides import BROKEN, STOLEN, ride_rows

    return [row for row in ride_rows(simulation) if row.get(BROKEN) is True and row.get(STOLEN) is not True]


def price_to_mend(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[int, int] | None:
    """What a repairer of this town asks to mend a broken ride: (a tenth of its price, what bringing it here from
    where it stands adds: a meal for each walking hour begun); ``None`` when no one can bring it."""
    from app.apps.rpg.rules.economy.pricing import median_meal
    from app.apps.rpg.rules.rides import definition_of, place_of, ride_id_of
    from app.apps.rpg.rules.ways import walking_minutes_between

    world, here = _d(_sections.world_model_of(simulation)), _here(simulation)
    fee = max(1, int(definition_of(simulation, ride_id_of(row)).get("price") or 0) // REPAIR_SHARE)
    parked, settlement, where = _mended_at(simulation), settlement_of(simulation, here), place_of(row)[1]
    if where == parked:
        return fee, 0
    minutes = walking_minutes_between(world, parked, where)
    if minutes < 0 and settlement:
        minutes = walking_minutes_between(world, settlement, where)
    return None if minutes < 0 else (fee, -(-minutes // 60) * median_meal(world))


def _mended_at(simulation: Mapping[str, Any]) -> str:
    """Where a ride mended here is left: the settlement's own place when the hero is in a room, never in the room."""
    from app.apps.rpg.rules.economy.staples import settlements
    from app.apps.rpg.rules.ways import indoors

    world, here = _d(_sections.world_model_of(simulation)), _here(simulation)
    return settlements(world).get(settlement_of(simulation, here), here) if indoors(world, here) else here


def mending_offered(simulation: Mapping[str, Any], speaker_id: str, text: str) -> str:
    """What a repairer the hero speaks to of their broken ride can say of the work: that they do it, for how much, and
    how long it takes. "" for anyone else, or a line that names no mending."""
    from app.apps.rpg.rules.economy.trade import coins

    said = set(re.findall(r"[a-z]+", text.lower()))
    row = next((row for row in _broken_rows(simulation) if _MENDS.search(text) or said & _words_of(row)), None)
    if row is None or not does_repairs(simulation, speaker_id):
        return ""
    price = price_to_mend(simulation, row)
    if price is None:
        return f"They mend rides, but no one can bring the {_name(row)} here from where it stands."
    brought = " to have it brought here and mended" if price[1] else " to mend it"
    return f"They can mend the hero's {_name(row)}: {coins(sum(price), simulation)}{brought}, and an hour's work."


def menders_told(simulation: Mapping[str, Any]) -> str:
    """Who could mend the hero's broken ride, for a hero who asks: one in this town and what it costs, else one of the
    people they know of, where they keep their counter. "" when none of their rides is broken."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    row = next(iter(_broken_rows(simulation)), None)
    if row is None:
        return ""
    world, known = _d(_sections.world_model_of(simulation)), known_entries(simulation)
    fee = coins(max(1, int(definition_of(simulation, ride_id_of(row)).get("price") or 0) // REPAIR_SHARE), simulation)
    cost = f"mending the {_name(row)} costs {fee}, and more to have it brought in from far off"
    if asked := price_to_mend(simulation, row):
        in_town = f"mending the {_name(row)} costs {coins(sum(asked), simulation)}"
    else:
        in_town = cost
    names = {key: _s(_d(person).get("name")) for key, person in _d(world.get("npcs")).items()}
    if mender := repairer_in(simulation, settlement_of(simulation, _here(simulation))):
        return f"{names.get(mender) or 'Someone'} does repairs in this town: {in_town}."
    for provider_id in sorted(set(_d(world.get("providers"))) & set(known)):
        place = _s(_d(_d(world.get("providers")).get(provider_id)).get("location_id"))
        if place in known and names.get(provider_id) and does_repairs(simulation, provider_id):
            return f"{names[provider_id]} does repairs, at {_place_name(simulation, place)}: {cost}."
    return "No one you know of does repairs; a town's smith or mechanic would."


def repair(simulation: Mapping[str, Any], ride_id: str) -> Done:
    """A broken ride mended (phase 3, Q-339) where a repairer works: a tenth of its price, and for a ride elsewhere
    its recovery, a meal for each walking hour (begun) between; it is parked here (outdoors: the settlement's own
    place when the hero is in a room), whole, the fee paid to the repairer. A hired ride is mended at the same fee;
    a stolen one is refused until it is found."""
    from app.apps.rpg.foundation.state.changes import PurseChanged, RideMarked, RideMoved
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins, purse as purse_of
    from app.apps.rpg.rules.rides import BROKEN, STOLEN
    from app.apps.rpg.foundation.state import coin_book as _book

    row = _pick(simulation, ride_id, lambda row: row.get(BROKEN) is True, lambda row: row.get(STOLEN) is not True)
    if not row:
        return _refused("None of your rides is broken.")
    if row.get(STOLEN) is True:  # no one can mend what is not found: take it back first
        return _refused(f"Your {_name(row)} was stolen; find it before anyone can mend it.")
    here = _here(simulation)
    settlement = settlement_of(simulation, here)
    repairer = repairer_in(simulation, settlement)
    if not repairer:
        return _refused("No one here does repairs; a town's smith or mechanic would.")
    parked, asked = _mended_at(simulation), price_to_mend(simulation, row)
    if asked is None:
        return _refused(f"No one can bring the {_name(row)} here from where it stands.")
    recovery, price = asked[1], sum(asked)
    if purse_of(simulation) < price:
        return _refused(f"Mending the {_name(row)} costs {coins(price, simulation)}; you cannot pay it.")
    item = _s(row.get("item_id"))
    payee = market_trade.payee(simulation, repairer, f"{_book.SINK}trade")
    brought = " brought here and" if recovery else ""
    return Done([PurseChanged(delta_copper=-price, reason="a ride mended", counterparty=payee),
                 RideMoved(item_id=item, place="parked", place_id=parked),
                 RideMarked(item_id=item, marks={BROKEN: False})],
                [f"The {_name(row)} is{brought} mended for {coins(price, simulation)}; it waits for you "
                 f"{'here' if parked == here else 'outside'}."],
                minutes=REPAIR_MINUTES)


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
    if ride_act == "repair":
        return repair(simulation, ride_id)
    return _refused("Do you park it here, take it back, fill its tank, keep it hired longer, or have it mended?")


__all__ = ["Done", "MINUTES", "act", "asks_who_mends", "menders_told", "mending_offered", "park", "repair", "repairer_in", "settlement_of", "take"]
