"""A plain meal or a drink bought without being asked for (after-hollowmere-plan.md, 3, rules 3, 4 and 7).

A meal is the provisions stall's plain one for a hero who could go on paying for it; one of small means has the stall's
coarse ration instead, which is what a day's work always buys (Q-1079, Q-1171), eaten there and then as well. A drink, where no water runs, the cheapest plain one sold here. Its price is
the counter's own. It leaves out the haggling, the trust, the seller's memory of a trade, any time and any practice, and
it never takes coin the hero must pay within the week (``rules/dues.py``). Pure: it reads the campaign.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange, StockTaken
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.dues import dues
from app.apps.rpg.rules.economy import market_trade, trade, wares
from app.apps.rpg.rules.economy_figures import is_stall
from app.apps.rpg.rules.party.supplies import a_days
from app.apps.rpg.rules.settings import may_buy_meals

BOUGHT = "meals and drink"  # the reason on the purse's change: the receipt tells these once a day, not each time
KINDS = {"hunger": "meal", "thirst": "drink"}
COARSE = "coarse_ration"
MEANS_DAYS = 7  # plain meals are for a purse that would pay for this many days of them, for all who eat from it


@dataclass(frozen=True)
class Served:
    """What a counter here serves for a need."""

    provider: dict[str, Any]
    offer: dict[str, Any]
    price: int
    left: int | None  # how many it has, None when it never runs out
    fed: dict[str, Any]

    @property
    def offer_id(self) -> str:
        return _s(self.offer.get("offer_id"))

    @property
    def provider_id(self) -> str:
        return _s(self.provider.get("provider_id"))

    @property
    def label(self) -> str:
        label = _s(self.offer.get("label")) or KINDS[self.fed["need"]]
        return f"a {label.lower()}" if self.coarse else label[:1].lower() + label[1:]

    @property
    def coarse(self) -> bool:
        return self.offer.get("offer_key") == COARSE


def served_here(simulation: Mapping[str, Any], need: str, *, spare: int) -> Served | None:
    """The plain meal of the provisions stall here, or its coarse ration where ``spare``, the coin that isn't owed, would
    not pay for a week of such meals and the ration feeds more for its price; else the cheapest plain drink sold here. One
    given away is the player's to ask for."""
    found = _plain(simulation, need)
    if need != "hunger" or found is None or spare >= _a_weeks(simulation, found):
        return found
    coarse = _coarse(simulation, _s(found.provider.get("provider_id")))
    return coarse if coarse and coarse.price * found.fed["points"] < found.price * coarse.fed["points"] else found


def _a_weeks(simulation: Mapping[str, Any], served: Served) -> int:
    """What a week of such meals costs the hero and those with them."""
    mouths = 1 + len(survival.member_bodies(simulation))
    needed = MEANS_DAYS * a_days(simulation, "hunger") * mouths
    return -(-needed // max(1, int(served.fed["points"]))) * served.price


def _coarse(simulation: Mapping[str, Any], stall: str) -> Served | None:
    """The coarse ration of this stall, as what one eaten on the spot gives."""
    for provider in wares.providers_here(simulation):
        for offer in wares.offers_of(simulation, provider) if _s(provider.get("provider_id")) == stall else ():
            added = _d(next(iter(_l(_d(offer.get("effects")).get("items_added"))), {}))
            price = wares.price_of(simulation, provider, offer)[0]
            left = wares.stock_left(simulation, offer)
            if offer.get("offer_key") == COARSE and price > 0 and left != 0:
                fed = survival.nourishment(simulation, {**added, "category": "food"})
                return Served(provider, offer, price, left, fed) if fed else None
    return None


def _plain(simulation: Mapping[str, Any], need: str) -> Served | None:
    kind = KINDS[need]
    found: list[Served] = []
    for provider in wares.providers_here(simulation):
        if need == "hunger" and not is_stall(_s(provider.get("provider_id"))):
            continue
        for offer in wares.offers_of(simulation, provider):
            if _s(offer.get("service_kind")) != kind or _s(offer.get("quality") or "plain") != "plain":
                continue
            left = wares.stock_left(simulation, offer)
            price = wares.price_of(simulation, provider, offer)[0]
            fed = survival.nourishment(simulation, {"category": kind, "quality": "plain", "kcal": offer.get("kcal"),
                                                    "ml": offer.get("ml")})
            if price > 0 and left != 0 and fed:
                found.append(Served(provider, offer, price, left, fed))
    return min(found, key=lambda row: (row.price, row.provider_id, row.offer_id), default=None)


@dataclass
class Counter:
    """One stretch's buying: what is served here, what was bought so far, and the coin left for it."""

    simulation: Mapping[str, Any]
    open: bool = True  # False where nothing is bought: the road, or away from any counter
    bought: dict[str, int] = field(default_factory=dict)
    _served: dict[str, Served | None] = field(default_factory=dict)
    _dues: list[tuple[str, int]] | None = None

    def served(self, need: str) -> Served | None:
        if need not in self._served:
            spare = trade.purse(self.simulation) - sum(copper for _word, copper in self.owed()) if self.open else 0
            self._served[need] = served_here(self.simulation, need, spare=spare) if self.open else None
        return self._served[need]

    def owed(self) -> list[tuple[str, int]]:
        if self._dues is None:
            self._dues = dues(self.simulation)
        return self._dues

    def spent(self) -> int:
        return sum(served.price * count for need, count in self.bought.items()
                   if (served := self._served.get(need)) is not None)

    def purse(self) -> int:
        return trade.purse(self.simulation) - self.spent()

    def why_not(self, need: str) -> str:
        """Why one isn't bought by itself: ``off``, ``none`` sold here, ``coin`` too short, ``owed`` elsewhere; "" when
        it is."""
        if not may_buy_meals(self.simulation):
            return "off"
        served = self.served(need)
        if served is None or (served.left is not None and served.left <= self.bought.get(need, 0)):
            return "none"
        if served.price > self.purse():
            return "coin"
        return "owed" if self.purse() - served.price < sum(copper for _word, copper in self.owed()) else ""

    def buy(self, need: str) -> dict[str, Any]:
        """One bought, as what it gives ({} when it isn't bought by itself)."""
        if self.why_not(need):
            return {}
        self.bought[need] = self.bought.get(need, 0) + 1
        served = self._served[need]
        return dict(served.fed) if served else {}

    def paid(self) -> list[StateChange]:
        """What was bought, paid for at once: the coin to the counter's own account, its stock, and what a stall draws
        from its market for it."""
        changes: list[StateChange] = []
        for need, count in self.bought.items():
            served = self._served[need]
            if served is None:
                continue
            total = served.price * count
            changes.append(PurseChanged(delta_copper=-total, reason=BOUGHT,
                                        counterparty=trade.paid_to(self.simulation, served.provider)))
            if served.left is not None:
                changes.append(StockTaken(offer_id=served.offer_id, remaining=served.left - count,
                                          day=market_trade.today(self.simulation)))
            drawn = (market_trade.stall_draw(self.simulation, served.provider_id, _s(served.offer.get("offer_key")), count,
                                             total) if served.offer.get("staple") is True else None)
            changes += [drawn] if drawn else []
        return changes


def seller_said(served: Served) -> str:
    """The seller as a line names them, a stall with its article."""
    name = _s(_d(served.provider).get("provider_name")) or "stall"
    stands = served.provider.get("always_present") or served.provider.get("stands")
    return f"the {name[:1].lower()}{name[1:]}" if stands else name


__all__ = ["BOUGHT", "KINDS", "Counter", "Served", "seller_said", "served_here"]
