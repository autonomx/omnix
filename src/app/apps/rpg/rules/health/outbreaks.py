"""Outbreaks: an illness in a settlement, over weeks (disease-and-medicine.md, section 7). Pure.

One record each, in the ``health`` section, its days rolled when it begins. ``daily`` is the world's step at each day's
turn: what pressures, the season and caravans begin, who falls ill, how many are, what ends. ``exposed`` is a day's
chance for a member of the party to catch it where they are, ``carried`` what an ill hero brings to a town they arrive
in, ``recount`` a town whose people came in the middle of one, ``proposed`` the game master's.

The settlement's **townspeople** are its living residents less everyone in the party (``sick.townspeople``): every
count and every case here is of them.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import health_book as _book
from app.apps.rpg.foundation.state.changes import (
    HealthDayKept,
    OutbreakBegan,
    OutbreakEnded,
    OutbreakExposed,
    OutbreakPeopled,
    OutbreakSpread,
    PersonCourseChanged,
    PersonFellSick,
    PersonRecovered,
    StateChange,
)
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import injuries as I
from app.apps.rpg.rules.health import kits
from app.apps.rpg.rules.health.kits import DAY, KITS, SPREADS

RISE, PEAK, WANE = (5, 10), (5, 10), (10, 20)  # days, least and most
SHARE_K = 50  # of the townspeople fall ill, in thousandths, for each step of severity
CONTAGION = {"fever": 200, "cough": 220, "enteric": 200, "rot": 120}  # an exposure's thousandths, were everyone ill
LEAST_K, MOST_K = 1, 100  # an exposure's bounds, in thousandths
SEASON_PCT = {"hamlet": 2, "village": 4, "town": 6, "district": 6, "city": 10}
SEASON_KINDS = {"winter": ("fever", "cough"), "summer": ("enteric",)}
PRESSURE_SEVERITY = 3
CARAVAN_PCT, HERO_PCT = 5, 10  # a caravan's chance to carry it, for each step of severity; an ill hero's
PRESSURE, SEASON, GAME_MASTER = "pressure", "season", "game_master"
HERO, CARAVAN = "hero", "caravan"
_KIND_WORDS = (("rot", r"\b(?:rot|wasting)"), ("enteric", r"\b(?:flux|water|wells?\b)"), ("cough", r"\bcough"))


def illness_of(words: str) -> str:
    """The illness a pressure or an event is, by its words (section 7)."""
    text = words.casefold()
    return next((kind for kind, pattern in _KIND_WORDS if re.search(pattern, text)), "fever")


def _on(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, "sickness")


def _int(row: Mapping[str, Any], key: str, missing: int = 0) -> int:
    value = row.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else missing


def open_ones(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The outbreaks not over, by id, one that begins tomorrow among them."""
    kept = _d(_d(_sections.health_of(simulation)).get(_book.OUTBREAKS))
    return {key: _d(row) for key, row in sorted(kept.items())}


def running(simulation: Mapping[str, Any], day: int) -> dict[str, dict[str, Any]]:
    """The outbreaks under way on ``day``."""
    return {key: row for key, row in open_ones(simulation).items() if _int(row, "begins") <= day < _int(row, "ends")}


def at(simulation: Mapping[str, Any], settlement: str, day: int) -> list[dict[str, Any]]:
    """A settlement's outbreaks under way on ``day``, the worst first."""
    rows = [row for row in running(simulation, day).values() if row.get("settlement") == settlement and settlement]
    return sorted(rows, key=lambda row: (-_int(row, "severity"), _s(row.get("id"))))


# -- where its people are ------------------------------------------------------------------------------------------------
ABSENT, ARRIVING, THERE = "absent", "arriving", "there"


def peopling(simulation: Mapping[str, Any], settlement: str, now: int) -> str:
    """Whether a settlement's made people have come (section 7, "A settlement peopled mid-outbreak"): none folded in,
    their slices still coming, or there: all of them, or a day since the last that came."""
    from app.apps.rpg.rules.population import population_of
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _d(_sections.world_model_of(simulation))
    units = [row for unit, row in sorted(population_of(simulation).items())
             if unit == settlement or settlement_of(world, _s(row.get("anchor"))) == settlement]
    if not units:
        return ABSENT
    coming = any(len(_d(row.get("slices"))) < _int(row, "slice_count", 1) and now - _int(row, "minute") < DAY
                 for row in units)
    return ARRIVING if coming else THERE


