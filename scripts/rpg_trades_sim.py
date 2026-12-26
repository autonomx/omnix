"""The trades' money (docs/rpg/design/professions.md, section 14): what a day at the bench can leave a hero.

``rpg_economy_sim.py`` runs it with its other bands, on every fixture campaign; ``bands`` is what a world's own test
calls. Nothing here is rolled: a piece is worth the mean over all twenty rolls of its check. For every town, at levels
1, 5 and 10, for a hero of every trade level with an attribute bonus of +3 and +5:

- each recipe's result, a special material in it or not, is worth at most 1.25 times what goes in;
- a whole day of ten hours at a station there, one recipe over and over or the best mix of them, leaves at most the
  level's quest reward: the goods bought at the market's ask, the pieces sold to the shops there while their coin
  lasts, the station's rent off;
- so does a day that begins with gathering, whose goods cost nothing;
- a month's gathering on the grounds of a town's region, sold there, brings at most a day's paid work a day;
- taking apart what a shop sells is a loss.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from functools import cached_property
from typing import Any

from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.foundation.state.coin_book import cash_of
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.crafts import apart, making, orders, special, stands
from app.apps.rpg.rules.crafts import materials as M
from app.apps.rpg.rules.crafts import recipes as R
from app.apps.rpg.rules.crafts import trades as T
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import crafting, livelihood, market_trade, quotes, trade
from app.apps.rpg.rules.interactions.gear_items import definition, instance_row, value_of
from app.apps.rpg.foundation.state.settlements import settlement_of

LEVELS = (1, 5, 10)
TRADE_LEVELS = ("", C.LEARNING, C.ABLE, C.MASTER)
ATTRIBUTES = (3, 5)
WORTH_K = 1250  # a result against its inputs: the fifth a recipe leaves is a quarter of what goes in
DAY = F.WORK_HOURS_A_DAY * T.HOUR
GOES = DAY // F.GATHER_MINUTES
MONTH = 30


def at_level(simulation: Mapping[str, Any], level: int, trade_level: str = "", pack: Iterable[Mapping[str, Any]] = ()
             ) -> dict[str, Any]:
    """The campaign with a hero of ``level`` who is at ``trade_level`` in every trade and carries ``pack``."""
    held = {one: {"level": trade_level, "practice": 0} for one in T.TRADES} if trade_level else {}
    items = [dict(row) for row in pack]
    return {**simulation, "crafts": {**C.part_of(None), C.TRADES: held}, "present_npc_state": {},
            "player_state": {**simulation["player_state"], "level": level, "inventory_state": {"items": items}}}


def _goods_cost(simulation: Mapping[str, Any], made: Mapping[str, Any]) -> int:
    return sum(count * made["bases"][group] for group, count in made["units"].items()) + R.items_worth(simulation, made["items"])


def recipes_of(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every recipe of the world at the hero's level, each number of bundles of a shot a recipe of its own."""
    found = []
    for one in R.makeable(simulation):
        first = R.recipe(simulation, one)
        if first.get("refused"):
            continue
        found.append(first)
        if first["shots"] and not first["own"]:
            for number in range(first["number"] + 1, first["number"] + 5):
                more = R.recipe(simulation, one, number=number)
                if not more.get("refused") and more["number"] == number:
                    found.append(more)
    return found


