"""What is told of sickness and healers when it is asked about (disease-and-medicine.md, sections 6 and 9). Pure.

``named`` is what anyone here may know of the sickness a line speaks of, for the one it is said to; ``sickness_told``
and ``healers_told`` answer the same asked of no one: who shows it, what is going round, who heals and where. An illness
is told as the world names it; a person's is what shows (``talk.shows``).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import illness_kits as kits, pressures, routines
from app.apps.rpg.rules.dialogue.reach import NOT_KNOWN, told
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.health import healers, outbreaks, talk
from app.apps.rpg.rules.health.effects import HERO
from app.apps.rpg.rules.health.talk import shows
from app.apps.rpg.rules.illness_kits import DAY
from app.apps.rpg.rules.word.telling import name_of
from app.apps.rpg.rules.word.travel import arrival_days
from app.apps.rpg.rules.wording import in_sentence, sentence
from app.apps.rpg.foundation.state.settlements import settlement_of

_SICKNESS = r"(?:sick(?:ness(?:es)?)?|ill(?:ness(?:es)?)?|unwell|diseases?|plagues?|epidemics?|contagions?|outbreaks?|fevers?|infections?)"
_HEALER = r"(?:healers?|doctors?|physicians?|surgeons?|medics?|nurses?|midwi(?:fe|ves)|ripperdocs?|clinics?|hospitals?|infirmary|apothecar(?:y|ies))"
_OF_SICKNESS = re.compile(
    rf"\b(?:is|are|what|which|who|any|anyone|anybody|has|have)\b.{{0,50}}\b{_SICKNESS}\b", re.IGNORECASE | re.DOTALL)
_OF_HEALERS = re.compile(
    rf"\b(?:who|where|is there|are there|any|which|what)\b.{{0,50}}\b{_HEALER}\b"
    r"|\b(?:who|where|is there|anyone|anybody)\b.{0,40}\b(?:treats?|heals?|cures?|tends?|patch(?:es)?|stitch(?:es)?|see to)\b"
    r"(?=.{0,30}\b(?:me|us|my|our|the sick|the wounded|the ill|wounds?|injur\w+|sick\w*|ill\w*|people|here)\b)"
    # "anybody here who can mend me", and not "who can mend my boots" or "mend me a coat"
    r"|\b(?:who|where|is there|anyone|anybody)\b.{0,40}\b(?:mends?|bandages?|sews? up)\b\s+"
    r"(?:(?:me|us|him|her|them)\b(?!\s+(?:an?|the|some)\b)|(?:my|our|the|these|this)?\s*(?:wounds?|cuts?|injur\w+|wounded)\b)",
    re.IGNORECASE | re.DOTALL)
_LOOKS_FOR_THE_SICK = re.compile(
    rf"\b(?:look|search|watch|scan|check)\b.{{0,40}}\b(?:for|who|if|whether)\b.{{0,25}}\b(?:who|anyone|anybody|someone|somebody|people|"
    rf"signs?|everyone)\b.{{0,30}}\b{_SICKNESS}\b", re.IGNORECASE | re.DOTALL)
_OWN = re.compile(r"\b(?:am i|do i|have i|i am|i'm|my|me)\b", re.IGNORECASE)


def _question(text: str) -> bool:
    return text.rstrip(" \"\u201d").endswith("?")


def asked_of_healers(text: str) -> bool:
    """Whether a question is of who heals, or where ("Who here can treat the sick?")."""
    return bool(_question(text) and _OF_HEALERS.search(text))


def asked_of_sickness(text: str) -> bool:
    """Whether a question is of sickness about ("Is anybody sick around here?", and a look for it: "I look around for
    anyone who looks sick"), and not of the hero's own body."""
    return bool((_question(text) and _OF_SICKNESS.search(text) or _LOOKS_FOR_THE_SICK.search(text)) and not _OWN.search(text))


def _words(text: str) -> str:
    return f" {' '.join(re.findall(r'[a-z0-9]+', text.casefold()))} "


def _bare(name: str) -> str:
    return re.sub(r"^(?:the|a|an) ", "", _words(name).strip())


def _troubles(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's open troubles that are a sickness, as they stand (its pressures of plague)."""
    from app.apps.rpg.rules.economy.events import pressures_of

    ids = {row["pressure_id"] for row in pressures_of(simulation) if row["kind"] == "plague"}
    return [row for row in pressures.planned_pressures(pressures.causal_runtime(simulation))
            if _s(row.get("pressure_id")) in ids and row.get("hidden") is not True]


def _here(simulation: Mapping[str, Any], place: str) -> str:
    return settlement_of(_d(_sections.world_model_of(simulation)), place)


def _going_round(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """The illnesses going round a settlement today, by kind, the worst first."""
    from app.apps.rpg.rules.routines import clock

    return list(dict.fromkeys(_s(row.get("kind")) for row in
                              (outbreaks.at(simulation, settlement, clock(simulation) // DAY) if settlement else ())))


def named(simulation: Mapping[str, Any], text: str, place: str) -> tuple[dict[str, str], ...]:
    """What anyone of ``place`` may know of the sickness ``text`` speaks of: an illness it names, how it shows and
    whether it is going round there; of sickness in general, what is going round and what the talk of the world is (the
    playtest: a trader of the night market had "never heard of" the Sump Rot, whose remedy the next stall sells)."""
    said, here = _words(text), _here(simulation, place)
    general = bool(re.search(rf"\b{_SICKNESS}\b", text, re.IGNORECASE))
    round_here = _going_round(simulation, here)
    troubles = {_bare(_s(row.get("name"))): _s(row.get("summary")) for row in _troubles(simulation)}
    out: list[dict[str, str]] = []
    for kind in kits.KITS:
        name = kits.label(simulation, kind)
        if f" {_bare(name)} " not in said and not (general and kind in round_here):
            continue
        about = troubles.pop(_bare(name), "")
        own = _s(_d(kits.world_illnesses(simulation).get(kind)).get("description"))
        spreads = getattr(kits.kit(simulation, kind), "spread", "") in kits.SPREADS
        out.append({key: value for key, value in {
            "sickness": name, "shows_as": kits.symptoms(simulation, kind), "is": own, "talk_of_it": about,
            "now": "it is going round here" if kind in round_here
            else "they have heard of nobody down with it here" if spreads and not about else ""}.items() if value})
    out += [{"sickness": name, "talk_of_it": about} for name, about in troubles.items()
            if about and (general or f" {name} " in said)]
    if general and not out:
        out.append({"sickness": "any", "now": "they have heard of none going round here"})
    return tuple(out[:3])


def sickness_told(simulation: Mapping[str, Any]) -> list[str]:
    """Sickness about, asked of no one: who here shows it, what goes round here, and what the city says of it."""
    here, world = routines.hero_location(simulation), _d(_sections.world_model_of(simulation))
    lines = [f"{_s(_d(_d(world.get('npcs')).get(npc)).get('name')) or 'Someone'} is {said}."
             for npc in routines.present_now(simulation)[1] if (said := shows(simulation, npc))]
    settlement = _here(simulation, here)
    round_here = _going_round(simulation, settlement)
    if round_here:
        lines.append(sentence(f"{_and([kits.label(simulation, kind) for kind in round_here])} "
                              f"{'are' if len(round_here) > 1 else 'is'} going round in {in_sentence(name_of(simulation, settlement))}."))
    talk = [f"{_s(row.get('name'))}: {_s(row.get('summary'))}" for row in _troubles(simulation) if _s(row.get("summary"))
            and _s(row.get("name")).casefold() not in {kits.label(simulation, kind).casefold() for kind in round_here}]
    if not lines:
        lines.append("Nobody here looks ill" + (", and nobody speaks of any sickness going round here."
                                                if settlement else "."))
    return lines + ([f"What people say of sickness elsewhere: {' '.join(talk)}"] if talk else [])


def healers_told(simulation: Mapping[str, Any]) -> list[str]:
    """Who heals and where, asked of no one: here, else in the settlement (anyone of it would say), else where the hero
    knows of one."""
    world = _d(_sections.world_model_of(simulation))
    people, places = _d(world.get("npcs")), _d(world.get("locations"))
    here = routines.hero_location(simulation)
    settlement = _here(simulation, here)

    def called(npc: str) -> str:
        return _s(_d(people.get(npc)).get("name")) or "someone"

    present = [npc for npc in routines.present_now(simulation)[1] if healers.is_healer(simulation, npc)]
    if present:
        return [f"{_and([called(npc) for npc in present])} {'heals' if len(present) == 1 else 'heal'}, and "
                f"{'is' if len(present) == 1 else 'are'} here."]
    found = _healers_of(simulation, settlement)
    if found:
        return [f"No healer is here. Those who heal in {in_sentence(name_of(simulation, settlement))}: {'; '.join(found[:4])}."]
    known = [f"{_s(_d(places.get(place)).get('name'))}{f' in {in_sentence(name_of(simulation, town))}' if town != place else ''}"
             for town, place in healers.known_places(simulation).items() if town != settlement and place in places and place != here]
    if known:
        return [f"No healer is here. You know of one at {_and(known[:3])}."]
    return ["No healer is here, and you know of none yet; ask someone who lives here."]


def _when(simulation: Mapping[str, Any], npc: str) -> str:
    """When a healer can be had, where it is known: a hero sent to a healer who sleeps was told of an open door."""
    row = told(simulation, npc)
    said = ["asleep now"] if row.get("now") == "asleep" else []
    if (hours := row.get("service_hours", NOT_KNOWN)) != NOT_KNOWN:
        said.append(f"at work {hours}")
    return f" ({', '.join(said)})" if said else ""


def _healers_of(simulation: Mapping[str, Any], settlement: str, but: str = "") -> list[str]:
    """The healers of a settlement and where each is now ("Brother Static, at The Undertone")."""
    world = _d(_sections.world_model_of(simulation))
    people, places = _d(world.get("npcs")), _d(world.get("locations"))
    at = routines.whereabouts(simulation, routines.clock(simulation))
    return [f"{_s(_d(people.get(npc)).get('name')) or 'someone'}, at {_s(_d(places.get(place)).get('name'))}"
            f"{_when(simulation, npc)}"
            for npc in (healers.healers_in(simulation, settlement) if settlement else []) if npc != but
            if (place := getattr(at.get(npc), "location_id", "") or _s(_d(people.get(npc)).get("location_id"))) in places]


def healers_known(simulation: Mapping[str, Any], text: str, speaker_id: str, place: str) -> tuple[dict[str, str], ...]:
    """What one of ``place`` answers when ``text`` asks who heals: themself, and the healers of their own settlement
    (the playtest: a trader knew of nobody, a healer working two lanes off). Where none heals here, those of the nearest
    settlement word comes from that has one: a mother told her bleeding daughter only that she was no healer herself."""
    if not asked_of_healers(text):
        return ()
    settlement = _here(simulation, place)
    found = _healers_of(simulation, settlement, speaker_id)
    if healers.is_healer(simulation, speaker_id):
        found.insert(0, "they themself heal")
    if found:
        return ({"who_heals_here": "; ".join(found[:4])},)
    return ({"who_heals_here": "nobody they know of in this settlement", **_nearest_healers(simulation, settlement or place)},)


def _nearest_healers(simulation: Mapping[str, Any], place: str) -> dict[str, str]:
    """Who heals in the settlement nearest ``place`` that has a healer, by open road, for what someone here says of it."""
    days = arrival_days(simulation, place, messengers=False)
    for settlement in sorted((town for town in days if town != place), key=lambda town: (days[town], town)):
        if found := _healers_of(simulation, settlement):
            return {"the_nearest_who_heal_elsewhere": f"in {in_sentence(name_of(simulation, settlement))}: "
                                                      f"{'; '.join(found[:2])}. They tell the hero of them"}
    return {}


def care_given(simulation: Mapping[str, Any], speaker_id: str) -> tuple[dict[str, str], ...]:
    """What a healer who can be asked now does for the hurt and the ill, and what they ask for each (section 6): the
    playtest's healer said that he dressed the sick for nothing, and had no price for a wound. Of a companion who is no
    healer, while the hero is ill or hurt: that they aren't one, and what they can offer."""
    from app.apps.rpg.rules.health import treat

    if speaker_id in routines.with_hero(simulation) and not healers.is_healer(simulation, speaker_id) \
            and (talk.shows(simulation, HERO) or talk.hurts(simulation, HERO)):
        return ({"the_care_they_give": "none: they are no healer. Asked to look after the hero they say so, never that they "
                                       "treated them or will, and offer to stand guard while a healer is found"},)
    if speaker_id in routines.with_hero(simulation) or treat.may_ask(simulation, speaker_id):
        return ()
    asked = {"look someone over": treat.EXAMINE, "dress a wound": treat.DRESS, "set a broken limb": treat.SET,
             "nurse the sick": treat.NURSE, "give a remedy, the look with it": treat.DOSE}
    return ({"the_care_they_give": "; ".join(f"{done}, {coins(treat.fee(simulation, speaker_id, what), simulation)}"
                                             for done, what in asked.items()) + "; never for nothing"},)


def _and(parts: list[str]) -> str:
    return ", ".join(parts[:-1]) + f" and {parts[-1]}" if len(parts) > 1 else "".join(parts)


__all__ = ["asked_of_healers", "asked_of_sickness", "care_given", "healers_known", "healers_told", "named", "sickness_told"]