class _Working:
    """The health section as a step goes, so what it began is seen by what it does next."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.simulation = simulation
        self.world = _d(_sections.world_model_of(simulation))
        self.part = _book.part_of(_sections.health_of(simulation))
        self.changes: list[StateChange] = []
        self._people: dict[str, list[str]] | None = None
        self._kept_from: set[str] | None = None

    def fold(self, change: StateChange) -> bool:
        """The change made here and kept, unless the section has no room for it."""
        try:
            self.part = _book.apply(self.part, change)
        except _book.HealthRefused:
            return False
        self.changes.append(change)
        return True

    @property
    def open(self) -> dict[str, dict[str, Any]]:
        return dict(sorted(self.part[_book.OUTBREAKS].items()))

    def townspeople(self, settlement: str) -> list[str]:
        from app.apps.rpg.rules.health.sick import townspeople

        if self._people is None:
            self._people = townspeople(self.simulation)
        return self._people.get(settlement, [])

    def kept_from(self, day: int) -> set[str]:
        """Who is no case today: held or hiding, moved by the story, or in an undertaking, which must not break off."""
        if self._kept_from is None:
            from app.apps.rpg.rules.consequences import moved_people
            from app.apps.rpg.rules.crime.others import held_now, sought_now
            from app.apps.rpg.rules.undertakings.choose import busy

            self._kept_from = {*held_now(self.simulation, day), *sought_now(self.simulation),
                               *moved_people(self.simulation), *busy(self.simulation)}
        return self._kept_from

    # -- its beginning ---------------------------------------------------------------------------------------------------
    def room(self, settlement: str, kind: str) -> bool:
        here = [row for row in self.open.values() if row.get("settlement") == settlement]
        return (len(self.open) < _book.OPEN_MOST and len(here) < _book.SETTLEMENT_MOST
                and all(row.get("kind") != kind for row in here))

    def begin(self, settlement: str, kind: str, severity: int, begins: int, source: str, *,
              reached: Iterable[str] = (), by: str = "", seen: bool = False) -> bool:
        if kind not in CONTAGION or not self.room(settlement, kind):
            return False
        seed = f"outbreak|{settlement}|{kind}|{begins}"
        peak = begins + deterministic_roll(f"{seed}|rise", *RISE)
        wanes = peak + deterministic_roll(f"{seed}|peak", *PEAK)
        row: dict[str, Any] = {
            "id": f"{settlement}|{kind}|{begins}", "kind": kind, "settlement": settlement, "severity": severity,
            "begins": begins, "peak": peak, "wanes": wanes, "ends": wanes + deterministic_roll(f"{seed}|wane", *WANE),
            "basis": len(self.townspeople(settlement)), "cases": 0, "ill": 0, "source": source,
            "reached": list(reached), "exposed": {}}
        if by:
            row.update(by=by, seen=seen)
        from app.apps.rpg.rules.routines import clock

        if peopling(self.simulation, settlement, clock(self.simulation)) == THERE:
            row["peopled"] = True
        return self.fold(OutbreakBegan(outbreak=row))

    # -- its cases -------------------------------------------------------------------------------------------------------
    def case(self, row: Mapping[str, Any], day: int, now: int) -> bool:
        """One more of its townspeople falls ill at 00:00 of ``day``; ``False`` when nobody is left who can."""
        from app.apps.rpg.foundation.state.kinship import is_minor

        key, kind = _s(row.get("id")), _s(row.get("kind"))
        away, held = self.kept_from(now // DAY), self.part[_book.PEOPLE]
        able = [npc for npc in self.townspeople(_s(row.get("settlement"))) if npc not in away
                and C.can_catch(held.get(npc, ()), kind, day * DAY) and C.can_catch(held.get(npc, ()), kind, now)]
        for npc in sorted(able, key=lambda npc: (deterministic_roll(f"outbreak_case|{key}|{npc}", 1, 1 << 30), npc)):
            found = C.catch(self.simulation, npc, kind, caught=day * DAY, minor=is_minor(self.simulation, npc),
                            outbreak=key)
            if found is None:
                return False
            if self.fold(PersonFellSick(npc_id=npc, course=found)):
                if C.stage(found, now) == C.OVER:
                    self.fold(_recovery(self.simulation, npc, found))
                return True
        return False

    def ill_of(self, row: Mapping[str, Any], day: int) -> int:
        """How many of its townspeople are ill of it as ``day`` begins."""
        held, key = self.part[_book.PEOPLE], row.get("id")
        return sum(1 for npc in self.townspeople(_s(row.get("settlement")))
                   if any(course.get("outbreak") == key and int(course.get("caught") or 0) <= day * DAY
                          and C.stage(course, day * DAY) in {C.WAITING, C.SICK, C.GRAVE}
                          for course in C.courses(held.get(npc, ()))))


def _recovery(simulation: Mapping[str, Any], npc: str, course: Mapping[str, Any]) -> PersonRecovered:
    return PersonRecovered(npc_id=npc, illness=_s(course.get("illness")), caught=int(course.get("caught") or 0),
                           immune_until=int(C.immunity(simulation, course)["until"]))


def case_days(row: Mapping[str, Any]) -> list[int]:
    """The day each of an outbreak's cases falls on, in order (section 7, "When"): the first on its first day, the rest
    drawn across the rise, each day of it likelier than the last, and the peak."""
    basis = _int(row, "basis")
    if basis <= 0:
        return []
    begins, peak, wanes = _int(row, "begins"), _int(row, "peak"), _int(row, "wanes")
    rise = peak - begins
    weights = [step + 1 for step in range(rise)] + [rise + 1] * (wanes - peak)
    days = [begins]
    for index in range(2, max(1, basis * _int(row, "severity") * SHARE_K // 1000) + 1):
        drawn = deterministic_roll(f"outbreak_case_day|{row.get('id')}|{index}", 1, sum(weights))
        for step, weight in enumerate(weights):
            drawn -= weight
            if drawn <= 0:
                days.append(begins + step)
                break
    return sorted(days)


# -- the day's step ------------------------------------------------------------------------------------------------------
def _cared_for(simulation: Mapping[str, Any], settlement: str, day: int, chance: int) -> int:
    """A chance to fall ill where an infirmary stands: half of it, never nothing (building-and-places.md, 10.1)."""
    from app.apps.rpg.rules.places import standing

    return -(-chance // 2) if standing.stands(simulation, settlement, standing.INFIRMARY, day) else chance


def daily(simulation: Mapping[str, Any], *, day: int) -> tuple[list[StateChange], list[str]]:
    """The health of the world as ``day`` begins (section 10), after the economy's day: what begins, who falls ill,
    what ends, and what is counted and dropped. With Sickness off nothing begins and nobody falls ill; what is open
    still ends."""
    from app.apps.rpg.rules.word.world import outbreak_word

    work = _Working(simulation)
    if _on(simulation) > 0:
        _pressures(work, day)
        _season(work, day)
        _caravans(work, day)
        for key, row in work.open.items():
            if _int(row, "begins") <= day < _int(row, "wanes") \
                    and (row.get("peopled") is True or peopling(simulation, _s(row.get("settlement")), day * DAY) != ARRIVING):
                made = _int(row, "cases")
                due = sum(1 for at_day in case_days(row) if at_day <= day)
                while made < due and work.case(row, day, day * DAY):
                    made += 1
                work.part[_book.OUTBREAKS][key]["cases"] = made
    for key, row in work.open.items():
        if day >= _int(row, "ends"):
            work.fold(OutbreakEnded(outbreak_id=key, day=day))
    told: list[StateChange] = []
    heard: list[str] = []
    for row in work.open.values():
        if _int(row, "begins") == day:  # what is known travels as word, from the day it begins
            made_known, said = outbreak_word(simulation, row, day=day)
            told += made_known
            heard += said
    counted = {key: {"cases": _int(row, "cases"), "ill": work.ill_of(row, day)} for key, row in work.open.items()
               if _int(row, "begins") <= day}
    gone = tuple(key for key, row in sorted(work.part[_book.ENDED].items())
                 if day - _int(row, "ended") > _book.ENDED_KEPT)
    return [*work.changes, *told,
            HealthDayKept(day=day, outbreaks=counted, people=_rows_kept(work, day), forgotten=gone)], heard


def _rows_kept(work: _Working, day: int) -> dict[str, list[dict[str, Any]]]:
    """The world's people whose rows this day changes: the dead's gone, immunity run out, and a former companion's
    wound a night nearer healing and injuries mended."""
    people, found = _d(work.world.get("npcs")), {}
    for npc, rows in sorted(work.part[_book.PEOPLE].items()):
        if npc not in people:
            continue
        kept: list[dict[str, Any]] = []
        if _d(people[npc]).get("dead") is not True:
            for row in rows:
                if row.get("kind") == C.IMMUNE and _int(row, "until") <= day * DAY:
                    continue
                rested = I.a_rest_less(row, at=day * DAY)
                if rested is not None and not isinstance(rested.get("closed"), int):
                    kept.append(rested)
            kept, _ = I.mended(work.simulation, kept, day * DAY)
        if kept != rows:
            found[npc] = kept
    return found


def recovered(simulation: Mapping[str, Any], *, until: int) -> list[StateChange]:
    """The world's people whose illness is over by ``until``: immune from now, an infection's scar kept."""
    changes: list[StateChange] = []
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    for npc, rows in sorted(_d(_d(_sections.health_of(simulation)).get(_book.PEOPLE)).items()):
        if _d(people.get(npc)).get("dead") is True or npc not in people:
            continue
        for course in C.courses(rows):
            if int(course.get("ends") or 0) > until:
                continue
            changes.append(_recovery(simulation, npc, course))
            if course.get("illness") == kits.INFECTION:
                changes.append(PersonCourseChanged(npc_id=npc, row=I.scarred(rows, kits.INFECTION)[-1]))
    return changes


# -- what begins one -----------------------------------------------------------------------------------------------------
def _grounds(world: Mapping[str, Any]) -> dict[str, str]:
    """Every settlement with a place the campaign knows of, and its region (its own id, where it has none)."""
    from app.apps.rpg.rules.politics.authority import region_of
    from app.apps.rpg.rules.word.travel import places_of, settlements

    locations, found = _d(world.get("locations")), {}
    for settlement in settlements(world):
        places = places_of(world, settlement)
        if any(_d(locations.get(place)).get("hidden") is not True for place in places):
            found[settlement] = next((region for place in (settlement, *places) if (region := region_of(world, place))),
                                     settlement)
    return found


def _drawn(work: _Working, grounds: Mapping[str, str], region: str, kind: str, day: int) -> str:
    """The settlement of a region an outbreak of the kind opens in; "" where none has room."""
    able = [place for place, its in sorted(grounds.items()) if its == region and work.room(place, kind)]
    if not able:
        return ""
    return able[deterministic_roll(f"outbreak_region|{region}|{kind}|{day}", 1, len(able)) - 1]


def _held(work: _Working, grounds: Mapping[str, str], region: str, kind: str = "") -> bool:
    return any(grounds.get(_s(row.get("settlement"))) == region and (not kind or row.get("kind") == kind)
               for row in work.open.values())


def _pressures(work: _Working, day: int) -> None:
    """A pressure that calls for a plague, by the economy's own match and roll (Q-532)."""
    from app.apps.rpg.rules.economy import events
    from app.apps.rpg.rules.settings import amount

    called = [row for row in events.pressures_of(work.simulation)
              if row["kind"] == "plague" and row["severity"] >= events.PRESSURE_THRESHOLD]
    if not called:
        return
    grounds, chance = _grounds(work.world), events.PRESSURE_CHANCE_K * amount(work.simulation, "economy_activity") // 100
    starts: list[tuple[str, str]] = []
    for since in range(_int(work.part, _book.PRESSURES_THROUGH, day - 1) + 1, day + 1):
        rolled: set[str] = set()
        for row in called:
            region, kind = row["region"], illness_of(row["words"])
            if region in rolled or _held(work, grounds, region, kind) or not _drawn(work, grounds, region, kind, since):
                continue
            rolled.add(region)
            if events.roll_k(f"pressure|plague|{region}|{since}") < chance:
                starts.append((_drawn(work, grounds, region, kind, since), kind))
    for settlement, kind in sorted(set(starts)):
        if not _held(work, grounds, grounds[settlement], kind):
            work.begin(settlement, kind, PRESSURE_SEVERITY, day, PRESSURE)


