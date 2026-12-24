"""Floods and wildfires: when one begins, and its whole course (docs/rpg/design/living-nature.md, 4.1, 4.2). Pure.

A region's fronts are as fixed for next week as for last week, so an event's course is worked out when it begins, and
kept as one record: ``{id, kind, source, region_id, origin, day, sign_from, high_from, after_from, ends, taken, reached,
refuges, known}``, each time a minute of the campaign's clock.

``Ahead`` is one turn's look at the days to come: made from the campaign as the turn found it, before anything is
resolved, and handed to everyone who asks. Its rolls rest on that campaign alone, so a turn of ten days finds the same
events as ten turns of one, and the world's tick only writes the rows whose day has come.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, nature_book as _book
from app.apps.rpg.rules.nature import land
from app.apps.rpg.rules.nature.land import FLOOD, KINDS, WILDFIRE

HOUR, DAY = 60, 1440
SIGN, HEIGHT, AFTER = "sign", "height", "after"
SETTING = "floods_and_wildfires"
IN_ALL = 2  # events under way in the world at once
QUIET_DAYS = 45  # in a region after one ended; how long its record is kept
FLOOD_WINDOW, FLOOD_RAIN = 72 * HOUR, 24 * HOUR
FLOOD_K, FLOOD_MORE_K, FLOOD_MOST_K, MORE_RAIN = 60, 20, 200, 6 * HOUR
THAW_SEASON, SNOW_WINDOW = "early_spring", 10 * DAY
FIRE_SEASONS, DRY_WINDOW, FIRE_K = frozenset({"summer", "early_autumn"}), 7 * DAY, 300
HAZARDS = {FLOOD: ("flash_flood_risk", "flooded_road_risk"), WILDFIRE: ("dust_risk",)}
SIGN_LASTS = DAY
HEIGHT_DAYS = {FLOOD: (2, 5), WILDFIRE: (3, 8)}  # days, least and most
AFTER_DAYS = {FLOOD: 3, WILDFIRE: 2}
PUT_OUT = 12 * HOUR  # of catchable rain since its height began end a wildfire, though never within its first day
TAKEN_MOST = 4
SPREAD_K = {FLOOD: 300, WILDFIRE: 400}
REACHED_K = 250
BURNT_DAYS = 60  # that burnt ground doesn't burn again


# -- what the land's days are like ---------------------------------------------------------------------------------------
def _season(simulation: Mapping[str, Any], minute: int) -> str:
    from app.apps.rpg.foundation.core.seasons import season_on
    from app.apps.rpg.rules.weather import environment

    return season_on(minute // DAY, dict(_d(environment(simulation).get("calendar"))))


def _skies(simulation: Mapping[str, Any], region: str, first: int, last: int, conditions: Iterable[str]) -> bool:
    from app.apps.rpg.rules.weather import fronts

    wanted = frozenset(conditions)
    return any(_s(front.get("condition")) in wanted for front in fronts(simulation, region, first, last))


def flood_chance(simulation: Mapping[str, Any], region: str, minute: int) -> int:
    """The thousandths by which a day's weather may bring a flood to a region, before its climate and the setting; 0
    where the water isn't high: too little rain in the last three days, and no thaw."""
    from app.apps.rpg.rules.weather import rain_minutes, since

    begins = since(simulation)
    if minute <= begins:
        return 0
    rain = rain_minutes(simulation, region, max(begins, minute - FLOOD_WINDOW), minute)
    if rain >= FLOOD_RAIN:
        return min(FLOOD_MOST_K, FLOOD_K + FLOOD_MORE_K * ((rain - FLOOD_RAIN) // MORE_RAIN))
    thaw = (_season(simulation, minute) == THAW_SEASON and rain > 0
            and rain_minutes(simulation, region, max(begins, minute - DAY), minute) > 0
            and _skies(simulation, region, max(begins, minute - SNOW_WINDOW), minute, ("snow", "blizzard")))
    return FLOOD_K if thaw else 0


def fire_chance(simulation: Mapping[str, Any], region: str, minute: int) -> int:
    """The same for a wildfire: 0 outside its seasons, and without a week that has no rain worth the name."""
    from app.apps.rpg.rules.weather import rain_minutes, since

    if (minute - DRY_WINDOW < since(simulation) or _season(simulation, minute) not in FIRE_SEASONS
            or rain_minutes(simulation, region, minute - DRY_WINDOW, minute) > 0):
        return 0
    return FIRE_K * (2 if windy(simulation, region, minute) else 1)


def windy(simulation: Mapping[str, Any], region: str, minute: int) -> bool:
    """Whether the day from ``minute`` has wind or dust."""
    return _skies(simulation, region, minute, minute + DAY, ("windy", "dust"))


def _climate_pct(simulation: Mapping[str, Any], region: str, kind: str) -> int:
    """Half as much again where a region's climate carries the kind's hazard."""
    from app.apps.rpg.rules.environment.climates import read_climate_profile
    from app.apps.rpg.rules.weather import climate_of, own_climates

    _id, profile = read_climate_profile(climate_of(simulation, region), own_climates(simulation))
    weights = profile.get("hazard_weights") if isinstance(profile, Mapping) else getattr(profile, "hazard_weights", {})
    return 150 if any(_d(weights).get(hazard) for hazard in HAZARDS[kind]) else 100


def can_begin(simulation: Mapping[str, Any], kind: str, region: str, minute: int) -> int:
    """The chance, in thousandths, that a day's weather gives a kind of event in a region, its climate counted and the
    setting not; 0 where the weather doesn't allow it, and always in a region without weather."""
    from app.apps.rpg.rules.environment.climates import CONTROLLED
    from app.apps.rpg.rules.weather import climate_of

    if climate_of(simulation, region) == CONTROLLED:
        return 0
    chance = (flood_chance if kind == FLOOD else fire_chance)(simulation, region, minute)
    return chance * _climate_pct(simulation, region, kind) // 100 if chance else 0


_MOST_K = {FLOOD: FLOOD_MOST_K * 3 // 2, WILDFIRE: FIRE_K * 3}  # the most ``can_begin`` answers


# -- the records ---------------------------------------------------------------------------------------------------------
def events_of(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The kept records, by the day each began."""
    rows = [_d(row) for row in _d(_d(_sections.nature_of(simulation)).get(_book.EVENTS)).values()]
    return sorted(rows, key=lambda row: (int(row.get("day") or 0), _s(row.get("id"))))


def stage(event: Mapping[str, Any], minute: int) -> str:
    """Where an event stands: ``sign``, ``height``, ``after``, or "" before and since."""
    if not int(event["sign_from"]) <= minute < int(event["ends"]):
        return ""
    return SIGN if minute < int(event["high_from"]) else HEIGHT if minute < int(event["after_from"]) else AFTER


def taken_at(event: Mapping[str, Any], minute: int) -> list[dict[str, Any]]:
    """The places an event holds at a minute of its height; what it had taken, in the days after."""
    if stage(event, minute) not in {HEIGHT, AFTER}:
        return []
    return [_d(row) for row in _l(event.get("taken")) if int(_d(row).get("from") or 0) <= minute]


def burnt_on(simulation: Mapping[str, Any], records: Iterable[Mapping[str, Any]] = ()) -> dict[str, int]:
    """The day each burnt place's fire ended: the kept marks, and the places of wildfires begun or on record."""
    found = {place: int(day) for place, day in _d(_d(_sections.nature_of(simulation)).get(_book.BURNT)).items()}
    for event in records:
        if event.get("kind") == WILDFIRE:
            for row in _l(event.get("taken")):
                place, day = _s(_d(row).get("place_id")), int(event["ends"]) // DAY
                found[place] = max(day, found.get(place, 0))
    return found


# -- its course ----------------------------------------------------------------------------------------------------------
def _rained_out(simulation: Mapping[str, Any], region: str, first: int, last: int) -> int:
    """The minute by which ``PUT_OUT`` minutes of catchable rain have fallen since ``first``, at most ``last``."""
    from app.apps.rpg.rules.weather import fronts, rain_minutes

    fallen = 0
    for front in fronts(simulation, region, first, last):
        start, end = max(first, int(front["start"])), min(last, int(front["end"]))
        rain = rain_minutes(simulation, region, start, end) if end > start else 0
        if fallen + rain >= PUT_OUT:
            return min(last, start + PUT_OUT - fallen)
        fallen += rain
    return last


def _drawn(seed: str, rows: Sequence[str]) -> str:
    return rows[deterministic_roll(seed, 0, len(rows) - 1)] if rows else ""


def _next(simulation: Mapping[str, Any], event: Mapping[str, Any], minute: int, free: frozenset[str], seed: str) -> str:
    """The place an event takes on a later day of its height, "" for none (4.2, "It begins at one place")."""
    kind, region = _s(event["kind"]), _s(event["region_id"])
    held = [_s(row["place_id"]) for row in event["taken"]]
    chance = SPREAD_K[kind]
    if kind == WILDFIRE:
        from app.apps.rpg.rules.weather import rain_minutes

        if rain_minutes(simulation, region, minute, minute + DAY) >= HOUR:
            return ""
        chance *= 2 if windy(simulation, region, minute) else 1
    if deterministic_roll(f"{seed}|spreads", 1, 1000) > chance:
        return ""
    names = land.places(simulation)
    runs_to = _s(_d(names.get(held[-1])).get("downstream")) if kind == FLOOD else ""
    if runs_to:  # the author's word for where the water goes; over the border, or on ground it can't take, it ends
        return runs_to if runs_to in free and runs_to not in held else ""
    from_there = [place for place in held if kind != FLOOD or not _s(_d(names.get(place)).get("downstream"))]
    about = {place for one in from_there for place in land.joined(simulation, one)}
    return _drawn(f"{seed}|where", sorted((about & free) - set(held)))


def _roads(simulation: Mapping[str, Any], kind: str, place: str, closed: set[str], seed: str) -> list[str]:
    """The roads that close when a place is taken: half of its country roads, rounded up, those closed already counted;
    in a flood, those the author marked first."""
    here = {route_id_of(route): route for route in land.country_roads(simulation, place)}
    wanted = (len(here) + 1) // 2 - len(closed & set(here))
    left = sorted((road for road in here if road not in closed), key=lambda road: (
        not (kind == FLOOD and here[road].get("floods") is True), deterministic_roll(f"{seed}|road|{road}", 1, 1 << 30), road))
    return sorted(left[:max(0, wanted)])


def _reached(simulation: Mapping[str, Any], event: Mapping[str, Any], seed: str) -> list[dict[str, Any]]:
    """The settlements an event comes to, each asked once, and the day whose midnight it is (4.6)."""
    asked: set[str] = set()
    found = []
    for row in event["taken"]:
        homes = {land.settlement(simulation, place) for place in land.joined(simulation, row["place_id"])}
        for home in sorted(homes - asked - {""}):
            asked.add(home)
            midnights = range(-(-int(row["from"]) // DAY), -(-int(event["after_from"]) // DAY))
            if len(midnights) and deterministic_roll(f"{seed}|reaches|{home}", 1, 1000) <= REACHED_K:
                found.append({"settlement": home, "day": midnights[deterministic_roll(
                    f"{seed}|reaches|{home}|day", 0, len(midnights) - 1)]})
    return found


def worked_out(simulation: Mapping[str, Any], kind: str, region: str, day: int, *, source: str,
               burnt: Mapping[str, int]) -> dict[str, Any] | None:
    """The whole record of an event that begins on ``day``, or None where a region has no ground for it. ``burnt``: the
    day each burnt place's fire ended."""
    seed = f"nature|{int(_sections.rng_seed_of(simulation) or 0) % 2**64}|{region}|{kind}|{day}"
    sign_from = day * DAY + deterministic_roll(f"{seed}|hour", 6, 20) * HOUR
    high_from = sign_from + SIGN_LASTS
    free = frozenset(place for place in land.ground(simulation, kind, region)
                     if kind != WILDFIRE or day - burnt.get(place, day - BURNT_DAYS) >= BURNT_DAYS)
    origin = _drawn(f"{seed}|origin", sorted(free))
    if not origin:
        return None
    after_from = high_from + deterministic_roll(f"{seed}|height", *HEIGHT_DAYS[kind]) * DAY
    if kind == WILDFIRE:
        after_from = max(high_from + DAY, _rained_out(simulation, region, high_from, after_from))
    event: dict[str, Any] = {
        "id": f"{kind}|{region}|{day}", "kind": kind, "source": source, "region_id": region, "origin": origin, "day": day,
        "sign_from": sign_from, "high_from": high_from, "after_from": after_from, "ends": after_from + AFTER_DAYS[kind] * DAY,
        "taken": [], "reached": [], "refuges": [], "known": {}}
    closed: set[str] = set()
    place, at = origin, high_from
    while True:
        if place:
            roads = _roads(simulation, kind, place, closed, seed)
            closed |= set(roads)
            event["taken"].append({"place_id": place, "from": at, "roads": roads})
        at += DAY
        if at >= after_from or len(event["taken"]) >= TAKEN_MOST:
            break
        place = _next(simulation, event, at, free, f"{seed}|{at // DAY}")
    from app.apps.rpg.rules.nature.driven import refuges  # it asks for the records kept here

    event["reached"], event["refuges"] = _reached(simulation, event, seed), refuges(simulation, event, seed)
    return event


# -- one turn's look at the days to come ---------------------------------------------------------------------------------
class Ahead:
    """What will begin in the days a turn may come to (4.2): rolled day by day as somebody asks, always from the
    campaign as the turn found it. Everyone in the turn asks the same one."""

    def __init__(self, document: Mapping[str, Any]) -> None:
        self._simulation = _d(_sections.simulation_state_of(document))
        self._mark = _sections.day_turned_of(_sections.runtime_state_of(document))
        self._stored: list[dict[str, Any]] | None = None
        self._new: list[dict[str, Any]] = []
        self._day: int | None = None  # the last day rolled
        self._regions: list[str] = []

    def _begin(self) -> int:
        from app.apps.rpg.rules.settings import amount
        from app.apps.rpg.rules.weather import hero_place, now, region_of

        turned = self._mark if isinstance(self._mark, int) and not isinstance(self._mark, bool) else -1
        self._stored = events_of(self._simulation)
        self._amount = amount(self._simulation, SETTING)
        if self._amount > 0:
            self._regions = land.regions_about(self._simulation, region_of(self._simulation, hero_place(self._simulation)))
        return max(turned, now(self._simulation) // DAY)

    def new(self, minute: int) -> list[dict[str, Any]]:
        """The records that begin by ``minute``, those of its own day among them, which aren't kept yet."""
        if self._day is None:
            self._day = self._begin()
        for day in range(self._day + 1, minute // DAY + 1):
            self._roll(day)
            self._day = day
        return [event for event in self._new if event["day"] <= minute // DAY]

    def until(self, minute: int) -> list[dict[str, Any]]:
        """The kept records and those that begin by ``minute``."""
        new = self.new(minute)
        return [*(self._stored or ()), *new]

    def _roll(self, day: int) -> None:
        for region in self._regions:
            for kind in KINDS:
                self._roll_one(day, region, kind)

    def _roll_one(self, day: int, region: str, kind: str) -> None:
        records, simulation = [*(self._stored or ()), *self._new], self._simulation
        if not has_room(records, region, day * DAY):
            return
        rolled = deterministic_roll(
            f"nature|{int(_sections.rng_seed_of(simulation) or 0) % 2**64}|{region}|{kind}|{day}|begins", 1, 1000)
        # the roll first: only a low one is worth a look at a week of the region's sky
        if rolled > _MOST_K[kind] * self._amount // 100 or not land.ground(simulation, kind, region):
            return
        if rolled > can_begin(simulation, kind, region, day * DAY) * self._amount // 100:
            return
        event = worked_out(simulation, kind, region, day, source="season", burnt=burnt_on(simulation, records))
        if event is not None:
            self._new.append(event)


def has_room(records: Iterable[Mapping[str, Any]], region: str, minute: int) -> bool:
    """Whether another event may begin in a region at a minute: none there, nor in its quiet days, and not two in the
    world already."""
    records = list(records)
    return (all(event.get("region_id") != region or minute >= int(event["ends"]) + QUIET_DAYS * DAY for event in records)
            and sum(1 for event in records if minute < int(event["ends"])) < IN_ALL)


__all__ = ["AFTER", "AFTER_DAYS", "Ahead", "BURNT_DAYS", "DAY", "HEIGHT", "HEIGHT_DAYS", "HOUR", "QUIET_DAYS", "SETTING",
           "SIGN", "burnt_on", "can_begin", "events_of", "flood_chance", "has_room", "stage", "taken_at", "worked_out"]
