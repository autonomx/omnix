"""Economic events (docs/rpg/design/world-economy.md, section 11): a closed list, each with bounded effects on makers,
demand, the market tax or the roads, a scope (a settlement, a region or the world) and a length in days. Pure.

Events live in the book's ``events`` (``{event id: {"kind", "scope", "place", "start", "end", "source"}}``), kept
for ``KEPT_DAYS`` after they end so the story can tell of them. Where they come from:

- **the season:** at each season's start, a region whose makers make a seasonal good rolls for a bad or a good
  harvest, lasting the season;
- **pressures:** a pressure past ``PRESSURE_THRESHOLD`` (as it stood at the turn's start) raises its fitting event in
  its region, by a roll each day seeded by the day, the kind and the place (never the turn: section 21);
- **long shortage:** a staple short ``UNREST_AFTER`` days running in a settlement raises unrest there, once a run;
- **chance:** a fire, by a daily roll for each settlement by its size, times the Settlements develop setting
  (building-and-places.md, 4);
- **floods and wildfires:** one in the land hits its region's goods from the day it is at its height until it has
  ended, made from nature's record of it as an outbreak makes its plague (living-nature.md, 4.3);
- **the game master** proposes one (section 17, ``fold_event``): at most one a world a week, checked by code.

The Economy activity setting (section 22) scales the rolled chances, never the game master's or a long shortage's.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.coin_book import EVENTS
from app.apps.rpg.rules.economy import figures as F

SETTLEMENT, REGION, WORLD = "settlement", "region", "world"
ALL = "*"  # an effect on every group
KEPT_DAYS = 30
PRESSURE_THRESHOLD = 75  # a pressure's severity past which it raises its event (0..100)
PRESSURE_CHANCE_K = 50  # a day's chance, in thousandths, at standard activity
HARVEST_CHANCE_K = 150  # a season's chance of a bad harvest, and of a good one, in a region with seasonal makers
UNREST_AFTER = 14  # days a staple runs short before unrest
GM_EVERY_DAYS = 7  # the game master's events: one a world a week
MOST_K = 2500  # an effect's bounds, in thousandths
SOURCES = ("season", "pressure", "shortage", "game_master", "outbreak", "chance", "disaster")
FIRE_DAYS = {"hamlet": 2000, "village": 1000, "town": 500, "district": 500, "city": 300}  # one fire in so many days
OUTBREAK = "outbreak"  # its source: made, sized and ended from an outbreak's record (disease-and-medicine.md, section 7)
DISASTER = "disaster"  # its source: made and ended from the record of a flood or a wildfire (living-nature.md, 4.3)
SEVERITY_K = {1: (950, 950, 1250), 2: (900, 900, 1500), 3: (800, 800, 2000), 4: (750, 750, 2250), 5: (700, 700, 2500)}
TALLY = "calendar"  # the ledger's count of events begun, by kind, and of fairs held


@dataclass(frozen=True)
class Kind:
    scopes: tuple[str, ...]
    days: int
    output: Mapping[str, int] = field(default_factory=dict)  # a group's (or ALL's) making, in thousandths
    demand: Mapping[str, int] = field(default_factory=dict)  # households' wants, in thousandths
    tax_add_k: int = 0  # added to the market tax, in thousandths of the price
    lost_k: int = 0  # the stock lost on its first day, in thousandths
    closes_borders: bool = False  # no caravan crosses into or out of its region
    words: tuple[str, ...] = ()  # what in a pressure's name or summary calls for it


KINDS: dict[str, Kind] = {
    "bad_harvest": Kind((REGION, SETTLEMENT), 60, output={"food": 750}, words=("blight", "drought", "famine")),
    "good_harvest": Kind((REGION, SETTLEMENT), 60, output={"food": 1250}),
    "mine_collapse": Kind((SETTLEMENT,), 30, output={"metal": 0, "stone": 0, "materials": 500},
                          words=("collapse", "cave-in", "mine")),
    "plague": Kind((SETTLEMENT, REGION), 30, output={ALL: 800}, demand={ALL: 800, "medicine": 2000},
                   words=("plague", "sickness", "disease", "fever", "pestilence", "rot")),
    "war_levy": Kind((REGION, WORLD, SETTLEMENT), 60, tax_add_k=50, demand={"arms": 1500, "armour": 1500},
                     words=("war", "army", "invasion", "levy", "siege", "rebellion")),
    "trade_war": Kind((REGION,), 45, closes_borders=True, words=("blockade", "embargo", "tariff", "smuggl")),
    "boom": Kind((SETTLEMENT, REGION), 30, output={ALL: 1100}, demand={ALL: 1200, "luxury": 1500}),
    "strike": Kind((SETTLEMENT,), 7, output={ALL: 300}, words=("strike", "labour", "labor", "guild")),
    "fire": Kind((SETTLEMENT,), 14, output={ALL: 700}, lost_k=300, words=("fire", "blaze", "burning", "flame")),
    "unrest": Kind((SETTLEMENT, REGION), 14, output={ALL: 900}, demand={ALL: 900},
                   words=("unrest", "riot", "uprising", "discontent", "crime", "bandit", "raid")),
    # no words: no pressure raises one that nature has no record of
    "flood": Kind((REGION,), 14, output={"food": 750, "livestock": 700}),
    "wildfire": Kind((REGION,), 14, output={"timber": 600, "fuel": 750, "livestock": 700}),
}
OF_NATURE = ("flood", "wildfire")
ONE_LOSS = frozenset({*OF_NATURE, "bad_harvest"})  # the same fields lost: of these the worst figure alone counts
HARVESTS = ("bad_harvest", "good_harvest")
NAMES = {"bad_harvest": "a bad harvest", "good_harvest": "a good harvest", "mine_collapse": "a mine collapse",
         "plague": "plague", "war_levy": "a war levy", "trade_war": "a trade war", "boom": "a boom",
         "strike": "a strike", "fire": "a fire", "unrest": "unrest", "flood": "a flood", "wildfire": "a wildfire"}


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def roll_k(seed: str) -> int:
    """A deterministic draw in 0..999 from ``seed``."""
    return int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16) % F.K


def event_id(kind: str, place: str, start: int) -> str:
    return f"event:{kind}:{place or WORLD}:{start}"


def running(events: Mapping[str, Any], day: int) -> dict[str, dict[str, Any]]:
    """The events under way on ``day``, by id (bytewise)."""
    return {key: _d(row) for key, row in sorted(_d(events).items())
            if _int(_d(row).get("start")) <= day <= _int(_d(row).get("end"))}


def covers(model: Mapping[str, Any], row: Mapping[str, Any], market: str) -> bool:
    """Whether an event's scope takes in ``market``."""
    scope, place = _s(row.get("scope")), _s(row.get("place"))
    if scope == WORLD:
        return True
    if scope == SETTLEMENT:
        return place == market
    return place == _s(_d(_d(model.get("settlements")).get(market)).get("region"))


