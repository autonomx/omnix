"""What stops the days that pass (docs/rpg/design/after-hollowmere-plan.md, section 2, "When it stops").

What is known beforehand stops them when it comes, a fall or an attack at once, and everything else at the midnight that
ends its day. All that is found at one stop is told, in the order of the plan's table, then by when each began, then by id.
A standing thing (an illness, a debt that won't be paid) is looked for in the campaign as the day leaves it; the rest is
read from what the day changed. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import politics_book
from app.apps.rpg.foundation.state.changes import (
    AskMade, AuthorityChanged, CampaignEnded, CaptiveTaken, ChallengeResolved, ChildBorn, CompanionDied, CompanionFlagged,
    CompanionLeft, DefeatRecorded, HushAsked, MarriageAsked, OtherDoerMoved, PersonDied, PlaceConditionChanged, QuestOffered,
    StateChange, UltimatumOpened, WarMoved,
)
from app.apps.rpg.foundation.state.kinship import HERO, close_kin
from app.apps.rpg.foundation.state.reads import person_name, place_name, quest_id_of, quest_rows
from app.apps.rpg.foundation.state.settlements import settlement_at, settlement_here
from app.apps.rpg.rules import dues, illness_kits, routines
from app.apps.rpg.rules.days.asked import counted
from app.apps.rpg.rules.days.payments import RENT, Affair, left_alone, said
from app.apps.rpg.rules.days.provisions import WORDS
from app.apps.rpg.rules.economy.trade import coins, purse
from app.apps.rpg.rules.family.home import home_of
from app.apps.rpg.rules.health import course, effects
from app.apps.rpg.rules.party.pairs import ultimatum
from app.apps.rpg.rules.quest.due import due_at, due_told
from app.apps.rpg.rules.wording import sentence

DAY = 24 * 60
# The table's rows, in its order.
APPOINTMENT, MEETING, WATERS, FALL, CAMP, PLACE, ILLNESS, MONEY, KIN, CALLER, REALM = range(11)
_AWAITED = {
    "hearing": (APPOINTMENT, "It is time for your hearing: the court waits for you."),
    "contest": (APPOINTMENT, "It is time for the contest you put your name to."),
    "undertaking": (APPOINTMENT, "It is time for what you mean to be at."),
    "meeting": (MEETING, "It is time for the meeting you set."),
}
_NOT_BOUGHT = {"off": "you buy nothing unasked", "none": "nobody here sells it now",
               "coin": "there is no coin for it", "owed": "what coin you have is spoken for"}


@dataclass(frozen=True)
class Stop:
    """One reason to stop. ``standing``: it is there until the hero sees to it, so it is kept once it has stopped them,
    and stops them again only when it is graver. ``began``: the minute it began, where that is known."""

    rank: int
    kind: str
    id: str
    line: str
    gravity: int = 0
    began: int = 0
    standing: bool = False

    @property
    def key(self) -> tuple[str, str]:
        return self.kind, self.id


def in_order(stops: Iterable[Stop]) -> list[Stop]:
    """The stops as they are told, each once."""
    return sorted({stop.key: stop for stop in stops}.values(), key=lambda stop: (stop.rank, stop.began, stop.kind, stop.id))


def awaited(kinds: Iterable[tuple[str, int]], now: int) -> list[Stop]:
    """What the hero means to be at, come: ``kinds`` with the minute each is at."""
    return [Stop(_AWAITED[kind][0], kind, str(at), _AWAITED[kind][1], began=at, standing=True) for kind, at in kinds
            if at <= now]


def waters(why: str, now: int) -> Stop:
    return Stop(WATERS, "waters", str(now), sentence(why), began=now)


def near(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The living people whose fate stops the days, by name: the hero's close kin and companions."""
    people = [*close_kin(simulation, HERO), *routines.companions(simulation)]
    return {npc: person_name(simulation, npc) for npc in dict.fromkeys(people)}


