"""A place's spots, and the things quests keep in them (docs/rpg/design/deep-quests.md, sections 2 and 8).

A spot is a part of a place anybody there can see: a cab, a shed, a locker. It is kept on the world's place
(``spots``): its name, whose it is, how hard it is to search and whether it was. What lies in one is on the place's
ground with the spot named on its row, and is neither seen nor named nor taken until the spot was searched. A spot
``with`` a person is wherever they are. A thing a quest's clue is in carries the clue's key (``clue``), which survives a
theft, a drop and a return. Pure.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.unfound import still_hidden

# Where a thing is that lies nowhere: with the hero, in a law's evidence chest, or worn by a member the hero lent it to.
CARRIED, HELD, LENT = "carried", "held", "lent"
KEPT = frozenset({CARRIED, HELD, LENT})  # the hero's still, or to be had back: out of the spot it came from
NOTHING = "Nothing stands out."  # wherever a search finds nothing, whether something is waiting there or not
# Kept on a thing's row, and never sent to anyone: that something can be read is (``told``), which text it is isn't.
_NOT_TOLD = frozenset({"clue", "spot", "first_sight", "looked", "reads"})
_MARKS = ("clue", "first_sight", "reads", "inscriptions")


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _item_id(row: Mapping[str, Any]) -> str:
    return _s(row.get("item_id") or row.get("id") or row.get("name"))


def every_spot(simulation: Mapping[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every spot still standing, with the place it is kept on."""
    for place_id, place in _d(_world(simulation).get("locations")).items():
        for spot in _l(_d(place).get("spots")):
            if _s(_d(spot).get("id")) and _d(spot).get("gone") is not True:
                yield _s(place_id), _d(spot)


def spot_named(simulation: Mapping[str, Any], spot_id: str) -> tuple[str, dict[str, Any]]:
    """The place a spot is kept on and its row; ("", {}) for none of that name, or one taken down."""
    return next(((place, spot) for place, spot in every_spot(simulation) if _s(spot.get("id")) == spot_id), ("", {}))


def spots_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The spots where the hero stands: the place's own, and those of whoever keeps theirs with them and is here."""
    from app.apps.rpg.rules import routines

    here, present = routines.present_now(simulation)
    return [spot for place, spot in every_spot(simulation)
            if (_s(spot.get("with")) in present if _s(spot.get("with")) else place == here)]


def spot_here(simulation: Mapping[str, Any], spot_id: str) -> dict[str, Any]:
    return next((spot for spot in spots_here(simulation) if spot_id and _s(spot.get("id")) == spot_id), {})


def keeps_spots(simulation: Mapping[str, Any], location_id: str) -> bool:
    """Whether the place is one with spots, where a search that finds nothing says so in one way only."""
    return any(_s(_d(spot).get("id")) for spot in
               _l(_d(_d(_world(simulation).get("locations")).get(location_id)).get("spots")))


def _by_location(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(simulation.get("world_items")).get("by_location"))


def ground(simulation: Mapping[str, Any], location_id: str) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_by_location(simulation).get(location_id))]


