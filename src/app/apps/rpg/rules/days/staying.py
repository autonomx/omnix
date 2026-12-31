"""Where the hero stays while days pass (docs/rpg/design/after-hollowmere-plan.md, section 2).

Days pass where somebody can live: not in a fight, a cell, on the road, in hiding, where they may not be, or in reach of a
watch that looks for them. Every night needs a bed: the hero's own, one paid for, one somebody close to them gives, one let
here by the night while the purse holds, or a camp in the wild, or anywhere when they say so. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.core.wayside_spots import is_wayside
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ServiceUsed, StateChange
from app.apps.rpg.foundation.state.place_condition import condition_of, out_of_use
from app.apps.rpg.foundation.state.reads import place_name
from app.apps.rpg.rules import rest, routines
from app.apps.rpg.rules.crime import arrest, law as L, trespass
from app.apps.rpg.rules.crime.cells import held as in_a_cell
from app.apps.rpg.rules.economy import trade, wares
from app.apps.rpg.rules.economy.property import home_here, home_near, home_place
from app.apps.rpg.rules.family.help import bed_here
from app.apps.rpg.rules.intrigue import arrests, hiding

HOME, PAID, GIVEN, LET, CAMP = "home", "paid", "given", "let", "camp"
DAY, A_NIGHT, LEAST_NIGHT = 24 * 60, rest.NIGHT_MINUTES, 60


@dataclass(frozen=True)
class Bed:
    """Where one night is slept: ``how`` it is had, as it is ``said``, what sleeping in it records, and for one let by
    the night its price and offer. ``broken``: under half a roof, so that it rests as a camp does."""

    how: str
    said: str
    changes: tuple[StateChange, ...] = ()
    price: int = 0
    offer_id: str = ""
    provider_id: str = ""
    broken: bool = False

    @property
    def rests_as(self) -> str:
        return "camp" if self.how == CAMP or self.broken else "room"


@dataclass(frozen=True)
class Place:
    """What is let where the hero stands, by its price, and what else would do for a night."""

    beds: tuple[Bed, ...] = ()
    home: str = ""  # the hero's own place in this settlement, when they stand elsewhere in it
    offers: tuple[tuple[str, str, str], ...] = field(default=())  # as ``rest.beds_let`` has them, for the cards


def why_not(simulation: Mapping[str, Any]) -> str:
    """Why days can't pass where the hero is, with what would do; "" where they can."""
    here = routines.hero_location(simulation)
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return "You are in a fight. Days can pass once it is over."
    if in_a_cell(simulation):
        return "You are in a cell, where your days are not yours to spend. Wait for your release, or see to it."
    if is_wayside(here):
        return "You are on the road. Go on to where you are bound, or make camp for a night."
    if hiding.concealed(simulation) is not None:
        return "You are in hiding here, and couldn't keep it up for a day. Come out first, or wait a while."
    name = place_name(simulation, here)
    if trespass.trespassing(simulation, here):
        return f"You have no leave to be at {name}. Go somewhere you may stay."
    law = L.law_at(simulation)
    if law and (L.legal_status(simulation, law, known_at=here).warrant == "wanted" or arrest.hostile(simulation, law)
                or arrests.sought_here(simulation, law, here)):
        return "The watch here is looking for you: you couldn't stay for a day unseen. Settle it with them, or leave town."
    if out_of_use(simulation, here):
        return f"{name} can't be lived in as it is. Go somewhere that can."
    return ""


def what_is_let(simulation: Mapping[str, Any], views: Iterable[Mapping[str, Any]]) -> Place:
    """The beds let here by the night, at any hour of a day's ``views``, the cheapest first."""
    here, beds, rows = routines.hero_location(simulation), {}, {}
    for view in views:
        providers = {_s(row.get("provider_id")): row for row in wares.providers_here(view)}
        for row in rest.beds_let(view, here):
            offer_id, provider_id, label = row
            provider = providers.get(provider_id)
            offer = next((_d(offer) for offer in wares.offers_of(view, provider)
                          if _s(_d(offer).get("offer_id")) == offer_id), None) if provider else None
            price = wares.price_of(view, provider, offer)[0] if provider and offer else 0
            if offer is not None and price > 0 and offer_id not in beds and wares.stock_left(view, offer) != 0:
                beds[offer_id] = Bed(LET, label, price=price, offer_id=offer_id, provider_id=provider_id)
                rows[offer_id] = row
    return Place(tuple(sorted(beds.values(), key=lambda bed: (bed.price, bed.offer_id))), home_near(simulation)[1],
                 tuple(rows.values()))


def tonight(night: Mapping[str, Any], let: Place, *, camp: bool) -> Bed | None:
    """The bed of the night that ``night`` is a view of; None where there is none to be had. ``camp``: the hero said
    they would sleep in one, whatever is let here."""
    here = routines.hero_location(night)
    rough = Bed(CAMP, "a camp")
    if camp:
        return rough
    if home := home_here(night):
        return Bed(HOME, home, broken=condition_of(night, home_place(night)) == "damaged")
    if room := rest.room_paid_for(night, here):
        return Bed(PAID, _s(room.get("label")) or "a room", (ServiceUsed(offer_id=_s(room.get("offer_id"))),),
                   broken=condition_of(night, here) == "damaged")
    given, helped = bed_here(night)
    if given and helped is not None:
        return Bed(GIVEN, _s(given.get("label")), (helped,), broken=condition_of(night, _s(given.get("place_id"))) == "damaged")
    if let.beds and let.beds[0].price <= trade.purse(night):
        return let.beds[0]
    return rough if not let.beds and routines.is_wild(night) else None


def bought(view: Mapping[str, Any], bed: Bed) -> trade.TradeOutcome | None:
    """A night's bed taken of whoever lets it, as the hero buys it by hand."""
    return trade.buy(view, bed.offer_id, bed.provider_id)


def nights(start: int, end: int) -> int:
    """How many nights are slept between two minutes."""
    return sum(1 for day in range(start // DAY, end // DAY + 1) if slept(day, start, end) > 0)


def slept(day: int, start: int, end: int) -> int:
    """The minutes of the night that ``day`` begins with which fall between ``start`` and ``end``; 0 for less than an
    hour of it, which is no night's sleep."""
    minutes = min(end, day * DAY + A_NIGHT) - max(start, day * DAY)
    return minutes if minutes >= LEAST_NIGHT else 0


def nowhere(simulation: Mapping[str, Any], let: Place) -> str:
    """Why there is no bed for the night, with what would do."""
    ways = [f"go to {let.home}"] if let.home else []
    if let.beds:
        price = trade.coins(let.beds[0].price, simulation)
        return (f"A night here is {price} and you have {trade.coins(trade.purse(simulation), simulation)}. You can "
                + " or ".join([*ways, "say that you sleep rough"]) + ".")
    return "You have no bed here for the nights. You can " + " or ".join(
        [*ways, "take a room where one is let", "say that you sleep rough"]) + "."


__all__ = ["CAMP", "GIVEN", "HOME", "LET", "PAID", "Bed", "Place", "bought", "nights", "nowhere", "slept", "tonight",
           "what_is_let", "why_not"]
