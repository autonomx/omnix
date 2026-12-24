"""The hero's hand in word (news-and-reputation.md, section 9; Q-419 to Q-421, Q-428). Pure.

The ``word`` mechanic: telling, at the hero's settlement, to the people there. Each act is a turn decided by code,
with the reason in words when refused; each makes a transmission (or, for a made-up deed, a word) from the hero's
settlement that day and changes no existing word. Outside any settlement there is no one to tell.

- **Claim** (``word:claim:<word>``): "that was me", of an unnamed word of the hero's kind of deed that reached here
  from what was seen, found or a crime: true, a ``claimed`` transmission; else a false claim, a lie.
- **Boast** (``word:boast:<word>``): a named deed of the hero's told grander: ``persuade``; passed, +1 weight; once per
  word and settlement, passed or failed.
- **Deny** (``word:deny:<word>``): a named, true word about the hero denied: ``deceive``; passed, a ``denied``
  transmission reaching only where the word already has; failed, the denial exposed here.
- **Carry** (``word:carry:<word>``): word passed on where it hasn't reached, at the hero's best telling; the hero's own
  deed at ``near``; their own lie again (``retold``).
- **Crier** (``word:crier:<word>``): paid, weight +1 and the days halved, once per word and settlement.
- **Tale** (``word:tale:<act>:<subject>``): a made-up deed held to a closed act and an existing subject, its weight by
  code; ``deceive``; a tale the world's record shows true is told as it happened, one about someone else's word is a
  claim of it, and the dead are checked by the world.

Everything the hero tells of their own deeds or tales starts at ``near``: the hero's own account (section 4).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import BoastTried, PurseChanged, StateChange
from app.apps.rpg.rules.intrigue import fame as F
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.rules.word import state as S
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T

PREFIX = "word:"
MINUTES = 15
CRIER_KINDS = frozenset({"town", "city", "district", "capital"})  # a settlement with a crier (a herald, a feed)
CRIER_PRICE = 10  # copper a weight, the economy's first value
CLAIM_SOURCES = frozenset({"seen", "found", "crime"})
CHOICES_MOST = 8
DIFFICULTY = {"moderate": 13, "hard": 16, "very_hard": 19}


@dataclass(frozen=True)
class Told:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def _here(simulation: Mapping[str, Any]) -> tuple[str, str]:
    """Where the hero is and the settlement whose people would hear them; no settlement out in the wild with nobody
    by, where there is no one to tell."""
    from app.apps.rpg.rules.routines import is_wild, present_now

    place, people = present_now(simulation)
    if is_wild(simulation, place) and not people:
        return place, ""
    return place, T.settlement_of(T.world_of(simulation), place)


def _reached(row: Mapping[str, Any], settlement: str, day: int) -> bool:
    return bool(Tl.arrived(row, settlement, day))


def _named_here(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str, day: int, *,
                known: bool | None = None) -> bool:
    """Whether ``row`` is told here naming its actor (``known``: the hero known here, read once by a caller). What a
    guise did names the hero only where the two are tied, or while the hero goes as that guise."""
    if F.guise_of(row):
        if not _own_here(simulation, row, settlement, day):
            return False
        if F.hers_since(simulation, row, settlement, day) is not None:
            return bool(Tl.telling(row, settlement, day))
        known = R.doer_known_at(simulation, row, settlement, day)
    known = R.hero_known_at(simulation, settlement, day) if known is None else known
    told = Tl.telling(row, settlement, day, known=known)
    return bool(told) and told["named"] is True


def _own_here(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str, day: int) -> bool:
    """Whether the hero can speak of ``row`` here as their own doing: a deed of theirs, or of the guise they go as now
    (stealth-and-intrigue.md, 9)."""
    if not S.about_hero(row):
        return False
    return (F.hers_since(simulation, row, settlement, day) is not None
            or F.goes_as(simulation, settlement).get("look") == F.guise_of(row).get("look"))


def _claims_here(simulation: Mapping[str, Any], row: Mapping[str, Any], settlement: str, day: int) -> bool:
    """Whether "that was me" says something new of ``row`` here: not of a masked stranger's deed, from the same mask."""
    return not F.guise_of(row) or not _own_here(simulation, row, settlement, day)


def _first_weight(row: Mapping[str, Any]) -> int:
    sent = [item for item in S.transmissions(row) if _s(item.get("kind")) in {"release", "found"}]
    return int(sent[0].get("weight") or 1) if sent else int(row.get("base_weight") or 1)


