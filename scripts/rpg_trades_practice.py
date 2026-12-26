"""How long a trade takes (docs/rpg/design/professions.md, section 14): the days to ``able`` and to master.

``rpg_economy_sim.py`` runs it with its other bands, on every fixture campaign; ``counts`` is what a world's own test
calls. For every trade with something to make it plays a hero who does nothing else, by the rules' own practice
(``trades.practised``, ``piece_points``), in every town they could live in:

- **well**: each day the lesson, then the pieces that give most for their minutes, a pattern learned where one is to be
  had, and a journey for patterns or goods when it brings more than the days it takes;
- **plainly**: one lesson or one piece a day.

What isn't played: coin (the money's bands are ``rpg_trades_sim.py``'s), trust (whoever teaches anybody teaches this
hero) and luck (a masterpiece takes as many tries as its odds say, a pattern found by taking apart takes two pieces).
Nothing is rolled. The bands: with a teacher in the town ``able`` in 8 to 15 days well played and in 45 plainly;
without one in 40 well played; nobody a master in fewer than 40. A trade whose way is closed is named with why.
"""
from __future__ import annotations

import heapq
from collections.abc import Iterator, Mapping
from typing import Any, NamedTuple

from rpg_trades_sim import grounds_round

from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.foundation.state.changes import PieceMade
from app.apps.rpg.rules.aspirations import trades as able_people
from app.apps.rpg.rules.crafts import acts, knowing, making, stands, teachers, writings
from app.apps.rpg.rules.crafts import materials as M
from app.apps.rpg.rules.crafts import patterns as P
from app.apps.rpg.rules.crafts import recipes as R
from app.apps.rpg.rules.crafts import trades as T
from app.apps.rpg.rules.economy import crafting, market_trade, quotes
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.undertakings.people import residents
from app.apps.rpg.foundation.state.settlements import settlement_of

LIMIT = 900  # days after which a way counts as closed
DAY = F.WORK_HOURS_A_DAY * T.HOUR
BONUS = 3  # the hero's attribute on a check
WELL, PLAINLY, ALONE = (8, 15), 45, 40
MASTER_LEAST = 40
RANK = {level: n for n, level in enumerate(("", C.LEARNING, C.ABLE, C.MASTER))}


class Piece(NamedTuple):
    """One thing of the trade, as a town's maker finds it: how far its goods and its pattern are, in days."""

    id: str
    rarity: str
    minutes: int
    goods: int
    pattern: int
    learning: int


def _roads(model: Mapping[str, Any], start: str) -> dict[str, int]:
    """The days on the road from one market to every other."""
    near: dict[str, list[tuple[str, int]]] = {}
    for row in (model.get("routes") or {}).values():
        near.setdefault(row["a"], []).append((row["b"], int(row["days"])))
        near.setdefault(row["b"], []).append((row["a"], int(row["days"])))
    found, waiting = {start: 0}, [(0, start)]
    while waiting:
        far, here = heapq.heappop(waiting)
        for there, days in near.get(here, ()):
            if far + days < found.get(there, LIMIT):
                found[there] = far + days
                heapq.heappush(waiting, (far + days, there))
    return found


