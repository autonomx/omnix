"""Whose a place is, and what kind of place: its access, its owner, its household and whether it is a building
(docs/rpg/design/crime-and-law.md, section 6; building-and-places.md, 3.1).

A place's ``access`` is one of a closed list: ``public`` (anyone, any hour), ``shop`` (anyone during its hours),
``private`` (its household and those let in) or ``restricted`` (a named group's members and those they let in). A
place's ``access``, ``owner_id`` and ``group_id`` are the world's when it authors them, checked against the list; else
they are derived here, on reading, from the world's routines and providers:

- a town, a site, an open-air place, an inn or eating house (its common room), or a place nobody works or sleeps at
  is ``public``: only a building (``land.kind``) is anyone's to shut;
- a building where a provider works is a ``shop``, owned by that provider;
- a building where someone's day has them asleep is ``private``: a home, owned by the first who sleeps there.

Derived on reading, not stored: a town peopled on first arrival, or a person a beat moves, changes who works and
sleeps where, and a stored derivation would go stale. ``restricted`` is never derived: a world names it.

Whether a lock holds and who is let in now is the law's (``rules/crime/places.py``). Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.place_condition import any_hurt, building_of, out_of_use, ruined
from app.apps.rpg.foundation.state.reads import place_row as _place, world_of
from app.apps.rpg.foundation.state.settlements import land_of, settlement_at
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy_figures import is_derived

ACCESS = ("public", "shop", "private", "restricted")
COMMON_ROOM = frozenset({"lodging", "meal", "drink"})  # an inn or eating house: its common room is anyone's


def _people(world: Mapping[str, Any]) -> dict[str, Any]:
    return _d(world.get("npcs"))


def sleepers(world: Mapping[str, Any], place_id: str) -> list[str]:
    """The named people whose day has them asleep at the place, in the routines' order."""
    people = _people(world)
    return [npc for npc, schedule in routines.written_days(world).items() if npc in people and any(
        _s(_d(step).get("location_id")) == place_id and _s(_d(step).get("state")) == "asleep" for step in schedule)]


def workers(world: Mapping[str, Any], place_id: str) -> list[str]:
    """The named people who provide something at the place (a seller, an innkeeper, a smith), in the world's order."""
    people = _people(world)
    return [_s(row.get("provider_id")) for row in (_d(row) for row in _d(world.get("providers")).values())
            if _s(row.get("location_id")) == place_id and _s(row.get("provider_id")) in people
            and row.get("always_present") is not True]


def _open_air(place: Mapping[str, Any]) -> bool:
    return _s(_d(place.get("environment")).get("exposure")) == "outdoor"


def _building(place: Mapping[str, Any]) -> bool:
    return _s(land_of(place).get("kind")) == "building"


def building(world: Mapping[str, Any], place_id: str) -> bool:
    """Whether the place is a building: a floor someone may own one day, whoever owns it now."""
    return _building(_place(world, place_id))


def access(world: Mapping[str, Any], place_id: str) -> str:
    """The place's access: the world's when it names one of ``ACCESS``, else derived (module docstring)."""
    place = _place(world, place_id)
    authored = _s(place.get("access"))
    if authored in ACCESS:
        return authored
    if (not place or not _building(place) or _open_air(place)
            or COMMON_ROOM & {_s(kind) for kind in _l(place.get("services"))}):
        return "public"
    if workers(world, place_id):
        return "shop"
    if sleepers(world, place_id):
        return "private"
    return "public"


def owner_of(world: Mapping[str, Any], place_id: str) -> str:
    """Who owns the place (and what lies on its floor): the world's ``owner_id``, else a shop's provider or a home's
    first sleeper; nobody for a public place."""
    authored = _s(_place(world, place_id).get("owner_id"))
    if authored in _people(world):
        return authored
    kind = access(world, place_id)
    if kind == "shop":
        return next(iter(workers(world, place_id)), "")
    if kind == "private":
        return next(iter(sleepers(world, place_id)), "")
    return ""


def household(world: Mapping[str, Any], place_id: str) -> list[str]:
    """The owner and everyone who sleeps at the place."""
    owner = owner_of(world, place_id)
    return list(dict.fromkeys([*([owner] if owner else []), *sleepers(world, place_id)]))


def group_of_place(world: Mapping[str, Any], place_id: str) -> str:
    """A restricted place's group: the world's ``group_id`` for it."""
    return _s(_place(world, place_id).get("group_id"))


def closed_providers(simulation: Mapping[str, Any]) -> set[str]:
    """Who sells and serves nothing because their place can't be used (section 3.1). A stall the economy made up has no
    place of its own and stands in the open wherever the market is (3.3)."""
    if not any_hurt(simulation):
        return set()
    return {provider for provider, row in sorted(_d(world_of(simulation).get("providers")).items())
            if not is_derived(provider) and out_of_use(simulation, _s(_d(row).get("location_id")))}


def ruined_providers(simulation: Mapping[str, Any]) -> set[str]:
    """Who has nothing left to sell from: their place lies in ruins. One that is only shut opens again once mended."""
    if not any_hurt(simulation):
        return set()
    return {provider for provider, row in sorted(_d(world_of(simulation).get("providers")).items())
            if not is_derived(provider) and ruined(simulation, _s(_d(row).get("location_id")))}


def _in_use(world: Mapping[str, Any], place_id: str) -> bool:
    """Whether somebody sells, works or lives at a place of a district, or it is closed to the public."""
    place = _d(_d(world.get("locations")).get(place_id))
    if _s(place.get("access")) in {"shop", "private", "restricted"} or _l(place.get("services")):
        return True
    if any(_s(_d(row).get("location_id")) == place_id for row in _d(world.get("providers")).values()):
        return True
    return any(_s(_d(step).get("location_id")) == place_id
               for schedule in routines.written_days(world).values() for step in schedule)


def is_building(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is a building (section 3.1): its ground says so; or it is a district's, where something is
    sold, somebody works or lives, or which is closed to the public."""

    world = world_of(simulation)
    locations = _d(world.get("locations"))
    if place_id not in locations:
        return False
    if building(world, place_id):
        return True
    settlement = settlement_at(simulation, place_id)
    return (bool(settlement) and settlement not in locations and not building_of(simulation, place_id)
            and _in_use(world, place_id))
