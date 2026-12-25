"""The one maker of word (news-and-reputation.md, sections 3, 4, 6 and 10). Pure.

Every word is made here, whoever calls it: a word is one thing that happened and is talked about, fixed when made
and never changed; each occasion it is told is a transmission with its arrivals stored (``travel.transmission``).
The world's sources call ``told`` where they called ``rumours.spread``; the hero's deeds are made by ``deeds``;
crime's discovery adds ``found``; the hero's tales are ``tales``'. A source's word is heard in the step that makes
it when the hero is at one of its places (``hear``). ``DEATH_CHANGES`` are the changes that set a person dead.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    CompanionDied,
    FactLearned,
    LieExposed,
    PersonDied,
    PersonFinished,
    StateChange,
    WordHeard,
    WordMade,
    WordTransmitted,
)
from app.apps.rpg.rules.intrigue import fame as F
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.foundation.state.reads import clock as minute_of
from app.apps.rpg.foundation.state.settlements import settlement_of

# The changes that set a person dead (section 3): family reads the same set when it is built; a rule that adds a way
# to die adds its change here.
DEATH_CHANGES: tuple[type, ...] = (PersonFinished, CompanionDied, PersonDied)
# How notable each act is (section 3), and the traits it gives (section 7).
BASE_WEIGHT = {"killed": 3, "finished": 3, "spared": 2, "attacked": 1, "defeated": 2, "robbed": 1, "offence": 1,
               "gave": 1, "helped": 2, "kept_word": 1, "broke_word": 2, "lied": 2, "died": 1, "took_office": 3,
               "lost_office": 3, "battle": 3, "siege": 3, "liberated": 3, "occupied": 4, "fought": 3, "told": 1,
               "profaned": 2, "renounced": 1, "healed": 2, "outbreak": 3, "disaster": 3, "brought_sickness": 2, "rescued": 2,
               "repaired": 1, "built": 1, "gave_to_town": 2, "burned": 3, "mastered": 3,
               "won_contest": 1, "cheated": 1}
TRAITS = {"killed": ("deadly",), "finished": ("deadly", "cruel"), "spared": ("merciful",), "rescued": ("brave",), "attacked": ("cruel",),
          "defeated": ("brave",), "robbed": ("outlaw",), "offence": ("outlaw",), "gave": ("generous",),
          "helped": ("helpful",), "kept_word": ("trustworthy",), "broke_word": ("oathbreaker",), "lied": ("liar",),
          "fought": ("brave",), "profaned": ("profane",), "healed": ("merciful",), "repaired": ("helpful",),
          "built": (), "gave_to_town": ("generous",), "burned": ("outlaw", "cruel"), "won_contest": (), "cheated": ("liar",)}
HERO_ACTS = frozenset(TRAITS)  # the hero's kind of deeds: a claim or a tale names one of these
LETHAL = frozenset({"killed", "finished"})
CROWD = 5  # onlookers for the crowd's +1 (section 4)


def day_of(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import MINUTES_PER_DAY, clock

    return clock(simulation) // MINUTES_PER_DAY


def exists(simulation: Mapping[str, Any], word_id: str, pending: Sequence[StateChange] = ()) -> bool:
    return bool(S.word(simulation, word_id)) or any(
        isinstance(change, WordMade) and _s(change.word.get("id")) == word_id for change in pending)


def notable(simulation: Mapping[str, Any], subject: str) -> bool:
    """A notable subject (section 4): an officeholder, a broker's keeper, a creature boss, a world person with a
    title, a person marked ``notable``."""
    world = T.world_of(simulation)
    person = _d(_d(world.get("npcs")).get(subject))
    if person:
        if person.get("notable") is True or _s(person.get("title")):
            return True
        from app.apps.rpg.foundation.state import politics_book as P

        for row in P.polities(simulation).values():
            if any(_s(_d(office).get("holder")) == subject for office in _d(_d(row).get("offices")).values()):
                return True
        return any(subject in {_s(item) for item in _l(_d(broker).get("keeper_ids"))}
                   for broker in _l(world.get("brokers")))
    return master(simulation, subject) or creature_rank(simulation, subject) in BOSS_RANKS


BOSS_RANKS = frozenset({"boss", "champion"})  # the ranks that make a creature notable (``rules/ranks.py``)


def creature_rank(simulation: Mapping[str, Any], kind: str) -> str:
    """A creature kind's rank, as the bestiary or the campaign's creatures hold it."""
    noted = _d(_d(_d(_sections.ecology_of(simulation)).get("bestiary")).get(kind))
    creature = _d(_d(_d(simulation.get("campaign_mechanics")).get("creatures")).get(kind))
    return _s(noted.get("rank")) or _s(creature.get("rank"))


def master(simulation: Mapping[str, Any], subject: str) -> bool:
    """A region's master (``ecology.master_region``)."""
    from app.apps.rpg.rules.ecology import master_region

    return bool(subject) and bool(master_region(simulation, subject))


