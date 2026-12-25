"""What somebody close to a hero in need offers of themselves (docs/rpg/improvements-after-vesper-9.md, 3): said to the
writer as a fact of the conversation, and read back from the hero's own words. ``rules/family/help.py`` decides what is
given. Pure."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.dialogue.small_talk import TIES
from app.apps.rpg.rules.economy import thrift
from app.apps.rpg.rules.family import help as H
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.foundation.state.place_condition import place_name

# The line is taken from the model only where it says plainly that the hero asks food or a bed for themself of whoever
# hears it. Food given, carried, talked of or threatened for, and food for somebody else, stay the model's to read.
_FOOD = (r"(?:food|(?:hot |square |decent )?meal|(?:something|anything) (?:hot |warm |small )?to eat|bite(?: to eat)?|supper|dinner|"
         r"breakfast|lunch|bread|scraps?)")
_SOME = r"(?:(?:some|a|any|a little|a bit of|a bite of|a piece of|a crust of|a bowl of|a share of|more|of)\s+)*"
_ME = r"(?:me|us)"
_YOU = r"(?:you|her|him|them)"
_DONE = (  # nothing follows but who, when and please: "the food shipment" and "food for the beggar" are other lines
    r"(?=\s*(?:$|[.!?;:\u2014-]|,(?!\s*(?!please)[\w'\u2019-]+(?:\s+[\w'\u2019-]+){0,2}\s*(?:,|\band\b))|"  # "food, medicine and blankets"
    rf"(?:please|now|today|tonight|here|first|to spare|(?:left|and (?:a |some |something |somewhere )*(?:bed|drink|water|sleep|rest|to sleep|to drink))|"
    rf"(?:that )?(?:i|we) (?:can|could) (?:eat|have)|for (?:{_ME}|myself|ourselves|tonight|today|now|the night)|"
    rf"(?:with|from) {_YOU}(?!\s+(?!(?:please|now|today|tonight|here|first|and|if|when|at)\b)\w)|if you)\b))")  # not "with her son"
_MAY = (r"(?:(?:can|could|may|might) (?:i|we)|(?:do|would) you mind if (?:i|we)|do you think (?:i|we) (?:can|could|may|might)) "
        r"(?:please |possibly |maybe )?")
_WOULD = r"(?:can|could|would|will) you (?:please |possibly |maybe )?"
_START = r"(?:^|[,;:\u2014-]\s*|\bplease,? |\band |\bthen )"
_WANT = r"(?:(?: really| do)? need|(?:'d|\u2019d| would) (?:really )?(?:like|love))"
_ASK = r"\b(?:ask|beg)(?: (?!for\b|if\b|to\b|not\b)[\w'\u2019-]+){0,3} "
_HAVE = r"\b(?:do you have|have you(?: got)?|is there) "
_MEAL = re.compile("|".join((
    rf"{_START}(?:{_WOULD})?feed {_ME}{_DONE}",
    rf"(?:{_START}|{_WOULD})(?:spare|share|give|offer|make|cook|fix|get) {_ME} {_SOME}{_FOOD}{_DONE}",
    rf"(?:{_START}|{_WOULD})share (?:your |{_SOME}){_FOOD} with {_ME}{_DONE}",
    rf"{_WOULD}(?:spare|share) {_SOME}{_FOOD}{_DONE}",
    rf"{_MAY}(?:have|get|eat|beg|trouble you for) (?:your |{_SOME}){_FOOD}{_DONE}",
    rf"{_MAY}share your {_FOOD}(?!\s+with\b){_DONE}",
    rf"{_MAY}join {_YOU} for {_SOME}{_FOOD}{_DONE}",
    rf"{_MAY}eat (?:here|with {_YOU}){_DONE}",
    rf"{_HAVE}(?:(?:some|any|a little|a bit of|a bite of) )*(?:food|a meal|(?:something|anything) (?:hot |warm )?to eat|a bite(?: to eat)?|"
    rf"bread|scraps|(?:something|anything) (?:i|we) (?:can|could) (?:eat|have)){_DONE}",
    rf"{_START}(?:i|we){_WANT} {_SOME}(?:food|meal|(?:something|anything) to eat){_DONE}",
    rf"{_ASK}for {_SOME}{_FOOD}{_DONE}",
    rf"{_ASK}(?:to|if (?:she|he|they)(?: can| could| will| would)?) (?:feed {_ME}|(?:spare|share|give) (?:{_ME} )?{_SOME}{_FOOD}){_DONE}",
    rf"{_ASK}if (?:i|we) (?:can|could|may|might) (?:have|get|eat|share) {_SOME}{_FOOD}{_DONE}",
    rf"{_ASK}if (?:there is|there's|(?:she|he|they) (?:has|have)) (?:{_SOME}{_FOOD}|(?:something|anything) (?:i|we) (?:can|could) eat){_DONE}",
    rf"{_START}(?:i|we)(?: will|'ll|\u2019ll| sit down and| gladly)? (?:eat|have (?:supper|dinner|breakfast|lunch|a meal)) with "
    rf"(?:{_YOU}\b|my (?:mother|father|parents?|family|sister|brother|wife|husband|aunt|uncle|friend)\b|(?-i:[A-Z]))",
    rf"{_START}(?:i|we)(?: gladly| gratefully)? accept (?:the|her|his|their|your) (?:offer of )?{_FOOD}{_DONE}",
    rf"{_START}(?:i|we)(?: gladly| gratefully)? take (?:her|his|their|your) offer of {_FOOD}{_DONE}",
    rf"{_START}(?:i|we)(?: gladly| gratefully)? eat (?:(?:her|his|your) (?:food|meal)|(?:the|her|his|their|your) (?:meal|supper|"
    rf"dinner|breakfast|lunch)){_DONE}",
)), re.IGNORECASE)
_NIGHT = r"(?:(?:for )?(?:the|a|one) night|(?:for )?tonight|overnight|till morning|until morning)"
_HERE = (r"(?:here|with you(?= tonight| for the night| here)|at your (?:place|home|house)|at yours|under your roof|on your floor|"
         r"(?:by|beside|near) (?:your|the) (?:fire|hearth)|on (?:your|the) (?:couch|sofa|floor|hearthrug)|"
         r"in your (?:spare |guest |back |old )?(?:room|house|home|attic|loft|barn|kitchen))")
_A_BED = r"(?:(?:a|an|the|any|some|your|another) )?(?:spare |extra |free |empty )*(?:bed|cot|(?:place|somewhere|room) to sleep|place to stay)"
_SLEEP = r"(?:sleep|bed down|lie down|crash)"
_STAY = r"(?:stay|spend)"
_LODGED = rf"(?:{_SLEEP}(?: {_HERE}| {_NIGHT})+|{_STAY}(?: {_HERE})*(?: {_NIGHT})(?: {_HERE})*)"
_BED = re.compile("|".join((
    rf"{_MAY}{_LODGED}{_DONE}",
    rf"{_MAY}(?:have|get|take|use|borrow|trouble you for) {_A_BED}(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_WOULD}(?:put {_ME} up|let {_ME} {_LODGED}|take {_ME} in {_NIGHT}|(?:give|spare|lend|offer|find) (?:{_ME} )?{_A_BED})"
    rf"(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_HAVE}{_A_BED}(?: free)?(?: {_HERE}| {_NIGHT})*(?: for {_ME})?{_DONE}",
    rf"{_START}(?:i|we){_WANT} (?:{_A_BED}|somewhere to (?:stay|spend) {_NIGHT})(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_ASK}for {_A_BED}(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_ASK}(?:to|if (?:i|we) (?:can|could|may|might)) {_LODGED}{_DONE}",
    rf"{_ASK}(?:to|if (?:she|he|they)(?: can| could| will| would)?) (?:put {_ME} up|let {_ME} {_LODGED})(?: {_HERE}| {_NIGHT})*{_DONE}",
)), re.IGNORECASE)
_NOT_THIS = re.compile(r"\b(?:buy|pay|price|cost|sell|charge|how much|order|menu|where|hire|rent|sleep with you(?! tonight| here)|"
                       r"(?:her|his|their) bed|or (?:i|we|else|you)(?:'ll|\u2019ll)?)\b", re.IGNORECASE)
_NO_COIN = re.compile(r"\b(?:can(?:'|\u2019)?t|cannot|can not|couldn(?:'|\u2019)?t|unable to|(?:no|any) (?:coin|money) to|nothing to) (?:pay|buy)\b",
                      re.IGNORECASE)
# "Can't you spare some bread?" and "Could you not" ask as "Can you" does; "I have no coin and need food" as "I need food".
_CANT_YOU = re.compile(r"\b(can|could|would|will|wo|do)(?:n?['\u2019]t you| you not)\b", re.IGNORECASE)
_AND_NEED = re.compile(r"^(i|we)(?: have (?:no|not a) \w+|(?:['\u2019]m| am|['\u2019]re| are) \w+) and (?=(?:really )?need\b)", re.IGNORECASE)
_NOT = re.compile(r"\b(?:not|never|no|nor|cannot|without|refuse|\w+n['\u2019]t|(?:dont|wont|cant|didnt))\b", re.IGNORECASE)
# Where the words before a request end and belong to it no more: "I have no coin, could I have some food?"
_CLAUSE = re.compile(r"[,;:\u2014]|\b(?:but|so|because)\b|\band (?=(?:i|we|can|could|may|would|need)\b)", re.IGNORECASE)
# Asking is told as the hero's own, done now: "I ask her for food", "I sit down and ask", "Ask Bryn for a bed". "Should I
# ask", "Did you ask" and "the children ask" are none.
_ASKS_NOW = re.compile(
    r"(?:^|\b(?:i|we)(?:'ll|\u2019ll|'d like to|\u2019d like to| would like to| will| want to| have to| must| come to| came to| just| "
    r"humbly| quietly| politely| then| go and| must)*|(?:^|[,;] ?)(?:please|then)?|\b(?:can|could|may|might) (?:i|we)(?: please)?|"
    r"^(?:i|we)\b.*\b(?:and|then))\s*$", re.IGNORECASE)
_NOT_YET = re.compile(r"\b(?:should|shall|did|do|does|must|why|when|whether|if|unless|before|after) (?:i|we)\s*$", re.IGNORECASE)
_LATER = re.compile(r"\b(?:tomorrow|later|some ?(?:day|time)|(?:next|last|one) (?:\w+day|day|night|week|month|time|morning|evening)|yesterday|"
                    r"(?:i|we)\b[^,:]*\b(?:asked|said|told|wondered|begged)\b[^,:]*[,:]?\s*$)", re.IGNORECASE)  # asked for another day, or told of one
_OTHERS_NEED = re.compile(r"^\W*(?!(?:i|we)\b)(?:the|they|these|those|our|his|her|their|people|everyone)\b.*\s*$", re.IGNORECASE)
_OF_THAT = re.compile(r"^\s*(?:here |now |today |tonight )?(?:that|which|who|whom)\b(?! (?:i|we) (?:can|could)\b)", re.IGNORECASE)
_LOOKED = re.compile(r"\b(?:look|search|open|check|rummage|peer)(?:s|ing)?\b", re.IGNORECASE)


def _is_asked(said: str, found: re.Match[str], earlier: str) -> bool:
    """Whether what fits is a request made now: no refusal, no asking of anybody else's, no word of a cupboard."""
    before, words = said[:found.start()], found.group()
    own = re.match(r"[,;:\u2014-]|and\b|then\b", words, re.IGNORECASE)  # it begins a clause of its own
    if re.search(r"\b(?:why|when|how)\s*$", before, re.IGNORECASE) or _NOT.search(words) or _NOT.search("" if own else _CLAUSE.split(before)[-1]):
        return False
    if re.match(r"(?:ask|beg)\b", words, re.IGNORECASE) and (_NOT_YET.search(before) or not _ASKS_NOW.search(before)):
        return False
    if _LATER.search(before) or _OF_THAT.search(said[found.end():]) or re.match(r"and (?:i|we)\b.*\bneed\b", words, re.IGNORECASE) \
            and _OTHERS_NEED.search(before):
        return False
    return not (words.casefold().startswith("is there") and _LOOKED.search(f"{earlier} {before}"))


