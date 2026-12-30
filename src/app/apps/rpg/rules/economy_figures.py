"""The world economy's first values and its integer arithmetic (docs/rpg/design/world-economy.md, sections 4 to 9, 16
and 20). Every figure here is a first value, to be tuned by the economy simulation (``scripts/rpg_economy_sim.py``).

Money is whole units of the world's smallest coin; a share is computed in exact integers and rounded once, half up,
where it is paid. Rates are kept in thousandths (``_K``): 150 is 0.15. No floating point runs on the turn path.
"""
from __future__ import annotations

from math import isqrt
from typing import Any

K = 1000  # thousandths

GROUPS = ("food", "drink", "fuel", "cloth", "metal", "timber", "stone", "tools", "arms", "armour", "medicine",
          "luxury", "livestock", "materials")
CLASSES = ("poor", "common", "prosperous", "rich")
DEFAULT_CLASS = "common"
SIZES = ("hamlet", "village", "town", "city", "district")

# Section 6: households by size, and a household's daily demand by group, in thousandths of a unit.
HOUSEHOLDS = {"hamlet": 20, "village": 60, "town": 300, "city": 1500, "district": 400}
DEMAND_K = {"food": 1000, "drink": 1000, "fuel": 500, "cloth": 50, "tools": 10, "medicine": 10}
LUXURY_K = {"poor": 0, "common": 10, "prosperous": 50, "rich": 200}
STAPLES = ("food", "drink", "fuel")
TOWN_WARES = ("cloth", "tools", "medicine", "luxury")  # what towns and cities also make in phase 2
TOWNS = ("town", "city", "district")
SELF_SUFFICIENCY_K = 1100  # phase 2: every settlement makes 1.1 times its own staples' demand
STAPLE_FLOOR_K = 1000  # and never less than its own demand, since nothing can bring them in
NORMAL_MEASURE = 50  # the causal runtime's region measures (0-100): 50 is a size's normal
# What a settlement with a mine, or a forest, nearby draws from it a day, by size (units; first values of this build).
EXTRACTED = {"hamlet": 1, "village": 2, "town": 4, "city": 8, "district": 4}
FOREST_SITES = ("forest", "grove")
MINE_SITES = ("mine",)

# Section 6's figures.
WAGE_K = {"poor": 1300, "common": 1500, "prosperous": 2000, "rich": 3000}  # a position's wage, in baskets
WAGE_SHARE_K = 850  # of the value a holder adds
MARGIN_K = 150  # a holder's margin over the reference price
WHOLESALE_K = 750  # of the reference price: makers to retailers, the hero's bid
WORKING_DAYS = 14  # a holder's working capital: this many days of its wage bill, plus its share of the target's worth
HOUSEHOLD_START_DAYS = 10  # households start with this many days of their market's wages
TREASURY_START_DAYS = 30
LABOUR_CEILING_K = 800  # the positions derived holders need, at most this share of the labour pool
SELLER_FUNDING_K = 20  # a made or invented seller is funded from its households, at most this share of their cash
REWARD_HOUSEHOLD_K = 50  # a person's quest reward, at most this share of their household's cash (the rest minted)

# Section 9: prices.
BUFFER_DAYS = 7
FACTOR_MIN_K, FACTOR_MAX_K = 600, 3000
# The Trade margins setting (section 22): the curve's bounds by its amount; the widest is what a deposit is safe at.
MARGIN_BOUNDS_K = {80: (800, 2000), 100: (FACTOR_MIN_K, FACTOR_MAX_K), 150: (500, 4000)}
FACTOR_WIDEST_K = 4000
# A coarse ration never costs more than these shares of what ten hours' work pays where it is sold, at usual prices and
# at the dearest (improvements-after-vesper-9.md, 3): four last three days, and the rest pays for a shared bed.
COARSE_DAY_K = 350
COARSE_DEAREST_K = 500
STALL_FACTOR_CAP_K = 2000  # the provisions stall's price never more than twice its own (Q-247)
FLOOR_OVER_BID_K = 1050  # the hero's ask for a market good is never below 1.05 times the best bid here