def beaten_count(simulation: Mapping[str, Any], kind: str) -> int:
    """How many of a creature kind the hero has beaten (the bestiary's count; creature kinds only)."""
    value = _d(_d(_d(_sections.ecology_of(simulation)).get("bestiary")).get(kind)).get("beaten")
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def base_weight(simulation: Mapping[str, Any], act: str, subjects: Sequence[str]) -> int:
    """The act's weight; a fight's from its most notable foe (a region master 4, a creature boss 3)."""
    weight = BASE_WEIGHT.get(act, 1)
    if act == "defeated":
        if any(master(simulation, subject) for subject in subjects):
            return 4
        if any(notable(simulation, subject) and not _d(_d(T.world_of(simulation).get("npcs")).get(subject))
               for subject in subjects):
            return 3
    return weight


def release_weight(simulation: Mapping[str, Any], act: str, subjects: Sequence[str], *, onlookers: int,
                   witnesses: int, counted: bool = True) -> int:
    """A release's weight (section 4): the act's base, +1 for a notable subject (never twice, nor where the base
    counts it), +1 for five or more onlookers, -1 when only one person saw it; 1 to 5."""
    weight = base_weight(simulation, act, subjects)
    counts_it = act == "defeated" and weight > BASE_WEIGHT["defeated"]
    if not counts_it and any(notable(simulation, subject) for subject in subjects):
        weight += 1
    if counted and onlookers >= CROWD:
        weight += 1
    elif counted and witnesses == 1:
        weight -= 1
    return max(1, min(5, weight))


def word_row(*, word_id: str, act: str, day: int, minute: int, source: str, actor: str = "",
             subjects: Iterable[str] = (), place: str = "", settlement: str = "", base_weight: int = 1,
             witnesses: Iterable[str] = (), described: str = "", true: bool = True, contradicts: str = "",
             home: str = "", text: str = "", text_id: str = "", facts: Iterable[Mapping[str, Any]] = (),
             told_at: Iterable[str] = (), incident: str = "",
             place_told: Mapping[str, str] | None = None) -> dict[str, Any]:
    """A word's record, every field present (section 3); ``incident``: the law's case an offence's word belongs to,
    for its ``identified`` transmission. ``place_told``, only on a word that tells of a building: the place and what
    became of it (building-and-places.md, 3.5)."""
    return {"id": word_id, "act": act, "actor": actor, "subjects": sorted(dict.fromkeys(s for s in subjects if s)),
            "place": place, "settlement": settlement, "day": day, "minute": minute, "base_weight": base_weight,
            "witnesses": sorted(dict.fromkeys(w for w in witnesses if w)), "described": described, "true": true,
            "contradicts": contradicts, "home": home, "source": source, "text": text[:600], "text_id": text_id,
            "facts": [dict(fact) for fact in facts], "told_at": list(dict.fromkeys(p for p in told_at if p)),
            "incident": incident, "transmissions": [], **({"place_told": dict(place_told)} if place_told else {})}


def hero_known_at(simulation: Mapping[str, Any], settlement: str, day: int) -> bool:
    from app.apps.rpg.rules.word.reputation import level

    return level(simulation, settlement, day) in {"known", "famous"}


