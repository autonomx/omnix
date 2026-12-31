"""What the works leave behind at a midnight (docs/rpg/design/building-and-places.md, section 6.5): the buildings the
hero ordered and the public works with a lot put up, and those that were cleared taken down. Pure.

Places are raised in the order of their works' keys, so two raised on one midnight always get the same numbers.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.economy.property import holding_at
from app.apps.rpg.rules.places import clearing, condition as C, raising
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.foundation.state.place_condition import place_name


def with_place(simulation: Mapping[str, Any], place_id: str, row: Mapping[str, Any] | None) -> dict[str, Any]:
    """The campaign with a place in it, or without one, for what is worked out after it in the same day."""
    world = C.world_of(simulation)
    locations = {**(world.get("locations") or {})}
    if row is None:
        locations.pop(place_id, None)
    else:
        locations[place_id] = dict(row)
    return {**simulation, "world_model": {**world, "locations": locations}}


def put_up(simulation: Mapping[str, Any], ended: Mapping[str, Mapping[str, Any]], day: int
           ) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """The buildings whose works are done today: the campaign with them, their changes, and what the hero is told."""
    after = dict(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    names: dict[str, list[str]] = {}
    ahead = 0
    for work_id, row in sorted(ended.items()):
        heros = row.get("kind") == W.BUILD and _s(row.get("for")) == _book.HERO
        if row.get("state") != W.DONE or not (heros or row.get("kind") == W.RAISE):
            continue
        market = _s(row.get("settlement"))
        if heros:
            place, made = raising.finished(after, work_id, row, day, ahead=ahead, also_taken=names.get(market, ()))
        else:
            place = raising.public(after, work_id, row, day, ahead=ahead, also_taken=names.get(market, ()))
            made = [place] if place is not None else []
        if place is None:
            continue
        ahead += 1
        names.setdefault(market, []).append(_s(place.row.get("name")))
        after = with_place(after, place.place_id, place.row)
        changes += made
        if heros:
            lines.append(f"{place.row['name']} is finished, in {place_name(simulation, market) or 'the settlement'}. "
                         f"It is yours.")
    return after, changes, lines


def take_down(simulation: Mapping[str, Any], day: int, *, hero_at: str | None = None
              ) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """The buildings whose clearing is done, today or before, whoever ordered it. One with somebody or something in the
    way stands until a midnight that finds it empty, and the hero is told so once."""
    from app.apps.rpg.rules.places.works import poorer

    after = dict(simulation)
    paid = 0  # by the hero, less what came to them, in this midnight's clearings
    changes: list[StateChange] = []
    lines: list[str] = []
    at = hero_location(simulation)
    leaving = at if hero_at is not None and hero_at != at else ""
    for work_id, row in sorted(W.rows(market_trade.book_of(simulation)).items()):
        place = _s(row.get("place_id"))
        if row.get("state") != W.DONE or row.get("kind") != W.CLEAR or not raising.built_of(after, place):
            continue
        heros, since = raising.is_heros(after, place), holding_at(after, place)[1].get("since")
        if heros and isinstance(since, int) and int(row.get("closed") or 0) < since:
            continue  # it was an owner's before them
        if leaving and leaving in clearing.rooms_of(after, place):
            continue  # the hero is on their way out of it; it goes at the next midnight
        name = place_name(after, place)
        name = name[:1].upper() + name[1:]
        by_hero = _s(row.get("payer")) == _book.HERO
        why = clearing.in_the_way(after, place, day * C.DAY, own_work=work_id, heros=by_hero)
        if why:
            if heros and row.get("closed") == day:
                lines.append(f"{name} is ready to be taken down, and stands until it can be. {why}")
            continue
        spent = {_book.HERO: paid}
        made, told = clearing.taken_down(after, place, day, spent, heros=by_hero)
        changes += made
        paid = spent[_book.HERO]
        after = with_place(poorer(after, spent), place, None)  # whoever bought the stock hasn't that coin any more
        if heros:
            lines.append(" ".join([f"{name} has been taken down.", *told]))
    return after, changes, lines


__all__ = ["put_up", "take_down", "with_place"]
