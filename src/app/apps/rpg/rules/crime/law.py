"""Where a law applies, and what it knows of the hero (docs/rpg/design/crime-and-law.md, sections 3 and 8). Pure.

- **A watch law** is a watch row's group, ``faction:<group_id>``: every row with that group is one law, with arrests,
  cells, a hostile watch and bounties. A row with no group makes no law.
- **A customs-only law** is a faction with a customs law and no watch row: a record, standing and payment at its
  posts, coin only; never hostile, no jail, no bounty.
- **The legal status** is four properties, each its own (``LegalStatus``): ``warrant`` (clear or wanted), ``watch``
  (normal or hostile), ``bounty`` (inactive or active) and ``fine_due``.
- **Word travels** from the settlement where an offence was identified to the law's others after the route graph's
  days between them (at least 1; 3 where no route joins them). Nothing is stored per town.
"""
from __future__ import annotations

import heapq
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB

MINUTES_PER_DAY = 24 * 60
NO_ROUTE_DAYS = 3  # word between two towns of a law that no route joins
FACTION = "faction:"
STRICTNESS = ("lax", "normal", "strict")
SCALE = {"lax": 0.5, "normal": 1.0, "strict": 1.5}  # notice chances and fines (section 15)
LAW_SETTING_SCALE = {50: "lax", 100: "normal", 150: "strict"}  # the Law setting's amounts (settings.md)
CAP_MEALS = 200  # an offence's fine at most (section 5)
HOSTILE_BAND = -50  # standing at or below which the law's group is hostile (STANDING_BANDS)


def _int(value: Any) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def world_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world model as the law reads it: its watch rows as they hold today (politics.md, section 4: an
    occupier's rows in place of the authored ones, a suppressed law's rows left out; unchanged without politics)."""
    from app.apps.rpg.rules.politics.authority import world_with_watch

    return world_with_watch(simulation, _d(_sections.world_model_of(simulation)))


def state(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The ``law`` section (``access.law_of``)."""
    return _d(_sections.law_of(simulation))