def _has_crier(simulation: Mapping[str, Any], settlement: str) -> bool:
    """A town's or city's crier (section 9): its ground's kind or size, as a launched world keeps it (``land``); a
    settlement that is no place (a district, by its region's id) has one."""
    from app.apps.rpg.rules.survival import land_of

    places = _d(T.world_of(simulation).get("locations"))
    if settlement not in places:
        return bool(settlement)
    place = _d(places.get(settlement))
    land = land_of(place)
    kinds = {_s(value).casefold() for value in (place.get("kind"), place.get("type"), land.get("kind"), land.get("size"))}
    return place.get("crier") is True or bool(kinds & CRIER_KINDS)


def _label(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """A deed as the hero names it: "You did a service for Tamsin Rho", with the quest it ended, where it was one."""
    told = {"band": "here", "named": True}
    said = Tl.line(simulation, row, told, settlement="", day=int(row.get("day") or 0), hero_name="you").split(" (")[0]
    kind, _, rest = _s(row.get("id")).partition(":")
    quest = next((_s(_d(item).get("title")) for item in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                  if _s(_d(item).get("quest_id")) == rest.rpartition(":")[0]), "") if kind == "quest" else ""
    return f"{said}, in \"{quest}\"" if quest else said


def _told_of(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> str:
    """The same within a sentence, with when and where it was: the telling is here and now, the deed was there."""
    said, place = _label(simulation, row), _s(row.get("place"))
    name = _s(_d(_d(T.world_of(simulation).get("locations")).get(place)).get("name"))
    said = said[:1].lower() + said[1:] if said.startswith("You ") else said
    return f"{said}, {Tl.ago(max(0, day - int(row.get('day') or 0)))}" + (f" at {name}" if name else "")


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What the hero can tell here now, as (act id, name), at most ``CHOICES_MOST``."""
    place, settlement = _here(simulation)
    if not settlement:
        return []
    day = R.day_of(simulation)
    out: list[tuple[str, str]] = []
    words = S.words(simulation)
    if not words:
        return []
    known = R.hero_known_at(simulation, settlement, day)  # read once a scene
    for word_id, row in sorted(words.items(), key=lambda item: (-int(item[1].get("day") or 0), item[0])):
        if word_id.startswith("lie:"):
            continue
        mine = S.about_hero(row)
        reached = _reached(row, settlement, day)
        named = _named_here(simulation, row, settlement, day, known=known) if reached else False
        if reached and not named and _claimable(row) and _claims_here(simulation, row, settlement, day):
            out.append((f"{PREFIX}claim:{word_id}", f"Say it was you: {_label(simulation, row)}"))
        if reached and mine and row.get("true") is not False and named and _s(row.get("act")) in R.HERO_ACTS:
            if settlement not in S.tried(simulation, word_id):
                out.append((f"{PREFIX}boast:{word_id}", f"Tell it grander: {_label(simulation, row)}"))
            out.append((f"{PREFIX}deny:{word_id}", f"Deny it: {_label(simulation, row)}"))
        if not reached and (mine or S.heard(simulation, word_id)):
            out.append((f"{PREFIX}carry:{word_id}", f"Tell them: {_label(simulation, row)}"))
        if reached and (mine or S.heard(simulation, word_id)) and _has_crier(simulation, settlement) and not any(
                _s(item.get("kind")) == "crier" and _s(item.get("origin")) == settlement
                for item in S.transmissions(row)):
            out.append((f"{PREFIX}crier:{word_id}", f"Pay {_crier_name(simulation)} to cry: {_label(simulation, row)}"))
    return out[:CHOICES_MOST]


def _claimable(row: Mapping[str, Any]) -> bool:
    return (_s(row.get("act")) in R.HERO_ACTS and _s(row.get("act")) != "fought"
            and _s(row.get("source")) in CLAIM_SOURCES)


def _check(simulation: Mapping[str, Any], kind: str, level: str, turn_key: str) -> tuple[bool, Any]:
    from app.apps.rpg.rules.checks import check

    outcome = check(simulation, kind, "", turn_key=turn_key, difficulty=DIFFICULTY[level], second_chance=True)
    return outcome.band in {"strong", "success", "cost"}, outcome


def _lie_level(simulation: Mapping[str, Any], settlement: str, day: int, witnesses: list[str]) -> str:
    """A lie's difficulty (section 9): hard where a witness of the truth is here today, very hard where the hero is
    known here as a liar, moderate otherwise."""
    from app.apps.rpg.rules.word.reputation import reputation

    whose = F.seen_from(F.goes_as(simulation, settlement))
    if "liar" in reputation(simulation, settlement, day, whose)["traits"]:
        return "very_hard"
    world = T.world_of(simulation)
    people = _d(world.get("npcs"))
    if any(T.unit(world, _s(_d(people.get(npc)).get("location_id"))) == settlement for npc in witnesses):
        return "hard"
    return "moderate"


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str = "", day: int | None = None) -> Told:
    """The hero's telling ``target_id`` here (``choices``)."""
    place, settlement = _here(simulation)
    if not settlement:
        return Told(lines=["There is no one here to tell."], refused=True)
    day = R.day_of(simulation) if day is None else day
    kind, _, rest = target_id.removeprefix(PREFIX).partition(":")
    if kind == "tale":
        act_name, _, subject = rest.partition(":")
        return tale(simulation, act_name, subject, settlement=settlement, day=day, turn_key=turn_key)
    row = S.word(simulation, rest)
    if not row:
        return Told(lines=["No one here knows what you mean."], refused=True)
    handler = {"claim": _claim, "boast": _boast, "deny": _deny, "carry": _carry, "crier": _crier}.get(kind)
    if handler is None:
        return Told(lines=["That isn't something you can tell."], refused=True)
    return handler(simulation, row, settlement=settlement, day=day, turn_key=turn_key)


def _claim(simulation: Mapping[str, Any], row: Mapping[str, Any], *, settlement: str, day: int,
           turn_key: str) -> Told:
    word_id = _s(row.get("id"))
    if (not _reached(row, settlement, day) or _named_here(simulation, row, settlement, day) or not _claimable(row)
            or not _claims_here(simulation, row, settlement, day)):
        return Told(lines=["Everyone here already knows whose deed that was."], refused=True)
    weight = _first_weight(row)
    if S.about_hero(row) and row.get("true") is not False:
        sent = R.transmit(simulation, word_id, kind="claimed", origin=settlement, day=day, weight=weight, named=True,
                          start_band="near", teller="hero")
        # the doer and whoever stands here saying so are one: a deed of the hero's claimed from a coat ties the coat,
        # and a coat's deed claimed ties the coat it was done in (stealth-and-intrigue.md, 9)
        looks = {_s(F.guise_of(row).get("look")), _s(F.goes_as(simulation, settlement).get("look"))} - {""}
        tied = [change for look in sorted(looks) for change in F.put_to_the_hero(simulation, look, settlement, how="claim")]
        return Told([sent, *tied], [f"You tell the people here it was you: {_told_of(simulation, row, day)}."], minutes=MINUTES)
    lie_id = f"claim:{word_id}"
    return _lie(simulation, lie_id, act=_s(row.get("act")), subjects=_l(row.get("subjects")), contradicts=word_id,
                weight=weight, settlement=settlement, day=day, turn_key=turn_key, witnesses=_l(row.get("witnesses")),
                place=_s(row.get("place")))


def _boast(simulation: Mapping[str, Any], row: Mapping[str, Any], *, settlement: str, day: int,
           turn_key: str) -> Told:
    word_id = _s(row.get("id"))
    if not S.about_hero(row) or row.get("true") is False or not _named_here(simulation, row, settlement, day):
        return Told(lines=["No one here has heard that of you to begin with."], refused=True)
    if settlement in S.tried(simulation, word_id):
        return Told(lines=["You've told it here already; they won't hear it bigger."], refused=True)
    passed, outcome = _check(simulation, "persuade", "moderate", f"word:boast:{word_id}:{turn_key}")
    changes: list[StateChange] = [*outcome.changes, BoastTried(word_id=word_id, settlement=settlement)]
    if passed:
        first = _first_weight(row)
        weight = min(5, first + 1)
        changes.append(R.transmit(simulation, word_id, kind="boasted", origin=settlement, day=day, weight=weight,
                                  named=True, start_band="near", teller="hero"))
    return Told(changes, list(outcome.lines), minutes=MINUTES, rolls=outcome.rolls)


def _deny(simulation: Mapping[str, Any], row: Mapping[str, Any], *, settlement: str, day: int,
          turn_key: str) -> Told:
    word_id = _s(row.get("id"))
    if row.get("true") is False:
        return Told(lines=["You can't take your own tale back by denying it."], refused=True)
    if not S.about_hero(row) or not _named_here(simulation, row, settlement, day):
        return Told(lines=["No one here says that of you."], refused=True)
    level = _lie_level(simulation, settlement, day, _l(row.get("witnesses")))
    passed, outcome = _check(simulation, "deceive", level, f"word:deny:{word_id}:{turn_key}")
    changes: list[StateChange] = list(outcome.changes)
    if passed:
        where: dict[str, int] = {}
        for item in S.transmissions(row):
            if _s(item.get("kind")) == "denied":
                continue
            for target, when in _d(item.get("reach")).items():
                if isinstance(when, int):
                    where[target] = min(where.get(target, when), when)
        changes.append(R.transmit(simulation, word_id, kind="denied", origin=settlement, day=day,
                                  weight=_first_weight(row), named=False, start_band="near", teller="hero",
                                  only=where))
    else:
        changes += R.expose(simulation, f"deny:{word_id}", settlement, day, at_once=True)
    return Told(changes, list(outcome.lines), minutes=MINUTES, rolls=outcome.rolls)


def _carry(simulation: Mapping[str, Any], row: Mapping[str, Any], *, settlement: str, day: int,
           turn_key: str) -> Told:
    word_id = _s(row.get("id"))
    if _reached(row, settlement, day):
        return Told(lines=["They've heard that one."], refused=True)
    mine = S.about_hero(row)
    if row.get("true") is False:
        from app.apps.rpg.rules.word.reputation import exposed_day

        if exposed_day(simulation, word_id, settlement, day) is not None:
            return Told(lines=["They know that tale for a lie here."], refused=True)
        sent = R.transmit(simulation, word_id, kind="retold", origin=settlement, day=day, weight=_first_weight(row),
                          named=True, start_band="near", teller="hero")
        return Told([sent], [f"You tell the tale again to the people here: {_told_of(simulation, row, day)}."], minutes=MINUTES)
    heard = S.heard(simulation, word_id)
    if not mine and not heard:
        return Told(lines=["You haven't heard that to pass on."], refused=True)
    if mine:
        weight = _first_weight(row) if S.transmissions(row) else R.release_weight(
            simulation, _s(row.get("act")), _l(row.get("subjects")), onlookers=0, witnesses=0, counted=False)
        band, named = "near", bool(not F.guise_of(row) or F.guise_of(row).get("name"))
    else:
        weight, band, named = _first_weight(row), _s(heard.get("band")) or "near", heard.get("named") is True
    sent = R.transmit(simulation, word_id, kind="carried", origin=settlement, day=day, weight=weight, named=named,
                      start_band=band, teller="hero")
    return Told([sent], [f"You tell the people here {'of your own deed' if mine else 'what you heard'}: "
                         f"{_told_of(simulation, row, day)}."], minutes=MINUTES)


def _crier_name(simulation: Mapping[str, Any], *, bare: bool = False, start: bool = False) -> str:
    """What the world calls its crier (section 12), as the crier these lines speak of: "the crier" ("a feed booster"
    is "the feed booster"; a name with no article stays as written), or ``bare``, without its article; ``start``
    begins a sentence (only its first letter raised)."""
    from app.apps.rpg.rules.word.reputation import crier_word

    name = crier_word(simulation)
    article = next((word for word in ("the ", "a ", "an ") if name.casefold().startswith(word)), "")
    name = name[len(article):] if bare else f"the {name[len(article):]}" if article else name
    return name[:1].upper() + name[1:] if start else name


def _crier(simulation: Mapping[str, Any], row: Mapping[str, Any], *, settlement: str, day: int,
           turn_key: str) -> Told:
    from app.apps.rpg.rules.economy.trade import coins, purse

    word_id = _s(row.get("id"))
    if not _reached(row, settlement, day) or not _has_crier(simulation, settlement):
        return Told(lines=[f"There's no {_crier_name(simulation, bare=True)} here to carry that."], refused=True)
    if any(_s(item.get("kind")) == "crier" and _s(item.get("origin")) == settlement for item in S.transmissions(row)):
        return Told(lines=[f"{_crier_name(simulation, start=True)} has cried that one already."], refused=True)
    first = _first_weight(row)
    weight = min(5, first + 1)
    cost = CRIER_PRICE * weight
    if purse(simulation) < cost:
        return Told(lines=[f"{_crier_name(simulation, start=True)} wants {coins(cost, simulation)}, more than you carry."],
                    refused=True)
    told = Tl.telling(row, settlement, day)
    sent = R.transmit(simulation, word_id, kind="crier", origin=settlement, day=day, weight=weight,
                      named=bool(told.get("named")), start_band=_s(told.get("band")) or "here", teller="crier",
                      crier=True)
    return Told([PurseChanged(delta_copper=-cost, reason="crier", counterparty="sink:crier"), sent],
                [f"You pay {_crier_name(simulation)} {coins(cost, simulation)} to cry it in the streets."], minutes=MINUTES)


def _home(simulation: Mapping[str, Any], subject: str) -> str:
    """A made-up deed's subject's home settlement (section 7): where a person lives; a region master's or a creature
    boss's region's first settlement; a place's own."""
    from app.apps.rpg.rules.ecology import master_region
    from app.apps.rpg.rules.politics.authority import region_of
    from app.apps.rpg.rules.word.reputation import person_settlement

    world = T.world_of(simulation)
    if subject in _d(world.get("npcs")):
        return person_settlement(simulation, subject)
    if subject in _d(world.get("locations")):
        return T.unit(world, subject)
    region = master_region(simulation, subject)
    if region:
        for settlement in T.settlements(world):
            if region_of(world, settlement) == region:
                return settlement
    return ""


def _known_subject(simulation: Mapping[str, Any], subject: str) -> bool:
    world = T.world_of(simulation)
    return (subject in _d(world.get("npcs")) or subject in _d(world.get("groups")) or subject in _d(
        world.get("locations")) or bool(_d(_d(simulation.get("campaign_mechanics")).get("creatures")).get(subject))
            or R.master(simulation, subject))


def tale(simulation: Mapping[str, Any], act_name: str, subject: str, *, settlement: str, day: int,
         turn_key: str) -> Told:
    """A made-up deed, held to what code can check (section 9)."""
    from app.apps.rpg.rules.ecology import master_beaten

    words = S.words(simulation)
    if act_name not in R.HERO_ACTS or act_name in {"lied", "fought"}:
        return Told(lines=["That isn't a deed people would tell of."], refused=True)
    # the hero's own words first: a deed against someone no longer in the world is found there
    for word_id, row in sorted(words.items()):
        if (S.about_hero(row) and row.get("true") is not False and subject in _l(row.get("subjects"))
                and (_s(row.get("act")) == act_name or (act_name == "defeated"
                                                        and _s(row.get("act")) in {"spared", "finished"})
                     or (act_name in R.LETHAL and _s(row.get("act")) in R.LETHAL))):
            if _reached(row, settlement, day) and not _named_here(simulation, row, settlement, day) and _claimable(row):
                return _claim(simulation, row, settlement=settlement, day=day, turn_key=turn_key)
            if _reached(row, settlement, day):
                return Told(lines=["They've heard that one."], refused=True)
            return _carry(simulation, row, settlement=settlement, day=day, turn_key=turn_key)
    if not _known_subject(simulation, subject):
        return Told(lines=["No one here knows who or what you mean."], refused=True)
    people = _d(T.world_of(simulation).get("npcs"))
    dead = _d(people.get(subject)).get("dead") is True
    if act_name in R.LETHAL and dead:
        if subject in {_s(item) for item in _l(S.records(simulation).get("dead_before"))}:
            return Told(lines=["That's long talked out; no one would take it from you now."], refused=True)
        return Told(lines=["They died, but not by your hand, and people here know it."], refused=True)
    other = next((row for row in words.values() if subject in _l(row.get("subjects")) and not S.about_hero(row)
                  and (_s(row.get("act")) == act_name or (act_name in R.LETHAL
                                                          and _s(row.get("id")).startswith("death:")))), None)
    if other:  # a tale of someone else's deed is a claim of that word
        if not _claimable(other):
            return Told(lines=["Everyone knows that wasn't you."], refused=True)
        return _claim(simulation, other, settlement=settlement, day=day, turn_key=turn_key)
    if act_name == "defeated" and (master_beaten(simulation, subject) or R.beaten_count(simulation, subject) > 0):
        row = R.word_row(word_id=f"own:{act_name}:{subject}", act=act_name, day=day, minute=day * T.MINUTES_PER_DAY,
                         source="hero", actor=S.HERO, subjects=[subject], place=settlement, settlement=settlement,
                         base_weight=R.base_weight(simulation, act_name, [subject]), described="a stranger")
        row = _as_told(simulation, row, settlement)
        if R.exists(simulation, row["id"]):
            return _carry(simulation, S.word(simulation, row["id"]), settlement=settlement, day=day, turn_key=turn_key)
        weight = R.release_weight(simulation, act_name, [subject], onlookers=0, witnesses=0, counted=False)
        sent = T.transmission(simulation, kind="release", origin=settlement, day=day, weight=weight, named=_names(row),
                              start_band="near", teller="hero")
        return Told([R.made(row, [sent])], [f"You tell the people here of it: {_told_of(simulation, row, day)}."], minutes=MINUTES)
    weight = R.release_weight(simulation, act_name, [subject], onlookers=0, witnesses=0, counted=False)
    return _lie(simulation, f"tale:{act_name}:{subject}", act=act_name, subjects=[subject], contradicts="",
                weight=weight, settlement=settlement, day=day, turn_key=turn_key, witnesses=[],
                home=_home(simulation, subject), place=settlement)


def _as_told(simulation: Mapping[str, Any], row: dict[str, Any], settlement: str) -> dict[str, Any]:
    """A tale's row as the town hears it: of whoever the hero goes as while they tell it."""
    guise = F.goes_as(simulation, settlement)
    return {**row, "guise": guise, "described": F.called(simulation, {"guise": guise}, named=False)} if guise else row


def _names(row: Mapping[str, Any]) -> bool:
    return not F.guise_of(row) or bool(F.guise_of(row).get("name"))


def _lie(simulation: Mapping[str, Any], word_id: str, *, act: str, subjects: list[Any], contradicts: str,
         weight: int, settlement: str, day: int, turn_key: str, witnesses: list[Any], home: str = "",
         place: str = "") -> Told:
    """A lie told (section 9): one word per story; told again where it hasn't reached is a ``retold`` transmission,
    refused where it has arrived or is exposed; a ``deceive`` check; passed, released here at ``near``; failed, made but
    never released, and exposed here."""
    from app.apps.rpg.rules.word.reputation import exposed_day

    existing = S.word(simulation, word_id)
    if existing:
        if exposed_day(simulation, word_id, settlement, day) is not None:
            return Told(lines=["They know that tale for a lie here."], refused=True)
        if _reached(existing, settlement, day):
            return Told(lines=["They've heard that one."], refused=True)
        if not S.transmissions(existing):
            return Told(lines=["That tale was found out before it ever went about."], refused=True)
        return _carry(simulation, existing, settlement=settlement, day=day, turn_key=turn_key)
    level = _lie_level(simulation, settlement, day, [_s(npc) for npc in witnesses])
    passed, outcome = _check(simulation, "deceive", level, f"word:lie:{word_id}:{turn_key}")
    row = R.word_row(word_id=word_id, act=act, day=day, minute=day * T.MINUTES_PER_DAY, source="hero", actor=S.HERO,
                     subjects=[_s(item) for item in subjects], place=place or settlement, settlement=settlement,
                     base_weight=R.BASE_WEIGHT.get(act, 1), true=False, contradicts=contradicts, home=home,
                     described="a stranger")
    row = _as_told(simulation, row, settlement)
    changes: list[StateChange] = list(outcome.changes)
    if passed:
        sent = T.transmission(simulation, kind="release", origin=settlement, day=day, weight=weight, named=_names(row),
                              start_band="near", teller="hero")
        changes.append(R.made(row, [sent]))
    else:
        changes.append(R.made(row))
        changes += R.expose(simulation, word_id, settlement, day, pending=changes)
    return Told(changes, list(outcome.lines), minutes=MINUTES, rolls=outcome.rolls)


def tale_choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Made-up deeds the scene can name (section 9): beating a region's master, or a notable person met."""
    from app.apps.rpg.rules.ecology import master_region

    _, settlement = _here(simulation)
    if not settlement:
        return []
    out: list[tuple[str, str]] = []
    rows = _d(T.world_of(simulation).get("region_play"))
    for region, row in sorted(rows.items()):
        creature = _s(_d(_d(row).get("master")).get("creature"))
        if creature and master_region(simulation, creature):
            name = _s(_d(_d(row).get("master")).get("name")) or creature.rsplit(":", 1)[-1].replace("-", " ")
            out.append((f"{PREFIX}tale:defeated:{creature}", f"Say you beat {name}"))
    return out[:3]


__all__ = ["CHOICES_MOST", "CRIER_PRICE", "PREFIX", "Told", "act", "choices", "tale", "tale_choices"]
