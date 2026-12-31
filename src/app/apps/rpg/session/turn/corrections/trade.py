"""Corrections of lines on goods, coin, work and what the hero owns."""
from __future__ import annotations

import re
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import HERO, close_kin
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.foundation.state.reads import person_name
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.crime import law as crime_law, reach
from app.apps.rpg.rules.dialogue.plan import WORK, WORTH
from app.apps.rpg.rules.economy.crafting import makeable
from app.apps.rpg.rules.economy.property_words import asked_of, asked_of_mine, deal_said as said
from app.apps.rpg.rules.economy.story import asked_of_caravans, asked_of_trade, goods_priced as priced
from app.apps.rpg.rules.economy.trade import at_the_counter, sold_kinds, where_sold as sold_at
from app.apps.rpg.rules.economy.wares import stall_asked
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.session.turn import intent_deals as deals, intent_lists as lists
from app.apps.rpg.session.turn.intent_decide import CLOSE
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled, told
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import (
    bought_by_name as _bought_by_name,
    named_here,
    named_in,
    put_to_here,
    words_of as _words,
)

_PAYS_THEM = re.compile(r"^\W*(?:(?:fine|ok(?:ay)?|all right|alright|very well|here)\W+)?(?:i|we)(?:['\u2019]ll| will)?\s+(?:pay|hand over|hand them|give them)\b[^?]*$", re.I)
_BRIBES = re.compile(r"\bbrib(?:e|es|ing)\b|\b(?:look(?:s|ing)? (?:the other way|away|elsewhere)|turn(?:s|ing)? (?:a blind eye|\w+ (?:head|back))"
                     r"|forget (?:you|he|she|they|it|this|that|about|what|my face)|under the table"
                     r"|for (?:your|his|her|their) (?:own )?(?:pocket|purse|trouble)|never saw me|(?:haven|had)n['\u2019]?t seen me)\b", re.I)
_OWED = re.compile(r"\b(?:ow(?:e|ed|ing)|debts?|loans?|borrowed|pay back|wages?)\b", re.I)
_NO_WARE = re.compile(r"\b(?:buy|purchase|get)\s+(?:some|any|a few|more|my)?\s*(?:supplies|goods|wares|things|stuff|something|anything)"
                      r"(?:\s+(?:from|at|off)\b[^,;.!?]*)?\W*$", re.I)
_BUYING = re.compile(r"^\W*(?:i|we)(?: will|['\u2019]ll|(?: would|['\u2019]d) like to)? (?:buy|order|purchase|eat|drink)\b", re.I)
_FROM_A_STALL = re.compile(r"^\W*(?:i|we)(?: will|['\u2019]ll|['\u2019]d like to)? (?:(?:pick|grab) (?:me |us )?up|grab|get|fetch|collect)\b"
                           r"(?=[^.;?]*\b(?:from|at|off) (?:the|a|an) (?:[\w'\u2019-]+ ){0,3}(?:stalls?|shops?|stores?|counters?)\b)", re.I)
_MEAL = re.compile(r"\b(?:meals?|food|eat|supper|dinner|breakfast|lunch|bowls?|stews?|soups?|pottage)\b", re.I)
_UNPAID = re.compile(r"\b(?:steal|without (?:paying|being|them|anyone|anybody)|unpaid|sneak|slip|unseen|quietly|while (?:nobody|no one))\b", re.I)
_DRINK = re.compile(r"\b(?:drinks?|mugs?|ales?|beers?|tea|wine)\b", re.I)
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


@correction("I offer the captain a purse to look the other way")
def law_bribed(line: Line) -> Readings | None:
    """Coin offered to those who hold the hero for the law was read as given, and the whole fine was paid: it is a
    bribe, and whether they take it, and for how much, is the rule's to say."""
    combat = _d(_sections.combat_state_of(line.simulation))
    held = bool(combat.get("active")) and bool(_s(combat.get("law")))
    if not held or line.is_question or not _BRIBES.search(line.text):
        return None
    return [IntentCandidate(family="law", target_id="law:bribe", target_kind="law", confidence=TRUSTED, reason="model_reading")]