def _season(work: _Working, day: int) -> None:
    """The first day of winter or of summer (Q-513)."""
    from app.apps.rpg.foundation.core.seasons import season_on
    from app.apps.rpg.rules.acquaintance import size_of

    calendar = _d(_d(_sections.environment_of(work.simulation)).get("calendar"))
    season = season_on(day, calendar)
    kinds = SEASON_KINDS.get(season)
    if day <= 0 or kinds is None or season_on(day - 1, calendar) == season:
        return
    grounds, strength = _grounds(work.world), _on(work.simulation)
    passed: dict[str, list[str]] = {}
    for settlement, region in sorted(grounds.items()):
        chance = SEASON_PCT.get(size_of(work.simulation, settlement), SEASON_PCT["town"]) * strength
        if not _held(work, grounds, region) and deterministic_roll(f"outbreak_season|{settlement}|{day}", 1, 10_000) \
                <= _cared_for(work.simulation, settlement, day, chance):
            passed.setdefault(region, []).append(settlement)
    begun = []
    for region, able in sorted(passed.items()):
        begun.append(able[deterministic_roll(f"outbreak_season_pick|{region}|{day}", 1, len(able)) - 1])
    for settlement in sorted(begun):
        kind = kinds[deterministic_roll(f"outbreak_season_kind|{settlement}|{day}", 1, len(kinds)) - 1]
        work.begin(settlement, kind, deterministic_roll(f"outbreak_season_severity|{settlement}|{day}", 1, 3), day, SEASON)


