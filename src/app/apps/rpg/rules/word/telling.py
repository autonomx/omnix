"""Telling changes it (news-and-reputation.md, section 5; Q-413, Q-429). Pure.

What a settlement tells of a word is derived from the word by code, never written by a model. For each transmission
that has reached it, the **band** is the worse of the transmission's ``start_band`` and its distance band (its days from
the transmission's origin). A settlement's telling has a **detail**, from its best transmission (the best band, then
the higher weight, then the earlier), and a **naming**: the actor is named if any transmission that reached it names
them at a band that keeps names (``here`` or ``near``; ``far`` and ``distant`` only where the hero is ``known``, read
in two passes by ``reputation``). A denial is never a telling. One seeded roll decides only whether a ``far`` telling
grows. A telling makes known only the facts its band carries.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.politics_book import polity
from app.apps.rpg.rules.intrigue import fame as F
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.wording import in_sentence, sentence
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.foundation.state.settlements import region_holding as region_of

BANDS = S.BANDS
KEEPS_NAMES = ("here", "near")
_THE_STRANGER = re.compile(r"\bthe stranger\b", re.IGNORECASE)
NUMBERS = ("one", "a couple of", "a few", "a band of", "dozens of", "a host of")  # the ladder a far telling climbs


def band_of_days(days: int) -> str:
    return "here" if days <= 0 else "near" if days <= 2 else "far" if days <= 9 else "distant"


def worse(one: str, other: str) -> str:
    return BANDS[max(BANDS.index(one) if one in BANDS else 0, BANDS.index(other) if other in BANDS else 0)]


def better(one: str, other: str) -> bool:
    """Whether band ``one`` is better than ``other`` (``""``: none heard)."""
    return other not in BANDS or (one in BANDS and BANDS.index(one) < BANDS.index(other))


def arrival(transmission: Mapping[str, Any], settlement: str) -> int | None:
    day = _d(transmission.get("reach")).get(settlement)
    return day if isinstance(day, int) and not isinstance(day, bool) else None


def band_at(transmission: Mapping[str, Any], settlement: str) -> str:
    distance = _d(transmission.get("days")).get(settlement)
    days = distance if isinstance(distance, int) else (arrival(transmission, settlement) or 0) - int(
        transmission.get("day") or 0)
    return worse(_s(transmission.get("start_band")) or "here", band_of_days(days))


def arrived(row: Mapping[str, Any], settlement: str, day: int, *, denials: bool = False) -> list[dict[str, Any]]:
    """The transmissions of ``row`` that have reached ``settlement`` by ``day`` (denials only when asked)."""
    out = []
    for item in S.transmissions(row):
        when = arrival(item, settlement)
        if when is not None and when <= day and (denials or _s(item.get("kind")) != "denied"):
            out.append(item)
    return out


def telling(row: Mapping[str, Any], settlement: str, day: int, *, known: bool = False) -> dict[str, Any]:
    """The settlement's telling of ``row`` on ``day``: {} when nothing of it has arrived. ``known``: the hero is
    ``known`` or better there (the first pass), so a ``far`` or ``distant`` naming names them."""
    reached = arrived(row, settlement, day)
    if not reached:
        return {}
    ranked = sorted(reached, key=lambda item: (BANDS.index(band_at(item, settlement)), -int(item.get("weight") or 1),
                                               arrival(item, settlement) or 0))
    best = ranked[0]
    band = band_at(best, settlement)
    band_since = min(arrival(item, settlement) or 0 for item in reached if band_at(item, settlement) == band)
    naming = [arrival(item, settlement) or 0 for item in reached if item.get("named") is True
              and (band_at(item, settlement) in KEEPS_NAMES or known)]
    return {"band": band, "weight": int(best.get("weight") or 1), "since": band_since,
            "named": bool(naming), "named_since": min(naming) if naming else None,
            "first": min(arrival(item, settlement) or 0 for item in reached)}


def denied_since(row: Mapping[str, Any], settlement: str, day: int) -> int | None:
    """The day a denial of ``row`` arrived at ``settlement`` and still holds there (no later telling of the word, one
    started after the denial, has arrived to expose it); None for none (section 7)."""
    denials = [item for item in arrived(row, settlement, day, denials=True) if _s(item.get("kind")) == "denied"]
    if not denials:
        return None
    first = min(denials, key=lambda item: arrival(item, settlement) or 0)
    started = int(first.get("day") or 0)
    if any(int(item.get("day") or 0) > started for item in arrived(row, settlement, day)):
        return None
    return arrival(first, settlement)


def denial_exposed(row: Mapping[str, Any], settlement: str, day: int) -> int | None:
    """The day a later telling of ``row`` exposed its denial at ``settlement``; None when not exposed there."""
    denials = [item for item in arrived(row, settlement, day, denials=True) if _s(item.get("kind")) == "denied"]
    if not denials:
        return None
    started = min(int(item.get("day") or 0) for item in denials)
    later = [arrival(item, settlement) or 0 for item in arrived(row, settlement, day) if int(item.get("day") or 0) > started]
    return min(later) if later else None


def facts_carried(row: Mapping[str, Any], band: str) -> list[str]:
    """The facts a telling at ``band`` makes known: each fact carries to its band (``near`` by default)."""
    out = []
    for fact in _l(row.get("facts")):
        fact = _d(fact)
        to = _s(fact.get("to")) or "near"
        if _s(fact.get("fact")) and band in BANDS and to in BANDS and BANDS.index(band) <= BANDS.index(to):
            out.append(_s(fact.get("fact")))
    return out


# -- what is said -------------------------------------------------------------------------------------------------

_VERBS = {"killed": "killed", "finished": "finished off", "spared": "spared", "rescued": "freed", "attacked": "attacked",
          "defeated": "beat", "robbed": "robbed", "offence": "broke the law against", "gave": "gave a gift to",
          "helped": "did a service for", "kept_word": "kept their word to", "broke_word": "broke their word to",
          "lied": "lied about", "fought": "fought in the battle at", "took_office": "took office in",
          "lost_office": "lost office in", "profaned": "broke what is held sacred",
          "renounced": "renounced their faith", "healed": "healed", "brought_sickness": "brought the sickness to",
          "repaired": "helped to rebuild", "built": "built", "gave_to_town": "gave a great deal to",
          "burned": "set fire to", "mastered": "made a master's piece",
          "won_contest": "won the contest at the fair against", "cheated": "cheated"}
# a verb's words where no one is named as its object; any other takes "someone"
_ALONE = {"defeated": "won a fight", "cheated": "cheated at a game", "offence": "broke the law", "lied": "was caught in a lie",
          "fought": "fought in a battle", "took_office": "took office", "lost_office": "lost office",
          "brought_sickness": "brought a sickness",
          "profaned": _VERBS["profaned"], "renounced": _VERBS["renounced"],
          "mastered": _VERBS["mastered"], "won_contest": "won the contest at the fair"}
_NAMED_MOST = 3  # the names a plain line gives before it counts the rest


def _name(simulation: Mapping[str, Any], who: str) -> str:
    world = T.world_of(simulation)
    if who == S.HERO:
        return "the stranger"
    for key in ("npcs", "groups", "locations", "regions"):
        row = _d(_d(world.get(key)).get(who))
        if _s(row.get("name")):
            return _s(row.get("name"))
    creature = _d(_d(_d(simulation.get("campaign_mechanics")).get("creatures")).get(who))
    if _s(creature.get("name")):
        return _s(creature.get("name"))
    if named := _region_named(world, who):
        return named

    return _s(polity(simulation, who).get("name")) or who.rsplit(":", 1)[-1].replace("_", " ").replace("-", " ")


def _region_named(world: Mapping[str, Any], region: str) -> str:
    """A region's name as its places carry it (a published world keeps no list of regions); a district is its own
    settlement, and was told as its id: "Those who heal in sump levels"."""
    return next((_s(row.get("region_name")) for row in map(_d, _d(world.get("locations")).values())
                 if _s(row.get("region_id")) == region and _s(row.get("region_name"))), "")


def name_of(simulation: Mapping[str, Any], who: str) -> str:
    """What the world calls a person, group, place, creature or polity (an id says itself, readably)."""
    return _name(simulation, who)


def _region(simulation: Mapping[str, Any], place: str) -> str:
    world = T.world_of(simulation)
    region = region_of(world, place)
    regions = _d(world.get("regions"))
    return _s(_d(regions.get(region)).get("name")) if isinstance(regions, Mapping) and region in regions \
        else _region_named(world, region) if region else ""


def ago(days: int) -> str:
    return ("today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago" if days < 7
            else "a week or so ago" if days < 14 else "weeks ago")


def plain(simulation: Mapping[str, Any], *, act: str, actor: str, subjects: Sequence[str] = (), contest: str = "") -> str:
    """What happened, in one line of the world's record (the chronicle's): no band, no age, nothing grown; the hero
    is "the hero", and an ``actor`` of "", or one gone from the world whose id says nothing (a wayside stranger's), is
    "someone"."""
    def called(who: str) -> str:
        name = "the hero" if who in (S.HERO, "player") else _name(simulation, who)
        return name if any(letter.isalpha() for letter in name) else "someone"

    names = list(dict.fromkeys(called(who) for who in subjects if who))
    if act == "died":
        return f"{names[0][:1].upper()}{names[0][1:]} died." if names else "Someone died."
    if contest and act == "won_contest":
        said = f"won {contest}"
    elif not names or act in ("profaned", "renounced"):
        said = _ALONE.get(act) or f"{_VERBS.get(act, act.replace('_', ' '))} someone"
    else:
        rest = len(names) - _NAMED_MOST
        shown = [*names[:_NAMED_MOST], f"{rest} more"] if rest > 0 else names
        said = f"{_VERBS.get(act, act.replace('_', ' '))} " + (
            f"{', '.join(shown[:-1])} and {shown[-1]}" if len(shown) > 1 else shown[0])
    who = called(actor) if actor else "someone"
    return f"{who[:1].upper()}{who[1:]} {said}."


def _their_own_line(row: Mapping[str, Any], hero_name: str) -> str:
    """A source's own line of ``row``, "" for one told from its act. A government's and a family's lines call the hero
    "the stranger"; where the word names them (``hero_name``) their office is told as any deed of theirs is, and
    their wedding or child with their name in it: "The stranger takes office" was still said of a captain whom the
    whole town had sworn in by name."""
    text = _s(row.get("text"))
    if not hero_name or _s(row.get("actor")) not in {S.HERO, "player"}:
        return text
    if _s(row.get("act")) in {"took_office", "lost_office"}:
        return ""
    return sentence(_THE_STRANGER.sub(lambda _: hero_name, text)) if _s(row.get("source")) == "family" else text


def line(simulation: Mapping[str, Any], row: Mapping[str, Any], told: Mapping[str, Any], *, settlement: str,
         day: int, hero_name: str = "") -> str:
    """What the people of ``settlement`` say of ``row`` on ``day``, at its telling: as it happened ``here`` and
    ``near``, the actor described and the numbers grown ``far`` (one seeded roll), the act alone ``distant``; with its
    age. Hearsay: never the word behind it. What a guise of the hero's did is that somebody's where the two aren't
    tied (stealth-and-intrigue.md, 9)."""
    band = _s(told.get("band")) or "here"
    age = max(0, day - int(row.get("day") or 0))
    place = _s(row.get("place"))
    world = T.world_of(simulation)
    where = (_s(_d(_d(world.get("locations")).get(place)).get("name")) if band in KEEPS_NAMES
             else _region(simulation, place) if band == "far" else "")
    where = in_sentence(where)
    when = ago(age) + (f", at {where}" if where and band in KEEPS_NAMES else f", in {where}" if where else "")
    text = _their_own_line(row, hero_name if told.get("named") is True else "")
    if text:  # a source's own line (a beat's, the game master's, politics' and war's): told as written, with its age
        if _s(row.get("id")).startswith("later:"):  # a later fact's landing (rules/later.WORD): its line may be of an
            when = f"the talk began {when}"  # older deed ("They are saying you killed...": "yesterday" was the talk's age)
        return f"{text.removesuffix('.')} ({when})" if band != "here" or age else text
    actor = _s(row.get("actor"))
    if F.guise_of(row) and F.hers_since(simulation, row, settlement, day) is None:
        who = F.called(simulation, row, named=told.get("named") is True) if band != "distant" else "someone"
    elif told.get("named") is True:
        who = hero_name if actor == S.HERO and hero_name else _name(simulation, actor) if actor else "someone"
    else:
        who = _s(row.get("described")) if band != "distant" and _s(row.get("described")) else "someone"
    subjects = [_s(item) for item in _l(row.get("subjects")) if _s(item)]
    act = _s(row.get("act"))
    if act == "died":
        return f"{_name(simulation, subjects[0]) if subjects and band != 'distant' else 'someone'} died ({when})"
    whom = ""
    if subjects:
        count = len(subjects)
        if band == "distant":
            whom = "someone" if count == 1 else "a band"
        else:
            first = _name(simulation, subjects[0])
            if count == 1 and band != "far":
                whom = first
            else:
                step = NUMBERS.index("one") if count == 1 else 1 if count == 2 else 2 if count <= 4 else 3
                if band == "far":
                    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
                    roll = rng_for(seed, int(row.get("day") or 0), f"word:blur:{row.get('id')}:{settlement}",
                                   stable_sub_index(settlement))
                    step = min(len(NUMBERS) - 1, step + (1 if roll.randrange(3) < 2 else 0))
                whom = first if step == 0 else f"{first} and {NUMBERS[step]} others"
    verb = _VERBS.get(act, act.replace("_", " "))
    if act == "won_contest" and not whom:
        verb = f"won {_s(row.get('contest'))}" if _s(row.get("contest")) else _ALONE[act]
    return f"{who[:1].upper()}{who[1:]} {verb} {in_sentence(whom)}".rstrip() + f" ({when})"


__all__ = ["BANDS", "KEEPS_NAMES", "ago", "arrival", "arrived", "band_at", "band_of_days", "better", "denial_exposed",
           "denied_since", "facts_carried", "line", "name_of", "plain", "telling", "worse"]