def ill(simulation: Mapping[str, Any], now: int) -> list[Stop]:
    """Those gravely ill among them, and the hero."""
    found = []
    for who, name in {effects.HERO: "You are", **{npc: f"{name} is" for npc, name in near(simulation).items()}}.items():
        for row in course.courses(effects.rows_of(simulation, who)):
            if course.stage(row, now) == course.GRAVE:
                kit = illness_kits.KITS.get(_s(row.get("illness")))
                found.append(Stop(ILLNESS, "illness", f"{who}|{course.course_id(row)}",
                                  f"{name} gravely ill{f' with {kit.name}' if kit else ''}.",
                                  began=course.stage_start(row, now), standing=True))
    return found


def deadlines(simulation: Mapping[str, Any], now: int, until: int | None = None) -> list[Stop]:
    """The quests whose time runs out within a day, or by ``until``."""
    found = []
    for quest in quest_rows(simulation):
        at = due_at(quest) if _s(quest.get("status")) == "active" else None
        if at is not None and now < at <= (now + DAY if until is None else until):
            title = _s(quest.get("title")) or "what you took on"
            found.append(Stop(MONEY, "deadline", quest_id_of(quest), f"Time runs short for {title}: {_lower(due_told(quest, now))}",
                              began=at, standing=True))
    return found


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def unmet(simulation: Mapping[str, Any], rents: Iterable[Affair]) -> list[Stop]:
    """The payments the next day asks for that the purse won't meet, but for the debts and ``rents``, which have words of
    their own."""
    today, _until = dues.looked_to(simulation)
    left, short = purse(simulation), []
    leases = sum(affair.copper for affair in rents if affair.kind == RENT)
    for word, due in dues.DUES:
        if due is dues.debts_due:
            continue
        copper = due(simulation, today=today, until=today + 1)
        if due is dues.holdings_due:
            copper -= leases
        if copper > max(0, left):  # one that asks for nothing is met, whatever the ones before it took
            short.append((word, copper))
        left -= max(0, copper)
    return [Stop(MONEY, "payment", word, f"You can't meet {word} tomorrow: {coins(copper, simulation)}, and you have "
                 f"{coins(purse(simulation), simulation)}.", standing=True) for word, copper in short]


def unpaid(simulation: Mapping[str, Any], affair: Affair, why: str = "") -> Stop:
    """A rent or a debt that isn't to be paid, or can't be (``why``), with what comes of it."""
    begins = said(simulation, affair)
    line = f"{begins[:1].upper()}{begins[1:]}, isn't paid{f': {_lower(why).rstrip(chr(46))}' if why else ''}. " \
           f"{sentence(left_alone(affair))}."
    return Stop(MONEY, affair.kind, affair.id, line, gravity=affair.gravity, began=affair.day * DAY, standing=True)


def hungry(wanting: Mapping[str, str]) -> list[Stop]:
    """Food or drink that won't last the day ahead. It isn't kept: nobody lets it go by."""
    return [Stop(MONEY, "provisions", need, f"There isn't enough {WORDS[need]} left for another day: {_NOT_BOUGHT[why]}.")
            for need, why in sorted(wanting.items())]


def runs_short(needs: Mapping[str, tuple[int, str]]) -> list[str]:
    """Food or drink that won't last all the days, said before they begin: for how many it does."""
    return [f"The {WORDS[need]} you carry lasts {'less than a day' if not days else 'a day' if days == 1 else f'{counted(days)} days'}, "
            f"and {_NOT_BOUGHT[why]}." for need, (days, why) in sorted(needs.items())]


def coin_short(days: int, needs: Sequence[str], *, nights: bool) -> list[str]:
    """What is carried and can be paid for won't last all the days, said before they begin. ``nights``: once the beds are."""
    if not needs:
        return []
    what = " and ".join(WORDS[need] for need in needs)
    long = "less than a day" if not days else "about a day" if days == 1 else f"about {counted(days)} days"
    begins = "Once the nights are paid for, what" if nights else "What"
    return [f"{begins} you carry and can still buy is {what} for {long}."]