def _chain(work: _Working, row: Mapping[str, Any]) -> set[str]:
    """Where a source and those before it have been: their settlements and what they reached."""
    found: set[str] = set()
    every, at_row = {**work.part[_book.ENDED], **work.part[_book.OUTBREAKS]}, _d(row)
    for _ in range(_book.REACHED_MOST + 1):
        if not at_row:
            break
        found |= {_s(at_row.get("settlement")), *(_s(place) for place in _l(at_row.get("reached")))}
        at_row = _d(every.get(_s(at_row.get("source"))))
    return found


def _spread(work: _Working, source: Mapping[str, Any], settlement: str, begins: int, seed: str, pct: int, *,
            by: str, seen: bool = False) -> bool:
    """One hop of a carrier: rolled only where the outbreak can go, and opened a day later."""
    reached = [_s(place) for place in _l(source.get("reached"))]
    if len(reached) >= _book.REACHED_MOST or settlement in _chain(work, source) \
            or not work.room(settlement, _s(source.get("kind"))) \
            or deterministic_roll(seed, 1, 100) > _cared_for(work.simulation, settlement, begins, pct):
        return False
    return work.begin(settlement, _s(source.get("kind")), max(1, _int(source, "severity", 1) - 1), begins,
                      _s(source.get("id")), reached=[*reached, settlement], by=by, seen=seen) \
        and work.fold(OutbreakSpread(outbreak_id=_s(source.get("id")), settlement=settlement))


