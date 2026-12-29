"""Meetings: who sees whom beyond their day (docs/rpg/design/social-life.md, section 4). Pure.

**Once a day, at its turn-over, each active settlement gets its meetings for that day** (``plan``): one for every
``ADULTS_EACH`` named adults there, 1 to ``SETTLEMENT_MOST``; a settlement the hero isn't in gets at most one, and the
world ``WORLD_MOST``. Only today's are kept (``social.today``), with who met the day before, so nobody meets two days
running.

| Reason | Who | Where |
|---|---|---|
| ``drink``, ``meal`` | friendly or closer, or workmates | a place that serves, open, with somebody serving |
| ``call`` | kin, neighbours, friends | the other's home if it is a place, else where they work |
| ``errand`` | anyone, with someone who sells, makes or heals | that person's workplace, in its hours |
| ``company`` | two to four who know each other | a public place, open |

The hour is one both have free (work, sleep, a service and an undertaking's hours taken out), the evening first; only
an errand may be in the visitor's working hours, and whoever is visited at their work needn't be free. The place is
within the meeting's reach of both homes (``meeting_places.in_reach``) and open at the hour (``open_for``, which keeps
everyone indoors in bad weather). People at odds (-2) never choose each other. Anyone with the hero, protected for a
scene, a child, held, hiding or moved by the story isn't chosen.

``held_at`` is what ``routines.whereabouts`` reads: a meeting holds its people from its start to its end, below an
undertaking's step and a creed's service, above the day.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.foundation.state.changes import MeetingsPlanned, StateChange
from app.apps.rpg.rules import consequences, routines
from app.apps.rpg.rules.acquaintance import NAME
from app.apps.rpg.rules.belief import days as _days
from app.apps.rpg.rules.crime import others
from app.apps.rpg.rules.health.healers import is_healer
from app.apps.rpg.rules.health.sick import laid_up
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.meeting_places import point, public_places
from app.apps.rpg.rules.occupation import awake_at, workmates
from app.apps.rpg.rules.settings import social
from app.apps.rpg.rules.social import ties
from app.apps.rpg.foundation.state.reads import seed_of as _seed
from app.apps.rpg.rules.undertakings.choose import hero_settlement
from app.apps.rpg.rules.undertakings.steps import taken_hours

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest

DAY = 1440
ADULTS_EACH = 5
SETTLEMENT_MOST = 6
AWAY_MOST = 1
WORLD_MOST = 20
LONG = {"drink": 90, "meal": 60, "call": 60, "errand": 30, "company": 60}  # minutes
REASONS = ("drink", "meal", "call", "errand", "company")
WEIGHTS = (30, 15, 25, 15, 15)
EVENING = (18, 19, 20, 17, 21)  # the hours tried first, in this order
COMPANY_MOST = 4
AT_ODDS = -2
ROBBED_DAYS = 1  # kin and friends call on someone robbed the day it is found, and the day after
SEEN = {"drink": "having a drink", "meal": "sharing a meal", "call": "calling on someone",
        "errand": "seeing to something", "company": "out and about"}  # the last two are an undertaking's words too


@dataclass(frozen=True)
class Meeting:
    location_id: str
    activity: str
    meeting_id: str


def today(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.social_of(simulation)).get(B.TODAY))


def planned(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(today(simulation).get("meetings"))]


def keeping_away(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(today(simulation).get("away"))]


def held_at(simulation: Mapping[str, Any], minute: int) -> dict[str, Meeting]:
    """Who a meeting holds at ``minute``, and where; then who keeps out of someone's way, and where they went."""
    found: dict[str, Meeting] = {}
    for row in [*planned(simulation), *keeping_away(simulation)]:
        if int(row.get("from") or 0) <= minute < int(row.get("to") or 0):
            for npc in _l(row.get("who")):
                found.setdefault(_s(npc), Meeting(_s(row.get("at")), _s(row.get("seen")), _s(row.get("id"))))
    return found


def unavailable(simulation: Mapping[str, Any], day: int) -> set[str]:
    """Who isn't chosen: with the hero, protected for a scene, a child, held, hiding, moved by the story or laid up."""
    from app.apps.rpg.rules.direction import protected

    return (laid_up(simulation, day) | set(routines.with_hero(simulation)) | set(protected(simulation, offers=False)) | K.minors(simulation)
            | set(others.held_now(simulation, day)) | set(others.sought_now(simulation))
            | set(captives.rows(simulation)) | {captives.led(simulation)}
            | set(consequences.moved_people(simulation)) | set(routines.beat_moves(simulation)))