def doer_known_at(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str, day: int) -> bool:
    """Whether whoever ``settlement`` says did ``row`` is known there: the hero, or a guise of theirs taken for
    somebody else (stealth-and-intrigue.md, 9). Nobody else has a fame."""
    from app.apps.rpg.rules.word.reputation import reputation

    if not S.about_hero(row):
        return False
    whose = F.seen_from(F.guise_of(row)) if F.hers_since(simulation, row, settlement, day) is None else None
    return reputation(simulation, settlement, day, whose)["level"] in {"known", "famous"}


def releases(simulation: Mapping[str, Any], row: Mapping[str, Any], origins: Iterable[str], *, day: int,
             weight: int, named: bool, minute: int | None = None, kind: str = "release", start_band: str = "here",
             teller: str = "world", always: bool = False) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """A word's first transmissions from ``origins`` (places or settlements): one per settlement, the earliest; a place
    in none starts at the nearest settlement by open path, due on the days its people would take to get there (at least
    1). A deed's word goes there only within its weight's reach (section 3); a source's (``always``) always does.
    Returns (transmissions now, ``due`` rows for later)."""
    world = T.world_of(simulation)
    now: dict[str, dict[str, Any]] = {}
    later: dict[str, int] = {}
    known = set(T.settlements(world))
    for origin in dict.fromkeys(_s(place) for place in origins if _s(place)):
        settlement = origin if origin in known else settlement_of(world, origin)  # a district's id is its own
        if settlement:
            if settlement not in now:
                now[settlement] = T.transmission(simulation, kind=kind, origin=settlement, day=day, weight=weight,
                                                 named=named, start_band=start_band, teller=teller, minute=minute)
            continue
        nearest, days = T.nearest_settlement(simulation, origin, minute)
        if nearest and (always or days <= T.reach_of(weight)) and nearest not in now:
            later[nearest] = min(later.get(nearest, day + days), day + max(1, days))
    due = [{"settlement": settlement, "day": when, "weight": weight, "named": named, "kind": kind,
            "start_band": start_band, "teller": teller} for settlement, when in sorted(later.items()) if settlement not in now]
    return [now[key] for key in sorted(now)], due


def made(row: Mapping[str, Any], sent: Sequence[Mapping[str, Any]] = (), *, held: Mapping[str, Any] | None = None,
         due: Sequence[Mapping[str, Any]] = ()) -> WordMade:
    return WordMade(word={**row, "transmissions": [dict(item) for item in sent]}, held=dict(held or {}),
                    due=[dict(item) for item in due])


def hear(simulation: Mapping[str, Any], row: Mapping[str, Any], *, settlement: str, day: int, how: str,
         heard: Mapping[str, Mapping[str, Any]] | None = None, telling: Mapping[str, Any] | None = None
         ) -> tuple[list[StateChange], str]:
    """The hero hears ``row`` at ``settlement``: a ``WordHeard`` when this telling is better than the best they have
    heard (in band, or naming the actor where theirs didn't), with the facts its band carries made known; and its
    words. ``heard``: the bests already decided this step (a word told twice in one step is heard once).
    ``telling``: a telling worked out by the caller (a traveller's, living-world.md section 3), not the settlement's."""
    word_id = _s(row.get("id"))
    told = dict(telling) if telling is not None else Tl.telling(
        row, settlement, day, known=doer_known_at(simulation, row, settlement, day))
    if not told:
        return [], ""
    before = _d((heard or {}).get(word_id)) or S.heard(simulation, word_id)
    band_better = Tl.better(told["band"], _s(before.get("band")))
    name_better = told["named"] and before.get("named") is not True and bool(_s(row.get("actor")))  # no actor: no name
    if not (band_better or name_better):
        return [], ""
    band = told["band"] if band_better else _s(before.get("band"))
    named = bool(told["named"] or before.get("named") is True)
    said = Tl.line(simulation, row, {**told, "band": band, "named": named}, settlement=settlement, day=day,
                   hero_name="you")
    changes: list[StateChange] = [WordHeard(word_id=word_id, band=band, named=named, day=day,  # type: ignore[arg-type]
                                            settlement=settlement, how=how, line=said[:600])]  # type: ignore[arg-type]
    facts = _d(_sections.world_facts_of(simulation))
    for fact in Tl.facts_carried(row, band):
        if fact in facts:  # what it teaches is the reducer's to say (delayed-consequences.md, 3)
            changes.append(FactLearned(fact_id=fact, source=f"word:{word_id}", word_id=word_id))
    if heard is not None:
        heard[word_id] = {"band": band, "named": named}  # type: ignore[index]
    return changes, said


