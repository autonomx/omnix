"""What family and close friends give a hero in need (docs/rpg/improvements-after-vesper-9.md, 3, Q-1079). Pure.

A parent, a grown child, a brother or sister, a partner, or a friend (75 trust), here, awake and not against the hero,
gives a day's plain food, eaten there, and a bed for a night when their home is a place with somewhere to sleep. Only in
the settlement where they live, and one meal and one bed a day from one household, each counted by itself.

The food is whole units a seller of the settlement really holds, at the going price, paid from the account of the
settlement's households: when the goods or the money are short nothing is given, nothing is brought in and no coin is
made. A bed costs nothing. It is given when the hero lies down in that home between 21:00 and 05:00 (``rules/rest.py``
asks ``bed_here``); a night belongs to the day it began.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import HelpGiven, MarketGoodsMoved, StateChange
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.rules.rest_hours import DARK_MINUTE, LIGHT_MINUTE

FRIEND = 75  # trust, the game's own measure of a friend
MEAL_KCAL = 2500  # a travel ration's worth, a day's food in town
MEAL, BED = "meal", "bed"
DAY = 1440


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def name_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(K.people(simulation).get(npc_id)).get("name")) or "They"


def _now(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation)


def dark(minute: int) -> bool:
    """The hours a bed is given in."""
    return minute % DAY >= DARK_MINUTE or minute % DAY < LIGHT_MINUTE


def night_of(minute: int) -> int:
    """The day a night belongs to: before first light, the day before's."""
    return minute // DAY - (1 if minute % DAY < LIGHT_MINUTE else 0)


