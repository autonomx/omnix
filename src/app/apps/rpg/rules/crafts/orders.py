"""A shopkeeper who knows the hero's trade orders a piece of them (docs/rpg/design/professions.md, section 9). Pure.

It is a quest of its own source, ``order``, made and paid as a haul is (``rules/economy/hauling.py``):

- **Offered** in person by somebody here whose shop deals in it, one in the whole world at a time and one a week a
  settlement, thirty days after an order there was failed or given up. An offer nobody takes lapses after a day.
- **Taken**: the shop puts the sum agreed aside, into the contract's account. A shop that can't any more ends it.
- **Made**: at the bench one piece of the ordered definition, at least of the ordered rarity, is bound to the order:
  a row of its own with ``made_for`` and an id that ends in ``!<quest id>``. Only that one is what was ordered.
- **Ended** without it: the sum goes back to the shop, and the settlement waits only where the hero let it down.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.crafts import repute, trades as T
from app.apps.rpg.rules.economy import market_trade

SOURCE = "order"
MARK = "!"  # between a piece's own id and the order it is for
DUE_DAYS = 14
WEEK, WAIT = 7, 30  # days between a settlement's offers, and after an order there that the hero let down
PAID_K = 950  # of the piece's value at the hero's level, in thousandths
NOT_IT = "That isn't the piece they ordered: it has to be of your own making, for them. Give it all the same?"
_OPEN = ("available", "active", "inactive")
_TAKEN = ("active", "inactive")


def _i(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _id(quest: Mapping[str, Any]) -> str:
    return _s(quest.get("quest_id") or quest.get("id"))


def _quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
            if _s(_d(row).get("source")) == SOURCE]


def open_order(simulation: Mapping[str, Any], statuses: tuple[str, ...] = _OPEN) -> dict[str, Any]:
    """The order that is offered or taken; {} for none."""
    return next((quest for quest in _quests(simulation) if _s(quest.get("status")) in statuses), {})


def _account(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> dict[str, Any]:
    contract = _s(_d(quest.get(SOURCE)).get("contract"))
    return _d(_d(market_trade.book_of(simulation).get(_book.CONTRACTS)).get(contract))


def _person(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or npc_id


# --- Settled everywhere, offered here --------------------------------------------------------------------------------

def turn(simulation: Mapping[str, Any], *, offering: bool = True, revision: int = 0) -> tuple[list[Any], list[str]]:
    """The turn's consequences: what is over is settled wherever the hero is; then a new order may be offered
    (``offering``: not to a hero nobody sees)."""
    if not market_trade.active(simulation):
        return [], []
    ended, lines = _settled(simulation)
    if ended or not offering:
        return ended, lines
    return _offered(simulation, revision)


def _settled(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    from app.apps.rpg.foundation.state.changes import ContractSettled, OrderMarked, QuestStatusChanged
    from app.apps.rpg.rules.crime.wanted import dead

    day, changes, lines = market_trade.today(simulation), [], []
    for quest in _quests(simulation):
        status, row = _s(quest.get("status")), _d(quest.get(SOURCE))
        put_aside = _s(_account(simulation, quest).get("state")) == "open"
        back = [ContractSettled(contract_id=_s(row.get("contract")), outcome="forfeit")] if put_aside else []
        if status in ("failed", "abandoned", "expired"):
            if put_aside:  # taken, and over without its piece
                changes += back
                if status != "expired":
                    changes.append(OrderMarked(settlement=_s(row.get("market")), day=day, broken=True))
        elif status in _OPEN and dead(simulation, _s(row.get("shopkeeper"))):
            changes += [QuestStatusChanged(quest_id=_id(quest), status="expired"), *back]
            if status != "available":
                lines.append(f"{_person(simulation, _s(row.get('shopkeeper')))} is dead: nobody waits for the piece they ordered.")
        elif status == "available" and day - _i(row.get("day")) >= 1:
            changes.append(QuestStatusChanged(quest_id=_id(quest), status="expired"))
    return changes, lines


def _may_offer(simulation: Mapping[str, Any], market: str, day: int) -> bool:
    if not market or open_order(simulation) or not any(
            row.get("level") in (C.ABLE, C.MASTER) for row in map(_d, T.held(simulation).values())):
        return False
    row = _d(_d(T.part(simulation).get(C.ORDERS)).get(market))
    offer, broken = row.get("offer"), row.get("broken")
    return (offer is None or day - _i(offer) >= WEEK) and (broken is None or day - _i(broken) >= WAIT)


def _shops(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The shops here whose keeper is here in person: ``person``, ``holder`` (its account), ``cash``, ``sells``."""
    from app.apps.rpg.foundation.state import kinship
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.wanted import dead
    from app.apps.rpg.rules.economy.offers import offered
    from app.apps.rpg.rules.economy.trade import _paid_to, _providers_here
    from app.apps.rpg.rules.occupation import handed

    world, book = _d(_sections.world_model_of(simulation)), market_trade.book_of(simulation)
    present = set(routines.present_at(simulation, routines.hero_location(simulation), routines.clock(simulation)))
    present &= set(map(_s, _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))))
    present -= set(routines.companions(simulation))
    sells: dict[str, dict[str, None]] = {}
    for provider_id, _offer, added in offered(world):
        sells.setdefault(provider_id, {})[_s(added.get("item_id") or added.get("definition_id"))] = None
    found = []
    for provider in _providers_here(simulation):
        provider_id = _s(provider.get("provider_id"))
        person = handed(simulation, provider_id) or _s(provider.get("npc_id")) or provider_id
        if (person not in present or person not in _d(world.get("npcs")) or dead(simulation, person)
                or kinship.kept_stall(simulation, provider_id) is not None or not sells.get(provider_id)):
            continue
        holder = _paid_to(simulation, provider, "")
        if holder and _book.part_of(book, holder):
            found.append({"person": person, "holder": holder, "cash": _book.cash_of(book, holder),
                          "sells": list(sells[provider_id])})
    return found