def unsearched(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether a thing on the ground lies in a spot the hero hasn't searched: nobody names it or takes it."""
    spot_id = _s(row.get("spot"))
    if not spot_id:
        return False
    _, spot = spot_named(simulation, spot_id)
    return bool(spot) and spot.get("searched") is not True


def in_the_open(simulation: Mapping[str, Any], location_id: str) -> list[dict[str, Any]]:
    """What lies at a place where the hero could see it: everything but what is in a spot they haven't searched, or in
    one somebody carries about with them. Nothing at a place nobody has found."""
    if still_hidden(simulation, location_id):
        return []
    return [row for row in ground(simulation, location_id) if not unsearched(simulation, row)
            and not _s(spot_named(simulation, _s(row.get("spot")))[1].get("with"))]


def within_reach(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """What lies where the hero stands and can be taken, each with the place whose ground holds it: the open floor,
    the searched spots, and those of the people here."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    found = [(here, row) for row in in_the_open(simulation, here)]
    for spot in spots_here(simulation):
        if _s(spot.get("with")) and spot.get("searched") is True:
            kept, _ = spot_named(simulation, _s(spot.get("id")))
            found += [(kept, row) for row in in_spot(simulation, _s(spot.get("id")))]
    return found


def in_spot(simulation: Mapping[str, Any], spot_id: str) -> list[dict[str, Any]]:
    """What lies in a spot, wherever the spot is kept."""
    place, spot = spot_named(simulation, spot_id)
    return [row for row in ground(simulation, place) if spot and _s(row.get("spot")) == spot_id]


def told(row: Mapping[str, Any]) -> dict[str, Any]:
    """A thing's row as anybody outside the engine reads it: nothing says that a clue is in it. A letter looks like a
    letter, so that it can be read is said (finds-and-old-stories.md, 3.1)."""
    shown = {key: value for key, value in row.items() if key not in _NOT_TOLD}
    return {**shown, "readable": True} if _s(row.get("reads")) else shown


def marked(value: Any) -> bool:
    """Whether anything in it says that a clue is in a thing, or which text a thing or a wall has."""
    if isinstance(value, Mapping):
        return any(key in value for key in _MARKS) or any(marked(inner) for inner in value.values())
    return isinstance(value, (list, tuple)) and any(marked(inner) for inner in value)


def unmarked(value: Any) -> Any:
    """Whatever is sent to the player, with every thing in it told as ``told`` has it, however deep it lies."""
    if isinstance(value, Mapping):
        row = told(value) if any(key in value for key in ("item_id", *_MARKS)) else value
        return {key: unmarked(inner) for key, inner in row.items()}
    if isinstance(value, (list, tuple)):
        return [unmarked(inner) for inner in value]
    return value


def shown_ground(simulation: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What lies on the world's ground as its player may be sent it: nothing that is in a spot not searched yet, and
    no word of a place not found."""
    return {_s(place): [told(row) for row in in_the_open(simulation, _s(place))] for place in _by_location(simulation)
            if not still_hidden(simulation, _s(place))}


def carried(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.interactions.items import inventory_items

    return [_d(row) for row in inventory_items(simulation)]


def thing(simulation: Mapping[str, Any], key: str) -> tuple[str, dict[str, Any]]:
    """Where the thing a clue is in is now, and its row: ``CARRIED``, ``HELD`` (the law has it, and gives it back),
    ``LENT`` (a member of the party has it, and gives it back when asked or when they leave), a place's id, or ("", {})
    when it is nowhere the hero could reach."""
    from app.apps.rpg.foundation.state import law_book
    from app.apps.rpg.rules.crime import law
    from app.apps.rpg.rules.party.members import all_members

    if not key:
        return "", {}
    lent = [item for row in all_members(simulation) for item in map(_d, _l(_d(row.get("inventory")).get("items")))
            if _s(item.get("owner")) == "hero"]
    for where, rows in ((CARRIED, carried(simulation)), (HELD, map(_d, _l(law.state(simulation).get(law_book.HELD)))),
                        (LENT, lent)):
        held = next((row for row in rows if _s(row.get("clue")) == key), None)
        if held is not None:
            return where, held
    return next(((_s(place), _d(row)) for place, rows in _by_location(simulation).items() for row in _l(rows)
                 if _s(_d(row).get("clue")) == key), ("", {}))


def owner_of_thing(simulation: Mapping[str, Any], location_id: str, row: Mapping[str, Any]) -> str:
    """Whose a thing on the ground is: its spot's owner first, then the place's ("" when nobody's, or the hero's)."""
    from app.apps.rpg.rules.crime.places import owner_of

    if _s(row.get("owner")) == "hero":
        return ""
    if _s(row.get("spot")):
        owner = _s(spot_named(simulation, _s(row.get("spot")))[1].get("owner"))
        if owner:
            return owner
    return owner_of(_world(simulation), location_id)


__all__ = ["CARRIED", "HELD", "KEPT", "LENT", "NOTHING", "carried", "every_spot", "ground", "in_spot", "in_the_open",
           "keeps_spots", "marked", "owner_of_thing", "shown_ground", "spot_here", "spot_named", "spots_here", "thing", "told",
           "unmarked", "unsearched", "within_reach"]
