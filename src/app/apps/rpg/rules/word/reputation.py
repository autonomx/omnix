"""Reputation: what a place has heard of the hero (news-and-reputation.md, section 7; Q-414 to Q-417, Q-428). Pure.

A reading, never stored: from the words whose ``actor`` is the hero (true words and believed lies alike; never where the
hero is only the subject) that have reached a settlement **named**, each word once by its best telling: **fame** (weight
x 4 x its band's share x its fading, capped at 100) and up to three **traits**. Naming far away is read in two passes:
fame from the ``here`` and ``near`` tellings, then ``far`` and ``distant`` tellings name the hero only where that first
pass is ``known``. A lie counts until it is exposed there; a denial halves a word until a later telling exposes it.
People judge the traits by their own leanings (``willingness_term``); ``recognizes`` reads ``known`` on sight.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.belief.world import judging_on
from app.apps.rpg.rules.homes import moved_to
from app.apps.rpg.rules.intrigue import fame as F
from app.apps.rpg.rules.intrigue.seen_as import Seen
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.word.records import TRAITS, day_of

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest

SHARE = {"here": 1.0, "near": 0.75, "far": 0.5, "distant": 0.25}
FADE_DAYS, FADE_FLOOR = 90, 0.1  # a word's share halves every 90 days; under a tenth it counts no more (Q-415)
LEVELS = ((60, "famous"), (30, "known"), (10, "heard_of"), (0, "unknown"))
TRAIT_SHOWN = 8
TRAITS_SHOWN = 3
TRAIT_LIST = ("brave", "deadly", "cruel", "merciful", "outlaw", "generous", "helpful", "trustworthy", "oathbreaker",
              "liar", "profane")
PROFANE = "profane"
DEFAULT_SIGN = {"brave": 1, "merciful": 1, "generous": 1, "helpful": 1, "trustworthy": 1, "cruel": -1, "outlaw": -1,
                "oathbreaker": -1, "liar": -1, "deadly": 0, "profane": -1}
# How a person's leanings (``dialogue/profiles.LEANINGS``, a closed list) turn a trait's sign (Q-417): the rule's
# data, first values.
LEANING_TURNS: dict[tuple[str, str], dict[str, int]] = {
    ("daring", "for"): {"brave": 1, "deadly": 1}, ("daring", "against"): {"deadly": -1},
    ("mercy", "for"): {"merciful": 1, "cruel": -1, "deadly": -1}, ("mercy", "against"): {"merciful": -1, "cruel": 1},
    ("law", "for"): {"outlaw": -1}, ("law", "against"): {"outlaw": 2},
    ("freedom", "for"): {"outlaw": 1},
    ("honesty", "for"): {"liar": -1, "trustworthy": 1, "oathbreaker": -1}, ("honesty", "against"): {"liar": 1},
    ("loyalty", "for"): {"trustworthy": 1, "oathbreaker": -1},
    ("caution", "for"): {"deadly": -1},
}


def _lied_arrival(simulation: Mapping[str, Any], lie_id: str, settlement: str, day: int) -> int | None:
    lied = S.word(simulation, f"lie:{lie_id}")
    days = [when for item in S.transmissions(lied)
            if (when := Tl.arrival(item, settlement)) is not None and when <= day]
    return min(days) if days else None


def exposed_day(simulation: Mapping[str, Any], lie_id: str, settlement: str, day: int) -> int | None:
    """The day a lie (or a denial, ``deny:<word>``) was exposed at ``settlement``: on its own evidence (stored), or by
    its ``lied`` word's arrival; None when it isn't by ``day``."""
    days = [when for when in (S.exposed(simulation, lie_id).get(settlement),
                              _lied_arrival(simulation, lie_id, settlement, day)) if when is not None and when <= day]
    return min(days) if days else None


def fading(since: int, day: int) -> float:
    share = 0.5 ** (max(0, day - since) / FADE_DAYS)
    return share if share >= FADE_FLOOR else 0.0


def _counted(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str, day: int, *,
             known: bool, whose: Seen | None = None) -> tuple[float, dict[str, Any]]:
    """One word's fame at a settlement (0 when it isn't named there, or is an exposed lie). What a guise did counts for
    the hero only from the day the two are tied there, as a deed they are named for (stealth-and-intrigue.md, 9)."""
    told = Tl.telling(row, settlement, day, known=known)
    if told and whose is None and F.guise_of(row):
        tied = F.hers_since(simulation, row, settlement, day)
        told = {**told, "named": tied is not None, "named_since": max(tied or 0, int(told["named_since"] or 0))}
    if not told or told["named"] is not True:
        return 0.0, told
    if row.get("true") is False and exposed_day(simulation, _s(row.get("id")), settlement, day) is not None:
        return 0.0, told
    since = max(int(told["since"]), int(told["named_since"] or 0))
    fame = told["weight"] * 4 * SHARE[told["band"]] * fading(since, day)
    if Tl.denied_since(row, settlement, day) is not None:
        fame /= 2
    return fame, told


def _level(fame: float) -> str:
    return next(name for floor, name in LEVELS if fame >= floor)


def reputation(simulation: Mapping[str, Any], settlement: str, day: int, whose: Seen | None = None) -> dict[str, Any]:
    """What ``settlement`` has heard of the hero on ``day``: ``{fame, level, traits, words}``; traits shown from
    ``heard_of``, each at least ``TRAIT_SHOWN``, the strongest three. ``whose``: of a guise of theirs, as somebody
    else, by the same rule."""
    hero_words = [row for row in S.words(simulation).values() if S.about_hero(row) and S.transmissions(row)
                  and (F.of(whose, row) if whose is not None
                       else not F.guise_of(row) or F.hers_since(simulation, row, settlement, day) is not None)]
    if not settlement or not hero_words:
        return {"fame": 0, "level": "unknown", "traits": [], "words": []}
    first = sum(_counted(simulation, row, settlement, day, known=False, whose=whose)[0] for row in hero_words)
    known = _level(min(100.0, first)) in {"known", "famous"}
    fame = 0.0
    traits: dict[str, Any] = {}
    told_words: list[Any] = []

    profane_counts = judging_on(simulation)  # Light leaves the trait out; word still records it (belief, Q-550)
    for row in sorted(hero_words, key=lambda item: _s(item.get("id"))):
        share, told = _counted(simulation, row, settlement, day, known=known, whose=whose)
        if share <= 0:
            continue
        fame += share
        told_words.append({"word_id": _s(row.get("id")), "fame": share, "band": told["band"]})

        for trait in TRAITS.get(_s(row.get("act")), ()):
            if trait == PROFANE and not profane_counts:
                continue
            traits[trait] = traits.get(trait, 0.0) + share
    fame = min(100.0, fame)
    level = _level(fame)
    shown = ([trait for trait, value in sorted(traits.items(), key=lambda item: (-item[1], item[0]))
              if value >= TRAIT_SHOWN][:TRAITS_SHOWN] if level != "unknown" else [])
    told_words.sort(key=lambda item: (-item["fame"], item["word_id"]))
    return {"fame": int(round(fame)), "level": level, "traits": shown, "words": told_words}


def level(simulation: Mapping[str, Any], settlement: str, day: int) -> str:
    return reputation(simulation, settlement, day)["level"]


def person_settlement(simulation: Mapping[str, Any], npc_id: str, towns: Nearest | None = None) -> str:
    """Where a person shares word (section 6): the settlement they moved to (``rules/homes.py``), else the one they
    are in, else their home's, else the nearest (by ``towns``, when one who asks for many has it worked out)."""
    if moved_to(simulation, npc_id):
        return moved_to(simulation, npc_id)
    world = T.world_of(simulation)
    person = _d(_d(world.get("npcs")).get(npc_id))
    for place in (_s(person.get("location_id")), _s(person.get("home_id") or person.get("home"))):
        if place and settlement_of(world, place):
            return settlement_of(world, place)
    place = _s(person.get("location_id"))
    if not place:
        return ""
    return (towns.of(simulation, place) if towns is not None else T.nearest_settlement(simulation, place))[0]


