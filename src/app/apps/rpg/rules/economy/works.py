"""A building work's account and its sums (docs/rpg/design/building-and-places.md, sections 6.2 to 6.4): what it needs,
what it still lacks, how long it may wait and who has it next. Pure, on one row of the book's ``works``.

``{kind, place_id, lot, settlement, payer, paid, given{who: worth}, for, task, outside, what, state, opened, closed,
cost, wage, needs{hands, goods{group: worth}}, base{group: {good: copper}}, stock{good: units}, brought{group: worth},
fetching{group: worth}, done, helped, worked, cash, rest, crew, bee, late_since, late_for, mark{day, lacks}}``: labour in hours,
goods as their worth in copper at the base price, ``wage`` in thousandths of a copper a day. The wage and the base
prices are the ones of the day it was opened, so what it was said to cost is the most it can.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.places_book import DAMAGED, RUINED, SHUT
from app.apps.rpg.rules.economy import figures as F, quotes
from app.apps.rpg.rules.economy.markets import GOODS_PREFIX, derived_good

REPAIR, REBUILD, BUILD, EXTEND, RAISE, CLEAR = "repair", "rebuild", "build", "extend", "raise", "clear"
MENDS = (REPAIR, REBUILD)
KINDS = (*MENDS, BUILD, EXTEND, RAISE, CLEAR)
OPEN, DONE, ABANDONED = "open", "done", "abandoned"
GROUPS = ("timber", "stone", "metal")
HOURS = F.WORK_DAY_HOURS
CEILING_K = 1250  # the most any good is paid for, its tax included, in thousandths of its base
FLOOR_K = 300  # of a good's target stock stays for the town
SHARE_K = 600  # of a day's surplus a holder or a council puts into works
SURPLUS_DAYS = 30  # the days a council's running surplus looks back over (10.2)
HOUSEHOLDS_K = 100  # of the households' account, at most, in one work
BEE_CREW = 2
CREW, CREW_BIG, CREW_PUBLIC = 4, 6, 10
CLEARING_DAYS = 15
SHORT_KEPT = 40  # finished works remembered; the hero's buildings and public works always
CONDITION_K = {DAMAGED: 200, SHUT: 500, RUINED: 900}  # a repair's part of what the building would take whole
COIN, SIEGE, WEATHER, FESTIVAL = "coin", "siege", "weather", "festival"


@dataclass(frozen=True)
class Needs:
    """What a building takes: days of labour, the materials' worth in days of wage, and its split (thousandths)."""
    hands: int
    materials: int
    split: tuple[int, int, int]


HOUSE = Needs(100, 100, (600, 350, 50))
WORKSHOP = Needs(60, 60, (450, 350, 200))
STALL = Needs(35, 35, (850, 50, 100))
CLEARING = Needs(CLEARING_DAYS, 0, (1000, 0, 0))


