"""Trespass: going in where the hero may not be, staying, and leaving (docs/rpg/design/crime-and-law.md, section 6).
Pure.

Going in is a ``travel`` turn. Into a place the hero may not be, it asks first (``entry``): a card to go in anyway, or
to sneak in; a line that says to sneak in goes ahead. A locked place refuses the travel until it is opened. The act is
written on entering (``entered``): ``ActCommitted`` ``trespass``, with whoever noticed; an open entry is noticed by
everyone there awake, a hidden one through the notice table at the sneak's band. The visit (``law.visit``) keeps the
manner. The law's tick finds who arrives while the hero stays (``staying``): each notices (always, for an open visit)
and decides once. The owner or household, noticing first, asks the hero to leave, once a visit; still there on the
next turn (``still_there``), or back the same day, it is reported. Leaving ends the visit (``leaving``).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.places_book import OUT_OF_USE
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    ActNoticed,
    HushAsked,
    RegardChanged,
    ReportMade,
    StateChange,
    VisitChanged,
    WarnedOff,
    WatchArrived,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules.crime import record as R
from app.apps.rpg.rules.places.condition import condition_of
from app.apps.rpg.rules.powers import wards
from app.apps.rpg.rules.routines import hero_location

ENTERING = ("open", "sneak")
WARN = "warn"


@dataclass(frozen=True)
class Entry:
    """Why a journey into a place stops at its door: locked, or asked first (``ask``: the play screen offers to go in
    anyway or to sneak in)."""

    lines: list[str] = field(default_factory=list)
    ask: bool = False
    name: str = ""


@dataclass(frozen=True)
class Entered:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    rolls: tuple[dict[str, Any], ...] = ()
    arrest: dict[str, Any] = field(default_factory=dict)


def visit(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(L.state(simulation).get(LB.VISIT))


def trespassing(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether going into the place now is a trespass: the hero may not be there (``places.may_be_in``)."""
    return bool(place_id) and not P.may_be_in(simulation, place_id)


def entry(simulation: Mapping[str, Any], place_id: str, *, entering: str = "", arrives: int | None = None,
          dressed: bool = True) -> Entry | None:
    """What stops a journey into ``place_id`` at its door, or None to go on: a lock that holds ("It's locked."), or,
    for a place the hero may not be and no ``entering`` said, the question; a ward that bars it before either. ``arrives`` (the campaign minute the
    journey gets there) asks it of a shop shut by then, though open now. A dress worn that counts there may pass, its
    lock not asked (stealth-and-intrigue.md, 4): whoever keeps the place looks when the hero comes to its door, which
    is the journey's part; ``dressed`` False leaves the coat out."""
    from app.apps.rpg.rules.intrigue import doors

    world = L.world_of(simulation)
    condition = condition_of(simulation, place_id)
    closing = (arrives is not None and P.access(world, place_id) == "shop" and condition not in OUT_OF_USE
               and not P.open_at(world, place_id, arrives, days=P.days_now(simulation))
               and not P.let_in(simulation, place_id))
    ward = wards.bar(simulation, place_id, minute=arrives) if place_id != hero_location(simulation) else None
    if ward is not None:  # it bars every way in (powers.md, section 10); one across a single road is the journey's
        return Entry([wards.bar_line(simulation, ward)], name=ward.name)
    if not trespassing(simulation, place_id) and not closing:
        return None
    if dressed and entering not in ENTERING and doors.counts(simulation, place_id, minute=arrives):
        return None
    name = _s(_d(_d(world.get("locations")).get(place_id)).get("name")) or "it"
    shut_then = closing and P.opened_until(simulation, place_id) <= int(arrives or 0) and not P.key_for(
        simulation, place_id)
    if P.locked(simulation, place_id) or shut_then:
        said = "will be locked by the time you get there" if closing and not P.locked(simulation, place_id) \
            else "is locked"
        return Entry([f"{name} {said}. You would have to pick the lock first."], name=name)
    if entering in ENTERING:
        return None
    return Entry([f"This is {P.described(world, place_id, condition)}. Go in anyway?"], ask=True, name=name)


def leaving(simulation: Mapping[str, Any], target_id: str = "") -> list[StateChange]:
    """The visit ends when the hero goes anywhere else (``target_id``), or stands somewhere else already."""
    from app.apps.rpg.rules import routines

    current = visit(simulation)
    if not current:
        return []
    place = _s(current.get("place_id"))
    if target_id == place and routines.hero_location(simulation) == place:
        return []
    return [VisitChanged(visit=None, ended=current)]