def no_place(why: str) -> Stop:
    return Stop(PLACE, "place", "", why)


def fell(changes: Iterable[StateChange]) -> list[Stop]:
    """The hero's fall, or the campaign's end, among what the stretch changed. Its own lines say how."""
    if any(isinstance(change, (DefeatRecorded, CampaignEnded)) for change in changes):
        return [Stop(FALL, "fall", "", "")]
    return []


def happened(before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange], minute: int) -> list[Stop]:
    """What the day changed that needs the hero: kin and companions, those who come to them, their home, the war, their
    offices. ``before``: the campaign as the day found it, for those who are no longer among theirs."""
    theirs = {**near(before), **near(after)}
    found = []
    for change in changes:
        found += _kin(change, after, theirs) or _caller(change, after) or _struck(change, after) or _realm(change, before, after)
    found += _offices(before, after)
    return [Stop(stop.rank, stop.kind, stop.id, sentence(stop.line), began=stop.began or minute) for stop in found]


def _kin(change: StateChange, after: Mapping[str, Any], theirs: Mapping[str, str]) -> list[Stop]:
    if isinstance(change, ChildBorn):
        parents = {_s(_d(tie).get(end)) for tie in change.ties for end in ("a", "b")}
        if HERO in parents:
            return [Stop(KIN, "birth", change.expecting_id, "Your child is born.")]
        kin = sorted(parents & set(theirs))
        return [Stop(KIN, "birth", change.expecting_id, f"{theirs[kin[0]]} has a child.")] if kin else []
    if isinstance(change, (PersonDied, CompanionDied)) and change.npc_id in theirs:
        return [Stop(KIN, "death", change.npc_id, f"{theirs[change.npc_id]} is dead.")]
    if isinstance(change, CaptiveTaken) and change.npc_id in theirs:
        return [Stop(KIN, "taken", change.npc_id, f"{theirs[change.npc_id]} is held captive.")]
    if isinstance(change, OtherDoerMoved) and change.state == "held" and change.npc_id in theirs:
        return [Stop(KIN, "taken", change.npc_id, f"{theirs[change.npc_id]} has been arrested.")]
    if isinstance(change, CompanionFlagged) and change.warned_at is not None:
        return [Stop(KIN, "warned", change.npc_id, f"{person_name(after, change.npc_id)} warns that they may leave you.")]
    if isinstance(change, CompanionLeft):
        return [Stop(KIN, "left", change.npc_id, f"{person_name(after, change.npc_id)} leaves you.")]
    if isinstance(change, UltimatumOpened):
        names = person_name(after, change.npc_id), person_name(after, change.rival_id)
        return [Stop(KIN, "choice", change.npc_id, f"{names[0]} asks you to choose between them and {names[1]}.")]
    return []


def _caller(change: StateChange, after: Mapping[str, Any]) -> list[Stop]:
    """Somebody who came to the hero with something to say or ask."""
    if isinstance(change, QuestOffered):
        npc_id, what = change.npc_id if change.npc_id != "world" else "", "has something to ask of you"
    elif isinstance(change, AskMade):
        npc_id, what = change.npc_id, "has something to ask of you"
    elif isinstance(change, HushAsked):
        npc_id, what = change.npc_id, "has a price for keeping quiet"
    elif isinstance(change, MarriageAsked) and not change.withdrawn:
        npc_id, what = change.npc_id, "asks to end your marriage"
    else:
        return []
    return [Stop(CALLER, "caller", npc_id, f"{person_name(after, npc_id)} {what}.")] if npc_id else []


