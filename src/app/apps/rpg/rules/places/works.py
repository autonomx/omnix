"""The places' day and the works on them (docs/rpg/design/building-and-places.md, sections 6.5 and 7): the works that
ended make a place whole, war and fire break others, and each week a settlement orders what is next to be mended. Pure;
the sums are ``rules/economy/works.py``'s and the coin moves in the economy's day.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, MutableMapping, Sequence
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book, places_book as B
from app.apps.rpg.foundation.state.changes import (
    BuildingClosed,
    BuildingGiven,
    BuildingOpened,
    BuildingRevised,
    PlaceConditionChanged,
    PurseChanged,
    StateChange,
)
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.places import causes, condition as C, serving
from app.apps.rpg.rules.places.authored import PUBLIC_WORKS, place_row, size_of
from app.apps.rpg.rules.places.grounds import councils, market_of
from app.apps.rpg.foundation.safe_values import whole as _number
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.authorities import occupier_of, sovereign_of
from app.apps.rpg.foundation.state.place_condition import (
    any_hurt, building_of, condition_of, conditions, out_of_use, place_name,
)

AT_ONCE = {"town": 2, "district": 2, "city": 3}  # the settlement's own mends open at a time; 1 anywhere smaller
_WALLS = re.compile(r"\b(walls?|gates?|gatehouse|palisade|ramparts?)\b", re.IGNORECASE)
_MARKET = re.compile(r"\bmarket\b", re.IGNORECASE)


class Task(NamedTuple):
    """Whose a repair is: the account that pays, whether the settlement does it as a bee, and the holder who adds."""
    payer: str
    bee: bool = False
    adds: str = ""


# -- what a place takes -----------------------------------------------------------------------------------------------
def station_at(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a craft's station stands in a building: its walls take more metal and less of everything."""
    from app.apps.rpg.rules.economy.crafting import STATION_KEEPERS, STATION_SERVICES
    from app.apps.rpg.rules.occupation import role_of

    world = C.world_of(simulation)
    people = _d(world.get("npcs"))
    for key, row in sorted(_d(world.get("providers")).items()):
        row = _d(row)
        if row.get("stands") is True or row.get("always_present") is True or not _inside(simulation, place_id, row):
            continue
        keeper = _s(row.get("npc_id")) or _s(row.get("provider_id")) or key
        told = f"{role_of(simulation, keeper) if keeper in people else ''} {_s(row.get('provider_name'))}"
        if any(set(_l(row.get("service_kinds"))) & STATION_SERVICES[station] or STATION_KEEPERS[station].search(told)
               for station in STATION_KEEPERS):
            return True
    return False


def _inside(simulation: Mapping[str, Any], place_id: str, provider: Mapping[str, Any]) -> bool:
    at = _s(provider.get("location_id"))
    return bool(at) and (at == place_id or building_of(simulation, at) == place_id)


class _Town:
    """What a settlement's queue is worked out from, read once."""

    def __init__(self, simulation: Mapping[str, Any], settlement: str) -> None:
        self.simulation, self.id = simulation, settlement
        self.kinds = serving.kinds_in(simulation, settlement) if settlement else {kind: [] for kind in serving.KINDS}

    def big(self, place_id: str) -> bool:
        return any(place_id in self.kinds[kind] for kind in (serving.COUNCIL, serving.WORSHIP, serving.LODGING))

    def last(self, place_id: str, kind: str) -> bool:
        """Whether a place would give what nowhere else in the settlement gives now."""
        return place_id in self.kinds[kind] and not any(
            place != place_id and not out_of_use(self.simulation, place) for place in self.kinds[kind])


def needs_at(simulation: Mapping[str, Any], place_id: str, condition: str, town: _Town | None = None
             ) -> tuple[str, W.Needs, int, int]:
    """What mending a place in ``condition`` takes: the kind of work, its needs, their scale and its crew."""
    town = town or _Town(simulation, settlement_at(simulation, place_id))
    big = town.big(place_id)
    return (W.REBUILD if condition == B.RUINED else W.REPAIR, W.WORKSHOP if station_at(simulation, place_id) else W.HOUSE,
            W.CONDITION_K[condition] * (2 if big else 1), W.CREW_BIG if big else W.CREW)