def _household_decision(simulation: Mapping[str, Any], place_id: str) -> str:
    """What one of the household does on finding the hero: asks them to leave; back the same day after that, they
    call for the watch."""
    warned = _d(L.state(simulation).get(LB.WARNED)).get(place_id)
    return "call" if warned == L.today(simulation) else WARN


def _decide(simulation: Mapping[str, Any], npc_id: str, *, place_id: str, owner: str, law_id: str) -> str:
    world = L.world_of(simulation)
    if npc_id in P.household(world, place_id):
        return _household_decision(simulation, place_id)
    return N.decide(simulation, npc_id, victim_id=owner, law_id=law_id, took=False)


def _due(simulation: Mapping[str, Any], npc_id: str, decision: str) -> int:
    minute = L.now(simulation)
    if decision == "report_later":
        return N.next_step_minute(simulation, npc_id, minute)
    if decision == "hush":
        return (minute // L.MINUTES_PER_DAY + 1) * L.MINUTES_PER_DAY
    return minute


def _warned_visit(current: Mapping[str, Any], turn: int) -> dict[str, Any]:
    return {**current, "warned": True, "warned_turn": turn}


def _name(world: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(world.get("npcs")).get(npc_id)).get("name")) or "Someone"


def entered(simulation: Mapping[str, Any], place_id: str, *, entering: str, turn_key: str) -> Entered:
    """The hero, now standing in ``place_id`` where they may not be: the sneak rolled (when they sneak), the act
    written with whoever noticed and what each decided, the visit kept. On the state the journey left."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import steal as S
    from app.apps.rpg.rules.intrigue import marks, uncover

    world = L.world_of(simulation)
    law_id = L.law_at(simulation, place_id)
    owner = P.owner_of(world, place_id)
    present = routines.present_now(simulation)[1]
    who = N.present(simulation, owner if owner in present else "")
    changes: list[StateChange] = []
    lines: list[str] = []
    rolls: tuple[dict[str, Any], ...] = ()
    band, manner = "", "open"
    if entering == "sneak":
        level = S.difficulty(simulation, who, pocket=False, covered=False)  # the sneak check counts the cover itself
        rolled = check(simulation, "sneak", "", turn_key=turn_key, difficulty=level, second_chance=True)
        band, rolls = rolled.band, tuple(rolled.rolls)
        changes += [change for change in rolled.changes if not isinstance(change, RegardChanged)]
        lines += [*rolled.lines[:1], *rolled.lines[2:]]  # the roll and what it earned; this rule says what it came to
        manner = "hidden" if band in N.DONE_BANDS else "open"
    act_id = S.act_id_for(turn_key, 0)
    if manner == "open":
        noticed = list(who.awake)
    else:
        noticed = N.notices(simulation, who, band=band, kind="trespass", turn_key=turn_key, law_id=law_id)
    decisions = []
    for npc in noticed:
        decision = _decide(simulation, npc, place_id=place_id, owner=owner, law_id=law_id)
        decisions.append({"npc_id": npc, "decision": decision, "due": _due(simulation, npc, decision)})
    act = ActCommitted(act_id=act_id, law_id=law_id, kind="trespass", place_id=place_id, victim_id=owner,
                       present=list(who.awake) + list(who.sleepers), companions=list(N.companions_at(simulation)),
                       decisions=decisions, band=band, outcome="done", day=L.today(simulation),
                       minute=L.now(simulation))
    act = marks.marked(simulation, act)
    decisions = [dict(row) for row in act.decisions]
    changes.append(act)
    name = _s(_d(_d(world.get("locations")).get(place_id)).get("name")) or "the place"
    lines.append(f"You slip into {name} unseen." if manner == "hidden" and not noticed
                 else f"You go into {name}." if manner == "open" else f"You slip into {name}.")
    warners = [row["npc_id"] for row in decisions if row["decision"] == WARN]
    current = {"place_id": place_id, "act_id": act_id, "manner": manner, "band": band, "warned": False}
    if warners:
        current = _warned_visit(current, int(turn_key) if turn_key.isdigit() else 0)
        changes.append(WarnedOff(place_id=place_id, day=L.today(simulation)))
        lines.append(f"{_name(world, warners[0])} sees you: {uncover.words(simulation)}")
    changes.append(VisitChanged(visit=current))
    reacted = S.react(simulation, act, [row for row in decisions if row["decision"] != WARN], victim=owner)
    return Entered(changes=[*changes, *reacted.changes], lines=[*lines, *reacted.lines], rolls=rolls,
                   arrest=reacted.arrest)


def guised(simulation: Mapping[str, Any], place_id: str, *, turn_key: str) -> Entered:
    """The hero let in by their dress, or by a claim believed (``claim``: by whom; stealth-and-intrigue.md, 4 and 6): the act is an impersonation nobody has noticed, and
    the visit's manner ``guised``. The looks that let them in are the journey's."""
    from app.apps.rpg.rules.crime import steal as S
    from app.apps.rpg.rules.intrigue import marks
    from app.apps.rpg.rules.intrigue.claims import vouched

    world = L.world_of(simulation)
    who = N.present(simulation, "")
    believer = vouched(simulation, place_id)
    act_id = S.act_id_for(turn_key, 0)
    act = ActCommitted(act_id=act_id, law_id=L.law_at(simulation, place_id), kind="impersonation", place_id=place_id,
                       victim_id=P.owner_of(world, place_id), present=[*who.awake, *who.sleepers],
                       companions=list(N.companions_at(simulation)), decisions=[], band="success", outcome="done",
                       day=L.today(simulation), minute=L.now(simulation), guise=marks.shown_now(simulation))
    current = {"place_id": place_id, "act_id": act_id, "manner": "guised", "band": "success", "warned": False,
               **({"claim": believer} if believer else {})}
    return Entered(changes=[act, VisitChanged(visit=current)])


def sneaked(simulation: Mapping[str, Any], band: str) -> list[StateChange]:
    """A new sneak while the hero stays sets the visit's band: hidden on a success, open on a failure."""
    from app.apps.rpg.rules import routines

    current = visit(simulation)
    if not current or _s(current.get("place_id")) != routines.hero_location(simulation):
        return []
    return [VisitChanged(visit={**current, "manner": "hidden" if band in N.DONE_BANDS else "open", "band": band})]