def _struck(change: StateChange, after: Mapping[str, Any]) -> list[Stop]:
    """The home come to harm, or its settlement attacked."""
    if not isinstance(change, PlaceConditionChanged) or change.condition not in ("damaged", "ruined"):
        return []
    home = home_of(after)
    if change.place_id == _s(home.get("place")):
        return [Stop(CALLER, "home", change.place_id, f"Your home is {change.condition}.")]
    lived_in = {_s(home.get("settlement")), settlement_here(after)} - {""}
    if change.cause in ("war", "arson") and settlement_at(after, change.place_id) in lived_in:
        how = "is set alight" if change.cause == "arson" else "is struck in the war"
        return [Stop(CALLER, "attack", change.place_id, f"{place_name(after, change.place_id)} {how}.")]
    return []


def _realm(change: StateChange, before: Mapping[str, Any], after: Mapping[str, Any]) -> list[Stop]:
    here = settlement_here(after)
    if isinstance(change, WarMoved) and here:
        if any(row and _besieged_at(row, after) == here for row in change.sieges.values()):
            return [Stop(REALM, "war", here, f"The war has come to {place_name(after, here)}: it is under siege.")] \
                if not _besieged(before, here) else []
    if isinstance(change, AuthorityChanged) and change.scope == here and {"sovereign", "occupier"} & set(change.authority):
        return [Stop(REALM, "rule", here, f"{place_name(after, here)} has other masters now.")]
    if isinstance(change, ChallengeResolved) and _held(before, change.polity_id):
        return [Stop(REALM, "challenge", change.polity_id,
                     f"The government of {_polity(after, change.polity_id)} that you sit in was challenged.")]
    return []


def _besieged_at(row: Mapping[str, Any], simulation: Mapping[str, Any]) -> str:
    place = _s(_d(row).get("place"))
    return settlement_at(simulation, place) or place


def _besieged(simulation: Mapping[str, Any], settlement: str) -> bool:
    rows = politics_book.part(simulation, politics_book.SIEGES).values()
    return any(_besieged_at(row, simulation) == settlement for row in rows)


def _polity(simulation: Mapping[str, Any], polity_id: str) -> str:
    return _s(_d(politics_book.polities(simulation).get(polity_id)).get("name")) or "the land"


def _held(simulation: Mapping[str, Any], polity_id: str) -> dict[str, str]:
    """The hero's offices in a polity, by id with their titles."""
    offices = _d(_d(politics_book.polities(simulation).get(polity_id)).get("offices"))
    return {office_id: _s(_d(row).get("title")) or office_id for office_id, row in sorted(offices.items())
            if _s(_d(row).get("holder")) == HERO}


def _offices(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[Stop]:
    found = []
    for polity_id in sorted({*politics_book.polities(before), *politics_book.polities(after)}):
        then, now = _held(before, polity_id), _held(after, polity_id)
        name = _polity(after, polity_id)
        found += [Stop(REALM, "office", f"{polity_id}|{office}", f"You now hold the office of {now[office]} in {name}.")
                  for office in now.keys() - then.keys()]
        found += [Stop(REALM, "office", f"{polity_id}|{office}", f"You no longer hold the office of {then[office]} in {name}.")
                  for office in then.keys() - now.keys()]
    return found


def choice_open(simulation: Mapping[str, Any]) -> str:
    """The companions' choice still open, as the hero is told of it before the first night answers it for them; ""."""
    row = ultimatum(simulation)
    if not _s(row.get("npc_id")):
        return ""
    names = person_name(simulation, _s(row.get("npc_id"))), person_name(simulation, _s(row.get("rival_id")))
    return (f"{names[0]} still waits for you to choose between them and {names[1]}. Left unanswered for a night, "
            f"{names[0]} takes it as a no and leaves.")


def reasons(stops: Iterable[Stop]) -> list[str]:
    return [stop.line for stop in in_order(stops) if stop.line]


__all__ = ["CAMP", "DAY", "FALL", "Stop", "awaited", "choice_open", "coin_short", "deadlines", "fell", "happened", "hungry", "ill", "in_order",
           "near", "no_place", "reasons", "runs_short", "unmet", "unpaid", "waters"]
