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

_FOOD = r"(?:food|meals?|(?:something|anything) to eat|bites?|supper|dinner|breakfast|lunch|bread|scraps?)"
_MEAL = re.compile(
    rf"\bfeed me\b|\b(?:spare|share|give) (?:me |us )?(?:some |a |any |a bit of |your )*{_FOOD}\b|"
    rf"\b(?:ask|beg)\b[^.?!]*\bfor (?:some |a |any |a bit of )*{_FOOD}\b|"
    rf"\b(?:can|could|may|might) (?:i|we|you)\b[^.?!]*\b{_FOOD}\b|"
    rf"\b(?:do|have|has|is) (?:you|there)\b[^.?!]*\b{_FOOD}\b|"
    r"\b(?:i|we)(?: will|'ll)? (?:eat|have (?:supper|dinner|breakfast|lunch)) with (?:you|her|him|them|my|[A-Z])|"
    r"\b(?:accept|take|eat) (?:the|her|his|their|your) (?:offer of )?(?:food|meal|supper|dinner|breakfast|lunch)\b(?! (?:from|off)\b)",
    re.IGNORECASE)
_NIGHT = r"(?:here|tonight|the night|for the night|at your (?:place|home|house)|at yours|under your roof|with you tonight)"
_BED = re.compile(
    rf"\b(?:can|could|may|might) (?:i|we) (?:sleep|stay|spend|bed down|lie down|crash)\b[^.?!]*\b{_NIGHT}\b|"
    r"\b(?:ask|beg)\b[^.?!]*\b(?:for (?:a|the) (?:spare )?bed|to (?:sleep|stay)[^.?!]*\bnight|for a place to sleep)\b|"
    r"\b(?:do you have|have you|is there|can you give me|could you give me|can you spare|could you spare)\b[^.?!]*\b(?:bed|place to sleep)\b",
    re.IGNORECASE)
_NOT_THIS = re.compile(r"\b(?:buy|pay|price|cost|sell|charge|how much|order|menu|where|hire|rent|sleep with you(?! tonight| here)|"
                       r"(?:your|her|his|their) bed)\b", re.IGNORECASE)


def asked_for(text: str) -> str:
    """The help a line asks for ("meal" or "bed"), "" for any other line. A plain word of being hungry is talk."""
    if _NOT_THIS.search(text):
        return ""
    return H.BED if _BED.search(text) else H.MEAL if _MEAL.search(text) else ""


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