def close_to(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether somebody is close enough to the hero to help, and not against them. One who takes the hero for somebody else
    has nobody of theirs in front of them (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.dialogue.disposition import trust_of
    from app.apps.rpg.rules.intrigue.gate import fooled

    if npc_id not in K.people(simulation) or not K.alive(simulation, npc_id) or K.is_minor(simulation, npc_id) \
            or fooled(simulation, npc_id):
        return False
    trust = trust_of(simulation, npc_id)
    return trust >= FRIEND or trust >= 0 and npc_id in K.close_kin(simulation, K.HERO)


def lives_here(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The settlement the hero stands in when it is the giver's own, else ""."""
    from app.apps.rpg.rules.acquaintance import settlement_of
    from app.apps.rpg.rules.aspirations.back import settlement_here

    here = settlement_here(simulation)
    return here if here and here == settlement_of(simulation, npc_id) else ""


def _sleeping(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The building each person's day has them asleep in."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.places import building

    world, found = _world(simulation), dict[str, str]()
    for npc_id, day in routines.days_of(simulation).items():
        for step in day or ():
            place = _s(_d(step).get("location_id"))
            if _s(_d(step).get("state")) == "asleep" and place and building(world, place):
                found[npc_id] = place
                break
    return found


def household_of(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """Everybody joined to a person by a written household or a roof, link by link: A may share a household with B, and B
    a roof with C (``acquaintance.household`` says it of two)."""
    sleeping = _sleeping(simulation)
    shared: dict[tuple[str, str], list[str]] = {}
    links: dict[str, list[tuple[str, str]]] = {}
    for one, person in K.people(simulation).items():
        for link in (("written", _s(_d(person).get("household"))), ("roof", sleeping.get(one, ""))):
            if link[1]:
                shared.setdefault(link, []).append(one)
                links.setdefault(one, []).append(link)
    found, asked = {npc_id}, [npc_id]
    while asked:
        for link in links.get(asked.pop(), ()):
            for other in shared.pop(link, ()):
                if other not in found:
                    found.add(other)
                    asked.append(other)
    return found


def given_by(simulation: Mapping[str, Any], npc_id: str, what: str, day: int) -> str:
    """Who of a person's household gave ``what`` on ``day`` ("" when none did)."""
    rows = _d(_d(_sections.family_of(simulation)).get("helped"))
    gave = {one for one, row in rows.items() if _d(row).get(what) == day}
    if not gave:
        return ""
    return npc_id if npc_id in gave else next(iter(sorted(gave & household_of(simulation, npc_id))), "")


def sells_it(simulation: Mapping[str, Any], npc_id: str, what: str) -> bool:
    """Whether they sell a meal or a bed that the hero's purse covers: then it is bought."""
    from app.apps.rpg.rules.economy.trade import price_of, purse

    world = _world(simulation)
    kind, provider = {MEAL: "meal", BED: "lodging"}[what], _d(_d(world.get("providers")).get(npc_id))
    prices = [price_of(simulation, provider, _d(offer))[0] for offer in _l(_d(world.get("offers")).get(npc_id))
              if _d(offer).get("service_kind") == kind]
    return bool(prices) and min(prices) <= purse(simulation)


def home_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The place in the world where a person sleeps, while it can be used; "" for one with no such place."""
    from app.apps.rpg.rules.places.condition import out_of_use

    place = _sleeping(simulation).get(npc_id, "")
    return place if place and not out_of_use(simulation, place) else ""


def _food(simulation: Mapping[str, Any], settlement: str) -> tuple[MarketGoodsMoved | None, str]:
    """The meal's food bought by the settlement's households from who holds it here, or why it can't be."""
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import figures as F
    from app.apps.rpg.rules.economy import market_trade, quotes

    if not market_trade.active(simulation):
        return None, ""  # a campaign that keeps no economy: nothing to pay or to draw from
    model, work = market_trade.model_of(simulation), dict(market_trade.book_of(simulation))
    group, needed = F.STALL_DRAWS_K["ration"]
    definitions = [_s(row) for row in _l(_d(_d(_d(model.get("settlements")).get(settlement)).get("accept")).get(group))]
    account = coin_book.households_of(settlement)
    moves: list[dict[str, Any]] = []
    transfers: list[dict[str, Any]] = []
    wanted = -(-needed // F.K)
    while wanted > 0:
        pick = quotes.cheapest(model, work, settlement, definitions)
        if pick is None:
            return None, "there is no food to be had here today"
        definition, holder, reference_k = pick
        taken = min(wanted, quotes.count_of(work, holder, settlement, definition))
        amount = quotes.ask(reference_k, quotes.margin(model, work, holder), taken)
        moves.append({"holder": holder, "market": settlement, "definition": definition, "delta": -taken})
        if amount:
            transfers.append({"from": account, "to": holder, "amount": amount, "why": "food for the hero"})
        work = coin_book.move_goods(work, holder, settlement, definition, -taken)
        wanted -= taken
    if sum(row["amount"] for row in transfers) > coin_book.cash_of(work, account):
        return None, "money is too short here to buy it"
    return MarketGoodsMoved(moves=moves, transfers=transfers, keeps={}), ""


def _no(line: str) -> RequestOutcome:
    return RequestOutcome(lines=[line], refused=True)


def _unwilling(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why a person gives the hero nothing at all, or ""."""
    from app.apps.rpg.rules.crime.notice import asleep
    from app.apps.rpg.rules.routines import companions, present_now

    name = name_of(simulation, npc_id)
    if npc_id not in present_now(simulation)[1] and npc_id not in companions(simulation):
        return f"{name} is not here."
    if asleep(_world(simulation), npc_id, _now(simulation)):
        return f"{name} is asleep."
    if not close_to(simulation, npc_id):
        return f"{name} isn't close enough to you to give you that."
    if not lives_here(simulation, npc_id):
        return f"{name} has nothing to give you here: their home is elsewhere."
    return ""


def meal_refused(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why a person gives the hero no food now, or ""."""
    if why := _unwilling(simulation, npc_id):
        return why
    name = name_of(simulation, npc_id)
    if by := given_by(simulation, npc_id, MEAL, K.today(simulation)):
        fed = "has fed you today already" if by == npc_id else \
            f"has no more for you today: {name_of(simulation, by)}, of the same household, has fed you"
        return f"{name} {fed}. There will be food again tomorrow."
    short = _food(simulation, lives_here(simulation, npc_id))[1]
    return f"{name} would feed you, but {short}." if short else ""


def meal(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """A day's plain food, eaten there and never carried off."""
    from app.apps.rpg.rules import survival

    if why := meal_refused(simulation, npc_id):
        return _no(why)
    if int(survival.body_of(simulation)["hunger"]) <= 0:
        return _no("You aren't hungry.")
    bought = _food(simulation, lives_here(simulation, npc_id))[0]
    fed = survival.nourishment(simulation, {"category": "meal", "quality": "plain", "kcal": MEAL_KCAL})
    now = _now(simulation)
    eased, said = survival.eaten(simulation, fed, now=now, roll_key=f"help:{npc_id}:{now}", by="act",
                                 what=("", "a meal"))
    changes: list[StateChange] = [*([bought] if bought is not None else []), *eased,
                                  HelpGiven(npc_id=npc_id, what=MEAL, day=K.today(simulation))]
    line = f"{name_of(simulation, npc_id)} gives you a day's plain food for nothing, and you eat it there. It eases your hunger."
    return RequestOutcome(changes=changes, lines=[" ".join(part for part in (line, said) if part)])


def bed_refused(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why a person has no bed for the hero this night (by day, the night to come), or ""."""
    if why := _unwilling(simulation, npc_id):
        return why
    name = name_of(simulation, npc_id)
    if not home_of(simulation, npc_id):
        return f"{name} has no bed to give you."
    if by := given_by(simulation, npc_id, BED, night_of(_now(simulation))):
        whose = "their" if by == npc_id else f"{name_of(simulation, by)}'s"
        return f"You have had {whose} bed this night already. {name} can give you one again tomorrow night."
    return ""


def bed(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """The answer of whoever is asked for a bed: it reserves nothing and uses nothing up."""
    from app.apps.rpg.rules.places.condition import place_name

    if why := bed_refused(simulation, npc_id):
        return _no(why)
    where = place_name(simulation, home_of(simulation, npc_id))
    when = "Lie down there to sleep whenever you like, before five." if dark(_now(simulation)) else \
        "It is yours from nine in the evening until five, when you lie down there to sleep."
    return RequestOutcome(lines=[f"{name_of(simulation, npc_id)} has a bed for you at {where}, for nothing. {when}"])


def bed_here(simulation: Mapping[str, Any]) -> tuple[dict[str, Any], HelpGiven | None]:
    """The bed somebody close to the hero gives them in the home they stand in, now that they lie down for the night, as
    ``rules/rest.py`` has a room, and what records it; ``({}, None)`` where there is none. Whoever gives it is there,
    asleep or not."""
    from app.apps.rpg.rules.places.condition import place_name
    from app.apps.rpg.rules.routines import hero_location, whereabouts

    now, here = _now(simulation), hero_location(simulation)
    if not here or not dark(now):
        return {}, None
    near = [npc_id for npc_id, where in _sleeping(simulation).items()
            if where == here and close_to(simulation, npc_id)]
    if not near or home_of(simulation, near[0]) != here:
        return {}, None
    about = whereabouts(simulation, now)
    for npc_id in sorted(near):
        if (npc_id in about and about[npc_id].location_id == here and lives_here(simulation, npc_id)
                and not sells_it(simulation, npc_id, BED) and not given_by(simulation, npc_id, BED, night_of(now))):
            return ({"label": f"the bed {name_of(simulation, npc_id)} gives you at {place_name(simulation, here)}",
                     "own": True, "place_id": here}, HelpGiven(npc_id=npc_id, what=BED, day=night_of(now)))
    return {}, None


def ask(simulation: Mapping[str, Any], npc_id: str, what: str) -> RequestOutcome:
    """Food or a bed asked of a person."""
    if sells_it(simulation, npc_id, what):
        return _no(f"{name_of(simulation, npc_id)} sells {'meals' if what == MEAL else 'beds'}, and you can pay for one.")
    return meal(simulation, npc_id) if what == MEAL else bed(simulation, npc_id)


__all__ = ["BED", "FRIEND", "MEAL", "ask", "bed", "bed_here", "bed_refused", "close_to", "dark", "given_by", "home_of",
           "household_of", "lives_here", "meal", "meal_refused", "name_of", "night_of", "sells_it"]