@dataclass(frozen=True)
class Grounds:
    """What the economy's day reads of places, fixed for the days it runs: ``seed`` and ``develop_k`` for the chance
    of a fire (hundredths of the normal one), the days no work is done and why, and the settlements with a council. For
    growth (10.5), when the last of the days ends a season: those a war or ruins cost people, and those with no room."""
    seed: int = 0
    develop_k: int = 0
    idle: Mapping[int, Mapping[str, str]] = field(default_factory=dict)
    councils: frozenset[str] = frozenset()
    losing: frozenset[str] = frozenset()
    full: frozenset[str] = frozenset()


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _up(value: int, by: int) -> int:
    return -(-value // by)


# -- the ledger -------------------------------------------------------------------------------------------------------
def rows(book: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: _d(row) for key, row in sorted(_d(book.get(_book.WORKS)).items(), key=lambda item: order(item[0]))}


def order(key: str) -> tuple[str, int]:
    """Works by settlement, then by number."""
    place, _, number = key.removeprefix(_book.WORK_PREFIX).rpartition(":")
    return place, int(number) if number.isdigit() else 0


def open_rows(book: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: row for key, row in rows(book).items() if row.get("state") == OPEN}


def open_on(book: Mapping[str, Any], place_id: str, kinds: tuple[str, ...] = KINDS) -> str:
    """The work open on a place, by its id; "" for none."""
    return next((key for key, row in open_rows(book).items()
                 if place_id and _s(row.get("place_id")) == place_id and row.get("kind") in kinds), "")


# -- what it needs ----------------------------------------------------------------------------------------------------
def needs_of(needs: Needs, wage_k: int, scale_k: int = F.K) -> dict[str, Any]:
    goods = {group: F.half_up(needs.materials * wage_k * share * scale_k, F.K ** 3)
             for group, share in zip(GROUPS, needs.split)}
    return {"hands": needs.hands * HOURS * scale_k // F.K, "goods": {group: worth for group, worth in goods.items() if worth}}


def base_of(model: Mapping[str, Any], settlement: str) -> dict[str, dict[str, int]]:
    """The base price of each group's goods here: the settlement's own, or the world's plain one where it has none."""
    accept = _d(_d(_d(model.get("settlements")).get(settlement)).get("accept"))
    return {group: {good: quotes.base(model, good) for good in sorted(map(_s, _l(accept.get(group))))}
            or {f"{GOODS_PREFIX}{group}": derived_good(group)["base"]} for group in GROUPS}


def wage_of(model: Mapping[str, Any], settlement: str) -> int:
    return max(1, _int(_d(_d(model.get("settlements")).get(settlement)).get("wage_k")))


def crew_of(model: Mapping[str, Any], settlement: str, crew: int) -> int:
    """How many days of labour a day may see here: in a hamlet no more than a tenth of its households."""
    place = _d(_d(model.get("settlements")).get(settlement))
    return max(1, min(crew, _int(place.get("households")) // 10)) if _s(place.get("size")) == "hamlet" else crew


def cost_of(needs: Mapping[str, Any], wage_k: int) -> int:
    """The most a work can cost: its hands, and the ceiling on its materials."""
    return _int(needs.get("hands")) * wage_k // (HOURS * F.K) + sum(
        CEILING_K * _int(worth) // F.K for worth in _d(needs.get("goods")).values())


def new_row(model: Mapping[str, Any], *, kind: str, settlement: str, payer: str, needs: Needs, day: int,
            place_id: str = "", scale_k: int = F.K, crew: int = CREW, owner: str = "", task: str = "", what: str = "",
            lot: int | None = None, outside: bool = False, bee: bool = False) -> dict[str, Any]:
    """A work just ordered, with nothing in its account yet."""
    wage = wage_of(model, settlement)
    wanted = needs_of(needs, wage, scale_k)
    row = {"kind": kind, "place_id": place_id, "settlement": settlement, "payer": payer, "paid": 0, "given": {},
           "for": owner, "task": task, "state": OPEN, "opened": day, "wage": wage, "needs": wanted,
           "base": base_of(model, settlement), "stock": {}, "brought": {}, "fetching": {}, "done": 0, "helped": 0,
           _book.CASH: 0, "rest": 0, "crew": crew_of(model, settlement, crew), "cost": cost_of(wanted, wage)}
    row |= {"what": what} if what else {}
    row |= {"lot": lot} if lot is not None else {}
    row |= {"outside": True} if outside else {}
    row |= {"bee": True} if bee else {}
    return {**row, "mark": {"day": day, "lacks": lacks(row)}}


def grown(row: Mapping[str, Any], needs: Needs, scale_k: int, day: int, *, kind: str = "", task: str | None = None
          ) -> dict[str, Any]:
    """The row with its needs worked out again for a place that got worse, at its own wage and base prices: they only
    ever grow, so nothing that was done or brought is lost."""
    wage, old = _int(row.get("wage")), _d(row.get("needs"))
    wanted = needs_of(needs, wage, scale_k)
    goods = {group: max(_int(_d(old.get("goods")).get(group)), _int(wanted["goods"].get(group))) for group in GROUPS}
    wanted = {"hands": max(_int(old.get("hands")), wanted["hands"]),
              "goods": {group: worth for group, worth in goods.items() if worth}}
    out = {**row, "needs": wanted, "cost": cost_of(wanted, wage), **({"kind": kind} if kind else {}),
           **({"task": task} if task is not None else {})}
    return {**out, "mark": {"day": day, "lacks": lacks(out)}}


def with_more(row: Mapping[str, Any], needs: Needs, day: int) -> dict[str, Any]:
    """The row with more to do in it: what ``needs`` takes, on top of what it needs already (a room ordered with a
    building)."""
    wage, old, more = _int(row.get("wage")), _d(row.get("needs")), needs_of(needs, _int(row.get("wage")))
    goods = {group: _int(_d(old.get("goods")).get(group)) + _int(more["goods"].get(group)) for group in GROUPS}
    wanted = {"hands": _int(old.get("hands")) + more["hands"], "goods": {group: worth for group, worth in goods.items() if worth}}
    out = {**row, "needs": wanted, "cost": cost_of(wanted, wage)}
    return {**out, "mark": {"day": day, "lacks": lacks(out)}}


# -- where it stands --------------------------------------------------------------------------------------------------
def hours_left(row: Mapping[str, Any]) -> int:
    return max(0, _int(_d(row.get("needs")).get("hands")) - _int(row.get("done")))


def missing(row: Mapping[str, Any], group: str) -> int:
    """What a group needs and hasn't at the site, whatever is being fetched."""
    return max(0, _int(_d(_d(row.get("needs")).get("goods")).get(group)) - _int(_d(row.get("brought")).get(group)))


def wanted(row: Mapping[str, Any], group: str) -> int:
    return max(0, missing(row, group) - _int(_d(row.get("fetching")).get(group)))


def finished(row: Mapping[str, Any]) -> bool:
    return not hours_left(row) and not any(missing(row, group) for group in GROUPS)


def wages_for(row: Mapping[str, Any], hours: int) -> tuple[int, int]:
    """The wages of ``hours`` and the part of a copper left over for the next payment."""
    return divmod(hours * _int(row.get("wage")) + _int(row.get("rest")), HOURS * F.K)


def hours_paid_by(row: Mapping[str, Any], coin: int) -> int:
    """The most hours ``coin`` pays."""
    return max(0, ((coin + 1) * HOURS * F.K - 1 - _int(row.get("rest"))) // max(1, _int(row.get("wage")))) if coin >= 0 else 0


def lacks(row: Mapping[str, Any]) -> int:
    """The coin a work still needs over what is in its account; none for a bee, which spends none."""
    if row.get("bee"):
        return 0
    coming = wages_for(row, hours_left(row))[0] + sum(CEILING_K * missing(row, group) // F.K for group in GROUPS)
    return max(0, coming - _int(row.get(_book.CASH)))


def allowed(row: Mapping[str, Any], ahead: int = 0) -> int:
    """The hours that may be put in by the materials at the site: the work never gets ahead of its share of them, but
    for ``ahead`` hours (the hero's)."""
    hands, goods = _int(_d(row.get("needs")).get("hands")), _d(_d(row.get("needs")).get("goods"))
    whole = sum(_int(worth) for worth in goods.values())
    here = sum(min(_int(worth), _int(_d(row.get("brought")).get(group))) for group, worth in goods.items())
    most = hands * here // whole if whole else hands
    return max(0, min(hands, most + ahead) - _int(row.get("done")))


def ahead_room(row: Mapping[str, Any]) -> int:
    """How far the hero alone may get ahead of the materials: a tenth of the work, or two days."""
    return max(_int(_d(row.get("needs")).get("hands")) // 10, 2 * HOURS)


def crew_hours(row: Mapping[str, Any]) -> int:
    crew = max(1, _int(row.get("crew")))
    return HOURS * (min(crew, BEE_CREW) if row.get("bee") else crew)


def progress_k(row: Mapping[str, Any]) -> int:
    """How far it is, in thousandths of its labour."""
    hands = _int(_d(row.get("needs")).get("hands"))
    return min(F.K, _int(row.get("done")) * F.K // hands) if hands else F.K


def given(row: Mapping[str, Any], who: str, worth: int) -> dict[str, Any]:
    """The row with ``worth`` more given by ``who``: a record for the deed, and no claim."""
    if worth <= 0:
        return dict(row)
    gifts = _d(row.get("given"))
    return {**row, "given": dict(sorted({**gifts, who: _int(gifts.get(who)) + worth}.items()))}


def marked(row: Mapping[str, Any], day: int) -> dict[str, Any]:
    """The row with its mark moved when what it lacks has fallen by a quarter of its cost since (a council's public
    work: a tenth), or to nothing."""
    mark, now = _d(row.get("mark")), lacks(row)
    step = _int(row.get("cost")) // (10 if row.get("kind") == RAISE and _treasury(row) else 4)
    if now == _int(mark.get("lacks")) or now and _int(mark.get("lacks")) - now < max(1, step):
        return dict(row)
    return {**row, "mark": {"day": day, "lacks": now}}


# -- a wait that is too long (section 6.4) ----------------------------------------------------------------------------
def _treasury(row: Mapping[str, Any]) -> bool:
    return _s(row.get("payer")).startswith(_book.TREASURY_PREFIX)


def _households(row: Mapping[str, Any]) -> bool:
    return _s(row.get("payer")).startswith(_book.HOUSEHOLDS_PREFIX)


BEE = "bee"
BEE_WAIT = 30  # days the households look for the coin to pay hands before they do it themselves


def wait_of(row: Mapping[str, Any], year: int) -> tuple[int, str]:
    """How many days a work may lack coin before somebody else takes it, and who: an account, ``bee`` or
    ``abandoned``; ``(0, "")`` when it may wait as long as it takes."""
    kind, payer = _s(row.get("kind")), _s(row.get("payer"))
    council = _book.treasury_of(_s(row.get("settlement")))
    if row.get("bee"):
        return 0, ""
    if payer == _book.HERO:
        if kind == RAISE:
            return 30, council
        if kind in MENDS and _s(row.get("for")) != _book.HERO:
            return (90, ABANDONED) if row.get("outside") else (30, _s(row.get("task")) or council)
        return 0, ""
    if _treasury(row):
        return (max(1, year // 2), ABANDONED) if kind == RAISE else (90, ABANDONED) if kind == CLEAR else (60, BEE)
    return (BEE_WAIT, BEE) if _households(row) else (60, council)


def overdue(row: Mapping[str, Any], day: int, year: int) -> str:
    """Who has the work next, now that it has waited too long; "" while it hasn't."""
    wait, then = wait_of(row, year)
    return then if then and lacks(row) and day - _int(_d(row.get("mark")).get("day")) > wait else ""


def passed_to(row: Mapping[str, Any], payer: str, day: int, *, bee: bool = False) -> dict[str, Any]:
    """The work with its account in somebody else's hands: what the last payer put in is a gift from now on. It stays
    a bee only in the households' own."""
    out = given(row, _s(row.get("payer")), _int(row.get("paid")))
    out = {**out, "payer": payer, "paid": 0}
    if not (bee or out.get("bee") and payer.startswith(_book.HOUSEHOLDS_PREFIX)):
        out.pop("bee", None)
    elif bee:
        out["bee"] = True
    return {**out, "mark": {"day": day, "lacks": lacks(out)}}


# -- when it ends (section 6.3) ---------------------------------------------------------------------------------------
_SHORT = ("kind", "place_id", "lot", "settlement", "for", "state", "closed", "opened", "payer", "given", "cost", "what",
          "task", "outside", "bee", "landed", "plan", "worked")


def left_over(row: Mapping[str, Any]) -> dict[str, int]:
    """The units at the site a work that was given up didn't use: all but its labour's share of them."""
    hands = _int(_d(row.get("needs")).get("hands"))
    return {good: units for good, had in sorted(_d(row.get("stock")).items())
            if (units := _int(had) * hours_left(row) // hands if hands else 0) > 0}


def short(row: Mapping[str, Any]) -> dict[str, Any]:
    """What is remembered of a work whose account is closed; what its payer paid is counted as given."""
    whole = given(row, _s(row.get("payer")), _int(row.get("paid")))
    return {key: whole[key] for key in _SHORT if key in whole}


def is_lasting(row: Mapping[str, Any]) -> bool:
    return row.get("state") == DONE and (row.get("kind") == RAISE or _s(row.get("for")) == _book.HERO)


def dropped(book: Mapping[str, Any], today: int) -> list[str]:
    """The finished works past the last forty, but for the hero's buildings, public works, any that still hold coin
    and those of today, which the places' day has yet to read. That of a clearing stays: what it takes down may stand
    for as long as something is in the way."""
    ended = [(key, row) for key, row in rows(book).items() if row.get("state") != OPEN and not is_lasting(row)
             and not (row.get("state") == DONE and row.get("kind") == CLEAR)
             and not _int(row.get(_book.CASH)) and _int(row.get("closed")) < today]
    ended.sort(key=lambda item: (_int(item[1].get("closed")), order(item[0])))
    return [key for key, _ in ended[:max(0, len(ended) - SHORT_KEPT)]]


__all__ = ["ABANDONED", "BEE", "BEE_CREW", "BUILD", "CEILING_K", "CLEAR", "CLEARING", "COIN", "CONDITION_K", "CREW",
           "CREW_BIG", "CREW_PUBLIC", "DONE", "EXTEND", "FESTIVAL", "FLOOR_K", "GROUPS", "Grounds", "HOURS", "HOUSE",
           "HOUSEHOLDS_K", "KINDS", "MENDS", "Needs", "OPEN", "RAISE", "REBUILD", "REPAIR", "SHARE_K", "SIEGE", "STALL",
           "WEATHER", "WORKSHOP", "ahead_room", "allowed", "base_of", "cost_of", "crew_hours", "crew_of", "dropped",
           "finished", "given", "grown", "hours_left", "hours_paid_by", "is_lasting", "lacks", "left_over", "marked",
           "missing", "needs_of", "new_row", "open_on", "open_rows", "order", "overdue", "passed_to", "progress_k",
           "rows", "short", "wage_of", "wages_for", "wait_of", "wanted", "with_more"]
