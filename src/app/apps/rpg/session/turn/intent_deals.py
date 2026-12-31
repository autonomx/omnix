"""What a line of trade means when the model's reading of it falls short: an exchange for a thing nobody here sells, a
ware named beside the one read, a purchase from the seller a line names, and a swap read as a sale and a purchase. Read
by ``session/turn/intent.py`` between the model's readings and the choice among them."""
from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.currency import coin_words_pattern
from app.apps.rpg.rules.dialogue.plan import WORTH
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.naming import (
    bought_by_name, hired_by_name, named_in as _named_in, words_of as _words,
)

_SWAPS = re.compile(r"\b(?:trade|swap|exchange|barter|take|give|offer)\b.*\bfor\b", re.IGNORECASE | re.DOTALL)
_FROM_WHOM = re.compile(r"\b(?:from|off|at)\s+(.+)", re.I)  # whom a purchase is made from
_FROM_THEM = re.compile(r"\b(?:you|yours?|him|his|her|hers|them|theirs?)\b", re.I)  # somebody the line doesn't name
_BUYS_WHAT = re.compile(r"^\W*(?:i|we)\b[^,.;]*?\b(?:buy|order|purchase|eat|drink|have|get|take)\s+(.+?)(?:\s+(?:for|from|off|at|to|with|and|then)\b|[,.;!]|$)", re.I)
_PLAIN = frozenset("a an the some of one two three four five six bowl plate cup mug bit piece meal food drink something hot warm "
                   "cold fresh big small more another my our us me each for in on".split())
_WANTS_THING = re.compile(r"\bfor (?:an?|some|your|one of|that|this|two|three)\s+((?:[\w'\u2019-]+\s?){1,5})", re.I)
_NO_THING = re.compile(r"\b(?:coins?|money|cash|price|deal|bargain|sum|pay(?:ment)?|worth|profit|while|moment|bit|minute|hour|day|night|week|favou?r|friend|change)\b", re.I)


def wanted_unsold(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str,
                  here: Collection[str]) -> IntentCandidate | None:
    """"I'll give you my rain cloak for a warm scarf", to someone who sells no scarf, sold the cloak for coin: an
    exchange for a thing nobody here was read as selling is an offer put to them, who say what they have for it."""
    wanted = _WANTS_THING.search(text) if _SWAPS.search(text) else None
    deal = next((row for row in readings if row.family in {"sell", "give"} and row.target_id and row.second_target_id in here), None)
    if deal is None or wanted is None or any(row.family == "buy" for row in readings) or _NO_THING.search(wanted[1]) or re.search(
            rf"\b(?:{coin_words_pattern(_sections.world_model_of(simulation))})s?\b", wanted[1], re.I):
        return None
    return IntentCandidate(family="talk", target_id=deal.second_target_id, target_kind="person", asks=True,
                           confidence=max(TRUSTED, deal.confidence), reason="model_reading",
                           slots=ReadingSlots(topics=(WORTH + (deal.target_id or ""), "wares")))


def as_named(scene: SceneView, reading: IntentCandidate, text: str) -> IntentCandidate:
    """A purchase aimed at one ware by a line that names another by its own name: "I buy three plain meals", read as
    three dry breads, bought the bread. A ride to hire is hired, for the days said."""
    offer = scene.entity(reading.target_id or "") if reading.family == "buy" and not reading.asks else None
    hire, days = hired_by_name(scene, offer.entity_id, text) if offer is not None else ("", 1)
    if hire:
        return replace(reading, target_id=hire, target_kind="offer", confidence=max(TRUSTED, reading.confidence),
                       slots=reading.slots.model_copy(update={"quantity": days}))
    if offer is not None and offer.kind == "item":  # more of what the hero carries: aimed at the pack's own rations
        ware, count = bought_by_name(scene, text)
        seller = scene.entity(reading.second_target_id or "")
        return replace(reading, target_id=ware, target_kind="offer", confidence=max(TRUSTED, reading.confidence),
                       second_target_id=reading.second_target_id if seller is not None and _named_in(
                           seller, f" {_words(text)} ") else None,
                       slots=reading.slots.model_copy(update={"quantity": count or reading.slots.quantity})) if ware else reading
    if offer is None or offer.kind != "offer" or _named_in(offer, f" {_words(text)} "):
        return reading
    ware, count = bought_by_name(scene, text)
    if ware and _bought_beside(offer, scene.entity(ware), text):
        return reading
    ware = ware or _by_its_word(scene, offer.names, text)
    if not ware or ware == offer.entity_id:
        return reading
    return replace(reading, target_id=ware, target_kind="offer", confidence=max(TRUSTED, reading.confidence),
                   slots=reading.slots.model_copy(update={"quantity": count if count and count < 100
                                                          else reading.slots.quantity}))


def _of_worth(name: str) -> set[str]:
    """The words of a ware's name that tell it from another's."""
    return {word.rstrip("s") for word in _words(name).split() if word not in _PLAIN and len(word) > 2}