class World:
    """A world's towns as a learner sees them."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.simulation, self.model = simulation, market_trade.model_of(simulation)
        self.seen = knowing.known(simulation, everything=True)
        world, book = simulation["world_model"], market_trade.book_of(simulation)
        self.towns = sorted(self.model["settlements"])
        self.stations: dict[str, set[str]] = {town: {""} for town in self.towns}
        for row in (world.get("providers") or {}).values():
            if (town := settlement_of(world, str(row.get("location_id") or ""))) in self.stations:
                self.stations[town] |= {one for one in crafting.STATION_NAMES if crafting.rents(simulation, row, one)}
        self.made = [made for one in R.makeable(simulation) if not (made := R.recipe(simulation, one)).get("refused")]
        groups = sorted({group for made in self.made for group in made["units"]})
        self.goods = {town: {group for group in groups if quotes.sellers(
            self.model, book, town, M.good_for(simulation, group)[0])} for town in self.towns}
        for town in self.towns:
            for place in grounds_round(simulation, town):
                self.goods[town] |= set(stands.bears(simulation, place))
        self.people = residents(simulation)
        self.sold: dict[str, set[str]] = {town: set() for town in self.towns}
        for one, where in self.seen.elsewhere.items():
            for provider in (row.removeprefix("offer:") for row in where if row.startswith("offer:")):
                keeper = (world.get("providers") or {}).get(provider.split("|")[0]) or {}
                if (town := settlement_of(world, str(keeper.get("location_id") or ""))) in self.sold:
                    self.sold[town].add(one)

    def teacher(self, town: str, trade: str) -> str:
        """The highest level somebody of the town teaches a trade at."""
        best = ""
        for who in self.people.get(town) or ():
            level = able_people.levels(self.simulation, who).get(trade, "")
            if RANK.get(level, 0) > max(RANK[best], RANK[C.LEARNING]) and teachers.person(
                    self.simulation, who).get("teaches") != teachers.NOBODY:
                best = level
        return best

    def pieces(self, trade: str, home: str) -> list[Piece]:
        """What can be made with a home in a town: nothing whose station isn't there."""
        far, found = _roads(self.model, home), []
        for made in self.made:
            if made["trade"] != trade or made["station"] not in self.stations[home]:
                continue
            away = [self._goods(far, group) for group in made["units"]] + [self._thing(far, item) for item in made["items"]]
            minutes = max(1, int(made["hours"] * T.HOUR))
            pattern, learning = self._pattern(far, made, minutes)
            if max([0, pattern, *away]) < LIMIT:
                found.append(Piece(made["id"], made["rarity"], minutes, max([0, *away]), pattern, learning))
        return found

    def _goods(self, far: Mapping[str, int], group: str) -> int:
        there = [days for town, days in far.items() if group in self.goods.get(town, ())]
        return min(there, default=1 if self.seen.has_group(group) else LIMIT)

    def _thing(self, far: Mapping[str, int], item: str) -> int:
        there = [days for town, days in far.items() if item in self.sold.get(town, ())]
        return min(there, default=1 if self.seen.there(item) else LIMIT)

    def _pattern(self, far: Mapping[str, int], made: Mapping[str, Any], minutes: int) -> tuple[int, int]:
        """(the days to where its pattern can be learned, the minutes learning takes): taught, read or taken apart."""
        if not made["pattern"]:
            return 0, 0
        ways = []
        taught = {who for who in self.seen.taught.get(made["id"], ()) if who}
        for town, days in far.items():
            if taught & set(self.people.get(town) or ()):
                ways.append((days, P.HOURS.get(made["rarity"], 1) * T.HOUR))
            if self.sold.get(town, set()) & set(self.seen.written.get(made["id"], ())):
                ways.append((days, writings.READ_MINUTES))
            if made["id"] in self.sold.get(town, ()):
                ways.append((days, minutes))  # two of them, half the hours each
        if not ways and knowing.pattern_to_be_had(self.seen, made["id"]):
            ways.append((1, minutes))
        return min(ways, default=(LIMIT, 0))

    def named_work(self, trade: str) -> bool:
        """Whether a great piece of the trade is anywhere to be studied."""
        from app.apps.rpg.rules.interactions.gear_items import definition

        return any(acts.named_work(self.simulation, definition(self.simulation, one) or {}) == trade
                   for one in self.seen.all_ids())


class Way(NamedTuple):
    """A trade played to its end."""

    able: int | None
    master: int | None
    patterns: int
    last: str
    closed: str