# -- whose it is (section 7) ------------------------------------------------------------------------------------------
def heros_place(simulation: Mapping[str, Any], place_id: str) -> str:
    """The holding by which a building is the hero's own, or ""."""
    from app.apps.rpg.rules.economy.property import holding_at

    return holding_at(simulation, place_id)[0]


def holder_at(simulation: Mapping[str, Any], place_id: str) -> str:
    """The first seller at a building who has an account in the book."""
    held = _d(market_trade.book_of(simulation).get(_book.HOLDERS))
    return next((key for key, row in sorted(_d(C.world_of(simulation).get("providers")).items())
                 if key in held and _inside(simulation, place_id, _d(row))), "")


def _public(simulation: Mapping[str, Any], place_id: str, town: _Town) -> bool:
    built = _d(_d(_d(C.world_of(simulation).get("locations")).get(place_id)).get("built"))
    if built:  # what was put up in play is what it was ordered as, whatever it is called
        return _s(built.get("kind")) in PUBLIC_WORKS
    name = place_name(simulation, place_id)
    return (place_id in town.kinds[serving.COUNCIL] or place_id in town.kinds[serving.WORSHIP]
            or bool(_WALLS.search(name) or _MARKET.search(name)) and not holder_at(simulation, place_id))


def task_of(simulation: Mapping[str, Any], place_id: str, *, town: _Town | None = None,
            governed: Iterable[str] | None = None) -> Task | None:
    """Whose task the repair of a place is; None for nobody's (one outside any settlement of the economy)."""
    if heros_place(simulation, place_id):
        return Task(_book.HERO)
    model = market_trade.model_of(simulation)
    town = town or _Town(simulation, settlement_at(simulation, place_id))
    market = market_of(model, town.id) if town.id else ""
    if not market:
        return None
    holder = holder_at(simulation, place_id)
    public = _public(simulation, place_id, town)
    if holder and not public and condition_of(simulation, place_id) == B.DAMAGED:
        return Task(holder)
    if not holder and not public:
        return Task(_book.households_of(market))
    if market not in (councils(simulation, model) if governed is None else governed) or _penniless(simulation, model, market):
        return Task(_book.households_of(market), bee=True)
    return Task(_book.treasury_of(market), adds="" if public else holder)


def _penniless(simulation: Mapping[str, Any], model: Mapping[str, Any], market: str) -> bool:
    """A council that takes no tax and has had nothing over its reserve lately: it could never pay for a repair."""
    return not _d(_d(model.get("settlements")).get(market)).get("tax_k") \
        and not _d(market_trade.book_of(simulation).get(_book.SURPLUS)).get(market)


def _nobodys(simulation: Mapping[str, Any], place_id: str, town: _Town) -> bool:
    """A ruin nobody needs: no service, no worker, no sleeper, nothing public."""
    from app.apps.rpg.rules import whose_place

    world = C.world_of(simulation)
    return (condition_of(simulation, place_id) == B.RUINED and not _public(simulation, place_id, town)
            and not any(place_id in places for places in town.kinds.values())
            and not any(_inside(simulation, place_id, _d(row)) for row in _d(world.get("providers")).values())
            and not whose_place.sleepers(world, place_id) and not whose_place.workers(world, place_id))


def missed(simulation: Mapping[str, Any], settlement: str, ruins: Sequence[str]) -> list[str]:
    """The ruins a settlement would have standing again: not what an author left a ruin, nor the hero's, nor an empty
    shell nobody rebuilds."""
    town = _Town(simulation, settlement) if ruins else None
    return [place for place in ruins if town and not place_row(simulation, place).get("no_repair")
            and not heros_place(simulation, place) and not _nobodys(simulation, place, town)]