def staying(simulation: Mapping[str, Any], *, before: int, after: int, turn: int = 0,
            pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str]]:
    """The tick's part (it opens nothing): those who came to the place where the hero stays, since the clock last
    moved, each noticing (always, for an open visit; else at the visit's band) and deciding once. A guard who notices
    leaves a pending arrest for the hero's next turn; a call raises the watch; one of the household asks the hero to
    leave. Whoever comes to a hero hidden there looks once, as they come in."""
    from app.apps.rpg.rules import routines

    current = visit(simulation)
    place_id = _s(current.get("place_id"))
    if not current or place_id != routines.hero_location(simulation):
        return [], []
    act = LB.act(L.state(simulation), _s(current.get("act_id")))
    if not act:
        return [], []
    world = L.world_of(simulation)
    party = set(routines.companions(simulation))
    known = decided(act)
    if current.get("manner") == "hidden":
        if before <= int(act.get("minute") or 0):  # whoever was there as the hero slipped in has had their look
            known |= {_s(npc) for npc in act.get("present") or ()}
        came = [npc for npc in N.arrived(simulation, place_id, before=before, after=after) if npc not in known]
    else:
        known |= {_s(npc) for npc in act.get("present") or ()}
        where = routines.whereabouts(simulation, after, since=before)
        came = [npc for npc, at in where.items() if at.location_id == place_id and npc not in party
                and npc not in known and not N.asleep(world, npc, after)]
    return found_by(simulation, current, came, minute=after, turn=turn, pending=pending)


def decided(act: Mapping[str, Any]) -> set[str]:
    """Who has seen the hero at an act, and made up their mind about it."""
    return {_s(_d(row).get("npc_id")) for row in act.get("decisions") or ()}


