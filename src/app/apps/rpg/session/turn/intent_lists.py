"""One line that takes up, or puts down, several things at once. The model reads each as its own reading, and two of
equal weight are otherwise asked between ("Do you mean the page or the receipt?"), though the line named both. Read by
``session/turn/intent.py`` between the model's readings and the choice among them."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.crime.steal import owned_floor_thing
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.dialogue.asks import ask, unresolved_ask
from app.apps.rpg.rules.economy.wares import copper
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.party.join import RECRUIT_SUBJECT
from app.apps.rpg.rules.spots import within_reach
from app.apps.rpg.session.turn.intent_prompt import TRUSTED

_LISTS = re.compile(r",|&|\b(?:and|both|as well|along with|together with)\b", re.IGNORECASE)
_BY_PRICE = re.compile(r"\b(?:cheapest|least expensive|(?P<dear>dearest|priciest|most expensive))\b", re.IGNORECASE)
_CHOOSES = re.compile(r"\bor\b", re.IGNORECASE)


def lists_both(text: str) -> bool:
    """A line that names several things, and leaves no choice among them."""
    return bool(_LISTS.search(text)) and not _CHOOSES.search(text)


def all_at_once(readings: list[IntentCandidate], text: str, *, sure: float) -> list[IntentCandidate]:
    """The readings, with several things taken (or put down) by a line that lists them made one act on all of them.
    A line that names one thing two of the scene could be, or that offers a choice, is still asked about."""
    if not readings or readings[0].family not in {"take", "drop"} or not lists_both(text):
        return readings
    first = readings[0]
    rest = {row.target_id: row for row in readings[1:]
            if row.family == first.family and row.target_kind == first.target_kind == "item" and row.confidence >= sure
            and not row.asks and row.target_id and row.target_id != first.target_id}
    if first.asks or not rest:
        return readings
    also = tuple((item, row.slots.quantity or 0) for item, row in rest.items())
    return [replace(first, slots=first.slots.model_copy(update={"also": also})),
            *(row for row in readings[1:] if row.family != first.family or row.target_id not in {*rest, first.target_id})]


def by_price(readings: list[IntentCandidate], text: str, simulation: Mapping[str, Any]) -> list[IntentCandidate]:
    """The readings, with purchases the line tells apart by price alone ("I buy the cheapest and eat it") made the one
    meant: which of the noodle bowl and the dough twists was asked back, with both prices just told."""
    asked = _BY_PRICE.search(text)
    if asked is None or len(readings) < 2 or any(row.family != "buy" or row.asks or not row.target_id for row in readings):
        return readings
    offers = _d(_d(_sections.world_model_of(simulation)).get("offers"))
    prices = {_s(offer.get("offer_id")): copper(_d(offer.get("price"))) for rows in offers.values() for offer in map(_d, _l(rows))}
    if any(row.target_id not in prices for row in readings):
        return readings
    pick = max if asked["dear"] else min
    meant = pick(readings, key=lambda row: prices[row.target_id or ""])
    return [replace(meant, confidence=max(1.0, meant.confidence))]


_WITH_WHAT = re.compile(r"\bwith (?:my|the|a|an) (?P<what>[^,.;!?]+)", re.IGNORECASE)


def weapon_first(readings: list[IntentCandidate], text: str, simulation: Mapping[str, Any]) -> list[IntentCandidate]:
    """The readings, with a blow struck "with my hook-pole", which is in the pack, made the taking of it in hand: the
    knife already there struck instead, and nobody said so."""
    first, how = readings[0] if readings else None, _WITH_WHAT.search(text)
    if first is None or first.family != "attack" or first.asks or how is None:
        return readings
    pack = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    held = {_s(item) for item in _d(pack.get("equipment")).values()}
    said = f" {' '.join(re.findall(r'[a-z0-9]+', how['what'].lower()))} "
    named = [_s(item.get("item_id")) for item in map(_d, _l(pack.get("items"))) if _s(item.get("category")) == "weapon"
             and f" {' '.join(re.findall(r'[a-z0-9]+', _s(item.get('name')).lower()))} " in said]
    if not named or held & set(named):
        return readings
    return [replace(first, family="equip", target_id=named[0], target_kind="item", second_target_id=None, slots=ReadingSlots())]


def taken_first(readings: list[IntentCandidate], simulation: Mapping[str, Any]) -> list[IntentCandidate]:
    """The readings, with something put on or used that lies where the hero stands made
    the picking of it up: "I take the hood and put it on" was told that the hero carries nothing like that. So is
    the stealing of what lies here and is nobody's: "I take a vial off the shelf", the way a story's step names, was
    told that nothing like that is on offer."""
    first = readings[0] if readings else None
    if first is None or first.family not in {*_OF_THE_PACK, "steal"} or first.asks or not first.target_id:
        return readings
    if first.family == "steal" and owned_floor_thing(simulation, first.target_id):
        return readings
    pack = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    lying = {_s(item.get("item_id") or item.get("id")) for _, item in within_reach(simulation)}
    if first.target_id not in lying - {_s(_d(item).get("item_id")) for item in _l(pack.get("items"))}:
        return readings
    return [replace(first, family="take", second_target_id=None, slots=ReadingSlots())]


_PAYS = re.compile(r"\b(?:i|we)(?:['\u2019]ll| will| can)? pay\b"
                   r"(?! (?:for )?(?:the|an?|my|our) (?!wages?\b|price|sum|fee|coin|money))|\bpay (?:you|him|her|them)\b|\b(?:hire|wages?)\b", re.IGNORECASE)
_A_DAY = re.compile(r"\ba day\b", re.IGNORECASE)  # a wage with a sum beside it; without one, how far the coast is
_UNPAID = re.compile(r"n't\b|n\u2019t\b|\b(?:not|no|never|without|nothing|less|instead|half|later|afterwards?|tomorrow|some ?day|owe|credit|"
                     r"when|after|until|at the end|(?<!at )once|too (?:much|many|high|dear|steep)|costs?|charges?|debts?|earn|they pay|pays? me)\b",
                     re.IGNORECASE)


def hired(readings: list[IntentCandidate], simulation: Mapping[str, Any], text: str = "") -> list[IntentCandidate]:
    """The readings, with the wage somebody asks for joining and the asking of them to join made the wage paid: "All
    right, two silver a day. Come with me" was asked back about, though either is the other. And with the asking alone,
    where the line itself says it pays: "Corin, I'll pay you two silver a day, come with me", said to one who had just
    asked that wage, was told the wage again, and "I pay Corin the wage he asks" was taken for a present (the Hollowmere
    month). A smaller sum than they ask doesn't hire them."""
    sure = [row for row in readings if row.confidence >= TRUSTED and not row.asks]
    if len(sure) == 1 and (sure[0].family == "party" or sure[0].slots.finance == "give") and not _UNPAID.search(text) and (
            _PAYS.search(text) or _A_DAY.search(text) and currency.read(_sections.world_model_of(simulation), text)):
        asked = unresolved_ask(simulation, sure[0].target_id or "", RECRUIT_SUBJECT)
        pay, said = int(_d(asked.get("ways")).get("coin") or 0), sure[0].slots
        offered = currency.read(_sections.world_model_of(simulation), text)
        if pay and asked.get("status") == "open" and not (said.kin or said.romance or said.parting or said.ultimatum) and (
                not offered or offered[0] >= pay):
            return [IntentCandidate(family="pay", target_id=_s(asked.get("ask_id")), target_kind="ask", confidence=1.0)]
    if len(sure) != 2 or {row.family for row in sure} != {"pay", "party"}:
        return readings
    paid, invited = sorted(sure, key=lambda row: row.family != "pay")
    wage, said = ask(simulation, paid.target_id or ""), invited.slots
    if said.kin or said.romance or said.parting or said.ultimatum:  # of the party's, but no asking along
        return readings
    return [paid] if wage.get("kind") == "recruit" and wage.get("npc_id") == invited.target_id else readings