def sign_by(leanings: Sequence[tuple[str, str]], trait: str) -> int:
    """A trait's default sign, turned by ``leanings`` (a person's, or a creed's tenets); -1, 0 or +1."""
    sign = DEFAULT_SIGN.get(trait, 0)
    for leaning, stance in leanings:
        sign += LEANING_TURNS.get((leaning, stance), {}).get(trait, 0)
    return max(-1, min(1, sign))


def trait_sign(simulation: Mapping[str, Any], npc_id: str, trait: str) -> int:
    """How a person takes a trait (Q-417): its default sign, turned by their leanings; -1, 0 or +1."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return sign_by(profile_of(simulation, npc_id).leanings, trait)


def willingness_term(simulation: Mapping[str, Any], npc_id: str, day: int | None = None) -> int:
    """The willingness term (Q-416): the hero's reputation where the person is, judged by their own leanings, from
    -2 to +2 (``heard_of`` at most +-1). Nothing is stored: as word arrives, fades or is exposed, it moves. Somebody who
    takes the hero for another goes by that other's."""
    if not S.words(simulation):
        return 0
    day = day_of(simulation) if day is None else day
    read = reputation(simulation, person_settlement(simulation, npc_id), day, F.met(simulation, npc_id))
    if read["level"] == "unknown" or not read["traits"]:
        return 0
    cap = 1 if read["level"] == "heard_of" else 2
    return max(-cap, min(cap, sum(trait_sign(simulation, npc_id, trait) for trait in read["traits"])))