def found_by(simulation: Mapping[str, Any], current: Mapping[str, Any], people: Sequence[str], *, minute: int,
             turn: int = 0, pending: Sequence[StateChange] = (), coming: bool = True
             ) -> tuple[list[StateChange], list[str]]:
    """What each of ``people`` makes of the hero on their visit (``current``): one hidden is noticed at the visit's
    band, one in a coat is looked at, and whoever notices the trespass decides once. ``coming``: they came to the
    place just now; else they were there, and the hero came out in front of them."""
    from app.apps.rpg.rules.crime.reach import alert
    from app.apps.rpg.rules.intrigue import claims, looks, marks, uncover

    act = LB.act(L.state(simulation), _s(current.get("act_id")))
    world, after = L.world_of(simulation), minute
    place_id, law_id, owner = _s(current.get("place_id")), _s(act.get("law_id")), _s(act.get("victim_id"))
    came_in = " comes in and" if coming else ""
    changes: list[StateChange] = []
    lines: list[str] = []
    warned = bool(current.get("warned"))  # asked to leave on an earlier turn: back again, or still here, is a call
    warned_now = False  # asked this tick, by another of the household coming in with them
    seen_hiding = False
    for npc in people:
        if current.get("manner") == "hidden":
            who = N.Present(awake=(npc,), victim=owner if npc == owner else "")
            if not N.notices(simulation, who, band=_s(current.get("band")) or "success", kind="trespass",
                             turn_key=f"{act.get('act_id')}:{after}", law_id=law_id):
                continue
            seen_hiding = True
        if current.get("manner") == "guised":  # they look at the coat instead (stealth-and-intrigue.md, 4)
            found = claims.takes_it_so(simulation, npc, _s(current.get("claim")))
            changes += looks.written(simulation, found, told=not found.fooled)
            if found.fooled:
                continue
        decision = _decide(simulation, npc, place_id=place_id, owner=owner, law_id=law_id)
        if decision == WARN and warned:
            decision = "call"
        changes.append(ActNoticed(act_id=_s(act.get("act_id")), npc_id=npc, decision=decision,
                                  due=_due(simulation, npc, decision),
                                  saw=marks.saw(simulation, npc, _d(act.get("guise")))))
        name = _name(world, npc)
        incident = R.incident_of(_s(act.get("act_id")))
        if decision == WARN and warned_now:
            lines.append(f"{name} comes in behind them." if coming else f"{name} sees you too.")
        elif decision == WARN:
            warned_now = True
            changes += [WarnedOff(place_id=place_id, day=after // L.MINUTES_PER_DAY),
                        VisitChanged(visit=_warned_visit(opened(simulation, current) if seen_hiding else current,
                                                         turn))]
            lines.append(f"{name}{came_in or ' looks round and'} finds you: {uncover.words(simulation)}")
        elif decision in {"arrest", "call"} and law_id:
            changes += R.reported(simulation, act, how="witness", pending=[*pending, *changes])  # once a tick
            guards = [npc] if decision == "arrest" else []
            if decision == "call":
                alerted, _, guards = alert(simulation, law_id, incident, turn_key=f"{_s(act.get('act_id'))}:{after}",
                                           leave_out=[npc])
                changes += alerted
                lines.append(f"{name} finds you, and shouts for the watch.")
            else:
                lines.append(f"{name}{came_in} sees you.")
            if guards:
                changes.append(WatchArrived(law_id=law_id, place_id=place_id, npc_ids=guards, incident_ids=[incident],
                                            since=after))
        elif decision == "hush" and law_id:
            assessed, _ = R.fine_of(simulation, law_id, _s(act.get("kind")) or "trespass", 0)
            changes.append(HushAsked(act_id=_s(act.get("act_id")), npc_id=npc, coins=max(1, assessed // 5),
                                     due_day=after // L.MINUTES_PER_DAY))
            lines.append(f"{name}{came_in} sees you, and will want something to keep quiet.")
        else:
            lines.append(f"{name}{came_in} sees you.")
    if seen_hiding and not warned_now:  # found: the visit goes on in the open (a warning has set it so)
        changes.append(VisitChanged(visit=opened(simulation, current)))
    return changes, lines


def opened(simulation: Mapping[str, Any], current: Mapping[str, Any]) -> dict[str, Any]:
    """The visit of a hero who is no longer hidden: in the coat that let them in, while they wear it, else open."""
    from app.apps.rpg.rules.intrigue import state as S

    act = LB.act(L.state(simulation), _s(current.get("act_id")))
    dressed = act.get("kind") == "impersonation" and bool(S.worn(simulation))
    return {**current, "manner": "guised" if dressed else "open"}


def still_there(simulation: Mapping[str, Any], *, turn: int, going_to: str = "") -> tuple[list[StateChange], list[str]]:
    """Asked to leave, and still there on a later turn (not going now): the one who asked reports it."""
    from app.apps.rpg.rules import routines

    current = visit(simulation)
    place_id = _s(current.get("place_id"))
    if (not current.get("warned") or int(current.get("warned_turn") or 0) >= turn
            or place_id != routines.hero_location(simulation) or (going_to and going_to != place_id)):
        return [], []
    act = LB.act(L.state(simulation), _s(current.get("act_id")))
    row = next((_d(row) for row in act.get("decisions") or () if _d(row).get("decision") == WARN
                and not _d(row).get("done")), {})
    if not row:
        return [], []
    npc = _s(row.get("npc_id"))
    changes: list[StateChange] = [ReportMade(act_id=_s(act.get("act_id")), npc_id=npc), *R.reported(simulation, act,
                                                                                                   how="witness")]
    return changes, [f"{_name(L.world_of(simulation), npc)} has had enough of you, and will tell the watch."]


__all__ = ["ENTERING", "Entered", "Entry", "WARN", "entered", "entry", "guised", "leaving", "sneaked", "staying",
           "still_there", "trespassing", "visit"]
