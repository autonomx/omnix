"""What the hero has in the world as they are told it (docs/rpg/design/building-and-places.md, section 14): each holding
with its building's condition as they know it, and each work of theirs. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book, places_book as B
from app.apps.rpg.rules.economy import market_trade, property as own, works as W
from app.apps.rpg.rules.places import bought, condition as C, known as K, lying, rooms, works_told
from app.apps.rpg.rules.places.dealings import STOP, Card, at_hand, name_of, said
from app.apps.rpg.foundation.safe_values import whole as _worth
from app.apps.rpg.foundation.state.place_condition import place_name

_ORDER = {own.OWN: 0, own.RENT: 1}


def _town(simulation: Mapping[str, Any], market: str) -> str:
    anchor = _s(_d(_d(market_trade.model_of(simulation).get("settlements")).get(market)).get("anchor"))
    return place_name(simulation, anchor or market)


def holdings(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero holds: what it is, its name when it is a building of the world, the town, its condition as last
    known, its rooms, what it costs to keep and, under ``cards``, what can be asked about it from here."""
    today, out = market_trade.today(simulation), []
    findable = {key for key, _ in bought.findable(simulation)} if market_trade.active(simulation) else set()
    keepable = lying.keepable(simulation)
    for key, row in sorted(own.holdings(simulation).items()):
        if _s(row.get("state")) != own.HELD:
            continue
        place, rented = _s(row.get("place_id")), _s(row.get("tenure")) == own.RENT
        known = K.known_condition(simulation, place) if place else B.SOUND
        due, upkeep, arrears = _worth(row.get("paid_to")) - today, _worth(row.get("upkeep")), _worth(row.get("arrears"))
        costs = (f"rent paid for {due} more day{'' if due == 1 else 's'}" if rented and due > 0 else "the rent is due"
                 if rented else f"{said(simulation, upkeep)} a week to keep" if upkeep else "")
        name = place_name(simulation, place) if place else _s(row.get("seller_name"))
        cards = rooms.offers(simulation, key, row) if place else []
        if key in findable:
            cards = [Card("Find it on the map", f"I look for where my {_s(row.get('kind'))} stands.", f"{bought.FIND}{key}")]
        if place in keepable:
            cards = [Card("Leave it as it is", f"I ask that the ruin of {name} be left alone.", f"{lying.KEEP}{place}")]
        has = rooms.called(rooms.rooms_of(row))
        shown: dict[str, Any] = {
            "id": key, "kind": _s(row.get("kind")), "tenure": _s(row.get("tenure")),
            "name": name, **({"rooms": has} if has else {}), **({"cards": cards} if cards else {}),
            "town": _town(simulation, _s(row.get("settlement"))),
            **({"condition": known, "label": C.MARKS[known]} if known in C.MARKS else {}),
            **({"costs": costs} if costs else {}),
            **({"owed": said(simulation, arrears)} if arrears > 0 else {})}
        out.append((_ORDER.get(_s(row.get("tenure")), 2), key, shown))
    return [row for *_, row in sorted(out, key=lambda item: item[:2])]


def works(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The open works the hero pays for: how far each is, what was paid, the most it can still ask, what it waits for,
    and the choice that gives it up where they can say so."""
    out = []
    for key, row in W.open_rows(market_trade.book_of(simulation)).items():
        if _s(row.get("payer")) != _book.HERO:
            continue
        held = works_told.waits(row)
        out.append({"id": key, "name": name_of(simulation, row), "town": _town(simulation, _s(row.get("settlement"))),
                    "far": works_told.how_far(row), "paid": said(simulation, _worth(row.get("paid"))),
                    **({"more": said(simulation, more)} if (more := W.lacks(row)) else {}),
                    **({"waits": held} if held else {}), **({"stop": f"{STOP}{key}"} if at_hand(simulation, row) else {})})
    return out


__all__ = ["holdings", "works"]