# -- the week's queue -------------------------------------------------------------------------------------------------
def _kit_of(simulation: Mapping[str, Any], settlement: str) -> str:
    """The kit of whoever holds the town: its occupier, else its sovereign; "" for nobody."""
    from app.apps.rpg.rules import political_kits as kits
    from app.apps.rpg.foundation.state import politics_book as S

    who = occupier_of(simulation, settlement) or sovereign_of(simulation, settlement)
    return kits.kit_of(S.polity(simulation, who)).id if who else ""


def queue(simulation: Mapping[str, Any], settlement: str, hurt: Sequence[str], town: _Town) -> list[str]:
    """The places of a settlement to be mended and not begun, the first first: the last healer, the last lodging and
    the council house, then shops, services and what is public, then the rest. A warlord has the walls done first and
    nothing for the shrine; a civic council the lodging and the healer (section 11)."""
    book, kit = market_trade.book_of(simulation), _kit_of(simulation, settlement)
    rows = conditions(simulation)
    found = []
    for place in hurt:
        if (W.open_on(book, place, W.MENDS) or place_row(simulation, place).get("no_repair")
                or heros_place(simulation, place) or _nobodys(simulation, place, town)):
            continue
        shrine = place in town.kinds[serving.WORSHIP]
        if kit == "warlord" and shrine:
            continue
        served = place in town.kinds[serving.HEALING] or place in town.kinds[serving.LODGING]
        if (kit == "warlord" and _WALLS.search(place_name(simulation, place)) or kit == "civic" and served):
            first = -1
        elif (town.last(place, serving.HEALING) or town.last(place, serving.LODGING)
              or place in town.kinds[serving.COUNCIL]):
            first = 0
        else:
            first = 1 if served or holder_at(simulation, place) or _public(simulation, place, town) else 2
        found.append((first, _number(rows[place].get("since")), place))
    return [place for _, _, place in sorted(found)]


def _begun(simulation: Mapping[str, Any], settlement: str) -> int:
    return sum(1 for row in W.open_rows(market_trade.book_of(simulation)).values()
               if row.get("kind") in W.MENDS and _s(row.get("payer")) != _book.HERO and not row.get("outside")
               and _s(row.get("settlement")) == settlement)


