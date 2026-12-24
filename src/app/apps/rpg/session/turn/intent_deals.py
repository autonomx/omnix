"""What a line of trade means when the model's reading of it falls short: an exchange for a thing nobody here sells, a
ware named beside the one read, a purchase from the seller a line names, and a swap read as a sale and a purchase. Read
by ``session/turn/intent.py`` between the model's readings and the choice among them."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.dialogue.plan import WORTH
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import (
    bought_by_name, hired_by_name, named_in as _named_in, words_of as _words,
)

_SWAPS = re.compile(r"\b(?:trade|swap|exchange|barter|take|give|offer)\b.*\bfor\b", re.IGNORECASE | re.DOTALL)
_FROM_WHOM = re.compile(r"\b(?:from|off|at)\s+(.+)", re.I)  # whom a purchase is made from
_WANTS_THING = re.compile(r"\bfor (?:an?|some|your|one of|that|this|two|three)\s+((?:[\w'\u2019-]+\s?){1,5})", re.I)
_NO_THING = re.compile(r"\b(?:coins?|money|cash|price|deal|bargain|sum|pay(?:ment)?|worth|profit|while|moment|bit|minute|hour|day|night|week|favou?r|friend|change)\b", re.I)


def wanted_unsold(simulation: dict[str, Any], readings: list[IntentCandidate], text: str, here: set[str]) -> IntentCandidate | None:
    """"I'll give you my rain cloak for a warm scarf", to someone who sells no scarf, sold the cloak for coin: an
    exchange for a thing nobody here was read as selling is an offer put to them, who say what they have for it."""
    from app.apps.rpg.rules.economy.currency import coin_words_pattern

    wanted = _WANTS_THING.search(text) if _SWAPS.search(text) else None
    deal = next((row for row in readings if row.family in {"sell", "give"} and row.target_id and row.second_target_id in here), None)
    if deal is None or wanted is None or any(row.family == "buy" for row in readings) or _NO_THING.search(wanted[1]) or re.search(
            rf"\b(?:{coin_words_pattern(_sections.world_model_of(simulation))})s?\b", wanted[1], re.I):
        return None
    return IntentCandidate(family="talk", target_id=deal.second_target_id, target_kind="person", asks=True,
                           confidence=max(TRUSTED, deal.confidence), reason="model_reading",
                           slots=ReadingSlots(topics=(WORTH + deal.target_id, "wares")))


def as_named(scene: SceneView, reading: IntentCandidate, text: str) -> IntentCandidate:
    """A purchase aimed at one ware by a line that names another by its own name: "I buy three plain meals", read as
    three dry breads, bought the bread. A ride to hire is hired, for the days said."""
    offer = scene.entity(reading.target_id or "") if reading.family == "buy" and not reading.asks else None
    hire, days = hired_by_name(scene, offer.entity_id, text) if offer is not None else ("", 1)
    if hire:
        return replace(reading, target_id=hire, target_kind="offer", confidence=max(TRUSTED, reading.confidence),
                       slots=reading.slots.model_copy(update={"quantity": days}))
    if offer is None or offer.kind != "offer" or _named_in(offer, f" {_words(text)} "):
        return reading
    ware, count = bought_by_name(scene, text)
    if not ware or ware == offer.entity_id:
        return reading
    return replace(reading, target_id=ware, target_kind="offer", confidence=max(TRUSTED, reading.confidence),
                   slots=reading.slots.model_copy(update={"quantity": count if count and count < 100
                                                          else reading.slots.quantity}))


def of_seller(simulation: dict[str, Any], scene: SceneView, reading: IntentCandidate, text: str) -> IntentCandidate:
    """"A bowl of whatever is hot from Coralie Ibanez" was answered with when another cook opens: a purchase from one
    the line names is of what they sell, the one thing of that kind or the only thing they have, else their list."""
    from_whom = _FROM_WHOM.search(text)
    if reading.family != "buy" or reading.asks or reading.target_kind != "offer" or from_whom is None:
        return reading
    offers = _d(_d(_sections.world_model_of(simulation)).get("offers"))
    sold = {_s(_d(row).get("offer_id")): (who, _s(_d(row).get("service_kind"))) for who, rows in offers.items() for row in _l(rows)}
    said = f" {' '.join(_words(from_whom[1]).split()[:3])} "  # the name straight after it
    named = {entity.entity_id for entity in scene.of("person") if _named_in(entity, said) and offers.get(entity.entity_id)}
    if len(named) != 1 or reading.target_id not in sold or sold[reading.target_id][0] in named:
        return reading
    [who] = named
    theirs = [offer_id for offer_id, (seller, _) in sold.items() if seller == who]
    alike = [offer_id for offer_id in theirs if sold[offer_id][1] == sold[reading.target_id][1]]
    meant = (alike if len(alike) == 1 else theirs if len(theirs) == 1 else [None])[0]
    return replace(reading, target_id=meant, target_kind="offer" if meant else None, second_target_id=who,
                   confidence=max(TRUSTED, reading.confidence))


_DEALS = re.compile(r"\b(?:trade|swap|exchange|barter|take|give|offer)\b", re.I)
_FOR = re.compile(r"\bfor\b", re.I)
_NEXT_ACT = re.compile(  # between the deal's verb and "for" another thing begins: the "for" is that one's
    r"(?:\band\b|\bthen\b|[,;.!?])\s*(?:then\s+|i(?:'ll| will)?\s+)*(?:buy|purchase|take|get|grab|order|pay|ask|look|search|wait|go|"
    r"head|leave|eat|drink|rent|hire|pick|sleep|rest|walk|use|sell|talk|speak|call|reach|hunt|settle|spend|stay)\b", re.I)
_NOT_A_THING = re.compile(r"\b(?:road|journey|trip|way|walk|ride|trouble|help|now|later|free|nothing|good|luck|safekeeping|tonight|"
                          r"today|tomorrow|evening|morning|supper|dinner|lunch|breakfast|me|us|myself|him|her|them)\b", re.I)


def _one_deal(scene: SceneView, given: str, got: str, text: str) -> bool:
    """Whether "for" joins the two things: what comes straight after it is the thing got, or the thing given stands
    before it and no word of a use or a time after. "I sell my knife to Pell and take a room for the night" is two acts."""
    what_is_given, what_is_got = scene.entity(given), scene.entity(got)
    for deal in _DEALS.finditer(text):
        for joint in _FOR.finditer(text, deal.end()):
            before = text[deal.end():joint.start()]
            after = " ".join(_words(_NEXT_ACT.split(text[joint.end():], maxsplit=1)[0]).split()[:7])
            if _NEXT_ACT.search(before):
                break
            if what_is_got is not None and _named_in(what_is_got, f" {after} "):
                return True
            if what_is_given is not None and _named_in(what_is_given, f" {_words(before)} ") and not (
                    _NO_THING.search(after) or _NOT_A_THING.search(after)):
                return True
    return False


def swap(readings: list[IntentCandidate], text: str, scene: SceneView) -> IntentCandidate | None:
    """"I trade my rain cloak to Pell for a stim patch" is one deal, read as a sale and a purchase and asked back
    which: the purchase, with what is given for it (``rules/economy/trade.swap``). None when the line is no swap."""
    given = next((row for row in readings if row.family == "sell" and row.target_id and not row.asks), None)
    got = next((row for row in readings if row.family == "buy" and row.target_id and not row.asks), None)
    if given is None or got is None or not _one_deal(scene, given.target_id or "", got.target_id or "", text):
        return None
    return replace(got, second_target_id=got.second_target_id or given.second_target_id,
                   confidence=max(TRUSTED, given.confidence, got.confidence),
                   slots=got.slots.model_copy(update={"swap": given.target_id, "swap_quantity": given.slots.quantity}))


__all__ = ["as_named", "of_seller", "swap", "wanted_unsold"]
