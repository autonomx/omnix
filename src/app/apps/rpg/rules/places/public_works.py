"""What a settlement raises for itself (docs/rpg/design/building-and-places.md, sections 10.1, 10.2 and 10.4): what each
kind takes, what a settlement lacks and has the size for, what a trouble is answered with, and what its treasury can
bear. Pure.

- **Once a season** a council opens one work (once a year on the slow setting, never when it is off). Under a polity it
  is a matter of its sittings (``politics/works_matter``); a settlement with a treasury and no polity decides by itself
  on a season's first day (``councils_choose``).
- **It can bear it** when a year of what its treasury has lately had over its reserve would pay, by the part a council
  puts into works, for a third of it (``W.SHARE_K``), and the treasury holds its reserve.
- **One at a time:** none beside an open one, and none where one was opened within the last year. A work the hero gives
  counts as one (``gifts.py``).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures, season_on
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import BuildingOpened, StateChange
from app.apps.rpg.rules.economy import figures as F, market_trade, works as W
from app.apps.rpg.rules.places import condition as C, grounds, standing as T
from app.apps.rpg.rules.places.authored import BRIDGE, DISTRICT, PUBLIC_WORKS, big_enough, roads_out, size_of

NOTHING = "nothing"
ANSWERS = {"scarcity": T.GRANARY, "crime": T.WATCH_HOUSE, "order": T.WATCH_HOUSE, "beasts": T.WALL,
           "security": T.WALL, "trade": T.MARKET_HALL}
LACKED = (T.MARKET_HALL, BRIDGE, T.SCHOOL, T.GRANARY, T.INFIRMARY)  # what a quiet council builds, the first it lacks
SPLITS = {T.GRANARY: (650, 300, 50), T.WALL: (200, 750, 50), T.WATCH_HOUSE: (500, 400, 100), BRIDGE: (500, 400, 100),
          T.MARKET_HALL: (600, 350, 50), T.SCHOOL: (550, 400, 50), T.INFIRMARY: (550, 400, 50)}
PALISADE = (900, 0, 100)
SLOW = 50  # the setting at which a council chooses once a year


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


# -- what it takes -------------------------------------------------------------------------------------------------
def needs(simulation: Mapping[str, Any], settlement: str, kind: str) -> W.Needs:
    row = PUBLIC_WORKS[kind]
    small = kind == T.WALL and size_of(C.world_of(simulation), settlement) == "village"
    return W.Needs(row.hands, row.materials, PALISADE if small else SPLITS[kind])


def cost(simulation: Mapping[str, Any], model: Mapping[str, Any], settlement: str, kind: str) -> int:
    wage = W.wage_of(model, settlement)
    return W.cost_of(W.needs_of(needs(simulation, settlement, kind), wage), wage)


def new_work(simulation: Mapping[str, Any], model: Mapping[str, Any], settlement: str, kind: str, *, payer: str,
             day: int, name: str = "", words: str = "", lot: int | None = None) -> dict[str, Any]:
    """The row of a public work just opened. ``plan`` says which it is, and survives its closing."""
    road = road_for(simulation, settlement) if kind == BRIDGE else ""
    row = W.new_row(model, kind=W.RAISE, settlement=settlement, payer=payer, needs=needs(simulation, settlement, kind),
                    day=day, crew=W.CREW_PUBLIC, what=name or f"the {T.name_of(simulation, kind)}", lot=lot)
    plan = {"building": kind, **{key: text for key, text in (("name", name), ("words", words), ("road", road)) if text}}
    return {**row, "plan": plan}


# -- what is lacked --------------------------------------------------------------------------------------------------
def road_for(simulation: Mapping[str, Any], settlement: str) -> str:
    """The road out of a settlement a bridge would do the most for: the longest nobody has mended, "" for none."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of
    from app.apps.rpg.rules.ways import minutes_of

    world = C.world_of(simulation)
    free = set(roads_out(world, settlement)) - T.eased_roads(simulation, day=_FAR) - _roads_open(simulation)
    routes = {route_id_of(row): row for row in map(_d, _l(world.get("routes")))}
    return min(free, key=lambda road: (-minutes_of(routes[road]), road), default="")


_FAR = 1 << 40  # a day after every work's: one finished today is mended for whoever chooses the next


def _roads_open(simulation: Mapping[str, Any]) -> set[str]:
    return {_s(_d(row.get("plan")).get("road")) for row in _open(simulation).values()} - {""}


