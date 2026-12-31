"""The public works that stand, and what they do (docs/rpg/design/building-and-places.md, section 10.1). Pure.

``raised_here`` is the one reading of what stands in a settlement: the finished works of its own (rows of the economy's
book, kept) and what the world's author wrote, each only while its place can be used. A work counts from the day after
it was finished, so what a day's economy finishes changes nothing on that day, in one call over many days or in many.
One with no place of its own (a road, a wall no lot was left for) stands from then on.

What each does is read here or by its own rule: a granary's, a watch house's guards, a market hall's fair and a road's
caravans are laid over the economy's model (``with_public_works``, after its derivation and before today's laws); a
wall is ``politics/war``'s, a watch house's minutes ``crime/reach``'s, a school ``aspirations/lessons``' and
``powers/learning``'s, an infirmary ``health``'s, a road for whoever walks it ``ways``' and ``word/travel``'s.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book as _book, places_book as B
from app.apps.rpg.rules import economy_figures as F, routines
from app.apps.rpg.rules.economy import routes as _routes
from app.apps.rpg.rules.economy import works as W
from app.apps.rpg.rules.economy.markets import economy_of
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules.places.authored import BRIDGE, PUBLIC_WORKS, section_of
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import condition_of
from app.caching.bounded_cache import bounded_lru_cache

GRANARY, WALL, WATCH_HOUSE, MARKET_HALL, SCHOOL, INFIRMARY = (
    "granary", "wall", "watch_house", "market_hall", "school", "infirmary")

STORE_K = 1500  # a granary's room for the staples
SPOILS_K = 500  # and what still spoils in it
GUARDS_K = 1250  # a watch house's guards
ON_DUTY_K = 700  # and its watch's minutes to anywhere in its settlement
PITCH_K = 667  # a market hall's pitches
FAIR_K = 1500  # and its fairs' room
ROAD_K = 800  # a mended road's time


@dataclass(frozen=True)
class Standing:
    """One public work a settlement has."""

    kind: str
    name: str
    work_id: str = ""
    place_id: str = ""
    road: str = ""
    in_use: bool = True


def name_of(simulation: Mapping[str, Any], kind: str) -> str:
    """A public work's kind in the world's words."""
    named = _s(_d(section_of(simulation).get("names")).get(kind))
    return named or (PUBLIC_WORKS[kind].name if kind in PUBLIC_WORKS else kind)


def _built(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The public works finished in the campaign, by the id of their work."""
    rows = _d(_d(_sections.world_economy_of(simulation)).get(_book.WORKS))
    return {work_id: _d(row) for work_id, row in rows.items()
            if _s(_d(row).get("kind")) == W.RAISE and _s(_d(row).get("state")) == W.DONE}