def now(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules import routines

    return routines.clock(simulation)


def today(simulation: Mapping[str, Any]) -> int:
    return now(simulation) // MINUTES_PER_DAY


def meal(simulation: Mapping[str, Any]) -> int:
    """The world's meal, in coins: the law counts fines in meals."""
    from app.apps.rpg.rules.economy.pricing import staple_price

    return staple_price(world_of(simulation), "meal")


def settlement_of(world: Mapping[str, Any], place_id: str) -> str:
    from app.apps.rpg.rules.survival import land_of

    return _s(land_of(_d(_d(world.get("locations")).get(place_id))).get("settlement"))


def rows(world: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's watch rows that keep a place."""
    return [_d(row) for row in _l(world.get("watch")) if _s(_d(row).get("location_id"))]


def law_of_row(row: Mapping[str, Any]) -> str:
    group = _s(row.get("group_id"))
    return f"{FACTION}{group}" if group else ""


def group_of(law_id: str) -> str:
    return law_id.removeprefix(FACTION) if law_id.startswith(FACTION) else ""


def row_for(world: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """The watch row for a place: its own, else its settlement's; {} for none."""
    found = rows(world)
    settlement = settlement_of(world, place_id)
    return next((row for row in found if _s(row.get("location_id")) == place_id), None) or next(
        (row for row in found if settlement and _s(row.get("location_id")) == settlement), {})


def watch_laws(world: Mapping[str, Any]) -> list[str]:
    return sorted({law for law in (law_of_row(row) for row in rows(world)) if law})


def law_at(simulation: Mapping[str, Any], place_id: str = "") -> str:
    """The watch law over a place (the hero's by default), if it has a valid jail; "" for none (section 3)."""
    from app.apps.rpg.rules import routines

    world = world_of(simulation)
    law = law_of_row(row_for(world, place_id or routines.hero_location(simulation)))
    return law if law and jails(world, law) else ""


def customs_only(simulation: Mapping[str, Any], faction: str) -> bool:
    """Whether a customs faction keeps no watch: its law is customs-only (section 3)."""
    return bool(faction) and f"{FACTION}{faction}" not in watch_laws(world_of(simulation))


def guards(world: Mapping[str, Any], law_id: str) -> list[str]:
    """Every watch member of a law, in its rows' order."""
    out: list[str] = []
    for row in rows(world):
        if law_of_row(row) == law_id:
            out += [npc for npc in (_s(item) for item in _l(row.get("npc_ids"))) if npc and npc not in out]
    return out


def law_of_guard(world: Mapping[str, Any], npc_id: str) -> str:
    return next((law_of_row(row) for row in rows(world)
                 if law_of_row(row) and npc_id in {_s(item) for item in _l(row.get("npc_ids"))}), "")


def row_settlement(world: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    place = _s(row.get("location_id"))
    return settlement_of(world, place) or place


def stands_in(world: Mapping[str, Any], row: Mapping[str, Any], key: str) -> bool:
    """Whether the jail or the court that a watch's row names is one play counts (stealth-and-intrigue.md, 17)."""
    return bool(_valid_place(world, row, key))


def _valid_place(world: Mapping[str, Any], row: Mapping[str, Any], key: str) -> str:
    """A row's jail or court (``key``), when it names a place of the row's settlement (or the row's own place)."""
    named = _s(row.get(key))
    places = _d(world.get("locations"))
    if not named or named not in places:
        return ""
    if named == _s(row.get("location_id")) or settlement_of(world, named) == row_settlement(world, row):
        return named
    return ""


def _valid_jail(world: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    return _valid_place(world, row, "jail_id")


def courts(world: Mapping[str, Any], law_id: str) -> list[dict[str, Any]]:
    """The law's rows with a court to sit in (stealth-and-intrigue.md, section 13), by the court's place."""
    return sorted((row for row in rows(world) if law_of_row(row) == law_id and _valid_place(world, row, "court_id")),
                  key=lambda row: (_s(row.get("court_id")), _s(row.get("location_id"))))


def jails(world: Mapping[str, Any], law_id: str) -> list[str]:
    """The valid jails of a law, bytewise; a watch law with none has no law anywhere until it does (section 3)."""
    return sorted({jail for row in rows(world) if law_of_row(row) == law_id for jail in [_valid_jail(world, row)] if jail})


def holds_prisoners(world: Mapping[str, Any], place_id: str) -> bool:
    return any(place_id == jail for law in watch_laws(world) for jail in jails(world, law))


def _minutes(travel_time: Any) -> int:
    match = re.search(r"(\d+)\s*(minute|hour|day)", _s(travel_time).lower())
    if not match:
        return 60
    return max(1, int(match.group(1)) * {"minute": 1, "hour": 60, "day": MINUTES_PER_DAY}[match.group(2)])


def route_minutes(world: Mapping[str, Any], start: str, goal: str) -> int | None:
    """The shortest way from one place to another along the world's routes, in minutes; None when none joins them."""
    if start == goal:
        return 0
    edges: dict[str, list[tuple[int, str]]] = {}
    for row in _l(world.get("routes")):
        row = _d(row)
        one, other = _s(row.get("from")), _s(row.get("to"))
        if one and other and one != other:
            minutes = _minutes(row.get("travel_time"))
            edges.setdefault(one, []).append((minutes, other))
            edges.setdefault(other, []).append((minutes, one))
    best: dict[str, int] = {}
    queue = [(0, start)]
    while queue:
        minutes, here = heapq.heappop(queue)
        if here in best:
            continue
        best[here] = minutes
        if here == goal:
            return minutes
        for cost, nxt in sorted(edges.get(here, ())):
            if nxt not in best:
                heapq.heappush(queue, (minutes + cost, nxt))
    return None


def jail_for(world: Mapping[str, Any], law_id: str, place_id: str) -> tuple[str, int]:
    """Where the law takes the hero from ``place_id``: the place's row's own jail, else the nearest valid jail of the
    same law by the route graph (ties to the lower place id), and the escort's minutes; ("", 0) for none."""
    row = row_for(world, place_id)
    own = _valid_jail(world, row) if law_of_row(row) == law_id else ""
    if own:
        return own, route_minutes(world, place_id, own) or 0
    reachable = sorted((minutes, jail) for jail in jails(world, law_id)
                       for minutes in [route_minutes(world, place_id, jail)] if minutes is not None)
    if reachable:
        return reachable[0][1], reachable[0][0]
    every = jails(world, law_id)
    return (every[0], NO_ROUTE_DAYS * MINUTES_PER_DAY) if every else ("", 0)


def notice_for(simulation: Mapping[str, Any], law_id: str, place_id: str) -> dict[str, int]:
    """The law's notice of a case known at ``place_id`` (news-and-reputation.md, section 4): for each of the law's
    settlements and each place of the law in none, the days its word takes to get there, relative to whichever day a
    reader starts from; worked out once, when the case becomes known, by ``word.travel.arrival_days`` with the
    messengers (a place in none by ``days_to``, the path to that place; ``NO_ROUTE_DAYS`` where no open path joins
    them)."""
    from app.apps.rpg.rules.word.travel import arrival_days, days_to, unit

    world = world_of(simulation)
    if not place_id:
        return {}
    days = arrival_days(simulation, place_id, messengers=True)
    home = unit(world, place_id)
    out: dict[str, int] = {}
    for row in rows(world):
        if law_of_row(row) != law_id:
            continue
        target = unit(world, _s(row.get("location_id")))
        if target == home:
            out[target] = 0
        elif target in days:
            out[target] = days[target]
        else:  # a place of the law in no settlement: by the path to that place itself
            out[target] = days_to(simulation, place_id, target, messengers=True)
    return {key: out[key] for key in sorted(out)}


def notice_days(simulation: Mapping[str, Any], case: Mapping[str, Any], place_id: str) -> int:
    """The days after a reader's base day that a case's word is known at ``place_id``: 0 in the case's own
    settlement, its stored notice elsewhere (``NO_ROUTE_DAYS`` for a settlement the notice doesn't name, one the world
    gained later). A case stored before the notice was kept has it worked out now."""
    from app.apps.rpg.rules.word.travel import unit

    world = world_of(simulation)
    target, home = unit(world, place_id), unit(world, _s(case.get("place_id")))
    if target == home:
        return 0
    notice = _d(case.get("notice"))
    if not notice:
        from app.apps.rpg.rules.word.travel import days_to

        return days_to(simulation, _s(case.get("place_id")), place_id, messengers=True)
    value = notice.get(target)
    return value if isinstance(value, int) and not isinstance(value, bool) else NO_ROUTE_DAYS


def strictness(world: Mapping[str, Any], law_id: str) -> str:
    row = next((row for row in rows(world) if law_of_row(row) == law_id), {})
    value = _s(row.get("strictness"))
    return value if value in STRICTNESS else "normal"


def corrupt(world: Mapping[str, Any], law_id: str) -> bool:
    return any(law_of_row(row) == law_id and row.get("corrupt") is True for row in rows(world))


def scale(simulation: Mapping[str, Any], law_id: str) -> float:
    """The Law setting's step times the row's strictness (section 15)."""
    from app.apps.rpg.rules.settings import amount

    setting = LAW_SETTING_SCALE.get(amount(simulation, "law"), "normal")
    if not law_id:
        return SCALE[setting]
    world = world_of(simulation)
    level = strictness(world, law_id)
    from app.apps.rpg.rules.politics import state as _politics

    if _politics.policies(simulation):  # a crackdown steps its law up (politics.md, section 8)
        from app.apps.rpg.rules.politics.effective import watch_policy

        step = watch_policy(simulation, [_s(row.get("location_id")) for row in rows(world)
                                         if law_of_row(row) == law_id])["strictness"]
        index = STRICTNESS.index(level) + (1 if step == "up" else -1 if step == "down" else 0)
        level = STRICTNESS[max(0, min(len(STRICTNESS) - 1, index))]
    return SCALE[setting] * SCALE[level]


# -- what the law knows -----------------------------------------------------------------------------------------------


def cases(simulation: Mapping[str, Any], law_id: str) -> dict[str, dict[str, Any]]:
    return {key: _d(row) for key, row in _d(_d(state(simulation).get(LB.CASES)).get(law_id)).items()}


def open_offences(simulation: Mapping[str, Any], law_id: str, *, known_at: str = "") -> list[dict[str, Any]]:
    """The law's open identified offences, oldest first; with ``known_at``, those whose word has reached that place (the
    case's stored notice, news-and-reputation.md, section 4)."""
    day = today(simulation)
    out = [row for row in cases(simulation, law_id).values() if row.get("identified") and row.get("status") == LB.OPEN]
    if known_at:
        out = [row for row in out if day >= _int(_d(row.get("identified")).get("day"))
               + notice_days(simulation, row, known_at)]
    return sorted(out, key=lambda row: (_int(_d(row.get("identified")).get("day")), _s(row.get("incident_id"))))


def fine_due(offences: list[dict[str, Any]]) -> int:
    return sum(LB.fine_outstanding(row) for row in offences)


def bounty_record(simulation: Mapping[str, Any], law_id: str) -> dict[str, Any]:
    return _d(_d(state(simulation).get(LB.BOUNTIES)).get(law_id))


@dataclass(frozen=True)
class LegalStatus:
    warrant: str = "clear"  # clear | wanted | bailed (free until a hearing: stealth-and-intrigue.md, section 13)
    watch: str = "normal"  # normal | hostile
    bounty: str = "inactive"  # inactive | active
    fine_due: int = 0
    offences: tuple[dict[str, Any], ...] = ()


def on_bail(simulation: Mapping[str, Any], law_id: str) -> set[str]:
    """The offences a hero free on bail answers for at the law's hearing; empty without bail."""
    row = _d(_d(_sections.intrigue_of(simulation)).get("hearing"))
    return ({_s(one) for one in _l(row.get("incidents"))}
            if _s(row.get("law_id")) == law_id and _int(row.get("bail")) > 0 else set())


def legal_status(simulation: Mapping[str, Any], law_id: str, *, known_at: str = "") -> LegalStatus:
    """The hero's status under a law (section 8), from its open identified offences (those whose word has reached
    ``known_at``, when given), its bounty record and the standing with its group. A clear hero is never hostile."""
    if not law_id:
        return LegalStatus()
    offences = open_offences(simulation, law_id, known_at=known_at)
    if not offences:
        return LegalStatus(bounty="active" if bounty_record(simulation, law_id).get("status") == LB.OPEN else "inactive")
    bounty = "active" if bounty_record(simulation, law_id).get("status") == LB.OPEN else "inactive"
    bailed = on_bail(simulation, law_id)
    if bailed and all(_s(row.get("incident_id")) in bailed for row in offences):  # let be until the hearing
        return LegalStatus(warrant="bailed", bounty=bounty, fine_due=fine_due(offences), offences=tuple(offences))
    killing = any(_s(row.get("kind")) == "killing" for row in offences)
    escapes = sum(1 for row in offences if _s(row.get("kind")) == "escape")
    standing = _int(_d(_sections.group_standing_of(simulation)).get(group_of(law_id)))
    customs = customs_only(simulation, group_of(law_id))
    hostile = not customs and (killing or escapes >= 2 or standing <= HOSTILE_BAND)
    return LegalStatus(warrant="wanted", watch="hostile" if hostile else "normal", bounty=bounty,
                       fine_due=fine_due(offences), offences=tuple(offences))


def laws_known(simulation: Mapping[str, Any]) -> list[str]:
    """Every law the hero has a record under."""
    return sorted(_d(state(simulation).get(LB.CASES)))


__all__ = ["CAP_MEALS", "FACTION", "LegalStatus", "bounty_record", "cases", "corrupt", "courts", "customs_only", "fine_due",
           "group_of", "guards", "holds_prisoners", "jail_for", "jails", "law_at", "law_of_guard", "law_of_row",
           "laws_known", "legal_status", "meal", "now", "open_offences", "route_minutes", "row_for", "rows", "scale",
           "notice_days", "notice_for", "on_bail", "settlement_of", "state", "strictness", "today", "watch_laws", "world_of"]