def _home_point(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> str:
    return point(simulation, ties._home(simulation, npc_id) or "", settlement)


def _busy_hours(simulation: Mapping[str, Any], npc_id: str, day: int) -> set[int]:
    """Hours an undertaking's step or a creed's service holds them."""
    hours = set(taken_hours(simulation, npc_id, day))
    for hour in range(24):
        services = _days.services_now(simulation, day * DAY + hour * 60 + 30)
        if services and _days.at_service(simulation, npc_id, services):
            hours.add(hour)
    return hours


def _free(simulation: Mapping[str, Any], npc_id: str, day: int) -> list[int]:
    from app.apps.rpg.rules.occupation import free_hours

    busy = _busy_hours(simulation, npc_id, day)
    return [hour for hour in free_hours(simulation, npc_id) if hour not in busy]


def _hour(simulation: Mapping[str, Any], people: Sequence[str], day: int, rng: Any, *, visited: str = "",
          errand: bool = False) -> int | None:
    """An hour all of ``people`` have free (the visited one, at their work, needn't be), the evening first."""
    from app.apps.rpg.rules.occupation import work_of

    pools = []
    for npc in people:
        if npc == visited:
            continue
        free = set(_free(simulation, npc, day))
        if errand:  # an errand may be in the visitor's own working hours, when it belongs to their work
            work = work_of(simulation, npc)
            free |= {hour for hour in range(8, 18) if work and work.covers(hour + 0.5)
                     and awake_at(simulation, npc, hour + 0.5)} - _busy_hours(simulation, npc, day)
        pools.append(free)
    shared = set.intersection(*pools) if pools else set()
    if visited:
        shared -= _busy_hours(simulation, visited, day)
    for hour in EVENING:
        if hour in shared:
            return hour
    rest = sorted(shared)
    return rest[rng.randrange(len(rest))] if rest else None


def _workplace(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.occupation import workplace_of

    return workplace_of(simulation, npc_id)


def _serves(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Someone others come to: a seller, a maker or a healer at a place of their own work."""
    from app.apps.rpg.rules.occupation import trades_from

    world = _d(_sections.world_model_of(simulation))
    return bool(trades_from(world, npc_id) or is_healer(simulation, npc_id)) and bool(_workplace(simulation, npc_id))


def _places(simulation: Mapping[str, Any], settlement: str, *, serving: bool) -> list[str]:
    from app.apps.rpg.rules.meeting_places import serves_guests as serves

    locations = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    return [place for place in public_places(simulation, settlement)
            if not serving or serves(_d(locations.get(place)))]


def _place_for(simulation: Mapping[str, Any], reason: str, people: Sequence[str], other: str, settlement: str,
               minute: int, rng: Any) -> str:
    from app.apps.rpg.rules.meeting_places import in_reach, open_for

    homes = [_home_point(simulation, npc, settlement) for npc in people]
    if reason == "call":
        options = [place for place in (ties._home(simulation, other), _workplace(simulation, other)) if place]
    elif reason == "errand":
        options = [_workplace(simulation, other)]
    else:
        options = _places(simulation, settlement, serving=reason in ("drink", "meal"))
        options = [options[(index + rng.randrange(len(options))) % len(options)] for index in range(len(options))] \
            if options else []
    for place in options:
        if place and open_for(simulation, place, minute) and in_reach(simulation, place, [home for home in homes
                                                                                         if home]):
            return place
    return ""


def _fond(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    return ties.warmth(simulation, one, other) >= 1 and ties.warmth(simulation, other, one) >= 0


def _at_odds(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    return min(ties.warmth(simulation, one, other), ties.warmth(simulation, other, one)) <= AT_ODDS


def _whom(simulation: Mapping[str, Any], reason: str, one: str, pool: Sequence[str], towns: Nearest | None = None
          ) -> list[str]:
    """Those ``one`` would meet for ``reason``, from ``pool``."""
    from app.apps.rpg.rules.acquaintance import knows

    kin = set(K.close_kin(simulation, one)) if reason == "call" else set()
    mates = set(workmates(simulation, one)) if reason in ("drink", "meal") else set()
    mine = _workplace(simulation, one) if reason == "errand" else ""
    out = []
    for other in pool:
        if other == one or _at_odds(simulation, one, other):
            continue
        if reason in ("drink", "meal") and (_fond(simulation, one, other) or other in mates):
            out.append(other)
        elif reason == "call" and (other in kin or _fond(simulation, one, other)
                                   or "neighbour" in ties.how(simulation, one, other, towns)):
            out.append(other)
        elif reason == "errand" and _serves(simulation, other) and _workplace(simulation, other) != mine:
            out.append(other)
        elif reason == "company" and knows(simulation, one, other, towns=towns) == NAME:
            out.append(other)
    return out


def _one(simulation: Mapping[str, Any], day: int, settlement: str, people: list[str], taken: set[str], rng: Any,
         index: int, towns: Nearest | None) -> dict[str, Any] | None:
    free = [npc for npc in people if npc not in taken]
    if len(free) < 2:
        return None
    first = free[rng.randrange(len(free))]
    reasons = list(REASONS)
    order = sorted(reasons, key=lambda reason: rng.random() ** (1 / WEIGHTS[reasons.index(reason)]), reverse=True)
    for reason in order:
        pool = [npc for npc in free if npc != first] if reason != "errand" else [
            npc for npc in people if npc != first]  # someone at their work may see others the same day
        others = _whom(simulation, reason, first, pool, towns)
        if not others:
            continue
        other = others[rng.randrange(len(others))]
        group = [first, other]
        if reason == "company":
            group += [npc for npc in others if npc not in group][:rng.randrange(COMPANY_MOST - 1)]
        visited = other if reason in ("call", "errand") else ""
        hour = _hour(simulation, group, day, rng, visited=visited, errand=reason == "errand")
        if hour is None:
            continue
        minute = day * DAY + hour * 60
        place = _place_for(simulation, reason, group, other, settlement, minute + 1, rng)
        if not place:
            continue
        return {"id": f"meet:{day}:{settlement}:{index}", "reason": reason, "who": sorted(group), "at": place,
                "from": minute, "to": minute + LONG[reason], "seen": SEEN[reason], "visited": visited}
    return None


def robbed(simulation: Mapping[str, Any], people: Sequence[str], day: int) -> list[str]:
    """Who found a wrong done them by an act (a theft, a spoiling) since yesterday: they are called on first."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    return [npc for npc in people if any(
        _s(row.get("kind")) == "wronged" and _s(_d(row.get("cause")).get("from")) == "act"
        and day - int(row.get("since") or 0) <= ROBBED_DAYS for row in open_of(simulation, npc))]


def _call_on(simulation: Mapping[str, Any], day: int, settlement: str, victim: str, people: list[str], taken: set[str],
             rng: Any, index: int, towns: Nearest | None) -> dict[str, Any] | None:
    """Kin, a friend or a neighbour calling on someone just robbed (section 4), at their home or work."""
    if victim in taken:
        return None
    callers = _whom(simulation, "call", victim, [npc for npc in people if npc not in taken and npc != victim], towns)
    if not callers:
        return None
    caller = callers[rng.randrange(len(callers))]
    hour = _hour(simulation, [caller, victim], day, rng, visited=victim)
    if hour is None:
        return None
    minute = day * DAY + hour * 60
    place = _place_for(simulation, "call", [caller, victim], victim, settlement, minute + 1, rng)
    if not place:
        return None
    return {"id": f"meet:{day}:{settlement}:{index}", "reason": "call", "who": sorted([caller, victim]), "at": place,
            "from": minute, "to": minute + LONG["call"], "seen": SEEN["call"], "visited": victim}


def _at(steps: Sequence[Any], place: str, hour: int) -> bool:
    return any(_s(_d(step).get("location_id")) == place and int(_d(step).get("from_hour") or 0) <= hour
               < int(_d(step).get("to_hour") or 24) for step in steps)


def keep_away(simulation: Mapping[str, Any], day: int, out_of_it: set[str], towns: Nearest | None = None
              ) -> list[dict[str, Any]]:
    """People at odds kept apart (section 4): when the day brings both to one place in the free hours of the one who
    likes the other less, and that one has another place of their own day open then, they go there for those hours.
    Settled once, from the two's daily rounds; never from someone's work, home, a service or an undertaking (free hours
    only, and not their home); one person's keeping away never sets off another's."""
    from app.apps.rpg.rules.meeting_places import open_for
    from app.apps.rpg.rules.occupation import free_hours

    from app.apps.rpg.rules.undertakings.choose import active
    from app.apps.rpg.rules.undertakings.people import residents

    rounds = routines.days_of(simulation)
    here, lively = hero_settlement(simulation), set(active(simulation))
    rank = {npc: (settlement != here, settlement) for settlement, people in residents(simulation, towns).items()
            if settlement in lively for npc in people}  # active settlements only, the hero's first
    out: list[dict[str, Any]] = []
    keeping: set[str] = set()
    pairs = [name.partition("|")[::2] for name in ties.rows(simulation)]
    for one, other in sorted((pair for pair in pairs if pair[0] in rank or pair[1] in rank),
                             key=lambda pair: (min(rank.get(pair[0], (True, "~")), rank.get(pair[1], (True, "~"))),
                                               pair)):
        if not one or not other or not _at_odds(simulation, one, other):
            continue
        lesser = min((one, other), key=lambda npc: (ties.warmth(simulation, npc, other if npc == one else one), npc))
        them = other if lesser == one else one
        if lesser not in rank or {lesser, them} & (keeping | out_of_it):
            continue
        free = set(free_hours(simulation, lesser)) - _busy_hours(simulation, lesser, day)
        mine, theirs, home = rounds.get(lesser) or [], rounds.get(them) or [], ties._home(simulation, lesser)
        shared = next(((hour, _s(_d(step).get("location_id"))) for step in mine
                       for hour in range(int(_d(step).get("from_hour") or 0), int(_d(step).get("to_hour") or 24))
                       if hour in free and _s(_d(step).get("location_id")) not in ("", home, routines.HOME)
                       and _at(theirs, _s(_d(step).get("location_id")), hour)), None)
        if shared is None:
            continue
        hour, place = shared
        elsewhere = next(((_s(_d(step).get("location_id")), _s(_d(step).get("activity"))) for step in mine
                          if _s(_d(step).get("location_id")) not in ("", place, routines.HOME)
                          and open_for(simulation, _s(_d(step).get("location_id")), day * DAY + hour * 60 + 1)), None)
        if elsewhere is None:
            continue
        end = hour
        while end + 1 < 24 and end + 1 in free and _at(mine, place, end + 1) and _at(theirs, place, end + 1):
            end += 1
        out.append({"id": f"away:{day}:{lesser}", "who": [lesser], "at": elsewhere[0], "from": day * DAY + hour * 60,
                    "to": day * DAY + (end + 1) * 60, "seen": elsewhere[1] or "going about their day"})
        keeping.add(lesser)
        if len(out) >= B.AWAY_MOST:
            break
    return out


def adults(simulation: Mapping[str, Any], settlement: str, people: Sequence[str]) -> list[str]:
    minors = K.minors(simulation)
    return [npc for npc in people if npc not in minors]


def plan(simulation: Mapping[str, Any], day: int, towns: Nearest | None = None) -> list[StateChange]:
    """Today's meetings, a settlement at a time (active settlements only, the hero's first)."""
    from app.apps.rpg.rules.undertakings.choose import active
    from app.apps.rpg.rules.undertakings.people import residents

    if not social(simulation):
        return []
    yesterday = {_s(npc) for row in planned(simulation) for npc in _l(row.get("who"))}
    out_of_it = unavailable(simulation, day) | yesterday
    people = residents(simulation, towns)
    here = hero_settlement(simulation)
    order = sorted(active(simulation), key=lambda settlement: (settlement != here, settlement))
    meetings: list[dict[str, Any]] = []
    for settlement in order:
        named = [npc for npc in adults(simulation, settlement, people.get(settlement) or ()) if npc not in out_of_it]
        count = max(1, min(SETTLEMENT_MOST, len(named) // ADULTS_EACH))
        count = count if settlement == here else min(count, AWAY_MOST)
        rng = rng_for(_seed(simulation), day, "social:meetings", stable_sub_index(settlement))
        taken: set[str] = set()
        calls = robbed(simulation, named, day)
        for index in range(count):
            if len(meetings) >= WORLD_MOST:
                break
            row = None
            while calls and row is None:  # the robbed are called on first
                row = _call_on(simulation, day, settlement, calls.pop(0), named, taken, rng, index, towns)
            row = row or _one(simulation, day, settlement, named, taken, rng, index, towns)
            if row is None:
                continue
            taken |= {npc for npc in row["who"] if npc != row["visited"]} | ({row["visited"]} if row["reason"] !=
                                                                                 "errand" else set())
            meetings.append(row)
    away = keep_away(simulation, day, unavailable(simulation, day), towns)
    if not meetings and not away and not planned(simulation) and not keeping_away(simulation):
        return []
    return [MeetingsPlanned(day=day, meetings=meetings, away=away)]


__all__ = ["ADULTS_EACH", "LONG", "Meeting", "REASONS", "ROBBED_DAYS", "SEEN", "WORLD_MOST", "adults", "held_at",
           "keep_away", "keeping_away", "plan", "planned", "robbed", "today", "unavailable"]