@correction("I offer the captain some coin to look the other way", "lend", "pay")
def nothing_to_bribe(line: Line) -> ModelReading | None:
    """Offered to one of the watch who has not stopped them, a wanted hero's coin was taken as a present and bought
    nothing: they are told so before it is handed over."""
    first = line.readings[0]
    if line.foes or line.is_question or first.asks or not _BRIBES.search(line.text):
        return None
    law_id = crime_law.law_at(line.simulation)
    if not law_id or crime_law.legal_status(line.simulation, law_id).fine_due <= 0 or first.target_id not in reach.here_now(line.simulation, law_id):
        return None
    name = person_name(line.simulation, _s(first.target_id))
    return ModelReading(question=f"{name} hasn't stopped you, so there is nothing yet for the coin to buy off: a bribe is for "
                                 "when the watch has hold of you. Do you mean to give it as a present all the same?", question_about="lend")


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
    first = line.readings[0]
    if first.slots.status or not line.rows:
        return None
    kinds = sold_kinds(line.simulation, (_s(topic) for topic in _l(_d(line.rows[0].get("slots")).get("topics"))))
    return line.first_with(slots=first.slots.model_copy(update={"status": kinds})) if kinds else None


_WORKS = re.compile(r"^\W*i(?:'ll| will)? (?:go (?:and |to )?)?work (?:(?:\w+ )?hours? )?(?:for|at|on) [\w' -]+\W*$", re.IGNORECASE)


@correction("I work four hours for the medicine makers", "work", "talk")
def workplace_said(line: Line) -> Readings | None:
    """It was worked for the brewers: the reading has no word for whom. "I work for the craftsmen", with somebody just
    spoken to, was an unsure remark to them; those words alone are the work."""
    from app.apps.rpg.rules.economy.livelihood import workplace_said as said

    group = said(line.text)
    first = line.readings[0]
    if group and first.family == "talk":
        if first.confidence >= 0.7 or first.asks or not _WORKS.match(line.text.replace("\u2019", "'")):
            return None
        return [IntentCandidate(family="work", confidence=TRUSTED + CLOSE, reason="model_reading",
                                slots=ReadingSlots(choice=f"workplace:{group}"))]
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
    what wage; asking works no hours. Asked of somebody here ("I ask Vosk if he has any work I could help with"), it is
    theirs to answer, and they know who takes on hands."""
    if not line.asks or line.called:
        return None
    if them := put_to_here(line.scene, line.text):
        return settled("talk", them, "person", asks=True, topics=(WORK,))
    return settled("work", confidence=max(TRUSTED, line.readings[0].confidence), reason="work_asked", asks=True)


_SEEKS_WORK = re.compile(r"^\W*i(?:'ll| will|'m| am)?(?: go| going)? (?:look(?:ing)?|hunt(?:ing)?|search(?:ing)?|ask(?:ing)?) (?:around |about )?"
                         r"(?:here )?for (?:some |any |a bit of )?(?:(?:paid|day|honest) )?(?:work|labour|labor)"
                         r"(?: (?:here|today|in town|to do|for (?:pay|coin|the day)|around here))*\W*$", re.IGNORECASE)
_WHO_HIRES = re.compile(r"^\W*(?:i ask (?:around )?)?who(?:'s| is)? (?:hiring|tak(?:es|ing) on (?:hands|help|workers?|labou?r)|"
                        r"(?:needs|wants|pays for) (?:a hand|hands|workers?|labou?r))\b", re.IGNORECASE)


@correction("I look for work here")
def work_sought(line: Line) -> ModelReading | None:
    """It was refused as a quest nobody had offered: it asks who takes on hands here."""
    said = line.text.replace("\u2019", "'")
    if line.called or not (_SEEKS_WORK.match(said) or _WHO_HIRES.match(said)):
        return None
    return settled("work", confidence=TRUSTED + CLOSE, reason="work_asked", asks=True)


@correction("What can I make here?", "craft")
def craft_asked(line: Line) -> ModelReading | None:
    """It is the rule's to answer, with the goods each takes; a refused craft makes nothing."""
    if not line.asks or line.called:
        return None
    return settled("craft", confidence=line.readings[0].confidence, reason=line.readings[0].reason, asks=True)


@correction("I start on a travel cloak of my own from cloth", "craft")
def craft_named(line: Line) -> Readings | None:
    """It was asked what the hero would make, with the cloak itself first among the answers: of what could be made here,
    the one thing the line names is meant, and the rule says what it still needs."""
    first = line.readings[0]
    if first.target_id or first.asks or line.asks or first.slots.craft not in {"", "make"}:
        return None
    named = {one: _words(_s(made.get("name"))) for one, made in makeable(line.simulation).items()}
    named = {one: name for one, name in named.items() if name and re.search(rf"\b{re.escape(name)}(?:e?s)?\b", _words(line.text))}
    longest = [one for one, name in named.items() if not any(name != other and name in other for other in named.values())]
    return line.first_with(target_id=longest[0], target_kind="item") if len(longest) == 1 else None