# Section 16: the price level of lodging and meals, by class.
SERVICE_LEVEL_K = {"poor": 600, "common": 1000, "prosperous": 1500, "rich": 2500}

# Base prices of derived goods, per unit, in the smallest unit (section 6), and their bulk (section 20).
BASE = {"food": 2, "drink": 1, "fuel": 2, "cloth": 20, "metal": 15, "timber": 5, "stone": 3, "tools": 30, "arms": 40,
        "armour": 60, "medicine": 25, "luxury": 80, "livestock": 100, "materials": 10}
BULK = {"food": 1, "drink": 1, "cloth": 1, "tools": 1, "arms": 1, "medicine": 1, "luxury": 1, "materials": 1,
        "fuel": 2, "metal": 2, "armour": 2, "timber": 3, "stone": 4, "livestock": 0}
SPOILS_K = {"food": 2}  # a derived good's daily spoilage, in thousandths of its stock (grain)
# Section 7: a settlement's storage, at least this many units per group, by size.
STORAGE_FLOOR = {"hamlet": 50, "village": 150, "town": 600, "city": 3000, "district": 600}
STORAGE_TARGETS = 3  # and at least three times the group's targets
SHORTAGE_MET_K = 900  # a day a group's demand is less than 90% met is a shortage day

# Section 5: what the provisions stall draws from its market for each staple, in thousandths of a unit.
STALL_DRAWS_K = {"ration": ("food", 2000), "coarse_ration": ("food", 1000), "snack": ("food", 500),
                 "meal": ("food", 1000), "hearty_meal": ("food", 1500), "drink": ("drink", 1000)}

# Section 20: carrying.
HAND_BULK = 10
PACK_ANIMAL = {"carries": 40, "price": 150, "hire": 5, "upkeep": 2, "slows_k": 100}
CART = {"carries": 150, "price": 300, "hire": 8, "upkeep": 1, "slows_k": 250}
MOST_GOODS_AT_ONCE = 200  # trade goods bought or sold in one go (bulk limits it first)

# Section 6, from phase 3: a settlement with routes makes its staples by its size (villages feed towns), each times
# its region's resource_access / 50; a town or a city never makes less than its neighbours can't spare it.
SELF_SUFFICIENCY_BY_SIZE_K = {"hamlet": 1500, "village": 1300, "town": 600, "city": 300, "district": 600}
TRADE_BALANCE_K = 1000  # a village buys what it receives with at most this share of what it spares the towns
RECEIVED_LEAST_K, RECEIVED_MOST_K = 250, 4000  # households buy what comes by caravan by their cash: a quarter to 4x

# Section 10: caravans.
CARAVAN_BULK = 300  # a caravan's capacity
SURPLUS_K = 1500  # a good stored above 1.5 times its target at the origin can be sent
SHORT_K = 500  # to a market holding it below half its target
JOURNEYS_AT_NORMAL = 2  # journeys an owner may start on a route in a week, at trade_access 50 (scaled by it)
LOSS_PER_DANGER = 3  # a day's loss chance in ten-thousandths per point of danger (danger 100: 3%)
GUARD_FROM_DANGER = 30  # an owner pays guards on a route at least this dangerous, halving the chance
GUARD_PER_DAY = 3  # guards' pay a day, from the travel purse, to the origin's households
WAIT_DAYS = 3  # a caravan on a closed route waits this long, then turns back
WILL_DAYS_PER_LOSS = 7  # an owner sends nothing on a route for this many days per loss there
WILL_MEMORY_DAYS = 60  # in the last 60 days
CARAVAN_KEPT_DAYS = 7  # an ended caravan stays in the book this long, for its story
RESCUE_REWARD_K = 100  # a caravan's owner pays the hero who saved it a tenth of what its load cost

# Section 20: a loaded hero is a target.
LOAD_WORTH_DOUBLES = 500  # a load worth this (at base prices) doubles a hostile band's chance, at most