def _caravans(work: _Working, day: int) -> None:
    """The economy's caravans that reached their destinations since last read, from a sick settlement (Q-498)."""
    from app.apps.rpg.foundation.state.coin_book import CARAVANS

    since = _int(work.part, _book.CARAVANS_THROUGH, day - 1)
    came = [(key, _d(row)) for key, row in sorted(_d(_d(_sections.world_economy_of(work.simulation)).get(CARAVANS)).items())]
    for key, row in sorted(came, key=lambda pair: (_s(pair[1].get("destination")), pair[0])):
        place, arrived = _s(row.get("destination")), _int(row, "ended", -1)
        if row.get("state") != "arrived" or row.get("at") != place or not since < arrived <= day:
            continue
        left = _int(row, "departed")
        every = {**work.part[_book.ENDED], **work.part[_book.OUTBREAKS]}
        for source in (every[found] for found in sorted(every)):
            if source.get("settlement") == row.get("origin") and _int(source, "begins") <= left < _int(source, "ends"):
                _spread(work, source, place, day + 1, f"outbreak_spread|{source['id']}|{key}|{place}|{day}",
                        CARAVAN_PCT * _int(source, "severity"), by=CARAVAN)


def carried(simulation: Mapping[str, Any], settlement: str, now: int) -> list[StateChange]:
    """What the hero, ill of a town's outbreak, brings to a settlement they arrive in (section 7, "Spread")."""
    if _on(simulation) <= 0 or not settlement:
        return []
    from app.apps.rpg.rules.health.effects import rows_of

    work = _Working(simulation)
    every = {**work.part[_book.ENDED], **work.part[_book.OUTBREAKS]}
    for course in C.courses(rows_of(simulation)):
        stage, source = C.stage(course, now), _d(every.get(_s(course.get("outbreak"))))
        if source and stage in {C.WAITING, C.SICK, C.GRAVE} and KITS[_s(course.get("illness"))].spread in SPREADS:
            _spread(work, source, settlement, now // DAY + 1, f"outbreak_spread|{C.course_id(course)}|{settlement}",
                    HERO_PCT, by=HERO, seen=stage != C.WAITING)
    return work.changes