def _bought_beside(read_as: Any, named: Any, text: str) -> bool:
    """Whether the ware called by its name is of another act of the line, and what the line buys is what it was read as:
    "I buy another bowl of pottage for Ysolde and refill my waterskin" bought a second waterskin."""
    bought = _BUYS_WHAT.search(text)
    wanted = _of_worth(bought[1]) if bought is not None else set()
    return any(wanted & _of_worth(name) for name in read_as.names) and not any(wanted & _of_worth(name) for name in named.names)


def _by_its_word(scene: SceneView, read_as: tuple[str, ...], text: str) -> str:
    """The one ware here with a word of what the line buys, when the one it was read as has none of them: "two bowls of
    eel stew" bought the dearest meal twice, with smoked eel on bread on sale beside it (the Hollowmere playtest)."""
    bought = _BUYS_WHAT.search(text)
    wanted = _of_worth(bought[1]) if bought is not None else set()
    if not wanted or any(wanted & _of_worth(name) for name in read_as):
        return ""
    having = [entity.entity_id for entity in scene.of("offer", here=True) if any(wanted & _of_worth(name) for name in entity.names)]
    return having[0] if len(having) == 1 else ""


def of_seller(simulation: Mapping[str, Any], scene: SceneView, reading: IntentCandidate, text: str) -> IntentCandidate:
    """"A bowl of whatever is hot from Coralie Ibanez" was answered with when another cook opens: a purchase from one
    the line names is of what they sell, the one thing of that kind or the only thing they have, else their list."""
    if reading.family != "buy" or reading.asks or reading.target_kind != "offer":
        return reading
    keeper = scene.entity(reading.second_target_id or "")
    if keeper is not None and not _named_in(keeper, f" {_words(text)} ") and not _FROM_THEM.search(text):
        # "Six coarse rations from the provisions stall" was read as asked of a trader beside it, who has none.
        reading = replace(reading, second_target_id=None)
    from_whom = _FROM_WHOM.search(text)
    if from_whom is None:
        return reading
    offers = _d(_d(_sections.world_model_of(simulation)).get("offers"))
    sold = {_s(_d(row).get("offer_id")): (who, _s(_d(row).get("service_kind"))) for who, rows in offers.items() for row in _l(rows)}
    said = f" {' '.join(_words(from_whom[1]).split()[:3])} "  # the name straight after it
    named = {entity.entity_id for entity in scene.of("person") if _named_in(entity, said) and offers.get(entity.entity_id)}
    if len(named) != 1 or reading.target_id not in sold or sold[reading.target_id][0] in named:
        return reading
    [who] = named
    theirs = [offer_id for offer_id, (seller, _) in sold.items() if seller == who]
    if (ware := scene.entity(reading.target_id)) is not None and (
            _named_in(ware, f" {_words(text)} ") or bought_by_name(scene, text)[0] == reading.target_id):
        # "Ten coarse rations from Rafe", a cook who has none, bought a pottage: the rule says who here does sell them.
        called = [row for offer_id in theirs if (row := scene.entity(offer_id)) is not None and set(row.names) & set(ware.names)]
        return replace(reading, target_id=called[0].entity_id if len(called) == 1 else reading.target_id, second_target_id=who)
    alike = [offer_id for offer_id in theirs if sold[offer_id][1] == sold[reading.target_id][1]]
    meant = (alike if len(alike) == 1 else theirs if len(theirs) == 1 else [None])[0]
    return replace(reading, target_id=meant, target_kind="offer" if meant else None, second_target_id=who,
                   confidence=max(TRUSTED, reading.confidence))


_DEALS = re.compile(r"\b(?:trade|swap|exchange|barter|take|give|offer|sell|hand|pay)\b", re.I)
_FOR = re.compile(r"\bfor\b", re.I)
_NEXT_ACT = re.compile(  # another thing begins: what comes after it belongs to that
    r"\bthen\b|(?:\band\b|[,;.!?])\s*(?:(?:please|also|i(?:'ll|\u2019ll| will)?)\s+)*(?:buy|purchase|take|get|grab|order|pay|ask|look|"
    r"search|wait|go|head|leave|eat|drink|rent|hire|pick|sleep|rest|walk|use|sell|talk|speak|call|reach|hunt|settle|spend|stay|want|need|"
    r"have|offer|give|hand|trade|swap|exchange|barter|bring|i(?:'d|\u2019d| would) like|(?:could|can|may) i)\b", re.I)
# A sentence ends, or something is done beside the deal: "my knife and visit Mira", "my knife, paying two silver for the stew",
# but not "my rope, and the fee,".
_BESIDE = re.compile(r"[.!?;]|\b(?:while|paying)\b|\band\b(?!\s+(?:all|the|my|an?|this|that|these|those|some)\b)", re.I)
# What follows "for" up to where the phrase ends, and what in it is no thing given in return: a price, a use or a time.
_PHRASE_ENDS = re.compile(r"[,;:.!?]|\b(?:i|you|and|or|to|from|with|at|in|on|by|for|if|when|so)\b", re.I)
_NOT_A_THING = re.compile(
    r"\b(?:road|journey|trip|trouble|safekeeping|luck|enough|bid)\b|\b(?:way|walk|ride|help|later|nothing|me|us|myself|him|her|them|sale|"
    r"selling|repairs?|(?:what|as much|whatever)(?:ever)?|silvers?|golds?|coppers|marks|crowns|credits|pence|shillings|pieces|bucks)\s*$|"
    r"^\s*(?:now|free|good|tonight|today|tomorrow|(?:the |this )?(?:evening|morning)|what|as much|whatever|\d+)\b", re.I)