# Section 12: laws and public finances.
MARKET_TAX_K = 50  # a world that writes no laws: this market tax in every town and city
LAW_RATE_MOST_K = 500  # a tax's or customs' rate, at most half
GUARDS_K = 10  # a treasury's positions (its watch and clerks): this share of its households, where it levies a tax
TREASURY_RESERVE_DAYS = 60  # a treasury keeps this many days of its wages; over that, it pays for repairs

# Section 13: the hero's livelihood; section 14: crafting.
WORK_DAY_HOURS = 8  # a position's day: its daily wage over these hours is the hourly wage
QUEST_HOURS = 10  # the hourly wage is at most the level's quest reward band over this many hours
OPENING_HOURS = 4  # each employer takes on a hand for up to this many hours a day
WORK_HOURS_A_DAY = 10  # paid work a day, at most
WORK_WELL_K = 1500  # the work went well: the wage times this
WORK_POORLY_K = 750  # the work went badly
GATHER_MINUTES = 120
STATION_RENT_K = 2000  # a crafting station's rent an hour: the hourly wage times this
RECIPE_INPUT_K = 800  # a recipe's inputs are worth this share of its output at base prices: the output never beats
# them by more than a quarter (section 14's band)
HAUL_FEE_K = 100  # a hauling contract pays this share of the load's worth at the destination, a day of road
HAUL_COOLDOWN_DAYS = 7  # a market and group raise no second contract within this
HAUL_SPARE_HOURS = 24
FAIR_DAYS, FAIR_DAYS_MOST = 3, 7  # a fair's days (section 11)
# A seasonal group's making by season, in thousandths: a year's average is 1000. A gentle swing: nothing keeps a
# harvest through the winter yet (no granaries), and a sharper one starves the towns in the lean seasons.
SEASONAL_K = {"early_spring": 900, "spring": 950, "summer": 1050, "early_autumn": 1150, "late_autumn": 1000,
              "winter": 950}
  # a contract's deadline: its days of road and this

# The economic story (section 17).
NEWS_CHEAP_K = 850  # a caravan tells of a good at or below this share of its base as cheap
NEWS_DEAR_K = 1200  # and at or above this as dear
NEWS_MOST = 3  # the goods a caravan's word names
NEWS_KEPT_DAYS = 60  # word older than this is forgotten
NEWS_TOLD = 2  # the freshest word a market tells
SHORT_QUEST_DAYS = 2  # a group short this many days running raises a shortage quest
SHORT_QUEST_MOST = 6  # the most units it asks for
SHORT_QUEST_PREMIUM_K = 1250  # the holder pays this share of its bid for them
SHORT_QUEST_HOURS = 72
SHORT_QUEST_REGION = 1  # open shortage quests: at most one a region
SHORT_QUEST_ALL = 2  # and two in all
SHORT_QUEST_COOLDOWN_DAYS = 7  # a market and group raise no second one within this

# Credit and debt (section 18).
LOAN_DAYS = 28  # a loan is due this many days after it is made
LOAN_SHARE_K = 250  # a lender lends at most this share of their coin
LOAN_MOST_REWARDS = 5  # and at most this many quest rewards at the hero's level
LEND_TRUSTED = 50  # a lender who trusts the hero this much lends cheaper, and a person borrows from them
LEND_TRUSTED_LESS_K = 5
LEND_DISTRUSTED_MORE_K = 10  # a lender who distrusts the hero charges more
LEND_TRUST_LEAST = -25  # and below this lends nothing
HERO_LEND_RATE_K = 25  # the hero lends at the guilds' rate a week
HERO_LEND_DAYS_LEAST, HERO_LEND_DAYS_MOST = 7, 90
LEND_PERSON_DAYS = 10  # the most a person borrows from the hero, in days of their market's wage
LEND_HOLDER_DAYS = 30  # and a holder short of coin
LEND_ACCOUNT_TIMES = 3  # all the hero lends one account (a holder, or a market's households) at once, in such loans
LATE_REGARD = 5  # regard lost at the due day and at the collectors
LATE_REGARD_SEIZED = 20
# Property (section 19), in days of the market's wage.
RENT_DAYS = {"room": 3, "house": 20}  # a room's rent a week, a house's a month
ROOM_NIGHTS = 3  # a room's rent a week is no less than so many of the nights its keeper sells
HOUSE_ROOMS = 4  # but no more than this part of a house's month, unless one night alone is (Q-1139)
PRICE_DAYS = {"house": 300, "stall": 120, "workshop": 200}  # a place bought
MONTH_DAYS = 30
UPKEEP_WEEK_K = 5  # a bought place's upkeep a week, in thousandths of its price
ARREARS_WEEKS = 4  # weeks of upkeep unpaid before the council takes a place
SELL_BACK_K = 800  # a place sells back to the households at this share of its price
MARGIN_MOST_K = 400  # a business's margin, at most

