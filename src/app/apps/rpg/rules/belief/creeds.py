"""Who believes, and how firmly (belief-and-culture.md, section 4): the resolver. Nothing about a person's belief is
stored; their creed is a base creed, then the schisms that touched it, and their devotion follows.

The base creed is the first that applies: a minor holds their current guardian's (else a parent's, the hero first);
an adult authored with a creed holds it; an adult with a parent on record holds the creed that parent holds or last
held (the hero's at the child's coming of age); else a seeded roll over their first home's shares. Lineage reads
kinship's ``parent`` and ``guardian`` ties, ended ones included, so a parent's death changes nobody's creed. One
resolution carries the people it visited and its depth: past the fourth generation up, or at a person already
visited, that person resolves by the home roll (Q-544).

The result depends only on the campaign's seed, the person's id, kinship, the hero's creed history, the schism records
and the world's shares, never on a dictionary's order, a load, or where the person stands.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K

from app.apps.rpg.foundation.state import belief_record as _state
from . import world as W
from app.apps.rpg.foundation.state.settlements import settlement_at

GENERATIONS = 4  # how far up a lineage is read (Q-544)
# A rolled devotion (section 4, step 3), in thousandths: lax 40%, observant 35%, devout 20%, zealous 5%.
DEVOTION_ROLL = (("lax", 400), ("observant", 750), ("devout", 950), ("zealous", 1000))
RANK = {name: index for index, name in enumerate(W.DEVOTIONS)}
NEVER = float("-inf")  # a coming of age before the campaign


def roll_k(simulation: Mapping[str, Any], purpose: str, subject: str) -> int:
    """A seeded roll 0..999 named by purpose and subject, on the campaign's seed alone (no turn, no clock)."""
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    return rng_for(seed, 0, purpose, stable_sub_index(subject)).randrange(1000)


def _person(simulation: Mapping[str, Any], person: str) -> dict[str, Any]:
    return _d(K.people(simulation).get(person))


def first_home(simulation: Mapping[str, Any], person: str) -> str:
    """A person's first home (section 4, step 1.4): the home family's home act recorded before their first move,
    else their home as authored or made (``home_id`` or ``home``, else their authored ``location_id``); never where
    routines or travel put them."""
    care = _d(_d(K.family_of(simulation).get("care")).get(person))
    if _s(care.get("first_home")):
        return _s(care.get("first_home"))
    row = _person(simulation, person)
    return _s(row.get("home_id") or row.get("home")) or _s(row.get("location_id"))


def first_settlement(simulation: Mapping[str, Any], person: str) -> str:
    home = first_home(simulation, person)
    return settlement_at(simulation, home) or home


def _home_roll(simulation: Mapping[str, Any], person: str) -> str:
    roll, reached = roll_k(simulation, "creed", person), 0
    for creed_id, share in W.shares(simulation, first_home(simulation, person)):
        reached += share
        if roll < reached:
            return creed_id
    return ""


def guardian_of(simulation: Mapping[str, Any], person: str) -> str:
    """``person``'s current guardian: a standing ``guardian`` tie, the first by id ("" for none)."""
    return next((_s(tie.get("a")) for tie in K.ties_of(simulation, person)
                 if tie.get("kind") == "guardian" and _s(tie.get("b")) == person), "")


def parents_of(simulation: Mapping[str, Any], person: str) -> list[str]:
    """``person``'s parents on record, any ``by``, ended ties included: the hero first, then by tie id."""
    found = [_s(tie.get("a")) for tie in K.ties_of(simulation, person, include_ended=True)
             if tie.get("kind") == "parent" and _s(tie.get("b")) == person and _s(tie.get("a"))]
    return sorted(dict.fromkeys(found), key=lambda parent: (parent != K.HERO, found.index(parent)))


def raiser_of(simulation: Mapping[str, Any], person: str) -> str:
    """Whose creed a minor follows (step 1.1): their guardian, else their first parent ("" for neither)."""
    return guardian_of(simulation, person) or next(iter(parents_of(simulation, person)), "")


def coming_of_age(simulation: Mapping[str, Any], person: str) -> float | None:
    """The day ``person`` came or comes of age (section 15): birth day + the world's adult age in years; before the
    campaign for a grown person with no birth date; None for one who never does (born in play at the Brisk pace, or
    a child with no birth date)."""
    born = K.born_of(simulation, person)
    if not born:
        return NEVER if K.band_of(simulation, person) not in K.MINOR_BANDS else None
    if K.born_in_play(simulation, person) and born["exact"] and K.pace(simulation) == "brisk":
        return None
    return int(born["day"]) + K._thresholds(simulation)["adult"] * K.year_days(simulation)


def _hero_now(simulation: Mapping[str, Any]) -> str:
    return _state.hero_creed(simulation)


def _base(simulation: Mapping[str, Any], person: str, depth: int, visited: frozenset[str]) -> str:
    if person == K.HERO:
        return _hero_now(simulation)
    if depth > GENERATIONS or person in visited:
        return _home_roll(simulation, person)
    visited = visited | {person}
    if K.is_minor(simulation, person):
        raiser = raiser_of(simulation, person)
        if raiser == K.HERO:
            return _hero_now(simulation)
        return resolved(simulation, raiser, depth + 1, visited) if raiser else _home_roll(simulation, person)
    authored = _person(simulation, person).get("creed")
    if isinstance(authored, str) and authored:
        return authored if authored in W.creeds(simulation) else ""
    parents = parents_of(simulation, person)
    if parents:
        if parents[0] == K.HERO:
            day = coming_of_age(simulation, person)
            return _state.hero_creed_on(simulation, NEVER if day is None else day)
        return resolved(simulation, parents[0], depth + 1, visited)
    return _home_roll(simulation, person)