def _open(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {key: row for key, row in W.open_rows(market_trade.book_of(simulation)).items() if row.get("kind") == W.RAISE}


def under_way(simulation: Mapping[str, Any], settlement: str) -> str:
    """The public work open in a settlement, by id, "" for none."""
    return next((key for key, row in _open(simulation).items() if _s(row.get("settlement")) == settlement), "")


def can_have(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """The kinds a settlement has the size for and hasn't got: one ruined is repaired, not raised again."""
    size = size_of(C.world_of(simulation), settlement)
    had = {work.kind for work in T.all_here(simulation, settlement, _FAR)}
    return [kind for kind in PUBLIC_WORKS if big_enough(size, kind) and kind not in had
            and (kind != BRIDGE or road_for(simulation, settlement))]


def answer(simulation: Mapping[str, Any], settlement: str, issue: str) -> tuple[str, str]:
    """What a settlement would raise about an issue, and the issue it answers: ("granary", "scarcity"); an issue no work
    answers, or one whose work it has or is too small for, is read as nothing pressing: ("school", "")."""
    kinds = can_have(simulation, settlement)
    wanted = ANSWERS.get(issue, "")
    if wanted == T.MARKET_HALL and not big_enough(size_of(C.world_of(simulation), settlement), wanted):
        wanted = BRIDGE
    if wanted in kinds:
        return wanted, issue
    return next((kind for kind in LACKED if kind in kinds), ""), ""


# -- whether it is time, and whether it can be borne -----------------------------------------------------------------
def develop_k(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, "settlements_develop")


def season_start(model: Mapping[str, Any], day: int) -> int:
    """The first day of the season ``day`` is in; never before day 0."""
    at, season = max(0, day), season_on(max(0, day), model)
    while at > 0 and season_on(at - 1, model) == season:
        at -= 1
    return at


def since(simulation: Mapping[str, Any], model: Mapping[str, Any], day: int) -> int:
    """The day from which a choice counts as this season's (this year's, when the setting is slow)."""
    if develop_k(simulation) <= SLOW:
        return day - calendar_figures(model)["days_per_year"] + 1
    return season_start(model, day)


def had_lately(simulation: Mapping[str, Any], model: Mapping[str, Any], settlement: str, day: int) -> bool:
    """Whether a public work is open there, or one was opened within the last year."""
    first = day - calendar_figures(model)["days_per_year"]
    return any(row.get("kind") == W.RAISE and _s(row.get("settlement")) == settlement
               and (row.get("state") == W.OPEN or _int(row.get("opened")) > first)
               for row in map(_d, _d(market_trade.book_of(simulation).get(_book.WORKS)).values()))


def reserve_of(model: Mapping[str, Any], settlement: str) -> int:
    place = _d(_d(model.get("settlements")).get(settlement))
    return F.half_up(F.TREASURY_RESERVE_DAYS * _int(place.get("guards")) * _int(place.get("wage_k")), F.K)


def bears(simulation: Mapping[str, Any], model: Mapping[str, Any], settlement: str, kind: str) -> bool:
    """Whether a settlement's treasury can bear the work: a third of it within a year, and its reserve kept."""
    book = market_trade.book_of(simulation)
    if settlement not in grounds.councils(simulation, model):
        return False
    if (_book.cash_of(book, _book.treasury_of(settlement)) or 0) < reserve_of(model, settlement):
        return False
    year = calendar_figures(model)["days_per_year"]
    over = _int(_d(book.get(_book.SURPLUS)).get(settlement)) * year // W.SURPLUS_DAYS * W.SHARE_K // F.K
    return over * 3 >= cost(simulation, model, settlement, kind)


def pick(simulation: Mapping[str, Any], model: Mapping[str, Any], settlements: Sequence[str], issue: str, day: int
         ) -> tuple[str, str, str]:
    """(settlement, kind, the issue it answers) of the work to choose among ``settlements``: where the issue presses
    most, then the most households, then by id; ("", "", "") when none can have one now."""
    from app.apps.rpg.rules.politics.issues import settlement_signals

    found = []
    for settlement in settlements:
        if had_lately(simulation, model, settlement, day):
            continue
        kind, asked_for = answer(simulation, settlement, issue)
        if kind and bears(simulation, model, settlement, kind):
            place = _d(_d(model.get("settlements")).get(settlement))
            pressing = settlement_signals(simulation, settlement, day).get(issue, 0)
            found.append((-pressing, -_int(place.get("households")), settlement, kind, asked_for))
    return min(found)[2:] if found else ("", "", "")


# -- opened ----------------------------------------------------------------------------------------------------------
def opened(simulation: Mapping[str, Any], settlement: str, kind: str, day: int, *, ahead: int = 0) -> BuildingOpened:
    """A council's work, opened; ``ahead`` others are opened before it and not in ``simulation`` yet."""
    model = market_trade.model_of(simulation)
    number = _int(market_trade.book_of(simulation).get(_book.WORKS_OPENED)) + 1 + ahead
    return BuildingOpened(work_id=f"{_book.WORK_PREFIX}{settlement}:{number}",
                          row=new_work(simulation, model, settlement, kind, payer=_book.treasury_of(settlement), day=day))


def councils_choose(simulation: Mapping[str, Any], day: int, *, ahead: int = 0) -> list[StateChange]:
    """What the settlements with a treasury and no polity open on a season's first day (a year's, when slow)."""
    from app.apps.rpg.rules.politics import state as S
    from app.apps.rpg.rules.politics.authority import sovereign_of
    from app.apps.rpg.rules.politics.issues import MATTER_AT, settlement_signals

    amount = develop_k(simulation)
    model = market_trade.model_of(simulation) if amount > 0 and market_trade.active(simulation) else {}
    if not model or not _first_day(model, day, yearly=amount <= SLOW):
        return []
    changes: list[StateChange] = []
    for settlement in sorted(grounds.councils(simulation, model)):
        if S.polity(simulation, sovereign_of(simulation, settlement)):
            continue
        signals = settlement_signals(simulation, settlement, day)
        issue = max(sorted(signals), key=lambda key: signals[key], default="")
        _, kind, _ = pick(simulation, model, [settlement],
                          issue if signals.get(issue, 0) >= MATTER_AT else NOTHING, day)
        if kind:
            changes.append(opened(simulation, settlement, kind, day, ahead=ahead + len(changes)))
    return changes


def _first_day(model: Mapping[str, Any], day: int, *, yearly: bool) -> bool:
    if day <= 0:
        return False
    if yearly:
        figures = calendar_figures(model)
        return (day + figures["opening_day"] - 1) % figures["days_per_year"] == 0
    return season_on(day, model) != season_on(day - 1, model)


__all__ = ["ANSWERS", "DISTRICT", "NOTHING", "answer", "bears", "can_have", "cost", "councils_choose", "develop_k",
           "had_lately", "needs", "new_work", "opened", "pick", "reserve_of", "road_for", "season_start", "since",
           "under_way"]