def told(simulation: Mapping[str, Any], word_id: str, text: str, places: Iterable[str], *, source: str,
         text_id: str = "", weight: int = 1, facts: Iterable[Mapping[str, Any]] = (), act: str = "told",
         actor: str = "", subjects: Iterable[str] = (), day: int | None = None, minute: int | None = None,
         named: bool = True, hero_hears: bool = True, pending: Sequence[StateChange] = (),
         hero_at: str | None = None, place_told: Mapping[str, str] | None = None
         ) -> tuple[list[StateChange], list[str]]:
    """A source's word (section 10): ``text`` told at ``places``, released at their settlements (a place in none at the
    nearest, due later), travelling by ``weight``. Heard at once when the hero is at one of the places. [] when the
    word is made already (one occurrence, one word)."""
    if not text or exists(simulation, word_id, pending):
        return [], []
    world = T.world_of(simulation)
    day = day_of(simulation) if day is None else day
    minute = minute_of(simulation) if minute is None else minute
    places = [_s(place) for place in places if _s(place)]
    if not places:
        return [], []
    first = places[0]
    row = word_row(word_id=word_id, act=act, day=day, minute=minute, source=source, actor=actor, subjects=subjects,
                   place=first, settlement=settlement_of(world, first), base_weight=BASE_WEIGHT.get(act, 1),
                   text=text, text_id=text_id, facts=facts, told_at=places, place_told=place_told)
    sent, due = releases(simulation, row, places, day=day, weight=weight, named=named, minute=minute, always=True)
    changes: list[StateChange] = [made(row, sent, due=due)]
    if not hero_hears:
        return changes, []
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation) if hero_at is None else hero_at
    if here not in places:
        return changes, []
    heard, said = hear_there(simulation, {**row, "transmissions": sent}, place=here, day=day)
    return [*changes, *heard], ([said] if said else [])


def hear_there(simulation: Mapping[str, Any], row: Mapping[str, Any], *, place: str, day: int
               ) -> tuple[list[StateChange], str]:
    """The hero hears ``row`` by being where it happens (section 6): told ``here``, named as it is told, whether or not
    its place is in a settlement (one in none is released at the nearest later, but the hero there hears it now)."""
    world = T.world_of(simulation)
    settlement = T.unit(world, place)
    if Tl.telling(row, settlement, day):
        return hear(simulation, row, settlement=settlement, day=day, how="there")
    sent = [*S.transmissions(row), {"kind": "release", "origin": settlement, "day": day, "weight": 1,
                                    "named": True, "start_band": "here", "reach": {settlement: day},
                                    "days": {settlement: 0}}]
    return hear(simulation, {**row, "transmissions": sent}, settlement=settlement, day=day, how="there")


def transmit(simulation: Mapping[str, Any], word_id: str, *, kind: str, origin: str, day: int, weight: int,
             named: bool, start_band: str = "here", teller: str = "world", minute: int | None = None,
             crier: bool = False, only: Mapping[str, int] | None = None, released: str = "") -> WordTransmitted:
    return WordTransmitted(word_id=word_id, released=released,  # type: ignore[arg-type]
                           transmission=T.transmission(simulation, kind=kind, origin=origin, day=day, weight=weight,
                                                       named=named, start_band=start_band, teller=teller,
                                                       minute=minute, crier=crier, only=only))


