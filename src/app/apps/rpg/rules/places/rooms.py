"""Rooms added to a building of the hero's (docs/rpg/design/building-and-places.md, section 9.1): what each one is and
costs, which a building can still have, ordering one, and what a finished one is good for. Pure.

A room is kept by name on the holding of its building (``rooms``), so it is lived in, sold and lost with it, and the next
holding of the same building takes it over (``bought.py``). A room is only offered when something in the game uses it.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book, places_book as B
from app.apps.rpg.foundation.state.changes import BuildingOpened, HoldingChanged, StateChange
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.places import clearing, raising
from app.apps.rpg.rules.places.dealings import (
    FIRST_SHARE,
    MINUTES,
    PREFIX,
    Card,
    Outcome,
    amount_of,
    next_work,
    paid_in,
    place_at_hand,
    purse_of,
    refused_with,
    said,
)
from app.apps.rpg.foundation.state.party_book import waiting_members
from app.apps.rpg.foundation.state.place_condition import building_of, condition_of, place_name

ROOM = f"{PREFIX}room:"
MOST = 3  # on one building
STABLE, GUEST_ROOM = "stable", "guest_room"
FORGE, WORKBENCH, TABLE = "forge", "workbench", "table"  # crafting's own names for its stations


class Room(NamedTuple):
    called: str  # "a stable"
    needs: W.Needs


ROOMS: dict[str, Room] = {
    STABLE: Room("a stable", W.Needs(25, 25, (850, 100, 50))),
    GUEST_ROOM: Room("a guest room", W.Needs(25, 25, (650, 300, 50))),
    FORGE: Room("a forge", W.Needs(30, 50, (150, 550, 300))),
    WORKBENCH: Room("a workbench", W.Needs(15, 20, (800, 0, 200))),
    TABLE: Room("a work table", W.Needs(15, 20, (800, 0, 200))),
}
STATIONS = (FORGE, WORKBENCH, TABLE)
_HAS_ALREADY = {"workshop": STATIONS, "stall": (GUEST_ROOM,)}  # what a kind of building has, or has no place for


def known(names: Any) -> list[str]:
    """The rooms among ``names`` (a list, or the words of a slot), each once, in the order given and no more than fit."""
    asked = names.replace(";", ",").split(",") if isinstance(names, str) else [_s(name) for name in _l(names)]
    found = dict.fromkeys(name.strip().casefold().replace(" ", "_") for name in asked)
    return [name for name in found if name in ROOMS][:MOST]


def fitting(kind: str, names: Any) -> list[str]:
    """The rooms among ``names`` that a building of ``kind`` can have."""
    return [name for name in known(names) if name not in _HAS_ALREADY.get(kind, ())]


def rooms_of(row: Mapping[str, Any]) -> list[str]:
    """The rooms a holding's building has."""
    return known(row.get("rooms"))