def recognizes(simulation: Mapping[str, Any], npc_id: str, day: int | None = None) -> bool:
    """Whether a person knows the hero on sight (Q-416): they have heard the hero's name, or the hero is ``known`` or
    ``famous`` where they are. The names list is never written."""
    from app.apps.rpg.rules.dialogue.names import knows_hero_name

    if knows_hero_name(simulation, npc_id):
        return True
    if not S.words(simulation):
        return False
    day = day_of(simulation) if day is None else day
    return level(simulation, person_settlement(simulation, npc_id), day) in {"known", "famous"}


def told_of_hero(simulation: Mapping[str, Any], settlement: str, day: int, *, most: int = 2,
                 told_by: str = "", hero_name: str = "the hero", whose: Seen | None = None) -> list[str]:
    """What the people of ``settlement`` say of the hero (section 6), or of ``whose``, a guise of theirs: up to ``most``
    words, in its telling, the most talked of first; hearsay, never the word behind it. ``told_by``: whose words they
    are for, who has no hearsay of a deed done to themself."""
    read = reputation(simulation, settlement, day, whose)
    known = read["level"] in {"known", "famous"}
    out: list[str] = []
    rows = [S.word(simulation, item["word_id"]) for item in read["words"]]
    for row in [row for row in rows if not told_by or told_by not in _l(row.get("subjects"))]:
        told = Tl.telling(row, settlement, day, known=known) if len(out) < most else None
        line = Tl.line(simulation, row, told, settlement=settlement, day=day, hero_name=hero_name) if told else ""
        if line and line not in out:  # two deeds told in the same words are one thing said
            out.append(line)
    return out



def heard_here(simulation: Mapping[str, Any], npc_id: str = "", *, whose: Seen | None = None) -> dict[str, Any]:
    """What a place has heard of the hero, for a writer (Q-416): where ``npc_id`` is (else where the hero is), the fame
    level, the traits and up to two words in its telling, marked as hearsay; {} where they are unknown. ``whose``: of
    the guise the one in front of the hero takes them for, the hero themself being somebody else to them."""
    if not S.words(simulation):
        return {}
    world = T.world_of(simulation)
    settlement = (person_settlement(simulation, npc_id) if npc_id
                  else settlement_of(world, hero_location(simulation)) or T.nearest_settlement(
                      simulation, hero_location(simulation))[0])
    day = day_of(simulation)
    read = reputation(simulation, settlement, day, whose)
    if read["level"] == "unknown":
        return {}
    return {"level": level_word(simulation, read["level"]),
            "known_for": [trait_word(simulation, trait) for trait in read["traits"]],
            "hearsay": told_of_hero(simulation, settlement, day, told_by=npc_id, whose=whose)}


def talk_of_you(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero's own ears tell them of their name where they are: how known they are, for what, and up to two of
    the words told of them; [] where no one has heard of them."""
    read = heard_here(simulation)
    if not read:
        return []
    here = hero_location(simulation)
    settlement = settlement_of(T.world_of(simulation), here) or T.nearest_settlement(simulation, here)[0]
    known = ", ".join(_s(trait) for trait in read["known_for"])
    said = [("y" + line[1:] if line.startswith("You ") else line).rstrip(".")
            for line in told_of_hero(simulation, settlement, day_of(simulation), hero_name="you")]
    return [f"Your name here: {read['level']}" + (f" ({known})" if known else "") + ".",
            *([f"They say: {'; '.join(said)}."] if said else [])]


# --- the world's words (section 12): what its people call a fame level and a trait; the engine's own name otherwise --


def _words(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(T.world_of(simulation).get("word_words"))


def level_word(simulation: Mapping[str, Any], level: str) -> str:
    return _s(_d(_words(simulation).get("levels")).get(level)) or level.replace("_", " ")


def trait_word(simulation: Mapping[str, Any], trait: str) -> str:
    return _s(_d(_words(simulation).get("traits")).get(trait)) or trait


def crier_word(simulation: Mapping[str, Any]) -> str:
    """What the world calls its crier, lower case ("the crier" when it names none)."""
    return _s(_words(simulation).get("crier")) or "the crier"


__all__ = ["DEFAULT_SIGN", "FADE_DAYS", "LEANING_TURNS", "LEVELS", "PROFANE", "SHARE", "TRAIT_LIST", "exposed_day", "fading", "heard_here",
           "crier_word", "level", "level_word", "person_settlement", "recognizes", "reputation", "told_of_hero",
           "sign_by", "talk_of_you", "trait_sign", "trait_word", "willingness_term"]
