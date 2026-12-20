"""The market chest (docs/rpg/design/undertakings.md, section 6, Q-696). Pure.

In the shipped worlds almost every seller is a market stall, so almost no building has a strongbox. Each settlement
with stalls gets one chest, at its ``anchor``, where its stalls stand, and only at a public place there that is its
own market (``land.settlement``: a place brought up from before the economy has none, and gets no chest), and only if
somebody's day brings them there: nothing in an empty hamlet would ever be seen.

- **Whose:** its coin is always the settlement's richest market stall's. The ``keeper`` is whoever looks after it,
  named by the world on the place (``strongbox: {keeper}``): they find it robbed and are the one wronged. With none,
  only the stall loses. It is never the place's owner, which would make everything lying in the square theirs.
- **How much:** what any strongbox holds, but at most a quarter of that stall's cash, and coin only.
- **How often:** once emptied, by anyone, it stays empty for ``EMPTY_DAYS`` (``empty_until`` on its haul record, set
  by ``StrongboxTaken`` only when coin came out); opening it while empty doesn't start the time again.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as B

EMPTY_DAYS = 28
SHARE_PARTS = 4  # at most a quarter of the stall's cash
NAME = "the market chest"


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def settlement_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """The settlement whose market chest stands at ``place_id``, or "": a public place that is its settlement's
    anchor and its market, in a world whose economy is on, with a stall there and someone whose day brings them."""
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.survival import land_of

    world = _world(simulation)
    place = _d(_d(world.get("locations")).get(place_id))
    if not place or not market_trade.active(simulation) or P.access(world, place_id) != "public":
        return ""
    settlement = _s(land_of(place).get("settlement"))
    row = _d(_d(market_trade.economy_of(world).get("settlements")).get(settlement))
    if not settlement or _s(row.get("anchor")) != place_id or not stall_of(simulation, settlement):
        return ""
    return settlement if visited(simulation, place_id) else ""


def visited(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether anybody is ever there: someone's day brings them, or someone with no day stays there."""
    from app.apps.rpg.rules import routines

    days = routines.days_of(simulation)
    if any(_s(_d(step).get("location_id")) == place_id for schedule in days.values() for step in schedule or ()):
        return True
    world = _world(simulation)
    listed = {_s(_d(row).get("id")) for row in _d(_d(world.get("locations")).get(place_id)).get("present_npcs") or ()}
    return any(not days.get(npc_id) and _d(person).get("dead") is not True
               and (npc_id in listed or _s(_d(person).get("location_id")) == place_id)
               for npc_id, person in _d(world.get("npcs")).items())


STALLS = frozenset({"retail", "seller"})  # the market's sellers and a person's stall; never a maker or the pitches


def stall_of(simulation: Mapping[str, Any], settlement: str) -> str:
    """The settlement's richest market stall (the most cash; ties by id), whose coin the chest holds; or ""."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.quotes import profile

    book, model = market_trade.book_of(simulation), market_trade.model_of(simulation)
    best, most = "", -1
    for holder in sorted({*_d(model.get("holders")), *_d(book.get(B.HOLDERS))}):
        row = profile(model, book, holder)
        if (_s(row.get("kind")) not in STALLS or _s(row.get("settlement")) != settlement or row.get("closed")
                or not B.part_of(book, holder)):
            continue
        cash = B.cash_of(book, holder)
        if cash > most:
            best, most = holder, cash
    return best


def keeper_of(simulation: Mapping[str, Any], place_id: str) -> str:
    """Who looks after the chest, as the world names them on the place; "" for none, or no one living by that id."""
    world = _world(simulation)
    keeper = _s(_d(_d(_d(world.get("locations")).get(place_id)).get("strongbox")).get("keeper"))
    person = _d(_d(world.get("npcs")).get(keeper))
    return keeper if person and person.get("dead") is not True else ""


def is_chest(simulation: Mapping[str, Any], place_id: str) -> bool:
    return bool(settlement_of(simulation, place_id))


def empty_until(simulation: Mapping[str, Any], place_id: str) -> int:
    """The day the chest may be filled again after it was emptied, or 0."""
    from app.apps.rpg.rules.crime.strongbox import haul

    value = haul(simulation, place_id).get("empty_until")
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def emptied(simulation: Mapping[str, Any], place_id: str, coins: int) -> int:
    """``empty_until`` for a ``StrongboxTaken`` of ``coins``: today plus the days it stays empty, when coin came out
    of a market chest; else 0 (and an empty chest opened keeps the day it has)."""
    from app.apps.rpg.rules.crime import law as L

    return L.today(simulation) + EMPTY_DAYS if coins > 0 and is_chest(simulation, place_id) else 0


__all__ = ["EMPTY_DAYS", "NAME", "SHARE_PARTS", "emptied", "empty_until", "is_chest", "keeper_of", "settlement_of",
           "stall_of", "visited"]