def _authored(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return {settlement: row for settlement, row in _d(section_of(simulation).get("settlements")).items()
            if _d(row).get("public_works")}


def _same(simulation: Mapping[str, Any], settlement: str) -> set[str]:
    """A settlement by each of its ids: a district is a market of its own name with a place for its anchor."""
    settlements = _d(economy_of(_d(_sections.world_model_of(simulation))).get("settlements"))
    if settlement in settlements:
        return {settlement, _s(_d(settlements[settlement]).get("anchor"))} - {""}
    return {settlement, *(sid for sid, row in settlements.items() if _s(_d(row).get("anchor")) == settlement)}


def _today(simulation: Mapping[str, Any], day: int | None) -> int:
    return routines.clock(simulation) // C.DAY if day is None else day


def _usable(simulation: Mapping[str, Any], place_id: str) -> bool:
    return not place_id or condition_of(simulation, place_id) not in (*B.OUT_OF_USE, B.GONE)


def all_here(simulation: Mapping[str, Any], settlement: str, day: int | None = None) -> tuple[Standing, ...]:
    """Every public work a settlement has on ``day`` (today by default), one whose place is ruined included: it is
    repaired and not raised again."""
    built, authored = _built(simulation), _authored(simulation)
    if not settlement or not (built or authored):
        return ()
    ids, now = _same(simulation, settlement), _today(simulation, day)
    found = [Standing(kind, name_of(simulation, kind), place_id=_s(work.get("place_id")), road=_s(work.get("road")),
                      in_use=_usable(simulation, _s(work.get("place_id"))))
             for sid in sorted(ids & set(authored)) for work in _l(_d(authored[sid]).get("public_works"))
             if (kind := _s(_d(work).get("kind"))) in PUBLIC_WORKS]
    places = {_s(_d(row).get("work")): place
              for place, row in B.rows(_d(_sections.place_works_of(simulation)), B.RAISED).items()}
    for work_id, row in sorted(built.items()):
        plan = _d(row.get("plan"))
        kind = _s(plan.get("building"))
        if kind in PUBLIC_WORKS and _s(row.get("settlement")) in ids and int(row.get("closed") or 0) < now:
            place = places.get(work_id, "")
            found.append(Standing(kind, _s(plan.get("name")) or name_of(simulation, kind), work_id, place,
                                  _s(plan.get("road")), _usable(simulation, place)))
    return tuple(found)


def raised_here(simulation: Mapping[str, Any], settlement: str, day: int | None = None) -> tuple[Standing, ...]:
    """The public works that stand in a settlement and can be used."""
    return tuple(work for work in all_here(simulation, settlement, day) if work.in_use)


def stands(simulation: Mapping[str, Any], settlement: str, kind: str, day: int | None = None) -> bool:
    return any(work.kind == kind for work in raised_here(simulation, settlement, day))


def stands_at(simulation: Mapping[str, Any], place: str, kind: str, day: int | None = None) -> bool:
    """Whether the settlement a place is in has a public work of this kind."""
    if not (_built(simulation) or _authored(simulation)):
        return False
    return stands(simulation, settlement_at(simulation, place) or place, kind, day)


def eased_roads(simulation: Mapping[str, Any], day: int | None = None) -> frozenset[str]:
    """The roads somebody bridged or mended, by route id."""
    built, authored = _built(simulation), _authored(simulation)
    if not (built or authored):
        return frozenset()
    now = _today(simulation, day)
    roads = {_s(_d(work).get("road")) for row in authored.values() for work in _l(_d(row).get("public_works"))
             if _s(_d(work).get("kind")) == BRIDGE}
    roads |= {_s(_d(row.get("plan")).get("road")) for row in built.values()
              if _s(_d(row.get("plan")).get("building")) == BRIDGE and int(row.get("closed") or 0) < now}
    return frozenset(roads - {""})


def eased(minutes: int) -> int:
    return max(1, -(-minutes * ROAD_K // F.K))


def road_minutes(simulation: Mapping[str, Any], road: str, minutes: int, day: int | None = None) -> int:
    """How long a road takes: its own ``minutes``, a fifth less where it was bridged or mended."""
    return eased(minutes) if road and road in eased_roads(simulation, day) else minutes


# -- over the economy's model --------------------------------------------------------------------------------------


def with_public_works(simulation: Mapping[str, Any], model: Mapping[str, Any], day: int | None = None
                      ) -> Mapping[str, Any]:
    """The economy's model with what the public works do to it; the same object where none does anything."""
    if not (_built(simulation) or _authored(simulation)):
        return model
    changed = {}
    for sid, row in sorted(_d(model.get("settlements")).items()):
        kinds = {work.kind for work in raised_here(simulation, sid, day)}
        if over := _over(_d(row), kinds):
            changed[sid] = {**_d(row), **over}
    out = {**model, "settlements": {**_d(model.get("settlements")), **changed}} if changed else model
    roads = eased_roads(simulation, day)
    if roads and (faster := _faster(_d(_sections.world_model_of(simulation)), _d(model.get("routes")), roads)):
        out = {**out, "routes": {**_d(model.get("routes")), **faster}}
    return out


def _over(row: Mapping[str, Any], kinds: set[str]) -> dict[str, Any]:
    over: dict[str, Any] = {}
    if GRANARY in kinds:
        over["capacity"] = {group: int(cap) * STORE_K // F.K if group in F.STAPLES else cap
                            for group, cap in _d(row.get("capacity")).items()}
        over["spoils_k"] = SPOILS_K
    if WATCH_HOUSE in kinds and int(row.get("guards") or 0) > 0 and int(row.get("tax_k") or 0) > 0:
        over["guards"] = -(-int(row["guards"]) * GUARDS_K // F.K)
    if MARKET_HALL in kinds:
        over["fair_k"] = FAIR_K
    return over


def _faster(world: Mapping[str, Any], routes: Mapping[str, Any], roads: frozenset[str]) -> dict[str, dict[str, Any]]:
    """The caravans' routes that take fewer days with ``roads`` mended."""
    ways = tuple((_s(row.get("from")), _s(row.get("to")), _s(row.get("travel_time")), _s(row.get("id")))
                 for row in map(_d, _l(world.get("routes"))))
    places = tuple((key, _s(_d(_d(row).get("land")).get("settlement")), _s(_d(row).get("region_id")))
                   for key, row in sorted(_d(world.get("locations")).items()))
    markets = tuple(sorted({_s(_d(row).get(end)) for row in routes.values() for end in ("a", "b")}))
    return {key: {**_d(routes[key]), **{name: list(value) if isinstance(value, list) else value
                                        for name, value in row.items()}}
            for key, row in _derived(ways, places, markets, roads).items()
            if key in routes and row["days"] < int(_d(routes[key]).get("days") or 1)}


@bounded_lru_cache(max_entries=16, ttl_seconds=3600.0)
def _derived(ways: tuple[tuple[str, str, str, str], ...], places: tuple[tuple[str, str, str], ...],
             markets: tuple[str, ...], roads: frozenset[str]) -> dict[str, dict[str, Any]]:
    world = {"routes": [{"from": one, "to": other, "travel_time": time, "id": road} for one, other, time, road in ways],
             "locations": {key: {"land": {"settlement": settlement}, "region_id": region}
                           for key, settlement, region in places}}
    return _routes.derive(world, {market: {} for market in markets}, eased=roads)


__all__ = ["FAIR_K", "GRANARY", "GUARDS_K", "INFIRMARY", "MARKET_HALL", "ON_DUTY_K", "PITCH_K", "ROAD_K", "SCHOOL",
           "SPOILS_K", "STORE_K", "Standing", "WALL", "WATCH_HOUSE", "all_here", "eased", "eased_roads", "name_of",
           "raised_here", "road_minutes", "stands", "stands_at", "with_public_works"]
