"""``rob``: two people set upon a caravan on a road through their own region (docs/rpg/design/undertakings.md,
section 5; Q-718). Pure.

It answers its leader's open ``short`` or ``owes``. The leader asks one other (greedy, and someone undertakings may
take for a lawless thing) to come; a caravan travelling a route through the settlement's region, not saved by the
hero, is the mark. Settled: two against its guards, **robbed** (``CaravanRobbed``: its purse to the leader's
household, its load lost as in a loss, its owner warier of the road) or **fended off**. The road keeps no watch, so
no case is opened (Q-735).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import CaravanRobbed, StateChange, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T
from app.apps.rpg.foundation.state.settlements import region_holding as region_of

KIND = "rob"
ANSWERS = ("short", "owes")
LAWLESS = True
GREEDY = 4  # the one asked to come along
ROBBED_IN = 55  # in a hundred, two against an unguarded caravan
GUARDED_LESS = 30  # less against one with guards


def weight(character: Any) -> int:
    return max(0, character.trait("greed") * 2 + character.trait("temper") - character.trait("caution") - 4)


def marks(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """Caravans travelling a route through the settlement's region, not saved by the hero, by id."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy.caravans import TRAVELLING, under_way
    from app.apps.rpg.rules.economy.markets import economy_of

    world = _d(_sections.world_model_of(simulation))
    region = region_of(world, settlement)
    if not region:
        return []
    routes = _d(economy_of(world).get("routes"))
    return [caravan_id for caravan_id, row in under_way(_d(_sections.world_economy_of(simulation))).items()
            if _s(row.get("state")) == TRAVELLING and row.get("spared") is not True
            and region in _l(_d(routes.get(_s(row.get("route")))).get("regions"))]


def _along(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[str]:
    from app.apps.rpg.rules.undertakings.people import residents, unasked

    never = unasked(simulation, lawless=True)
    return [one for one in residents(simulation).get(settlement) or () if one != npc_id and one not in never
            and T.character(simulation, one).trait("greed") >= GREEDY]


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """(caravan, [the one who comes along]) for each mark, with the first willing companion."""
    along = _along(simulation, npc_id, settlement)
    return [(caravan_id, along[:1]) for caravan_id in marks(simulation, settlement)] if along else []


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    caravan_id, people = trade
    if not people:
        return None
    steps = T.talks(simulation, [(npc_id, people[0], T.place_for(simulation, people[0], settlement))], settlement,
                    day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"caravan": caravan_id, "with": people[0]}, steps=steps)


raised = T.nothing
follows = T.follows


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.undertakings.troubles import troubles

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    caravan_id, leader = _s(aim.get("caravan")), T.leader(undertaking)
    book = _d(_sections.world_economy_of(simulation))
    row = _d(_d(book.get(_book.CARAVANS)).get(caravan_id))
    to = (market_trade.household_of_person(simulation, leader, "")
          or _book.households_of(_s(undertaking.get("settlement"))))  # their town's households, where nobody holds
    if _s(row.get("state")) != "travelling" or row.get("spared") is True or not _book.part_of(book, to):
        return T.ended(undertaking, today, "dropped", {"gone": caravan_id})  # it went by, or was saved
    chance = ROBBED_IN - (GUARDED_LESS if int(row.get("guards") or 0) > 0 else 0)
    if T.roll(simulation, "rob", _s(undertaking.get("id")), today) >= chance:
        return T.ended(undertaking, today, "failed", {"fended_off": True})
    taken = int(row.get(_book.CASH) or 0)
    out: list[StateChange] = [CaravanRobbed(caravan_id=caravan_id, to=to, day=today)]
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    if trouble and _s(trouble.get("state")) == "open" and taken and taken >= int(trouble.get("sum") or 0):
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid", day=today))
    return [*out, *T.ended(undertaking, today, "worked", {"robbed": caravan_id, "taken": taken})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "follows", "marks", "means", "raised", "settled", "weight"]
