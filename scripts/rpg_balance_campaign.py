"""What the balance simulation's player reads off a campaign: who and where the hero is, the roads, what food, beds and
paid work there are, and what a quest's step still lacks (``rpg_balance_sim`` decides what they do about it).
"""
from __future__ import annotations

from collections import deque
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.settlements import land_of

WORK = "I look for work and do it."
READ_AS = {WORK: {"family": "work", "confidence": 1.0}}  # lines whose reading the player gives itself
WORKS_FROM, WORKS_UNTIL = 6, 19  # hours of the day


def _player(session: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(session.get("simulation_state")).get("player_state"))


def _hp(session: Mapping[str, Any]) -> tuple[int, int]:
    pool = _d(_d(_player(session).get("resources")).get("hp"))
    return int(pool.get("current") or 0), max(1, int(pool.get("max") or 1))


def _purse(session: Mapping[str, Any]) -> int:
    currency = _d(_d(_player(session).get("inventory_state")).get("currency")) or _d(_player(session).get("currency"))
    return int(currency.get("gold") or 0) * 100 + int(currency.get("silver") or 0) * 10 + int(currency.get("copper") or 0)


def _world(session: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(session.get("simulation_state")).get("world_model"))


def _here(session: Mapping[str, Any]) -> str:
    return _s(_player(session).get("location_id"))


def _path_to(session: Mapping[str, Any], goals: set[str]) -> str:
    """The first place on the shortest road from here to any of ``goals`` ("" when none is reachable)."""
    here = _here(session)
    roads: dict[str, set[str]] = {}
    for route in _l(_world(session).get("routes")):
        a, b = _s(_d(route).get("from")), _s(_d(route).get("to"))
        roads.setdefault(a, set()).add(b)
        roads.setdefault(b, set()).add(a)
    seen, queue = {here}, deque([(here, "")])
    while queue:
        place, first = queue.popleft()
        if place in goals and place != here:
            return first
        for road in sorted(roads.get(place, ())):
            if road not in seen:
                seen.add(road)
                queue.append((road, first or road))
    return ""


def _wild(session: Mapping[str, Any], place_id: str) -> bool:
    from app.apps.rpg.rules.routines import is_wild

    return is_wild(_d(session.get("simulation_state")), place_id)


def _wild_places(session: Mapping[str, Any]) -> set[str]:
    """Where no one lives: where the world's creatures are met (encounters.md)."""
    return {_s(place) for place in _d(_world(session).get("locations")) if _wild(session, _s(place))}


def _name(session: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(_world(session).get("locations")).get(place_id)).get("name")) or place_id


def _food_offer(session: Mapping[str, Any], place_id: str) -> tuple[str, str]:
    """Food to buy at ``place_id`` and its seller: where the hero stands, the most calories for the coin among all
    who sell here (a provisions stall's rations among them, needs.md); elsewhere, a meal from someone there."""
    if place_id == _here(session):
        from app.apps.rpg.rules.economy.trade import offers_of, price_of, sellers_here

        simulation = _d(session.get("simulation_state"))
        best: tuple[float, str, str] | None = None
        for provider in sellers_here(simulation):
            for offer in offers_of(simulation, provider):
                kind = _s(offer.get("service_kind") or offer.get("kind"))
                added = [_d(row) for row in _l(_d(offer.get("effects")).get("items_added"))]
                food = kind in {"meal", "food", "drink_meal"} or (
                    kind == "staples" and bool(added) and bool(added[0].get("kcal")))  # a ration, a snack
                price = price_of(simulation, provider, offer)[0] if food else 0  # the market's price today
                if not food or price <= 0 or price > _purse(session):  # what the purse can't pay is not asked for
                    continue
                kcal = int(offer.get("kcal") or (added[0].get("kcal") if added else 0) or 800)
                if best is None or kcal / price > best[0]:
                    best = (kcal / price, _s(offer.get("label")), _s(provider.get("provider_name")))
        return (best[1], best[2]) if best is not None else ("", "")
    return _sells_food(session, place_id)


def _sells_food(session: Mapping[str, Any], place_id: str) -> tuple[str, str]:
    """A meal someone at ``place_id`` sells, whatever it costs, and who ("" and "" when nobody there does)."""
    world = _world(session)
    for provider_id, offers in sorted(_d(world.get("offers")).items()):
        person = _d(_d(world.get("npcs")).get(provider_id))
        if _s(person.get("location_id")) != place_id:
            continue
        for offer in _l(offers):
            if _s(_d(offer).get("service_kind") or _d(offer).get("kind")) in {"meal", "food", "drink_meal"}:
                return _s(_d(offer).get("label")), _s(person.get("name"))
    return "", ""


def _lodging(session: Mapping[str, Any], place_id: str) -> tuple[str, int, str]:
    """Someone at ``place_id`` who lets beds, today's price of the cheapest in copper, and its name (("", 0, "") when
    no one does)."""
    from app.apps.rpg.rules.economy.trade import price_of

    world = _world(session)
    for provider_id, offers in sorted(_d(world.get("offers")).items()):
        person = _d(_d(world.get("npcs")).get(provider_id))
        rooms = [_d(offer) for offer in _l(offers)
                 if _s(_d(offer).get("service_kind") or _d(offer).get("kind")) in {"lodging", "room"}]
        if _s(person.get("location_id")) == place_id and rooms:
            provider = {"provider_id": provider_id, **_d(_d(world.get("providers")).get(provider_id))}
            price, bed = min((price_of(_d(session.get("simulation_state")), provider, room)[0], _s(room.get("label")))
                             for room in rooms)
            return _s(person.get("name")), price, bed
    return "", 0, ""


def work_for_pay(session: Mapping[str, Any]) -> tuple[str, set[str]]:
    """A penniless hero's way to a meal: the line that takes today's paid work where they stand, or the places to go to
    for it, where people live and trade. ("", none) once the day's work is done, or by night."""
    from app.apps.rpg.rules.economy import livelihood
    from app.apps.rpg.rules.economy.market_trade import market_here
    from app.apps.rpg.session.turn.world_tick import clock_minute

    simulation = _d(session.get("simulation_state"))
    if livelihood.hours_left_today(simulation) <= 0:
        return "", set()
    if market_here(simulation):
        open_now = WORKS_FROM <= clock_minute(session) % 1_440 // 60 < WORKS_UNTIL
        return (WORK if open_now and livelihood.openings(simulation) else ""), set()
    return "", {_s(place) for place, row in _d(_world(session).get("locations")).items()
                if _s(land_of(_d(row)).get("settlement"))}


def unmet(simulation: Mapping[str, Any], way: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What the player goes after next for a quest's step: the first of the way's conditions that doesn't hold yet. {}
    when it wants goods the hero hasn't: they are asked for once they are here, and this player doesn't gather them, so
    asking about them again brings the step no further."""
    from app.apps.rpg.rules.quest.progress import _holds

    left = [_d(row) for row in way if not _holds(_d(row), simulation, [], {})]
    return {} if any(row.get("hold") for row in left) else next(iter(left), {})