def called(names: Iterable[str]) -> str:
    """"a stable and a forge"."""
    words = [ROOMS[name].called for name in names if name in ROOMS]
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def _holdings(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    from app.apps.rpg.rules.economy.property import holdings

    return holdings(simulation)


def _in_use(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's holdings that have rooms and can be used."""
    from app.apps.rpg.rules.economy.property import HELD, OWN, usable

    return [row for _, row in sorted(_holdings(simulation).items())
            if row.get("rooms") and row.get("state") == HELD and row.get("tenure") == OWN and usable(simulation, row)]


# -- what a room is good for ------------------------------------------------------------------------------------------
def stations_here(simulation: Mapping[str, Any], market: str) -> set[str]:
    """The crafting stations in the rooms of a building of the hero's they stand in."""
    from app.apps.rpg.rules.economy.property import within

    return {name for row in _in_use(simulation) if _s(row.get("settlement")) == market and within(simulation, row)
            for name in rooms_of(row) if name in STATIONS}


def stables(simulation: Mapping[str, Any]) -> set[str]:
    """The settlements where the hero has a stable of their own: their animals and one vehicle stand there for
    nothing."""
    return {_s(row.get("settlement")) for row in _in_use(simulation) if STABLE in rooms_of(row)}


def guest_rooms(simulation: Mapping[str, Any]) -> set[str]:
    """The buildings of the hero's with a room for a guest: one member of the party can wait there gladly."""
    return {_s(row.get("place_id")) for row in _in_use(simulation) if GUEST_ROOM in rooms_of(row)}


def guests(simulation: Mapping[str, Any]) -> set[str]:
    """The members of the party who wait in a guest room of the hero's: one to each building that has one."""
    waiting: dict[str, str] = {}
    for row in sorted(waiting_members(simulation), key=lambda row: _s(row.get("npc_id"))):
        where = _s(row.get("waiting_at"))
        waiting.setdefault(building_of(simulation, where) or where, _s(row.get("npc_id")))
    return {waiting[place] for place in guest_rooms(simulation) & set(waiting)}


def by_place(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """The rooms of the buildings raised in play, whoever has them now: those of the last holding of each."""
    found: dict[str, list[str]] = {}
    for _, row in in_order(simulation):
        if row.get("place_id"):
            found[_s(row["place_id"])] = rooms_of(row)
    return {place: rooms for place, rooms in sorted(found.items()) if rooms}


def in_order(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The holdings from the first the hero had to the last. Several of one kind, place and day are numbered in the order
    they came."""
    def when(item: tuple[str, dict[str, Any]]) -> tuple[int, int, str]:
        key, row = item
        since = row.get("since")
        tail = key.removeprefix(f"holding:{row.get('kind')}:{row.get('settlement')}:{since}").removeprefix(":")
        return since if isinstance(since, int) else 0, int(tail) if tail.isdigit() else 0, key

    return sorted(_holdings(simulation).items(), key=when)


# -- having one built -------------------------------------------------------------------------------------------------
def _refusal(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Why no room can be added to a holding's building now, "" when one can."""
    from app.apps.rpg.rules.economy.property import HELD, OWN

    place = _s(row.get("place_id"))
    if row.get("state") != HELD or row.get("tenure") != OWN or not raising.is_heros(simulation, place):
        return "That is no building of yours."
    name = place_name(simulation, place)
    if not place_at_hand(simulation, place):
        return f"You are too far from {name} for that."
    if len(rooms_of(row)) >= MOST:
        return f"There is no space for another room at {name}."
    if clearing.ordered(simulation, place, since=row.get("since")):
        return f"{name} is being taken down."
    if condition_of(simulation, place) != B.SOUND:
        return f"{name} has to be mended first."
    if W.open_on(market_trade.book_of(simulation), place):
        return f"The work on {name} has to be finished first."
    return ""


def can_have(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The rooms that can be ordered for a holding now."""
    if _refusal(simulation, row):
        return []
    has = {*rooms_of(row), *_HAS_ALREADY.get(_s(row.get("kind")), ())}
    return [name for name in ROOMS if name not in has]


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    return [(f"{ROOM}{key}:{name}", f"have {ROOMS[name].called} added to {place_name(simulation, _s(row['place_id']))}")
            for key, row in _holdings(simulation).items() if row.get("place_id") for name in can_have(simulation, row)]


def offers(simulation: Mapping[str, Any], key: str, row: Mapping[str, Any]) -> list[Card]:
    """What the player's screen has to press beside a building: what each room it can have would cost."""
    name = place_name(simulation, _s(row.get("place_id")))
    return [Card(f"Add {ROOMS[room].called}", f"I ask what it would cost to add {ROOMS[room].called} to {name}.",
                 f"{ROOM}{key}:{room}") for room in can_have(simulation, row)]


def act(simulation: Mapping[str, Any], target_id: str, *, money: str = "") -> Outcome:
    """Having a room added (``build:room:<holding>:<room>``): asked for its price, or ordered with a sum."""
    key, _, room = target_id.removeprefix(ROOM).rpartition(":")
    row = _holdings(simulation).get(key)
    if not row or room not in ROOMS:
        return refused_with("There is no such room to add.")
    no = _refusal(simulation, row)
    if no:
        return refused_with(no)
    place, what = _s(row.get("place_id")), ROOMS[room].called
    name = place_name(simulation, place)
    if room not in can_have(simulation, row):
        return refused_with(f"There is no place for {what} in a stall." if room not in rooms_of(row) and row.get("kind") == "stall"
                            else f"{name} has {what} already.")
    market = _s(row.get("settlement"))
    work = W.new_row(market_trade.model_of(simulation), kind=W.EXTEND, settlement=market, payer=_book.HERO,
                     needs=ROOMS[room].needs, day=market_trade.today(simulation), place_id=place, owner=_book.HERO,
                     what=name)
    work["plan"] = {"room": room}
    cost = W.lacks(work)
    least = -(-cost // FIRST_SHARE)
    purse, amount = purse_of(simulation), amount_of(simulation, money)
    question = (f"To add {what} to {name} would cost {said(simulation, cost)} at the most, and at least "
                f"{said(simulation, least)} of it is wanted before anyone begins.")
    cards = tuple(Card(f"Put in {said(simulation, coin)}", f"I put {said(simulation, coin)} into {what} at {name}.",
                       target_id, slots=(("money", said(simulation, coin)),))
                  for coin in dict.fromkeys((cost, least)) if coin <= purse)
    if amount < 1:
        return refused_with(question + ("" if cards else f" You have {said(simulation, purse)}."), cards)
    amount = min(amount, cost)
    if amount < least:
        return refused_with(question, cards)
    if amount > purse:
        return refused_with(f"You have not {said(simulation, amount)} to put into it.", cards)
    work_id = next_work(simulation, market)
    rest = f" It will want {said(simulation, cost - amount)} more at the most." if amount < cost else ""
    return Outcome([BuildingOpened(work_id=work_id, row=work), *paid_in(work_id, amount)],
                   [f"You order {what} added to {name} and put {said(simulation, amount)} into it.{rest}"], MINUTES)


def added(simulation: Mapping[str, Any], ended: Mapping[str, Mapping[str, Any]]
          ) -> tuple[list[StateChange], list[str]]:
    """The rooms finished today, on the holdings of their buildings."""
    from app.apps.rpg.rules.economy.property import holding_at

    changes: list[StateChange] = []
    lines: list[str] = []
    for _, work in sorted(ended.items()):
        room = _s(_d(work.get("plan")).get("room"))
        if work.get("state") != W.DONE or work.get("kind") != W.EXTEND or room not in ROOMS:
            continue
        place = _s(work.get("place_id"))
        key, row = holding_at(simulation, place)
        if not key or room in rooms_of(row):
            continue
        changes.append(HoldingChanged(holding_id=key, record={**row, "rooms": [*rooms_of(row), room]}))
        name = place_name(simulation, place)
        lines.append(f"{name[:1].upper()}{name[1:]} has {ROOMS[room].called} now.")
    return changes, lines


__all__ = ["FORGE", "GUEST_ROOM", "MOST", "ROOM", "ROOMS", "STABLE", "STATIONS", "TABLE", "WORKBENCH", "act", "added",
           "by_place", "called", "can_have", "choices", "fitting", "guest_rooms", "guests", "in_order", "known", "offers", "rooms_of",
           "stables", "stations_here"]
