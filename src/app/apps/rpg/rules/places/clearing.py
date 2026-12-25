"""A building of the hero's taken down (docs/rpg/design/building-and-places.md, sections 3 and 6.1): what is in the way of
it, and what goes with it. Pure.

It is asked when the clearing is ordered, and again at the midnight before the building goes: nobody and nothing that is
in it or needs it is lost with it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ItemAdded, LocationChanged, PlaceCleared, PresenceChanged, StateChange
from app.apps.rpg.rules.places import condition as C, spared
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.aspirations_book import lessons
from app.apps.rpg.foundation.state.place_condition import building_of, place_name


def rooms_of(simulation: Mapping[str, Any], place_id: str) -> set[str]:
    """A building and the places that are rooms of it."""
    return {place_id} | {place for place in _d(C.world_of(simulation).get("locations"))
                         if building_of(simulation, place) == place_id}


def _somebody(simulation: Mapping[str, Any], rooms: set[str], minute: int) -> str:
    """The first of the people who are in it and don't go with the hero, by name; nobody whose place the hero doesn't
    know is named (stealth-and-intrigue.md, 15)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.captives import unknown_place

    party = set(routines.with_hero(simulation))
    found = routines.whereabouts(simulation, minute, hero_at=routines.hero_location(simulation))
    inside = sorted({npc for npc, where in found.items() if where.location_id in rooms}
                    | {npc for npc, place in routines.waiting(simulation).items() if place in rooms})
    people, unknown = _d(C.world_of(simulation).get("npcs")), unknown_place(simulation)
    return next((("" if npc in unknown else _s(_d(people.get(npc)).get("name"))) or "Somebody"
                 for npc in inside if npc not in party), "")


def _kept_things(simulation: Mapping[str, Any], rooms: set[str]) -> bool:
    """Whether anything lies in it, or is kept there by a holding of it, whoever has it now."""
    from app.apps.rpg.rules.economy.property import holdings

    floors = _d(_d(simulation.get("world_items")).get("by_location"))
    kept = rooms | {key for key, row in holdings(simulation).items() if _s(row.get("place_id")) in rooms}
    return any(_l(floors.get(place)) for place in kept)


def _in_business(simulation: Mapping[str, Any], rooms: set[str]) -> bool:
    """Whether a business of the hero's there has takings or stock."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.property import HELD, holdings

    book = market_trade.book_of(simulation)
    records = [_d(_book.record(book, _s(row.get("business")))) for row in holdings(simulation).values()
               if _s(row.get("place_id")) in rooms and _s(row.get("state")) == HELD and _s(row.get("business"))]
    return any(int(record.get(_book.CASH) or 0) > 0 or any(
        int(count or 0) > 0 for goods in _d(record.get(_book.COUNTS)).values() for count in _d(goods).values())
        for record in records)


def _lived_in(simulation: Mapping[str, Any], rooms: set[str]) -> bool:
    family = _d(_sections.family_of(simulation))
    homes = [_d(family.get("home")).get("place"), *(_d(care).get("home") for care in _d(family.get("care")).values())]
    people = _d(C.world_of(simulation).get("npcs")).values()
    homes += [_d(person).get("home_id") or _d(person).get("home") for person in people]
    living = _d(_d(_sections.homes_of(simulation)).get("living"))
    return any(_s(home) in rooms for home in homes) or any(name in rooms for name in spared.strings(living))


def _planned(simulation: Mapping[str, Any], rooms: set[str]) -> bool:
    """Whether an undertaking under way, a lesson or a meeting that is set names it."""
    from app.apps.rpg.rules.social.meetings import planned

    under_way = _d(_d(_sections.undertakings_of(simulation)).get("live"))
    return any(name in rooms for name in spared.strings([under_way, lessons(simulation), planned(simulation)]))


def in_the_way(simulation: Mapping[str, Any], place_id: str, minute: int, *, own_work: str = "",
               heros: bool = True) -> str:
    """Why a building can't be taken down now, "" when it can. ``own_work``: the clearing itself. ``heros``: whether the
    hero has it done; what their business there has comes to them then, and is in the way of anybody else's clearing."""
    from app.apps.rpg.rules.economy import market_trade, works as W
    from app.apps.rpg.rules.rides import place_of, ride_rows

    rooms = rooms_of(simulation, place_id)
    somebody = _somebody(simulation, rooms, minute)
    if somebody:
        return f"{somebody} is inside."
    if _kept_things(simulation, rooms) or not heros and _in_business(simulation, rooms):
        return "There are things in it still."
    if any(place_of(row)[1] in rooms for row in ride_rows(simulation)):
        return "An animal or a vehicle is kept there."
    if _lived_in(simulation, rooms):
        return "It is somebody's home."
    if place_id in spared.needed(simulation) or _planned(simulation, rooms):
        return "Something that isn't over yet has to do with it."
    book = market_trade.book_of(simulation)
    if any(key != own_work and _s(row.get("place_id")) in rooms for key, row in W.open_rows(book).items()):
        return "Another work on it isn't finished."
    return ""


def ordered(simulation: Mapping[str, Any], place_id: str, *, since: Any = None) -> bool:
    """Whether a building is being taken down, or only waits for a midnight that finds it empty. ``since``: the day its
    owner had it from; a clearing that was over before then is an owner's before them."""
    from app.apps.rpg.rules.economy import market_trade, works as W

    first = since if isinstance(since, int) and not isinstance(since, bool) else 0
    return any(row.get("kind") == W.CLEAR and _s(row.get("place_id")) == place_id
               and (row.get("state") == W.OPEN or row.get("state") == W.DONE and int(row.get("closed") or 0) >= first)
               for row in W.rows(market_trade.book_of(simulation)).values())


def taken_down(simulation: Mapping[str, Any], place_id: str, day: int, spent: dict[str, int], *, heros: bool
               ) -> tuple[list[StateChange], list[str]]:
    """The building goes: whoever of the hero's party is in it is put outside, the holding the hero has of it ends, and
    then the place. When the hero has it done (``heros``), a business there is settled as at a sale; ``spent`` is what
    holders, and the hero, paid already in the same go, and what they pay here is added to it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy import property as own
    from app.apps.rpg.rules.economy.trade import coins

    changes: list[StateChange] = []
    lines: list[str] = []
    if routines.hero_location(simulation) in rooms_of(simulation, place_id):
        ground = C.open_ground(simulation, settlement_at(simulation, place_id))
        minute = day * C.DAY
        changes += [LocationChanged(location_id=ground, location_name=place_name(simulation, ground)),
                    PresenceChanged(location_id=ground, present_npc_ids=tuple(
                        routines.present_at(simulation, ground, minute, since=minute - C.DAY)))]
    for key, row in sorted(own.holdings(simulation).items()):
        if _s(row.get("place_id")) == place_id and _s(row.get("state")) == own.HELD:
            if heros:
                settled, takings, paid = own.settled(simulation, row, spent)
                changes += settled
                lines += [f"{coins(takings, simulation)} from its takings and stock comes to you."] if takings else []
                lines += [f"You pay the {coins(paid, simulation)} it owed for its hand and upkeep."] if paid else []
                if any(isinstance(change, ItemAdded) for change in settled):
                    lines.append("What nobody here could pay for is in your pack.")
            changes += own.ended(simulation, key, row, own.ENDED, spent=spent)
    return [*changes, PlaceCleared(place_id=place_id, day=day)], lines


__all__ = ["in_the_way", "ordered", "rooms_of", "taken_down"]
