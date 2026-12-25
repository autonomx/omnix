"""A building that was put up in play (docs/rpg/design/building-and-places.md, section 8.3): its row among the
campaign's places, its name, and the holding by which the hero owns it. Pure.

It is the campaign's own and no invention: nothing of it is offered to the world. What kind of building it is is
stored (``built.kind``) and never read from the words the player gave it.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import places_book as B
from app.apps.rpg.foundation.state.changes import PlaceRaised, StateChange
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.foundation.state.place_condition import place_name

NAME_MOST, WORDS_MOST = 60, 200
PLAYER = "player"  # ``owner_id`` of the hero's own places
_PLAIN = {"house": "A house, newly built.", "workshop": "A workshop, newly built.", "stall": "A stall, newly built.",
          "granary": "A long store on thick footings, its bins raised off the ground.",
          "wall": "The gatehouse of a new wall, with the wall running off on either side of it.",
          "watch_house": "The watch's house: a room, a rack and a door that is never shut.",
          "market_hall": "A roof on tall posts over a paved floor, with room for a whole fair.",
          "school": "One tall room with benches, and a yard before it.",
          "infirmary": "A long, light room with beds along both walls."}
_GROUND = ("size", "setting", "terrain")


def built_of(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """``{day, work, lot, kind}`` of a place raised in play, {} for any other."""
    return _d(_d(_d(C.world_of(simulation).get("locations")).get(place_id)).get("built")) if place_id else {}


def is_heros(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is the hero's own building. ``crime.places.owner_of`` answers nobody for it: each of its
    callers expects a person of the world."""
    return bool(place_id) and _s(_d(_d(C.world_of(simulation).get("locations")).get(place_id)).get("owner_id")) == PLAYER


def words_of(text: str, most: int) -> str:
    """The player's words as one line of plain text."""
    printable = "".join(char if char.isprintable() else " " for char in _s(text))
    return " ".join(printable.split())[:most].strip()


def name_for(simulation: Mapping[str, Any], kind: str, asked: str = "") -> str:
    """What a building is called: the player's name for it, else one with the hero's own."""
    hero = words_of(_s(_d(_sections.player_state_of(simulation)).get("name")), 40)
    return words_of(asked, NAME_MOST) or (f"{hero}'s {kind}" if hero else f"Your {kind}")


def taken_names(simulation: Mapping[str, Any], settlement: str) -> set[str]:
    """The names no new place of a settlement can have: a road is filed under the name of the place it leads to."""
    from app.apps.rpg.rules.meeting_places import anchor_of

    anchor = anchor_of(simulation, settlement)
    row = _d(_d(C.world_of(simulation).get("locations")).get(anchor))
    return {*map(str, _d(row.get("exits"))), _s(row.get("name")).casefold()} - {""}


def _free_name(name: str, taken: set[str]) -> str:
    free, serial = name, 1
    while free.casefold() in taken:
        serial += 1
        free = f"{name}, {serial}"
    return free


def raised(simulation: Mapping[str, Any], *, kind: str, settlement: str, name: str, words: str = "", day: int,
           lot: int | None = None, work_id: str = "", hero: bool = True, ahead: int = 0,
           also_taken: Iterable[str] = ()) -> PlaceRaised | None:
    """The change that puts a new building in a settlement, beside its anchor; None where there is nothing to put it
    beside. ``ahead``: how many places are raised before it in the same go, whose names are ``also_taken``."""
    from app.apps.rpg.rules.meeting_places import anchor_of

    world = C.world_of(simulation)
    locations = _d(world.get("locations"))
    anchor = anchor_of(simulation, settlement)
    beside = _d(locations.get(anchor))
    if not beside:
        return None
    ground = _d(beside.get("land"))
    land = {"kind": "building", "settlement": settlement,
            **{key: ground[key] for key in _GROUND if ground.get(key) and (key != "size" or settlement in locations)}}
    free = _free_name(name, taken_names(simulation, settlement) | {one.casefold() for one in also_taken})
    row = {"name": free, "description": words or _PLAIN.get(kind, f"A {kind.replace('_', ' ')}, newly built."), "land": land,
           **{key: beside[key] for key in ("region_id", "group_id") if beside.get(key)},
           "access": "private" if hero else "public", **({"owner_id": PLAYER} if hero else {}), "exits": {},
           "built": {"day": day, "work": work_id, "lot": lot, "kind": kind}}
    part = _sections.place_works_of(simulation)
    return PlaceRaised(place_id=B.next_id(part, settlement, ahead), row=row, beside=anchor, lot=lot, work_id=work_id)


def finished(simulation: Mapping[str, Any], work_id: str, row: Mapping[str, Any], day: int, *, ahead: int = 0,
             also_taken: Iterable[str] = ()) -> tuple[PlaceRaised | None, list[StateChange]]:
    """A work the hero ordered, done (section 8.3): its place, and the holding a purchase would have made with it."""
    from app.apps.rpg.rules.economy import property as own

    plan, market = _d(row.get("plan")), _s(row.get("settlement"))
    kind = _s(plan.get("building"))
    lot = row.get("lot")
    place = raised(simulation, kind=kind, settlement=market, name=_s(row.get("what")) or name_for(simulation, kind),
                   words=_s(plan.get("words")), day=day, lot=lot if isinstance(lot, int) else None, work_id=work_id,
                   ahead=ahead, also_taken=also_taken)
    if place is None:
        return None, []
    price = max(1, min(own.price_of(simulation, kind, market), int(plan.get("price") or 0)))
    rooms = [_s(room) for room in plan.get("rooms") or ()]
    return place, [place, *own.opened(simulation, kind, market, price, today=day, place_id=place.place_id, rooms=rooms)]


def public_name(simulation: Mapping[str, Any], settlement: str, kind: str) -> str:
    """What a public work's place is called when nobody named it: "Aldermoor Granary"; a wall's is its gatehouse."""
    from app.apps.rpg.rules.places.standing import WALL, name_of

    what = "gatehouse" if kind == WALL else name_of(simulation, kind)
    town = place_name(simulation, settlement)
    return words_of(f"{town} {what[:1].upper()}{what[1:]}" if town else f"The {what}", NAME_MOST)


def public(simulation: Mapping[str, Any], work_id: str, row: Mapping[str, Any], day: int, *, ahead: int = 0,
           also_taken: Iterable[str] = ()) -> PlaceRaised | None:
    """The place of a public work that is done (section 10.1): open to all and nobody's; None for one with no lot."""
    plan, lot = _d(row.get("plan")), row.get("lot")
    if not isinstance(lot, int) or isinstance(lot, bool):
        return None
    kind, market = _s(plan.get("building")), _s(row.get("settlement"))
    return raised(simulation, kind=kind, settlement=market, words=_s(plan.get("words")), day=day, lot=lot, hero=False,
                  name=_s(plan.get("name")) or public_name(simulation, market, kind), work_id=work_id, ahead=ahead,
                  also_taken=also_taken)


__all__ = ["NAME_MOST", "PLAYER", "WORDS_MOST", "built_of", "finished", "is_heros", "name_for", "public", "public_name",
           "raised", "taken_names", "words_of"]