def proposed(simulation: Mapping[str, Any], *, settlement: str, region: str, words: str, today: int
             ) -> tuple[list[StateChange], str]:
    """The game master's plague (section 7): placed as a pressure's is, beginning tomorrow; or why it can't be."""
    work, kind = _Working(simulation), illness_of(words)
    grounds = _grounds(work.world)
    if region and _held(work, grounds, region, kind):
        return [], "plague is already under way there"
    place = settlement or _drawn(work, grounds, region, kind, today + 1)
    if not place or place not in grounds or not work.begin(place, kind, PRESSURE_SEVERITY, today + 1, GAME_MASTER):
        return [], "no outbreak can begin there now"
    return work.changes, ""


def proposed_since(simulation: Mapping[str, Any], day: int) -> bool:
    """Whether one of the game master's outbreaks began on ``day`` or later."""
    part = _d(_sections.health_of(simulation))
    return any(_s(_d(row).get("source")) == GAME_MASTER and _int(_d(row), "begins") >= day
               for kept in (_book.OUTBREAKS, _book.ENDED) for row in _d(part.get(kept)).values())


def after(simulation: Mapping[str, Any], changes: Iterable[StateChange]) -> Mapping[str, Any]:
    """The simulation as this module's own changes leave its health section."""
    part = None
    for change in changes:
        part = _book.apply(_sections.health_of(simulation) if part is None else part, change)
    return simulation if part is None else _sections.with_health(simulation, part)


# -- a town peopled in the middle of one ---------------------------------------------------------------------------------
def recount(simulation: Mapping[str, Any], *, now: int) -> list[StateChange]:
    """The one recount of a town whose people came while its outbreak ran: its basis theirs, and the cases it should have
    had by now made, each caught on its own day."""
    if not any(row.get("peopled") is not True for row in open_ones(simulation).values()):
        return []
    work, today = _Working(simulation), now // DAY
    for key, row in work.open.items():
        if row.get("peopled") is True or peopling(simulation, _s(row.get("settlement")), now) != THERE:
            continue
        row = {**row, "basis": len(work.townspeople(_s(row.get("settlement"))))}
        made = _int(row, "cases")
        for day in [found for found in case_days(row)[made:] if found <= today]:
            if not work.case(row, day, now):
                break
            made += 1
        work.fold(OutbreakPeopled(outbreak_id=key, basis=row["basis"], cases=made, ill=work.ill_of(row, today)))
    return work.changes