@correction("I buy a house here on Lantern Street")
def deal_said(line: Line) -> ModelReading | None:
    """It came back unsure, with a holding there is none of, and was only told."""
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
    return told("holdings") if line.to_no_one and asked_of_mine(line.text) else None


@correction("How much would a workshop cost me here?")
def property_asked(line: Line) -> ModelReading | None:
    """It was put to a barkeep who sells none, and "what property could I buy" listed the shops' wares: what a place of
    the hero's own costs is the settlement's to say."""
    return told("property") if line.to_no_one and asked_of(line.text) else None


_WARES_OF_ALL = re.compile(
    r"(?:\bwhat\b[^.?!]*\b(?:others?|every(?:one|body)|they all|stalls|stallkeepers|traders|sellers|market|people)\b[^.?!]*\b(?:sells?|selling"
    r"|on sale|for sale)|\b(?:look over|look through|look at|browse|see)\s+(?:all\s+)?(?:the|their)\s+(?:wares|goods on sale|goods for sale))"
    r"(?:\s+(?:here|today|now|around here|on sale|in this \w+|in the market))*\s*(?:[.?!]|$)", re.I)


@correction("What do Yeva and the others sell here?")
def wares_of_all(line: Line) -> ModelReading | None:
    """It asked back whether one trader was meant, or a look around: what all here sell is told of no one."""
    return told("wares") if line.to_no_one and _WARES_OF_ALL.search(line.text) else None


@correction("Where can I hire a cargo drone?")
def where_sold(line: Line) -> ModelReading | None:
    """It was put to a barkeep who didn't know, though a dealer on the street hires one."""
    sold = (sold_at(line.simulation, line.text) or stall_asked(line.simulation, line.text)) if line.to_no_one else ()
    return told("offers", sold) if sold else None


@correction("What does cloth sell for here?")
def goods_priced(line: Line) -> ModelReading | None:
    """It listed a provisions stall's meals, and not a word of cloth."""
    goods = priced(line.simulation, line.text) if line.to_no_one else ()
    return told("goods", goods) if goods else None


@correction("What goods here could I sell for a profit in another district?")
def trade_asked(line: Line) -> ModelReading | None:
    """What any trader here could say is told."""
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


@correction("I buy supplies from Wenna Hatch", "buy")
def no_ware_named(line: Line) -> Readings | None:
    """It was read, half sure, as a bowl of her pottage, and paid for: a line that names nothing it would buy is answered
    with what they sell."""
    if not _NO_WARE.search(line.text):
        return None
    sellers = [entity.entity_id for entity in line.scene.of("person", here=True) if named_in(entity, line.said)]
    return line.first_with(target_id=None, target_kind=None, confidence=TRUSTED + CLOSE,
                           second_target_id=sellers[0] if len(sellers) == 1 else line.readings[0].second_target_id)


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


@correction("I take the ash-gauze hood and put it on")
def taken_first(line: Line) -> Readings:
    """What lies here is picked up before it is put on or used (``intent_lists.taken_first``)."""
    return lists.taken_first(line.readings, line.simulation)


@correction("All right, the wage is agreed. Come with me")
def hired(line: Line) -> Readings:
    """The wage somebody asks and the asking of them along are one act: the wage paid (``intent_lists.hired``)."""
    return lists.hired(line.readings, line.simulation, line.text)


_GIVES_BACK = re.compile(r"^\W*(?:i|we)\b[^?]*?\b(?:(?:give|hand|bring|take|lead|turn)\b[^,.;?]*\b(?:back|in)|return)\b", re.I)


@correction("I give the hired horse back")
def hire_given_back(line: Line) -> ModelReading | None:
    """Given back, a hired horse became a gift to a bystander; returned "to the seller", it was asked back which of the
    people here was meant. It is handed to the one it was hired of, whoever else the line was read as naming."""
    from app.apps.rpg.rules.economy.carrying import is_hired
    from app.apps.rpg.rules.rides import definition_of, ride_id_of, rides_with_party

    if line.is_question or not _GIVES_BACK.search(line.text) or (line.first is not None and line.first.family == "move"):
        return None
    ours = rides_with_party(line.simulation)
    hired = [row for row in ours if is_hired(row)]
    named = [row for row in hired if {*_words(_s(definition_of(line.simulation, ride_id_of(row)).get("name"))).split()}
             & {*line.said.split()}]
    # "I give the horse to Piet", with a horse of the hero's own beside the hired one, says which only by "hired".
    if len(named) != 1 or not (" hire" in line.said or len(ours) == 1):
        return None
    return settled("give", _s(named[0].get("item_id")), "item", confidence=TRUSTED + CLOSE)