_IT = re.compile(r"\b(?:it|them|(?:this|that|these|those)(?!\s+(?!to\b)\w))\b", re.I)  # the thing given, named before; not "that bunk"
_MONEY = re.compile(r"\b(?:\d+|money|cash|coins?|silvers?|golds?|coppers?|credits?|price|ten|twenty|one|two|three|four|five|six)\b", re.I)


def _coin(simulation: Mapping[str, Any], words: str) -> bool:
    """Whether these words speak of money: a number, or a coin of any world's or of this one's."""
    return bool(_MONEY.search(words) or re.search(
        rf"\b(?:{coin_words_pattern(_sections.world_model_of(simulation))})s?\b", words, re.I))


def _no_thing(simulation: Mapping[str, Any], scene: SceneView, phrase: str) -> bool:
    """Whether what follows "for" is a price, a time, a use or a person, and no thing given in return."""
    phrase = re.sub(r"\b\w+['\u2019]s(?=\s+\w)", " ", phrase)  # "a night's lodging" is a thing
    last = (_words(phrase).split() or [""])[-1]
    return not last or bool(_NO_THING.search(phrase) or _NOT_A_THING.search(phrase)) or _coin(simulation, last) or any(
        _named_in(person, f" {_words(phrase)} ") for person in scene.of("person"))


def _one_deal(simulation: Mapping[str, Any], scene: SceneView, given: str, got: str, text: str) -> bool:
    """Whether "for" joins the two things. Two acts are two unless the line has one of these shapes: the thing got
    straight after "for", with the thing given before it (or "it", and no money there); the thing got before "for" and the thing given
    straight after; or the thing given before it, then a thing worded some other way ("for a hot supper"), and no further
    act in the line that could be the purchase."""
    what_is_given, what_is_got = scene.entity(given), scene.entity(got)

    def names(entity: Any, words: str) -> bool:
        said = f" {_words(words)} "
        return entity is not None and (_named_in(entity, said) or any(  # "the stew", of a hot stew; "a bunk", of one for the night
            len(last := (_words(name).split(" for ")[0].split() or [""])[-1]) > 2 and f" {last} " in said for name in entity.names))

    for deal in _DEALS.finditer(text):
        for joint in _FOR.finditer(text, deal.end()):
            before, after = text[deal.end():joint.start()], text[joint.end():]
            if _NEXT_ACT.search(before) or _BESIDE.search(before):
                break
            phrase = _PHRASE_ENDS.split(after, maxsplit=1)[0]
            if names(what_is_got, phrase) and not re.search(r"\b(?:money|cash|price)\b", phrase, re.I) and (
                    names(what_is_given, before) or _IT.search(before) and not _coin(simulation, before)):
                return True
            if names(what_is_got, before) and names(what_is_given, phrase):
                return True
            if names(what_is_given, before):  # given for this, whatever a later "for" is about
                return not (_no_thing(simulation, scene, phrase) or _NEXT_ACT.search(after) or names(what_is_got, after))
    return False


def _sold_by_another(simulation: Mapping[str, Any], scene: SceneView, offer_id: str, buyer: str, text: str) -> bool:
    """Whether the thing got is sold by somebody else the line names, whom the model left out of its reading."""
    offers = _d(_d(_sections.world_model_of(simulation)).get("offers"))
    sellers = {who for who, rows in offers.items() if any(_d(row).get("offer_id") == offer_id for row in _l(rows))}
    return bool(buyer) and buyer not in sellers and any(
        _named_in(person, f" {_words(text)} ") for person in scene.of("person") if person.entity_id in sellers)


def swap(simulation: Mapping[str, Any], readings: list[IntentCandidate], text: str, scene: SceneView) -> IntentCandidate | None:
    """"I trade my rain cloak to Pell for a stim patch" is one deal, read as a sale and a purchase and asked back
    which: the purchase, with what is given for it (``rules/economy/trade.swap``). None when the line is no swap, as when
    each half is with somebody else."""
    given = next((row for row in readings if row.family == "sell" and row.target_id and not row.asks), None)
    got = next((row for row in readings if row.family == "buy" and row.target_id and not row.asks), None)
    if given is None or got is None or not _one_deal(simulation, scene, given.target_id or "", got.target_id or "", text) or (
            given.second_target_id and got.second_target_id and given.second_target_id != got.second_target_id) or (
            not got.second_target_id and _sold_by_another(simulation, scene, got.target_id or "", given.second_target_id or "", text)):
        return None
    return replace(got, second_target_id=got.second_target_id or given.second_target_id,
                   confidence=max(TRUSTED, given.confidence, got.confidence),
                   slots=got.slots.model_copy(update={"swap": given.target_id, "swap_quantity": given.slots.quantity}))


__all__ = ["as_named", "of_seller", "swap", "wanted_unsold"]