def found(simulation: Mapping[str, Any], word_id: str, *, settlement: str, day: int,
          minute: int | None = None, pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """Crime's discovery of a struck or unseen offence (section 9): a ``found`` transmission of its word from its
    settlement, named for no one, at the act's base weight and notability. [] for no word or one found already."""
    row = S.word(simulation, word_id) or next(
        (dict(change.word) for change in pending if isinstance(change, WordMade) and change.word.get("id") == word_id), {})
    if not row or any(_s(item.get("kind")) == "found" for item in S.transmissions(row)):
        return []
    weight = release_weight(simulation, _s(row.get("act")), _l(row.get("subjects")), onlookers=0, witnesses=0,
                            counted=False)
    return [transmit(simulation, word_id, kind="found", origin=settlement, day=day, weight=weight, named=False,
                     minute=minute)]



def lie_weight(simulation: Mapping[str, Any], lie_id: str) -> int:
    """A lie's weight: its first transmission's (a denial's, its word's), so the truth can go as far."""
    word_id = lie_id.removeprefix("deny:")
    sent = S.transmissions(S.word(simulation, word_id))
    return int(sent[0].get("weight") or 1) if sent else BASE_WEIGHT["lied"]


def expose(simulation: Mapping[str, Any], lie_id: str, settlement: str, day: int, *,
           pending: Sequence[StateChange] = (), minute: int | None = None,
           at_once: bool = False) -> list[StateChange]:
    """A lie (or a denial, ``deny:<word>``) exposed at ``settlement`` on its own evidence (section 7): stored with
    its day; its one ``lied`` word made there, at the lie's weight and at least 2, or given an ``exposed``
    transmission from there where it hasn't already arrived. [] when it is exposed there already. ``at_once``: a
    denial that failed as it was told, so the hero's lie as well as its finding out (conduct-and-character.md, 3)."""
    from app.apps.rpg.rules.word.reputation import exposed_day

    if exposed_day(simulation, lie_id, settlement, day) is not None or any(
            isinstance(change, LieExposed) and change.lie_id == lie_id and change.settlement == settlement
            for change in pending):
        return []
    changes: list[StateChange] = [LieExposed(lie_id=lie_id, settlement=settlement, day=day,
                                             at_once=at_once)]
    lied_id = f"lie:{lie_id}"
    weight = max(BASE_WEIGHT["lied"], lie_weight(simulation, lie_id))
    if not exists(simulation, lied_id, pending):
        world = T.world_of(simulation)
        lie = S.word(simulation, lie_id.removeprefix("deny:")) or next(
            (dict(change.word) for change in pending if isinstance(change, WordMade)
             and change.word.get("id") == lie_id), {})
        row = word_row(word_id=lied_id, act="lied", day=day, minute=minute if minute is not None else day * 1440,
                       source="hero", actor=S.HERO, subjects=_l(lie.get("subjects")), place=settlement,
                       settlement=settlement_of(world, settlement) or settlement, base_weight=weight,
                       described=_s(lie.get("described")) or "a stranger")
        if F.guise_of(lie):  # the lie of somebody the hero passed for is that somebody's
            row["guise"] = dict(F.guise_of(lie))
        sent = T.transmission(simulation, kind="release", origin=settlement, day=day, weight=weight, named=True,
                              start_band="here", minute=minute)
        return [*changes, made(row, [sent])]
    lied = S.word(simulation, lied_id)
    if any(Tl.arrival(item, settlement) is not None and Tl.arrival(item, settlement) <= day
           for item in S.transmissions(lied)):
        return changes
    return [*changes, transmit(simulation, lied_id, kind="exposed", origin=settlement, day=day, weight=weight,
                               named=True, minute=minute)]

__all__ = ["BASE_WEIGHT", "BOSS_RANKS", "CROWD", "DEATH_CHANGES", "HERO_ACTS", "LETHAL", "TRAITS", "base_weight", "beaten_count", "creature_rank", "day_of", "doer_known_at",
           "exists", "expose", "found", "hear", "hear_there", "lie_weight", "hero_known_at", "made", "master", "minute_of", "notable", "release_weight", "releases",
           "told", "transmit", "word_row"]