def with_specials(simulation: Mapping[str, Any], found: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The recipes a special material of the world changes, with it in them (5.3)."""
    world = simulation["world_model"]
    written = [str(row.get("item_id")) for row in (world.get("professions") or {}).get("materials") or ()]
    names = written or sorted({str(row.get("id")) for row in world.get("items") or ()} | set(world.get("item_definitions") or ()))
    out = []
    for one in names:
        row = definition(simulation, one) if special.row_of(simulation, one) else {}
        if not row:
            continue
        carrying = {**simulation, "player_state": {**simulation["player_state"], "inventory_state": {
            "items": [instance_row(simulation, row, quantity=1)]}}}
        out += [changed for made in found if special.fits(special.row_of(simulation, one), made["kind"])
                and not (changed := special.put_in(carrying, made, (one,))).get("stopped")]
    return out


class Town:
    """One market town as a maker finds it: its goods, its stations and its shops."""

    def __init__(self, simulation: Mapping[str, Any], market: str) -> None:
        self.market, self.model, self.book = market, market_trade.model_of(simulation), market_trade.book_of(simulation)
        world = simulation["world_model"]
        providers = [(key, row) for key, row in sorted((world.get("providers") or {}).items()) if isinstance(row, dict)]
        self.keepers = [row for key, row in providers if settlement_of(world, str(row.get("location_id") or "")) == market]
        self.shops = [row for row in self.keepers if "shop_goods" in (row.get("service_kinds") or ())]
        self.simulation = simulation
        self._sold: dict[tuple[Any, ...], tuple[int, frozenset[str]]] = {}

    @cached_property
    def stations(self) -> set[str]:
        return {one for one in crafting.STATION_NAMES if any(crafting.rents(self.simulation, row, one) for row in self.keepers)}

    @cached_property
    def wage_k(self) -> int:
        return livelihood.hourly_k(self.simulation, self.market)

    def rent(self, minutes: int) -> int:
        return max(1, F.half_up(self.wage_k * minutes * F.STATION_RENT_K, F.K * F.K * T.HOUR)) if minutes else 0

    def day_of_work(self) -> int:
        return F.half_up(self.wage_k * F.WORK_HOURS_A_DAY * F.WORK_WELL_K, F.K * F.K)

    def goods(self, group: str, count: int) -> int | None:
        """What ``count`` units of a group cost here, from whoever asks least for all of them (None: they have fewer);
        a good nobody here deals in was brought along, at its base price, which no market asks less than."""
        if count <= 0:
            return 0
        good = M.good_for(self.simulation, group)[0]
        if not quotes.sellers(self.model, self.book, self.market, good):
            return count * R.group_base(self.simulation, group)
        asked = [quotes.hero_buys(self.model, self.book, self.market, good, holder, count)
                 for holder in quotes.sellers(self.model, self.book, self.market, good)
                 if quotes.count_of(self.book, holder, self.market, good) >= count]
        return min(asked, default=None)

    def sells_for(self, stack: Mapping[str, Any], count: int, bundles: int) -> tuple[int, frozenset[str]]:
        """(the most a shop here gives for a stack, the accounts of the shops that would have it)."""
        key = (stack["item_id"], count, bundles)
        if key not in self._sold:
            best, accounts = 0, set()
            for shop in self.shops:
                stood = {**self.simulation, "player_state": {
                    **self.simulation["player_state"], "location_id": shop["location_id"],
                    "current_location_id": shop["location_id"], "inventory_state": {"items": [dict(stack)]}}}
                out = trade.sell(stood, stack["item_id"], str(shop.get("provider_id") or ""),
                                 bundles or None, bundles=bool(bundles))
                paid = 0 if out is None or out.refused else sum(
                    one.delta_copper for one in out.changes if type(one).__name__ == "PurseChanged")
                if paid > 0:
                    best = max(best, paid * (1 if bundles else count))
                    accounts.add(trade.paid_by(stood, shop))
            self._sold[key] = (best, frozenset(accounts))
        return self._sold[key]

    def till(self, accounts: Iterable[str]) -> int:
        """The coin of the shops that buy: they pay for no more than they have (Q-231)."""
        return sum(10 ** 9 if one.startswith("mint:") else cash_of(self.book, one) for one in accounts)


def _stack(added: Any) -> dict[str, Any]:
    """The row an ``ItemAdded`` puts into the pack."""
    return {"item_id": added.item_id, "name": added.name, "qty": added.quantity, "category": added.category,
            "definition_id": added.definition_id, "gear": added.gear, **added.fields}


def mean_price(town: Town, simulation: Mapping[str, Any], made: Mapping[str, Any], bonus: int, ends: dict[Any, Any]
               ) -> tuple[float, frozenset[str], dict[str, float]]:
    """(what the piece sells for, over all twenty rolls; who buys; the units spared, over all twenty rolls)."""
    target = making.difficulty(simulation, made["rarity"])
    total, buyers, spared = 0.0, frozenset(), dict[str, float]()
    level = T.level(simulation, made["trade"]) if made["trade"] else ""
    for natural in range(1, 21):
        step = making.step_of(natural, natural + bonus, target)
        key = (made["id"], made["number"], level, step, (made.get("special") or {}).get("definition_id"))
        if key not in ends:
            added, _told, left = making._come_out(simulation, made, step)
            ends[key] = (_stack(added), left)
        stack, left = ends[key]
        paid, accounts = town.sells_for(stack, made["count"], made["bundles"])
        total, buyers = total + paid / 20, buyers | accounts
        for group, count in left.items():
            spared[group] = spared.get(group, 0) + count / 20
    return total, buyers, spared


class Day:
    """What is made in a day, and what it leaves: goods bought beyond those gathered, rent, and the shops' coin."""

    def __init__(self, town: Town, minutes: int, gathered: Mapping[str, float]) -> None:
        self.town, self.left, self.gathered = town, minutes, gathered
        self.units: dict[str, float] = {}
        self.worked = self.items = 0
        self.sales: list[tuple[float, frozenset[str]]] = []

    def leaves(self, units: Mapping[str, float], worked: int, items: int, sales: list[tuple[float, frozenset[str]]]
               ) -> float | None:
        """What such a day leaves the hero, over a day that makes nothing; None when the goods aren't to be had."""
        cost = self.town.rent(worked) + items
        for group, count in units.items():
            bought = self.town.goods(group, int(max(0, count - self.gathered.get(group, 0)) + 0.5))
            if bought is None:
                return None
            cost += bought
        buyers = frozenset().union(*(accounts for _paid, accounts in sales)) if sales else frozenset()
        return min(sum(paid for paid, _accounts in sales), self.town.till(buyers)) - cost

    def add(self, made: Mapping[str, Any], price: tuple[float, frozenset[str], dict[str, float]], items: int) -> bool:
        """One more of ``made``, if there is time and it pays."""
        minutes = made["hours"] * T.HOUR
        if minutes > self.left or not price[0]:
            return False
        units = dict(self.units)
        for group, count in made["units"].items():
            units[group] = units.get(group, 0) + count - price[2].get(group, 0)
        after = (units, self.worked + minutes, self.items + items, [*self.sales, (price[0], price[1])])
        now, then = self.leaves(self.units, self.worked, self.items, self.sales), self.leaves(*after)
        if then is None or now is None or then <= now:
            return False
        (self.units, self.worked, self.items, self.sales), self.left = after, self.left - minutes
        return True

    def total(self) -> float:
        return self.leaves(self.units, self.worked, self.items, self.sales) or 0.0


def best_day(town: Town, offered: list[tuple[Mapping[str, Any], Any, int]], minutes: int = DAY,
             gathered: Mapping[str, float] | None = None) -> tuple[float, str]:
    """(what the best day here leaves, what is made in it): each recipe alone, then two mixes of them all."""
    best, what = 0.0, "nothing"

    def tried(order: list[tuple[Mapping[str, Any], Any, int]], name: str) -> None:
        nonlocal best, what
        day = Day(town, minutes, gathered or {})
        for made, price, items in order:
            while day.add(made, price, items):
                pass
        if day.total() > best:
            best, what = day.total(), name

    paying = []
    for one in offered:
        alone = Day(town, minutes, gathered or {})
        if alone.add(*one):
            paying.append((alone.total() / one[0]["hours"], one))
            tried([one], one[0]["id"])
    tried([one for _pays, one in sorted(paying, key=lambda row: (-row[1][1][0], row[1][0]["id"]))], "the dearest first")
    tried([one for pays, one in sorted(paying, key=lambda row: (-row[0], row[1][0]["id"]))], "what pays an hour best first")
    return best, what


def grounds_round(simulation: Mapping[str, Any], town: str) -> list[str]:
    """The wild places a maker of the town walks to: those of its region that bear something."""
    places = simulation["world_model"].get("locations") or {}
    regions = {row.get("region_id") for key, row in places.items() if settlement_of(simulation["world_model"], key) == town}
    return [key for key, row in sorted(places.items()) if row.get("region_id") in regions and stands.bears(simulation, key)]


def a_go(simulation: Mapping[str, Any], group: str, bonus: int) -> float:
    """The units a go at a ground finds, over all twenty rolls: a healer's herbs by the weather's fairest day."""
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.settings import check_shift

    level = T.level(simulation, stands.GATHERS[group]) if group in stands.GATHERS else ""
    target, found = DIFFICULTIES["moderate"] + check_shift(simulation), 0
    for natural in range(1, 21):
        total = natural + bonus + (T.BONUS[level] if level else 0)
        if total >= target or natural == 20:
            found += stands._found(group, level, total >= target + stands.STRONG_BY or natural == 20)
    return found / 20


def gathering_month(simulation: Mapping[str, Any], town: Town, bonus: int) -> tuple[float, dict[str, float]]:
    """(what a month of nothing but gathering brings a day on average, sold here each day to a market that uses up
    each night what it uses in a day; the units of each group a day)."""
    per_go = {group: a_go(simulation, group, bonus) for group in stands.GOODS}
    left = {}
    for place in grounds_round(simulation, town.market):
        for group, rich in stands._rich(simulation, place).items():
            left[place, group] = [float(stands.FULL[group][rich]), float(stands.FULL[group][rich])]
    earned, units, stocked = 0.0, dict[str, float](), dict[str, float]()
    for _day in range(MONTH):
        taken: dict[str, float] = {}
        for _go in range(GOES):
            offers = []
            for (place, group), (there, _full) in left.items():
                got = min(there, per_go[group])
                before = taken.get(group, 0)
                paid = (_brings(town, simulation, group, before + got, stocked.get(group, 0))
                        - _brings(town, simulation, group, before, stocked.get(group, 0)))
                offers.append((paid, place, group, got))
            if not offers or (best := max(offers))[0] <= 0:
                break
            paid, place, group, got = best
            earned, taken[group], left[place, group][0] = earned + paid, taken.get(group, 0) + got, left[place, group][0] - got
        for group, got in taken.items():
            units[group] = units.get(group, 0) + got / MONTH
        for group in units:
            stocked[group] = max(0.0, stocked.get(group, 0) + taken.get(group, 0) - _used_a_day(town, simulation, group))
        for (_place, group), row in left.items():
            a_day = max(stands.MEDICINE_A_DAY.values()) if group == "medicine" else stands.A_DAY[group]
            row[0] = min(row[1], row[0] + a_day / C.STAND_PARTS)
    return earned / MONTH, units


def _used_a_day(town: Town, simulation: Mapping[str, Any], group: str) -> float:
    return quotes.target(town.model, town.market, M.good_for(simulation, group)[0]) / F.BUFFER_DAYS


def _brings(town: Town, simulation: Mapping[str, Any], group: str, count: float, stocked: float = 0) -> float:
    """What the town gives for so many units of a gathered good, with ``stocked`` sold to it before and not yet used:
    its market's bid, else what a shop that buys such things gives."""
    if count <= 0:
        return 0.0
    good = M.good_for(simulation, group)[0]
    if quotes.sellers(town.model, town.book, town.market, good):
        whole = max(1, int(count + 0.5))
        return quotes.hero_sells(town.model, town.book, town.market, good, whole, already=int(stocked)) * count / whole
    return town.sells_for(_stack(M.good_row(simulation, group, 1)), 1, 0)[0] * count


def _apart(name: str, simulation: Mapping[str, Any], broken: list[str]) -> int:
    """Everything a shop sells, bought and taken apart: what comes back is worth less than was paid."""
    seen = 0
    for provider, offers in sorted((simulation["world_model"].get("offers") or {}).items()):
        for offer in offers or ():
            added = next(iter((offer.get("effects") or {}).get("items_added") or ()), {})
            one = str(added.get("item_id") or "")
            price = trade.copper(offer.get("price") or {}) // max(1, int(added.get("quantity") or 1))
            row = definition(simulation, one) if one and price else {}
            made = R.recipe(simulation, one) if row else {"refused": "no such thing"}
            if made.get("refused") or made["shots"] or not made["trade"]:
                continue
            seen += 1
            stack = instance_row(simulation, row, quantity=1)
            back = apart.comes_back(simulation, stack, made)
            worth = sum(count * made["bases"][group] for group, count in back.items())
            if worth >= price:
                broken.append(f"{name}: {one} bought of {provider} for {price} gives back goods worth {worth}")
    return seen


def bands(name: str, simulation: Mapping[str, Any], levels: Iterable[int] = LEVELS) -> dict[str, Any]:
    """The money of one world's trades, held to its bands."""
    broken: list[str] = []
    counted = {"recipes": 0, "specials": 0, "apart": 0, "days": 0}
    closest = {"bench": (0.0, ""), "gathered": (0.0, ""), "gathering": (0.0, ""), "orders": (0.0, "")}

    def held_to(band: str, paid: float, most: int, where: str) -> None:
        counted["days"] += 1
        share = round(paid / max(1, most), 3)
        if share > closest[band][0]:
            closest[band] = (share, where)
        if paid > most:
            broken.append(f"{where} leaves {paid:.0f} > {most}")

    for level in levels:
        plain = at_level(simulation, level, C.ABLE)
        found, quest = recipes_of(plain), budget(plain, level).quest_reward.copper.high
        marked = with_specials(plain, found)
        counted["recipes"], counted["specials"] = counted["recipes"] + len(found), counted["specials"] + len(marked)
        for made in (*found, *marked):
            worth, inputs = made["worth"], _goods_cost(plain, made)
            if made.get("special"):
                stack = instance_row(plain, made["row"], level=level, quantity=1)
                worth = made["count"] * value_of(plain, stack)
            if worth * F.K > inputs * WORTH_K:
                with_it = f" with {made['special']['name']}" if made.get("special") else ""
                broken.append(f"{name} level {level}: {made['id']}{with_it} is worth {worth} from {inputs} of inputs")
        for made in found:  # one order a week and settlement (section 9), and what is left of it when the goods are paid
            if made["rarity"] in ("uncommon", "rare"):
                held_to("orders", orders.price_of(plain, made["id"]) - _goods_cost(plain, made), quest,
                        f"{name} level {level}: an order for {made['id']}")
        counted["apart"] += _apart(f"{name} level {level}", plain, broken)
        for market in sorted(market_trade.model_of(plain)["settlements"]):
            ends: dict[Any, Any] = {}
            town = Town(plain, market)
            for trade_level in TRADE_LEVELS:
                hero = at_level(simulation, level, trade_level)
                for attribute in ATTRIBUTES:
                    who = f"{name} level {level}, {market}, {trade_level or 'no trade'} +{attribute}"
                    offered = [(made, mean_price(town, hero, made, attribute + T.BONUS[trade_level], ends),
                                R.items_worth(plain, made["items"])) for made in found
                               if made["station"] in town.stations and T.opens(trade_level, made["rarity"])]
                    paid, what = best_day(town, offered)
                    held_to("bench", paid, quest, f"{who}: a day at the bench ({what})")
                    month, _units = gathering_month(hero, town, attribute)
                    held_to("gathering", month, town.day_of_work(), f"{who}: a month's gathering, a day")
                    for group in sorted({one for place in grounds_round(hero, market) for one in stands.bears(hero, place)}):
                        for goes in range(1, GOES):
                            got = goes * a_go(hero, group, attribute)
                            paid, what = best_day(town, offered, DAY - goes * F.GATHER_MINUTES, {group: got})
                            held_to("gathered", paid, quest, f"{who}: {goes} goes for {group}, then the bench ({what})")
    return {"name": f"trades {name}", **counted, "closest": closest, "broken": broken}


__all__ = ["bands", "best_day", "gathering_month"]