class Learner:
    """One hero, one trade, one home: a campaign of which only the clock and the crafts part move."""

    def __init__(self, world: World, trade: str, home: str, *, taught: bool = True) -> None:
        self.world, self.trade = world, trade
        self.simulation = {**world.simulation, "crafts": C.part_of(None)}
        self.pieces = world.pieces(trade, home)
        self.teacher = world.teacher(home, trade) if taught else ""
        far = _roads(world.model, home)
        self.master_far = min((days for town, days in far.items() if world.teacher(town, trade) == C.MASTER), default=None
                              ) if taught else None
        self.day, self.known, self.tries, self.fetched = 0, set(), 0.0, set()
        self.start = clock(world.simulation) // 1440
        self.left, self.points, self.last = DAY, 0, ""
        self.finer = {level: knowing.nothing_finer(self.simulation, trade, world.seen) for level in (C.ABLE,)}

    def new_day(self, days: int = 1) -> None:
        self.day += days
        environment = {**(self.simulation.get("environment") or {}), "absolute_minutes": (self.start + self.day) * 1440}
        self.simulation["environment"] = environment
        self.left, self.points = DAY, 0

    @property
    def level(self) -> str:
        return T.level(self.simulation, self.trade) if self.trade in T.held(self.simulation) else ""

    @property
    def row(self) -> Mapping[str, Any]:
        return T.held(self.simulation).get(self.trade) or {}

    def _take(self, change: Any) -> None:
        if change is not None:
            self.simulation["crafts"] = C.apply(self.simulation["crafts"], change)

    def practise(self, points: int, **how: Any) -> int:
        after = T.practised(self.simulation, self.trade, points, **how)
        self._take(after.change)
        self.points += after.points
        self.last = self.last or str(self.row.get("master_met") or "")
        return after.points

    def lesson(self) -> bool:
        enough = T.practice(self.simulation, self.trade) >= T.MASTER_AT and self.row.get("master_met")
        if enough or RANK[self.teacher] <= RANK[self.level] or self.left < teachers.LESSON_MINUTES:
            return False
        self.left -= teachers.LESSON_MINUTES
        self.practise(T.LESSON_POINTS, lesson=True, master_met="a master" if self.teacher == C.MASTER else "")
        return True

    def worth(self, piece: Piece) -> tuple[int, bool]:
        return T.piece_points(self.simulation, self.trade, piece.id, piece.rarity,
                              nothing_finer=self.finer.get(self.level, False))

    def opened(self) -> Iterator[Piece]:
        return (piece for piece in self.pieces if T.opens(self.level, piece.rarity))

    def at_hand(self, piece: Piece) -> bool:
        return (piece.goods == 0 or piece.id in self.fetched) and (piece.pattern == 0 or piece.id in self.known)

    def cost(self, piece: Piece) -> int:
        return piece.minutes + (0 if piece.id in self.known else piece.learning)

    def make(self, piece: Piece) -> int:
        points, repeat = self.worth(piece)
        self.left -= self.cost(piece)
        self.known.add(piece.id)
        best = ""
        if self.row.get("level") == C.ABLE and T.practice(self.simulation, self.trade) >= T.MASTER_AT and self.wanted == piece.rarity:
            made = R.recipe(self.simulation, piece.id)
            odds = making.odds(BONUS + T.BONUS[C.ABLE], making.difficulty(self.simulation, piece.rarity))
            self.tries += 1 - odds["rougher"] / 100
            best = made["id"] if self.tries >= 1 else ""
        gained = self.practise(points, repeat=repeat, masterpiece=best)
        self._take(PieceMade(definition_id=piece.id, counted=gained > 0))
        return gained

    @property
    def wanted(self) -> str:
        """The rarity a masterpiece has to be here, of what this home lets the hero make."""
        rarities = {piece.rarity for piece in self.pieces}
        return next((one for one in ("rare", "uncommon", "epic", "legendary") if one in rarities), "")

    def best(self) -> Piece | None:
        """The piece at hand that gives most for its minutes, of those that fit in what is left of the day."""
        fits = [piece for piece in self.opened() if self.at_hand(piece) and self.cost(piece) <= self.left]
        if T.practice(self.simulation, self.trade) >= T.MASTER_AT and not self.row.get("masterpiece"):
            if tried := [piece for piece in fits if piece.rarity == self.wanted]:
                return min(tried, key=lambda piece: (self.cost(piece), piece.id))
        gives = [(self.worth(piece)[0], piece) for piece in fits]
        gives = [(points, piece) for points, piece in gives if points > 0]
        return max(gives, key=lambda row: (row[0] / self.cost(row[1]), row[0], row[1].id), default=(0, None))[1]

    def learn_ahead(self) -> bool:
        """A pattern learned today for a piece that takes the whole of another day."""
        for piece in sorted(self.opened(), key=lambda one: (one.learning, one.id)):
            if piece.learning and piece.pattern == 0 and piece.id not in self.known and piece.learning <= self.left:
                self.left -= piece.learning
                self.known.add(piece.id)
                return True
        return False

    def journey(self, gained: int) -> bool:
        """The journey that brings more than the days it takes, for patterns and goods there: whether one was made."""
        trips: dict[int, list[Piece]] = {}
        for piece in self.opened():
            if not self.at_hand(piece):
                trips.setdefault(max(piece.goods, 0 if piece.id in self.known else piece.pattern), []).append(piece)
        worth = {days: sum(self.worth(piece)[0] + T.REPEATS - 1 for piece in found) - 2 * days * gained
                 for days, found in trips.items()}
        if not worth or max(worth.values()) <= 0:
            return False
        days = max(sorted(worth), key=worth.__getitem__)
        for piece in trips[days]:
            self.known.add(piece.id)
            self.fetched.add(piece.id)
        self.new_day(2 * days)
        return True

    def a_day(self, plainly: bool) -> int:
        """One day's work: the points it brought."""
        if self.lesson() and plainly:
            return self.points
        while (piece := self.best()) is not None:
            before = self.points
            self.make(piece)
            trying = T.practice(self.simulation, self.trade) >= T.MASTER_AT and not self.row.get("masterpiece")
            if plainly or (self.points == before and not trying) or (self.points >= T.DAY_MOST and not trying):
                break
        if not plainly:
            while self.learn_ahead():
                pass
        return self.points

    def last_of_it(self) -> None:
        """The last of the trade, once there is practice enough: from a master away, or a named work."""
        if self.row.get("master_met") or T.practice(self.simulation, self.trade) < T.MASTER_AT:
            return
        if self.master_far is not None:
            self.new_day(2 * self.master_far)
            self.practise(0, lesson=True, master_met="a master")
        elif self.world.named_work(self.trade):
            self.new_day(2)
            self.practise(0, master_met="a named work")

    def played(self, *, plainly: bool = False) -> Way:
        able = None
        idle = 0
        while self.day < LIMIT:
            self.new_day()
            gained = self.a_day(plainly)
            if able is None and RANK[self.level] >= RANK[C.ABLE]:
                able = self.day
            self.last_of_it()
            if self.level == C.MASTER:
                return Way(able, self.day, self._patterns(), self.last, "")
            trying = T.practice(self.simulation, self.trade) >= T.MASTER_AT and self.wanted not in ("", "common")
            moved = self.points < T.DAY_MOST and self.journey(gained)
            idle = 0 if gained or trying or moved else idle + 1
            if idle > 2:
                break
        return Way(able, None, self._patterns(), self.last, self._closed())

    def _patterns(self) -> int:
        learnt = {piece.id for piece in self.pieces if piece.learning}
        return len(self.known & learnt)

    def _closed(self) -> str:
        if not self.level:
            return "nothing begins it"
        if self.level == C.LEARNING:
            return "it can be begun and not followed without a teacher"
        if not self.wanted:
            return "nothing above common can be made"
        return f"it stops at {T.practice(self.simulation, self.trade)} of practice"