def _asks(pattern: re.Pattern[str], text: str) -> bool:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return any(_is_asked(said, found, " ".join(sentences[:at])) for at, said in enumerate(sentences) for found in pattern.finditer(said))


def asked_for(text: str) -> str:
    """The help a line asks for ("meal" or "bed"), "" for any other line. A plain word of being hungry is talk."""
    line = " ".join(text.split()).strip("\"\u201c\u201d ")
    if _NOT_THIS.search(_NO_COIN.sub(" ", line)):
        return ""
    line = _CANT_YOU.sub(lambda found: f"{'will' if found[1].casefold() == 'wo' else found[1]} you", _AND_NEED.sub(r"\1 ", line))
    return H.BED if _asks(_BED, line) else H.MEAL if _asks(_MEAL, line) else ""


# Whom the line says it asks, or eats with: "I ask the innkeeper for", "dinner with Pell", "Mother, could I".
_ASKED = re.compile(r"\b(?:ask|beg) ((?:(?!for\b|if\b|to\b|not\b)[\w'\u2019-]+ ){1,3})(?:for|if|to)\b|"
                    r"\b(?:eat|food|meal|bite|supper|dinner|breakfast|lunch) with ((?:my )?[\w'\u2019-]+)", re.IGNORECASE)
_CALLED = re.compile(r"(?:^|, ?)(?:dear )?(?:my )?(\w+)(?=,|[.?!]*$)", re.IGNORECASE)
_TRADES = frozenset("innkeeper barkeep barkeeper bartender barman barmaid landlord landlady publican waiter waitress cook baker butcher "
                    "shopkeeper shopkeep merchant trader vendor keeper".split())
