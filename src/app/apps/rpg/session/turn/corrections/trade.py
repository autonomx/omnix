"""Corrections of lines on goods, coin, work and what the hero owns."""
from __future__ import annotations

import re

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.dialogue.plan import WORTH
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn import intent_deals as deals, intent_lists as lists
from app.apps.rpg.session.turn.intent_decide import CLOSE
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import bought_by_name as _bought_by_name, named_here, named_in

_PAYS_THEM = re.compile(r"^\W*(?:(?:fine|ok(?:ay)?|all right|alright|very well|here)\W+)?(?:i|we)(?:['\u2019]ll| will)?\s+(?:pay|hand over|hand them|give them)\b[^?]*$", re.I)
_OWED = re.compile(r"\b(?:ow(?:e|ed|ing)|debts?|loans?|borrowed|pay back|wages?)\b", re.I)
_DEALS = frozenset({"buy", "sell", "broker", "game"})  # what costs or commits: asked about when the reading is unsure

Readings = list[IntentCandidate]


@correction("I pay their 6 credits")
def toll_paid(line: Line) -> Readings | None:
    """Said to the band that asks them, it was asked back: whom did the hero mean, and for what?"""
    combat = _d(_sections.combat_state_of(line.simulation))
    asked = bool(combat.get("active")) and int(combat.get("toll") or 0) > 0  # those who bar the way ask coin to let them pass
    if line.readings or not asked or not _PAYS_THEM.match(line.text) or named_here(line.scene, line.text):
        return None
    return [IntentCandidate(family="wayside", confidence=TRUSTED + CLOSE, reason="model_reading", slots=ReadingSlots(wayside="pay"))]


@correction("I pay Static the three credits I still owe them")
def debt_repaid(line: Line) -> Readings | None:
    """It was read, unsure, as someone else's ask, and told as an attempt that came to nothing: coin for one person here
    whom the hero owes repays them."""
    from app.apps.rpg.rules.economy.credit import owes

    row = line.rows[0] if line.rows else {}
    sure = line.first is not None and line.first.confidence >= TRUSTED
    if _s(row.get("family")) != "pay" or row.get("asks") or sure or not _OWED.search(line.text):
        return None
    owed = [entity.entity_id for entity in line.scene.of("person", here=True)
            if named_in(entity, line.said) and owes(line.simulation, entity.entity_id)]
    if len(owed) != 1:
        return None
    money = _s(_d(row.get("slots")).get("money"))
    return [IntentCandidate(family="lend", target_id=owed[0], target_kind="person", confidence=TRUSTED,
                            reason="model_reading", slots=ReadingSlots(finance="repay", money=money[:60]))]


@correction("What can I get to eat here for a few credits?", "status")
def goods_on_sale(line: Line) -> Readings | None:
    """It was read as a question about four dishes by their ids, and told the hero's health and pack: goods on sale here,
    asked about, are told as what is sold."""
    from app.apps.rpg.rules.economy.trade import sold_kinds

    first = line.readings[0]
    if first.slots.status or not line.rows:
        return None
    kinds = sold_kinds(line.simulation, (_s(topic) for topic in _l(_d(line.rows[0].get("slots")).get("topics"))))
    return line.first_with(slots=first.slots.model_copy(update={"status": kinds})) if kinds else None


@correction("I work four hours for the medicine makers", "work")
def workplace_said(line: Line) -> Readings | None:
    """It was worked for the brewers: the reading has no word for whom."""
    from app.apps.rpg.rules.economy.livelihood import workplace_said as said

    group = said(line.text)
    return line.first_with(slots=line.readings[0].slots.model_copy(update={"choice": f"workplace:{group}"})) if group else None


@correction("How do I get my bike back?", "ride")
def ride_asked(line: Line) -> ModelReading | None:
    """Of a bike left across the city, it was played as a search of the pack: the status says where each ride stands."""
    if not line.asks or line.called:
        return None
    first = line.readings[0]
    return settled("status", confidence=first.confidence, reason=first.reason, asks=True, status=("inventory",))


@correction("What work could I do here for pay?", "work")
def work_asked(line: Line) -> ModelReading | None:
    """It was played as an attempt that came to nothing: the rule says who takes on hands here today, for how long and at
    what wage; asking works no hours."""
    if not line.asks or line.called:
        return None
    return settled("work", confidence=max(TRUSTED, line.readings[0].confidence), reason="work_asked", asks=True)


@correction("What can I make here?", "craft")
def craft_asked(line: Line) -> ModelReading | None:
    """It is the rule's to answer, with the goods each takes; a refused craft makes nothing."""
    if not line.asks or line.called:
        return None
    return settled("craft", confidence=line.readings[0].confidence, reason=line.readings[0].reason, asks=True)


@correction("I buy a house here on Lantern Street")
def deal_said(line: Line) -> ModelReading | None:
    """It came back unsure, with a holding there is none of, and was only told."""
    from app.apps.rpg.rules.economy.property_words import deal_said as said

    deal = said(line.text) if line.to_no_one else ""
    return settled("own", holding=deal) if deal else None


@correction("I put 100 credits into the Tool stall's trade")
def stake_said(line: Line) -> ModelReading | None:
    """Nobody by name keeps the stall, so the reading had no one to aim at: it is a stake in its trade."""
    from app.apps.rpg.rules.economy.property_words import stake_said as said

    staked, seller, coin = said(line.simulation, line.text) if line.to_no_one else ("", "", "")
    return settled("own", seller, holding=staked, money=coin) if staked else None


@correction("What do I own?")
def holdings_asked(line: Line) -> ModelReading | None:
    """It told the hero's whole pack and their standing."""
    from app.apps.rpg.rules.economy.property_words import asked_of_mine

    return told("holdings") if line.to_no_one and asked_of_mine(line.text) else None