_SHARED = re.compile(r"\b(?:share|we|(?:one|some|a \w+) each|each of us)\b", re.I)  # "I eat a meal with Ines" stays the hero's own
_BOTH = re.compile(r"\b(?:both of us|us both|the two of us|each of us|all (?:\w+ )?of us|us all)\b", re.I)
# What a line calls the hero's close kin who travel with them, by the tie it is.
_KIN_CALLED = {"parent": ("mother", "mum", "mom", "father", "dad", "parent"), "sibling": ("sister", "brother"),
               "child": ("daughter", "son", "child"), "partner": ("wife", "husband", "partner")}


@correction("I share a hot meal with Ysolde", "buy", "use_item")
def eaten_together(line: Line) -> Readings | None:
    """It bought one meal, and only the companion ate: a meal had with someone who travels with the hero is one each,
    their own mother too ("with Ysolde and my mother" left her standing by). So is food out of the pack: "we eat coarse
    rations together, all three of us" fed the hero alone."""
    kin = close_kin(line.simulation, HERO)
    party = {who: [*_words(_s(row.get("name"))).split(), *_KIN_CALLED.get(kin.get(who, ""), ())]
             for row in active_members(line.simulation) if (who := _s(row.get("npc_id")))}
    said = _words(line.text)

    def named_after(word: str) -> list[str]:
        return [who for who, names in party.items()
                if any(re.search(rf"\b{word} (?:(?:\w+ ){{1,4}}and )?(?:my )?{re.escape(name)}\b", said) for name in names if len(name) > 2)]

    beside = (named_after("with") if _SHARED.search(line.text) else []) or (list(party) if _BOTH.search(line.text) else [])
    if line.is_question:
        return None
    if not beside and (treated := named_after("for")):  # "two drinks, one for me and one for Ysolde": her mother drank it
        ours = len(treated) + bool(re.search(r"\bfor (?:me|myself)\b", said))
        return [replace(row, slots=row.slots.model_copy(update={"quantity": many, "topics": tuple(treated)}))
                if row.family == "buy" and (many := max(row.slots.quantity or 1, ours)) > 1
                and at_the_counter(line.simulation, _s(row.target_id)) else row for row in line.readings]
    if not beside:
        return None
    return [replace(row, slots=row.slots.model_copy(update={"topics": tuple(beside)})) if row.family == "use_item"
            else replace(row, second_target_id=beside[0],
                    slots=row.slots.model_copy(update={"quantity": 1 + len(beside), "topics": tuple(beside)}))
            if row.family == "buy" and row.slots.quantity in {None, 1} and at_the_counter(line.simulation, _s(row.target_id))
            else row for row in line.readings]


_ONE_OF_IT = re.compile(r"\b(?:one|an?|single|half|some|few|several|most)\b", re.I)
_ALL_OF_IT = re.compile(r"\ball (?:of )?(?:the|my|our|these|those|it|them|\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b|"
                        r"\b(?:them|it) all\b", re.I)
_NUMBERS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_N = rf"(\d+|{'|'.join(_NUMBERS)})"
# What is held back of a stack: a number of it ("all my hides but one"), or some that isn't said, which code leaves alone.
_KEPT = rf" (?:and )?(?:but|except(?: for)?|save|keep|keeping) (?:keep |for |only |just |the last )?{_N} "
_HELD_BACK = re.compile(r" (?:not all|except|(?:half|some|few|several|most) (?:of|the|my)|"
                        r"keep(?:ing)? (?:back|all|some|half|most|an?|the (?:rest|others?)|the \w+ ones?)) ")
_BESIDE = r"(?:(?!(?:for|the|my|our|in|and|or|of|from|at|to|a|an|dozen|hundred|score) )\w+ ){0,3}"


def _counted(number: str) -> int:
    return int(number) if number.isdigit() else _NUMBERS.index(number) + 1