def schisms(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The schism records (section 10.3, politics' state), in order of their day then their id."""
    rows = [_d(row) for row in _d(_d(_sections.politics_of(simulation)).get("schisms")).values() if _d(row)]
    return sorted(rows, key=lambda row: (int(row.get("day") or 0), _s(row.get("id"))))


def _schismed(simulation: Mapping[str, Any], person: str, creed_id: str) -> str:
    settlement = first_settlement(simulation, person)
    for record in schisms(simulation):
        if (creed_id and creed_id == _s(record.get("parent_creed"))
                and settlement in {_s(item) for item in _l(record.get("seceding_settlements"))}
                and roll_k(simulation, "schism", f"{_s(record.get('id'))}|{person}") < int(record.get("share") or 0)):
            creed_id = _s(record.get("new_creed"))
    return creed_id


def resolved(simulation: Mapping[str, Any], person: str, depth: int = 0,
             visited: frozenset[str] = frozenset()) -> str:
    """``person``'s creed: their base, then the schisms (a minor takes no roll: they follow their raiser's)."""
    base = _base(simulation, person, depth, visited)
    if person == K.HERO or K.is_minor(simulation, person):
        return base
    return _schismed(simulation, person, base)


def creed_of(simulation: Mapping[str, Any], person: str) -> str:
    """The creed ``person`` holds ("" for none); "" in a world with no creeds."""
    if not person or not W.creeds(simulation):
        return ""
    return resolved(simulation, person)


def is_officiant(simulation: Mapping[str, Any], person: str, creed_id: str) -> bool:
    """Whether ``person``'s role is one of the creed's ``officiant_roles`` (and they are grown)."""
    role = _s(_person(simulation, person).get("role")).casefold()
    roles = [_s(item) for item in _l(W.creed(simulation, creed_id).get("officiant_roles"))]
    return bool(role) and not K.is_minor(simulation, person) and any(word and word in role for word in roles)


def _devotion(simulation: Mapping[str, Any], person: str, creed_id: str, depth: int) -> str:
    if not creed_id:
        return "none"
    if person == K.HERO:
        return "observant"
    if K.is_minor(simulation, person) and depth <= GENERATIONS:
        raiser = raiser_of(simulation, person)
        held = _devotion(simulation, raiser, creed_of(simulation, raiser), depth + 1) if raiser else "observant"
        return held if RANK.get(held, 0) <= RANK["observant"] else "observant"  # at most observant (step 3)
    authored = _s(_person(simulation, person).get("devotion"))
    if authored in W.DEVOTIONS and authored != "none":
        return authored
    roll = roll_k(simulation, "devotion", person)
    rolled = next(name for name, below in DEVOTION_ROLL if roll < below)
    if is_officiant(simulation, person, creed_id) and RANK[rolled] < RANK["devout"]:
        return "devout"  # an adult officiant is at least devout unless authored otherwise; never a minor
    return rolled


def devotion_of(simulation: Mapping[str, Any], person: str) -> str:
    """How firmly ``person`` holds their creed: ``none`` where they hold none."""
    return _devotion(simulation, person, creed_of(simulation, person), 0)


def belief_of(simulation: Mapping[str, Any], person: str) -> tuple[str, str]:
    creed_id = creed_of(simulation, person)
    return creed_id, _devotion(simulation, person, creed_id, 0)


def merged_leanings(own: tuple[tuple[str, str], ...], creed_tenets: tuple[tuple[str, str], ...],
                    devotion: str) -> tuple[tuple[str, str], ...]:
    """A believer's judging leanings (section 7.1): ``none`` and ``lax`` their own only; ``observant`` their own,
    then the tenets they do not hold either way (their own wins); ``devout`` and ``zealous`` the tenets, then their own
    that do not conflict (the creed wins)."""
    if devotion in ("none", "lax", "") or not creed_tenets:
        return tuple(own)
    first, second = (own, creed_tenets) if devotion == "observant" else (creed_tenets, own)
    named = {name for name, _stance in first}
    return (*first, *((name, stance) for name, stance in second if name not in named))


def judging_leanings(simulation: Mapping[str, Any], person: str) -> tuple[tuple[str, str], ...]:
    """``person``'s own leanings merged with their creed's tenets by their devotion."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    own = tuple(profile_of(simulation, person).leanings)
    creed_id, devotion = belief_of(simulation, person)
    return merged_leanings(own, W.tenets(simulation, creed_id), devotion) if creed_id else own


__all__ = ["DEVOTION_ROLL", "GENERATIONS", "belief_of", "coming_of_age", "creed_of", "devotion_of", "first_home",
           "first_settlement", "guardian_of", "is_officiant", "judging_leanings", "merged_leanings", "parents_of",
           "raiser_of", "resolved", "roll_k", "schisms"]