def _kind(simulation: Mapping[str, Any], definition_id: str) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition

    return _s(_d(definition(simulation, definition_id).get("gear")).get("kind"))


def _wanted(simulation: Mapping[str, Any], shop: Mapping[str, Any], trade: str, seen: Any, market: str) -> list[str]:
    """What the shop could want of the trade: what it sells, or of a kind it sells, that the hero can make or could
    learn to make here, and that can be made of what is to be had."""
    from app.apps.rpg.rules.crafts import knowing, patterns as P
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import definition
    from app.apps.rpg.rules.undertakings.people import residents

    least = "rare" if T.level(simulation, trade) == C.MASTER else "uncommon"
    kinds = {_kind(simulation, one) for one in shop["sells"]} - {"", ammunition.KIND}
    living = set(residents(simulation).get(market, ()))
    out = []
    for one in knowing.attainable(simulation, trade, seen):
        made = seen.made_of(one)
        if made["rarity"] != least or _kind(simulation, one) not in kinds or (
                _d(definition(simulation, one).get("gear")).get("unique") is True):
            continue
        if (not made["pattern"] or P.knows(simulation, one) or living & set(seen.taught.get(one, ()))
                or any(seen.pack.get(held) for held in seen.written.get(one, ()))):
            out.append(one)
    return out