# The crime economy (section 15).
FENCE_K = 400  # a fence pays this share of what it buys is worth at base
FINE_K = 500  # a smuggler's fine: this share of the hidden goods' worth
BOUNTY_K = 1000  # a bounty posted: the goods' worth again
BOUNTY_AFTER_OFFENCES = 2  # the offence a faction posts a bounty at
LAW_WATCH = {50: 10, 100: 13, 150: 16}  # a customs post's watch against smuggling, by the Law setting

LEDGER_DAYS = 30
NOTABLE_DAYS = 60
WEEK = 7


def half_up(numerator: int, denominator: int) -> int:
    """``numerator / denominator`` rounded once, half up (both whole, the denominator positive)."""
    return (2 * numerator + denominator) // (2 * denominator)


def share(amount: int, rate_k: int) -> int:
    """``rate_k`` thousandths of ``amount``, rounded half up."""
    return half_up(amount * rate_k, K)


def factor_k(target: int, held: int, least: int = FACTOR_MIN_K, most: int = FACTOR_MAX_K) -> int:
    """The supply factor in thousandths: ``clamp(sqrt(target / held), 0.6, 3.0)`` in integers (section 9), within
    the Trade margins setting's bounds (section 22)."""
    return max(least, min(most, isqrt(max(1, target) * K * K // max(held, 1))))


def week(model: Any) -> int:
    """The world's week in days (weather-and-seasons.md, 2.7): its calendar's ``days_per_week``, else ``WEEK``."""
    days = model.get("days_per_week") if isinstance(model, dict) else None
    return days if isinstance(days, int) and not isinstance(days, bool) and days > 0 else WEEK


def week_of(day: int, days: int = WEEK) -> int:
    return day // days


HOLDER_PREFIX = "holder:"
MAKER_PREFIX = "maker:"
ANIMALS_PREFIX = "animals:"
VEHICLES_PREFIX = "vehicles:"  # a settlement's seller of rides that are not animals (travel-modes.md, section 15)
PERMITS_PREFIX = "permits:"  # a settlement's permit office: the permits sold there (travel-modes.md, phase 3)
STALL_PREFIX = "stall:"


def is_stall(provider_id: str) -> bool:
    """Whether a provider is a stall of staples the economy made up."""
    return provider_id.startswith(STALL_PREFIX)


def is_derived(provider_id: str) -> bool:
    """Whether the economy made the provider up: it has no place or person of its own in the world."""
    return (provider_id.startswith((HOLDER_PREFIX, MAKER_PREFIX, ANIMALS_PREFIX, VEHICLES_PREFIX, PERMITS_PREFIX))
            or is_stall(provider_id))


__all__ = ["ANIMALS_PREFIX", "ARREARS_WEEKS", "BASE", "BOUNTY_AFTER_OFFENCES", "BOUNTY_K", "BUFFER_DAYS",
           "BULK", "CARAVAN_BULK", "CARAVAN_KEPT_DAYS", "CART", "CLASSES", "COARSE_DAY_K", "COARSE_DEAREST_K",
           "DEFAULT_CLASS", "DEMAND_K", "EXTRACTED", "FACTOR_MAX_K", "FACTOR_MIN_K", "FACTOR_WIDEST_K",
           "FAIR_DAYS", "FAIR_DAYS_MOST", "FENCE_K", "FINE_K", "FLOOR_OVER_BID_K", "FOREST_SITES",
           "GATHER_MINUTES", "GROUPS", "GUARD_FROM_DANGER", "GUARD_PER_DAY", "GUARDS_K", "HAND_BULK",
           "HAUL_COOLDOWN_DAYS", "HAUL_FEE_K", "HAUL_SPARE_HOURS", "HERO_LEND_DAYS_LEAST",
           "HERO_LEND_DAYS_MOST", "HERO_LEND_RATE_K", "HOLDER_PREFIX", "HOUSEHOLD_START_DAYS", "HOUSEHOLDS",
           "JOURNEYS_AT_NORMAL", "K", "LABOUR_CEILING_K", "LATE_REGARD", "LATE_REGARD_SEIZED",
           "LAW_RATE_MOST_K", "LAW_WATCH", "LEDGER_DAYS", "LEND_DISTRUSTED_MORE_K", "LEND_TRUST_LEAST",
           "LEND_TRUSTED", "LEND_TRUSTED_LESS_K", "LOAD_WORTH_DOUBLES", "LOAN_DAYS", "LOAN_MOST_REWARDS",
           "LOAN_SHARE_K", "LOSS_PER_DANGER", "LUXURY_K", "MAKER_PREFIX", "MARGIN_BOUNDS_K", "MARGIN_K",
           "MARGIN_MOST_K", "MARKET_TAX_K", "MINE_SITES", "MONTH_DAYS", "MOST_GOODS_AT_ONCE", "NEWS_CHEAP_K",
           "NEWS_DEAR_K", "NEWS_KEPT_DAYS", "NEWS_MOST", "NEWS_TOLD", "NORMAL_MEASURE", "NOTABLE_DAYS",
           "OPENING_HOURS", "PACK_ANIMAL", "PERMITS_PREFIX", "PRICE_DAYS", "QUEST_HOURS", "RECEIVED_LEAST_K",
           "RECEIVED_MOST_K", "RECIPE_INPUT_K", "RENT_DAYS", "RESCUE_REWARD_K", "REWARD_HOUSEHOLD_K", "ROOM_NIGHTS",
           "SEASONAL_K", "SELF_SUFFICIENCY_BY_SIZE_K", "SELF_SUFFICIENCY_K", "SELL_BACK_K", "SELLER_FUNDING_K",
           "SERVICE_LEVEL_K", "SHORT_K", "SHORT_QUEST_ALL", "SHORT_QUEST_COOLDOWN_DAYS", "SHORT_QUEST_DAYS",
           "SHORT_QUEST_HOURS", "SHORT_QUEST_MOST", "SHORT_QUEST_PREMIUM_K", "SHORT_QUEST_REGION",
           "SHORTAGE_MET_K", "SIZES", "SPOILS_K", "STALL_DRAWS_K", "STALL_FACTOR_CAP_K", "STALL_PREFIX",
           "STAPLE_FLOOR_K", "STAPLES", "STATION_RENT_K", "STORAGE_FLOOR", "STORAGE_TARGETS", "SURPLUS_K",
           "TOWN_WARES", "TOWNS", "TRADE_BALANCE_K", "TREASURY_RESERVE_DAYS", "TREASURY_START_DAYS",
           "UPKEEP_WEEK_K", "VEHICLES_PREFIX", "WAGE_K", "WAGE_SHARE_K", "WAIT_DAYS", "WEEK", "WHOLESALE_K",
           "WILL_DAYS_PER_LOSS", "WILL_MEMORY_DAYS", "WORK_DAY_HOURS", "WORK_HOURS_A_DAY", "WORK_POORLY_K",
           "WORK_WELL_K", "WORKING_DAYS", "factor_k", "half_up", "is_derived", "is_stall", "share", "week",
           "week_of"]