def counts(name: str, simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The days of one world's trades, held to their bands."""
    world, broken, rows, left_out = World(simulation), [], {}, {}
    if not market_trade.active(simulation):
        return {"name": f"practice {name}", "trades": {}, "left_out": {}, "broken": []}
    for trade in (one for one in T.TRADES if one != T.MASONRY):
        homes = [town for town in world.towns if world.pieces(trade, town)]
        if not homes:
            left_out[trade] = "nothing to make"
            continue
        ways: dict[str, Way] = {}
        for kind, taught, plainly in (("taught", True, False), ("plainly", True, True), ("alone", False, False)):
            where = [home for home in homes if not taught or world.teacher(home, trade)]
            played = [Learner(world, trade, home, taught=taught).played(plainly=plainly) for home in where]
            if played:
                ways[kind] = min(played, key=lambda way: (way.able or LIMIT, way.master or LIMIT))
                if not taught:
                    continue
                if masters := [way for way in played if way.master]:
                    best = min(masters, key=lambda way: way.master)
                    ways[f"{kind}, to master"] = best
        rows[trade] = {kind: way._asdict() for kind, way in ways.items()}
        broken += _held(f"{name}: {trade}", ways, left_out, trade)
    return {"name": f"practice {name}", "trades": rows, "left_out": left_out, "broken": broken}


def _held(who: str, ways: Mapping[str, Way], left_out: dict[str, str], trade: str) -> list[str]:
    broken = []
    if way := ways.get("taught"):
        if way.able is None or not WELL[0] <= way.able <= WELL[1]:
            broken.append(f"{who}: able in {way.able} days with a teacher, played well")
        if (plain := ways["plainly"]).able is None or plain.able > PLAINLY:
            broken.append(f"{who}: able in {plain.able} days with a teacher, played plainly")
    if (way := ways["alone"]).able is None:
        left_out[trade] = f"alone: {way.closed}"
    elif way.able > ALONE:
        broken.append(f"{who}: able in {way.able} days without a teacher")
    broken += [f"{who}: a master in {way.master} days ({kind})" for kind, way in ways.items()
               if way.master is not None and way.master < MASTER_LEAST]
    return broken


__all__ = ["Learner", "World", "counts"]
