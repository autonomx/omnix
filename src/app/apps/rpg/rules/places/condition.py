"""The condition of the world's buildings (docs/rpg/design/building-and-places.md, section 3). Pure.

A place that stands is ``sound``, ``damaged``, ``shut`` or ``ruined``; only what isn't sound has a row
(``places_book``). A room takes the worse of its own condition and its building's. Every reader asks ``condition_of``;
the player's screen asks ``known.known_condition``, what the hero knows of it.

A shut or ruined place can't be used: its services are closed, nobody works, sleeps or is taught there, and the people
whose day is there are at a stand-in (``stand_in``), applied once to the answer of ``routines.whereabouts``.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import places_book as B

DISPLACED = "kept from their own place"  # the activity of whoever's place can't be used
DAY = 1440

# What a place's condition reads as, by condition, cause and kind of place ("" for any other): an author's own line
# goes first (section 3).
_LINES: dict[tuple[str, str, str], str] = {
    (B.DAMAGED, "fire", "shop"): "One side of it is burnt, and they work on under canvas.",
    (B.DAMAGED, "fire", "home"): "One side of it is burnt; whoever lives here has hung canvas over the gap.",
    (B.DAMAGED, "fire", ""): "One side of it is burnt, and part of the roof is gone.",
    (B.DAMAGED, "flood", "shop"): "The water stood in it to the sills, and they work on among what is drying.",
    (B.DAMAGED, "flood", "home"): "The water stood in it to the sills; whoever lives here has hung everything out to dry.",
    (B.DAMAGED, "flood", ""): "The water stood in it to the sills, and the plaster has come away.",
    (B.DAMAGED, "war", "shop"): "The fighting broke its front, and they work on behind boards.",
    (B.DAMAGED, "war", ""): "The fighting broke its front, and the walls are cracked.",
    (B.DAMAGED, "", "shop"): "The roof is half gone; they work under canvas.",
    (B.DAMAGED, "", ""): "The roof is half gone.",
    (B.SHUT, "fire", ""): "Burnt out and boarded up.",
    (B.SHUT, "flood", ""): "The water undercut one wall, and it is boarded up.",
    (B.SHUT, "war", ""): "Broken open in the fighting, and boarded up since.",
    (B.SHUT, "", ""): "Boarded up; nobody can use it as it is.",
    (B.RUINED, "fire", ""): "A burnt shell: two walls and what is left of the floor.",
    (B.RUINED, "war", ""): "The fighting left a heap of rubble and one wall.",
    (B.RUINED, "", ""): "A shell: two walls and a heap of rubble.",
}
_AS_CAUSE = {"arson": "fire"}
MARKS = {B.DAMAGED: "Damaged", B.SHUT: "Out of use", B.RUINED: "In ruins"}


def world_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _locations(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(world_of(simulation).get("locations"))


def _part(simulation: Mapping[str, Any]) -> Any:
    return _sections.place_works_of(simulation)


def conditions(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The rows of every place that isn't sound, by id."""
    return {_s(place): _d(row) for place, row in sorted(B.rows(_part(simulation), B.CONDITIONS).items())}


def any_hurt(simulation: Mapping[str, Any]) -> bool:
    """Whether any place at all isn't sound: with none, nothing here is asked further."""
    return bool(B.rows(_part(simulation), B.CONDITIONS))


def building_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """The building a room or venue is in, "" for a place in none."""
    return _s(_d(_locations(simulation).get(place_id)).get("site_id"))


def condition_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """How a place is: ``sound``, ``damaged``, ``shut``, ``ruined``, or ``cleared`` for one taken down."""
    part = _part(simulation)
    if not part or not place_id:
        return B.SOUND
    own = B.condition_in(part, place_id)
    if own == B.GONE or not B.rows(part, B.CONDITIONS):
        return own
    parent = building_of(simulation, place_id)
    return B.worse(own, B.condition_in(part, parent)) if parent else own