_NOBODY = frozenset("you her him them me us again once more nicely please kindly just my the dear friend friends family folks host".split())


def whom(text: str) -> tuple[str, str]:
    """Who a request is put to in its own words: a tie of kin ("I ask my mother", "Mother, ..."), and else the name or
    the trade said ("Tom", "innkeeper"); ("", "") when it says neither."""
    line = " ".join(text.split()).strip("\"\u201c\u201d ")
    said = " ".join(" ".join(filter(None, found.groups())) for found in _ASKED.finditer(line)).casefold()
    words = [word for word in said.split() if word not in _NOBODY and not word.endswith("ly")]
    if words:  # "I'll have dinner with Oskar tonight, mother" is with Oskar
        return next(((TIES[word], "") for word in words if word in TIES), ("", " ".join(words)))
    calls = [found[1].casefold() for found in _CALLED.finditer(line)]
    return next(((TIES[word], "") for word in calls if word in TIES), ("", next((word for word in calls if word in _TRADES), "")))


def meal_now(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether somebody feeds the hero now without being asked."""
    return H.close_to(simulation, npc_id) and thrift.short_of_food(simulation) \
        and not H.sells_it(simulation, npc_id, H.MEAL) and not H.meal_refused(simulation, npc_id)


def bed_now(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether somebody offers the hero a bed now without being asked: in the dark hours, to one who can't pay for one."""
    return H.close_to(simulation, npc_id) and H.dark(clock(simulation)) and thrift.short_of_bed(simulation) \
        and not H.sells_it(simulation, npc_id, H.BED) and not H.bed_refused(simulation, npc_id)


def told(simulation: Mapping[str, Any], npc_id: str, text: str) -> tuple[dict[str, str], ...]:
    """The facts a person's line rests on, of food and a bed: what they offer, that their household has given today, or,
    from anybody who hears of it, where the cheapest food is."""
    if not H.close_to(simulation, npc_id):
        return thrift.heard_in_want(simulation, text)
    offers = []
    if meal_now(simulation, npc_id):
        offers.append("a day's plain food, to eat here and now, for nothing")
    if bed_now(simulation, npc_id):
        offers.append(f"a bed for tonight at {place_name(simulation, H.home_of(simulation, npc_id))}, for nothing")
    if offers:
        return ({"help_they_offer": f"the hero is in need and can't pay: they offer them {', and '.join(offers)}, and say so "
                                    "themselves. Nothing has been eaten or slept in yet: the hero has still to accept"},)
    if thrift.hungry(simulation) and (by := H.given_by(simulation, npc_id, H.MEAL, K.today(simulation))):
        who = "they" if by == npc_id else "somebody of their household"
        return ({"help_given_today": f"{who} fed the hero today already, and there is no more to give before tomorrow"},
                *thrift.heard_in_want(simulation, text))
    return thrift.heard_in_want(simulation, text)


__all__ = ["asked_for", "bed_now", "meal_now", "told", "whom"]