def ordered(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The mends the settlements begin on ``day``, once a week."""
    if day % max(1, market_trade.week(simulation)) or not any_hurt(simulation):
        return []
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    if not model or not book:
        return []
    by_town: dict[str, list[str]] = {}
    for place in conditions(simulation):
        by_town.setdefault(settlement_at(simulation, place), []).append(place)
    governed = councils(simulation, model)
    number, changes = _number(book.get(_book.WORKS_OPENED)), []
    for settlement, hurt in sorted(by_town.items()):
        market = market_of(model, settlement) if settlement else ""
        if not market:
            continue
        free = AT_ONCE.get(size_of(C.world_of(simulation), settlement), 1) - _begun(simulation, market)
        if free <= 0:
            continue
        town = _Town(simulation, settlement)
        for place in queue(simulation, settlement, hurt, town)[:free]:
            task = task_of(simulation, place, town=town, governed=governed)
            if task is None:
                continue
            number += 1
            changes += _opened(simulation, model, book, place, task, f"{_book.WORK_PREFIX}{market}:{number}", market,
                               day, town)
    return changes


def _opened(simulation: Mapping[str, Any], model: Mapping[str, Any], book: Mapping[str, Any], place_id: str, task: Task,
            work_id: str, market: str, day: int, town: _Town) -> list[StateChange]:
    from app.apps.rpg.rules.economy.world import spare

    kind, needs, scale_k, crew = needs_at(simulation, place_id, condition_of(simulation, place_id), town)
    row = W.new_row(model, kind=kind, settlement=market, payer=task.payer, needs=needs, day=day, place_id=place_id,
                    scale_k=scale_k, crew=crew, bee=task.bee)
    changes: list[StateChange] = [BuildingOpened(work_id=work_id, row=row)]
    coin = min(max(0, spare(model, book, task.adds)), W.lacks(row)) if task.adds else 0
    if coin:
        changes.append(BuildingGiven(work_id=work_id, by=task.adds, coin=coin))
    return changes


# -- a work given up or grown between two of the economy's days (section 6.3) -----------------------------------------
def given_up(simulation: Mapping[str, Any], work_id: str, day: int) -> list[StateChange]:
    """An open work closed: what it didn't use is sold, and its payer has back what is left up to what they put in."""
    from app.apps.rpg.rules.economy.world import leftovers

    book = market_trade.book_of(simulation)
    row = W.open_rows(book).get(work_id)
    if not row:
        return []
    sold = leftovers(market_trade.model_of(simulation), book, work_id)
    paid, payer = _number(row.get("paid")), _s(row.get("payer"))
    back = min(paid, _number(row.get(_book.CASH)) + sum(coin for _, _, _, coin in sold))
    if payer != _book.HERO and not _book.part_of(book, payer):
        back = 0
    ended = W.short({**row, "state": W.ABANDONED, "closed": day, "paid": paid - back})
    changes: list[StateChange] = [BuildingClosed(
        work_id=work_id, row=ended, back=back,
        sold=tuple({"good": good, "holder": holder, "units": units, "coin": coin} for good, holder, units, coin in sold))]
    if payer == _book.HERO and back:
        changes.append(PurseChanged(delta_copper=back, reason="building", counterparty=work_id))
    return changes


def poorer(simulation: Mapping[str, Any], spent: Mapping[str, int]) -> Mapping[str, Any]:
    """The campaign with the coin these holders have already paid in the same go gone from their accounts, so that
    what a closed work sells is never paid for with it again."""
    if not any(spent.values()):
        return simulation
    book = market_trade.book_of(simulation)
    holders = {**_d(book.get(_book.HOLDERS))}
    for holder, coin in spent.items():
        if holder in holders:
            row = _d(holders[holder])
            holders[holder] = {**row, _book.CASH: max(0, _number(row.get(_book.CASH)) - coin)}
    return {**simulation, "world_economy": {**book, _book.HOLDERS: holders}}


def spent_in(closed: Iterable[Any], spent: MutableMapping[str, int]) -> None:
    """Counts into ``spent`` what each holder pays for the goods of these closed works."""
    for change in closed:
        if isinstance(change, BuildingClosed):
            for one in change.sold:
                spent[one["holder"]] = spent.get(one["holder"], 0) + one["coin"]


def answered(simulation: Mapping[str, Any], applied: Iterable[Any], day: int) -> tuple[list[StateChange], list[str]]:
    """What the open works make of places that have just changed, asked on the campaign the changes are in: one on a
    place that is whole again is given up, one on a place that got worse needs more."""
    changes: list[StateChange] = []
    lines: list[str] = []
    spent: dict[str, int] = {}  # by the holders who take the goods of the works that end here
    book = market_trade.book_of(simulation)
    if not book.get(_book.WORKS):
        return changes, lines
    for place in dict.fromkeys(change.place_id for change in applied if isinstance(change, PlaceConditionChanged)):
        work_id = W.open_on(book, place, W.MENDS)
        if not work_id:
            continue
        now = condition_of(simulation, place)
        row = W.open_rows(book)[work_id]
        if now not in W.CONDITION_K:
            ended = given_up(poorer(simulation, spent), work_id, day)
            spent_in(ended, spent)
            changes += ended
            back = sum(change.delta_copper for change in ended if isinstance(change, PurseChanged))
            lines += said(simulation, {**row, "state": W.ABANDONED}, back, hero_at=None)
            continue
        kind, needs, scale_k, _ = needs_at(simulation, place, now)
        grown = W.grown(row, needs, scale_k, day, kind=kind if kind == W.REBUILD else "")
        if grown["needs"] != row.get("needs") or grown["kind"] != row.get("kind"):
            changes.append(BuildingRevised(work_id=work_id, row=grown))
    return changes, lines


# -- the places' day (section 6.5) ------------------------------------------------------------------------------------
def places_day(simulation: Mapping[str, Any], day: int, *, hero_at: str | None = None
               ) -> tuple[list[StateChange], list[str]]:
    """What becomes of the world's buildings at the midnight ``day`` begins with, right after the economy's day: the
    works that ended, then war, sieges and fire, then what is ordered this week, and the word of it all."""
    from app.apps.rpg.rules.places import lying, public_works, rooms
    from app.apps.rpg.rules.places.midnight import put_up, take_down
    from app.apps.rpg.rules.word.world import places_word

    ended = {key: row for key, row in W.rows(market_trade.book_of(simulation)).items()
             if row.get("state") != W.OPEN and row.get("closed") == day}
    after, changes, lines = put_up(simulation, ended, day)
    after, gone, told = take_down(after, day, hero_at=hero_at)
    new_rooms, of_them = rooms.added(after, ended)
    changes, lines = [*changes, *gone, *new_rooms], [*lines, *told, *of_them]
    whole = []
    for key, row in ended.items():
        place = _s(row.get("place_id"))
        if row["state"] == W.DONE and row.get("kind") in W.MENDS and condition_of(after, place) in W.CONDITION_K:
            change = PlaceConditionChanged(place_id=place, condition=B.SOUND, cause="repair", day=day)
            changes.append(change)
            after = causes.with_condition(after, change)
            whole.append(place)
        back = _number(row.get(_book.CASH)) if _s(row.get("payer")) == _book.HERO else 0
        if back:
            changes.append(PurseChanged(delta_copper=back, reason="building", counterparty=key))
        if row["state"] == W.DONE or row.get("kind") not in W.MENDS or condition_of(simulation, place) in W.CONDITION_K:
            lines += said(simulation, row, back, hero_at=hero_at)  # one the place no longer needed was told of then
    for change in causes.damage(after, day, mended=whole):
        changes.append(change)
        after = causes.with_condition(after, change)
    changes += ordered(after, day)
    late, warnings = lying.ruins_day(after, day, sum(isinstance(change, BuildingOpened) for change in changes))
    changes, lines = [*changes, *late], [*lines, *warnings]
    changes += public_works.councils_choose(after, day, ahead=sum(isinstance(change, BuildingOpened) for change in changes))
    words, heard = places_word(after, changes, ended, day=day, hero_at=hero_at)
    return [*changes, *words], [*lines, *heard]


def said(simulation: Mapping[str, Any], row: Mapping[str, Any], back: int, *, hero_at: str | None) -> list[str]:
    """What the hero is told of a work that ended when it is theirs or they gave to it: where they are at the time,
    the town's own word tells of one that is done."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.routines import hero_location

    theirs = _book.HERO in (_s(row.get("payer")), _s(row.get("for")))
    if not theirs and not _number(_d(row.get("given")).get(_book.HERO)):
        return []
    here = hero_location(simulation) if hero_at is None else hero_at
    name = place_name(simulation, _s(row.get("place_id"))) or _s(row.get("what")) or "the building"
    town = settlement_at(simulation, _s(row.get("place_id"))) if row.get("place_id") else _s(row.get("settlement"))
    rest = f" {coins(back)} of what you put in comes back to you." if back else ""
    if row["state"] == W.DONE and row.get("kind") in (W.BUILD, W.CLEAR, W.EXTEND):  # told in midnight.py, rooms.py
        return [f"{coins(back)} of what you put into {name} comes back to you."] if back else []
    if row["state"] == W.DONE:
        near = bool(town) and bool(here) and settlement_at(simulation, here) == town
        raised = row.get("kind") == W.RAISE
        done = f"{name[:1].upper()}{name[1:]} is finished" if raised else f"The work on {name} is done"
        where = place_name(simulation, town) if raised and not near else ""
        return [f"{done}{f' in {where}' if where else ''}.{rest}"] if not near or back else []
    whole = row.get("kind") in W.MENDS and condition_of(simulation, _s(row.get("place_id"))) == B.SOUND
    return [f"There is no more work to do on {name}.{rest}" if whole else f"The work on {name} has been given up.{rest}"]


__all__ = ["AT_ONCE", "Task", "answered", "given_up", "heros_place", "holder_at", "missed", "needs_at", "ordered", "places_day",
           "poorer", "queue", "said", "spent_in", "station_at", "task_of"]