@correction("I sell the burrower hides", "sell")
def every_one(line: Line) -> Readings | None:
    """One hide of four was sold: a stack named in the plural is all of it, or as many as the line says."""
    said, held = f" {_words(line.text)} ", {
        _s(_d(row).get("item_id") or _d(row).get("id")): _d(row)
        for row in _l(_d(_sections.inventory_state_of(_sections.player_state_of(line.simulation))).get("items"))}
    heads = {head: re.escape(head) for row in line.readings
             if (head := _words(_s(held.get(_s(row.target_id), {}).get("name"))).rpartition(" ")[2])}
    # so many of these, not of the coin or of something else: "but 2 silver is my lowest price", "but keep one lamp"
    kept = re.search(rf"{_KEPT}(?=$|(?:of|for|to|and|back) |{_BESIDE}(?:{'|'.join(heads.values()) or '$'})(?:e?s)? )", said)
    if kept is not None:
        said = f"{said[:kept.start()]} {said[kept.end():]}"
    every = _ALL_OF_IT.search(said) is not None or kept is not None and " all " in said
    if line.is_question or _HELD_BACK.search(said) or _ONE_OF_IT.search(said) and not every:
        return None
    back = _counted(kept[1]) if kept is not None else 0

    a_sum = currency.coin_words_pattern(_sections.world_model_of(line.simulation))

    def whole(row: IntentCandidate) -> int:
        item = held.get(_s(row.target_id), {})
        many, head = int(item.get("qty") or item.get("quantity") or 1), _words(_s(item.get("name"))).rpartition(" ")[2]
        plural = bool(head) and not head.endswith("s") and (f" {head}s " in said or f" {head}es " in said)
        if row.family != "sell" or row.slots.quantity is not None or many < 2 or not (plural or every or " both " in said):
            return 0
        number = (re.search(rf" {_N} (?:of (?:(?:the|my|our|these|those) )?)?{_BESIDE}{re.escape(head)}(?:e?s)? ", said) if head else None
                  ) or re.search(rf" all {_N} (?!(?:{a_sum})\b)", said)
        return max(0, many - back) if number is None else min(many, _counted(number[1])) or 1

    rows = [replace(row, slots=row.slots.model_copy(update={"quantity": many})) if (many := whole(row)) else row
            for row in line.readings]
    return rows if rows != line.readings else None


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


@correction("I pick up four coarse rations from the provisions stall", "take", "steal")
def got_at_a_stall(line: Line) -> ModelReading | None:
    """It was read as lifting the hero's own rations off the ground, and nothing by that name lay there: a thing for sale
    here, picked up from the stall that sells it, is bought. Taken without paying, it is said so."""
    if not _FROM_A_STALL.match(line.text) or _UNPAID.search(line.text):
        return None
    ware, count = _bought_by_name(line.scene, _FROM_A_STALL.sub("I buy", line.text))
    return settled("buy", ware, "offer", quantity=count if count and count < 100 else None) if ware else None


@correction("I buy a bowl of pottage from the fishmonger's girl")
def which_ware(line: Line) -> ModelReading | None:
    """Asked back "Which meal do you want to buy?", its answers were the names of the people here: they are what is on
    sale."""
    if line.about not in {"", "buy", "provision"} or not (line.about or _BUYING.match(line.text)):
        return None
    said = f"{line.text} {line.question}"
    kind = "meal" if _MEAL.search(said) else "drink" if _DRINK.search(said) else "buy"
    return ModelReading(question=line.question, question_about=kind)


_DAY_WORK = re.compile(r"\b(?:day|day's|days'|paid|honest) (?:work|labou?r)\b", re.IGNORECASE)


@correction("What else does the board have for me?")
def board_elsewhere(line: Line) -> ModelReading | None:
    """Asked where no broker's board hangs and no keeper is, it was a deal with nobody and not understood: where the
    boards the hero knows of are is told (guilds-and-fixers.md, 8)."""
    if line.foes or not line.rows or _s(line.rows[0].get("family")) != "broker" or line.scene.of("broker", here=True):
        return None
    if _DAY_WORK.search(line.text.replace("\u2019", "'")):  # a day's hire is no job of a board
        return settled("work", confidence=TRUSTED + CLOSE, reason="work_asked", asks=True)
    return told("boards")


__all__ = ["board_elsewhere", "all_at_once", "bought_by_name", "by_price", "craft_asked", "craft_named", "deal_said", "debt_repaid", "eaten_together", "every_one", "goods_on_sale", "goods_priced",
           "got_at_a_stall",
           "hire_given_back", "hired", "holdings_asked", "law_bribed", "nothing_to_bribe", "no_ware_named", "of_seller", "property_asked", "ride_asked", "stake_said", "swap", "taken_first", "toll_paid",
           "trade_asked", "unsure_deal", "wanted_unsold", "ware_by_name", "wares_of_all", "weapon_first", "where_sold", "which_ware", "work_asked", "workplace_said",
           "worth_asked"]