@correction("How much would a workshop cost me here?")
def property_asked(line: Line) -> ModelReading | None:
    """It was put to a barkeep who sells none, and "what property could I buy" listed the shops' wares: what a place of
    the hero's own costs is the settlement's to say."""
    from app.apps.rpg.rules.economy.property_words import asked_of

    return told("property") if line.to_no_one and asked_of(line.text) else None


@correction("Where can I hire a cargo drone?")
def where_sold(line: Line) -> ModelReading | None:
    """It was put to a barkeep who didn't know, though a dealer on the street hires one."""
    from app.apps.rpg.rules.economy.trade import where_sold as sold_at
    from app.apps.rpg.rules.economy.wares import stall_asked

    sold = (sold_at(line.simulation, line.text) or stall_asked(line.simulation, line.text)) if line.to_no_one else ()
    return told("offers", sold) if sold else None


@correction("What does cloth sell for here?")
def goods_priced(line: Line) -> ModelReading | None:
    """It listed a provisions stall's meals, and not a word of cloth."""
    from app.apps.rpg.rules.economy.story import goods_priced as priced

    goods = priced(line.simulation, line.text) if line.to_no_one else ()
    return told("goods", goods) if goods else None


@correction("What goods here could I sell for a profit in another district?")
def trade_asked(line: Line) -> ModelReading | None:
    """What any trader here could say is told."""
    from app.apps.rpg.rules.economy.story import asked_of_caravans, asked_of_trade

    if not line.to_no_one or not asked_of_trade(line.text):
        return None
    return told("caravans" if asked_of_caravans(line.text) else "trade")


@correction("What's that old gaff worth to you?", "sell")
def worth_asked(line: Line) -> ModelReading | None:
    """It was answered with the seller's own wares: they say what they would pay."""
    first = line.readings[0]
    if not line.asks or not first.target_id:
        return None
    hearer = next((who for who in (first.second_target_id, line.called, line.scene.focus_id) if who and who in line.here), "")
    return settled("talk", hearer, "person", confidence=max(TRUSTED, first.confidence), asks=True,
                   topics=(WORTH + first.target_id,)) if hearer else None


@correction("A bowl of whatever is hot from Coralie Ibanez")
def of_seller(line: Line) -> Readings | None:
    """A purchase from one the line names is of what they sell (``intent_deals.of_seller``)."""
    if line.first is None:
        return None
    theirs = deals.of_seller(line.simulation, line.scene, line.first, line.text)
    return None if theirs is line.first else [theirs, *line.readings[1:]]


@correction("I buy three plain meals")
def ware_by_name(line: Line) -> Readings | None:
    """A ware named by its own name is the one bought (``intent_deals.as_named``)."""
    return [deals.as_named(line.scene, line.first, line.text), *line.readings[1:]] if line.first is not None else None


@correction("I'll give you my rain cloak for a warm scarf")
def wanted_unsold(line: Line) -> ModelReading | None:
    """An exchange for a thing nobody here sells is an offer put to them (``intent_deals.wanted_unsold``)."""
    offered = deals.wanted_unsold(line.simulation, line.readings, line.text, line.here)
    return ModelReading(reading=offered) if offered else None


@correction("I trade my rain cloak to Pell for a stim patch")
def swap(line: Line) -> ModelReading | None:
    """One deal, read as a sale and a purchase and asked back which (``intent_deals.swap``)."""
    exchange = deals.swap(line.simulation, line.readings, line.text, line.scene)
    return ModelReading(reading=exchange) if exchange else None


@correction("I strike him with my hook-pole")
def weapon_first(line: Line) -> Readings:
    """A weapon the blow is struck with is taken in hand first (``intent_lists.weapon_first``)."""
    return lists.weapon_first(line.readings, line.text, line.simulation)


@correction("I buy the cheapest and eat it")
def by_price(line: Line) -> Readings:
    """Purchases told apart by price alone are the one meant (``intent_lists.by_price``)."""
    return lists.by_price(line.readings, line.text, line.simulation)


@correction("I take the page and the receipt")
def all_at_once(line: Line) -> Readings:
    """Several things listed are one act on all of them (``intent_lists.all_at_once``)."""
    return lists.all_at_once(line.readings, line.text, sure=TRUSTED)


@correction("I eat a bowl of noodles at Ren's")
def unsure_deal(line: Line) -> ModelReading | None:
    """Read as that very purchase but unsure, it was told as ten minutes in which nothing happened: a deal known by name
    is asked about before coin changes hands."""
    deal = line.first
    if (deal is None or deal.family not in _DEALS or not deal.target_id or deal.asks or line.is_question
            or line.scene.entity(deal.target_id) is None):
        return None
    return ModelReading(between=(deal,))


@correction("I buy three plain meals from the Provisions stall")
def bought_by_name(line: Line) -> ModelReading | None:
    """It was asked back whose meals, among those of five sellers."""
    ware, count = _bought_by_name(line.scene, line.text) if line.about in {"", "buy", "provision"} else ("", None)
    return settled("buy", ware, "offer", quantity=count if count and count < 100 else None) if ware else None


__all__ = ["all_at_once", "bought_by_name", "by_price", "craft_asked", "deal_said", "debt_repaid", "goods_on_sale", "goods_priced",
           "holdings_asked", "of_seller", "property_asked", "ride_asked", "stake_said", "swap", "toll_paid", "trade_asked",
           "unsure_deal", "wanted_unsold", "ware_by_name", "weapon_first", "where_sold", "work_asked", "workplace_said",
           "worth_asked"]