_OF_THE_PACK = frozenset({"equip", "use_item"})  # what is done with a thing carried

_FED = frozenset({"buy", "provision"})  # the readings a line of eating and drinking comes back as


def fed_first(readings: list[IntentCandidate], text: str) -> list[IntentCandidate]:
    """"I eat a meal and drink some water" is two acts, not a choice of one: "Do you mean 'I buy a plain meal' or 'I
    look for food or water'?" was asked of it. A turn does one thing, so the first is done."""
    first = readings[0] if readings else None
    if first is None or first.asks or len(readings) < 2 or not _EATS_AND_DRINKS.search(text) or first.confidence < TRUSTED:
        return readings
    if {row.family for row in readings if row.confidence >= TRUSTED} <= _FED:
        return readings[:1]
    return readings


_EATS_AND_DRINKS = re.compile(
    r"\b(?:eat|food|meal|bite|bread|breakfast|lunch|dinner|supper|hungry)\b.*\b(?:and|then|with)\b.*\b(?:drinks?|water|jug|beer|tea|ale)\b"
    r"|\b(?:drinks?|water|jug|beer|tea|ale)\b.*\b(?:and|then|with)\b.*\b(?:eat|food|meal|bite|bread|breakfast|lunch|dinner|supper)\b",
    re.IGNORECASE | re.DOTALL)


__all__ = ["all_at_once", "by_price", "fed_first", "hired", "lists_both", "taken_first", "weapon_first"]
