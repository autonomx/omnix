"""What somebody close to a hero in need offers of themselves (docs/rpg/improvements-after-vesper-9.md, 3): said to the
writer as a fact of the conversation, and read back from the hero's own words. ``rules/family/help.py`` decides what is
given. Pure."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.economy import thrift
from app.apps.rpg.rules.family import help as H
from app.apps.rpg.rules.routines import clock

# The line is taken from the model only where it says plainly that the hero asks food or a bed for themself of whoever
# hears it. Food given, carried, talked of or threatened for, and food for somebody else, stay the model's to read.
_FOOD = (r"(?:food|(?:hot |square |decent )?meal|(?:something|anything) (?:hot |warm |small )?to eat|bite(?: to eat)?|supper|dinner|"
         r"breakfast|lunch|bread|scraps?)")
_SOME = r"(?:(?:some|a|any|a little|a bit of|a bite of|a piece of|a crust of|a bowl of|a share of|more|of)\s+)*"
_ME = r"(?:me|us)"
_YOU = r"(?:you|her|him|them)"
_DONE = (  # nothing follows but who, when and please: "the food shipment" and "food for the beggar" are other lines
    rf"(?=\s*(?:$|[.,!?;:\u2014-]|(?:please|now|today|tonight|here|first|for (?:{_ME}|myself|ourselves|tonight|today|now|the night)|"
    rf"with {_YOU}|from {_YOU}|if you)\b))")
_MAY = r"(?:can|could|may|might) (?:i|we) (?:please |possibly |maybe )?"
_WOULD = r"(?:can|could|would|will) you (?:please |possibly |maybe )?"
_START = r"(?:^|[,;:\u2014-]\s*|\bplease,? |\band |\bthen )"
_ASK = r"\b(?:ask|beg)(?: (?!for\b|if\b|to\b)[\w'\u2019-]+){0,3} "
_HAVE = r"\b(?:do you have|have you(?: got)?|is there) "
_MEAL = re.compile("|".join((
    rf"{_START}(?:{_WOULD})?feed {_ME}{_DONE}",
    rf"(?:{_START}|{_WOULD})(?:spare|share|give|offer|make|fix|get) {_ME} {_SOME}{_FOOD}{_DONE}",
    rf"(?:{_START}|{_WOULD})share (?:your |{_SOME}){_FOOD} with {_ME}{_DONE}",
    rf"{_WOULD}(?:spare|share) {_SOME}{_FOOD}{_DONE}",
    rf"{_MAY}(?:have|get|eat|share|beg|trouble you for) (?:your |{_SOME}){_FOOD}{_DONE}",
    rf"{_MAY}eat (?:here|with {_YOU}){_DONE}",
    rf"{_HAVE}(?:(?:some|any|a little|a bit of|a bite of) )*(?:food|a meal|(?:something|anything) (?:hot |warm )?to eat|a bite(?: to eat)?|"
    rf"bread|scraps){_DONE}",
    rf"{_START}(?:i|we)(?: really| do)? need {_SOME}(?:food|meal|(?:something|anything) to eat){_DONE}",
    rf"{_ASK}for {_SOME}{_FOOD}{_DONE}",
    rf"{_ASK}(?:to|if (?:she|he|they)(?: can| could| will| would)?) (?:feed {_ME}|(?:spare|share|give) (?:{_ME} )?{_SOME}{_FOOD}){_DONE}",
    rf"{_ASK}if (?:i|we) (?:can|could|may|might) (?:have|get|eat|share) {_SOME}{_FOOD}{_DONE}",
    rf"{_START}(?:i|we)(?: will|'ll|\u2019ll| sit down and| gladly)? (?:eat|have (?:supper|dinner|breakfast|lunch|a meal)) with "
    rf"(?:{_YOU}\b|my (?:mother|father|parents?|family|sister|brother|wife|husband|aunt|uncle|friend)\b|(?-i:[A-Z]))",
    rf"{_START}(?:i|we)(?: gladly| gratefully)? (?:accept|take) (?:the|her|his|their|your) (?:offer of )?(?:food|meal|supper|dinner|"
    rf"breakfast|lunch){_DONE}",
    rf"{_START}(?:i|we)(?: gladly| gratefully)? eat (?:(?:her|his|their|your) (?:food|meal)|(?:the|her|his|their|your) (?:meal|supper|"
    rf"dinner|breakfast|lunch)){_DONE}",
)), re.IGNORECASE)
_NIGHT = r"(?:(?:for )?(?:the|a|one) night|(?:for )?tonight|overnight|till morning|until morning)"
_HERE = (r"(?:here|with you(?= tonight| for the night| here)|at your (?:place|home|house)|at yours|under your roof|on your floor|"
         r"by your (?:fire|hearth))")
_A_BED = r"(?:(?:a|an|the|any|some|your|another) )?(?:spare |extra |free |empty )*(?:bed|cot|(?:place|somewhere|room) to sleep)"
_SLEEP = r"(?:sleep|bed down|lie down|crash)"
_STAY = r"(?:stay|spend)"
_LODGED = rf"(?:{_SLEEP}(?: {_HERE}| {_NIGHT})+|{_STAY}(?: {_HERE})*(?: {_NIGHT})(?: {_HERE})*)"
_BED = re.compile("|".join((
    rf"{_MAY}{_LODGED}{_DONE}",
    rf"{_MAY}(?:have|get|take|use|borrow|trouble you for) {_A_BED}(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_WOULD}(?:put {_ME} up|let {_ME} {_LODGED}|take {_ME} in {_NIGHT}|(?:give|spare|lend|offer|find) (?:{_ME} )?{_A_BED})"
    rf"(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_HAVE}{_A_BED}(?: {_HERE}| {_NIGHT})*(?: for {_ME})?{_DONE}",
    rf"{_START}(?:i|we)(?: really| do)? need (?:{_A_BED}|somewhere to (?:stay|spend) {_NIGHT})(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_ASK}for {_A_BED}(?: {_HERE}| {_NIGHT})*{_DONE}",
    rf"{_ASK}(?:to|if (?:i|we) (?:can|could|may|might)) {_LODGED}{_DONE}",
    rf"{_ASK}(?:to|if (?:she|he|they)(?: can| could| will| would)?) (?:put {_ME} up|let {_ME} {_LODGED})(?: {_HERE}| {_NIGHT})*{_DONE}",
)), re.IGNORECASE)
_NOT_THIS = re.compile(r"\b(?:buy|pay|price|cost|sell|charge|how much|order|menu|where|hire|rent|sleep with you(?! tonight| here)|"
                       r"(?:her|his|their) bed|or (?:i|we|else|you)(?:'ll|\u2019ll)?)\b", re.IGNORECASE)
_NOT = re.compile(r"\b(?:don'?t|don\u2019t|do not|never|not)(?: \w+)? ?$", re.IGNORECASE)


def _asks(pattern: re.Pattern[str], text: str) -> bool:
    return any(not _NOT.search(said[:found.start()]) for said in re.split(r"(?<=[.!?])\s+", text) for found in pattern.finditer(said))


def asked_for(text: str) -> str:
    """The help a line asks for ("meal" or "bed"), "" for any other line. A plain word of being hungry is talk."""
    line = " ".join(text.split()).strip("\"\u201c\u201d ")
    if _NOT_THIS.search(line):
        return ""
    return H.BED if _asks(_BED, line) else H.MEAL if _asks(_MEAL, line) else ""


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
    from app.apps.rpg.rules.places.condition import place_name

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


__all__ = ["asked_for", "bed_now", "meal_now", "told"]