def price_of(simulation: Mapping[str, Any], definition_id: str) -> int:
    from app.apps.rpg.rules.interactions.gear_items import definition, hero_level, instance_row, value_of

    piece = instance_row(simulation, definition(simulation, definition_id), level=hero_level(simulation))
    return max(1, value_of(simulation, piece) * PAID_K // 1000)


def _offered(simulation: Mapping[str, Any], revision: int) -> tuple[list[Any], list[str]]:
    from app.apps.rpg.foundation.core.determinism import deterministic_rng
    from app.apps.rpg.foundation.state.changes import OrderMarked, QuestOffered
    from app.apps.rpg.rules.crafts import knowing
    from app.apps.rpg.rules.economy.trade import coins

    market, day = market_trade.market_here(simulation), market_trade.today(simulation)
    if not _may_offer(simulation, market, day):
        return [], []
    able = [trade for trade in sorted(T.held(simulation)) if T.level(simulation, trade) in (C.ABLE, C.MASTER)]
    seen = None
    for shop in _shops(simulation):
        for trade in able:
            if not repute.knows_craft(simulation, shop["person"], trade):
                continue
            seen = seen or knowing.known(simulation)
            asked = [(one, price) for one in _wanted(simulation, shop, trade, seen, market)
                     if (price := price_of(simulation, one)) <= shop["cash"]]
            if not asked:
                continue
            definition_id, price = deterministic_rng("craft.order", f"{market}|{day}").choice(asked)
            quest = _quest(simulation, shop, market, day, definition_id, seen.made_of(definition_id)["rarity"], price)
            if any(_id(_d(row)) == quest["id"] for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
                return [], []
            line = (f'{_person(simulation, shop["person"])} has an order for you: "{quest["objective"]}", for '
                    f"{coins(price, simulation)}, within {DUE_DAYS} days of your taking it on.")
            return [QuestOffered(quest_id=quest["id"], npc_id=shop["person"], quest=quest),
                    OrderMarked(settlement=market, day=day), *_remembered(simulation, shop["person"], trade, revision)], [line]
    return [], []


def _remembered(simulation: Mapping[str, Any], npc_id: str, trade: str, revision: int) -> list[Any]:
    """The memory of one who had it from word alone, so that they still know it when the word is gone."""
    from app.apps.rpg.foundation.state.changes import MemoryNoted
    from app.apps.rpg.rules import people_memory as PM
    from app.apps.rpg.rules.settings import memory_per_person

    if repute.remembers(simulation, npc_id, trade):
        return []
    event = repute.EVENT + trade
    return [MemoryNoted(npc_id=npc_id, memory_id=PM.memory_id(revision, npc_id, event), day=PM.today(simulation), kind="saw",
                        subject=PM.HERO, event=event, importance=PM.IMPORTANCE[PM.CRAFT], keep=memory_per_person(simulation),
                        text=repute.text_of(simulation, trade, "I heard that the hero made a master's piece"))]


def _quest(simulation: Mapping[str, Any], shop: Mapping[str, Any], market: str, day: int, definition_id: str,
           rarity: str, price: int) -> dict[str, Any]:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.interactions.gear_items import definition

    person, named = _person(simulation, shop["person"]), _s(definition(simulation, definition_id).get("name")) or definition_id
    quest_id = f"quest:order:{market}:{definition_id}:{day}"
    summary = f"Make the {named} yourself, {rarity} or better, and give it to {person}"
    return {"id": quest_id, "quest_id": quest_id, "title": f"{named} for {person}", "status": "available", "tier": "side",
            "objective": summary, "hook": f"{person} knows your work and wants a piece of your own making: the {named}, "
            f"{rarity} or better. They put {coins(price, simulation)} aside for it when you take the order on.",
            "rewards": [], "locations": [], "visited_locations": [], "giver_id": shop["person"],
            "offered_at_minute": routines.clock(simulation), "source": SOURCE, "deadline_hours": DUE_DAYS * 24,
            "steps": [{"id": "deliver", "summary": summary,
                       "all_of": [{"give": definition_id, "target": shop["person"], "made_for": quest_id}]}],
            SOURCE: {"shopkeeper": shop["person"], "market": market, "holder": shop["holder"], "definition": definition_id,
                     "rarity": rarity, "price": price, "day": day, "contract": f"contract:{quest_id.removeprefix('quest:')}"}}


# --- Taken and paid --------------------------------------------------------------------------------------------------

def taken(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[Any], str, bool]:
    """(the changes, what is said, whether the order is taken on). No changes: it can't be taken here and the offer
    stands. Changes without its being taken on: the shop hasn't the coin any more, and the offer is over."""
    from app.apps.rpg.foundation.state.changes import ContractTaken, MarketGoodsMoved, QuestStatusChanged
    from app.apps.rpg.rules.economy.trade import coins

    row, book = _d(quest.get(SOURCE)), market_trade.book_of(simulation)
    contract, holder, price = _s(row.get("contract")), _s(row.get("holder")), _i(row.get("price"))
    person = _person(simulation, _s(row.get("shopkeeper")))
    if not market_trade.active(simulation) or not contract or _book.part_of(book, contract):
        return [], "That order is no longer to be had.", False
    if market_trade.market_here(simulation) != _s(row.get("market")):
        place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(_s(row.get("market"))))
        return [], f"{person} settles that in person, in {_s(place.get('name')) or 'their own town'}.", False
    if not _book.part_of(book, holder) or _book.cash_of(book, holder) < price:
        return [QuestStatusChanged(quest_id=_id(quest), status="expired")], (
            f"{person} can't pay for it after all: the {coins(price, simulation)} are spent. Nothing comes of the order."), False
    return [ContractTaken(contract_id=contract, record={"owner": holder, "quest": _id(quest), "deposit": price,
                                                        "day": market_trade.today(simulation)}),
            MarketGoodsMoved(moves=[], transfers=[{"from": holder, "to": contract, "amount": price,
                                                   "why": "put aside for an order"}])], (
        f"{person} puts {coins(price, simulation)} aside for it."), True


def delivered(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[Any], str]:
    """The sum that was put aside, to the hero."""
    from app.apps.rpg.foundation.state.changes import ContractSettled, PurseChanged
    from app.apps.rpg.rules.economy.trade import coins

    account, row = _account(simulation, quest), _d(quest.get(SOURCE))
    if _s(account.get("state")) != "open":
        return [], ""
    contract, cash = _s(row.get("contract")), _i(account.get(_book.CASH))
    person = _person(simulation, _s(row.get("shopkeeper")))
    paid = [PurseChanged(delta_copper=cash, reason=f"an order for {person}", counterparty=contract,
                         quest_id=_id(quest))] if cash > 0 else []
    return [*paid, ContractSettled(contract_id=contract, outcome="delivered")], (
        f"{person} pays you the {coins(cash, simulation)} agreed." if paid else "")




# --- The piece itself ------------------------------------------------------------------------------------------------

def marked(item_id: str, quest_id: str) -> str:
    """A piece's id with the order it is for, so that it never stacks with one that was bought."""
    return f"{item_id.split(MARK, 1)[0]}{MARK}{quest_id}"


def made_for(simulation: Mapping[str, Any], item_id: str) -> str:
    """The order a carried piece was made for; ``""`` for any other thing."""
    from app.apps.rpg.rules.crafts.materials import item_id as id_of, pack

    return next((_s(row.get("made_for")) for row in pack(simulation) if id_of(row) == item_id), "")


def bound(simulation: Mapping[str, Any], added: Any) -> list[Any]:
    """What came out at the bench as the changes that add it: one piece of what is ordered is the order's."""
    from app.apps.rpg.rules.crafts.materials import pack
    from app.apps.rpg.rules.interactions import gear

    quest = open_order(simulation)
    row, quest_id = _d(quest.get(SOURCE)), _id(quest)
    rarity, least = _s(_d(added.gear).get("rarity")), _s(row.get("rarity"))
    if (not quest or added.definition_id != _s(row.get("definition")) or rarity not in gear.RARITIES
            or least not in gear.RARITIES or gear.RARITIES.index(rarity) < gear.RARITIES.index(least)
            or any(_s(one.get("made_for")) == quest_id for one in pack(simulation))):
        return [added]
    own = added.model_copy(update={"item_id": marked(added.item_id, quest_id), "quantity": 1,
                                   "fields": {**added.fields, "made_for": quest_id}})
    return [own, *([added.model_copy(update={"quantity": added.quantity - 1})] if added.quantity > 1 else [])]


def for_whom(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """The name of who ordered a carried piece, while that order is open; ``""`` for any other thing."""
    made_for = _s(item.get("made_for"))
    quest = open_order(simulation) if made_for else {}
    return _person(simulation, _s(_d(quest.get(SOURCE)).get("shopkeeper"))) if quest and _id(quest) == made_for else ""


def not_the_order(simulation: Mapping[str, Any], item_id: str, recipient_id: str) -> str | None:
    """Of a thing given to somebody who waits for one like it, but which isn't the order's own piece: the id of that
    piece where it is carried, else ``""``. None for any other gift."""
    from app.apps.rpg.rules.crafts import materials as M

    here = _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))
    recipient_id = recipient_id or (_s(here[0]) if len(here) == 1 else "")  # unnamed, the one person here
    quest = open_order(simulation, _TAKEN)
    row, pack = _d(quest.get(SOURCE)), M.pack(simulation)
    item = next((one for one in pack if M.item_id(one) == item_id), {})
    if not quest or not item or recipient_id != _s(row.get("shopkeeper")) or (
            M.definition_of(item) != _s(row.get("definition")) or _s(item.get("made_for")) == _id(quest)):
        return None
    return next((M.item_id(one) for one in pack if _s(one.get("made_for")) == _id(quest)), "")


__all__ = ["DUE_DAYS", "MARK", "PAID_K", "SOURCE", "WAIT", "WEEK", "bound", "delivered", "for_whom", "made_for", "marked",
           "not_the_order", "open_order", "taken", "turn"]