@dataclass
class Effects:
    """What the events under way do to one market today."""
    output_k: dict[str, int] = field(default_factory=dict)
    demand_k: dict[str, int] = field(default_factory=dict)
    tax_add_k: int = 0

    def output(self, group: str) -> int:
        return _scaled(self.output_k, group)

    def demand(self, group: str) -> int:
        return _scaled(self.demand_k, group)


def _scaled(table: Mapping[str, int], group: str) -> int:
    value = F.K
    for key in (ALL, group):
        if key in table:
            value = value * table[key] // F.K
    return max(0, min(MOST_K, value))


FESTIVAL_DEMAND_K = {"drink": 1500, "luxury": 1500}  # a festival's fair (belief-and-culture.md, 8): one term a market


def festival(out: Effects) -> Effects:
    """A festival's demand term over ``out`` (once a market and day, beside the events'), bounded as theirs are."""
    for group, value in FESTIVAL_DEMAND_K.items():
        out.demand_k[group] = max(0, min(MOST_K, out.demand_k.get(group, F.K) * value // F.K))
    return out


def effects(model: Mapping[str, Any], events: Mapping[str, Any], market: str, day: int) -> Effects:
    """The effects of every event under way on ``day`` that takes in ``market``, multiplied together, bounded; of a bad
    harvest, a flood and a wildfire the worst figure alone for each group (living-nature.md, 4.3)."""
    out = Effects()
    worst: dict[str, int] = {}
    for row in running(events, day).values():
        kind = KINDS.get(_s(row.get("kind")))
        if kind is None or not covers(model, row, market):
            continue
        if row.get("kind") in ONE_LOSS:
            for group, value in kind.output.items():
                worst[group] = min(value, worst.get(group, value))
            continue
        own = _d(row.get("figures"))  # an outbreak's event is sized by its severity
        for table, mine in ((_d(own.get("output")) or kind.output, out.output_k),
                            (_d(own.get("demand")) or kind.demand, out.demand_k)):
            for group, value in table.items():
                mine[group] = max(0, min(MOST_K, mine.get(group, F.K) * value // F.K))
        out.tax_add_k = min(F.LAW_RATE_MOST_K, out.tax_add_k + kind.tax_add_k)
    for group, value in worst.items():
        out.output_k[group] = max(0, min(MOST_K, out.output_k.get(group, F.K) * value // F.K))
    return out


def tax_add_k(model: Mapping[str, Any], events: Mapping[str, Any], market: str, day: int) -> int:
    return effects(model, events, market, day).tax_add_k


def closed_regions(events: Mapping[str, Any], day: int) -> set[str]:
    """The regions a trade war shuts to caravans crossing their border."""
    return {_s(row.get("place")) for row in running(events, day).values()
            if KINDS.get(_s(row.get("kind")), Kind((), 0)).closes_borders and _s(row.get("scope")) == REGION}


def already(events: Mapping[str, Any], kind: str, scope: str, place: str, day: int) -> bool:
    """Whether ``kind`` is under way (or scheduled) at that place on or after ``day``."""
    return any(_s(row.get("kind")) == kind and _s(row.get("scope")) == scope and _s(row.get("place")) == place
               and _int(row.get("end")) >= day for row in _d(events).values())


def record(kind: str, scope: str, place: str, start: int, source: str, days: int = 0) -> tuple[str, dict[str, Any]]:
    length = days or KINDS[kind].days
    return event_id(kind, place, start), {"kind": kind, "scope": scope, "place": place, "start": start,
                                          "end": start + length - 1, "source": source}


def outbreak_events(model: Mapping[str, Any], events: Mapping[str, Any], outbreaks: list[Mapping[str, Any]], day: int
                    ) -> dict[str, dict[str, Any]]:
    """The events on ``day`` with each outbreak's own among them (disease-and-medicine.md, section 7): a plague at its
    market from the day after it begins to its last, unless a plague of another source covers that market already; one
    whose outbreak is no longer open ended yesterday."""
    kept = {key: _d(row) for key, row in _d(events).items()}
    held = {_s(row.get("id")) for row in outbreaks}
    for key, row in kept.items():
        if row.get("source") == OUTBREAK and _s(row.get("outbreak")) not in held and _int(row.get("end")) >= day:
            kept[key] = {**row, "end": day - 1}
    for row in sorted(outbreaks, key=lambda row: _s(row.get("id"))):
        market, start, end = _s(row.get("market")), _int(row.get("begins")) + 1, _int(row.get("ends"))
        if market not in _d(model.get("settlements")) or not start <= day <= end:
            continue
        if any(_s(other.get("kind")) == "plague" and other.get("source") != OUTBREAK and covers(model, other, market)
               for other in running(kept, day).values()):
            continue
        output, demand, medicine = SEVERITY_K[max(1, min(5, _int(row.get("severity")) or 1))]
        key = f"{event_id('plague', market, start)}:{_s(row.get('kind'))}"
        kept.setdefault(key, {"kind": "plague", "scope": SETTLEMENT, "place": market, "start": day, "end": end,
                              "source": OUTBREAK, "outbreak": _s(row.get("id")),
                              "figures": {"output": {ALL: output}, "demand": {ALL: demand, "medicine": medicine}}})
    return kept


def disaster_events(events: Mapping[str, Any], disasters: list[Mapping[str, Any]], day: int
                    ) -> dict[str, dict[str, Any]]:
    """The events on ``day`` with each flood's and wildfire's own among them: in its region from the day it reaches its
    height to the day it has ended, a day sooner when the hero has made it so; one whose record is gone ended yesterday."""
    kept = {key: _d(row) for key, row in _d(events).items()}
    held = {_s(row.get("id")) for row in disasters}
    for key, row in kept.items():
        if row.get("source") == DISASTER and _s(row.get("disaster")) not in held and _int(row.get("end")) >= day:
            kept[key] = {**row, "end": day - 1}
    for row in sorted(disasters, key=lambda row: _s(row.get("id"))):
        start, end = (_int(row.get(name)) // (24 * 60) for name in ("high_from", "ends"))
        if _s(row.get("kind")) not in OF_NATURE:
            continue
        for key, held_row in kept.items():
            if held_row.get("source") == DISASTER and held_row.get("disaster") == row.get("id") \
                    and _int(held_row.get("end")) != end and _int(held_row.get("end")) >= day:
                kept[key] = {**held_row, "end": max(end, day - 1)}
        if start <= day <= end:
            kept.setdefault(event_id(_s(row.get("kind")), _s(row.get("region_id")), start), {
                "kind": _s(row.get("kind")), "scope": REGION, "place": _s(row.get("region_id")), "start": day,
                "end": end, "source": DISASTER, "disaster": _s(row.get("id"))})
    return kept


def _words(pressure: Mapping[str, Any]) -> str:
    return " ".join((_s(pressure.get("name")), _s(pressure.get("summary")), _s(pressure.get("pressure_id")))).casefold()


def fitting(pressure: Mapping[str, Any]) -> str:
    """The event a pressure calls for, by the words of its name and summary (section 11); "" when none fits."""
    text = _words(pressure)
    for kind in sorted(KINDS):
        if any(re.search(rf"\b{re.escape(word)}", text) for word in KINDS[kind].words):
            return kind
    return ""


def pressures_of(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's pressures as they stand (the turn's start): their region, the event they call for and severity."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules import pressures as _pressures

    runtime = _pressures._runtime(simulation)
    world_model = _d(_sections.world_model_of(simulation))
    out = []
    for row in _pressures._pressures(runtime):
        kind = fitting(row)
        region = _pressures._pressure_region(world_model, row)
        if kind and region and REGION in KINDS[kind].scopes:
            out.append({"pressure_id": _s(row.get("pressure_id")), "region": region, "kind": kind, "words": _words(row),
                        "severity": int(_pressures._severity(runtime, _s(row.get("pressure_id"))))})
    return sorted(out, key=lambda row: row["pressure_id"])


def season_starts(model: Mapping[str, Any], day: int) -> str:
    """The season beginning on ``day`` ("" when none does); a world with no seasonal goods has none (Q-238)."""
    from app.apps.rpg.foundation.core.seasons import season_on

    if not _l(model.get("seasonal")):
        return ""
    first = season_on(day, model)  # the world's own year, its seasons' lengths and its opening day (2.7)
    return first if day == 0 or season_on(day - 1, model) != first else ""


def season_length(model: Mapping[str, Any]) -> int:
    """A season's days: the shortest of the world's seasons that has any (six equal parts of the year without)."""
    from app.apps.rpg.foundation.core.seasons import calendar_figures

    return max(1, min((days for days in calendar_figures(model)["season_days"] if days), default=1))


def scheduled(model: Mapping[str, Any], events: Mapping[str, Any], day: int, *, pressures: list[dict[str, Any]],
              activity_k: int, shortages: Mapping[str, Mapping[str, int]], fires: tuple[int, int] = (0, 0)
              ) -> dict[str, dict[str, Any]]:
    """The events that begin on ``day`` (section 11), by id: the season's harvests, pressures' events, unrest from
    a long shortage and fires. ``shortages``: each market's staple groups' days short, as yesterday ended. ``fires``:
    the campaign's seed and the Settlements develop setting in hundredths."""
    found: dict[str, dict[str, Any]] = {}
    places = _d(model.get("settlements"))
    seasonal = {_s(group) for group in _l(model.get("seasonal"))}
    if season_starts(model, day):
        regions = sorted({_s(_d(row).get("region")) for row in places.values() if _s(_d(row).get("region"))
                          and seasonal & set(_d(_d(row).get("accept")))})
        for region in regions:
            draw = roll_k(f"harvest|{region}|{day}")
            chance = HARVEST_CHANCE_K * activity_k // 100
            kind = "bad_harvest" if draw < chance else "good_harvest" if draw >= F.K - chance else ""
            if kind and not already(events, kind, REGION, region, day):
                key, row = record(kind, REGION, region, day, "season", season_length(model))
                found[key] = row
    for pressure in pressures:
        kind, region = pressure["kind"], pressure["region"]
        if pressure["severity"] < PRESSURE_THRESHOLD or already(events, kind, REGION, region, day):
            continue
        if kind == "plague" and any(row.get("source") == OUTBREAK and region == _s(_d(places.get(_s(row.get("place")))).get("region"))
                                    for row in running(events, day).values()):
            continue  # after Sickness went off, an outbreak's own still runs there: the two would multiply
        if roll_k(f"pressure|{kind}|{region}|{day}") < PRESSURE_CHANCE_K * activity_k // 100:
            key, row = record(kind, REGION, region, day, "pressure")
            found.setdefault(key, row)
    for market in sorted(places):
        # once a shortage run: the day a staple has been short UNREST_AFTER days, never again while it lasts
        if any(_int(days) == UNREST_AFTER for group, days in sorted(_d(shortages.get(market)).items())
               if group in F.STAPLES) and not already(events, "unrest", SETTLEMENT, market, day):
            key, row = record("unrest", SETTLEMENT, market, day, "shortage")
            found.setdefault(key, row)
        if breaks_out(_s(_d(places[market]).get("size")), market, day, *fires) and not already(
                events, "fire", SETTLEMENT, market, day):
            key, row = record("fire", SETTLEMENT, market, day, "chance")
            found.setdefault(key, row)
    return found


def breaks_out(size: str, market: str, day: int, seed: int, develop_k: int) -> bool:
    """Whether a fire breaks out in a settlement of ``size`` on ``day`` (building-and-places.md, 4)."""
    if develop_k <= 0 or size not in FIRE_DAYS:
        return False
    drawn = int(hashlib.sha256(f"fire|{seed}|{market}|{day}".encode()).hexdigest()[:12], 16)
    return drawn % (FIRE_DAYS[size] * 100) < develop_k


def kept(events: Mapping[str, Any], day: int) -> dict[str, dict[str, Any]]:
    """The book's events less those ended more than ``KEPT_DAYS`` ago."""
    return {key: _d(row) for key, row in sorted(_d(events).items()) if _int(_d(row).get("end")) >= day - KEPT_DAYS}


def place_name(simulation: Mapping[str, Any], scope: str, place: str) -> str:
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.economy import market_trade

    world = _d(_sections.world_model_of(simulation))
    if scope == WORLD:
        return "the world"
    if scope == REGION:
        regions = _d(world.get("regions"))
        named = _s(_d(regions.get(place)).get("name")) if isinstance(regions, Mapping) else ""
        if not named:
            named = next((_s(_d(row).get("region_name")) for row in _d(world.get("locations")).values()
                          if _s(_d(row).get("region_id")) == place and _s(_d(row).get("region_name"))), "")
        return named or place
    return market_trade.market_name(simulation, place)


def fold_event(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """An economic event the game master proposes (section 17, Q-236): its kind one of the list, its scope fitting and
    its place a settlement or region of the economy, nothing of its kind already there, and none of the game
    master's in the world this week; then it runs as code says."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state.changes import EconomicEventStarted
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.health import outbreaks as _outbreaks
    from app.apps.rpg.rules.nature import proposed as _nature
    from app.apps.rpg.rules.settings import amount

    simulation = _d(_sections.simulation_state_of(document))
    kind_name, place = _s(payload.get("kind")), _s(payload.get("place"))
    kind = KINDS.get(kind_name)
    if kind is None:
        return refused(f"no economic event {kind_name!r}")
    day = market_trade.today(simulation)
    events = _d(_d(_sections.world_economy_of(simulation)).get(EVENTS))
    since = day - GM_EVERY_DAYS + 1
    week_has_one = (any(_s(_d(row).get("source")) == "game_master" and _int(_d(row).get("start")) >= since
                        for row in events.values())
                    or _outbreaks.proposed_since(simulation, since) or _nature.proposed_since(simulation, since))
    if kind_name in OF_NATURE:  # the land's to begin, in any campaign (living-nature.md, 4.5)
        if week_has_one:
            return refused("the game master's economic event this week has been")
        begun, why = _nature.proposed(simulation, kind=kind_name, region=place)
        return refused(why) if why else Folded(list(begun))
    if not market_trade.active(simulation):
        return refused("this campaign keeps no economy")
    model = market_trade.model_of(simulation)
    places = _d(model.get("settlements"))
    regions = {_s(_d(row).get("region")) for row in places.values()} - {""}
    scope = WORLD if place in ("", WORLD) else SETTLEMENT if place in places else REGION if place in regions else ""
    if not scope:
        return refused(f"{place!r} is no settlement or region of the economy")
    if scope not in kind.scopes:
        return refused(f"{kind_name} does not happen to a {scope}")
    if already(events, kind_name, scope, "" if scope == WORLD else place, day):
        return refused(f"{kind_name} is already under way there")
    if week_has_one:
        return refused("the game master's economic event this week has been")
    if kind_name == "plague" and amount(simulation, "sickness") > 0:  # health's to place (disease-and-medicine.md, 7)
        said = " ".join(_s(payload.get(name)) for name in ("told", "reason", "summary", "place"))
        begun, why = _outbreaks.proposed(simulation, settlement=place if scope == SETTLEMENT else "",
                                         region=place if scope == REGION else "", words=said, today=day)
        return refused(why) if why else Folded(list(begun))
    key, row = record(kind_name, scope, "" if scope == WORLD else place, day + 1, "game_master")
    named = _s(payload.get("building_id"))
    if named and kind_name == "fire" and scope == SETTLEMENT:  # where it starts, if the hero knows of the building
        from app.apps.rpg.rules.places.causes import may_burn

        if may_burn(simulation, place, named):
            row["building"] = named
    return Folded([EconomicEventStarted(event_id=key, event=row)])


__all__ = ["ALL", "EVENTS", "Effects", "HARVESTS", "KINDS", "Kind", "NAMES", "DISASTER", "OF_NATURE", "OUTBREAK",
           "REGION", "SETTLEMENT", "SOURCES", "TALLY", "WORLD", "FESTIVAL_DEMAND_K", "already", "breaks_out",
           "closed_regions", "covers", "effects", "event_id", "disaster_events", "festival", "fitting", "fold_event",
           "kept", "outbreak_events", "place_name", "pressures_of", "record", "roll_k", "running", "scheduled",
           "season_length", "season_starts", "tax_add_k"]