# -- the party's exposure ------------------------------------------------------------------------------------------------
def _rollable(simulation: Mapping[str, Any], row: Mapping[str, Any], actor: str, rows: Iterable[Any], day: int, now: int
              ) -> bool:
    return (_int(row, "begins") <= day < _int(row, "ends") and _int(row, "ill") > 0 and _int(row, "basis") > 0
            and _d(row.get("exposed")).get(actor) != day and C.can_catch(rows, _s(row.get("kind")), now)
            and (row.get("peopled") is True or peopling(simulation, _s(row.get("settlement")), now) != ARRIVING))


def chance_k(row: Mapping[str, Any], *, constitution: int = 0, warded: bool = False) -> int:
    """A day's chance, in thousandths, to catch an outbreak by being in its town."""
    factor = max(5, min(14, 10 - constitution))
    chance = CONTAGION.get(_s(row.get("kind")), 0) * _int(row, "ill") * factor // (max(1, _int(row, "basis")) * 10)
    return max(LEAST_K, min(MOST_K, chance // 2 if warded else chance))


def _constitution(simulation: Mapping[str, Any], actor: str) -> int:
    from app.apps.rpg.rules.health.effects import HERO as THE_HERO
    from app.apps.rpg.rules.survival import attribute_modifier

    return attribute_modifier(simulation, "constitution") if actor == THE_HERO else 0


def _wards(simulation: Mapping[str, Any], actor: str) -> set[str]:
    from app.apps.rpg.rules.interactions.equipment_runtime import worn_pieces
    from app.apps.rpg.rules.interactions.gear_properties import wards_of

    return {kind for piece in worn_pieces(simulation, actor) for kind in wards_of(_d(piece.get("bonuses")))}


def exposed(simulation: Mapping[str, Any], actor: str, settlement: str, rows: list[dict[str, Any]], *, now: int,
            day: int) -> tuple[list[StateChange], dict[str, Any] | None]:
    """One member's exposure on ``day`` to what their settlement has: each roll made, and the course caught, if any."""
    changes: list[StateChange] = []
    if _on(simulation) <= 0 or not settlement:
        return changes, None
    for key, row in open_ones(simulation).items():
        if row.get("settlement") != settlement or not _rollable(simulation, row, actor, rows, day, now):
            continue
        kind = _s(row.get("kind"))
        chance = _cared_for(simulation, settlement, day, chance_k(
            row, constitution=_constitution(simulation, actor), warded=kind in _wards(simulation, actor)))
        changes.append(OutbreakExposed(outbreak_id=key, actor_id=actor, day=day))
        if deterministic_roll(f"exposure|{key}|{actor}|{day}", 1, 1000) <= chance:
            from app.apps.rpg.foundation.state.kinship import is_minor

            return changes, C.catch(simulation, actor, kind, caught=day * DAY, outbreak=key,
                                    minor=is_minor(simulation, actor))
    return changes, None


def next_exposure(simulation: Mapping[str, Any], actor: str, settlement: str, rows: list[dict[str, Any]], now: int
                  ) -> int | None:
    """The next minute after ``now`` at which a member's exposure where they are would be rolled."""
    if _on(simulation) <= 0 or not settlement:
        return None
    found = []
    for row in open_ones(simulation).values():
        if row.get("settlement") != settlement or not C.can_catch(rows, _s(row.get("kind")), now) \
                or _int(row, "basis") <= 0:
            continue
        today, midnight = now // DAY, (now // DAY + 1) * DAY
        if _rollable(simulation, row, actor, rows, today, now):
            found.append(now + 1)
        elif _int(row, "begins") <= today + 1 < _int(row, "ends") and (_int(row, "ill") > 0 or today + 1 < _int(row, "wanes")):
            found.append(midnight + 1)
    return min(found) if found else None


__all__ = ["CARAVAN", "CONTAGION", "GAME_MASTER", "HERO", "after", "at", "carried", "case_days", "chance_k", "daily", "exposed",
           "illness_of", "next_exposure", "open_ones", "peopling", "proposed", "proposed_since", "recount", "recovered",
           "running"]