def row_of(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """The row that says how a place is: its own, or its building's when that is the worse; {} for a sound one."""
    rows = B.rows(_part(simulation), B.CONDITIONS)
    if not rows:
        return {}
    own, parent = _d(rows.get(place_id)), _d(rows.get(building_of(simulation, place_id)))
    if not own or not parent:
        return own or parent
    condition = _s(own.get("condition"))
    return own if B.worse(condition, _s(parent.get("condition"))) == condition else parent


def out_of_use(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is shut or ruined."""
    return bool(place_id) and condition_of(simulation, place_id) in B.OUT_OF_USE


def ruined(simulation: Mapping[str, Any], place_id: str) -> bool:
    return bool(place_id) and condition_of(simulation, place_id) == B.RUINED


def closed_providers(simulation: Mapping[str, Any]) -> set[str]:
    """Who sells and serves nothing because their place can't be used (section 3.1). A stall the economy made up has no
    place of its own and stands in the open wherever the market is (3.3)."""
    if not any_hurt(simulation):
        return set()
    from app.apps.rpg.rules.economy.markets import is_derived

    return {provider for provider, row in sorted(_d(world_of(simulation).get("providers")).items())
            if not is_derived(provider) and out_of_use(simulation, _s(_d(row).get("location_id")))}


def ruined_providers(simulation: Mapping[str, Any]) -> set[str]:
    """Who has nothing left to sell from: their place lies in ruins. One that is only shut opens again once mended."""
    if not any_hurt(simulation):
        return set()
    from app.apps.rpg.rules.economy.markets import is_derived

    return {provider for provider, row in sorted(_d(world_of(simulation).get("providers")).items())
            if not is_derived(provider) and ruined(simulation, _s(_d(row).get("location_id")))}


def closed_holders(simulation: Mapping[str, Any]) -> set[str]:
    """The holders of the economy that are closed for retail (section 3.3): an authored seller, and the hero's own
    business, at a place that can't be used."""
    if not any_hurt(simulation):
        return set()
    from app.apps.rpg.rules.economy.property import holdings, usable

    return closed_providers(simulation) | {_s(row.get("business")) for row in holdings(simulation).values()
                                           if _s(row.get("business")) and not usable(simulation, row)}


def settlement_of(simulation: Mapping[str, Any], place_id: str) -> str:
    from app.apps.rpg.rules.word.travel import settlement_of as _settlement

    return _settlement(world_of(simulation), place_id) if place_id else ""


def _in_use(world: Mapping[str, Any], place_id: str) -> bool:
    """Whether somebody sells, works or lives at a place of a district, or it is closed to the public."""
    from app.apps.rpg.rules import routines

    place = _d(_d(world.get("locations")).get(place_id))
    if _s(place.get("access")) in {"shop", "private", "restricted"} or _l(place.get("services")):
        return True
    if any(_s(_d(row).get("location_id")) == place_id for row in _d(world.get("providers")).values()):
        return True
    return any(_s(_d(step).get("location_id")) == place_id
               for schedule in routines._schedules(world).values() for step in schedule)


def is_building(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is a building (section 3.1): its ground says so; or it is a district's, where something is
    sold, somebody works or lives, or which is closed to the public."""
    from app.apps.rpg.rules.crime import places as P

    world = world_of(simulation)
    locations = _d(world.get("locations"))
    if place_id not in locations:
        return False
    if P.building(world, place_id):
        return True
    settlement = settlement_of(simulation, place_id)
    return (bool(settlement) and settlement not in locations and not building_of(simulation, place_id)
            and _in_use(world, place_id))


def buildings_of(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """A settlement's buildings, by id."""
    from app.apps.rpg.rules.word.travel import places_of

    return [place for place in places_of(world_of(simulation), settlement)
            if place != settlement and is_building(simulation, place)]


def place_name(simulation: Mapping[str, Any], place_id: str) -> str:
    """A place's name, a cleared one's too: what an old journal line or a memory still calls it."""
    name = _s(_d(_locations(simulation).get(place_id)).get("name"))
    return name or _s(_d(B.rows(_part(simulation), B.CLEARED).get(place_id)).get("name"))


def open_ground(simulation: Mapping[str, Any], settlement: str) -> str:
    """Where people of a settlement go who can't be where they were (section 3.4): the town itself; in a district the
    first of its public places that can be used, else its anchor."""
    from app.apps.rpg.rules.meeting_places import anchor_of, public_places

    if not settlement or settlement in _locations(simulation):
        return settlement
    return next((place for place in public_places(simulation, settlement) if not out_of_use(simulation, place)),
                "") or anchor_of(simulation, settlement)


def _market(simulation: Mapping[str, Any], settlement: str) -> str:
    """Where a settlement's market stands, if anyone may be there and it can be used."""
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.meeting_places import anchor_of

    anchor = anchor_of(simulation, settlement)
    if (anchor not in _locations(simulation) or out_of_use(simulation, anchor)
            or P.access(world_of(simulation), anchor) != "public"):
        return ""
    return anchor


def stand_in(simulation: Mapping[str, Any], place_id: str, *, asleep: bool = False) -> str:
    """Where whoever would be at a place is while it can't be used (section 3.2): asleep, at home with others
    (``""``, somewhere that isn't on the map); else at the settlement's market, or on its open ground. The place
    itself while it can be used, and where there is no settlement: they stay by what is left of it."""
    from app.apps.rpg.rules.routines import HOME

    if not out_of_use(simulation, place_id):
        return place_id
    if asleep:
        return HOME if HOME in _locations(simulation) else ""
    settlement = settlement_of(simulation, place_id)
    if not settlement:
        return place_id
    return _market(simulation, settlement) or open_ground(simulation, settlement) or place_id


def line_of(simulation: Mapping[str, Any], place_id: str, row: Mapping[str, Any] | None = None) -> str:
    """One line for how a place is, "" for a sound one: its author's, else the table's."""
    from app.apps.rpg.rules.crime import places as P

    row = row_of(simulation, place_id) if row is None else _d(row)
    condition = _s(row.get("condition"))
    if condition not in MARKS:
        return ""
    if _s(row.get("line")):
        return _s(row.get("line"))
    world = world_of(simulation)
    kind = "shop" if P.workers(world, place_id) else "home" if P.sleepers(world, place_id) else ""
    cause = _AS_CAUSE.get(_s(row.get("cause")), _s(row.get("cause")))
    return next(text for key in ((condition, cause, kind), (condition, cause, ""), (condition, "", kind),
                                 (condition, "", "")) if (text := _LINES.get(key, "")))


def described(simulation: Mapping[str, Any], place_id: str, description: str, row: Mapping[str, Any] | None = None
              ) -> str:
    """A place's description with the line for how it is (section 3.1), or as ``row`` has it: after it, or before it
    for a ruin, where the description speaks of the past."""
    row = row_of(simulation, place_id) if row is None else _d(row)
    line = line_of(simulation, place_id, row)
    if not line or line in description:
        return description
    if not description.strip():
        return line
    if _s(row.get("condition")) == B.RUINED:
        return f"{line} Before that: {description}"
    return f"{description.rstrip()}{'' if description.rstrip()[-1] in '.!?' else '.'} {line}"


def told(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """How the narrator hears of a place that isn't sound where the hero is (section 13): its condition, its line and
    how many days it has been so; {} for a sound one."""
    from app.apps.rpg.rules.routines import clock

    row = row_of(simulation, place_id)
    if not row:
        return {}
    since = row.get("since")
    days = max(0, clock(simulation) // DAY - since) if isinstance(since, int) else 0
    return {"condition": _s(row.get("condition")), "line": line_of(simulation, place_id, row), "days": days,
            "cause": _s(row.get("cause"))}


def turned_out(simulation: Mapping[str, Any], place_ids: Iterable[str], minute: int, *, hero_at: str = "") -> list[Any]:
    """The days of everyone who was in places that have just changed, turned at once (section 4.1): asked on the
    campaign the change is in, so nobody is left standing in the fire."""
    from app.apps.rpg.foundation.state.changes import PersonWhereabouts, WhereaboutsChanged
    from app.apps.rpg.rules import routines

    hit = {place for place in place_ids if place}
    index = _d(_sections.npc_index_of(simulation))
    there = [npc for npc, row in index.items() if _s(_d(row).get("location_id")) in hit
             or building_of(simulation, _s(_d(row).get("location_id"))) in hit]
    if not there:
        return []
    now = routines.whereabouts(simulation, minute, since=minute - DAY, hero_at=hero_at)
    moved = [PersonWhereabouts(npc_id=npc, location_id=now[npc].location_id, activity=now[npc].activity)
             for npc in there if npc in now and (now[npc].location_id, now[npc].activity)
             != (_s(_d(index[npc]).get("location_id")), _s(_d(index[npc]).get("activity")))]
    return [WhereaboutsChanged(people=tuple(moved))] if moved else []


__all__ = ["DISPLACED", "MARKS", "any_hurt", "building_of", "buildings_of", "closed_holders", "closed_providers",
           "condition_of",
           "conditions", "described", "is_building", "line_of", "open_ground", "out_of_use", "place_name", "row_of", "ruined",
           "ruined_providers", "settlement_of", "stand_in", "told", "turned_out", "world_of"]
